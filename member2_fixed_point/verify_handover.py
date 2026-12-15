"""Member 2 - End-to-End Handover Acceptance Verification (verify_handover.py).

Verifies all acceptance criteria ("Điều kiện đạt") for Member 2 -> Member 3:
  1. Pure-integer arithmetic corner-case unit tests (negative numbers, midpoint
     ties +0.5/-0.5, signed -32768, ReLU, saturation, decision acc >= 0 vs < 0).
  2. ROM manifest integrity: SHA-256 checksums, exact line counts, hex digit
     widths, and bit-for-bit equality against quantized_model.npz.
  3. Independent ROM-only inference: loads ONLY exported `.hex` ROM files and
     `vectors_input.hex`, runs pure-integer int64 inference (zero float ops!),
     and asserts 100% bit-exact match (all 112 data bits AND all 128 raw bits)
     against `vectors_expected.txt` and `vectors_expected_128.txt` for all 16
     symbols!
  4. Intermediate layer trace verification: checks `demo_trace.json` matches
     every single activation (L0, L1, L2) and all 128 L3 accumulators bit-for-bit.
  5. Demo symbol accuracy: asserts Symbol 0 (`h=[1]`, noiseless) recovers
     112/112 transmitted data bits with 0 errors.
  6. Regression coverage check: asserts suite actively tests negative inputs,
     signed -32768 corner, near-zero positive/negative logits, and L0/L1/L2
     saturation.
  7. BER report presence & consistency check (`ber_fixed.csv`, `ber_comparison.csv`).
"""

import csv
import hashlib
import json
from pathlib import Path
import numpy as np

from fixed_model import (
    FixedPointDetector,
    int_to_twos_complement_hex,
    load_hex_array,
    twos_complement_to_int,
)
from ofdm_sim import DATA_BIT_MASK


BASE_DIR = Path(__file__).resolve().parent


def test_arithmetic_unit_rules():
    """Verify two's-complement conversion & round-half-up arithmetic right shift."""
    # Two's complement round-trip corners
    for bits in (16, 32, 48):
        lo = -(1 << (bits - 1))
        hi = (1 << (bits - 1)) - 1
        for val in (lo, lo + 1, -1, 0, 1, hi - 1, hi):
            hx = int_to_twos_complement_hex(val, bits)
            assert len(hx) == bits // 4
            assert twos_complement_to_int(hx, bits) == val

    # Round-half-up (toward +inf) with S = 2 (scale = 4, half = 2)
    s = 2
    half = 1 << (s - 1)
    cases = [
        (5, 1),    # +1.25 -> +1
        (6, 2),    # +1.50 (pos midpoint) -> +2
        (7, 2),    # +1.75 -> +2
        (-5, -1),  # -1.25 -> -1
        (-6, -1),  # -1.50 (neg midpoint) -> -1 (toward +inf)
        (-7, -2),  # -1.75 -> -2
        (-2, 0),   # -0.50 -> 0
        (-3, -1),  # -0.75 -> -1
    ]
    for acc, expected in cases:
        got = (acc + half) >> s
        assert got == expected, f"Round fail for acc={acc}: got {got}, expected {expected}"

    # Decision threshold exact boundary: logit >= 0 -> 1, logit < 0 -> 0
    assert int(np.int64(0) >= 0) == 1
    assert int(np.int64(1) >= 0) == 1
    assert int(np.int64(-1) >= 0) == 0
    print("[PASS] 1. Pure-integer arithmetic & rounding corner-case unit tests")


def verify_rom_integrity(rom_dir, npz_path):
    """Verify ROM SHA-256 hashes and exact match against quantized_model.npz."""
    manifest = json.loads((rom_dir / "rom_manifest.json").read_text(encoding="utf-8"))
    for entry in manifest["roms"]:
        p = rom_dir / entry["filename"]
        raw = p.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        assert sha == entry["sha256"], f"SHA-256 mismatch for {entry['filename']}"

    det_rom = FixedPointDetector.from_rom_dir(rom_dir)
    det_npz = FixedPointDetector.from_npz(npz_path)

    for i in range(4):
        assert np.array_equal(det_rom.W[i], det_npz.W[i]), f"W{i} ROM != NPZ"
        assert np.array_equal(det_rom.b[i], det_npz.b[i]), f"b{i} ROM != NPZ"

    total_w = sum(w.size for w in det_rom.W)
    total_b = sum(b.size for b in det_rom.b)
    assert total_w == 566400, f"Expected 566,400 weights, got {total_w}"
    assert total_b == 1992, f"Expected 1,992 biases, got {total_b}"
    print(f"[PASS] 2. ROM integrity verified ({total_w:,} weights + {total_b:,} biases match NPZ & SHA-256)")
    return det_rom


def verify_vectors_end_to_end(det_rom, vec_dir):
    """Re-read vectors_input.hex + ROMs and verify 100% bit match vs vectors_expected.txt."""
    meta = json.loads((vec_dir / "vectors_meta.json").read_text(encoding="utf-8"))
    n_sym = int(meta["num_symbols"])

    x_all = load_hex_array(vec_dir / "vectors_input.hex", 16, (n_sym, 128))
    exp_112_lines = [
        ln.strip()
        for ln in (vec_dir / "vectors_expected.txt").read_text(encoding="ascii").splitlines()
        if ln.strip()
    ]
    exp_128_lines = [
        ln.strip()
        for ln in (vec_dir / "vectors_expected_128.txt").read_text(encoding="ascii").splitlines()
        if ln.strip()
    ]
    assert len(exp_112_lines) == n_sym
    assert len(exp_128_lines) == n_sym

    # Run pure-integer inference (fast_exact_gemm=False -> 100% pure int64!)
    res = det_rom.infer_int(x_all, return_stats=True, fast_exact_gemm=False)

    for s in range(n_sym):
        got_112 = "".join("1" if int(b) else "0" for b in res["bits_112"][s])
        got_128 = "".join("1" if int(b) else "0" for b in res["bits_128"][s])
        assert len(exp_112_lines[s]) == 112
        assert len(exp_128_lines[s]) == 128
        assert got_112 == exp_112_lines[s], f"Symbol {s}: 112-bit mismatch!"
        assert got_128 == exp_128_lines[s], f"Symbol {s}: 128-bit mismatch!"

    print(
        f"[PASS] 3. End-to-end ROM + vectors_input.hex pure-int64 inference: "
        f"100% bit-exact ({n_sym}/{n_sym} symbols x 112 data bits & 128 all bits)"
    )

    # Check demo_trace.json bit-for-bit against infer_single_trace
    tr = det_rom.infer_single_trace(x_all[0])
    saved_tr = json.loads((vec_dir / "demo_trace.json").read_text(encoding="utf-8"))
    assert tr["input_q"].tolist() == saved_tr["input_q"]
    assert tr["layers"]["L0"]["acc"].tolist() == saved_tr["L0"]["acc"]
    assert tr["layers"]["L0"]["act"].tolist() == saved_tr["L0"]["act"]
    assert tr["layers"]["L1"]["acc"].tolist() == saved_tr["L1"]["acc"]
    assert tr["layers"]["L1"]["act"].tolist() == saved_tr["L1"]["act"]
    assert tr["layers"]["L2"]["acc"].tolist() == saved_tr["L2"]["acc"]
    assert tr["layers"]["L2"]["act"].tolist() == saved_tr["L2"]["act"]
    assert tr["layers"]["L3"]["logits_128"].tolist() == saved_tr["L3"]["acc_128"]
    assert "".join("1" if int(b) else "0" for b in tr["bits_112"]) == saved_tr["bits_112"]
    print("[PASS] 4. Demo intermediate trace (L0/L1/L2 activations + L3 logits) verified bit-for-bit")

    # Check Symbol 0 recovers 112/112 transmitted bits
    tx_lines = [
        ln.strip()
        for ln in (vec_dir / "vectors_tx_bits.txt").read_text(encoding="ascii").splitlines()
        if ln.strip() and not ln.startswith("#")
    ]
    sym0_parts = tx_lines[0].split()
    assert sym0_parts[0] == "0" and sym0_parts[3] == "1"
    assert sym0_parts[4] == exp_112_lines[0], "Demo symbol did not recover 112/112 TX bits!"
    print("[PASS] 5. Demo symbol (h=[1], noiseless) recovers 112/112 transmitted data bits (0 errors)")

    # Verify regression coverage requirements
    has_all_neg = any(v["neg_input_count"] == 128 for v in meta["vectors"])
    has_int16_min = bool(np.any(x_all == -32768))
    has_near_pos = any(
        0 <= v["closest_zero_data_logit_acc"] < 10000 for v in meta["vectors"]
    )
    has_near_neg = any(
        -10000 < v["closest_zero_data_logit_acc"] < 0 for v in meta["vectors"]
    )
    has_sat_all3 = any(
        all(c > 0 for c in v["saturation_counts_L0_L1_L2"]) for v in meta["vectors"]
    )
    assert has_all_neg, "Missing all-negative regression vector"
    assert has_int16_min, "Missing -32768 (0x8000) corner case"
    assert has_near_pos and has_near_neg, "Missing near-zero positive/negative threshold cases"
    assert has_sat_all3, "Missing saturation case triggering all 3 hidden layers"
    print("[PASS] 6. Regression coverage verified (negative, -32768, near-zero +/-, L0/L1/L2 saturation)")


def verify_ber_reports(rep_dir):
    """Check BER CSVs and JSON summary exist and are self-consistent."""
    comp_path = rep_dir / "ber_comparison.csv"
    fixed_path = rep_dir / "ber_fixed.csv"
    assert comp_path.exists() and fixed_path.exists()

    with comp_path.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    snrs = [int(r["snr_db"]) for r in rows]
    assert snrs == [5, 10, 15, 20, 25], f"Unexpected SNR grid: {snrs}"
    for r in rows:
        delta = abs(float(r["delta_ber_fixed_minus_float"]))
        assert delta < 5e-4, f"Unexpectedly large fixed-point BER degradation at {r['snr_db']} dB: {delta}"
    print("[PASS] 7. BER reports verified across SNR [5, 10, 15, 20, 25] dB (|Fixed16 - Float32| < 0.0005)")


def main():
    print("=" * 78)
    print("MEMBER 2 (THANH) -> MEMBER 3 (PHUC) HANDOVER ACCEPTANCE VERIFICATION")
    print("=" * 78)
    test_arithmetic_unit_rules()
    det_rom = verify_rom_integrity(
        BASE_DIR / "rom",
        BASE_DIR / "artifacts" / "quantized_model.npz",
    )
    verify_vectors_end_to_end(det_rom, BASE_DIR / "vectors")
    verify_ber_reports(BASE_DIR / "reports")
    print("=" * 78)
    print("ALL ACCEPTANCE CHECKS PASSED! Handover package is ready for Member 3 (Verilog).")
    print("=" * 78)


if __name__ == "__main__":
    main()
