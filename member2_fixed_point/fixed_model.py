"""Member 2 - Pure-Integer Bit-Accurate Fixed-Point Inference Model (fixed_model.py).

Implements the exact integer arithmetic pipeline agreed with Member 3 (Verilog RTL):
  - ZERO floating-point operations inside `infer_int` / `infer_single_trace`
  - Signed two's-complement representation throughout
  - Pre-load 48-bit signed accumulator with 32-bit aligned bias
  - Sequential MAC: acc += int64(a_in[j]) * int64(w[j])
  - Hidden layers (L0, L1, L2):
      1. Round-half-up (+inf at midpoint) & arithmetic right shift:
         rounded = (acc + (1 << (S - 1))) >> S
      2. ReLU: max(rounded, 0)
      3. Saturate to signed 16-bit max (+32767 = 0x7FFF)
  - Output layer (L3):
      Decision directly from exact 48-bit signed accumulator:
         bit = 1 if acc >= 0 else 0  (in Verilog: ~acc[47])
  - Supports loading directly from quantized NPZ OR exclusively from exported
    `.hex` ROM files (`from_rom_dir`) for end-to-end handover verification.
"""

import json
from pathlib import Path
import numpy as np

from ofdm_sim import DATA_BIT_MASK


def twos_complement_to_int(hex_str, bit_width):
    """Parse a two's-complement hex string of `bit_width` bits into signed Python int."""
    val = int(hex_str.strip(), 16)
    sign_bit = 1 << (bit_width - 1)
    if val >= sign_bit:
        val -= 1 << bit_width
    return val


def int_to_twos_complement_hex(val, bit_width):
    """Format a signed integer as uppercase zero-padded two's-complement hex."""
    lo = -(1 << (bit_width - 1))
    hi = (1 << (bit_width - 1)) - 1
    ival = int(val)
    if ival < lo or ival > hi:
        raise ValueError(f"Value {ival} out of signed {bit_width}-bit range [{lo}, {hi}]")
    mask = (1 << bit_width) - 1
    hex_digits = bit_width // 4
    return f"{ival & mask:0{hex_digits}X}"


def load_hex_array(path, bit_width, shape):
    """Read a 1-word-per-line two's-complement hex file into an int64 numpy array."""
    path = Path(path)
    lines = [ln.strip() for ln in path.read_text(encoding="ascii").splitlines() if ln.strip()]
    expected_len = int(np.prod(shape))
    if len(lines) != expected_len:
        raise ValueError(f"{path.name}: expected {expected_len} hex words, found {len(lines)}")
    hex_digits = bit_width // 4
    sign_bit = 1 << (bit_width - 1)
    full_mod = 1 << bit_width
    out = np.empty(expected_len, dtype=np.int64)
    for idx, tok in enumerate(lines):
        if len(tok) != hex_digits:
            raise ValueError(f"{path.name} line {idx + 1}: expected {hex_digits} hex chars, got {tok!r}")
        v = int(tok, 16)
        if v >= sign_bit:
            v -= full_mod
        out[idx] = v
    return out.reshape(shape)


class FixedPointDetector:
    """Bit-accurate pure-integer OFDM DNN detector matching Verilog RTL."""

    def __init__(self, params, weights_q, biases_q):
        self.params = params
        self.arith = params["arithmetic_conventions"]
        self.layers = params["layers"]

        self.act_bits = int(self.arith["activation_bits"])
        self.input_bits = int(self.arith["input_bits"])
        self.input_frac_bits = int(self.arith["input_frac_bits"])
        self.acc_bits = int(self.arith["accumulator_bits"])

        self.act_min = -(1 << (self.act_bits - 1))
        self.act_max = (1 << (self.act_bits - 1)) - 1
        self.acc_min = -(1 << (self.acc_bits - 1))
        self.acc_max = (1 << (self.acc_bits - 1)) - 1

        # Store everything in int64 to guarantee zero overflow and zero float math
        self.W = [np.asarray(w, dtype=np.int64) for w in weights_q]
        self.b = [np.asarray(b, dtype=np.int64) for b in biases_q]
        self.shifts = [int(ls["right_shift"]) for ls in self.layers]
        self.round_offsets = [int(ls["round_offset"]) for ls in self.layers]

    @classmethod
    def from_npz(cls, npz_path):
        """Load FixedPointDetector from `quantized_model.npz`."""
        with np.load(npz_path, allow_pickle=False) as z:
            params = json.loads(str(z["params_json"]))
            W = [z[f"W{i}_q"].astype(np.int64) for i in range(4)]
            b = [z[f"b{i}_q"].astype(np.int64) for i in range(4)]
        return cls(params, W, b)

    @classmethod
    def from_rom_dir(cls, rom_dir):
        """Reconstruct FixedPointDetector EXCLUSIVELY from exported `.hex` ROM files."""
        rom_dir = Path(rom_dir)
        manifest = json.loads((rom_dir / "rom_manifest.json").read_text(encoding="utf-8"))
        params = manifest["quantization_params"]
        W = []
        b = []
        for entry in manifest["roms"]:
            if entry["kind"] == "weight":
                arr = load_hex_array(
                    rom_dir / entry["filename"],
                    entry["word_bits"],
                    tuple(entry["shape"]),
                )
                W.append(arr)
            elif entry["kind"] == "bias":
                arr = load_hex_array(
                    rom_dir / entry["filename"],
                    entry["word_bits"],
                    tuple(entry["shape"]),
                )
                b.append(arr)
        if len(W) != 4 or len(b) != 4:
            raise ValueError(f"Expected 4 weight ROMs and 4 bias ROMs, got {len(W)} and {len(b)}")
        return cls(params, W, b)

    def quantize_input(self, x_float):
        """Convert float I/Q input vector(s) to signed 16-bit Qm.f integers.

        This simulates the ADC / FFT fixed-point front-end feeding the Verilog module.
        """
        x_arr = np.asarray(x_float, dtype=np.float64)
        scaled = x_arr * float(1 << self.input_frac_bits)
        q = np.floor(scaled + 0.5)
        q = np.clip(q, self.act_min, self.act_max).astype(np.int64)
        return q

    def _check_acc_bounds(self, acc, layer_idx):
        lo = int(acc.min())
        hi = int(acc.max())
        if lo < self.acc_min or hi > self.acc_max:
            raise OverflowError(
                f"Layer {layer_idx} accumulator overflow: [{lo}, {hi}] outside "
                f"signed {self.acc_bits}-bit [{self.acc_min}, {self.acc_max}]"
            )

    def infer_int(self, x_q, return_stats=False, fast_exact_gemm=False):
        """Pure-integer forward pass on quantized signed 16-bit input `x_q`.

        Args:
            x_q: int64/int16 array of shape (128,) or (N, 128), values in [-32768, 32767].
            return_stats: if True, also return saturation counts and max |acc| per layer.
            fast_exact_gemm: optional speedup for huge BER sweeps (>50k frames) using
                exact 53-bit integer BLAS GEMM (verified bit-identical since |acc| < 2^41 << 2^53).
                Default False uses 100% pure int64 arithmetic with zero float instructions.

        Returns:
            dict with keys:
              - bits_128: uint8 (N, 128)
              - bits_112: uint8 (N, 112)
              - logits_acc: int64 (N, 128) exact Layer-3 accumulator integers
              - (optional) stats: per-layer saturation counts & max |acc|
        """
        x_int = np.asarray(x_q, dtype=np.int64)
        single = x_int.ndim == 1
        if single:
            x_int = x_int[None, :]
        if x_int.shape[1] != 128:
            raise ValueError(f"Expected input width 128, got {x_int.shape}")
        if int(x_int.min()) < self.act_min or int(x_int.max()) > self.act_max:
            raise ValueError(f"Input values out of signed {self.act_bits}-bit range")

        n = x_int.shape[0]
        a = x_int
        sat_counts = []
        max_abs_acc = []

        for i in range(4):
            if i == 2:
                a = np.broadcast_to(a, (8,) + a.shape)

            if fast_exact_gemm:
                # Exact integer multiplication via IEEE-754 float64 (53-bit exact significand;
                # worst-case |acc| <= 2^40 << 2^53 -> mathematically 0 rounding error).
                prod_sum = np.rint(
                    a.astype(np.float64) @ self.W[i].swapaxes(-1, -2).astype(np.float64)
                ).astype(np.int64)
                acc = prod_sum + self.b[i]
            else:
                acc = a @ self.W[i].swapaxes(-1, -2) + self.b[i]

            self._check_acc_bounds(acc, i)
            max_abs_acc.append(int(np.max(np.abs(acc))))

            if i < 3:
                s = self.shifts[i]
                offset = self.round_offsets[i]
                # Exact match to Verilog: arithmetic shift plus rounding bit
                rounded = (acc + offset) >> s
                relu_out = np.maximum(rounded, np.int64(0))
                sat_counts.append(int(np.count_nonzero(relu_out > self.act_max)))
                a = np.minimum(relu_out, np.int64(self.act_max))
            else:
                logits_acc = acc.transpose(1, 0, 2).reshape(n, 128)

        bits_128 = (logits_acc >= 0).astype(np.uint8)
        bits_112 = bits_128[:, DATA_BIT_MASK]

        if single:
            bits_128 = bits_128[0]
            bits_112 = bits_112[0]
            logits_acc = logits_acc[0]

        result = {
            "bits_128": bits_128,
            "bits_112": bits_112,
            "logits_acc": logits_acc,
        }
        if return_stats:
            result["stats"] = {
                "saturation_counts_L0_L1_L2": sat_counts,
                "max_abs_acc_L0_L1_L2_L3": max_abs_acc,
            }
        return result

    def infer_single_trace(self, x_q):
        """Pure-integer sequential reference trace for ONE symbol (for Verilog debug).

        Computes every layer explicitly in pure integer arithmetic and returns
        all intermediate accumulators, rounded values, ReLU+saturated activations,
        final logits, and decoded bits.
        """
        x_int = np.asarray(x_q, dtype=np.int64).reshape(128)
        if int(x_int.min()) < self.act_min or int(x_int.max()) > self.act_max:
            raise ValueError(f"Input out of signed {self.act_bits}-bit range")

        trace = {"input_q": x_int.copy(), "layers": {}}

        # Layer 0: 128 -> 600
        acc0 = self.W[0] @ x_int + self.b[0]
        self._check_acc_bounds(acc0, 0)
        rnd0 = (acc0 + self.round_offsets[0]) >> self.shifts[0]
        a0 = np.clip(np.maximum(rnd0, 0), 0, self.act_max)
        trace["layers"]["L0"] = {"acc": acc0, "rounded": rnd0, "act": a0}

        # Layer 1: 600 -> 304
        acc1 = self.W[1] @ a0 + self.b[1]
        self._check_acc_bounds(acc1, 1)
        rnd1 = (acc1 + self.round_offsets[1]) >> self.shifts[1]
        a1 = np.clip(np.maximum(rnd1, 0), 0, self.act_max)
        trace["layers"]["L1"] = {"acc": acc1, "rounded": rnd1, "act": a1}

        # Layer 2: 8 branches x (304 -> 120)
        acc2 = np.empty((8, 120), dtype=np.int64)
        rnd2 = np.empty((8, 120), dtype=np.int64)
        a2 = np.empty((8, 120), dtype=np.int64)
        for br in range(8):
            acc2[br] = self.W[2][br] @ a1 + self.b[2][br, 0]
            self._check_acc_bounds(acc2[br], 2)
            rnd2[br] = (acc2[br] + self.round_offsets[2]) >> self.shifts[2]
            a2[br] = np.clip(np.maximum(rnd2[br], 0), 0, self.act_max)
        trace["layers"]["L2"] = {"acc": acc2, "rounded": rnd2, "act": a2}

        # Layer 3: 8 branches x (120 -> 16)
        acc3 = np.empty((8, 16), dtype=np.int64)
        for br in range(8):
            acc3[br] = self.W[3][br] @ a2[br] + self.b[3][br, 0]
            self._check_acc_bounds(acc3[br], 3)
        logits_128 = acc3.reshape(128)
        bits_128 = (logits_128 >= 0).astype(np.uint8)
        bits_112 = bits_128[DATA_BIT_MASK]

        trace["layers"]["L3"] = {"acc": acc3, "logits_128": logits_128}
        trace["bits_128"] = bits_128
        trace["bits_112"] = bits_112
        return trace
