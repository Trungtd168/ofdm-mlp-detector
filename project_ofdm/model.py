"""Float DNNs built from the selected experiment configuration."""

import numpy as np
import torch
from torch import nn
from .config import N_GROUPS



class GroupLinear(nn.Module):
    def __init__(self, inputs, outputs, init_std=.1, init_limit=.2):
        super().__init__()
        self.weight = nn.Parameter(torch.empty(N_GROUPS, outputs, inputs))
        self.bias = nn.Parameter(torch.empty(N_GROUPS, 1, outputs))
        nn.init.trunc_normal_(self.weight, std=init_std, a=-init_limit, b=init_limit)
        nn.init.trunc_normal_(self.bias, std=init_std, a=-init_limit, b=init_limit)

    def forward(self, x):
        return torch.bmm(x, self.weight.transpose(1, 2)) + self.bias


class Detector(nn.Module):
    def __init__(self, sizes, init_std=.1, init_limit=.2):
        super().__init__()
        self.layers = nn.ModuleList(GroupLinear(a, b, init_std, init_limit)
                                    for a, b in zip(sizes[:-1], sizes[1:]))

    def logits(self, x):
        x = x.unsqueeze(0).expand(N_GROUPS, -1, -1)
        for layer in self.layers[:-1]:
            x = torch.relu(layer(x))
        x = self.layers[-1](x)
        return x.permute(1, 0, 2).reshape(-1, N_GROUPS * 16)

    def forward(self, x):
        return torch.sigmoid(self.logits(x))


def numpy_logits(x, weights):
    n_layers = sum(k.startswith('W') for k in weights.keys())
    if weights['W1'].ndim == 2:
        h = x
        for i in range(1, n_layers + 1):
            h = h @ weights[f'W{i}'].T + weights[f'b{i}']
            if i < n_layers:
                h = np.maximum(h, 0)
        return h
    h = np.broadcast_to(x, (N_GROUPS,) + x.shape)
    for i in range(1, n_layers + 1):
        h = h @ weights[f"W{i}"].transpose(0, 2, 1) + weights[f"b{i}"][:, None, :]
        if i < n_layers:
            h = np.maximum(h, 0)
    return h.transpose(1, 0, 2).reshape(-1, N_GROUPS * 16)


class SingleDetector(nn.Module):
    """One shared hidden stack with 112 output neurons."""
    def __init__(self, sizes, init_std=.1, init_limit=.2):
        super().__init__()
        self.layers = nn.ModuleList(nn.Linear(a, b) for a, b in zip(sizes[:-1], sizes[1:]))
        for layer in self.layers:
            nn.init.trunc_normal_(layer.weight, std=init_std, a=-init_limit, b=init_limit)
            nn.init.trunc_normal_(layer.bias, std=init_std, a=-init_limit, b=init_limit)

    def logits(self, x):
        for layer in self.layers[:-1]:
            x = torch.relu(layer(x))
        return self.layers[-1](x)

    def forward(self, x):
        return torch.sigmoid(self.logits(x))


def build_model(config):
    return (SingleDetector(config['architecture'],config['init_std'],config['init_limit']) if config['groups'] == 1
            else Detector(config['architecture'],config['init_std'],config['init_limit']))


def model_weights(model):
    arrays = {}
    grouped = isinstance(model, Detector)
    for i, layer in enumerate(model.layers, 1):
        arrays[f'W{i}'] = layer.weight.detach().cpu().numpy().astype(np.float32)
        bias = layer.bias[:, 0] if grouped else layer.bias
        arrays[f'b{i}'] = bias.detach().cpu().numpy().astype(np.float32)
    return arrays


def restore_model(config, weights):
    model = build_model(config)
    with torch.no_grad():
        for i, layer in enumerate(model.layers, 1):
            layer.weight.copy_(torch.from_numpy(weights[f'W{i}'].copy()))
            bias = weights[f'b{i}']
            if isinstance(model, Detector):
                bias = bias[:, None, :]
            layer.bias.copy_(torch.from_numpy(bias.copy()))
    return model.eval()
