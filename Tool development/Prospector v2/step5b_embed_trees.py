# -*- coding: utf-8 -*-
"""Prospector v2, step 5b: the transformer's view, handed to the trees.

The pretrained transformer (step 5) was taught without labels, on recordings
that are not among the 10 test sessions. What it has learned about an event
can be read out as 256 numbers (its summary token and the average of its
piece tokens). Because no label was used to learn them, they can be given to
today's boosted trees as extra inputs without any held-out label leaking in.

  hgb_emb      boosted trees on today's 712 inputs + the 256 numbers
  hgb_embonly  boosted trees on the 256 numbers alone

Tested exactly as steps 3-5; scores saved in step 3's format for step 4.

    %LOCALAPPDATA%\\prospector_v2_venv\\Scripts\\python.exe step5b_embed_trees.py
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import step3_models as S3  # noqa: E402
import step5_transformer as T  # noqa: E402

import torch  # noqa: E402

EMB = os.path.join(S3.OUT, "tf_embed.npz")


@torch.no_grad()
def embed(m, X):
    m.eval()
    out = []
    for i in range(0, X.shape[0], 1024):
        x = T.batch_of(X, torch.arange(i, min(i + 1024, X.shape[0])), False)
        h = m.encode(m.tokens(x))
        out.append(torch.cat([h[:, 0], h[:, 1:].mean(1)], 1).cpu())
    return torch.cat(out).numpy().astype(np.float64)


def main():
    from sklearn.metrics import roc_auc_score
    from backend import aibeta
    K, P = S3.load()
    meta = dict(np.load(os.path.join(S3.SC, "meta.npz")))
    if os.path.exists(EMB):
        with np.load(EMB) as z:
            ke = [z["K_%d" % h] for h in range(len(K))]
            pe = z["P"]
    else:
        kx, kok, px, pok = T.gather(K, P)
        m = T.EventTransformer().to(T.DEV)
        m.load_state_dict(torch.load(os.path.join(S3.OUT, "tf_pretrained.pt"),
                                     map_location=T.DEV))
        ke = []
        for x, ok in zip(kx, kok):
            e = embed(m, torch.from_numpy(x))
            e[~ok] = np.nan
            ke.append(e)
        pe = embed(m, torch.from_numpy(px))
        pe[~pok] = np.nan
        np.savez_compressed(EMB, P=pe, **{("K_%d" % h): ke[h] for h in range(len(K))})
        del kx, px
        torch.cuda.empty_cache()
    S3.log("embeddings: %d numbers per event" % pe.shape[1])

    path = os.path.join(S3.OUT, "step5b_results.json")
    res = {"models": {}}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            res = json.load(fh)
    for mid, use_base in (("hgb_emb", True), ("hgb_embonly", False)):
        sp = os.path.join(S3.SC, mid + ".npz")
        t_model = time.time()

        def inp(X, E):
            return np.hstack([X, E]) if use_base else E
        if os.path.exists(sp):
            with np.load(sp) as z:
                inner = [z["inner_%d" % h] for h in range(len(K))]
                scores = [z["test_%d" % h] for h in range(len(K))]
        else:
            inner, scores = [], []
            Pm = inp(P["X"], pe)
            for h in range(len(K)):
                t1 = time.time()
                tr = [j for j in range(len(K)) if j != h]
                X = np.vstack([inp(K[j]["X"], ke[j]) for j in tr] + [Pm])
                y, fold = meta["y_tr_%d" % h], meta["fold_tr_%d" % h]
                inn = np.full(y.size, np.nan)
                for f in (0, 1):
                    a, b = fold != f, fold == f
                    inn[b] = aibeta._proba(S3.fit("hgb", X[a], y[a]), X[b])
                inner.append(inn)
                scores.append(aibeta._proba(S3.fit("hgb", X, y), inp(K[h]["X"], ke[h])))
                S3.log("  %-11s held out %-28s AUC %.3f (%.0f s)"
                       % (mid, K[h]["label"], roc_auc_score(K[h]["y"], scores[-1]),
                          time.time() - t1))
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
        S3.log("%-11s AUC %.3f (median %.3f) | zero-garbage: %.1f%%, %d through | "
               "99%%: %.1f%%, %d through | unprimed AUC %.3f"
               % (mid, t["auc_pooled"], t["auc_median_session"],
                  100 * t["t1.0"]["recall"], t["t1.0"]["garbage_through"],
                  100 * t["t0.99"]["recall"], t["t0.99"]["garbage_through"],
                  r["unprimed"]["auc_pooled"]))
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1)
    S3.log("done")


if __name__ == "__main__":
    main()
