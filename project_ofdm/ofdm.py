"""NumPy OFDM transmitter, channel, and pilot LS receiver."""

import numpy as np

from .config import CP, DATA_BINS, N_BITS, N_FFT, PILOTS, PILOT_VALUE, PILOT_BLOCK


def transmit(bits):
    bits = np.asarray(bits, dtype=np.uint8)
    if bits.shape[-1] != N_BITS:
        raise ValueError("Expected 112 payload bits")
    symbols = ((2 * bits[..., 0::2].astype(np.float64) - 1)
               + 1j * (2 * bits[..., 1::2].astype(np.float64) - 1)) / np.sqrt(2)
    freq = np.empty(bits.shape[:-1] + (N_FFT,), dtype=np.complex128)
    freq[..., PILOTS] = PILOT_VALUE
    freq[..., DATA_BINS] = symbols
    time = np.fft.ifft(freq, axis=-1)
    return np.concatenate((time[..., -CP:], time), axis=-1)


def receive(bits, channels, snr_db, rng, noise=True):
    """Return post-FFT I/Q in natural bin order; AWGN power uses useful samples."""
    channels = np.asarray(channels, dtype=np.complex128)
    if channels.ndim == 1:
        channels = channels[None, :]
    bits = np.asarray(bits, dtype=np.uint8)
    if bits.ndim == 1:
        bits = bits[None, :]
    if len(bits) != len(channels):
        raise ValueError("One channel is required per symbol")
    if channels.shape[1] > CP + 1 and np.any(channels[:, CP + 1:] != 0):
        raise ValueError("A channel tap exceeds the cyclic prefix")
    tx = transmit(bits)
    useful = np.zeros((len(bits), N_FFT), dtype=np.complex128)
    for tap in range(min(channels.shape[1], CP + 1)):
        useful += channels[:, tap, None] * tx[:, CP - tap:CP - tap + N_FFT]
    if noise:
        power = np.mean(np.abs(useful) ** 2, axis=1, keepdims=True)
        variance = power * 10 ** (-float(snr_db) / 10)
        useful += np.sqrt(variance / 2) * (
            rng.standard_normal(useful.shape) + 1j * rng.standard_normal(useful.shape))
    freq = np.fft.fft(useful, axis=-1)
    return np.concatenate((freq.real, freq.imag), axis=1).astype(np.float32)


def ls_bits(iq):
    iq = np.asarray(iq, dtype=np.float64)
    if iq.ndim == 1:
        iq = iq[None, :]
    if iq.shape[1] != 128:
        raise ValueError("Expected 64 real then 64 imaginary FFT values")
    freq = iq[:, :64] + 1j * iq[:, 64:]
    hp = freq[:, PILOTS] / PILOT_VALUE
    xp = np.append(PILOTS, N_FFT)
    bins = np.arange(N_FFT)
    h = np.stack([
        np.interp(bins, xp, np.append(row.real, row.real[0]))
        + 1j * np.interp(bins, xp, np.append(row.imag, row.imag[0]))
        for row in hp
    ])
    safe = np.where(np.abs(h) < 1e-12, 1e-12 + 0j, h)
    eq = freq[:, DATA_BINS] / safe[:, DATA_BINS]
    bits = np.empty((len(iq), N_BITS), dtype=np.uint8)
    bits[:, 0::2] = eq.real >= 0
    bits[:, 1::2] = eq.imag >= 0
    return bits


def pilot_receive(channels, snr_db, rng, noise=True):
    """Separate known pilot block, under the SAME channel as the payload."""
    channels = np.atleast_2d(channels)
    if np.any(channels[:, CP + 1:] != 0):
        raise ValueError("Channel exceeds CP")
    time = np.fft.ifft(PILOT_BLOCK)
    tx = np.r_[time[-CP:], time]
    useful = np.zeros((len(channels), N_FFT), dtype=np.complex128)
    for tap in range(min(channels.shape[1], CP + 1)):
        useful += channels[:, tap, None] * tx[CP-tap:CP-tap+N_FFT]
    if noise:
        power = np.mean(abs(useful)**2, axis=1, keepdims=True)
        useful += np.sqrt(power * 10**(-float(snr_db)/10) / 2) * (
            rng.standard_normal(useful.shape) + 1j*rng.standard_normal(useful.shape))
    return np.concatenate((useful.real, useful.imag), axis=1).astype(np.float32)


def frame_input(data_fft, pilot_time):
    """[pilot real64, pilot imag64, data real64, data imag64], after CP removal."""
    data_time = np.fft.ifft(data_fft[:, :64] + 1j*data_fft[:, 64:], axis=1)
    return np.concatenate((pilot_time, data_time.real, data_time.imag), axis=1).astype(np.float32)


def frame_ls_bits(x):
    """LS baseline given the SAME separate full pilot block as the DNN."""
    x = np.atleast_2d(x)
    yp = np.fft.fft(x[:, :64] + 1j*x[:, 64:128], axis=1)
    yd = np.fft.fft(x[:, 128:192] + 1j*x[:, 192:256], axis=1)
    h = yp / PILOT_BLOCK
    h = np.where(abs(h) < 1e-12, 1e-12 + 0j, h)
    eq = yd[:, DATA_BINS] / h[:, DATA_BINS]
    bits = np.empty((len(x), N_BITS), dtype=np.uint8)
    bits[:, 0::2] = eq.real >= 0
    bits[:, 1::2] = eq.imag >= 0
    return bits
