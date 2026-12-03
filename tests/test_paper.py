"""Architecture, physical-frame and compression checks for the paper attempt."""
import json
from pathlib import Path
import unittest
import numpy as np
import torch
from project_ofdm.paper_model import PaperDetector, state_arrays, numpy_logits, quantize
from project_ofdm.paper_data import simulate, generator, ls_detect

ROOT=Path(__file__).resolve().parents[1]


class PaperTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(2)
        self.c=json.loads((ROOT/'configs/paper_float.json').read_text())

    def test_architecture_and_shared_gradient(self):
        model=PaperDetector(self.c)
        self.assertEqual(sum(p.numel() for n,p in model.named_parameters() if n.endswith('weight')),566400)
        x=torch.randn(3,128)
        model(x)[:,:16].sum().backward()
        self.assertGreater(int(torch.count_nonzero(model.layers[0].weight.grad)),0)
        self.assertEqual(int(torch.count_nonzero(model.layers[2].weight.grad[1:])),0)
        with torch.no_grad():
            expected=model.logits(x).numpy()
        np.testing.assert_allclose(numpy_logits(x.numpy(),state_arrays(model),self.c),expected,atol=1e-5,rtol=1e-4)

    def test_convolution_and_pilot_order(self):
        h=torch.tensor([[1+.2j,0,.05-.1j]],dtype=torch.complex64)
        x,bits=simulate(h,20,generator(2,'cpu'),self.c,False)
        b=bits.numpy().reshape(64,2)
        freq=((2*b[:,0]-1)+1j*(2*b[:,1]-1))/np.sqrt(2)
        time=np.fft.ifft(freq,norm='ortho')
        expected=np.fft.fft(np.convolve(np.r_[time[-16:],time],h.numpy()[0])[16:80],norm='ortho')
        actual=x.numpy().reshape(64,2)
        np.testing.assert_allclose(actual[:,0]+1j*actual[:,1],expected,atol=1e-6)
        np.testing.assert_array_equal(b[::8],self.c['pilot_bits'])
        flat=torch.ones((3,1),dtype=torch.complex64)
        fx,fb=simulate(flat,20,generator(3,'cpu'),self.c,False)
        self.assertTrue(torch.equal(ls_detect(fx,self.c),fb>=.5))

    def test_quantization_and_exact_pruning_count(self):
        x=torch.tensor([-2.,-.2,.3,2.],requires_grad=True)
        q=quantize(x,torch.tensor(.1),4)
        np.testing.assert_allclose(q.detach().numpy(),[-.8,-.2,.3,.7],atol=1e-6)
        q.sum().backward()
        self.assertTrue(torch.equal(x.grad,torch.ones_like(x)))
        model=PaperDetector(self.c)
        model.prune(.25)
        for layer in model.layers:
            self.assertEqual(int((layer.mask==0).sum()),int(.25*layer.mask.numel()))

    def test_awgn_snr_and_numpy_quantized_inference(self):
        h=torch.ones((256,1),dtype=torch.complex64)
        x,bits=simulate(h,20,generator(91,'cpu'),self.c)
        b=bits.reshape(-1,64,2)
        transmitted=torch.complex(2*b[:,:,0]-1,2*b[:,:,1]-1)/np.sqrt(2)
        received=torch.view_as_complex(x.reshape(-1,64,2).contiguous())
        noise=(received-transmitted).abs().square().mean().item()
        self.assertAlmostEqual(noise,.01,delta=.0005)
        c=dict(self.c,weight_bits=6)
        torch.manual_seed(5)
        model=PaperDetector(c)
        model.calibrate(x[:3])
        model.quantized=True
        model.eval()
        with torch.no_grad():
            actual=model.logits(x[:3]).numpy()
        expected=numpy_logits(x[:3].numpy(),state_arrays(model),c)
        np.testing.assert_allclose(expected,actual,atol=1e-4,rtol=1e-4)


if __name__=='__main__':
    unittest.main()
