"""Evaluate float MLP and circular pilot LS on identical held-out symbols."""

import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch

from .config import SNR_DB
from .ofdm import frame_ls_bits
from .model import Detector, SingleDetector, numpy_logits


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", default="artifacts")
    args = parser.parse_args()
    out = Path(args.artifacts)
    architecture = json.loads((out / 'run_config.json').read_text())['architecture']
    with np.load(out / "test_set.npz") as test, np.load(out / "weights_float.npz") as weights:
        x, bits, snrs = test["x"], test["bits"], test["snr_db"]
        assert x.shape[1] == 256 and bits.shape[1] == 112
        single = weights['W1'].ndim == 2
        for i, (inputs, outputs) in enumerate(zip(architecture[:-1],architecture[1:]),1):
            assert weights[f"W{i}"].shape == ((outputs,inputs) if single else (7,outputs,inputs))
            assert weights[f"b{i}"].shape == ((outputs,) if single else (7,outputs))
        np_out = numpy_logits(x, weights)
    checkpoint = torch.load(out / "checkpoint.pt", map_location="cpu", weights_only=True)
    model = SingleDetector() if single else Detector(architecture)
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    torch.set_num_threads(min(4, torch.get_num_threads()))
    with torch.no_grad():
        torch_out = np.concatenate([
            model.logits(torch.from_numpy(chunk)).numpy()
            for chunk in np.array_split(x, max(1, int(np.ceil(len(x) / 256))))
        ])
    max_diff = float(np.max(np.abs(np_out - torch_out)))
    assert np.allclose(np_out, torch_out, rtol=1e-4, atol=1e-5), max_diff
    assert np.array_equal(np_out >= 0, torch_out >= 0)
    mlp = (np_out >= 0).astype(np.uint8)
    ls = frame_ls_bits(x)
    rows = []
    for snr in SNR_DB:
        mask = snrs == snr
        for name, prediction in (("DNN", mlp), ("LS", ls)):
            errors = int(np.count_nonzero(prediction[mask] != bits[mask]))
            total = int(bits[mask].size)
            rows.append((snr, name, int(mask.sum()), total, errors, errors / total))
    with (out / "ber.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(("snr_db", "detector", "symbols", "bits", "errors", "ber"))
        writer.writerows(rows)
    plt.figure()
    for name, marker in (("DNN", "o"), ("LS", "s")):
        selected = [r for r in rows if r[1] == name]
        plt.semilogy([r[0] for r in selected], [max(r[5], 1 / r[3]) for r in selected],
                     marker=marker, label=name)
    with np.load(out / "demo_symbol.npz") as demo, np.load(out / "weights_float.npz") as weights:
        logits = numpy_logits(demo["x"][None,:], weights)[0]
        assert np.allclose(logits,demo["logits"],rtol=1e-4,atol=1e-5)
        assert np.array_equal(logits>=0,demo["mlp_bits"])
    plt.xlabel("SNR (dB)")
    plt.ylabel("Bit error rate")
    plt.grid(True, which="both", alpha=.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(out / "ber.png", dpi=160)
    plt.close()
    print(f"NumPy / PyTorch maximum logit difference: {max_diff:.3g}")
    for row in rows:
        print(f"{row[0]:2d} dB {row[1]:9s} errors={row[4]:5d}/{row[3]} BER={row[5]:.5f}")


if __name__ == "__main__":
    main()
