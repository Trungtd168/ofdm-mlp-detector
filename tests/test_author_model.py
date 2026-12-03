"""Checks of the new frame interface and independent 16-bit models."""

import tempfile
import unittest
from pathlib import Path
import numpy as np
import torch
from project_ofdm.config import PILOT_BLOCK
from project_ofdm.ofdm import receive, pilot_receive, frame_input, frame_ls_bits
from project_ofdm.model import Detector, numpy_logits, build_model, model_weights
from project_ofdm.config import load_config
CONFIG_DIR = Path(__file__).resolve().parents[1] / 'configs'
DEEPER_ARCHITECTURE = load_config(CONFIG_DIR / 'deeper.json')['architecture']
WIDER_ARCHITECTURE = load_config(CONFIG_DIR / 'wider.json')['architecture']
from project_ofdm.dataset import make_symbols


class AuthorModelTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(4)
        self.rng = np.random.default_rng(42)
        self.bits = self.rng.integers(0, 2, (4, 112), dtype=np.uint8)
        self.h = np.zeros((4, 17), dtype=complex)
        self.h[:, 0] = 1
        self.h[:, 16] = .1 + .05j

    def test_frame_convolution_and_noiseless_decisions(self):
        pilot = pilot_receive(self.h, 30, self.rng, noise=False)
        time = np.fft.ifft(PILOT_BLOCK)
        expected = np.convolve(np.r_[time[-16:], time], self.h[0])[16:80]
        np.testing.assert_allclose(pilot[0, :64] + 1j*pilot[0, 64:], expected, atol=1e-8)
        data = receive(self.bits, self.h, 30, self.rng, noise=False)
        x = frame_input(data, pilot)
        self.assertEqual(x.shape, (4, 256))
        np.testing.assert_array_equal(frame_ls_bits(x), self.bits)
        bad = np.r_[self.h[0], 1j]
        with self.assertRaises(ValueError):
            pilot_receive(bad, 30, self.rng)

    def test_pilot_addition_preserves_payload_draws(self):
        ids = np.array([301,302,303,304])
        old = make_symbols(self.h, ids, 3, 15, snrs=(0,20))
        new = make_symbols(self.h, ids, 3, 15, snrs=(0,20), paired=True)
        for a, b in zip(old[1:], new[1:]):
            np.testing.assert_array_equal(a, b)
        fft = np.fft.fft(new[0][:,128:192] + 1j*new[0][:,192:], axis=1)
        np.testing.assert_allclose(np.c_[fft.real, fft.imag], old[0], atol=1e-6)

    def test_export_and_independent_groups(self):
        model = build_model(load_config(CONFIG_DIR / "baseline.json"))
        x = self.rng.normal(size=(3,256)).astype(np.float32)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'weights.npz'
            np.savez(path, **model_weights(model))
            with np.load(path) as weights:
                actual = numpy_logits(x, weights)
        expected = model.logits(torch.from_numpy(x)).detach().numpy()
        np.testing.assert_allclose(actual, expected, atol=1e-5, rtol=1e-4)
        model(torch.from_numpy(x))[:,:16].sum().backward()
        self.assertTrue(all(torch.count_nonzero(p.grad[1:]) == 0 for p in model.parameters()))

    def test_single_export_and_output_shape(self):
        model = build_model(load_config(CONFIG_DIR / "single.json"))
        x = self.rng.normal(size=(3, 256)).astype(np.float32)
        expected = model.logits(torch.from_numpy(x)).detach().numpy()
        self.assertEqual(expected.shape, (3, 112))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'single.npz'
            np.savez(path, **model_weights(model))
            with np.load(path) as weights:
                self.assertEqual(weights['W4'].shape, (112, 120))
                np.testing.assert_allclose(numpy_logits(x, weights), expected, atol=1e-5, rtol=1e-4)

    def test_deeper_export_and_independent_groups(self):
        model = Detector(DEEPER_ARCHITECTURE)
        x = self.rng.normal(size=(3, 256)).astype(np.float32)
        expected = model.logits(torch.from_numpy(x)).detach().numpy()
        self.assertEqual(expected.shape, (3, 112))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'deeper.npz'
            np.savez(path, **model_weights(model))
            with np.load(path) as weights:
                self.assertEqual(weights['W5'].shape, (7, 16, 120))
                np.testing.assert_allclose(numpy_logits(x, weights), expected, atol=1e-5, rtol=1e-4)
        model(torch.from_numpy(x))[:, :16].sum().backward()
        self.assertTrue(all(torch.count_nonzero(p.grad[1:]) == 0 for p in model.parameters()))

    def test_wider_export_and_independent_groups(self):
        model = Detector(WIDER_ARCHITECTURE)
        x = self.rng.normal(size=(3, 256)).astype(np.float32)
        expected = model.logits(torch.from_numpy(x)).detach().numpy()
        self.assertEqual(expected.shape, (3, 112))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'wider.npz'
            np.savez(path, **model_weights(model))
            with np.load(path) as weights:
                self.assertEqual(weights['W1'].shape, (7, 750, 256))
                self.assertEqual(weights['W4'].shape, (7, 16, 180))
                np.testing.assert_allclose(numpy_logits(x, weights), expected, atol=1e-5, rtol=1e-4)
        model(torch.from_numpy(x))[:, :16].sum().backward()
        self.assertTrue(all(torch.count_nonzero(p.grad[1:]) == 0 for p in model.parameters()))


if __name__ == '__main__':
    unittest.main()
