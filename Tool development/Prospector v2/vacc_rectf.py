# -*- coding: utf-8 -*-
"""Prospector v2, step 5d, on the VACC: a recording-level transformer.

Each event is read with +-5 s of signal around it, in two kinds of 10-sample
pieces (tokens): 48 fine ones (10 ms each, the 480 ms around the event) and
100 coarse ones (100 ms each, the whole 10 s, averaged to 100 Hz). An event
transformer turns the 148 tokens into one description of the event. A
recording transformer then reads many events of the same recording at once
-- each event's description plus when in the recording it happened -- so
every event is judged next to its neighbors. No labels from the recording
being scored are ever shown to it.

Two versions, both starting from an event transformer first taught without
labels (hidden pieces filled in) on every non-test recording:

  rec_wide   each event alone: +-5 s, no other events
  rec_all    each event with up to 191 other events of its recording

Tested on step 3's held-out sessions, inner splits and rows (rows.npz).

    python vacc_rectf.py pretrain
    python vacc_rectf.py fit <variant> <held-out index>   (3 fits: 2 inner + full)
    python vacc_rectf.py gather                           -> scores/<variant>.npz
"""
import glob
import math
import os
import sys
import time

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as Fn

ROOT = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(ROOT, "data")
RUNS = os.path.join(ROOT, "runs")
DEV = torch.device("cuda" if torch.cuda.is_available() else "cpu")
CMAX = 32
HALF = 5000                        # samples either side (1 kHz)
FINE = 240                         # fine tokens cover +-240 ms
D, HEADS, FF = 192, 6, 512
E_LAYERS, R_LAYERS = 4, 3
CTX = 192                          # events per recording-level read
TARGETS = 96                       # of which labeled targets in training
STEPS, PRE_STEPS = 8000, 40000     # an H200 does about 60 steps a second
T0 = time.time()


def log(m):
    print("[%6.0f s] %s" % (time.time() - T0, m), flush=True)


# ------------------------------------------------------------------ data
class Rec:
    """One recording's kept signal on the GPU, scaled to its noise."""

    def __init__(self, name):
        with np.load(os.path.join(DATA, name + ".npz")) as z:
            x, pos, t = z["x"], z["ev_pos"], z["ev_t"]
        c = x.shape[0]
        if c > CMAX:
            x = x[::int(math.ceil(c / CMAX))][:CMAX]
            c = x.shape[0]
        xs = x[:, ::97].astype(np.float32)
        mad = float(np.median(np.abs(xs - np.median(xs, 1, keepdims=True)))) if xs.size else 1.0
        scale = 1.0 / max(mad * 1.4826, 1e-6)
        full = np.zeros((CMAX, x.shape[1]), np.float16)
        full[:c] = np.clip(x.astype(np.float32) * scale, -30, 30)
        self.x = torch.from_numpy(full).to(DEV)
        self.pos = torch.from_numpy(pos).to(DEV)
        self.ok = self.pos >= 0
        self.valid = torch.nonzero(self.ok).squeeze(1)
        tt = np.nan_to_num(t, nan=np.nanmedian(t) if np.isfinite(t).any() else 0.0)
        self.t = torch.from_numpy(((tt - tt.min()) / 60.0).astype(np.float32)).to(DEV)

    def windows(self, ev, train):
        """[B, CMAX, 2*HALF] around events `ev` (unread ones are zeros)."""
        p = self.pos[ev].clamp(min=HALF)
        if train:
            p = p + torch.randint(-8, 9, p.shape, device=DEV)
        idx = p[:, None] + torch.arange(-HALF, HALF, device=DEV)[None]
        idx = idx.clamp(0, self.x.shape[1] - 1)
        w = self.x[:, idx].permute(1, 0, 2).float()          # [B, C, 2H]
        w = w * self.ok[ev].float()[:, None, None]
        if train:
            b = w.shape[0]
            w = w * torch.empty(b, 1, 1, device=DEV).uniform_(0.8, 1.25)
            w = w * (torch.rand(b, CMAX, 1, device=DEV) > 0.1).float()
        return w


def tokens(w):
    """[B, 148, CMAX*10]: 48 fine (10 ms) + 100 coarse (100 ms) tokens."""
    b = w.shape[0]
    f = w[..., HALF - FINE:HALF + FINE]                       # [B, C, 480]
    f = f.reshape(b, CMAX, 48, 10).permute(0, 2, 1, 3).reshape(b, 48, CMAX * 10)
    c = w.reshape(b, CMAX, 1000, 10).mean(-1)                 # 100 Hz
    c = c.reshape(b, CMAX, 100, 10).permute(0, 2, 1, 3).reshape(b, 100, CMAX * 10)
    return f, c


# ------------------------------------------------------------------ model
def encoder(layers):
    layer = nn.TransformerEncoderLayer(D, HEADS, FF, dropout=0.1, activation="gelu",
                                       batch_first=True, norm_first=True)
    return nn.TransformerEncoder(layer, layers, enable_nested_tensor=False)


class EventEncoder(nn.Module):
    def __init__(self):
        super().__init__()
        self.ef = nn.Linear(CMAX * 10, D)
        self.ec = nn.Linear(CMAX * 10, D)
        self.cls = nn.Parameter(torch.zeros(1, 1, D))
        self.mask = nn.Parameter(torch.zeros(1, 1, D))
        self.pos = nn.Parameter(torch.randn(1, 149, D) * 0.02)
        self.enc = encoder(E_LAYERS)
        self.norm = nn.LayerNorm(D)
        self.recon = nn.Linear(D, CMAX * 10)

    def forward(self, f, c, mask=None):
        h = torch.cat([self.ef(f), self.ec(c)], 1)
        if mask is not None:
            h = torch.where(mask[..., None], self.mask.expand_as(h), h)
        h = torch.cat([self.cls.expand(h.shape[0], -1, -1), h], 1) + self.pos
        return self.norm(self.enc(h))


class RecordingModel(nn.Module):
    def __init__(self, context):
        super().__init__()
        self.ev = EventEncoder()
        self.context = context
        self.time = nn.Linear(16, D)
        self.rec = encoder(R_LAYERS)
        self.norm = nn.LayerNorm(D)
        self.head = nn.Linear(D, 1)

    def time_code(self, t):
        f = torch.exp(torch.linspace(math.log(1 / 60), math.log(10.0), 8, device=t.device))
        a = t[..., None] * f
        return self.time(torch.cat([torch.sin(a), torch.cos(a)], -1))

    def forward(self, f, c, t, groups):
        """f, c: tokens of all events; t: their times; groups: [G, S] event
        indices into the batch, each row one recording-level read. Scores
        every event in every row."""
        e = self.ev(f, c)[:, 0]
        if not self.context:
            return self.head(e).squeeze(-1)[groups]
        h = e[groups] + self.time_code(t[groups])
        return self.head(self.norm(self.rec(h))).squeeze(-1)


# ------------------------------------------------------------------ training
def schedule(step, total, base):
    warm = max(1, total // 20)
    if step < warm:
        return base * step / warm
    return base * 0.5 * (1 + math.cos(math.pi * (step - warm) / max(1, total - warm)))


def pretrain():
    rows = np.load(os.path.join(DATA, "rows.npz"))
    recs = list(rows["recs"])
    n_test = int(rows["n_test"])
    names = recs[n_test:]                     # never the 10 test sessions
    R = [Rec(n) for n in names]
    weights = np.array([r.valid.numel() for r in R], float)
    weights /= weights.sum()
    log("pretraining on %d recordings, %d events" % (len(R), sum(r.valid.numel() for r in R)))
    torch.manual_seed(0)
    m = EventEncoder().to(DEV)
    opt = torch.optim.AdamW(m.parameters(), lr=3e-4, weight_decay=0.05)
    rng = np.random.default_rng(0)
    tot = 0.0
    for step in range(PRE_STEPS):
        r = R[rng.choice(len(R), p=weights)]
        ev = r.valid[torch.randint(0, r.valid.numel(), (128,), device=DEV)]
        f, c = tokens(r.windows(ev, True))
        tok = torch.cat([f, c], 1)
        mask = torch.rand(tok.shape[:2], device=DEV) < 0.4
        h = m(f, c, mask)[:, 1:]
        loss = Fn.mse_loss(m.recon(h)[mask], tok[mask])
        for g in opt.param_groups:
            g["lr"] = schedule(step, PRE_STEPS, 3e-4)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(m.parameters(), 1.0)
        opt.step()
        tot += loss.item()
        if (step + 1) % 500 == 0:
            log("  pretraining step %d/%d: fill-in error %.3f" % (step + 1, PRE_STEPS, tot / 500))
            tot = 0.0
    torch.save(m.state_dict(), os.path.join(RUNS, "event_encoder_pretrained.pt"))
    log("pretraining saved")


def fit_one(R, train_rows, context, seed):
    """train_rows [n x 3]: rec id, event index, label."""
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    m = RecordingModel(context).to(DEV)
    m.ev.load_state_dict(torch.load(os.path.join(RUNS, "event_encoder_pretrained.pt"),
                                    map_location=DEV))
    opt = torch.optim.AdamW(m.parameters(), lr=1e-4, weight_decay=0.05)
    by_rec = {}
    for rid in np.unique(train_rows[:, 0]):
        s = train_rows[train_rows[:, 0] == rid]
        by_rec[int(rid)] = (torch.from_numpy(s[:, 1]).to(DEV),
                            torch.from_numpy(s[:, 2].astype(np.float32)).to(DEV))
    rids = sorted(by_rec)
    w = np.array([by_rec[r][0].numel() for r in rids], float)
    w /= w.sum()
    y_all = train_rows[:, 2]
    pw = torch.tensor(float((y_all == 0).sum()) / max(1, (y_all == 1).sum()), device=DEV)
    m.train()
    for step in range(STEPS):
        rid = rids[rng.choice(len(rids), p=w)]
        ev_l, y_l = by_rec[rid]
        r = R[rid]
        k = min(TARGETS, ev_l.numel())
        pick = torch.randperm(ev_l.numel(), device=DEV)[:k]
        tgt, yt = ev_l[pick], y_l[pick]
        if context:
            others = r.valid[torch.randint(0, r.valid.numel(), (CTX - k,), device=DEV)]
            ev = torch.cat([tgt, others])
        else:
            ev = tgt
        f, c = tokens(r.windows(ev, True))
        out = m(f, c, r.t[ev], torch.arange(ev.numel(), device=DEV)[None])[0][:k]
        loss = Fn.binary_cross_entropy_with_logits(out, yt, pos_weight=pw)
        for g in opt.param_groups:
            g["lr"] = schedule(step, STEPS, 1e-4)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(m.parameters(), 1.0)
        opt.step()
    return m


@torch.no_grad()
def score(m, R, rows, context, draws=4):
    """Score rows [n x >=2] (rec id, event index)."""
    m.eval()
    out = np.zeros(rows.shape[0])
    for rid in np.unique(rows[:, 0]):
        sel = np.flatnonzero(rows[:, 0] == rid)
        r = R[int(rid)]
        ev_all = torch.from_numpy(rows[sel, 1]).to(DEV)
        acc = torch.zeros(sel.size, device=DEV)
        for d in range(draws if context else 1):
            g = torch.Generator(device=DEV).manual_seed(1000 + d)
            for i in range(0, sel.size, TARGETS):
                tgt = ev_all[i:i + TARGETS]
                k = tgt.numel()
                if context:
                    others = r.valid[torch.randint(0, r.valid.numel(), (CTX - k,),
                                                   device=DEV, generator=g)]
                    ev = torch.cat([tgt, others])
                else:
                    ev = tgt
                f, c = tokens(r.windows(ev, False))
                s = m(f, c, r.t[ev], torch.arange(ev.numel(), device=DEV)[None])[0][:k]
                acc[i:i + k] += torch.sigmoid(s)
        out[sel] = (acc / (draws if context else 1)).cpu().numpy()
        out[sel[~r.ok[ev_all].cpu().numpy()]] = 0.0          # never read: never Spike
    return out


def fit(variant, h):
    rows = np.load(os.path.join(DATA, "rows.npz"))
    recs = list(rows["recs"])
    n_lab = int(rows["n_labeled"])
    R = {}
    for i in range(n_lab):
        R[i] = Rec(recs[i])
    context = variant == "rec_all"
    tr, te = rows["train_%d" % h], rows["test_%d" % h]
    inner = np.zeros(tr.shape[0])
    for f in (0, 1):
        t1 = time.time()
        m = fit_one(R, tr[tr[:, 3] != f][:, :3], context, seed=h * 10 + f)
        b = tr[:, 3] == f
        inner[b] = score(m, R, tr[b], context)
        log("  %s held out %d, inner fold %d: %.0f s" % (variant, h, f, time.time() - t1))
    t1 = time.time()
    m = fit_one(R, tr[:, :3], context, seed=h * 10 + 2)
    test = score(m, R, te, context)
    from sklearn.metrics import roc_auc_score
    log("  %s held out %d (%s): AUC %.3f (%.0f s)"
        % (variant, h, recs[h], roc_auc_score(te[:, 2], test), time.time() - t1))
    np.savez(os.path.join(RUNS, "%s_h%d.npz" % (variant, h)), inner=inner, test=test)


def gather():
    os.makedirs(os.path.join(RUNS, "scores"), exist_ok=True)
    rows = np.load(os.path.join(DATA, "rows.npz"))
    H = int(rows["n_test"])
    for variant in ("rec_wide", "rec_all"):
        got = sorted(glob.glob(os.path.join(RUNS, "%s_h*.npz" % variant)))
        if len(got) < H:
            log("%s: %d of %d held-out sessions done" % (variant, len(got), H))
            continue
        out = {}
        for h in range(H):
            with np.load(os.path.join(RUNS, "%s_h%d.npz" % (variant, h))) as z:
                out["inner_%d" % h] = z["inner"]
                out["test_%d" % h] = z["test"]
        np.savez_compressed(os.path.join(RUNS, "scores", variant + ".npz"), **out)
        log("%s gathered" % variant)


if __name__ == "__main__":
    log("device: %s" % (torch.cuda.get_device_name(0) if DEV.type == "cuda" else "CPU"))
    if sys.argv[1] == "pretrain":
        pretrain()
    elif sys.argv[1] == "fit":
        fit(sys.argv[2], int(sys.argv[3]))
    else:
        gather()
