"""One pickle-free NPZ file per experiment, including weights and all results."""
import json
from pathlib import Path
import numpy as np
import torch
from .config import validate_config
from .model import numpy_logits, restore_model
from .ofdm import frame_ls_bits

BER_DTYPE = [('snr_db','i4'),('detector','U8'),('symbols','i8'),('bits','i8'),('errors','i8'),('ber','f8')]
TRAIN_DTYPE = [('epoch','f8'),('train_mse','f8'),('validation_mse','f8'),('validation_ber','f8')]


def load_result(path):
    with np.load(path, allow_pickle=False) as z:
        data = {k:z[k].copy() for k in z.files}
    validate_config(json.loads(str(data['config_json'])))
    return data


def save_result(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, **data)


def compute_ber(x, bits, snrs, weights, config):
    logits = numpy_logits(x, weights)
    predictions = (logits >= 0, frame_ls_bits(x))
    rows = []
    for snr in config['snr_db']:
        mask = snrs == snr
        if not mask.any():
            raise ValueError(f'No test frames at SNR {snr}')
        for name, prediction in zip(('DNN','LS'),predictions):
            errors = int(np.count_nonzero(prediction[mask] != bits[mask]))
            count = int(bits[mask].size)
            rows.append((snr,name,int(mask.sum()),count,errors,errors/count))
    return np.array(rows,dtype=BER_DTYPE)


def verify_result(data):
    config = json.loads(str(data['config_json']))
    if config.get('family') == 'paper':
        from .paper import verify
        return verify(data)
    torch.set_num_threads(config['threads'])
    weights = {k:v for k,v in data.items() if k.startswith(('W','b')) and k[1:].isdigit()}
    model = restore_model(config, weights)
    x = data['test_x']
    if x.shape[1] != 256 or data['test_bits'].shape != (len(x),112):
        raise ValueError('Invalid test shapes')
    numpy_out = numpy_logits(x,weights)
    with torch.no_grad():
        torch_out = np.concatenate([model.logits(torch.from_numpy(chunk)).numpy()
                                   for chunk in np.array_split(x,max(1,int(np.ceil(len(x)/256))))])
    np.testing.assert_allclose(numpy_out,torch_out,atol=1e-5,rtol=1e-4)
    np.testing.assert_array_equal(numpy_out>=0,torch_out>=0)
    demo_out = numpy_logits(data['demo_x'][None,:],weights)[0]
    np.testing.assert_allclose(demo_out,data['demo_logits'],atol=1e-5,rtol=1e-4)
    np.testing.assert_array_equal(demo_out>=0,data['demo_mlp_bits'])
    np.testing.assert_array_equal(frame_ls_bits(data['demo_x']),data['demo_bits'][None,:])
    ber = compute_ber(x,data['test_bits'],data['test_snr_db'],weights,config)
    if 'ber' in data:
        np.testing.assert_array_equal(ber,data['ber'])
    return float(np.max(abs(numpy_out-torch_out))), ber
