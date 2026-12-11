"""Member 2 - Fixed-Point BER Evaluation on Member 1's Test Channel Bank (evaluate_fixed.py).

Evaluates Float32 DNN, Fixed-Point 16-bit DNN, and LS receiver on the EXACT same
OFDM symbols drawn from Member 1's test channel bank (H_dataset files 301..400)
at SNR = 5, 10, 15, 20, 25 dB.

Before using the optional exact-integer BLAS GEMM acceleration for large sweeps,
the script asserts bit-for-bit identity (0 integer difference across all 128
accumulators) against pure int64 matrix multiplication.
"""

import argparse
import csv
import json
import time
from pathlib import Path
import numpy as np

from fixed_model import FixedPointDetector
from ofdm_sim import (
    DATA_BIT_MASK,
    float_forward_numpy,
    ls_detect_numpy,
    sample_channels_from_range,
    simulate_ofdm,
)
from quantize import load_member1_checkpoint


def evaluate_ber(
    quantized_npz,
    float_npz,
    archive_path,
    out_dir,
    per_file=500,
    batch_size=2048,
    verify_pure_int64=True,
):
    """Evaluate BER across all 100 test files (301..400) at 5, 10, 15, 20, 25 dB."""
    t0 = time.perf_counter()
    det = FixedPointDetector.from_npz(quantized_npz)
    config, metadata, weights_f, biases_f, _, ref_ber_1m, _ = load_member1_checkpoint(float_npz)

    test_start, test_end = config["testing_channel_files"]
    snr_list = [int(s) for s in config["snr_db"]]
    pilot_bits = config["pilot_bits"]

    print(f"[evaluate] Loading test channels from H_dataset/{test_start}..{test_end} ({per_file}/file)...")
    h_test, _ = sample_channels_from_range(
        archive_path=archive_path,
        file_start=test_start,
        file_end=test_end,
        per_file=per_file,
        seed=int(config["seed"]) + 202602,
    )
    n_symbols = len(h_test)
    n_data_bits = n_symbols * 112
    print(f"[evaluate] Loaded {n_symbols:,} disjoint test channels ({n_data_bits:,} data bits per SNR).")

    # Reference 1M-channel BER lookup from Member 1's NPZ
    ref_lookup = {}
    for row in ref_ber_1m:
        ref_lookup[(int(row["snr_db"]), str(row["detector"]))] = {
            "symbols": int(row["symbols"]),
            "bits": int(row["bits"]),
            "errors": int(row["errors"]),
            "ber": float(row["ber"]),
        }

    fixed_rows = []
    comp_rows = []
    verified_exact = False
    global_max_abs_acc = [0, 0, 0, 0]
    global_sat_counts = [0, 0, 0]

    for snr in snr_list:
        rng = np.random.default_rng(int(config["seed"]) + 100000 + snr)
        err_float = 0
        err_fixed = 0
        err_ls = 0
        err_fixed_all128 = 0
        diff_fixed_vs_float = 0
        snr_sat = [0, 0, 0]
        snr_max_acc = [0, 0, 0, 0]

        for begin in range(0, n_symbols, batch_size):
            stop = min(n_symbols, begin + batch_size)
            h_batch = h_test[begin:stop]
            x_f, bits_128 = simulate_ofdm(h_batch, snr, rng, pilot_bits, noise=True)
            true_data = bits_128[:, DATA_BIT_MASK]

            # 1. Float32 DNN
            logits_f, _ = float_forward_numpy(x_f, weights_f, biases_f)
            pred_f_data = (logits_f >= 0.0)[:, DATA_BIT_MASK].astype(np.uint8)
            err_float += int(np.count_nonzero(pred_f_data != true_data))

            # 2. Fixed-point 16-bit DNN
            x_q = det.quantize_input(x_f)

            if verify_pure_int64 and not verified_exact:
                check_n = min(128, len(x_q))
                res_pure = det.infer_int(x_q[:check_n], fast_exact_gemm=False)
                res_fast = det.infer_int(x_q[:check_n], fast_exact_gemm=True)
                if not np.array_equal(res_pure["logits_acc"], res_fast["logits_acc"]):
                    raise AssertionError("Exact-integer GEMM diverged from pure int64!")
                if not np.array_equal(res_pure["bits_112"], res_fast["bits_112"]):
                    raise AssertionError("Bit mismatch between pure int64 and exact GEMM!")
                verified_exact = True
                print("[evaluate] Verified 0-LSB bit-exact identity between pure int64 and exact GEMM.")

            res_q = det.infer_int(x_q, return_stats=True, fast_exact_gemm=True)
            pred_q_data = res_q["bits_112"]
            err_fixed += int(np.count_nonzero(pred_q_data != true_data))
            err_fixed_all128 += int(np.count_nonzero(res_q["bits_128"] != bits_128))
            diff_fixed_vs_float += int(np.count_nonzero(pred_q_data != pred_f_data))

            for k in range(3):
                snr_sat[k] += res_q["stats"]["saturation_counts_L0_L1_L2"][k]
                global_sat_counts[k] += res_q["stats"]["saturation_counts_L0_L1_L2"][k]
            for k in range(4):
                v = res_q["stats"]["max_abs_acc_L0_L1_L2_L3"][k]
                if v > snr_max_acc[k]:
                    snr_max_acc[k] = v
                if v > global_max_abs_acc[k]:
                    global_max_abs_acc[k] = v

            # 3. LS receiver
            pred_ls = ls_detect_numpy(x_f, pilot_bits)[:, DATA_BIT_MASK]
            err_ls += int(np.count_nonzero(pred_ls != true_data))

        ber_f = err_float / n_data_bits
        ber_q = err_fixed / n_data_bits
        ber_ls = err_ls / n_data_bits
        ber_q_all = err_fixed_all128 / (n_symbols * 128)
        diff_rate = diff_fixed_vs_float / n_data_bits

        ref_dnn = ref_lookup.get((snr, "DNN"), {})
        ref_ls = ref_lookup.get((snr, "LS"), {})

        fixed_rows.append({
            "snr_db": snr,
            "symbols": n_symbols,
            "data_bits": n_data_bits,
            "fixed16_errors": err_fixed,
            "fixed16_ber": ber_q,
            "fixed16_ber_all128": ber_q_all,
            "bit_diff_vs_float": diff_fixed_vs_float,
            "bit_agreement_vs_float_pct": 100.0 * (1.0 - diff_rate),
            "sat_L0": snr_sat[0],
            "sat_L1": snr_sat[1],
            "sat_L2": snr_sat[2],
        })

        comp_rows.append({
            "snr_db": snr,
            "symbols": n_symbols,
            "data_bits": n_data_bits,
            "float32_errors": err_float,
            "float32_ber": ber_f,
            "fixed16_errors": err_fixed,
            "fixed16_ber": ber_q,
            "delta_ber_fixed_minus_float": ber_q - ber_f,
            "bit_diff_vs_float": diff_fixed_vs_float,
            "ls_errors": err_ls,
            "ls_ber": ber_ls,
            "member1_1M_float32_ber": ref_dnn.get("ber", float("nan")),
            "member1_1M_ls_ber": ref_ls.get("ber", float("nan")),
        })

        print(
            f"  SNR {snr:2d} dB | Float32={ber_f:.6f} | Fixed16={ber_q:.6f} "
            f"(diff={diff_fixed_vs_float}/{n_data_bits} [{100*diff_rate:.4f}%]) | "
            f"LS={ber_ls:.6f} | M1_1M_Float={ref_dnn.get('ber', float('nan')):.6f} | sat={snr_sat}"
        )

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    fixed_csv = out_dir / "ber_fixed.csv"
    with fixed_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(fixed_rows[0].keys()))
        writer.writeheader()
        writer.writerows(fixed_rows)

    comp_csv = out_dir / "ber_comparison.csv"
    with comp_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(comp_rows[0].keys()))
        writer.writeheader()
        writer.writerows(comp_rows)

    observed_acc_bits = [
        int(np.ceil(np.log2(max(v, 1) + 1))) + 1 for v in global_max_abs_acc
    ]
    summary = {
        "source_model": config["name"],
        "test_channel_files": [int(test_start), int(test_end)],
        "symbols_per_snr": int(n_symbols),
        "data_bits_per_snr": int(n_data_bits),
        "total_data_bits_evaluated": int(n_data_bits * len(snr_list)),
        "elapsed_seconds": round(time.perf_counter() - t0, 2),
        "verified_pure_int64_bit_exact": verified_exact,
        "global_saturation_counts_L0_L1_L2": global_sat_counts,
        "global_max_abs_acc_L0_L1_L2_L3": global_max_abs_acc,
        "observed_signed_acc_bits_L0_L1_L2_L3": observed_acc_bits,
        "allocated_hw_acc_bits": det.acc_bits,
        "rows": comp_rows,
    }
    summary_json = out_dir / "ber_summary.json"
    summary_json.write_text(json.dumps(summary, indent=2), encoding="utf-8")

    print(f"\n[evaluate] Done in {summary['elapsed_seconds']}s.")
    print(f"[evaluate] Peak observed signed accumulator bits: {observed_acc_bits} (HW allocated: {det.acc_bits}b)")
    print(f"[evaluate] Total saturation events across {n_symbols * len(snr_list):,} symbols: {global_sat_counts}")
    print(f"[evaluate] Saved: {fixed_csv}, {comp_csv}, {summary_json}")
    return summary


def main():
    base_dir = Path(__file__).resolve().parent
    repo_root = (
        base_dir.parent
        if (base_dir.parent / "results").exists()
        else Path(r"C:\VHDL_Project\ofdm-mlp-detector")
    )
    parser = argparse.ArgumentParser(description="Evaluate fixed-point BER vs Float32 and LS.")
    parser.add_argument(
        "--quantized",
        default=str(base_dir / "artifacts" / "quantized_model.npz"),
    )
    parser.add_argument(
        "--checkpoint",
        default=str(repo_root / "results" / "paper_float_updates.npz"),
    )
    parser.add_argument(
        "--archive",
        default=str(repo_root / "data" / "H_dataset.zip"),
    )
    parser.add_argument(
        "--out-dir",
        default=str(base_dir / "reports"),
    )
    parser.add_argument(
        "--per-file",
        type=int,
        default=500,
        help="Test channels per file across files 301..400 (500 -> 50,000 symbols/SNR = 5.6M bits/SNR).",
    )
    parser.add_argument("--batch-size", type=int, default=2048)
    args = parser.parse_args()

    evaluate_ber(
        quantized_npz=args.quantized,
        float_npz=args.checkpoint,
        archive_path=args.archive,
        out_dir=args.out_dir,
        per_file=args.per_file,
        batch_size=args.batch_size,
    )


if __name__ == "__main__":
    main()
