"""Evaluate float MLP and circular pilot LS on identical held-out symbols."""

import argparse
import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import torch

from .config import SNR_DB
from .ofdm import ls_bits
from .train import Detector


def numpy_logits(x, weights):
    h = np.maximum(x @ weights["W1"].T + weights["b1"], 0)
    return h @ weights["W2"].T + weights["b2"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", default="artifacts")
    args = parser.parse_args()
    out = Path(args.artifacts)
    with np.load(out / "test_set.npz") as test, np.load(out / "weights_float.npz") as weights:
        x, bits, snrs = test["x"], test["bits"], test["snr_db"]
        assert x.shape[1] == 128 and bits.shape[1] == 112
        assert [weights[k].shape for k in ("W1", "b1", "W2", "b2")] == [
            (32, 128), (32,), (112, 32), (112,)]
        np_out = numpy_logits(x, weights)
    checkpoint = torch.load(out / "checkpoint.pt", map_location="cpu", weights_only=True)
    model = Detector()
    model.load_state_dict(checkpoint["state_dict"])
    model.eval()
    torch.set_num_threads(min(4, torch.get_num_threads()))
    with torch.no_grad():
        torch_out = np.concatenate([
            model(torch.from_numpy(chunk)).numpy()
            for chunk in np.array_split(x, max(1, int(np.ceil(len(x) / 256))))
        ])
    max_diff = float(np.max(np.abs(np_out - torch_out)))
    assert np.allclose(np_out, torch_out, rtol=1e-4, atol=1e-5), max_diff
    assert np.array_equal(np_out >= 0, torch_out >= 0)
    mlp = (np_out >= 0).astype(np.uint8)
    ls = ls_bits(x)
    rows = []
    for snr in SNR_DB:
        mask = snrs == snr
        for name, prediction in (("MLP_float", mlp), ("LS", ls)):
            errors = int(np.count_nonzero(prediction[mask] != bits[mask]))
            total = int(bits[mask].size)
            rows.append((snr, name, int(mask.sum()), total, errors, errors / total))
    with (out / "ber.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(("snr_db", "detector", "symbols", "bits", "errors", "ber"))
        writer.writerows(rows)
    for name, marker in (("MLP_float", "o"), ("LS", "s")):
        selected = [r for r in rows if r[1] == name]
        plt.semilogy([r[0] for r in selected], [max(r[5], 1 / r[3]) for r in selected],
                     marker=marker, label=name)
    plt.xlabel("SNR (dB)")
    plt.ylabel("Bit error rate")
    plt.grid(True, which="both", alpha=.3)
    plt.legend()
    plt.tight_layout()
    plt.savefig(out / "ber.png", dpi=160)
    print(f"NumPy / PyTorch maximum logit difference: {max_diff:.3g}")
    for row in rows:
        print(f"{row[0]:2d} dB {row[1]:9s} errors={row[4]:5d}/{row[3]} BER={row[5]:.5f}")


if __name__ == "__main__":
    main()
