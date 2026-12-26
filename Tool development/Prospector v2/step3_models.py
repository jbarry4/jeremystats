# -*- coding: utf-8 -*-
"""Prospector v2, step 3: which kind of model?

Training data KCNT1 + all PTEN (step 1); today's 712 inputs (step 2), plus two
tree models that see the step-2 measurements, for variety in step 4's
ensembles. Tested exactly as steps 1 and 2: leave one KCNT1 session out, the
Spike bar set from held-out KCNT1 garbage in the training sessions (inner
GroupKFold(2) by recording).

  hgb         gradient-boosted trees, today's Prospector (seed 0 = step 2 base)
  logistic    logistic regression (Jarvis's "logistic")
  forest      random forest (Jarvis's "forest")
  extra       extremely randomized trees
  mlp         a small neural network (two hidden layers)
  blend       five boosted-tree sets averaged (Jarvis's "blend")
  hgb_all     boosted trees on today's inputs + the 64 step-2 measurements
  hgb_new     boosted trees on the 64 step-2 measurements alone

Every model's scores are saved (out/step3_scores/<model>.npz): the inner
held-out scores on the training rows and the scores on the held-out session,
for each held-out session. Step 4 combines them without refitting.

    python step3_models.py   -> out/step3_results.json, out/step3_scores/
"""
import json
import os
import re
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(os.path.join(HERE, "..", "..", "_Jarvis", "app"))
sys.path.insert(0, APP)
sys.path.insert(0, HERE)
os.chdir(APP)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace",
                           line_buffering=True)
except Exception:                                        # noqa: BLE001
    pass
OUT = os.path.join(HERE, "out")
FEAT = os.path.join(OUT, "feat2")
SC = os.path.join(OUT, "step3_scores")
os.makedirs(SC, exist_ok=True)
T0 = time.time()
TARGETS = (1.0, 0.99)
NEW = ("entropy", "pac", "bandpower")
# (id, inputs): "base" = today's 712, "all" = + the 64 new, "new" = the 64.
MODELS = [("hgb", "base"), ("logistic", "base"), ("forest", "base"),
          ("extra", "base"), ("mlp", "base"), ("hgb_all", "all"),
          ("hgb_new", "new"), ("blend", "base")]


def log(m):
    print("[%6.0f s] %s" % (time.time() - T0, m), flush=True)


def safe(name):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name)


def make(mid, seed):
    """An unfitted model; `fit` balances the classes."""
    from backend import aibeta
    from sklearn.pipeline import make_pipeline
    from sklearn.impute import SimpleImputer
    from sklearn.preprocessing import StandardScaler
    if mid == "extra":
        from sklearn.ensemble import ExtraTreesClassifier
        return make_pipeline(
            SimpleImputer(strategy="median", keep_empty_features=True),
            ExtraTreesClassifier(n_estimators=400, min_samples_leaf=2,
                                 max_features="sqrt",
                                 class_weight="balanced_subsample",
                                 n_jobs=-1, random_state=seed))
    if mid == "mlp":
        from sklearn.neural_network import MLPClassifier
        return make_pipeline(
            SimpleImputer(strategy="median", keep_empty_features=True),
            StandardScaler(),
            MLPClassifier(hidden_layer_sizes=(256, 64), alpha=1e-3,
                          batch_size=256, learning_rate_init=1e-3,
                          max_iter=40, early_stopping=False,
                          random_state=seed))
    return None


def fit(mid, X, y, seed=0):
    from backend import aibeta
    if mid in ("hgb_all", "hgb_new"):
        mid = "hgb"
    m = make(mid, seed)
    if m is None:
        return aibeta._fit(mid, X, y, seed)
    if mid == "mlp":                 # no class weight: repeat the rarer class
        rng = np.random.default_rng(seed)
        idx = np.arange(y.size)
        pos, neg = idx[y == 1], idx[y == 0]
        small, big = (pos, neg) if pos.size < neg.size else (neg, pos)
        idx = np.concatenate([idx, rng.choice(small, big.size - small.size)])
        import warnings
        from sklearn.exceptions import ConvergenceWarning
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", ConvergenceWarning)
            return m.fit(X[idx], y[idx])
    return m.fit(X, y)


def bars_from(pg):
    return {t: (float(pg.max()) if t >= 1.0 else float(np.quantile(pg, t))) + 1e-9
            for t in TARGETS}


def summarize(K, scores, bars, unprimed=False):
    from sklearn.metrics import roc_auc_score
    rows, c_all, ys, ps = [], {t: [] for t in TARGETS}, [], []
    for h, k in enumerate(K):
        y, p = k["y"], scores[h]
        if unprimed:
            keep = k["unprimed"]
            y, p = y[keep], p[keep]
        ys.append(y)
        ps.append(p)
        r = {"session": k["label"], "auc": round(float(roc_auc_score(y, p)), 4),
             "n": int(y.size)}
        for t in TARGETS:
            c = p >= bars[h][t]
            c_all[t].append(c)
            r["t%s" % t] = {"recall": round(float((c & (y == 1)).sum() / max(1, (y == 1).sum())), 4),
                            "garbage_through": int((c & (y == 0)).sum())}
        rows.append(r)
    y = np.concatenate(ys)
    tot = {"n": int(y.size),
           "auc_pooled": round(float(roc_auc_score(y, np.concatenate(ps))), 4),
           "auc_median_session": round(float(np.median([r["auc"] for r in rows])), 4)}
    for t in TARGETS:
        c = np.concatenate(c_all[t])
        tot["t%s" % t] = {
            "recall": round(float((c & (y == 1)).sum() / max(1, (y == 1).sum())), 4),
            "garbage_through": int((c & (y == 0)).sum()),
            "recall_median_session": round(float(np.median([r["t%s" % t]["recall"] for r in rows])), 4)}
    return {"total": tot, "sessions": rows}


def load():
    """KCNT1 sessions and PTEN, with today's inputs and the step-2 ones."""
    from backend import app as A
    from backend import aibeta, prospector as P
    with open(os.path.join(OUT, "kcnt1_dataset.json"), encoding="utf-8") as fh:
        kds = json.load(fh)
    fams = [f for f in aibeta.FAMILY_IDS if f in kds[0]["families"]]
    read_fams = [f for f in fams if f != "origin"]

    def new_cols(path, keep):
        with np.load(path) as z:
            M = np.hstack([z[f][keep].astype(np.float64) for f in NEW])
        M[~np.isfinite(M)] = np.nan
        return M

    K = []
    for s in kds:
        fam, ok, _tr, _pk = P.load_block(s["read_path"], read_fams)
        rows = s["rows"]
        fam = dict(fam)
        fam["origin"] = P.origin_block({"events": rows,
                                        "origin": [r["origin"] for r in rows]})
        X = np.hstack([fam[f] for f in fams]).astype(np.float64)
        X[~np.isfinite(X)] = np.nan
        y = np.array([-1 if r["y"] is None else r["y"] for r in rows])
        keep = ok.astype(bool) & (y >= 0)
        unp = np.array([r.get("shipped_call") != "spike" for r in rows])
        K.append({"label": s["label"], "X": X[keep], "y": y[keep],
                  "unprimed": unp[keep], "idx": np.flatnonzero(keep),
                  "new": new_cols(os.path.join(FEAT, "K_" + safe(s["label"]) + ".npz"), keep)})

    with open(os.path.join(A.LOGS_DIR, ".cache", "prospector", "dataset.json"),
              encoding="utf-8") as fh:
        pds = json.load(fh)
    data, _failed = P.read_all(pds["entries"], A._aibeta_open, A.AIBETA,
                               want_filt={"notch", "10_40", "5_100", "hp1"},
                               want_spec=True, log=log, processes=6,
                               logs_dir=A.LOGS_DIR)
    Xp, yp, gp, Np, pidx = [], [], [], [], []
    for e, f in data:
        ok = f["ok"].astype(bool)
        pidx.append((e["label"], np.flatnonzero(ok)))
        Xp.append(np.hstack([f["fam"][x] for x in fams])[ok])
        yp.append(np.asarray(f["y"])[ok].astype(int))
        gp += ["P:" + e["mouse_key"]] * int(ok.sum())
        Np.append(new_cols(os.path.join(FEAT, "P_" + safe(e["label"]) + ".npz"), ok))
    Xp = np.vstack(Xp).astype(np.float64)
    Xp[~np.isfinite(Xp)] = np.nan
    return K, {"X": Xp, "y": np.concatenate(yp), "g": np.array(gp),
               "new": np.vstack(Np), "idx": pidx}


def main():
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import GroupKFold
    from backend import aibeta
    log("loading Jarvis")
    K, P = load()
    log("PTEN %d events, KCNT1 %d events (%d not pre-called Spike)"
        % (P["y"].size, sum(k["y"].size for k in K),
           sum(int(k["unprimed"].sum()) for k in K)))

    def inputs(kind, X, N):
        return {"base": X, "all": np.hstack([X, N]), "new": N}[kind]

    # What step 4 needs about each held-out split, saved once.
    meta = {}
    for h in range(len(K)):
        tr = [j for j in range(len(K)) if j != h]
        g = np.concatenate([["K:" + K[j]["label"]] * K[j]["y"].size for j in tr]
                           + [P["g"]])
        meta["y_tr_%d" % h] = np.concatenate([K[j]["y"] for j in tr] + [P["y"]])
        meta["isk_tr_%d" % h] = np.char.startswith(g.astype(str), "K:")
        meta["fold_tr_%d" % h] = np.zeros(g.size, np.int8)
        for f, (_a, b) in enumerate(GroupKFold(n_splits=2).split(g, g, g)):
            meta["fold_tr_%d" % h][b] = f
        meta["y_te_%d" % h] = K[h]["y"]
        meta["unp_te_%d" % h] = K[h]["unprimed"]
    meta["labels"] = np.array([k["label"] for k in K])
    np.savez_compressed(os.path.join(SC, "meta.npz"), **meta)

    path = os.path.join(OUT, "step3_results.json")
    res = {"models": {}}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            res = json.load(fh)
    for mid, kind in MODELS:
        sp = os.path.join(SC, mid + ".npz")
        t_model = time.time()
        if os.path.exists(sp):
            with np.load(sp) as z:
                inner = [z["inner_%d" % h] for h in range(len(K))]
                scores = [z["test_%d" % h] for h in range(len(K))]
            log("%s: scores already saved" % mid)
        else:
            inner, scores = [], []
            Pm = inputs(kind, P["X"], P["new"])
            for h in range(len(K)):
                t1 = time.time()
                tr = [j for j in range(len(K)) if j != h]
                X = np.vstack([inputs(kind, K[j]["X"], K[j]["new"]) for j in tr] + [Pm])
                y = meta["y_tr_%d" % h]
                fold = meta["fold_tr_%d" % h]
                inn = np.full(y.size, np.nan)
                for f in (0, 1):
                    a, b = fold != f, fold == f
                    inn[b] = aibeta._proba(fit(mid, X[a], y[a]), X[b])
                inner.append(inn)
                scores.append(aibeta._proba(fit(mid, X, y),
                                            inputs(kind, K[h]["X"], K[h]["new"])))
                log("  %-9s held out %-28s AUC %.3f (%.0f s)"
                    % (mid, K[h]["label"], roc_auc_score(K[h]["y"], scores[-1]),
                       time.time() - t1))
            np.savez_compressed(sp, **{("inner_%d" % h): inner[h] for h in range(len(K))},
                                **{("test_%d" % h): scores[h] for h in range(len(K))})
        bars = []
        for h in range(len(K)):
            ok = meta["isk_tr_%d" % h] & (meta["y_tr_%d" % h] == 0)
            bars.append(bars_from(inner[h][ok]))
        r = summarize(K, scores, bars)
        r["unprimed"] = summarize(K, scores, bars, unprimed=True)["total"]
        r["inputs"] = kind
        if mid not in res["models"] or "minutes" not in res["models"][mid]:
            r["minutes"] = round((time.time() - t_model) / 60, 1)
        else:
            r["minutes"] = res["models"][mid]["minutes"]
        res["models"][mid] = r
        t = r["total"]
        log("%-9s AUC %.3f (median %.3f) | zero-garbage: %.1f%%, %d through | "
            "99%%: %.1f%%, %d through | unprimed AUC %.3f | %.0f min"
            % (mid, t["auc_pooled"], t["auc_median_session"],
               100 * t["t1.0"]["recall"], t["t1.0"]["garbage_through"],
               100 * t["t0.99"]["recall"], t["t0.99"]["garbage_through"],
               r["unprimed"]["auc_pooled"], r["minutes"]))
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1)
    log("done")


if __name__ == "__main__":
    main()
