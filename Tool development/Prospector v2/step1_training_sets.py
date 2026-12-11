# -*- coding: utf-8 -*-
"""Prospector v2, step 1: which training set works best on KCNT1?

Every result is measured on KCNT1 sessions the model never saw (leave one
KCNT1 session out). Training sets:

  A  PTEN only            today's Prospector's data (one model; never saw KCNT1)
  B  KCNT1 only           the other 9 KCNT1 sessions
  C  KCNT1 + all PTEN
  D  KCNT1 + PTEN garbage only
  E  KCNT1 x2 + all PTEN  PTEN at half the weight of KCNT1

Same model (Prospector's gradient-boosted trees, classes balanced) and the
same inputs (the shipped Prospector's) for all five, so only the data
differs. The Spike bar is set the way Prospector's is, inside the training
data and never by the session tested: above a share (`TARGETS`) of the
KCNT1 garbage scores of training sessions held out by an inner split.

    python step1_training_sets.py   -> out/step1_results.json
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(os.path.join(HERE, "..", "..", "_Jarvis", "app"))
sys.path.insert(0, APP)
os.chdir(APP)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace",
                           line_buffering=True)
except Exception:                                        # noqa: BLE001
    pass
OUT = os.path.join(HERE, "out")
T0 = time.time()
TARGETS = (1.0, 0.99)
SETS = ("A", "B", "C", "D", "E")
SEED = 0


def log(m):
    print("[%6.0f s] %s" % (time.time() - T0, m), flush=True)


def main():
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import GroupKFold
    log("loading Jarvis")
    from backend import app as A
    from backend import aibeta, prospector as P

    with open(os.path.join(OUT, "kcnt1_dataset.json"), encoding="utf-8") as fh:
        kds = json.load(fh)
    fams = [f for f in aibeta.FAMILY_IDS if f in kds[0]["families"]]
    read_fams = [f for f in fams if f != "origin"]
    log("inputs: %d families" % len(fams))

    # KCNT1
    K = []
    for s in kds:
        got = P.load_block(s["read_path"], read_fams)
        if got is None:
            raise SystemExit("no read for %s" % s["label"])
        fam, ok, _tr, _pk = got
        rows = s["rows"]
        fam = dict(fam)
        fam["origin"] = P.origin_block({"events": rows,
                                        "origin": [r["origin"] for r in rows]})
        X = np.hstack([fam[f] for f in fams]).astype(np.float64)
        X[~np.isfinite(X)] = np.nan
        y = np.array([-1 if r["y"] is None else r["y"] for r in rows])
        keep = ok.astype(bool) & (y >= 0)
        K.append({"label": s["label"], "X": X[keep], "y": y[keep],
                  "shipped_p": np.array([np.nan if r["shipped_p"] is None
                                         else r["shipped_p"] for r in rows])[keep],
                  "shipped_call": np.array([str(r["shipped_call"]) for r in rows])[keep],
                  "by_ai": np.array([r["by"] == P.BY for r in rows])[keep],
                  "origin": np.array([str(r["origin"]) for r in rows])[keep],
                  "t_spike": s["t_spike"]})
        log("  %-30s %5d events (%d spike, %d garbage)"
            % (s["label"], keep.sum(), (y[keep] == 1).sum(), (y[keep] == 0).sum()))

    # PTEN, from Prospector's own training cache.
    with open(os.path.join(A.LOGS_DIR, ".cache", "prospector", "dataset.json"),
              encoding="utf-8") as fh:
        pds = json.load(fh)
    data, failed = P.read_all(pds["entries"], A._aibeta_open, A.AIBETA,
                              want_filt={"notch", "10_40", "5_100", "hp1"},
                              want_spec=True, log=log, processes=6,
                              logs_dir=A.LOGS_DIR)
    if failed:
        log("PTEN not read: %s" % failed)
    Xp, yp, gp = [], [], []
    for e, f in data:
        ok = f["ok"].astype(bool)
        Xp.append(np.hstack([f["fam"][x] for x in fams])[ok])
        yp.append(np.asarray(f["y"])[ok].astype(int))
        gp += ["P:" + e["mouse_key"]] * int(ok.sum())
    Xp = np.vstack(Xp).astype(np.float64)
    Xp[~np.isfinite(Xp)] = np.nan
    yp = np.concatenate(yp)
    gp = np.array(gp)
    log("PTEN: %d recordings, %d events (%d spike, %d garbage)"
        % (len(data), yp.size, (yp == 1).sum(), (yp == 0).sum()))

    def fit(X, y):
        return aibeta._fit("hgb", X, y, SEED)

    def score(m, X):
        return aibeta._proba(m, X)

    def bars_from(pg):
        out = {}
        for t in TARGETS:
            out[t] = (float(pg.max()) if t >= 1.0 else float(np.quantile(pg, t))) + 1e-9
        return out

    # ---- A: PTEN only, one model; bar from the OTHER KCNT1 sessions' garbage
    log("A: one model on all of PTEN")
    mA = fit(Xp, yp)
    pA = [score(mA, k["X"]) for k in K]

    scores = {s: [None] * len(K) for s in SETS}
    bars = {s: [None] * len(K) for s in SETS}
    for h in range(len(K)):
        pg = np.concatenate([pA[j][K[j]["y"] == 0] for j in range(len(K)) if j != h])
        scores["A"][h] = pA[h]
        bars["A"][h] = bars_from(pg)

    for h in range(len(K)):
        tr = [j for j in range(len(K)) if j != h]
        Xk = np.vstack([K[j]["X"] for j in tr])
        yk = np.concatenate([K[j]["y"] for j in tr])
        gk = np.concatenate([["K:" + K[j]["label"]] * K[j]["y"].size for j in tr])
        g_only = yp == 0
        sets = {
            "B": (Xk, yk, gk),
            "C": (np.vstack([Xk, Xp]), np.concatenate([yk, yp]),
                  np.concatenate([gk, gp])),
            "D": (np.vstack([Xk, Xp[g_only]]), np.concatenate([yk, yp[g_only]]),
                  np.concatenate([gk, gp[g_only]])),
            "E": (np.vstack([Xk, Xk, Xp]), np.concatenate([yk, yk, yp]),
                  np.concatenate([gk, gk, gp])),
        }
        for name, (X, y, g) in sets.items():
            t1 = time.time()
            # Inner split by session/recording; the bar from the held-out
            # KCNT1 garbage. For E the doubled KCNT1 rows share a group, so
            # a session is never on both sides.
            inner_p = np.full(y.size, np.nan)
            for a, b in GroupKFold(n_splits=2).split(X, y, g):
                inner_p[b] = score(fit(X[a], y[a]), X[b])
            isk = np.char.startswith(g.astype(str), "K:")
            pg = inner_p[isk & (y == 0) & np.isfinite(inner_p)]
            bars[name][h] = bars_from(pg)
            scores[name][h] = score(fit(X, y), K[h]["X"])
            log("  held out %-28s set %s  AUC %.3f  (%.0f s)"
                % (K[h]["label"], name,
                   roc_auc_score(K[h]["y"], scores[name][h]), time.time() - t1))

    # ---- summaries
    def summarize(name, sel_fn=None):
        rows, all_y, all_p, all_c = [], [], [], {t: [] for t in TARGETS}
        for h, k in enumerate(K):
            sel = np.ones(k["y"].size, bool) if sel_fn is None else sel_fn(k)
            y, p = k["y"][sel], scores[name][h][sel]
            r = {"session": k["label"], "n": int(sel.sum()),
                 "n_spike": int((y == 1).sum()), "n_garbage": int((y == 0).sum()),
                 "auc": (round(float(roc_auc_score(y, p)), 4)
                         if 0 < y.sum() < y.size else None)}
            for t in TARGETS:
                c = p >= bars[name][h][t]
                r["t%s" % t] = {"bar": round(bars[name][h][t], 4),
                                "spike_called": int(c.sum()),
                                "spikes_caught": int((c & (y == 1)).sum()),
                                "garbage_through": int((c & (y == 0)).sum()),
                                "recall": round(float((c & (y == 1)).sum()
                                                      / max(1, (y == 1).sum())), 4)}
                all_c[t].append(c)
            rows.append(r)
            all_y.append(y)
            all_p.append(p)
        y = np.concatenate(all_y)
        tot = {"n": int(y.size), "n_spike": int((y == 1).sum()),
               "n_garbage": int((y == 0).sum()),
               "auc_pooled": round(float(roc_auc_score(y, np.concatenate(all_p))), 4),
               "auc_median_session": round(float(np.median(
                   [r["auc"] for r in rows if r["auc"] is not None])), 4)}
        for t in TARGETS:
            c = np.concatenate(all_c[t])
            tot["t%s" % t] = {
                "spike_called": int(c.sum()),
                "spikes_caught": int((c & (y == 1)).sum()),
                "garbage_through": int((c & (y == 0)).sum()),
                "recall": round(float((c & (y == 1)).sum() / max(1, (y == 1).sum())), 4),
                "purity": round(float((c & (y == 1)).sum() / max(1, c.sum())), 4),
                "recall_median_session": round(float(np.median(
                    [r["t%s" % t]["recall"] for r in rows])), 4),
                "sessions_with_garbage_through": sum(
                    1 for r in rows if r["t%s" % t]["garbage_through"] > 0)}
        return {"total": tot, "sessions": rows}

    res = {"sets": {}, "unprimed": {}, "facts": {}}
    for s in SETS:
        res["sets"][s] = summarize(s)
        # Events people decided without a Spike call from today's Prospector
        # on screen.
        res["unprimed"][s] = summarize(s, lambda k: k["shipped_call"] != "spike")
    # Today's Prospector exactly as shipped (its own bar).
    shipped = []
    for k in K:
        y, p = k["y"], np.nan_to_num(k["shipped_p"], nan=-1)
        c = p >= k["t_spike"]
        shipped.append({"session": k["label"], "spike_called": int(c.sum()),
                        "spikes_caught": int((c & (y == 1)).sum()),
                        "garbage_through": int((c & (y == 0)).sum()),
                        "recall": round(float((c & (y == 1)).sum()
                                              / max(1, (y == 1).sum())), 4),
                        "auc": round(float(roc_auc_score(y, np.nan_to_num(k["shipped_p"], nan=0.5))), 4)})
    res["shipped"] = shipped
    res["facts"] = {
        "kcnt1_sessions": [k["label"] for k in K],
        "kcnt1_events": int(sum(k["y"].size for k in K)),
        "kcnt1_spike": int(sum((k["y"] == 1).sum() for k in K)),
        "kcnt1_garbage": int(sum((k["y"] == 0).sum() for k in K)),
        "label_left_as_prospector": int(sum(k["by_ai"].sum() for k in K)),
        "shown_spike_call": int(sum((k["shipped_call"] == "spike").sum() for k in K)),
        "shown_spike_call_then_garbage": int(sum(((k["shipped_call"] == "spike")
                                                  & (k["y"] == 0)).sum() for k in K)),
        "pten_recordings": len(data), "pten_events": int(yp.size),
        "pten_spike": int((yp == 1).sum()), "pten_garbage": int((yp == 0).sum()),
        "n_features": int(K[0]["X"].shape[1]),
        "minutes": round((time.time() - T0) / 60, 1),
    }
    with open(os.path.join(OUT, "step1_results.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
    for s in SETS:
        t = res["sets"][s]["total"]
        log("%s  AUC %.3f (median %.3f) | bar 1.0: %.1f%% spikes, %d garbage | "
            "bar 0.99: %.1f%% spikes, %d garbage"
            % (s, t["auc_pooled"], t["auc_median_session"],
               100 * t["t1.0"]["recall"], t["t1.0"]["garbage_through"],
               100 * t["t0.99"]["recall"], t["t0.99"]["garbage_through"]))
    log("done")


if __name__ == "__main__":
    main()
