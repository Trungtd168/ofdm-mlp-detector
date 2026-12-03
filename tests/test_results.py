"""Verify saved experiment migration and the config-to-one-result training flow."""
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import numpy as np
from project_ofdm.config import load_config
from project_ofdm.results import load_result, verify_result
from project_ofdm.train import main as train_main

ROOT = Path(__file__).resolve().parents[1]


class ResultTests(unittest.TestCase):
    def test_all_saved_results_match_configs_and_recompute(self):
        for path in sorted((ROOT/'configs').glob('*.json')):
            with self.subTest(config=path.stem):
                data = load_result(ROOT/'results'/f'{path.stem}.npz')
                self.assertEqual(load_config(path), json.loads(str(data['config_json'])))
                error, ber = verify_result(data)
                self.assertEqual(len(ber), 2*len(json.loads(str(data['config_json']))['snr_db']))
                if load_config(path).get('family')=='paper':
                    self.assertTrue(np.isfinite(error))
                else:
                    self.assertLess(error, 1e-4)

    def test_train_writes_one_reusable_result(self):
        c = load_config(ROOT/'configs'/'baseline.json')
        c.update(name='smoke', epochs=1, symbols_per_snr=2,
                 validation_symbols_per_snr=2, test_symbols_per_snr=2,
                 channel_rows_per_file=1, snr_db=[0,20],
                 channel_file_splits={'train':[1,1],'validation':[251,251],'test':[301,301]})
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            config = folder/'config.json'
            config.write_text(json.dumps(c))
            archive = folder/'channels.zip'
            with zipfile.ZipFile(archive,'w') as z:
                for index in (1,251,301):
                    z.writestr(f'H_dataset/{index}.txt', '1 '+'0 '*31+'\n')
            result = folder/'result.npz'
            argv = ['train','--config',str(config),'--archive',str(archive),'--out',str(result)]
            with patch('sys.argv',argv), contextlib.redirect_stdout(io.StringIO()):
                train_main()
            self.assertEqual(len(list(folder.glob('*.npz'))),1)
            data = load_result(result)
            self.assertEqual(data['test_x'].shape,(4,256))
            self.assertEqual(data['training'].shape,(1,))
            verify_result(data)


if __name__ == '__main__':
    unittest.main()
