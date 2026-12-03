"""Figure 2: shared 128-600-304 trunk and eight 304-120-16 branches."""
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F


def quantize(x, scale, bits, signed=True):
    low = -(2**(bits-1)) if signed else 0
    high = 2**(bits-1)-1 if signed else 2**bits-1
    rounded = torch.clamp(torch.round(x/scale),low,high)*scale
    return x + (rounded-x).detach()


class Layer(nn.Module):
    def __init__(self, inputs, outputs, branches=1):
        super().__init__()
        shape = (outputs,inputs) if branches==1 else (branches,outputs,inputs)
        self.weight = nn.Parameter(torch.empty(shape))
        self.bias = nn.Parameter(torch.zeros((outputs,) if branches==1 else (branches,1,outputs)))
        nn.init.xavier_uniform_(self.weight if branches==1 else self.weight[0])
        if branches>1:
            for w in self.weight[1:]:
                nn.init.xavier_uniform_(w)
        self.register_buffer('mask',torch.ones_like(self.weight))

    def forward(self,x,bits):
        w=self.weight*self.mask
        if bits:
            dims=tuple(range(w.ndim-2,w.ndim))
            scale=w.detach().abs().amax(dims,keepdim=True).clamp_min(1e-8)/(2**(bits-1)-1)
            w=quantize(w,scale,bits)
        if w.ndim==2:
            return F.linear(x,w,self.bias)
        return torch.bmm(x,w.transpose(1,2))+self.bias


class PaperDetector(nn.Module):
    def __init__(self,config):
        super().__init__()
        self.layers=nn.ModuleList([Layer(128,600),Layer(600,304),Layer(304,120,8),Layer(120,16,8)])
        self.register_buffer('activation_max',torch.ones(4))
        self.config=config
        self.quantized=False

    def activation(self,x,index,signed=False):
        if not self.quantized:
            return x
        if self.training:
            maximum=x.detach().abs().amax().clamp_min(1e-5)
            self.activation_max[index].lerp_(maximum,.01)
        bits=self.config['activation_bits']
        scale=self.activation_max[index].clamp_min(1e-5)/(2**(bits-1)-1 if signed else 2**bits-1)
        return quantize(x,scale,bits,signed)

    def logits(self,x):
        bw=self.config['weight_bits'] if self.quantized else 0
        x=self.activation(x,0,True)
        x=self.activation(torch.relu(self.layers[0](x,bw)),1)
        x=self.activation(torch.relu(self.layers[1](x,bw)),2)
        x=x.unsqueeze(0).expand(8,-1,-1)
        x=self.activation(torch.relu(self.layers[2](x,bw)),3)
        return self.layers[3](x,bw).permute(1,0,2).reshape(-1,128)

    def forward(self,x):
        return torch.sigmoid(self.logits(x))

    @torch.no_grad()
    def prune(self, fraction):
        for layer in self.layers:
            values=layer.weight.abs().flatten()
            count=int(fraction*values.numel())
            mask=torch.ones_like(values)
            if count:
                mask[torch.topk(values,count,largest=False).indices]=0
            layer.mask.copy_(mask.reshape_as(layer.weight))

    @torch.no_grad()
    def calibrate(self,x):
        self.activation_max[0]=x.abs().max().clamp_min(1e-5)
        h1=torch.relu(self.layers[0](x,0))
        self.activation_max[1]=h1.abs().max().clamp_min(1e-5)
        h2=torch.relu(self.layers[1](h1,0))
        self.activation_max[2]=h2.abs().max().clamp_min(1e-5)
        h3=torch.relu(self.layers[2](h2.unsqueeze(0).expand(8,-1,-1),0))
        self.activation_max[3]=h3.abs().max().clamp_min(1e-5)


def state_arrays(model,prefix='state__'):
    return {prefix+k:v.detach().cpu().numpy().copy() for k,v in model.state_dict().items()}


def restore(config,arrays,device='cpu',prefix='state__'):
    model=PaperDetector(config).to(device)
    state={k[len(prefix):]:torch.from_numpy(v.copy()).to(device)
           for k,v in arrays.items() if k.startswith(prefix)}
    model.load_state_dict(state)
    model.quantized=config['weight_bits']>0
    return model.eval()


def numpy_logits(x,arrays,config):
    """Independent NumPy inference, including frozen fake-quantization ranges."""
    bw=config['weight_bits']
    def fq(value,scale,bits,signed):
        lo=-(2**(bits-1)) if signed else 0
        hi=2**(bits-1)-1 if signed else 2**bits-1
        rounded=np.clip(np.rint(value/scale),lo,hi)*scale
        return value+(rounded-value)
    def activation(value,index,signed=False):
        if not bw:
            return value
        bits=config['activation_bits']
        hi=2**(bits-1)-1 if signed else 2**bits-1
        scale=np.float32(max(float(arrays['state__activation_max'][index]),1e-5)/hi)
        return fq(value,scale,bits,signed)
    x=activation(x,0,True)
    for i in range(4):
        w=arrays[f'state__layers.{i}.weight']*arrays[f'state__layers.{i}.mask']
        b=arrays[f'state__layers.{i}.bias']
        if bw:
            scale=np.maximum(np.max(abs(w),axis=(-2,-1),keepdims=True),1e-8)/(2**(bw-1)-1)
            w=fq(w,scale,bw,True)
        if i==2:
            x=np.broadcast_to(x,(8,)+x.shape)
        x=x@w.swapaxes(-1,-2)+b
        if i<3:
            x=activation(np.maximum(x,0),i+1)
    return x.transpose(1,0,2).reshape(-1,128)
