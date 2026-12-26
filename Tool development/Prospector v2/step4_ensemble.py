# -*- coding: utf-8 -*-
"""Prospector v2, step 4: combine step 3's models (no refitting).

For every held-out KCNT1 session, step 3 saved each model's score on that
session and its inner held-out scores on the training rows. An ensemble turns
the member scores into one score, the same way on both, so its Spike bar is
set exactly as for a single model (from held-out KCNT1 garbage in training).

  mean, all       average of every member's score
  mean, trees     average of the tree models
  mean, mixed     average of four different kinds: boosted trees, logistic
                  regression, neural network, trees on the new measurements
  mean, best 3    average of the 3 members with the best inner KCNT1 AUC,
                  chosen afresh for each held-out session
  stack           a logistic regression that learns how much to trust each
                  member, fitted on the inner held-out scores (cross-fitted,
                  so its own bar is set from scores it was not fitted on)
  all agree       Spike only when every member of the best 3 clears its own
                  bar: the score is the lowest of the members' standings
                  among the training garbage

    python step4_ensemble.py   -> out/step4_results.json
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "out")
SC = os.path.join(OUT, "step3_scores")

import step3_models as S3  # noqa: E402  (summarize, bars_from)

MEMBERS = [m for m, _k in S3.MODELS]
# Step 5's models join when their scores are there, with the file that holds
# each one's own results.
EXTRA = {"tf_pre": "step5_results.json", "tf_scratch": "step5_results.json",
         "hgb_emb": "step5b_results.json", "hgb_embonly": "step5b_results.json",
         "tf_ctx": "step5c_results.json", "hgb_ctx": "step5c_results.json",
         "rec_wide": "step5d_results.json", "rec_all": "step5d_results.json"}
TF = [m for m in EXTRA if os.path.exists(os.path.join(SC, m + ".npz"))]
MEMBERS += TF
GROUPS = {"mean, all": MEMBERS,
          "mean, trees": ["hgb", "forest", "extra", "blend", "hgb_all"],
          "mean, mixed": ["hgb", "logistic", "mlp", "hgb_new"],
          "mean, hgb + forest": ["hgb", "forest"]}
for tf in ("tf_pre", "rec_wide", "rec_all"):
    if tf in TF:
        GROUPS["mean, trees + %s" % tf] = GROUPS["mean, trees"] + [tf]
        GROUPS["mean, hgb + forest + %s" % tf] = ["hgb", "forest", tf]


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def standing(ref, p):
    """Share of `ref` (training garbage scores) strictly below each p."""
    ref = np.sort(ref)
    return np.searchsorted(ref, p, side="left") / float(ref.size)


def main():
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    meta = dict(np.load(os.path.join(SC, "meta.npz")))
    labels = list(meta["labels"])
    H = len(labels)
    S = {}
    for m in MEMBERS:
        with np.load(os.path.join(SC, m + ".npz")) as z:
            S[m] = {"inner": [z["inner_%d" % h] for h in range(H)],
                    "test": [z["test_%d" % h] for h in range(H)]}
    K = [{"label": labels[h], "y": meta["y_te_%d" % h],
          "unprimed": meta["unp_te_%d" % h]} for h in range(H)]

    def kg(h):
        return meta["isk_tr_%d" % h] & (meta["y_tr_%d" % h] == 0)

    def inner_auc(m, h):
        isk = meta["isk_tr_%d" % h]
        return roc_auc_score(meta["y_tr_%d" % h][isk], S[m]["inner"][h][isk])

    best3 = [sorted(MEMBERS, key=lambda m: -inner_auc(m, h))[:3] for h in range(H)]

    def combine(name, h):
        """(inner score, test score) of ensemble `name` for held-out h."""
        if name in GROUPS or name == "mean, best 3":
            mem = best3[h] if name == "mean, best 3" else GROUPS[name]
            return (np.mean([S[m]["inner"][h] for m in mem], 0),
                    np.mean([S[m]["test"][h] for m in mem], 0))
        if name == "stack":
            Zi = np.column_stack([logit(S[m]["inner"][h]) for m in MEMBERS])
            Zt = np.column_stack([logit(S[m]["test"][h]) for m in MEMBERS])
            y, fold = meta["y_tr_%d" % h], meta["fold_tr_%d" % h]

            def lr():
                return LogisticRegression(C=1.0, class_weight="balanced",
                                          max_iter=2000)
            inn = np.full(y.size, np.nan)
            for f in (0, 1):
                a, b = fold != f, fold == f
                inn[b] = lr().fit(Zi[a], y[a]).predict_proba(Zi[b])[:, 1]
            full = lr().fit(Zi, y)
            coef[h] = dict(zip(MEMBERS, np.round(full.coef_[0], 3).tolist()))
            return inn, full.predict_proba(Zt)[:, 1]
        if name == "all agree":
            g = kg(h)
            ii, tt = [], []
            for m in best3[h]:
                ref = S[m]["inner"][h][g]
                ii.append(standing(ref, S[m]["inner"][h]))
                tt.append(standing(ref, S[m]["test"][h]))
            # Ties at the top are broken by the members' average score.
            mi = np.mean([S[m]["inner"][h] for m in best3[h]], 0)
            mt = np.mean([S[m]["test"][h] for m in best3[h]], 0)
            return np.min(ii, 0) + 1e-3 * mi, np.min(tt, 0) + 1e-3 * mt
        raise KeyError(name)

    coef = {}
    res = {"ensembles": {}, "best3": {labels[h]: best3[h] for h in range(H)},
           "members": {}}
    with open(os.path.join(OUT, "step3_results.json"), encoding="utf-8") as fh:
        s3 = json.load(fh)
    for m in MEMBERS:
        if m in s3["models"]:
            res["members"][m] = s3["models"][m]["total"]
        else:
            with open(os.path.join(OUT, EXTRA[m]), encoding="utf-8") as fh:
                res["members"][m] = json.load(fh)["models"][m]["total"]
    for name in list(GROUPS) + ["mean, best 3", "stack", "all agree"]:
        scores, bars = [], []
        for h in range(H):
            inn, te = combine(name, h)
            bars.append(S3.bars_from(inn[kg(h)]))
            scores.append(te)
        r = S3.summarize(K, scores, bars)
        r["unprimed"] = S3.summarize(K, scores, bars, unprimed=True)["total"]
        res["ensembles"][name] = r
        t = r["total"]
        print("%-13s AUC %.3f (median %.3f) | zero-garbage: %.1f%%, %d through | "
              "99%%: %.1f%%, %d through | unprimed AUC %.3f"
              % (name, t["auc_pooled"], t["auc_median_session"],
                 100 * t["t1.0"]["recall"], t["t1.0"]["garbage_through"],
                 100 * t["t0.99"]["recall"], t["t0.99"]["garbage_through"],
                 r["unprimed"]["auc_pooled"]), flush=True)
    res["stack_weights"] = {labels[h]: coef[h] for h in range(H)}
    with open(os.path.join(OUT, "step4_results.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
    print("best 3 per held-out session:", res["best3"])


if __name__ == "__main__":
    main()
