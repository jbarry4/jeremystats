# -*- coding: utf-8 -*-
"""A network that reads a whole window (64 rows) at once.

Each row's features (the same ones the trees see, without the hand-made
context copies) become a token; a small transformer over depth lets every
row look at every other row, so layer order and spacing are learned rather
than given. Training augments with dropped rows (as bad contacts), noise,
and windows cut anywhere along the probe.

    fit_net(windows, labels, ...) -> model;  predict_net(model, windows) -> probabilities
windows: float32 (N, 64, F) with NaN for missing; labels: int (N, 64) (-1 = ignore)
"""
import math

import numpy as np

try:
    import torch
    import torch.nn as nn
except Exception:  # noqa: BLE001
    torch = None


class Net(nn.Module if torch else object):
    def __init__(self, n_feat, n_cls, d=96, heads=4, layers=4, rows=64, drop=0.1):
        super().__init__()
        self.inp = nn.Sequential(nn.Linear(2 * n_feat, d), nn.GELU(), nn.Linear(d, d))
        self.pos = nn.Parameter(torch.zeros(1, rows, d))
        enc = nn.TransformerEncoderLayer(d, heads, dim_feedforward=2 * d, dropout=drop, batch_first=True,
                                         activation='gelu', norm_first=True)
        self.enc = nn.TransformerEncoder(enc, layers)
        self.conv = nn.Conv1d(d, d, 5, padding=2)
        self.out = nn.Sequential(nn.LayerNorm(d), nn.Linear(d, n_cls))

    def forward(self, x, m):
        # x: (B, R, F) with NaNs zeroed; m: (B, R, F) 1 where present
        h = self.inp(torch.cat([x, m], dim=-1)) + self.pos[:, :x.shape[1]]
        h = self.enc(h)
        h = h + self.conv(h.transpose(1, 2)).transpose(1, 2)
        return self.out(h)


def _prep(W, mu, sd):
    m = np.isfinite(W).astype(np.float32)
    x = np.where(m > 0, (W - mu) / sd, 0.0).astype(np.float32)
    x = np.clip(x, -8, 8)
    return x, m


def fit_net(W, Y, n_cls, epochs=40, lr=2e-3, batch=128, seed=0, device=None, class_w=None, verbose=True,
            row_drop=0.1, noise=0.1, layers=4, d=96):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    dev = device or ('cuda' if torch.cuda.is_available() else 'cpu')
    flat = W.reshape(-1, W.shape[-1])
    mu = np.nanmedian(flat, axis=0)
    sd = np.nanpercentile(flat, 84, axis=0) - np.nanpercentile(flat, 16, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0).astype(np.float32)
    sd = np.where(np.isfinite(sd) & (sd > 1e-6), sd / 2, 1.0).astype(np.float32)
    net = Net(W.shape[-1], n_cls, d=d, layers=layers, rows=W.shape[1]).to(dev)
    opt = torch.optim.AdamW(net.parameters(), lr=lr, weight_decay=1e-4)
    steps = epochs * math.ceil(len(W) / batch)
    sch = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=lr, total_steps=steps)
    cw = None if class_w is None else torch.tensor(class_w, dtype=torch.float32, device=dev)
    lossf = nn.CrossEntropyLoss(weight=cw, ignore_index=-1)
    for ep in range(epochs):
        net.train()
        order = rng.permutation(len(W))
        tot = 0.0
        for i in range(0, len(W), batch):
            idx = order[i:i + batch]
            Wb = W[idx].copy()
            # augment: drop whole rows (bad contacts) and add noise to present values
            dropm = rng.random((len(idx), Wb.shape[1])) < row_drop
            Wb[dropm] = np.nan
            x, m = _prep(Wb, mu, sd)
            x = x + noise * rng.standard_normal(x.shape).astype(np.float32) * m
            xb = torch.from_numpy(x).to(dev)
            mb = torch.from_numpy(m).to(dev)
            yb = torch.from_numpy(Y[idx].astype(np.int64)).to(dev)
            logit = net(xb, mb)
            loss = lossf(logit.reshape(-1, n_cls), yb.reshape(-1))
            opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 1.0)
            opt.step()
            sch.step()
            tot += float(loss) * len(idx)
        if verbose and (ep % 10 == 9 or ep == epochs - 1):
            print('  epoch %d loss %.3f' % (ep + 1, tot / len(W)), flush=True)
    net.eval()
    return {'net': net, 'mu': mu, 'sd': sd, 'dev': dev, 'n_cls': n_cls}


def predict_net(M, W, batch=512):
    out = []
    with torch.no_grad():
        for i in range(0, len(W), batch):
            x, m = _prep(W[i:i + batch], M['mu'], M['sd'])
            lg = M['net'](torch.from_numpy(x).to(M['dev']), torch.from_numpy(m).to(M['dev']))
            out.append(torch.softmax(lg, -1).cpu().numpy())
    return np.concatenate(out)
