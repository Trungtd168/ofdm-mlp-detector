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
    if c.get('family') == 'paper':
        if c['architecture'] != [128,600,304,120,16] or c['branches'] != 8 or c['shared_layers'] != 2:
            raise ValueError('Paper family requires the Figure 2 architecture')
        if c['weight_bits'] not in (0,4,6,8) or c['activation_bits'] != 16:
            raise ValueError('Unsupported paper quantization setting')
        if c['fft_size']!=64 or c['cp_length']!=16 or c['output_bits']!=128:
            raise ValueError('Paper frame requires FFT64, CP16 and 128 output bits')
        if c['training_channel_files']!=[1,300] or c['testing_channel_files']!=[301,400]:
            raise ValueError('Paper channel bank uses files 1-300 / 301-400')
        if not 0<c['training_channel_realizations']<=3000000 or not 0<c['testing_channel_realizations']<=1000000:
            raise ValueError('Requested channel count exceeds the disjoint source banks')
        for key in ('epochs','steps_per_epoch','batch_size','test_batch_size','validation_interval'):
            if c[key]<1:
                raise ValueError(f'{key} must be positive')
        return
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
