"""Sexton v5 depth transformer. The v4 network with its size, normalization and source head made settable."""
import numpy as np
import torch
from torch import nn
import torch.nn.functional as F

LENGTH = 104
SHIFTS = (0, -1, 1, -3, 3)
# At a 20 um pitch the stem also sees the next contacts (20 um), and keeps the v4 reach (40, 120 um).
SHIFTS20 = (0, -1, 1, -2, 2, -6, 6)
BANDS, PER_BAND = 7, 12
# Value columns: 11 per band. Column 11 of each band and the last column (bad contact) are flags.
VALUES = [b * PER_BAND + j for b in range(BANDS) for j in range(PER_BAND - 1)]


def shifts(pitch=40):
    return SHIFTS if pitch == 40 else SHIFTS20


def bias(heads, pitch=40):
    """Fixed attention kernels on physical depth. The first four match v4. Token distances are
    scaled so that every kernel keeps its physical width at any pitch."""
    s = 40 / pitch
    i = np.arange(int(round(LENGTH * s)))
    d = i[None, :] - i[:, None]
    kernels = [-abs(d) / (3 * s), -abs(d + 6 * s) / (6 * s), -abs(d - 6 * s) / (6 * s), d * 0,
               -abs(d) / (1.5 * s), -abs(d) / (8 * s), -abs(d + 12 * s) / (10 * s), -abs(d - 12 * s) / (10 * s)]
    return np.stack([kernels[h % len(kernels)] for h in range(heads)]).astype("f")


def standardize(x, valid):
    """Per-probe z-score of the value columns over valid contacts (instance normalization)."""
    v = x[:, :, VALUES]
    m = valid.unsqueeze(-1).to(v.dtype)
    n = m.sum(1, keepdim=True).clamp_min(1)
    mu = (v * m).sum(1, keepdim=True) / n
    sd = ((((v - mu) ** 2) * m).sum(1, keepdim=True) / n + 1e-3).sqrt()
    return ((v - mu) / sd) * m


def hidden_mix(h, valid, p, alpha):
    """MixStyle on token features: per-probe channel statistics swapped between probes."""
    b = h.shape[0]
    m = valid.unsqueeze(-1).to(h.dtype)
    n = m.sum(1, keepdim=True).clamp_min(1)
    mu = (h * m).sum(1, keepdim=True) / n
    sd = ((((h - mu) ** 2) * m).sum(1, keepdim=True) / n + 1e-4).sqrt()
    perm = torch.randperm(b, device=h.device)
    lam = torch.distributions.Beta(alpha, alpha).sample((b, 1, 1)).to(h.device, h.dtype)
    mu2, sd2 = lam * mu + (1 - lam) * mu[perm], lam * sd + (1 - lam) * sd[perm]
    use = torch.rand(b, 1, 1, device=h.device) < p
    return torch.where(use, (h - mu) / sd * sd2 + mu2, h)


class Reverse(torch.autograd.Function):
    @staticmethod
    def forward(ctx, x, scale):
        ctx.scale = scale
        return x.view_as(x)

    @staticmethod
    def backward(ctx, grad):
        return -ctx.scale * grad, None


class Block(nn.Module):
    def __init__(self, width, heads, drop):
        super().__init__()
        self.heads = heads
        self.width = width
        self.ln1 = nn.LayerNorm(width)
        self.qkv = nn.Linear(width, 3 * width)
        self.out = nn.Linear(width, width)
        self.ln2 = nn.LayerNorm(width)
        self.up = nn.Linear(width, 3 * width)
        self.down = nn.Linear(3 * width, width)
        self.drop = nn.Dropout(drop)

    def forward(self, h, mask):
        b, n, _ = h.shape
        q, k, v = self.qkv(self.ln1(h)).view(b, n, 3, self.heads, -1).permute(2, 0, 3, 1, 4)
        a = F.scaled_dot_product_attention(q, k, v, attn_mask=mask)
        h = h + self.drop(self.out(a.transpose(1, 2).reshape(b, n, self.width)))
        return h + self.drop(self.down(F.gelu(self.up(self.ln2(h)))))


class Net(nn.Module):
    def __init__(self, channels, width=96, heads=4, layers=3, drop=.12, pnorm="none", sources=0, pitch=40):
        super().__init__()
        self.pnorm = pnorm
        self.shifts = shifts(pitch)
        self.pad = max(abs(k) for k in self.shifts)
        extra = len(VALUES) if pnorm == "cat" else 0
        if pnorm == "only":
            extra = 0
        self.stem = nn.Linear((channels + extra) * len(self.shifts), width)
        self.blocks = nn.ModuleList([Block(width, heads, drop) for _ in range(layers)])
        self.ln = nn.LayerNorm(width)
        self.layer = nn.Linear(width, 16)
        self.subfield = nn.Linear(width, 11)
        self.source = nn.Sequential(nn.Linear(width, width), nn.GELU(), nn.Linear(width, sources)) if sources else None
        self.register_buffer("prior", torch.from_numpy(bias(heads, pitch)), persistent=False)

    def forward(self, x, valid, reverse=0., hmix=0., alpha=.1):
        n = x.shape[1]
        x = x * valid.unsqueeze(-1)
        if self.pnorm == "cat":
            x = torch.cat([x, standardize(x, valid)], -1)
        elif self.pnorm == "only":
            x = x.clone()
            x[:, :, VALUES] = standardize(x, valid)
        p = self.pad
        padded = F.pad(x, (0, 0, p, p))
        h = F.gelu(self.stem(torch.cat([padded[:, p + k:p + k + n] for k in self.shifts], -1)))
        if self.training and hmix > 0:
            h = hidden_mix(h, valid, hmix, alpha)
        mask = self.prior[:, :n, :n].unsqueeze(0).masked_fill(~valid[:, None, None, :], -torch.inf)
        for block in self.blocks:
            h = block(h, mask)
        h = self.ln(h)
        src = self.source(Reverse.apply(h, reverse)) if self.source is not None and reverse > 0 else None
        return self.layer(h), self.subfield(h), src
