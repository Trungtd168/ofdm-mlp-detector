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
N_GROUPS = N_BITS // 16
# Fixed, known, full pilot block; normalized QPSK retains the group's scale.
_pilot_rng = np.random.default_rng(SEED + 40)
_pilot_bits = _pilot_rng.integers(0, 2, (64, 2))
PILOT_BLOCK = ((2 * _pilot_bits[:, 0] - 1)
               + 1j * (2 * _pilot_bits[:, 1] - 1)) / np.sqrt(2)



def load_config(path):
    """Read a complete experiment config; the physical frame is fixed at 64/16."""
    import json
    from pathlib import Path
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_config(config)
    return config


def validate_config(c):
    if c['fft_size'] != N_FFT or c['cp_length'] != CP or c['payload_bits'] != N_BITS:
        raise ValueError('Only the 64-bin, CP16, 112-bit frame is supported')
    groups = c['groups']
    sizes = c['architecture']
    if groups not in (1, 7) or sizes[0] != 256 or sizes[-1]*groups != 112:
        raise ValueError('Invalid network input/output architecture')
    if any(not isinstance(n,int) or n < 1 for n in sizes):
        raise ValueError('Layer sizes must be positive integers')
    for k in ('epochs','symbols_per_snr','batch_size','channel_rows_per_file',
              'validation_symbols_per_snr','test_symbols_per_snr','threads'):
        if c[k] < 1:
            raise ValueError(f'{k} must be positive')
    if c['loss'] != 'MSE(sigmoid(logits), bits)' or c['optimizer'] != 'RMSprop':
        raise ValueError('Supported training method: sigmoid MSE and RMSprop')
    if not np.array_equal(c['pilot_block_real'], PILOT_BLOCK.real) or not np.array_equal(c['pilot_block_imag'], PILOT_BLOCK.imag):
        raise ValueError('Pilot definition must match the shared physical frame')
