"""Seven independent author-sized networks, each predicting 16 payload bits."""

import numpy as np
import torch
from torch import nn
from .config import ARCHITECTURE, N_GROUPS

DEEPER_ARCHITECTURE = (256, 500, 250, 250, 120, 16)
WIDER_ARCHITECTURE = (256, 750, 375, 180, 16)


class GroupLinear(nn.Module):
    def __init__(self, inputs, outputs):
        super().__init__()
        self.weight = nn.Parameter(torch.empty(N_GROUPS, outputs, inputs))
        self.bias = nn.Parameter(torch.empty(N_GROUPS, 1, outputs))
        nn.init.trunc_normal_(self.weight, std=.1, a=-.2, b=.2)
        nn.init.trunc_normal_(self.bias, std=.1, a=-.2, b=.2)

    def forward(self, x):
        return torch.bmm(x, self.weight.transpose(1, 2)) + self.bias


class Detector(nn.Module):
    def __init__(self, sizes=ARCHITECTURE):
        super().__init__()
        self.layers = nn.ModuleList(GroupLinear(a, b)
                                    for a, b in zip(sizes[:-1], sizes[1:]))

    def logits(self, x):
        x = x.unsqueeze(0).expand(N_GROUPS, -1, -1)
        for layer in self.layers[:-1]:
            x = torch.relu(layer(x))
        x = self.layers[-1](x)
        return x.permute(1, 0, 2).reshape(-1, N_GROUPS * 16)

    def forward(self, x):
        return torch.sigmoid(self.logits(x))

    def export(self, path):
        arrays = {}
        for i, layer in enumerate(self.layers, 1):
            arrays[f"W{i}"] = layer.weight.detach().cpu().numpy().astype(np.float32)
            arrays[f"b{i}"] = layer.bias[:, 0].detach().cpu().numpy().astype(np.float32)
        np.savez(path, **arrays)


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
    def __init__(self):
        super().__init__()
        sizes = (256, 500, 250, 120, 112)
        self.layers = nn.ModuleList(nn.Linear(a, b) for a, b in zip(sizes[:-1], sizes[1:]))
        for layer in self.layers:
            nn.init.trunc_normal_(layer.weight, std=.1, a=-.2, b=.2)
            nn.init.trunc_normal_(layer.bias, std=.1, a=-.2, b=.2)

    def logits(self, x):
        for layer in self.layers[:-1]:
            x = torch.relu(layer(x))
        return self.layers[-1](x)

    def forward(self, x):
        return torch.sigmoid(self.logits(x))

    def export(self, path):
        arrays = {}
        for i, layer in enumerate(self.layers, 1):
            arrays[f'W{i}'] = layer.weight.detach().cpu().numpy().astype(np.float32)
            arrays[f'b{i}'] = layer.bias.detach().cpu().numpy().astype(np.float32)
        np.savez(path, **arrays)
