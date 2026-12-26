# -*- coding: utf-8 -*-
"""Prospector v2, step 5: a transformer that reads the raw signal.

The signal around each event (every other channel, 1 kHz, +-250 ms; see
extract_raw.py) is cut into 10 ms pieces. Each piece -- all channels at once
-- is one "token", the way a language model cuts text into words. A stack of
self-attention layers lets every piece look at every other piece, and a
summary token at the front is read out as the spike score.

Two versions, tested exactly as steps 3 and 4 (same held-out sessions, same
inner splits, same bars), and saved in step 3's format so step 4 can use
them as ensemble members:

  tf_pre      first taught without labels: 40% of the pieces are hidden and
              the model learns to fill them in (as language models learn by
              predicting hidden words), on PTEN and on every pooled set that
              is not one of the 10 test sessions; then taught the labels
  tf_scratch  taught the labels only, from a blank start

Runs on the GPU, in its own Python (torch is not in Jarvis's):
    %LOCALAPPDATA%\\prospector_v2_venv\\Scripts\\python.exe step5_transformer.py
"""
import glob
import json
import math
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import step3_models as S3  # noqa: E402

import torch  # noqa: E402
import torch.nn as nn  # noqa: E402
import torch.nn.functional as Fn  # noqa: E402

OUT = S3.OUT
RAW = os.path.join(OUT, "raw")
SC = S3.SC
DEV = torch.device("cuda" if torch.cuda.is_available() else "cpu")
PATCH = 10                 # samples per token (10 ms)
CROP = 480                 # samples the model sees (48 tokens), +-240 ms
CMAX = 32                  # channels (fewer are padded with zeros)
D, LAYERS, HEADS, FF = 128, 4, 4, 256
PRE_EPOCHS, FT_EPOCHS, SCRATCH_EPOCHS = 30, 6, 10
BATCH = 256
log = S3.log


# ---------------------------------------------------------------- data
def load_raw(path):
    """[n x CMAX x 501] float16 (scaled to the recording's noise), ok."""
    with np.load(path) as z:
        x, ok = z["x"], z["ok"]
    n, c, t = x.shape
    out = np.zeros((n, CMAX, t), np.float16)
    if c == 0 or not ok.any():
        return out, np.zeros(n, bool)
    if c > CMAX:                     # a denser probe: every k-th channel
        x = x[:, ::int(math.ceil(c / CMAX))][:, :CMAX]
        c = x.shape[1]
    v = x[ok][:, :c].astype(np.float32)
    # One scale per recording: the median absolute deviation of its signal.
    mad = float(np.median(np.abs(v - np.median(v, axis=-1, keepdims=True))))
    scale = 1.0 / max(mad * 1.4826, 1e-6)
    out[:, :c] = np.clip(x[:, :c].astype(np.float32) * scale, -30, 30).astype(np.float16)
    return out, ok


def gather(K, P):
    """Raw windows in step 3's row order: per KCNT1 session, and PTEN."""
    kx, kok = [], []
    for k in K:
        x, ok = load_raw(os.path.join(RAW, "K_" + S3.safe(k["label"]) + ".npz"))
        kx.append(x[k["idx"]])
        kok.append(ok[k["idx"]])
    px, pok = [], []
    for label, idx in P["idx"]:
        x, ok = load_raw(os.path.join(RAW, "P_" + S3.safe(label) + ".npz"))
        px.append(x[idx])
        pok.append(ok[idx])
    return kx, kok, np.concatenate(px), np.concatenate(pok)


def unlabeled():
    xs = []
    for path in sorted(glob.glob(os.path.join(RAW, "U_*.npz"))):
        x, ok = load_raw(path)
        xs.append(x[ok])
    return np.concatenate(xs)


# ---------------------------------------------------------------- model
class EventTransformer(nn.Module):
    def __init__(self):
        super().__init__()
        self.n_tok = CROP // PATCH
        self.embed = nn.Linear(CMAX * PATCH, D)
        self.cls = nn.Parameter(torch.zeros(1, 1, D))
        self.mask_tok = nn.Parameter(torch.zeros(1, 1, D))
        self.pos = nn.Parameter(torch.randn(1, self.n_tok + 1, D) * 0.02)
        layer = nn.TransformerEncoderLayer(D, HEADS, FF, dropout=0.1,
                                           activation="gelu", batch_first=True,
                                           norm_first=True)
        self.enc = nn.TransformerEncoder(layer, LAYERS, enable_nested_tensor=False)
        self.norm = nn.LayerNorm(D)
        self.recon = nn.Linear(D, CMAX * PATCH)       # pretraining head
        self.head = nn.Linear(D, 1)                   # spike score

    def tokens(self, x):
        b = x.shape[0]
        return x.reshape(b, CMAX, self.n_tok, PATCH).permute(0, 2, 1, 3).reshape(
            b, self.n_tok, CMAX * PATCH)

    def encode(self, tok, mask=None):
        h = self.embed(tok)
        if mask is not None:
            h = torch.where(mask[..., None], self.mask_tok.expand_as(h), h)
        h = torch.cat([self.cls.expand(h.shape[0], -1, -1), h], 1) + self.pos
        return self.norm(self.enc(h))

    def forward(self, x):
        return self.head(self.encode(self.tokens(x))[:, 0]).squeeze(-1)


def batch_of(X, idx, train):
    """Crop (randomly shifted when training) and augment, on the GPU."""
    x = X[idx].to(DEV, non_blocking=True).float()
    centre = (x.shape[-1] - CROP) // 2
    if train:
        b = x.shape[0]
        off = torch.randint(-8, 9, (b,), device=DEV) + centre
        ar = torch.arange(CROP, device=DEV)[None, :] + off[:, None]
        x = torch.gather(x, 2, ar[:, None, :].expand(b, CMAX, CROP))
        x = x * torch.empty(b, 1, 1, device=DEV).uniform_(0.8, 1.25)
        keep = (torch.rand(b, CMAX, 1, device=DEV) > 0.1).float()
        x = x * keep
    else:
        x = x[..., centre:centre + CROP]
    return x


def schedule(opt, total, base):
    def lr_at(step):
        warm = max(1, total // 20)
        if step < warm:
            return base * step / warm
        return base * 0.5 * (1 + math.cos(math.pi * (step - warm) / max(1, total - warm)))
    return lr_at


def pretrain(U, seed=0):
    torch.manual_seed(seed)
    m = EventTransformer().to(DEV)
    opt = torch.optim.AdamW(m.parameters(), lr=3e-4, weight_decay=0.05)
    X = torch.from_numpy(U)
    n = X.shape[0]
    steps = PRE_EPOCHS * (n // BATCH)
    lr_at = schedule(opt, steps, 3e-4)
    step = 0
    for ep in range(PRE_EPOCHS):
        perm = torch.randperm(n)
        tot = 0.0
        for i in range(n // BATCH):
            x = batch_of(X, perm[i * BATCH:(i + 1) * BATCH], True)
            tok = m.tokens(x)
            mask = torch.rand(tok.shape[:2], device=DEV) < 0.4
            h = m.encode(tok, mask)[:, 1:]
            loss = Fn.mse_loss(m.recon(h)[mask], tok[mask])
            for g in opt.param_groups:
                g["lr"] = lr_at(step)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(m.parameters(), 1.0)
            opt.step()
            tot += loss.item()
            step += 1
        log("  pretraining epoch %d/%d: fill-in error %.3f"
            % (ep + 1, PRE_EPOCHS, tot / max(1, n // BATCH)))
    return m.state_dict()


def finetune(X, y, start, epochs, seed=0):
    """Teach the labels; classes balanced by weighting."""
    torch.manual_seed(seed)
    m = EventTransformer().to(DEV)
    if start is not None:
        m.load_state_dict(start)
    lr = 1e-4 if start is not None else 3e-4
    opt = torch.optim.AdamW(m.parameters(), lr=lr, weight_decay=0.05)
    yt = torch.from_numpy(y.astype(np.float32))
    n = X.shape[0]
    pw = torch.tensor(float((y == 0).sum()) / max(1, (y == 1).sum()), device=DEV)
    steps = epochs * max(1, n // BATCH)
    lr_at = schedule(opt, steps, lr)
    step = 0
    m.train()
    for _ep in range(epochs):
        perm = torch.randperm(n)
        for i in range(n // BATCH):
            idx = perm[i * BATCH:(i + 1) * BATCH]
            out = m(batch_of(X, idx, True))
            loss = Fn.binary_cross_entropy_with_logits(
                out, yt[idx].to(DEV), pos_weight=pw)
            for g in opt.param_groups:
                g["lr"] = lr_at(step)
            opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(m.parameters(), 1.0)
            opt.step()
            step += 1
    return m


@torch.no_grad()
def score(m, X):
    m.eval()
    out = []
    for i in range(0, X.shape[0], 1024):
        out.append(torch.sigmoid(m(batch_of(X, torch.arange(i, min(i + 1024, X.shape[0])), False))).cpu())
    return torch.cat(out).numpy().astype(np.float64)


# ---------------------------------------------------------------- main
def main():
    log("device: %s" % (torch.cuda.get_device_name(0) if DEV.type == "cuda" else "CPU"))
    K, P = S3.load()
    meta = dict(np.load(os.path.join(SC, "meta.npz")))
    kx, kok, px, pok = gather(K, P)
    for k, x in zip(K, kx):
        assert x.shape[0] == k["y"].size
    assert px.shape[0] == P["y"].size
    miss = {"kcnt1": int(sum((~o).sum() for o in kok)), "pten": int((~pok).sum())}
    log("labeled windows: KCNT1 %d, PTEN %d; missing %s"
        % (sum(x.shape[0] for x in kx), px.shape[0], miss))

    res_path = os.path.join(OUT, "step5_results.json")
    res = {"missing": miss, "config": {"patch_ms": PATCH, "tokens": CROP // PATCH,
                                       "width": D, "layers": LAYERS, "heads": HEADS,
                                       "pre_epochs": PRE_EPOCHS, "ft_epochs": FT_EPOCHS,
                                       "scratch_epochs": SCRATCH_EPOCHS},
           "models": {}}
    if os.path.exists(res_path):
        with open(res_path, encoding="utf-8") as fh:
            res.update(json.load(fh))

    pre_path = os.path.join(OUT, "tf_pretrained.pt")
    if os.path.exists(pre_path):
        start = torch.load(pre_path, map_location=DEV)
    else:
        U = np.concatenate([unlabeled(), px[pok]])
        res["n_pretrain"] = int(U.shape[0])
        log("pretraining on %d unlabeled windows" % U.shape[0])
        t0 = time.time()
        start = pretrain(U)
        torch.save(start, pre_path)
        res["pretrain_minutes"] = round((time.time() - t0) / 60, 1)
        del U

    PX = torch.from_numpy(px)
    for mid, init, epochs in (("tf_pre", start, FT_EPOCHS),
                              ("tf_scratch", None, SCRATCH_EPOCHS)):
        sp = os.path.join(SC, mid + ".npz")
        t_model = time.time()
        if os.path.exists(sp):
            with np.load(sp) as z:
                inner = [z["inner_%d" % h] for h in range(len(K))]
                scores = [z["test_%d" % h] for h in range(len(K))]
        else:
            inner, scores = [], []
            for h in range(len(K)):
                t1 = time.time()
                tr = [j for j in range(len(K)) if j != h]
                X = torch.cat([torch.from_numpy(kx[j]) for j in tr] + [PX])
                okk = np.concatenate([kok[j] for j in tr] + [pok])
                y, fold = meta["y_tr_%d" % h], meta["fold_tr_%d" % h]
                inn = np.zeros(y.size)
                for f in (0, 1):
                    a = np.flatnonzero((fold != f) & okk)
                    b = np.flatnonzero(fold == f)
                    m = finetune(X[a], y[a], init, epochs, seed=h * 10 + f)
                    inn[b] = score(m, X[b])
                inn[~okk] = 0.0
                inner.append(inn)
                a = np.flatnonzero(okk)
                m = finetune(X[a], y[a], init, epochs, seed=h * 10 + 2)
                te = score(m, torch.from_numpy(kx[h]))
                te[~kok[h]] = 0.0              # never read: never a Spike call
                scores.append(te)
                from sklearn.metrics import roc_auc_score
                log("  %-10s held out %-28s AUC %.3f (%.0f s)"
                    % (mid, K[h]["label"], roc_auc_score(K[h]["y"], te), time.time() - t1))
                del X
                torch.cuda.empty_cache()
            np.savez_compressed(sp, **{("inner_%d" % h): inner[h] for h in range(len(K))},
                                **{("test_%d" % h): scores[h] for h in range(len(K))})
        bars = [S3.bars_from(inner[h][meta["isk_tr_%d" % h] & (meta["y_tr_%d" % h] == 0)])
                for h in range(len(K))]
        r = S3.summarize(K, scores, bars)
        r["unprimed"] = S3.summarize(K, scores, bars, unprimed=True)["total"]
        r["minutes"] = res["models"].get(mid, {}).get("minutes") or \
            round((time.time() - t_model) / 60, 1)
        res["models"][mid] = r
        t = r["total"]
        log("%-10s AUC %.3f (median %.3f) | zero-garbage: %.1f%%, %d through | "
            "99%%: %.1f%%, %d through | unprimed AUC %.3f"
            % (mid, t["auc_pooled"], t["auc_median_session"],
               100 * t["t1.0"]["recall"], t["t1.0"]["garbage_through"],
               100 * t["t0.99"]["recall"], t["t0.99"]["garbage_through"],
               r["unprimed"]["auc_pooled"]))
        with open(res_path, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1)
    log("done")


if __name__ == "__main__":
    main()
