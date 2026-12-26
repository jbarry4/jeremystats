"""Depth transformer with a shared, physically spaced local context."""
import torch
from torch import nn
import torch.nn.functional as F

from engine import WIDTH, HEADS, LAYERS, SHIFTS, N_FEATURES, bias


class Block(nn.Module):
    def __init__(self):
        super().__init__()
        self.ln1 = nn.LayerNorm(WIDTH)
        self.qkv = nn.Linear(WIDTH, 3*WIDTH)
        self.out = nn.Linear(WIDTH, WIDTH)
        self.ln2 = nn.LayerNorm(WIDTH)
        self.up = nn.Linear(WIDTH, 3*WIDTH)
        self.down = nn.Linear(3*WIDTH, WIDTH)
        self.drop = nn.Dropout(.12)

    def forward(self, h, mask):
        b, n, _ = h.shape
        q, k, v = self.qkv(self.ln1(h)).view(b, n, 3, HEADS, -1).permute(2, 0, 3, 1, 4)
        a = F.scaled_dot_product_attention(q, k, v, attn_mask=mask)
        h = h + self.drop(self.out(a.transpose(1, 2).reshape(b, n, WIDTH)))
        return h + self.drop(self.down(F.gelu(self.up(self.ln2(h)))))


class Transformer(nn.Module):
    def __init__(self, channels=N_FEATURES):
        super().__init__()
        self.stem = nn.Linear(channels * len(SHIFTS), WIDTH)
        self.blocks = nn.ModuleList([Block() for _ in range(LAYERS)])
        self.ln = nn.LayerNorm(WIDTH)
        self.layer = nn.Linear(WIDTH, 16)
        self.subfield = nn.Linear(WIDTH, 11)
        self.register_buffer("prior", torch.from_numpy(bias()), persistent=False)

    def forward(self, x, valid):
        n = x.shape[1]
        padded = F.pad(x * valid.unsqueeze(-1), (0, 0, 3, 3))
        h = F.gelu(self.stem(torch.cat([padded[:, 3+k:3+k+n] for k in SHIFTS], -1)))
        mask = self.prior[:, :n, :n].unsqueeze(0).masked_fill(~valid[:, None, None, :], -torch.inf)
        for block in self.blocks:
            h = block(h, mask)
        h = self.ln(h)
        return self.layer(h), self.subfield(h)
