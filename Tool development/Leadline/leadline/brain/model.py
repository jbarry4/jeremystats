# -*- coding: utf-8 -*-
"""Vendored unchanged from Sexton Global v2 sg/model.py (Leadline Brain).

Along-shank network for Sexton Global v1.

A residual stack of dilated 1-D convolutions over the 40 um bins of one shank. Convolutions are translation
equivariant, so a bin's call depends on its neighbourhood (receptive field about +-1.5 mm), not on where the
recorded span starts; padding outside the shank is marked by a 'valid' input channel and zeroed. Four heads:
division (15), Cosmos (12), Beryl (309) and isocortex layer (6).
"""
import torch
import torch.nn as nn
import torch.nn.functional as Fn


class ChanNorm(nn.Module):
    """LayerNorm over channels at each bin. GroupNorm would pool over the shank length, padding included, so a
    shank's calls would depend on how long the other shanks in its batch were."""

    def __init__(self, d):
        super().__init__()
        self.ln = nn.LayerNorm(d)

    def forward(self, x):
        return self.ln(x.transpose(1, 2)).transpose(1, 2)


class Block(nn.Module):
    def __init__(self, d, dil, drop):
        super().__init__()
        self.c1 = nn.Conv1d(d, d, 3, padding=dil, dilation=dil)
        self.c2 = nn.Conv1d(d, d, 1)
        self.n = ChanNorm(d)
        self.drop = nn.Dropout(drop)

    def forward(self, x, valid):
        h = self.c1(x * valid)
        h = Fn.gelu(self.n(h))
        h = self.drop(self.c2(h))
        return (x + h) * valid


class Net(nn.Module):
    def __init__(self, n_in, n_out, d=192, dils=(1, 2, 4, 8, 16, 1, 2, 4, 8, 1), drop=0.1):
        super().__init__()
        self.stem = nn.Conv1d(n_in + 1, d, 1)
        self.blocks = nn.ModuleList([Block(d, k, drop) for k in dils])
        self.heads = nn.ModuleDict({k: nn.Conv1d(d, n, 1) for k, n in n_out.items()})

    def forward(self, x, valid):
        """x: (B, n_in, L); valid: (B, 1, L). Returns {head: (B, C, L) logits}."""
        h = self.stem(torch.cat([x * valid, valid], 1)) * valid
        for b in self.blocks:
            h = b(h, valid)
        return {k: m(h) for k, m in self.heads.items()}
