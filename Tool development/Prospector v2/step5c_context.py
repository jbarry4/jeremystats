# -*- coding: utf-8 -*-
"""Prospector v2, step 5c: what is normal in this recording?

A person sorting a recording compares each event with the others in it:
this mouse, this probe, this day. Two ways to give a model that context,
using no labels from the recording being scored:

  hgb_ctx   boosted trees on today's 712 inputs, plus each input restated
            against the recording's own events (how far from the
            recording's median, in units of its spread)
  tf_ctx    a transformer over events: the event being scored is read
            together with 31 other events from the same recording, each
            described by today's inputs and the pretrained transformer's
            256 numbers (step 5b), so attention can compare it with its
            neighbors -- the way a language model reads a word in its
            sentence. Scored 4 times with different neighbors, averaged.

Tested exactly as steps 3-5; scores saved in step 3's format for step 4.

    %LOCALAPPDATA%\\prospector_v2_venv\\Scripts\\python.exe step5c_context.py
"""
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

DEV = torch.device("cuda" if torch.cuda.is_available() else "cpu")
NCTX, D, LAYERS, HEADS, FF = 31, 128, 3, 4, 256
EPOCHS, BATCH, DRAWS = 8, 256, 4
log = S3.log


def relative(X):
    """Each input against its recording: (x - median) / spread."""
    med = np.nanmedian(X, 0)
    q1, q3 = np.nanpercentile(X, 25, 0), np.nanpercentile(X, 75, 0)
    sp = q3 - q1
    sp[~np.isfinite(sp) | (sp <= 0)] = 1.0
    med[~np.isfinite(med)] = 0.0
    return np.clip((X - med) / sp, -50, 50)


# ---------------------------------------------------------------- tf_ctx
class ContextTransformer(nn.Module):
    def __init__(self, n_in):
        super().__init__()
        self.inp = nn.Sequential(nn.Linear(n_in, D), nn.GELU(), nn.Dropout(0.1),
                                 nn.Linear(D, D))
        self.kind = nn.Parameter(torch.randn(2, D) * 0.02)   # 0 target, 1 neighbor
        layer = nn.TransformerEncoderLayer(D, HEADS, FF, dropout=0.1,
                                           activation="gelu", batch_first=True,
                                           norm_first=True)
        self.enc = nn.TransformerEncoder(layer, LAYERS, enable_nested_tensor=False)
        self.norm = nn.LayerNorm(D)
        self.head = nn.Linear(D, 1)

    def forward(self, z):                     # z: [B, 1 + NCTX, n_in]
        h = self.inp(z)
        h = h + torch.cat([self.kind[:1], self.kind[1:].expand(NCTX, -1)])[None]
        return self.head(self.norm(self.enc(h))[:, 0]).squeeze(-1)


class Pool:
    """Event descriptions on the GPU, and where each recording's events are."""

    def __init__(self, Z, rec):
        self.Z = torch.from_numpy(Z.astype(np.float32)).to(DEV)
        self.rec = torch.from_numpy(rec).to(DEV)
        order = np.argsort(rec, kind="stable")
        self.order = torch.from_numpy(order).to(DEV)
        _u, start, count = np.unique(rec[order], return_index=True, return_counts=True)
        self.start = torch.from_numpy(np.zeros(rec.max() + 1, np.int64)).to(DEV)
        self.count = torch.from_numpy(np.ones(rec.max() + 1, np.int64)).to(DEV)
        self.start[torch.from_numpy(_u).to(DEV)] = torch.from_numpy(start).to(DEV)
        self.count[torch.from_numpy(_u).to(DEV)] = torch.from_numpy(count).to(DEV)

    def batch(self, idx):
        """[B, 1 + NCTX, n_in]: each target, then random events of its recording."""
        idx = idx.to(DEV)
        r = self.rec[idx]
        pick = (torch.rand(idx.numel(), NCTX, device=DEV) * self.count[r][:, None]).long()
        nb = self.order[self.start[r][:, None] + pick]
        return torch.cat([self.Z[idx][:, None], self.Z[nb]], 1)


def fit_ctx(pool, rows, y, seed):
    torch.manual_seed(seed)
    m = ContextTransformer(pool.Z.shape[1]).to(DEV)
    opt = torch.optim.AdamW(m.parameters(), lr=3e-4, weight_decay=0.05)
    rows_t = torch.from_numpy(rows)
    yt = torch.from_numpy(y.astype(np.float32)).to(DEV)
    pw = torch.tensor(float((y == 0).sum()) / max(1, (y == 1).sum()), device=DEV)
    n = rows.size
    total = EPOCHS * (n // BATCH)
    step = 0
    m.train()
    for _ep in range(EPOCHS):
        perm = torch.randperm(n)
        for i in range(n // BATCH):
            j = perm[i * BATCH:(i + 1) * BATCH]
            out = m(pool.batch(rows_t[j]))
            loss = Fn.binary_cross_entropy_with_logits(out, yt[j.to(DEV)], pos_weight=pw)
            warm = max(1, total // 20)
            lr = 3e-4 * (step / warm if step < warm else
                         0.5 * (1 + math.cos(math.pi * (step - warm) / max(1, total - warm))))
            for g in opt.param_groups:
                g["lr"] = lr
            opt.zero_grad(set_to_none=True)
            loss.backward()
            nn.utils.clip_grad_norm_(m.parameters(), 1.0)
            opt.step()
            step += 1
    return m


@torch.no_grad()
def score_ctx(m, pool, rows):
    m.eval()
    rows_t = torch.from_numpy(rows)
    out = np.zeros(rows.size)
    for _d in range(DRAWS):
        s = []
        for i in range(0, rows.size, 2048):
            s.append(torch.sigmoid(m(pool.batch(rows_t[i:i + 2048]))).cpu().numpy())
        out += np.concatenate(s) / DRAWS
    return out


# ---------------------------------------------------------------- main
def main():
    from sklearn.metrics import roc_auc_score
    from backend import aibeta
    K, P = S3.load()
    meta = dict(np.load(os.path.join(S3.SC, "meta.npz")))
    with np.load(os.path.join(S3.OUT, "tf_embed.npz")) as z:
        ke = [z["K_%d" % h] for h in range(len(K))]
        pe = z["P"]
    # Recording of every PTEN row, and the relative inputs per recording.
    prec = np.concatenate([np.full(idx.size, r) for r, (_l, idx) in enumerate(P["idx"])])
    p_rel = np.zeros_like(P["X"])
    p_erel = np.zeros_like(pe)
    for r in range(len(P["idx"])):
        s = prec == r
        p_rel[s] = relative(P["X"][s])
        p_erel[s] = relative(pe[s])
    k_rel = [relative(k["X"]) for k in K]
    k_erel = [relative(e) for e in ke]
    log("relative inputs ready")

    path = os.path.join(S3.OUT, "step5c_results.json")
    res = {"models": {}}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            res = json.load(fh)

    def finish(mid, inner, scores, t_model):
        bars = [S3.bars_from(inner[h][meta["isk_tr_%d" % h] & (meta["y_tr_%d" % h] == 0)])
                for h in range(len(K))]
        r = S3.summarize(K, scores, bars)
        r["unprimed"] = S3.summarize(K, scores, bars, unprimed=True)["total"]
        r["minutes"] = res["models"].get(mid, {}).get("minutes") or \
            round((time.time() - t_model) / 60, 1)
        res["models"][mid] = r
        t = r["total"]
        log("%-8s AUC %.3f (median %.3f) | zero-garbage: %.1f%%, %d through | "
            "99%%: %.1f%%, %d through | unprimed AUC %.3f"
            % (mid, t["auc_pooled"], t["auc_median_session"],
               100 * t["t1.0"]["recall"], t["t1.0"]["garbage_through"],
               100 * t["t0.99"]["recall"], t["t0.99"]["garbage_through"],
               r["unprimed"]["auc_pooled"]))
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1)

    def saved(mid):
        sp = os.path.join(S3.SC, mid + ".npz")
        if not os.path.exists(sp):
            return None
        with np.load(sp) as z:
            return ([z["inner_%d" % h] for h in range(len(K))],
                    [z["test_%d" % h] for h in range(len(K))])

    def save(mid, inner, scores):
        np.savez_compressed(os.path.join(S3.SC, mid + ".npz"),
                            **{("inner_%d" % h): inner[h] for h in range(len(K))},
                            **{("test_%d" % h): scores[h] for h in range(len(K))})

    # ---- tf_ctx (GPU) first, then hgb_ctx (CPU)
    t_model = time.time()
    got = saved("tf_ctx")
    if got is None:
        # One description per event: relative inputs + relative embedding,
        # NaN -> 0 (= the recording's median).
        def desc(rel, erel):
            Z = np.hstack([rel, erel])
            Z[~np.isfinite(Z)] = 0.0
            return Z
        inner, scores = [], []
        for h in range(len(K)):
            t1 = time.time()
            tr = [j for j in range(len(K)) if j != h]
            # Rows: training rows in meta order, then the held-out session.
            Z = np.vstack([desc(k_rel[j], k_erel[j]) for j in tr] + [desc(p_rel, p_erel)]
                          + [desc(k_rel[h], k_erel[h])])
            rec = np.concatenate([np.full(K[j]["y"].size, i) for i, j in enumerate(tr)]
                                 + [prec + len(tr)]
                                 + [np.full(K[h]["y"].size, len(tr) + len(P["idx"]))])
            pool = Pool(Z, rec)
            y, fold = meta["y_tr_%d" % h], meta["fold_tr_%d" % h]
            n_tr = y.size
            inn = np.zeros(n_tr)
            for f in (0, 1):
                a = np.flatnonzero(fold != f)
                b = np.flatnonzero(fold == f)
                m = fit_ctx(pool, a, y[a], seed=h * 10 + f)
                inn[b] = score_ctx(m, pool, b)
            inner.append(inn)
            m = fit_ctx(pool, np.arange(n_tr), y, seed=h * 10 + 2)
            te = score_ctx(m, pool, np.arange(n_tr, Z.shape[0]))
            scores.append(te)
            log("  tf_ctx   held out %-28s AUC %.3f (%.0f s)"
                % (K[h]["label"], roc_auc_score(K[h]["y"], te), time.time() - t1))
            del pool
            torch.cuda.empty_cache()
        save("tf_ctx", inner, scores)
    else:
        inner, scores = got
    finish("tf_ctx", inner, scores, t_model)

    t_model = time.time()
    got = saved("hgb_ctx")
    if got is None:
        inner, scores = [], []
        Pm = np.hstack([P["X"], p_rel])
        for h in range(len(K)):
            t1 = time.time()
            tr = [j for j in range(len(K)) if j != h]
            X = np.vstack([np.hstack([K[j]["X"], k_rel[j]]) for j in tr] + [Pm])
            y, fold = meta["y_tr_%d" % h], meta["fold_tr_%d" % h]
            inn = np.full(y.size, np.nan)
            for f in (0, 1):
                a, b = fold != f, fold == f
                inn[b] = aibeta._proba(S3.fit("hgb", X[a], y[a]), X[b])
            inner.append(inn)
            scores.append(aibeta._proba(S3.fit("hgb", X, y), np.hstack([K[h]["X"], k_rel[h]])))
            log("  hgb_ctx  held out %-28s AUC %.3f (%.0f s)"
                % (K[h]["label"], roc_auc_score(K[h]["y"], scores[-1]), time.time() - t1))
        save("hgb_ctx", inner, scores)
    else:
        inner, scores = got
    finish("hgb_ctx", inner, scores, t_model)
    log("done")


if __name__ == "__main__":
    main()
