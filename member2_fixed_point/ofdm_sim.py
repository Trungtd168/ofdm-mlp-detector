"""Pure-NumPy OFDM channel loader, simulator, and LS detector.

Matches Member 1's `project_ofdm/paper_data.py` mathematical conventions
(Brennsteiner et al., DOI 10.1145/3494049):
  - 64 subcarriers, CP = 16, unitary IFFT/FFT (norm='ortho')
  - 8 fixed comb pilots at bins 0, 8, 16, 24, 32, 40, 48, 56
  - 56 QPSK data subcarriers -> 112 data bits (output network has 128 bits)
  - Input order: interleaved Re(Y_0), Im(Y_0), ..., Re(Y_63), Im(Y_63)
  - AWGN variance computed from useful time-domain power before noise
"""

from pathlib import Path
import zipfile
import numpy as np


DATA_BIT_MASK = np.repeat(np.arange(64) % 8 != 0, 2)  # 112 True out of 128
PILOT_BIN_INDICES = np.arange(0, 64, 8)
DATA_BIN_INDICES = np.array([k for k in range(64) if k % 8 != 0], dtype=np.int32)


def load_channel_file(archive_path, file_index):
    """Load 10,000 complex 16-tap channels from H_dataset/<file_index>.txt."""
    with zipfile.ZipFile(archive_path) as zf:
        raw = zf.read(f"H_dataset/{file_index}.txt").decode("ascii")
    values = np.fromstring(raw, sep=" ", dtype=np.float64).reshape(-1, 32)
    if values.shape != (10000, 32):
        raise ValueError(f"Unexpected shape {values.shape} in H_dataset/{file_index}.txt")
    return (values[:, :16] + 1j * values[:, 16:]).astype(np.complex64)


def sample_channels_from_range(archive_path, file_start, file_end, per_file, seed):
    """Sample `per_file` channels from each file in [file_start, file_end] inclusive."""
    rng = np.random.default_rng(seed)
    chunks = []
    file_ids = []
    with zipfile.ZipFile(archive_path) as zf:
        for fi in range(file_start, file_end + 1):
            raw = zf.read(f"H_dataset/{fi}.txt").decode("ascii")
            values = np.fromstring(raw, sep=" ", dtype=np.float64).reshape(-1, 32)
            if values.shape != (10000, 32):
                raise ValueError(f"Unexpected shape {values.shape} in H_dataset/{fi}.txt")
            if per_file >= len(values):
                rows = np.arange(len(values))
            else:
                rows = rng.choice(len(values), size=per_file, replace=False)
                rows.sort()
            ch = (values[rows, :16] + 1j * values[rows, 16:]).astype(np.complex64)
            chunks.append(ch)
            file_ids.append(np.full(len(rows), fi, dtype=np.int32))
    return np.concatenate(chunks, axis=0), np.concatenate(file_ids, axis=0)


def simulate_ofdm(h, snr_db, rng, pilot_bits, noise=True):
    """Simulate one-symbol OFDM frames matching Member 1's `paper_data.simulate`.

    Args:
        h: complex array of shape (N, 16) (or (N, L) with L <= 16)
        snr_db: scalar float or array of shape (N,) / (N, 1)
        rng: numpy.random.Generator
        pilot_bits: array-like of shape (8, 2) with values in {0, 1}
        noise: bool, whether to add AWGN

    Returns:
        x: float32 array of shape (N, 128), interleaved Re/Im after unitary FFT
        bits_128: uint8 array of shape (N, 128), all 64 bins x 2 bits (I then Q)
    """
    n = len(h)
    pb = np.asarray(pilot_bits, dtype=np.uint8)
    bits = rng.integers(0, 2, size=(n, 64, 2), dtype=np.uint8)
    bits[:, ::8, :] = pb

    qpsk = (
        (2.0 * bits[:, :, 0].astype(np.float64) - 1.0)
        + 1j * (2.0 * bits[:, :, 1].astype(np.float64) - 1.0)
    ) / np.sqrt(2.0)

    hf = np.fft.fft(h.astype(np.complex128), n=64, axis=1)
    useful = np.fft.ifft(qpsk * hf, axis=1, norm="ortho")
    power = np.mean(np.abs(useful) ** 2, axis=1, keepdims=True)

    if noise:
        snr_arr = np.asarray(snr_db, dtype=np.float64)
        if snr_arr.ndim == 0:
            snr_arr = np.full((n, 1), float(snr_arr), dtype=np.float64)
        elif snr_arr.ndim == 1:
            snr_arr = snr_arr[:, None]
        variance = power * np.power(10.0, -snr_arr / 10.0)
        nr = rng.standard_normal((n, 64, 2))
        awgn = (nr[:, :, 0] + 1j * nr[:, :, 1]) * np.sqrt(variance / 2.0)
        useful = useful + awgn

    y = np.fft.fft(useful, axis=1, norm="ortho")
    x = np.stack([y.real, y.imag], axis=-1).reshape(n, 128).astype(np.float32)
    bits_128 = bits.reshape(n, 128)
    return x, bits_128


def ls_detect_numpy(x, pilot_bits):
    """Eight-pilot periodic linear interpolation LS receiver matching `paper_data.ls_detect`.

    Args:
        x: float32/float64 array of shape (N, 128)
        pilot_bits: array-like of shape (8, 2)

    Returns:
        pred_128: uint8 array of shape (N, 128)
    """
    x = np.asarray(x, dtype=np.float64)
    y = x[:, 0::2] + 1j * x[:, 1::2]
    pb = np.asarray(pilot_bits, dtype=np.float64)
    pilot = ((2.0 * pb[:, 0] - 1.0) + 1j * (2.0 * pb[:, 1] - 1.0)) / np.sqrt(2.0)
    hp = y[:, ::8] / pilot

    idx = np.arange(64)
    left = idx // 8
    frac = (idx % 8) / 8.0
    estimate = hp[:, left] * (1.0 - frac) + hp[:, (left + 1) % 8] * frac
    estimate = np.where(np.abs(estimate) < 1e-12, 1e-12 + 0j, estimate)
    eq = y / estimate
    pred = np.stack([eq.real >= 0.0, eq.imag >= 0.0], axis=-1).reshape(-1, 128)
    return pred.astype(np.uint8)


def extract_data_bits(bits_128):
    """Extract the 112 data bits from 128 network output bits (removing 8 comb pilots)."""
    arr = np.asarray(bits_128)
    if arr.ndim == 1:
        return arr[DATA_BIT_MASK]
    return arr[:, DATA_BIT_MASK]


def float_forward_numpy(x, weights, biases):
    """Reference float32 forward pass for Brennsteiner Figure 2 DNN."""
    h = np.asarray(x, dtype=np.float32)
    if h.ndim == 1:
        h = h[None, :]
    h0 = np.maximum(h @ weights[0].T + biases[0], np.float32(0.0))
    h1 = np.maximum(h0 @ weights[1].T + biases[1], np.float32(0.0))
    h1_b = np.broadcast_to(h1, (8,) + h1.shape)
    h2 = np.maximum(h1_b @ weights[2].swapaxes(-1, -2) + biases[2], np.float32(0.0))
    logits = (h2 @ weights[3].swapaxes(-1, -2) + biases[3]).transpose(1, 0, 2).reshape(-1, 128)
    return logits, (h0, h1, h2)
