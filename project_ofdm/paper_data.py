"""WINNER II bank and comb OFDM interface from Brennsteiner section 3.1."""
from pathlib import Path
import hashlib
import zipfile
import numpy as np
import torch


def channel_bank(archive, cache):
    cache = Path(cache)
    cache.parent.mkdir(parents=True, exist_ok=True)
    if not cache.exists():
        temporary = cache.with_suffix('.partial.npy')
        bank = np.lib.format.open_memmap(temporary, mode='w+', dtype=np.complex64,
                                        shape=(4_000_000,16))
        with zipfile.ZipFile(archive) as z:
            for index in range(1,401):
                values = np.fromstring(z.read(f'H_dataset/{index}.txt').decode('ascii'),sep=' ')
                values = values.reshape(-1,32)
                if values.shape != (10000,32):
                    raise ValueError(f'Unexpected channel shape in file {index}')
                bank[(index-1)*10000:index*10000] = values[:,:16]+1j*values[:,16:]
                if index % 50 == 0:
                    print(f'Cached {index}/400 channel files',flush=True)
        bank.flush()
        del bank
        temporary.replace(cache)
    return np.load(cache,mmap_mode='r')


def generator(seed, device):
    return torch.Generator(device=device).manual_seed(int(seed))


def pilot_bits(config, device):
    return torch.tensor(config['pilot_bits'],device=device,dtype=torch.float32)


def simulate(h, snr, rng, config, noise=True):
    """Unitary IFFT/FFT, CP-safe convolution, time-domain AWGN, interleaved I/Q."""
    n = len(h)
    bits = torch.randint(0,2,(n,64,2),generator=rng,device=h.device).float()
    bits[:,::8,:] = pilot_bits(config,h.device)
    qpsk = torch.complex(2*bits[:,:,0]-1,2*bits[:,:,1]-1)/np.sqrt(2)
    hf = torch.fft.fft(h,n=64,dim=1)
    # CP16 covers all 16 taps, so linear convolution after CP removal equals this.
    useful = torch.fft.ifft(qpsk*hf,dim=1,norm='ortho')
    power = useful.abs().square().mean(1,keepdim=True)
    if noise:
        if not torch.is_tensor(snr):
            snr = torch.full((n,1),float(snr),device=h.device)
        variance = power*torch.pow(10.,-snr/10)
        nr = torch.randn((n,64,2),generator=rng,device=h.device)
        useful = useful+torch.complex(nr[:,:,0],nr[:,:,1])*torch.sqrt(variance/2)
    y = torch.fft.fft(useful,dim=1,norm='ortho')
    return torch.view_as_real(y).reshape(n,128),bits.reshape(n,128)


def ls_detect(x,config):
    """Eight pilots, periodic linear interpolation and zero-forcing equalization."""
    y = torch.view_as_complex(x.reshape(-1,64,2).contiguous())
    pb = pilot_bits(config,x.device)
    pilot = torch.complex(2*pb[:,0]-1,2*pb[:,1]-1)/np.sqrt(2)
    hp = y[:,::8]/pilot
    index = torch.arange(64,device=x.device)
    left = index//8
    frac = (index%8)/8
    estimate = hp[:,left]*(1-frac)+hp[:,(left+1)%8]*frac
    estimate = torch.where(estimate.abs()<1e-12,torch.full_like(estimate,1e-12),estimate)
    eq = y/estimate
    return (torch.view_as_real(eq).reshape(-1,128)>=0)


def archive_hash(path):
    sha=hashlib.sha256()
    with open(path,'rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            sha.update(block)
    return sha.hexdigest()
