# -*- coding: utf-8 -*-
"""Sexton-T: a transformer over a probe's depth rows and time patches (SEXTON_V3_PLAN.md section 7).

Tokens per row: 10 time patches (205 ms each) + 1 summary token (the v2 features of that row).
  patch token = LFP and CSD through a learned filterbank (kernels start as band-passes: theta, beta,
                slow and fast gamma, 100-150 Hz, ripple, HF) -> log power per kernel -> linear
              + fast-band envelopes (HF 300-600 Hz, MUA 600-6,000 Hz) when the source has them, else a
                learned "absent" vector
  summary token = v2 features (value and present-mask) -> linear
Every token gets: a depth code (sinusoids of the row's depth in um), a time-slot embedding, and a
recording code (which streams exist, the Nyquist, the probe family, the row spacing). Never the dataset.
Blocks alternate attention down the probe (rows, per time slot) and along time (per row), then an MLP.
Outputs per row: layer (16), subfield (11), region (7), and one logit per landmark (softmax over rows).
"""
import math

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

from . import cfg
from .data import LANDMARKS, N_LAYER, N_REG, N_SUB

N_T = 10
PATCH = cfg.WIN_N // N_T  # 256
BANDS = [(4, 8), (6, 10), (15, 30), (30, 50), (60, 100), (100, 150), (150, 250), (300, 600)]


def bandpass_kernels(n_free=24, length=129, fs=cfg.FS, seed=0):
    t = (np.arange(length) - length // 2) / fs
    win = np.hamming(length)
    ks = []
    for lo, hi in BANDS:
        hi = min(hi, fs / 2 * 0.98)
        h = (2 * hi * np.sinc(2 * hi * t) - 2 * lo * np.sinc(2 * lo * t)) * win
        ks.append(h / (np.linalg.norm(h) + 1e-9))
    rng = np.random.default_rng(seed)
    for _ in range(n_free):
        h = rng.standard_normal(length) * win
        ks.append(h / (np.linalg.norm(h) + 1e-9))
    return np.stack(ks, 0).astype(np.float32)


class Filterbank(nn.Module):
    def __init__(self, in_ch=2, n_free=24, length=129):
        super().__init__()
        k = torch.from_numpy(bandpass_kernels(n_free, length))
        self.n = k.shape[0]
        w = k[:, None, :].repeat(1, in_ch, 1) / math.sqrt(in_ch)
        self.conv = nn.Conv1d(in_ch, self.n, length, padding=length // 2, bias=False)
        with torch.no_grad():
            self.conv.weight.copy_(w)

    def forward(self, x):
        """x: (N, in_ch, T) -> (N, n_kernels, N_T) log power per patch."""
        y = self.conv(x)
        p = (y ** 2).reshape(y.shape[0], y.shape[1], N_T, -1).mean(-1)
        return torch.log(p + 1e-4)


def depth_code(depth_um, d_model):
    """Sinusoids of depth (um) at wavelengths from 20 um to 5 mm."""
    n = d_model // 2
    wl = torch.exp(torch.linspace(math.log(20.0), math.log(5000.0), n, device=depth_um.device))
    a = depth_um[..., None] * (2 * math.pi / wl)
    return torch.cat([torch.sin(a), torch.cos(a)], -1)


def csd_rows(V, depth):
    """-d2V/dz2 with each row's true spacing; ends copied. V: (B, R, T); depth: (B, R) um."""
    dz1 = (depth[:, 1:-1] - depth[:, :-2]).clamp(min=1.0)
    dz2 = (depth[:, 2:] - depth[:, 1:-1]).clamp(min=1.0)
    a = 2.0 / (dz1 * (dz1 + dz2))
    b = -2.0 / (dz1 * dz2)
    c = 2.0 / (dz2 * (dz1 + dz2))
    mid = -(a[..., None] * V[:, :-2] + b[..., None] * V[:, 1:-1] + c[..., None] * V[:, 2:]) * 400.0
    return torch.cat([mid[:, :1], mid, mid[:, -1:]], 1)


class Block(nn.Module):
    def __init__(self, d, heads, drop=0.1, drop_path=0.0):
        super().__init__()
        self.n1, self.n2, self.n3 = nn.LayerNorm(d), nn.LayerNorm(d), nn.LayerNorm(d)
        self.qkv_d = nn.Linear(d, 3 * d)
        self.out_d = nn.Linear(d, d)
        self.qkv_t = nn.Linear(d, 3 * d)
        self.out_t = nn.Linear(d, d)
        self.mlp = nn.Sequential(nn.Linear(d, 4 * d), nn.GELU(), nn.Dropout(drop), nn.Linear(4 * d, d))
        self.h = heads
        self.drop = drop
        self.dp = drop_path

    def _attn(self, x, qkv, out, mask):
        N, L, D = x.shape
        q, k, v = qkv(x).reshape(N, L, 3, self.h, D // self.h).permute(2, 0, 3, 1, 4)
        y = F.scaled_dot_product_attention(q, k, v, attn_mask=mask, dropout_p=self.drop if self.training else 0.0)
        return out(y.transpose(1, 2).reshape(N, L, D))

    def _dp(self, y):
        if self.training and self.dp > 0:
            keep = (torch.rand(y.shape[0], *([1] * (y.dim() - 1)), device=y.device) > self.dp).to(y.dtype)
            return y * keep / (1 - self.dp)
        return y

    def forward(self, x, rowmask):
        B, R, T, D = x.shape
        # down the probe: rows attend to rows, separately for every time slot
        xd = self.n1(x).permute(0, 2, 1, 3).reshape(B * T, R, D)
        m = rowmask[:, None, None, :].repeat_interleave(T, 0) > 0  # (B*T, 1, 1, R) keys allowed
        yd = self._attn(xd, self.qkv_d, self.out_d, m).reshape(B, T, R, D).permute(0, 2, 1, 3)
        x = x + self._dp(yd)
        # along time: each row's slots attend to each other
        xt = self.n2(x).reshape(B * R, T, D)
        yt = self._attn(xt, self.qkv_t, self.out_t, None).reshape(B, R, T, D)
        x = x + self._dp(yt)
        return x + self._dp(self.mlp(self.n3(x)))


# The per-lab convention table is held in units of 100 um: Adam moves a parameter by about the learning rate per
# step, so a table held in um could drift only about 10 um in a whole run (12-14: arm D's table never left 0).
CONV_SCALE_UM = 100.0


class _GradReverse(torch.autograd.Function):
    """Identity going forward; the gradient comes back multiplied by -lam (domain-adversarial training)."""

    @staticmethod
    def forward(ctx, x, lam):
        ctx.lam = float(lam)
        return x.view_as(x)

    @staticmethod
    def backward(ctx, g):
        return -ctx.lam * g, None


class SextonT(nn.Module):
    def __init__(self, n_feat, d=192, layers=8, heads=6, drop=0.1, drop_path=0.1, n_free=24, use_csd=True,
                 fixed_fb=False, n_labs=0, n_src=0):
        super().__init__()
        # round 6 (train.py --dann): a head that guesses each row's training source from its embedding, through a
        # gradient reversal, so the trunk is pushed to forget which lab a probe came from
        self.n_src = n_src
        self.grl_lambda = 0.0
        if n_src:
            self.h_src = nn.Sequential(nn.Linear(d, d), nn.GELU(), nn.Linear(d, n_src))
        # per-lab label conventions (loss only; the trunk stays lab-blind): a depth shift in um per lab and class
        self.n_labs = n_labs
        if n_labs:  # per lab and border type (upper class x 16 + lower class), in units of CONV_SCALE_UM
            self.conv_shift = nn.Parameter(torch.zeros(n_labs, N_LAYER * N_LAYER))
        self.d = d
        self.use_csd = use_csd
        self.fb = Filterbank(2, n_free)
        if fixed_fb:
            self.fb.conv.weight.requires_grad_(False)
        self.patch = nn.Sequential(nn.Linear(self.fb.n, d), nn.GELU(), nn.Linear(d, d))
        self.fast = nn.Linear(2, d)
        self.fast_absent = nn.Parameter(torch.zeros(d))
        self.lfp_absent = nn.Parameter(torch.zeros(d))
        self.summ = nn.Sequential(nn.Linear(2 * max(1, n_feat), d), nn.GELU(), nn.Linear(d, d))
        self.n_feat = n_feat
        self.slot = nn.Parameter(torch.zeros(N_T + 1, d))
        nn.init.normal_(self.slot, std=0.02)
        self.depth_proj = nn.Linear(d, d)
        self.meta = nn.Sequential(nn.Linear(6, d), nn.GELU(), nn.Linear(d, d))
        self.family = nn.Embedding(5, d)
        dps = np.linspace(0, drop_path, layers)
        self.blocks = nn.ModuleList([Block(d, heads, drop, float(dps[i])) for i in range(layers)])
        self.norm = nn.LayerNorm(d)
        self.h_layer = nn.Linear(d, N_LAYER)
        self.h_sub = nn.Linear(d, N_SUB)
        self.h_reg = nn.Linear(d, N_REG)
        self.h_lm = nn.Linear(d, len(LANDMARKS))
        self.h_recon = nn.Linear(d, self.fb.n)  # masked-patch pretraining target (filterbank log powers)

    def conv_table(self):
        """The per-lab label conventions in um (labs x border types), or None without --conv-labs."""
        return self.conv_shift * CONV_SCALE_UM if self.n_labs else None

    def tokens(self, b, mask_patches=None):
        lfp, depth = b['lfp'], b['depth']
        B, R, T = lfp.shape
        C = csd_rows(lfp, depth) if self.use_csd else torch.zeros_like(lfp)
        x2 = torch.stack([lfp, C], 2).reshape(B * R, 2, T)
        pw = self.fb(x2).reshape(B, R, self.fb.n, N_T).permute(0, 1, 3, 2)  # (B, R, N_T, K)
        tok = self.patch(pw)
        has_lfp = b['meta'][:, 0][:, None, None, None]
        tok = tok * has_lfp + self.lfp_absent * (1 - has_lfp)
        fe = b['fast']  # (B, R, 2, Tf); Tf = 512 does not split into 10 equal slots
        fp = F.adaptive_avg_pool1d(fe.reshape(B * R * 2, 1, fe.shape[-1]), N_T).reshape(B, R, 2, N_T)
        fp = fp.permute(0, 1, 3, 2)  # (B, R, N_T, 2)
        has_fast = b['meta'][:, 1][:, None, None, None]
        tok = tok + self.fast(fp) * has_fast + self.fast_absent * (1 - has_fast)
        if mask_patches is not None:
            tok = torch.where(mask_patches[..., None], self.lfp_absent.expand_as(tok), tok)
        sm = torch.cat([b['feat'], b['fmask']], -1) if self.n_feat else torch.zeros(B, R, 2, device=lfp.device)
        st = self.summ(sm)[:, :, None, :]
        x = torch.cat([tok, st], 2) + self.slot[None, None]
        dc = self.depth_proj(depth_code(depth, self.d))[:, :, None, :]
        mc = (self.meta(b['meta']) + self.family(b['meta'][:, 4].long().clamp(0, 4)))[:, None, None, :]
        return x + dc + mc, pw

    def forward(self, b, mask_patches=None):
        x, pw = self.tokens(b, mask_patches)
        rm = b['rowmask']
        for blk in self.blocks:
            x = blk(x, rm)
        x = self.norm(x)
        h = x.mean(2)  # per row
        out = {'layer': self.h_layer(h), 'sub': self.h_sub(h), 'reg': self.h_reg(h),
               'lm': self.h_lm(h).masked_fill(rm[..., None] == 0, -1e4), 'pw': pw}
        if self.n_src:
            out['src'] = self.h_src(_GradReverse.apply(h, self.grl_lambda))
        if mask_patches is not None:
            out['recon'] = self.h_recon(x[:, :, :N_T])
        return out


def claim_loss(out, b):
    """Multiple-instance loss for probe-level region claims ("this probe passes through CA1"): the probe's most
    claim-like row should be confidently in the claimed subfield (max over rows of log p; a noisy-OR is
    already near 1 for a 64-row probe at chance). Zero when no sample in the batch has a claim."""
    rm = b['rowmask']
    cl = b.get('claim')
    if cl is None or not bool((cl >= 0).any()):
        return torch.zeros((), device=rm.device)
    sel = cl >= 0
    lps = torch.log_softmax(out['sub'].float()[sel], -1)  # (b, R, N_SUB)
    idx = cl[sel][:, None, None].expand(-1, lps.shape[1], 1)
    lp = lps.gather(-1, idx).squeeze(-1).masked_fill(rm[sel] == 0, -1e4)  # (b, R)
    return -lp.max(-1).values.mean()


def warp_targets(soft, sw, depth, rowmask, lab, bd, bt, table):
    """A lab's labels moved into the consensus frame (TRACK 1b). Each labelled border (depth bd, type bt = upper
    class x 16 + lower class) sits table[lab, bt] um deeper in that lab's convention than in the consensus; the
    offset is interpolated between borders (constant beyond the first and last), and the target at row r is the
    lab's soft label at depth z_r + offset(z_r) (linear between rows). Samples with lab -1 are unchanged.
    soft (B, R, K), sw (B, R), depth (B, R) um, bd (B, M) um (NaN pads), bt (B, M) long (-1 pads)."""
    use = lab >= 0
    if not bool(use.any()):
        return soft, sw
    B, R, K = soft.shape
    off_b = torch.zeros_like(bd)
    ok = (bt >= 0) & torch.isfinite(bd) & use[:, None]
    li = lab.clamp(min=0)[:, None].expand_as(bt)
    off_b = torch.where(ok, table[li, bt.clamp(min=0)], off_b)
    bdf = torch.where(ok, bd, torch.full_like(bd, float('inf')))
    # offsets at the rows: piecewise-linear in depth between the borders
    j = torch.searchsorted(bdf.contiguous(), depth.contiguous())  # (B, R): first border below the row
    nb = ok.sum(1)
    j0 = (j - 1).clamp(min=0)
    j1 = torch.minimum(j, (nb - 1).clamp(min=0)[:, None])
    d0, d1 = torch.gather(bdf, 1, j0), torch.gather(bdf, 1, j1)
    o0, o1 = torch.gather(off_b, 1, j0), torch.gather(off_b, 1, j1)
    t = torch.where(torch.isfinite(d1 - d0) & (d1 > d0), (depth - d0) / (d1 - d0).clamp(min=1e-6), torch.zeros_like(depth))
    off = torch.where(j <= 0, o1, torch.where(j >= nb[:, None], o0, o0 + t.clamp(0, 1) * (o1 - o0)))
    off = torch.where((nb > 0)[:, None] & use[:, None], off, torch.zeros_like(off))
    pitch = ((depth[:, 1:] - depth[:, :-1]) * (rowmask[:, 1:] * rowmask[:, :-1])).sum(1) / \
        (rowmask[:, 1:] * rowmask[:, :-1]).sum(1).clamp(min=1.0)
    x = (depth + off) / pitch.clamp(min=1.0)[:, None]  # source row (fractional)
    n = rowmask.sum(1).clamp(min=1)
    x = torch.minimum(x.clamp(min=0.0), (n - 1)[:, None])
    i0 = x.floor().long()
    f = (x - i0.float())[..., None]
    i1 = torch.minimum(i0 + 1, (n - 1).long()[:, None])
    s2 = (1 - f) * torch.gather(soft, 1, i0[..., None].expand(B, R, K)) + f * torch.gather(soft, 1, i1[..., None].expand(B, R, K))
    w2 = (1 - f[..., 0]) * torch.gather(sw, 1, i0) + f[..., 0] * torch.gather(sw, 1, i1)
    soft2 = torch.where(use[:, None, None], s2, soft)
    sw2 = torch.where(use[:, None], w2 * rowmask, sw)
    return soft2, sw2


def convention_prior(shift_um_table, consensus_sd=10.0, sd=100.0):
    """Lab consensus (the labs' shifts average to zero per class, SD consensus_sd um) and a prior toward no shift."""
    m = shift_um_table.mean(0)
    return 0.5 * ((m / consensus_sd) ** 2).sum() + 0.5 * ((shift_um_table / sd) ** 2).mean()


def shift_layer_loss(logp, soft, sw, shift_sd, max_shift, pooled=False):
    """Layer loss with a latent label shift per sample: atlas labels carry each probe's registration error
    (50-150 um), so each atlas-labelled sample's labels may slide by d rows, d marginalised under a prior
    N(0, shift_sd) (rows); samples with shift_sd 0 (hand labels) are scored unshifted. Per sample:
    -(1/N0) log sum_d prior(d) exp(-N0 * mean CE at shift d), with N0 its labelled weight at d = 0 (the mean
    per shift keeps labels pushed off the ends from looking like a better fit). Pooled over samples by N0."""
    B, R, K = soft.shape
    ds = list(range(-max_shift, max_shift + 1))
    Ls, Ws = [], []
    for d in ds:
        t = torch.roll(soft, d, dims=1)  # row r takes the label of row r - d
        w = torch.roll(sw, d, dims=1)
        if d > 0:
            w = torch.cat([torch.zeros_like(w[:, :d]), w[:, d:]], 1)
        elif d < 0:
            w = torch.cat([w[:, :d], torch.zeros_like(w[:, d:])], 1)
        Ls.append((-(t * logp).sum(-1) * w).sum(1))
        Ws.append(w.sum(1))
    L, W = torch.stack(Ls, 1), torch.stack(Ws, 1)  # (B, S)
    Lm = L / W.clamp(min=1e-6)
    n0 = W[:, max_shift]
    dv = torch.tensor(ds, device=soft.device, dtype=torch.float32)[None, :]
    sd = shift_sd[:, None].float()
    logprior = torch.where(sd > 0, -0.5 * (dv / sd.clamp(min=1e-3)) ** 2,
                           torch.where(dv == 0, torch.zeros_like(dv), torch.full_like(dv, -1e4)))
    logprior = torch.where(W > 0, logprior, torch.full_like(logprior, -1e4))
    nn0 = n0.clamp(min=1e-6)[:, None]
    per = -torch.logsumexp(logprior - nn0 * Lm, dim=1) / nn0[:, 0]
    per = per + torch.logsumexp(logprior, dim=1) / nn0[:, 0]  # a prior constant per sample, not a cost
    has = n0 > 0
    if pooled:
        return (per[has] * n0[has]).sum(), n0[has].sum()
    if not bool(has.any()):
        return torch.zeros((), device=soft.device)
    return (per[has] * n0[has]).sum() / n0[has].sum().clamp(min=1.0)


def cand_layer_loss(logp, cand, cand_lp, w):
    """Layer loss over candidate tracks (TRACK_ANCHORED.md 1c): an atlas probe's true labels are one of its
    candidate sequences (tools/candidate_tracks.py) under a prior. Per sample:
    -(1/N0) log sum_k prior_k exp(-N0 * mean CE of candidate k), plus the prior's own constant, so the best-fitting
    plausible track carries the loss. cand (B, K, R) class or -1; cand_lp (B, K) log prior (-1e4 pads);
    w (B, R) row weights. Returns (weighted sum, weight)."""
    B, K, R = cand.shape
    valid = cand >= 0
    ce = -torch.gather(logp[:, None, :, :].expand(B, K, R, logp.shape[-1]), 3,
                       cand.clamp(min=0)[..., None]).squeeze(-1)
    wk = w[:, None, :] * valid.float()
    Lm = (ce * wk).sum(-1) / wk.sum(-1).clamp(min=1e-6)
    n0 = w.sum(-1)
    lp = torch.where(wk.sum(-1) > 0, cand_lp, torch.full_like(cand_lp, -1e4))
    nn0 = n0.clamp(min=1e-6)[:, None]
    per = (-torch.logsumexp(lp - nn0 * Lm, dim=1) + torch.logsumexp(lp, dim=1)) / nn0[:, 0]
    return (per * n0).sum(), n0.sum()


def losses(out, b, w_lm=0.1, w_claim=0.2, max_shift=0, cand=False, anchors=(), w_anchor=0.2, conv_table=None,
           atlas_layer_off=False):
    rm = b['rowmask']
    logp = F.log_softmax(out['layer'].float(), -1)
    sw = b['soft_w'] * rm
    if conv_table is not None and 'lab' in b:
        # hand-labelled samples: the lab's labels are moved into the consensus frame (TRACK 1b)
        soft_w, sw = warp_targets(b['soft'], sw, b['depth'], rm, b['lab'], b['cv_bd'], b['cv_bt'], conv_table)
        b = dict(b, soft=soft_w)
    B = rm.shape[0]
    has_c = ((b['cand_lp'][:, 0] > -1e3) if (cand and 'cand_lp' in b)
             else torch.zeros(B, dtype=torch.bool, device=rm.device))
    if atlas_layer_off and bool(has_c.any()):  # curriculum stage 1: atlas probes train the subfield/region heads only
        sw = sw * (~has_c).float()[:, None]
        has_c = torch.zeros_like(has_c)
    has_s = ((b['shift_sd'] > 0) & ~has_c) if (max_shift > 0 and 'shift_sd' in b) else torch.zeros_like(has_c)
    rest = ~(has_c | has_s)
    tot, wt = torch.zeros((), device=rm.device), torch.zeros((), device=rm.device)
    if bool(has_c.any()):  # atlas probes over their candidate tracks
        cs, cw = cand_layer_loss(logp[has_c], b['cand'][has_c], b['cand_lp'][has_c], sw[has_c])
        tot, wt = tot + cs, wt + cw
    if bool(has_s.any()):  # labels that may slide a little (per-probe shift, tight prior for hand labels)
        ss, sws = shift_layer_loss(logp[has_s], b['soft'][has_s], sw[has_s], b['shift_sd'][has_s], max_shift,
                                   pooled=True)
        tot, wt = tot + ss, wt + sws
    if bool(rest.any()):
        l_r = -(b['soft'][rest] * logp[rest]).sum(-1)
        tot, wt = tot + (l_r * sw[rest]).sum(), wt + sw[rest].sum()
    l_layer = tot / wt.clamp(min=1.0)
    l_sub = F.cross_entropy(out['sub'].float().reshape(-1, N_SUB), b['sub'].reshape(-1), ignore_index=-1)
    l_reg = F.cross_entropy(out['reg'].float().reshape(-1, N_REG), b['reg'].reshape(-1), ignore_index=-1)
    if torch.isnan(l_sub):
        l_sub = torch.zeros((), device=rm.device)
    if torch.isnan(l_reg):
        l_reg = torch.zeros((), device=rm.device)
    lm = b['lm']
    have = lm >= 0
    if have.any():
        lg = out['lm'].float().permute(0, 2, 1)  # (B, n_lm, R)
        l_lm = F.cross_entropy(lg[have], lm[have])
    else:
        l_lm = torch.zeros((), device=rm.device)
    l_claim = claim_loss(out, b) if w_claim > 0 else torch.zeros((), device=rm.device)
    if anchors and w_anchor > 0 and 'anc_d' in b:
        from . import anchors as A
        from .labels import common
        l_anc = A.anchor_loss(out['layer'], b, common().CI, anchors)
    else:
        l_anc = torch.zeros((), device=rm.device)
    l_conv = convention_prior(conv_table) if conv_table is not None else torch.zeros((), device=rm.device)
    total = l_layer + 0.5 * l_sub + 0.25 * l_reg + w_lm * l_lm + w_claim * l_claim + w_anchor * l_anc + 0.01 * l_conv
    return total, {'layer': float(l_layer), 'sub': float(l_sub), 'reg': float(l_reg), 'lm': float(l_lm),
                   'claim': float(l_claim), 'anchor': float(l_anc), 'conv': float(l_conv)}


def n_params(m):
    return sum(p.numel() for p in m.parameters() if p.requires_grad)
