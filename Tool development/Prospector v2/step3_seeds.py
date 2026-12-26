# -*- coding: utf-8 -*-
"""Prospector v2, step 3 follow-up: how much does a model wobble by seed?

Refits the named models with seeds 1 and 2, tested exactly as step 3 (same
splits; meta.npz), and saves the scores beside step 3's as
out/step3_scores/<model>_s<seed>.npz.

    python step3_seeds.py forest hgb   -> out/step3_seeds.json
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import step3_models as S3  # noqa: E402

SEEDS = (1, 2)


def main(models):
    from backend import aibeta
    K, P = S3.load()
    meta = dict(np.load(os.path.join(S3.SC, "meta.npz")))
    kind = dict(S3.MODELS)
    path = os.path.join(S3.OUT, "step3_seeds.json")
    res = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            res = json.load(fh)
    for mid in models:
        for seed in SEEDS:
            key = "%s_s%d" % (mid, seed)
            sp = os.path.join(S3.SC, key + ".npz")
            if os.path.exists(sp):
                with np.load(sp) as z:
                    inner = [z["inner_%d" % h] for h in range(len(K))]
                    scores = [z["test_%d" % h] for h in range(len(K))]
            else:
                t0 = time.time()
                inner, scores = [], []
                for h in range(len(K)):
                    tr = [j for j in range(len(K)) if j != h]
                    X = np.vstack([K[j]["X"] for j in tr] + [P["X"]])
                    if kind[mid] != "base":
                        raise SystemExit("seeds only for today's inputs")
                    y, fold = meta["y_tr_%d" % h], meta["fold_tr_%d" % h]
                    inn = np.full(y.size, np.nan)
                    for f in (0, 1):
                        a, b = fold != f, fold == f
                        inn[b] = aibeta._proba(S3.fit(mid, X[a], y[a], seed), X[b])
                    inner.append(inn)
                    scores.append(aibeta._proba(S3.fit(mid, X, y, seed), K[h]["X"]))
                np.savez_compressed(sp, **{("inner_%d" % h): inner[h] for h in range(len(K))},
                                    **{("test_%d" % h): scores[h] for h in range(len(K))})
                S3.log("%s fitted in %.0f min" % (key, (time.time() - t0) / 60))
            bars = [S3.bars_from(inner[h][meta["isk_tr_%d" % h] & (meta["y_tr_%d" % h] == 0)])
                    for h in range(len(K))]
            r = S3.summarize(K, scores, bars)
            res[key] = r["total"]
            t = r["total"]
            S3.log("%-9s AUC %.3f | zero-garbage: %.1f%%, %d through | 99%%: %.1f%%, %d through"
                   % (key, t["auc_pooled"], 100 * t["t1.0"]["recall"],
                      t["t1.0"]["garbage_through"], 100 * t["t0.99"]["recall"],
                      t["t0.99"]["garbage_through"]))
            with open(path, "w", encoding="utf-8") as fh:
                json.dump(res, fh, indent=1)
    S3.log("done")


if __name__ == "__main__":
    main(sys.argv[1:])
