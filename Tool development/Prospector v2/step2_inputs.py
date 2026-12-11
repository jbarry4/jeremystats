# -*- coding: utf-8 -*-
"""Prospector v2, step 2: do the new measurements help?

Training data: KCNT1 + all PTEN (step 1's choice). Tested exactly as step 1:
leave one KCNT1 session out, Spike bar set from held-out KCNT1 garbage in the
training sessions. Only the inputs change:

  base        today's Prospector inputs (step 1)
  +entropy    + the entropy family          (features_v2.py)
  +pac        + phase-amplitude coupling
  +bandpower  + relative band power
  +all        + all three
  new only    the three new families without today's inputs

Each is trained with seed 0; then today's inputs and the best new variant
are trained again with seeds 1 and 2, to see how much a single run wobbles.
Also: how well each new measurement alone separates spikes from garbage.

    python step2_inputs.py   -> out/step2_results.json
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
T0 = time.time()
TARGETS = (1.0, 0.99)
NEW = ("entropy", "pac", "bandpower")
VARIANTS = [("base", True, ()), ("+entropy", True, ("entropy",)),
            ("+pac", True, ("pac",)), ("+bandpower", True, ("bandpower",)),
            ("+all", True, NEW), ("new only", False, NEW)]


def log(m):
    print("[%6.0f s] %s" % (time.time() - T0, m), flush=True)


def safe(name):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name)


def main():
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import GroupKFold
    import features_v2 as F2
    log("loading Jarvis")
    from backend import app as A
    from backend import aibeta, prospector as P

    with open(os.path.join(OUT, "kcnt1_dataset.json"), encoding="utf-8") as fh:
        kds = json.load(fh)
    fams = [f for f in aibeta.FAMILY_IDS if f in kds[0]["families"]]
    read_fams = [f for f in fams if f != "origin"]

    def new_cols(path, keep):
        with np.load(path) as z:
            return {f: z[f][keep].astype(np.float64) for f in NEW}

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
        K.append({"label": s["label"], "X": X[keep], "y": y[keep],
                  "new": new_cols(os.path.join(FEAT, "K_" + safe(s["label"]) + ".npz"), keep)})

    with open(os.path.join(A.LOGS_DIR, ".cache", "prospector", "dataset.json"),
              encoding="utf-8") as fh:
        pds = json.load(fh)
    data, failed = P.read_all(pds["entries"], A._aibeta_open, A.AIBETA,
                              want_filt={"notch", "10_40", "5_100", "hp1"},
                              want_spec=True, log=log, processes=6,
                              logs_dir=A.LOGS_DIR)
    Xp, yp, gp, Np = [], [], [], {f: [] for f in NEW}
    for e, f in data:
        ok = f["ok"].astype(bool)
        Xp.append(np.hstack([f["fam"][x] for x in fams])[ok])
        yp.append(np.asarray(f["y"])[ok].astype(int))
        gp += ["P:" + e["mouse_key"]] * int(ok.sum())
        nc = new_cols(os.path.join(FEAT, "P_" + safe(e["label"]) + ".npz"), ok)
        for k in NEW:
            Np[k].append(nc[k])
    Xp = np.vstack(Xp).astype(np.float64)
    Xp[~np.isfinite(Xp)] = np.nan
    yp = np.concatenate(yp)
    gp = np.array(gp)
    Np = {k: np.vstack(v) for k, v in Np.items()}
    for k in NEW:
        Np[k][~np.isfinite(Np[k])] = np.nan
        for kk in K:
            kk["new"][k][~np.isfinite(kk["new"][k])] = np.nan
    log("PTEN %d events, KCNT1 %d events" % (yp.size, sum(k["y"].size for k in K)))

    missing = {
        "kcnt1": round(float(np.mean([np.isnan(k["new"]["pac"][:, 0]).mean()
                                      for k in K])), 4),
        "pten": round(float(np.isnan(Np["pac"][:, 0]).mean()), 4)}
    log("new measurements missing: %s" % missing)

    # ---- each new measurement alone, on KCNT1 (all sessions) and PTEN
    single = []
    yk_all = np.concatenate([k["y"] for k in K])
    for f in NEW:
        Mk = np.vstack([k["new"][f] for k in K])
        for j, name in enumerate(F2.NAMES[f]):
            row = {"family": f, "name": name}
            for tag, M, yy in (("kcnt1", Mk, yk_all), ("pten", Np[f], yp)):
                v = M[:, j]
                s = np.isfinite(v)
                a = roc_auc_score(yy[s], v[s]) if s.sum() > 50 else np.nan
                row["auc_" + tag] = round(float(max(a, 1 - a)), 4)
                row["dir_" + tag] = "higher in spikes" if a >= 0.5 else "higher in garbage"
            single.append(row)
    single.sort(key=lambda r: -r["auc_kcnt1"])
    log("best single new measurements on KCNT1: %s"
        % [(r["name"], r["auc_kcnt1"]) for r in single[:6]])

    def fit(X, y, seed):
        return aibeta._fit("hgb", X, y, seed)

    def bars_from(pg):
        return {t: (float(pg.max()) if t >= 1.0 else float(np.quantile(pg, t))) + 1e-9
                for t in TARGETS}

    def matrices(use_base, extra):
        def one(base, newd):
            parts = ([base] if use_base else []) + [newd[f] for f in extra]
            return np.hstack(parts)
        Pm = one(Xp, Np)
        Km = [one(k["X"], k["new"]) for k in K]
        return Pm, Km

    def run(name, use_base, extra, seed):
        Pm, Km = matrices(use_base, extra)
        scores, bars = [], []
        for h in range(len(K)):
            t1 = time.time()
            tr = [j for j in range(len(K)) if j != h]
            X = np.vstack([Km[j] for j in tr] + [Pm])
            y = np.concatenate([K[j]["y"] for j in tr] + [yp])
            g = np.concatenate([["K:" + K[j]["label"]] * K[j]["y"].size
                                for j in tr] + [gp])
            inner = np.full(y.size, np.nan)
            for a, b in GroupKFold(n_splits=2).split(X, y, g):
                inner[b] = aibeta._proba(fit(X[a], y[a], seed), X[b])
            isk = np.char.startswith(g.astype(str), "K:")
            bars.append(bars_from(inner[isk & (y == 0) & np.isfinite(inner)]))
            scores.append(aibeta._proba(fit(X, y, seed), Km[h]))
            log("  %-11s seed %d  held out %-28s AUC %.3f (%.0f s)"
                % (name, seed, K[h]["label"],
                   roc_auc_score(K[h]["y"], scores[-1]), time.time() - t1))
        return summarize(scores, bars, Pm.shape[1])

    def summarize(scores, bars, n_inputs):
        rows, c_all = [], {t: [] for t in TARGETS}
        for h, k in enumerate(K):
            y, p = k["y"], scores[h]
            r = {"session": k["label"], "auc": round(float(roc_auc_score(y, p)), 4)}
            for t in TARGETS:
                c = p >= bars[h][t]
                c_all[t].append(c)
                r["t%s" % t] = {"recall": round(float((c & (y == 1)).sum() / max(1, (y == 1).sum())), 4),
                                "garbage_through": int((c & (y == 0)).sum())}
            rows.append(r)
        y = np.concatenate([k["y"] for k in K])
        tot = {"n_inputs": int(n_inputs),
               "auc_pooled": round(float(roc_auc_score(y, np.concatenate(scores))), 4),
               "auc_median_session": round(float(np.median([r["auc"] for r in rows])), 4)}
        for t in TARGETS:
            c = np.concatenate(c_all[t])
            tot["t%s" % t] = {
                "recall": round(float((c & (y == 1)).sum() / max(1, (y == 1).sum())), 4),
                "garbage_through": int((c & (y == 0)).sum()),
                "recall_median_session": round(float(np.median([r["t%s" % t]["recall"] for r in rows])), 4)}
        return {"total": tot, "sessions": rows}

    res = {"variants": {}, "seeds": {}, "single": single, "missing": missing,
           "names": F2.NAMES}
    for name, use_base, extra in VARIANTS:
        res["variants"][name] = run(name, use_base, extra, 0)
        t = res["variants"][name]["total"]
        log("%-11s AUC %.3f (median %.3f) | zero-garbage: %.1f%%, %d through | "
            "99%%: %.1f%%, %d through"
            % (name, t["auc_pooled"], t["auc_median_session"],
               100 * t["t1.0"]["recall"], t["t1.0"]["garbage_through"],
               100 * t["t0.99"]["recall"], t["t0.99"]["garbage_through"]))
        with open(os.path.join(OUT, "step2_results.json"), "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1)

    # The best new variant by pooled AUC, then the zero-garbage recall.
    cand = [v for v in res["variants"] if v not in ("base", "new only")]
    best = max(cand, key=lambda v: (res["variants"][v]["total"]["auc_pooled"],
                                    res["variants"][v]["total"]["t1.0"]["recall"]))
    res["best"] = best
    for name in ("base", best):
        use_base, extra = next((u, e) for n, u, e in VARIANTS if n == name)
        res["seeds"][name] = [res["variants"][name]["total"]]
        for seed in (1, 2):
            res["seeds"][name].append(run(name, use_base, extra, seed)["total"])
            with open(os.path.join(OUT, "step2_results.json"), "w", encoding="utf-8") as fh:
                json.dump(res, fh, indent=1)
    res["minutes"] = round((time.time() - T0) / 60, 1)
    with open(os.path.join(OUT, "step2_results.json"), "w", encoding="utf-8") as fh:
        json.dump(res, fh, indent=1)
    for name, ts in res["seeds"].items():
        log("%s over 3 seeds: AUC %s | zero-garbage %s"
            % (name, [t["auc_pooled"] for t in ts],
               [t["t1.0"]["recall"] for t in ts]))
    log("done")


if __name__ == "__main__":
    main()
