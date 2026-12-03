"""Shared on-air and model conventions."""

import numpy as np

N_FFT = 64
CP = 16
PILOTS = np.arange(0, N_FFT, 8)
DATA_BINS = np.setdiff1d(np.arange(N_FFT), PILOTS)
PILOT_VALUE = (1 + 1j) / np.sqrt(2)
N_BITS = 112
SNR_DB = (0, 5, 10, 15, 20, 25, 30)
SEED = 20261202
ARCHITECTURE = (256, 500, 250, 120, 16)
N_GROUPS = N_BITS // 16
# Fixed, known, full pilot block; normalized QPSK retains the group's scale.
_pilot_rng = np.random.default_rng(SEED + 40)
_pilot_bits = _pilot_rng.integers(0, 2, (64, 2))
PILOT_BLOCK = ((2 * _pilot_bits[:, 0] - 1)
               + 1j * (2 * _pilot_bits[:, 1] - 1)) / np.sqrt(2)

