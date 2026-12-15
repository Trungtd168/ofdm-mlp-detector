"""Member 2 - Quantization & Fixed-Point Parameter Calibration (quantize.py).

Reads Member 1's float32 DNN checkpoint (`results/paper_float_updates.npz`),
validates all tensor shapes, calibrates fixed-point fractional bit widths
strictly on validation channels (training channel bank 1..300; NEVER test
bank 301..400), quantizes weights to signed 16-bit (configurable to 8-bit for
ablation), aligns biases to accumulator product units, and computes exact
overflow-free accumulator widths per layer.
"""

import argparse
import json
import math
from pathlib import Path
import numpy as np

from ofdm_sim import (
    float_forward_numpy,
    sample_channels_from_range,
    simulate_ofdm,
)


EXPECTED_SHAPES = {
    0: {"weight": (600, 128), "bias": (600,)},
    1: {"weight": (304, 600), "bias": (304,)},
    2: {"weight": (8, 120, 304), "bias": (8, 1, 120)},
    3: {"weight": (8, 16, 120), "bias": (8, 1, 16)},
}
LAYER_FAN_IN = [128, 600, 304, 120]
LAYER_NAMES = [
    "L0_shared_128x600",
    "L1_shared_600x304",
    "L2_branch8_304x120",
    "L3_branch8_120x16",
]


def load_member1_checkpoint(npz_path):
    """Load Member 1's paper-family NPZ and verify exact architecture & shapes."""
    npz_path = Path(npz_path)
    if not npz_path.exists():
        raise FileNotFoundError(f"Member 1 checkpoint not found: {npz_path}")

    with np.load(npz_path, allow_pickle=False) as z:
        config = json.loads(str(z["config_json"]))
        metadata = json.loads(str(z["metadata_json"]))
        if config.get("family") != "paper":
            raise ValueError(f"Expected family='paper', got {config.get('family')!r}")
        if config["architecture"] != [128, 600, 304, 120, 16] or config["branches"] != 8:
            raise ValueError(f"Unexpected architecture: {config['architecture']}")

        weights = []
        biases = []
        for idx in range(4):
            w = z[f"state__layers.{idx}.weight"].astype(np.float32)
            m = z[f"state__layers.{idx}.mask"].astype(np.float32)
            b = z[f"state__layers.{idx}.bias"].astype(np.float32)
            if w.shape != EXPECTED_SHAPES[idx]["weight"]:
                raise ValueError(f"Layer {idx} weight shape {w.shape} != {EXPECTED_SHAPES[idx]['weight']}")
            if m.shape != w.shape:
                raise ValueError(f"Layer {idx} mask shape {m.shape} != {w.shape}")
            if b.shape != EXPECTED_SHAPES[idx]["bias"]:
                raise ValueError(f"Layer {idx} bias shape {b.shape} != {EXPECTED_SHAPES[idx]['bias']}")
            weights.append((w * m).astype(np.float32))
            biases.append(b)

        demo = {
            "demo_x": z["demo_x"].astype(np.float32),
            "demo_bits": z["demo_bits"].astype(np.float32),
            "demo_logits": z["demo_logits"].astype(np.float32),
        }
        ber = z["ber"].copy()
        ber_all = z["ber_all"].copy()

    return config, metadata, weights, biases, demo, ber, ber_all


def select_frac_bits(max_abs_val, bit_width, margin=1.0):
    """Select maximum fractional bits f for signed `bit_width`-bit Qm.f format.

    Signed Qm.f represents [-2^(m-1), 2^(m-1) - 2^(-f)] with m + f = bit_width.
    Requires margin * max_abs_val < 2^(m-1) = 2^(bit_width - 1 - f).
    """
    target = max(float(max_abs_val) * float(margin), 1e-12)
    # Find smallest integer int_bits_no_sign = (m - 1) >= 0 such that target < 2^(m-1)
    if target < 1.0:
        m_minus_1 = 0
    else:
        m_minus_1 = int(math.floor(math.log2(target))) + 1
    m = m_minus_1 + 1  # include sign bit
    f = bit_width - m
    if f < 0:
        raise ValueError(
            f"Value {target} exceeds dynamic range of signed {bit_width}-bit fixed point."
        )
    return f


def round_half_up_float(arr):
    """Deterministic round-half-up (floor(x + 0.5)) matching hardware rounding."""
    return np.floor(arr + 0.5)


def quantize_tensor_signed(arr, frac_bits, bit_width):
    """Quantize floating-point array to signed two's-complement integer."""
    lo = -(1 << (bit_width - 1))
    hi = (1 << (bit_width - 1)) - 1
    scaled = arr.astype(np.float64) * float(1 << frac_bits)
    q = round_half_up_float(scaled)
    clipped_count = int(np.count_nonzero((q < lo) | (q > hi)))
    q = np.clip(q, lo, hi).astype(np.int64)
    return q, clipped_count


def calibrate_on_validation(
    archive_path,
    config,
    weights,
    biases,
    calib_files=60,
    per_file=256,
    seed=None,
):
    """Measure input and activation ranges strictly on validation channels (files 1..300)."""
    train_start, train_end = config["training_channel_files"]
    if train_end >= config["testing_channel_files"][0]:
        raise ValueError("Calibration files must be strictly disjoint from test files.")

    rng = np.random.default_rng(config["validation_seed"] if seed is None else seed)
    chosen = np.sort(rng.choice(np.arange(train_start, train_end + 1), size=calib_files, replace=False))

    import zipfile
    chunks = []
    with zipfile.ZipFile(archive_path) as zf:
        for fi in chosen:
            raw = zf.read(f"H_dataset/{fi}.txt").decode("ascii")
            vals = np.fromstring(raw, sep=" ", dtype=np.float64).reshape(-1, 32)
            rows = rng.choice(len(vals), size=per_file, replace=False)
            chunks.append((vals[rows, :16] + 1j * vals[rows, 16:]).astype(np.complex64))
    h = np.concatenate(chunks, axis=0)
    n = len(h)

    snrs = rng.choice(np.array(config["train_snr_db"], dtype=np.float64), size=(n, 1))
    x, _ = simulate_ofdm(h, snrs, rng, config["pilot_bits"], noise=True)
    logits, (h0, h1, h2) = float_forward_numpy(x, weights, biases)

    def summarize(arr):
        a = np.abs(arr)
        return {
            "min": float(arr.min()),
            "max": float(arr.max()),
            "abs_max": float(a.max()),
            "abs_p99": float(np.percentile(a, 99.0)),
            "abs_p99_9": float(np.percentile(a, 99.9)),
            "abs_p99_99": float(np.percentile(a, 99.99)),
        }

    return {
        "calibration_frames": int(n),
        "calibration_file_range": [int(train_start), int(train_end)],
        "calibration_files_sampled": int(calib_files),
        "calibration_snr_db": list(config["train_snr_db"]),
        "input_x": summarize(x),
        "after_L0_relu": summarize(h0),
        "after_L1_relu": summarize(h1),
        "after_L2_relu": summarize(h2),
        "L3_logits": summarize(logits),
    }


def quantize_model(
    npz_path,
    archive_path,
    out_dir,
    act_bits=16,
    weight_bits=16,
    bias_bits=32,
    acc_bits=48,
    act_margin=1.25,
    calib_files=60,
    calib_per_file=256,
):
    """Full quantization pipeline: validate, calibrate, quantize, save artifacts."""
    config, metadata, weights, biases, demo, ber, ber_all = load_member1_checkpoint(npz_path)

    print(f"[quantize] Loaded Member 1 checkpoint: {npz_path}")
    print(f"           Model={config['name']}, Arch={config['architecture']}, Branches={config['branches']}")
    print(f"           Calibrating on validation channels (train bank 1..300 only)...")

    calib = calibrate_on_validation(
        archive_path=archive_path,
        config=config,
        weights=weights,
        biases=biases,
        calib_files=calib_files,
        per_file=calib_per_file,
    )

    # Select fractional bits for input and hidden activations (with safety headroom margin)
    f_x = select_frac_bits(calib["input_x"]["abs_max"], act_bits, margin=act_margin)
    f_a = [
        select_frac_bits(calib["after_L0_relu"]["abs_max"], act_bits, margin=act_margin),
        select_frac_bits(calib["after_L1_relu"]["abs_max"], act_bits, margin=act_margin),
        select_frac_bits(calib["after_L2_relu"]["abs_max"], act_bits, margin=act_margin),
    ]

    # Select fractional bits for weights per layer (zero clipping, exact fit to trained max)
    f_w = [select_frac_bits(float(np.abs(w).max()), weight_bits, margin=1.0) for w in weights]

    f_in_list = [f_x, f_a[0], f_a[1], f_a[2]]
    f_acc_list = [f_in_list[i] + f_w[i] for i in range(4)]
    shifts = [f_acc_list[0] - f_a[0], f_acc_list[1] - f_a[1], f_acc_list[2] - f_a[2], 0]

    for i in range(3):
        if shifts[i] <= 0:
            raise ValueError(f"Layer {i} right shift must be > 0, got {shifts[i]}")

    w_q_list = []
    b_q_list = []
    layer_specs = []

    w_max_mag = 1 << (weight_bits - 1)
    a_max_mag = 1 << (act_bits - 1)
    max_prod_mag = w_max_mag * a_max_mag  # worst-case (-2^(B-1)) * (-2^(B-1))

    for i in range(4):
        wq, w_clip = quantize_tensor_signed(weights[i], f_w[i], weight_bits)
        bq, b_clip = quantize_tensor_signed(biases[i], f_acc_list[i], bias_bits)
        if w_clip != 0:
            raise RuntimeError(f"Unexpected weight clipping in layer {i}: {w_clip}")
        if b_clip != 0:
            raise RuntimeError(
                f"Bias overflow in layer {i} for {bias_bits}-bit signed: {b_clip} clipped"
            )

        max_b_abs = int(np.max(np.abs(bq)))
        worst_acc_mag = max_b_abs + LAYER_FAN_IN[i] * max_prod_mag
        # Signed two's complement needs ceil(log2(worst_acc_mag + 1)) + 1 bits
        min_acc_bits = int(math.ceil(math.log2(worst_acc_mag + 1))) + 1
        if min_acc_bits > acc_bits:
            raise RuntimeError(
                f"Layer {i} worst-case accumulator needs {min_acc_bits} bits > acc_bits={acc_bits}"
            )

        w_q_list.append(wq.astype(np.int16 if weight_bits <= 16 else np.int32))
        b_q_list.append(bq.astype(np.int32))

        f_out_val = f_a[i] if i < 3 else f_acc_list[i]
        out_bits_val = act_bits if i < 3 else acc_bits

        layer_specs.append({
            "layer_index": i,
            "name": LAYER_NAMES[i],
            "branches": 1 if i < 2 else 8,
            "fan_in": LAYER_FAN_IN[i],
            "fan_out": int(weights[i].shape[-2]),
            "weight_shape": list(weights[i].shape),
            "bias_shape": list(biases[i].shape),
            "weight_bits": weight_bits,
            "weight_frac_bits": f_w[i],
            "weight_q_format": f"Q{weight_bits - f_w[i]}.{f_w[i]}",
            "weight_float_abs_max": float(np.abs(weights[i]).max()),
            "weight_int_min": int(wq.min()),
            "weight_int_max": int(wq.max()),
            "input_bits": act_bits,
            "input_frac_bits": f_in_list[i],
            "input_q_format": f"Q{act_bits - f_in_list[i]}.{f_in_list[i]}",
            "bias_bits": bias_bits,
            "bias_frac_bits": f_acc_list[i],
            "bias_q_format": f"Q{bias_bits - f_acc_list[i]}.{f_acc_list[i]}",
            "bias_float_abs_max": float(np.abs(biases[i]).max()),
            "bias_int_min": int(bq.min()),
            "bias_int_max": int(bq.max()),
            "acc_frac_bits": f_acc_list[i],
            "acc_min_bits_overflow_free": min_acc_bits,
            "acc_hw_bits": acc_bits,
            "right_shift": shifts[i],
            "round_offset": (1 << (shifts[i] - 1)) if shifts[i] > 0 else 0,
            "has_relu": bool(i < 3),
            "output_bits": out_bits_val,
            "output_frac_bits": f_out_val,
            "output_q_format": f"Q{out_bits_val - f_out_val}.{f_out_val}",
            "decision_rule": "none (hidden ReLU + sat)" if i < 3 else "bit = 1 iff acc >= 0 (MSB == 0)",
        })

    params = {
        "source_checkpoint": str(Path(npz_path).resolve()),
        "source_model_name": config["name"],
        "source_doi": config.get("source_doi", "10.1145/3494049"),
        "architecture": config["architecture"],
        "branches": config["branches"],
        "shared_layers": config["shared_layers"],
        "fft_size": config["fft_size"],
        "cp_length": config["cp_length"],
        "output_bits": config["output_bits"],
        "payload_bits": config["payload_bits"],
        "pilot_bits": config["pilot_bits"],
        "input_order": config["input_order"],
        "arithmetic_conventions": {
            "representation": "signed two's complement",
            "input_bits": act_bits,
            "input_frac_bits": f_x,
            "input_q_format": f"Q{act_bits - f_x}.{f_x}",
            "activation_bits": act_bits,
            "weight_bits": weight_bits,
            "bias_bits": bias_bits,
            "accumulator_bits": acc_bits,
            "mac_order": "acc = resize(b_acc, 48); for j in 0..fan_in-1: acc += resize(a_in[j] * w[j], 48)",
            "rounding": "round_half_up_pos_inf: (acc + 2^(S-1)) >> S (matches VHDL numeric_std.shift_right(acc + 2^(S-1), S))",
            "relu": "max(rounded, 0)",
            "saturation": f"clamp to [0, {(1 << (act_bits - 1)) - 1}] after ReLU (input clamp to [{-(1 << (act_bits - 1))}, {(1 << (act_bits - 1)) - 1}])",
            "decision": "logit_bit = 1 if acc_L3 >= 0 else 0 (i.e. not acc_L3(47) in VHDL)",
            "data_bit_extraction": "Drop 8 pilot bins (bin % 8 == 0, i.e. local outputs 0 and 1 of each 16-output branch), keeping 14 data bits x 8 branches = 112 bits",
            "activation_headroom_margin": act_margin,
        },
        "calibration_stats": calib,
        "layers": layer_specs,
    }

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    json_path = out_dir / "quantization_params.json"
    json_path.write_text(json.dumps(params, indent=2), encoding="utf-8")

    save_dict = {
        "params_json": np.array(json.dumps(params)),
        "source_config_json": np.array(json.dumps(config)),
        "source_metadata_json": np.array(json.dumps(metadata)),
        "source_ber": ber,
        "source_ber_all": ber_all,
        "demo_x": demo["demo_x"],
        "demo_bits": demo["demo_bits"],
        "demo_logits_float": demo["demo_logits"],
    }
    for i in range(4):
        save_dict[f"W{i}_q"] = w_q_list[i]
        save_dict[f"b{i}_q"] = b_q_list[i]

    model_path = out_dir / "quantized_model.npz"
    np.savez_compressed(model_path, **save_dict)

    print(f"[quantize] Saved quantization parameters -> {json_path}")
    print(f"[quantize] Saved quantized integer model -> {model_path}")
    print()
    print(f"{'Layer':20s} | {'In Q':7s} | {'W Q':7s} | {'Bias Q':9s} | {'MinAcc':6s} | {'Shift':5s} | {'Out Q':8s}")
    print("-" * 78)
    for ls in layer_specs:
        print(
            f"{ls['name']:20s} | {ls['input_q_format']:7s} | {ls['weight_q_format']:7s} | "
            f"{ls['bias_q_format']:9s} | {ls['acc_min_bits_overflow_free']:4d}b  | "
            f"{ls['right_shift']:5d} | {ls['output_q_format']:8s}"
        )
    return params, model_path


def main():
    base_dir = Path(__file__).resolve().parent
    repo_root = (
        base_dir.parent
        if (base_dir.parent / "results").exists()
        else Path(r"C:\VHDL_Project\ofdm-mlp-detector")
    )
    parser = argparse.ArgumentParser(description="Quantize Member 1 OFDM DNN to signed fixed-point.")
    parser.add_argument(
        "--checkpoint",
        default=str(repo_root / "results" / "paper_float_updates.npz"),
        help="Path to Member 1's float NPZ checkpoint.",
    )
    parser.add_argument(
        "--archive",
        default=str(repo_root / "data" / "H_dataset.zip"),
        help="Path to H_dataset.zip for validation calibration.",
    )
    parser.add_argument(
        "--out-dir",
        default=str(base_dir / "artifacts"),
        help="Output directory for quantized_model.npz and quantization_params.json.",
    )
    parser.add_argument("--weight-bits", type=int, default=16, choices=(8, 16))
    parser.add_argument("--act-bits", type=int, default=16)
    parser.add_argument("--bias-bits", type=int, default=32)
    parser.add_argument("--acc-bits", type=int, default=48)
    parser.add_argument("--margin", type=float, default=1.25)
    parser.add_argument("--calib-files", type=int, default=60)
    parser.add_argument("--calib-per-file", type=int, default=256)
    args = parser.parse_args()

    quantize_model(
        npz_path=args.checkpoint,
        archive_path=args.archive,
        out_dir=args.out_dir,
        act_bits=args.act_bits,
        weight_bits=args.weight_bits,
        bias_bits=args.bias_bits,
        acc_bits=args.acc_bits,
        act_margin=args.margin,
        calib_files=args.calib_files,
        calib_per_file=args.calib_per_file,
    )


if __name__ == "__main__":
    main()
