"""Deterministic, file-disjoint channel pools and symbol datasets."""

from pathlib import Path
import zipfile

import numpy as np

from .config import CP, N_BITS, SEED, SNR_DB
from .ofdm import receive, pilot_receive, frame_input

SPLITS = {"train": range(1, 251), "validation": range(251, 301), "test": range(301, 401)}


def load_channels(archive, split, rows_per_file=16):
    """Reservoir sample rows from each source file without expanding the 1.5 GB ZIP."""
    if split not in SPLITS:
        raise ValueError(split)
    rng = np.random.default_rng(SEED + {"train": 1, "validation": 2, "test": 3}[split])
    channels, file_ids = [], []
    over_cp = 0
    with zipfile.ZipFile(archive) as z:
        for file_id in SPLITS[split]:
            name = f"H_dataset/{file_id}.txt"
            chosen = []
            with z.open(name) as src:
                for row_index, line in enumerate(src):
                    if row_index < rows_per_file:
                        chosen.append(line)
                    else:
                        j = rng.integers(row_index + 1)
                        if j < rows_per_file:
                            chosen[j] = line
            if not chosen:
                raise ValueError(f"Empty channel file: {name}")
            for line in chosen:
                values = np.fromstring(line.decode("ascii"), sep=" ")
                if len(values) % 2:
                    raise ValueError(f"Odd channel value count in {name}")
                half = len(values) // 2
                h = values[:half] + 1j * values[half:]
                if np.any(h[CP + 1:] != 0):
                    over_cp += 1
                    raise ValueError(f"Channel in {name} extends beyond CP={CP}")
                channels.append(h)
                file_ids.append(file_id)
    width = max(map(len, channels))
    bank = np.zeros((len(channels), width), dtype=np.complex128)
    for i, h in enumerate(channels):
        bank[i, :len(h)] = h
    return bank, np.asarray(file_ids, dtype=np.int16), over_cp


def make_symbols(channels, file_ids, count_per_snr, seed, snrs=SNR_DB, paired=False):
    rng = np.random.default_rng(seed)
    xs, labels, levels, codes = [], [], [], []
    pilot_rng = np.random.default_rng(seed + 100000)
    for snr in snrs:
        idx = rng.integers(0, len(channels), size=count_per_snr)
        bits = rng.integers(0, 2, size=(count_per_snr, N_BITS), dtype=np.uint8)
        data_fft = receive(bits, channels[idx], snr, rng)
        if paired:
            pilot = pilot_receive(channels[idx], snr, pilot_rng)
            xs.append(frame_input(data_fft, pilot))
        else:
            xs.append(data_fft)
        labels.append(bits)
        levels.append(np.full(count_per_snr, snr, dtype=np.int16))
        codes.append(file_ids[idx])
    return (np.concatenate(xs), np.concatenate(labels),
            np.concatenate(levels), np.concatenate(codes))


def save_test_set(archive, output, count_per_snr=500):
    channels, file_ids, _ = load_channels(archive, "test")
    x, bits, snr_db, channel_file = make_symbols(
        channels, file_ids, count_per_snr, SEED + 30, paired=True)
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output, x=x, bits=bits, snr_db=snr_db,
                        channel_file=channel_file, seed=np.int64(SEED + 30))
    return output
