"""Member 2 - ROM & Verilog Test/Regression Vector Exporter (export_vectors.py).

Exports the complete handover dataset for Member 3 (Verilog RTL & Vivado XSim):
  1. `rom/`:
     - w0_rom.hex .. w3_rom.hex (signed 16-bit two's-complement hex, 1 word/line)
     - b0_rom.hex .. b3_rom.hex (signed 32-bit two's-complement hex, 1 word/line)
     - Ordering:
         * Shared layers (L0, L1): out_neuron (outer) -> in_idx (inner)
         * Branch layers (L2, L3): branch (outer) -> out_neuron (middle) -> in_idx (inner)
     - rom_manifest.json (full addressing, dimensions, Q-formats, SHA-256 hashes)
  2. `vectors/`:
     - vectors_input.hex        (128 signed 16-bit hex words per symbol, 1 word/line)
     - vectors_expected.txt     (112 expected data bits per symbol from fixed-point model)
     - vectors_expected_128.txt (128 expected raw output bits per symbol incl. pilots)
     - vectors_tx_bits.txt      (ground-truth transmitted 112 bits for BER symbols)
     - vectors_meta.json        (detailed description & diagnostics per symbol)
     - demo_trace.txt           (human-readable layer-by-layer trace for Symbol 0)
     - demo_trace.json          (machine-readable layer-by-layer trace for Symbol 0)
"""

import argparse
import hashlib
import json
from pathlib import Path
import numpy as np

from fixed_model import FixedPointDetector, int_to_twos_complement_hex
from ofdm_sim import (
    DATA_BIT_MASK,
    float_forward_numpy,
    sample_channels_from_range,
    simulate_ofdm,
)
from quantize import load_member1_checkpoint


def write_hex_rom(path, arr, bit_width):
    """Write an integer array flattened in C-order as 1 two's-complement hex word per line."""
    path = Path(path)
    flat = np.asarray(arr, dtype=np.int64).reshape(-1)
    mask = (1 << bit_width) - 1
    hex_digits = bit_width // 4
    lo = -(1 << (bit_width - 1))
    hi = (1 << (bit_width - 1)) - 1
    if int(flat.min()) < lo or int(flat.max()) > hi:
        raise ValueError(f"{path.name}: values [{flat.min()}, {flat.max()}] exceed signed {bit_width}-bit")
    lines = [f"{int(v) & mask:0{hex_digits}X}" for v in flat]
    content = "\n".join(lines) + "\n"
    path.write_text(content, encoding="ascii", newline="\n")
    sha256 = hashlib.sha256(path.read_bytes()).hexdigest()
    return len(lines), sha256


def export_roms(det, rom_dir):
    """Export all 4 weight ROMs and 4 bias ROMs plus rom_manifest.json."""
    rom_dir = Path(rom_dir)
    rom_dir.mkdir(parents=True, exist_ok=True)
    manifest_roms = []

    for i in range(4):
        ls = det.layers[i]
        w_bits = int(ls["weight_bits"])
        b_bits = int(ls["bias_bits"])

        w_file = f"w{i}_rom.hex"
        b_file = f"b{i}_rom.hex"

        w_depth, w_sha = write_hex_rom(rom_dir / w_file, det.W[i], w_bits)
        b_depth, b_sha = write_hex_rom(rom_dir / b_file, det.b[i], b_bits)

        if i < 2:
            w_order = "addr = out_neuron * fan_in + in_idx"
            b_order = "addr = out_neuron"
        else:
            w_order = "addr = (branch * fan_out + out_neuron) * fan_in + in_idx"
            b_order = "addr = branch * fan_out + out_neuron"

        manifest_roms.append({
            "layer_index": i,
            "layer_name": ls["name"],
            "kind": "weight",
            "filename": w_file,
            "shape": list(det.W[i].shape),
            "depth": w_depth,
            "word_bits": w_bits,
            "hex_digits": w_bits // 4,
            "q_format": ls["weight_q_format"],
            "addressing": w_order,
            "sha256": w_sha,
        })
        manifest_roms.append({
            "layer_index": i,
            "layer_name": ls["name"],
            "kind": "bias",
            "filename": b_file,
            "shape": list(det.b[i].shape),
            "depth": b_depth,
            "word_bits": b_bits,
            "hex_digits": b_bits // 4,
            "q_format": ls["bias_q_format"],
            "addressing": b_order,
            "sha256": b_sha,
        })
        print(f"[export] Wrote {w_file} ({w_depth:,} x {w_bits}b) and {b_file} ({b_depth:,} x {b_bits}b)")

    manifest = {
        "encoding": "signed two's complement uppercase hex, 1 word per line, no header",
        "total_weight_words": sum(r["depth"] for r in manifest_roms if r["kind"] == "weight"),
        "total_bias_words": sum(r["depth"] for r in manifest_roms if r["kind"] == "bias"),
        "roms": manifest_roms,
        "quantization_params": det.params,
    }
    manifest_path = rom_dir / "rom_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[export] Wrote ROM manifest -> {manifest_path}")
    return manifest


def bits_to_str(bits):
    return "".join("1" if int(b) else "0" for b in bits)


def build_test_and_regression_vectors(det, float_npz, archive_path):
    """Build 16 comprehensive test & regression symbols covering all edge cases."""
    config, _, weights_f, biases_f, demo, _, _ = load_member1_checkpoint(float_npz)
    pilot_bits = config["pilot_bits"]
    test_start, test_end = config["testing_channel_files"]

    # Sample a small pool of disjoint test channels (files 301..400) for realistic & boundary search
    h_pool, file_ids = sample_channels_from_range(
        archive_path=archive_path,
        file_start=test_start,
        file_end=test_end,
        per_file=20,  # 2,000 test channels across all 100 test files
        seed=int(config["seed"]) + 999001,
    )
    rng = np.random.default_rng(int(config["seed"]) + 999002)

    vectors = []

    def add_vector(name, category, x_q, snr_db=None, tx_bits_128=None, x_float=None, notes=""):
        x_q = np.asarray(x_q, dtype=np.int64).reshape(128)
        res = det.infer_int(x_q, return_stats=True)
        logits_acc = res["logits_acc"]
        data_logits = logits_acc[DATA_BIT_MASK]
        min_abs_acc = int(np.min(np.abs(data_logits)))
        min_idx = int(np.argmin(np.abs(data_logits)))
        min_val = int(data_logits[min_idx])

        f_match_112 = None
        if x_float is not None:
            f_log, _ = float_forward_numpy(x_float.reshape(1, 128), weights_f, biases_f)
            f_bits_112 = (f_log[0] >= 0.0)[DATA_BIT_MASK].astype(np.uint8)
            f_match_112 = int(np.sum(f_bits_112 == res["bits_112"]))

        tx_match_112 = None
        tx_bits_112 = None
        if tx_bits_128 is not None:
            tx_bits_112 = np.asarray(tx_bits_128, dtype=np.uint8).reshape(128)[DATA_BIT_MASK]
            tx_match_112 = int(np.sum(tx_bits_112 == res["bits_112"]))

        vectors.append({
            "index": len(vectors),
            "name": name,
            "category": category,
            "snr_db": snr_db,
            "x_q": x_q,
            "bits_112": res["bits_112"],
            "bits_128": res["bits_128"],
            "tx_bits_112": tx_bits_112,
            "logits_acc": logits_acc,
            "stats": res["stats"],
            "min_abs_data_logit_acc": min_abs_acc,
            "closest_zero_data_bit_idx": min_idx,
            "closest_zero_data_logit_acc": min_val,
            "neg_input_count": int(np.count_nonzero(x_q < 0)),
            "neg_logit_count": int(np.count_nonzero(logits_acc < 0)),
            "match_vs_float_112": f_match_112,
            "match_vs_tx_112": tx_match_112,
            "notes": notes,
        })

    # ------------------------------------------------------------------
    # Symbol 0: Official Member 1 Demo Vector (h = [1], noiseless)
    # ------------------------------------------------------------------
    demo_x = demo["demo_x"][0]
    demo_bits = (demo["demo_bits"][0] >= 0.5).astype(np.uint8)
    add_vector(
        name="demo_h1_noiseless",
        category="demo",
        x_q=det.quantize_input(demo_x),
        snr_db="inf",
        tx_bits_128=demo_bits,
        x_float=demo_x,
        notes="Member 1 demo_x (h=[1], noiseless). Full intermediate layer trace provided in demo_trace.txt/json.",
    )

    # ------------------------------------------------------------------
    # Symbols 1..5: Real OFDM test frames at SNR = 5, 10, 15, 20, 25 dB
    # ------------------------------------------------------------------
    for k, snr in enumerate([5, 10, 15, 20, 25]):
        ch = h_pool[k * 100 : k * 100 + 1]
        xf, b128 = simulate_ofdm(ch, snr, rng, pilot_bits, noise=True)
        add_vector(
            name=f"ofdm_test_snr{snr}dB",
            category="ofdm_test",
            x_q=det.quantize_input(xf[0]),
            snr_db=snr,
            tx_bits_128=b128[0],
            x_float=xf[0],
            notes=f"Real OFDM symbol from test file H_dataset/{int(file_ids[k*100])}.txt at SNR={snr} dB.",
        )

    # ------------------------------------------------------------------
    # Symbols 6..7: Negative value & signed minimum (-32768) corner cases
    # ------------------------------------------------------------------
    # Symbol 6: Strongly negative I/Q OFDM-like vector (all inputs <= 0)
    xf_neg_base, _ = simulate_ofdm(h_pool[600:601], 10, rng, pilot_bits, noise=True)
    xq_all_neg = -np.abs(det.quantize_input(xf_neg_base[0])) - 1
    xq_all_neg = np.clip(xq_all_neg, -32768, -1)
    add_vector(
        name="regression_all_negative_inputs",
        category="negative",
        x_q=xq_all_neg,
        notes="All 128 inputs strictly negative; stresses two's-complement sign extension and negative MACs.",
    )

    # Symbol 7: Extreme signed 16-bit minimum (-32768 = 0x8000) mixed with small signed values
    xq_min_corner = np.zeros(128, dtype=np.int64)
    for j in range(128):
        if j % 8 == 0:
            xq_min_corner[j] = -32768  # 0x8000 exact min int16
        elif j % 8 == 1:
            xq_min_corner[j] = -1      # 0xFFFF
        elif j % 8 == 2:
            xq_min_corner[j] = 1       # 0x0001
        elif j % 8 == 3:
            xq_min_corner[j] = 32767   # 0x7FFF exact max int16
        else:
            xq_min_corner[j] = -((j * 173) % 4096) - 1
    add_vector(
        name="regression_int16_min_max_corner",
        category="negative_corner",
        x_q=xq_min_corner,
        notes="Includes exact int16 extremes -32768 (0x8000), -1 (0xFFFF), +1 (0x0001), +32767 (0x7FFF).",
    )

    # ------------------------------------------------------------------
    # Symbols 8..10: Near-threshold decision boundary cases (logit ≈ 0)
    # ------------------------------------------------------------------
    # Search 1,000 real 5 dB OFDM test frames for tightest positive and negative margins near 0
    xf_search, b_search = simulate_ofdm(h_pool[700:1700], 5, rng, pilot_bits, noise=True)
    xq_search = det.quantize_input(xf_search)
    res_search = det.infer_int(xq_search, fast_exact_gemm=True)
    data_logs = res_search["logits_acc"][:, DATA_BIT_MASK]

    # Best frame with smallest non-negative data logit (>= 0)
    pos_masked = np.where(data_logs >= 0, data_logs, np.iinfo(np.int64).max)
    best_pos_frame = int(np.argmin(pos_masked.min(axis=1)))
    best_pos_margin = int(pos_masked[best_pos_frame].min())

    # Best frame with smallest-magnitude negative data logit (< 0)
    neg_masked = np.where(data_logs < 0, -data_logs, np.iinfo(np.int64).max)
    best_neg_frame = int(np.argmin(neg_masked.min(axis=1)))
    best_neg_margin = -int(neg_masked[best_neg_frame].min())

    # Best frame with BOTH a tiny positive and tiny negative logit in the same symbol
    both_score = pos_masked.min(axis=1) + neg_masked.min(axis=1)
    best_both_frame = int(np.argmin(both_score))

    add_vector(
        name="regression_near_zero_positive",
        category="near_threshold",
        x_q=xq_search[best_pos_frame],
        snr_db=5,
        tx_bits_128=b_search[best_pos_frame],
        x_float=xf_search[best_pos_frame],
        notes=f"Real 5 dB OFDM frame with razor-thin non-negative logit acc={best_pos_margin} (>= 0 -> bit 1).",
    )
    add_vector(
        name="regression_near_zero_negative",
        category="near_threshold",
        x_q=xq_search[best_neg_frame],
        snr_db=5,
        tx_bits_128=b_search[best_neg_frame],
        x_float=xf_search[best_neg_frame],
        notes=f"Real 5 dB OFDM frame with razor-thin negative logit acc={best_neg_margin} (< 0 -> bit 0).",
    )
    add_vector(
        name="regression_near_zero_both_sides",
        category="near_threshold",
        x_q=xq_search[best_both_frame],
        snr_db=5,
        tx_bits_128=b_search[best_both_frame],
        x_float=xf_search[best_both_frame],
        notes="Real 5 dB OFDM frame containing very small positive AND very small negative logits simultaneously.",
    )

    # ------------------------------------------------------------------
    # Symbols 11..13: Saturation / Clipping Stress Cases (L0, L1, L2)
    # ------------------------------------------------------------------
    # Symbol 11: High-amplitude scaled OFDM frame (5x input gain -> hits L0/L1/L2 saturation!)
    xf_hi, _ = simulate_ofdm(h_pool[1750:1751], 20, rng, pilot_bits, noise=True)
    xq_sat1 = det.quantize_input(xf_hi[0] * 6.0)
    add_vector(
        name="regression_saturation_scaled_ofdm",
        category="saturation",
        x_q=xq_sat1,
        notes="6x amplified OFDM input triggering input clipping AND hidden-layer saturation to +32767 (0x7FFF).",
    )

    # Symbol 12: Aligned with top-magnitude W0 neuron signs at max int16 amplitude -> guarantees L0/L1/L2 sat
    sign_pat = np.where(det.W[0][0] >= 0, 32767, -32768)
    add_vector(
        name="regression_saturation_max_aligned",
        category="saturation",
        x_q=sign_pat,
        notes="Max-amplitude (+/-32767/-32768) input aligned to W0[0] signs to guarantee heavy L0/L1/L2 saturation.",
    )

    # Symbol 13: Alternating +/-28000 pattern triggering both saturation and large negative pre-ReLU clamps
    xq_alt = np.array([28000 if (j % 2 == 0) else -28000 for j in range(128)], dtype=np.int64)
    add_vector(
        name="regression_saturation_alternating",
        category="saturation",
        x_q=xq_alt,
        notes="Alternating +28000/-28000 pattern exercising saturation clamp and ReLU zeroing simultaneously.",
    )

    # ------------------------------------------------------------------
    # Symbol 14: All-zero input (pure bias propagation sanity check)
    # ------------------------------------------------------------------
    add_vector(
        name="regression_all_zero_bias_check",
        category="sanity",
        x_q=np.zeros(128, dtype=np.int64),
        notes="All 128 I/Q inputs = 0x0000; verifies bias ROM loading, shift/rounding, and ReLU with zero MAC terms.",
    )

    # ------------------------------------------------------------------
    # Symbol 15: Asymmetric ramp (catches any I/Q index or ROM address ordering bug)
    # ------------------------------------------------------------------
    xq_ramp = np.array([(j - 64) * 64 for j in range(128)], dtype=np.int64)
    add_vector(
        name="regression_asymmetric_ramp_order",
        category="index_order",
        x_q=xq_ramp,
        notes="Strictly increasing signed ramp -4096..+4032; catches any input/ROM/branch indexing bug in Verilog.",
    )

    return vectors


def export_vectors_and_trace(det, vectors, vec_dir, float_demo_logits):
    """Write vectors_input.hex, vectors_expected.txt, tx bits, metadata, and demo trace."""
    vec_dir = Path(vec_dir)
    vec_dir.mkdir(parents=True, exist_ok=True)

    # 1. vectors_input.hex: 128 lines per symbol, 4-char uppercase hex
    in_lines = []
    for v in vectors:
        for val in v["x_q"]:
            in_lines.append(int_to_twos_complement_hex(val, 16))
    (vec_dir / "vectors_input.hex").write_text("\n".join(in_lines) + "\n", encoding="ascii", newline="\n")

    # 2. vectors_expected.txt: 1 line per symbol, 112 bits ('0'/'1')
    exp112_lines = [bits_to_str(v["bits_112"]) for v in vectors]
    (vec_dir / "vectors_expected.txt").write_text("\n".join(exp112_lines) + "\n", encoding="ascii", newline="\n")

    # 3. vectors_expected_128.txt: 1 line per symbol, 128 bits ('0'/'1')
    exp128_lines = [bits_to_str(v["bits_128"]) for v in vectors]
    (vec_dir / "vectors_expected_128.txt").write_text("\n".join(exp128_lines) + "\n", encoding="ascii", newline="\n")

    # 4. vectors_tx_bits.txt: separate ground-truth TX bits for BER calculation
    tx_lines = ["# sym_index category snr_db has_tx_bits tx_bits_112"]
    for v in vectors:
        if v["tx_bits_112"] is not None:
            tx_lines.append(
                f"{v['index']} {v['category']} {v['snr_db']} 1 {bits_to_str(v['tx_bits_112'])}"
            )
        else:
            tx_lines.append(f"{v['index']} {v['category']} synthetic 0 {'-' * 112}")
    (vec_dir / "vectors_tx_bits.txt").write_text("\n".join(tx_lines) + "\n", encoding="ascii", newline="\n")

    # 5. vectors_meta.json
    meta_out = {
        "num_symbols": len(vectors),
        "input_words_per_symbol": 128,
        "input_word_bits": 16,
        "input_q_format": det.arith["input_q_format"],
        "expected_data_bits_per_symbol": 112,
        "expected_all_bits_per_symbol": 128,
        "vectors": [
            {
                "index": v["index"],
                "name": v["name"],
                "category": v["category"],
                "snr_db": v["snr_db"],
                "input_hex_line_start_1based": v["index"] * 128 + 1,
                "input_hex_line_end_1based": (v["index"] + 1) * 128,
                "expected_line_1based": v["index"] + 1,
                "neg_input_count": v["neg_input_count"],
                "neg_logit_count": v["neg_logit_count"],
                "closest_zero_data_bit_idx": v["closest_zero_data_bit_idx"],
                "closest_zero_data_logit_acc": v["closest_zero_data_logit_acc"],
                "saturation_counts_L0_L1_L2": v["stats"]["saturation_counts_L0_L1_L2"],
                "max_abs_acc_L0_L1_L2_L3": v["stats"]["max_abs_acc_L0_L1_L2_L3"],
                "match_vs_float_112": v["match_vs_float_112"],
                "match_vs_tx_112": v["match_vs_tx_112"],
                "notes": v["notes"],
            }
            for v in vectors
        ],
    }
    (vec_dir / "vectors_meta.json").write_text(json.dumps(meta_out, indent=2), encoding="utf-8")

    # 6. Full layer-by-layer trace for Symbol 0 (demo_x)
    tr = det.infer_single_trace(vectors[0]["x_q"])
    f_acc3 = int(det.layers[3]["acc_frac_bits"])

    trace_json = {
        "symbol_index": 0,
        "name": vectors[0]["name"],
        "input_q": [int(v) for v in tr["input_q"]],
        "input_hex": [int_to_twos_complement_hex(v, 16) for v in tr["input_q"]],
        "L0": {
            "acc": [int(v) for v in tr["layers"]["L0"]["acc"]],
            "acc_hex48": [int_to_twos_complement_hex(v, 48) for v in tr["layers"]["L0"]["acc"]],
            "act": [int(v) for v in tr["layers"]["L0"]["act"]],
            "act_hex16": [int_to_twos_complement_hex(v, 16) for v in tr["layers"]["L0"]["act"]],
        },
        "L1": {
            "acc": [int(v) for v in tr["layers"]["L1"]["acc"]],
            "acc_hex48": [int_to_twos_complement_hex(v, 48) for v in tr["layers"]["L1"]["acc"]],
            "act": [int(v) for v in tr["layers"]["L1"]["act"]],
            "act_hex16": [int_to_twos_complement_hex(v, 16) for v in tr["layers"]["L1"]["act"]],
        },
        "L2": {
            "acc": [[int(v) for v in row] for row in tr["layers"]["L2"]["acc"]],
            "act": [[int(v) for v in row] for row in tr["layers"]["L2"]["act"]],
            "act_hex16": [
                [int_to_twos_complement_hex(v, 16) for v in row]
                for row in tr["layers"]["L2"]["act"]
            ],
        },
        "L3": {
            "acc_128": [int(v) for v in tr["layers"]["L3"]["logits_128"]],
            "acc_hex48_128": [
                int_to_twos_complement_hex(v, 48) for v in tr["layers"]["L3"]["logits_128"]
            ],
            "logit_fixed_float_128": [
                float(v) / float(1 << f_acc3) for v in tr["layers"]["L3"]["logits_128"]
            ],
            "logit_float32_ref_128": [float(v) for v in float_demo_logits],
        },
        "bits_128": bits_to_str(tr["bits_128"]),
        "bits_112": bits_to_str(tr["bits_112"]),
    }
    (vec_dir / "demo_trace.json").write_text(json.dumps(trace_json, indent=2), encoding="utf-8")

    # Human-readable demo_trace.txt for Member 3 Vivado XSim debugging
    txt = []
    txt.append("================================================================================")
    txt.append("DEMO SYMBOL (Symbol 0: demo_h1_noiseless) - LAYER-BY-LAYER FIXED-POINT TRACE")
    txt.append("Use this file to pinpoint the exact layer/branch/neuron if Verilog testbench fails.")
    txt.append("================================================================================")
    txt.append("")
    txt.append("[INPUT x_q] (128 x signed 16-bit Q4.12, interleaved Re(Y_k), Im(Y_k))")
    for k in range(64):
        re_v = int(tr["input_q"][2 * k])
        im_v = int(tr["input_q"][2 * k + 1])
        txt.append(
            f"  bin {k:2d}: Re={re_v:6d} (0x{int_to_twos_complement_hex(re_v,16)})  "
            f"Im={im_v:6d} (0x{int_to_twos_complement_hex(im_v,16)})"
        )
    txt.append("")
    txt.append("[LAYER 0: Shared 128 -> 600] (acc Q22.26 48b, shift=15, act Q5.11 16b)")
    for n in range(600):
        ac = int(tr["layers"]["L0"]["acc"][n])
        av = int(tr["layers"]["L0"]["act"][n])
        txt.append(
            f"  L0[{n:3d}]: acc={ac:15d} (0x{int_to_twos_complement_hex(ac,48)}) -> "
            f"act={av:5d} (0x{int_to_twos_complement_hex(av,16)})"
        )
    txt.append("")
    txt.append("[LAYER 1: Shared 600 -> 304] (acc Q23.25 48b, shift=16, act Q7.9 16b)")
    for n in range(304):
        ac = int(tr["layers"]["L1"]["acc"][n])
        av = int(tr["layers"]["L1"]["act"][n])
        txt.append(
            f"  L1[{n:3d}]: acc={ac:15d} (0x{int_to_twos_complement_hex(ac,48)}) -> "
            f"act={av:5d} (0x{int_to_twos_complement_hex(av,16)})"
        )
    txt.append("")
    txt.append("[LAYER 2: 8 Branches x (304 -> 120)] (acc Q26.22 48b, shift=15, act Q9.7 16b)")
    for br in range(8):
        for n in range(120):
            ac = int(tr["layers"]["L2"]["acc"][br, n])
            av = int(tr["layers"]["L2"]["act"][br, n])
            txt.append(
                f"  L2[br={br}, n={n:3d}]: acc={ac:15d} (0x{int_to_twos_complement_hex(ac,48)}) -> "
                f"act={av:5d} (0x{int_to_twos_complement_hex(av,16)})"
            )
    txt.append("")
    txt.append("[LAYER 3: 8 Branches x (120 -> 16) LOGITS & DECISIONS] (acc Q26.22 48b, bit = acc >= 0)")
    data_idx = 0
    for g in range(128):
        br = g // 16
        loc = g % 16
        bin_idx = g // 2
        iq = "I" if (g % 2 == 0) else "Q"
        is_data = bool(DATA_BIT_MASK[g])
        ac = int(tr["layers"]["L3"]["logits_128"][g])
        bit_v = int(tr["bits_128"][g])
        f_fx = ac / float(1 << f_acc3)
        f_ref = float(float_demo_logits[g])
        tag = f"DATA[{data_idx:3d}]" if is_data else "PILOT    "
        if is_data:
            data_idx += 1
        txt.append(
            f"  out[{g:3d}] (br={br} loc={loc:2d} bin={bin_idx:2d}.{iq} {tag}): "
            f"acc={ac:15d} (0x{int_to_twos_complement_hex(ac,48)}) "
            f"fx={f_fx:9.4f} f32={f_ref:9.4f} -> bit={bit_v}"
        )
    txt.append("")
    txt.append(f"EXPECTED_112_DATA_BITS: {bits_to_str(tr['bits_112'])}")
    txt.append(f"EXPECTED_128_ALL_BITS : {bits_to_str(tr['bits_128'])}")
    (vec_dir / "demo_trace.txt").write_text("\n".join(txt) + "\n", encoding="ascii", newline="\n")

    print(f"[export] Wrote {len(vectors)} test/regression symbols -> {vec_dir}")
    print(f"{'Idx':>3s} | {'Name':34s} | {'Cat':15s} | {'NegIn':>5s} | {'Min|Logit|':>11s} | {'Sat L0/1/2':>13s} | {'vsF32':>6s}")
    print("-" * 102)
    for v in vectors:
        sat_str = "/".join(str(s) for s in v["stats"]["saturation_counts_L0_L1_L2"])
        vs_f = f"{v['match_vs_float_112']}/112" if v["match_vs_float_112"] is not None else "  -   "
        print(
            f"{v['index']:3d} | {v['name']:34s} | {v['category']:15s} | "
            f"{v['neg_input_count']:5d} | {v['closest_zero_data_logit_acc']:11d} | {sat_str:>13s} | {vs_f:>6s}"
        )


def main():
    base_dir = Path(__file__).resolve().parent
    repo_root = (
        base_dir.parent
        if (base_dir.parent / "results").exists()
        else Path(r"C:\VHDL_Project\ofdm-mlp-detector")
    )
    parser = argparse.ArgumentParser(description="Export Verilog ROM hex files and test/regression vectors.")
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
        "--rom-dir",
        default=str(base_dir / "rom"),
    )
    parser.add_argument(
        "--vec-dir",
        default=str(base_dir / "vectors"),
    )
    args = parser.parse_args()

    det = FixedPointDetector.from_npz(args.quantized)
    with np.load(args.quantized, allow_pickle=False) as z:
        float_demo_logits = z["demo_logits_float"][0]

    export_roms(det, args.rom_dir)
    vectors = build_test_and_regression_vectors(det, args.checkpoint, args.archive)
    export_vectors_and_trace(det, vectors, args.vec_dir, float_demo_logits)


if __name__ == "__main__":
    main()
