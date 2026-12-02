"""Train the 128→32→112 float MLP and export its weights."""

import argparse
import csv
from pathlib import Path

import numpy as np
import torch
from torch import nn

from .config import SEED, SNR_DB
from .dataset import load_channels, make_symbols, save_test_set
from .ofdm import ls_bits, receive


class Detector(nn.Module):
    def __init__(self):
        super().__init__()
        self.fc1 = nn.Linear(128, 32)
        self.fc2 = nn.Linear(32, 112)

    def forward(self, x):
        return self.fc2(torch.relu(self.fc1(x)))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", default="data/H_dataset.zip")
    parser.add_argument("--out", default="artifacts")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--symbols-per-snr", type=int, default=1200)
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(SEED)
    torch.set_num_threads(min(4, torch.get_num_threads()))
    np.random.seed(SEED)
    train_h, train_ids, _ = load_channels(args.archive, "train")
    val_h, val_ids, _ = load_channels(args.archive, "validation")
    val_x, val_bits, _, _ = make_symbols(val_h, val_ids, 200, SEED + 20)
    save_test_set(args.archive, out / "test_set.npz")

    demo_rng = np.random.default_rng(SEED + 10)
    demo_bits = demo_rng.integers(0, 2, size=(1, 112), dtype=np.uint8)
    demo_x = receive(demo_bits, np.array([1 + 0j]), 30, demo_rng, noise=False)
    assert np.array_equal(ls_bits(demo_x), demo_bits)
    np.savez_compressed(out / "demo_symbol.npz", x=demo_x[0], bits=demo_bits[0],
                        channel=np.array([1 + 0j]), noise=False)
    print("Demo h=[1], no noise: LS recovered all 112 bits", flush=True)

    model = Detector()
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    criterion = nn.BCEWithLogitsLoss()
    val_xt = torch.from_numpy(val_x)
    val_yt = torch.from_numpy(val_bits.astype(np.float32))
    best = float("inf")
    best_epoch = 0
    with (out / "training.csv").open("w", newline="") as log:
        writer = csv.writer(log)
        writer.writerow(["epoch", "train_loss", "validation_loss"])
        for epoch in range(1, args.epochs + 1):
            x, bits, _, _ = make_symbols(
                train_h, train_ids, args.symbols_per_snr, SEED + 100 + epoch)
            order = np.random.default_rng(SEED + 200 + epoch).permutation(len(x))
            x = torch.from_numpy(x)
            y = torch.from_numpy(bits.astype(np.float32))
            model.train()
            losses = []
            for start in range(0, len(order), 256):
                indices = order[start:start + 256]
                optimizer.zero_grad()
                loss = criterion(model(x[indices]), y[indices])
                loss.backward()
                optimizer.step()
                losses.append(float(loss.item()))
            model.eval()
            with torch.no_grad():
                val_loss = float(criterion(model(val_xt), val_yt).item())
            writer.writerow([epoch, np.mean(losses), val_loss])
            log.flush()
            print(f"epoch {epoch:02d} train={np.mean(losses):.5f} val={val_loss:.5f}", flush=True)
            if val_loss < best:
                best, best_epoch = val_loss, epoch
                torch.save({"state_dict": model.state_dict(), "epoch": epoch,
                            "validation_loss": val_loss, "seed": SEED}, out / "checkpoint.pt")
            if epoch - best_epoch >= 8:
                print("Early stopping after 8 epochs without validation improvement", flush=True)
                break
    checkpoint = torch.load(out / "checkpoint.pt", map_location="cpu", weights_only=True)
    model.load_state_dict(checkpoint["state_dict"])
    np.savez(out / "weights_float.npz",
             W1=model.fc1.weight.detach().numpy().astype(np.float32),
             b1=model.fc1.bias.detach().numpy().astype(np.float32),
             W2=model.fc2.weight.detach().numpy().astype(np.float32),
             b2=model.fc2.bias.detach().numpy().astype(np.float32))
    with np.load(out / "demo_symbol.npz") as demo:
        demo_x = demo["x"].copy()
        demo_bits = demo["bits"].copy()
        demo_channel = demo["channel"].copy()
        with torch.no_grad():
            logits = model(torch.from_numpy(demo_x[None, :])).numpy()[0]
    np.savez_compressed(out / "demo_symbol.npz", x=demo_x, bits=demo_bits,
                        channel=demo_channel, noise=False,
                        logits=logits, mlp_bits=(logits >= 0).astype(np.uint8))
    print(f"Best checkpoint: epoch {best_epoch}, validation loss {best:.6f}", flush=True)


if __name__ == "__main__":
    main()
