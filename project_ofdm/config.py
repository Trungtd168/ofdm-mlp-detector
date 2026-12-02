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

