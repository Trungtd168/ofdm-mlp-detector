"""Train either independent 16-bit DNNs or a single 112-bit DNN."""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
import torch
from .config import SEED, ARCHITECTURE, N_GROUPS, SNR_DB, PILOT_BLOCK
from .dataset import load_channels, make_symbols, save_test_set
from .ofdm import receive, pilot_receive, frame_input, frame_ls_bits
from .model import Detector, SingleDetector, DEEPER_ARCHITECTURE, WIDER_ARCHITECTURE


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", default="data/H_dataset.zip")
    parser.add_argument("--out", default=None)
    architectures = dict(grouped=ARCHITECTURE, single=(256,500,250,120,112),
                         grouped_deeper=DEEPER_ARCHITECTURE, grouped_wider=WIDER_ARCHITECTURE)
    parser.add_argument("--model", choices=tuple(architectures), default="grouped")
    parser.add_argument("--epochs", type=int, default=50)
    parser.add_argument("--symbols-per-snr", type=int, default=1200)
    args = parser.parse_args()
    if args.epochs < 1 or args.symbols_per_snr < 1:
        parser.error("epochs and symbols-per-snr must be positive")
    single = args.model == 'single'
    architecture = architectures[args.model]
    groups = 1 if single else N_GROUPS
    default_out = dict(grouped='artifacts', single='artifacts_single',
                       grouped_deeper='artifacts_deeper', grouped_wider='artifacts_wider')
    out = Path(args.out or default_out[args.model])
    out.mkdir(parents=True, exist_ok=True)
    torch.manual_seed(SEED)
    torch.set_num_threads(4)
    train_h, train_ids, _ = load_channels(args.archive, "train")
    val_h, val_ids, _ = load_channels(args.archive, "validation")
    val_x, val_bits, _, _ = make_symbols(val_h, val_ids, 200, SEED+20, paired=True)
    save_test_set(args.archive, out / "test_set.npz")
    metadata = dict(architecture=architecture,
                    model_type=args.model, groups=groups, payload_bits=112,
                    loss="MSE(sigmoid(logits), bits)", optimizer="RMSprop",
                    lr=.001, alpha=.9, eps=1e-10, batch_size=256,
                    seed=SEED, validation_seed=SEED+20, test_seed=SEED+30,
                    train_seed_rule="SEED + 100 + epoch", pilot_noise_seed_offset=100000,
                    channel_sampling_seeds=[SEED+1, SEED+2, SEED+3],
                    channel_file_splits=dict(train=[1,250], validation=[251,300], test=[301,400]),
                    channel_rows_per_file=16, snr_db=SNR_DB, epochs=args.epochs,
                    symbols_per_snr=args.symbols_per_snr, torch_version=str(torch.__version__),
                    input_order="pilot real64, pilot imag64, payload real64, payload imag64",
                    pilot_block_real=PILOT_BLOCK.real.tolist(), pilot_block_imag=PILOT_BLOCK.imag.tolist(),
                    source_commit="423775dd6e57f52ad4bc9511b60b60f99a24fdac")
    (out / "run_config.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    model = SingleDetector() if single else Detector(architecture)
    metadata['parameter_count'] = sum(p.numel() for p in model.parameters())
    optimizer = torch.optim.RMSprop(model.parameters(), lr=.001, alpha=.9, eps=1e-10)
    best = np.full(groups, np.inf)
    best_epochs = np.zeros(groups, dtype=int)
    best_state = {k:v.detach().clone() for k,v in model.state_dict().items()}
    vx = torch.from_numpy(val_x)
    vy = torch.from_numpy(val_bits.astype(np.float32))
    with (out / "training.csv").open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["epoch", "train_mse", "validation_mse", "validation_ber"])
        for epoch in range(1, args.epochs+1):
            x, bits, _, _ = make_symbols(train_h, train_ids, args.symbols_per_snr,
                                          SEED+100+epoch, paired=True)
            order = np.random.default_rng(SEED+200+epoch).permutation(len(x))
            x, y = torch.from_numpy(x), torch.from_numpy(bits.astype(np.float32))
            model.train()
            running = 0.
            for start in range(0, len(order), 256):
                idx = order[start:start+256]
                optimizer.zero_grad()
                loss = ((model(x[idx])-y[idx])**2).mean()
                # Grouped: sum of seven per-network means. Single: one mean over 112 bits.
                (loss*groups).backward()
                optimizer.step()
                running += loss.item()*len(idx)
            model.eval()
            with torch.no_grad():
                prediction = model(vx)
                group_loss = ((prediction-vy)**2).reshape(-1,groups,112//groups).mean((0,2)).numpy()
                val_ber = float(((prediction>=.5)!=(vy>=.5)).float().mean())
            current_state = model.state_dict()
            for group in range(groups):
                if group_loss[group] < best[group]:
                    best[group], best_epochs[group] = group_loss[group], epoch
                    for k in best_state:
                        if single:
                            best_state[k].copy_(current_state[k])
                        else:
                            best_state[k][group].copy_(current_state[k][group])
            writer.writerow([epoch, running/len(x), float(group_loss.mean()), val_ber])
            f.flush()
            print(f"epoch {epoch:03d} mse={running/len(x):.5f} val={group_loss.mean():.5f} val_BER={val_ber:.5f}", flush=True)
    model.load_state_dict(best_state)
    torch.save(dict(state_dict=best_state, best_epochs=best_epochs.tolist(),
                    validation_mse=best.tolist(), seed=SEED), out / "checkpoint.pt")
    model.export(out / "weights_float.npz")
    metadata["best_epochs"] = best_epochs.tolist()
    metadata["best_validation_mse"] = best.tolist()
    (out / "run_config.json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    rng = np.random.default_rng(SEED+10)
    bits = rng.integers(0,2,(1,112),dtype=np.uint8)
    h = np.ones((1,1),dtype=complex)
    data_fft = receive(bits,h,30,rng,noise=False)
    demo_x = frame_input(data_fft,pilot_receive(h,30,rng,noise=False))
    assert np.array_equal(frame_ls_bits(demo_x),bits)
    with torch.no_grad():
        logits = model.logits(torch.from_numpy(demo_x)).numpy()[0]
    np.savez_compressed(out / "demo_symbol.npz",x=demo_x[0],bits=bits[0],
                        channel=h[0],noise=False,logits=logits,
                        mlp_bits=(logits>=0).astype(np.uint8))
    print("Best epochs by model:",best_epochs.tolist(),flush=True)


if __name__ == "__main__":
    main()
