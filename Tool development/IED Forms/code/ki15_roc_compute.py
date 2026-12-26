"""PREDICTING IEDs FROM THE DENTATE'S FIRING (12-22): ROC analyses built on the pooled finding (IED_Firing_Before_Pooled
page 4: before IEDs + BTs the IED+ dentate skips the 2-0.8 s dip and fires more from 0.9 to 0.3 s before).

  python ki15_roc_compute.py -> IED Forms/data/ki_roc.json, %LOCALAPPDATA%/Jarvis/ki/roc_curves.npz

Events: the five IED+ mice. Target IEDs + BTs (version 2, the main run) or IEDs alone (version 1), against IED+ DSs.
Sets: all events; both sinks big.
Firing: all dentate units pooled, 25 ms bins, log2(rate / session rate + 0.25), as the figure.
Predictors
  windows   early 3-2 s, middle 2-0.8 s, late 0.8 s to the cutoff; the dip = middle - early (negative = a dip)
            model "firing windows" = middle, late, dip
  curve     the whole curve from 3 s to the cutoff in 100 ms steps, a penalized (L2) logistic model, its penalty
            chosen inside each training fold
  current + fast: both sinks (log2 against the mouse's median DS) and their interaction, and the upper blade's
            100-220 Hz over 130-30 ms (S3): the best model so far (What sets up an IED v5, page 4d)
Cutoffs: the late window and the curve end 0.15 s before the peak (as the figure) or 0.3 s before (a strict forecast).
Two ways
  POOLED  every event one sample, no mouse terms; 5-fold cross-validation (stratified by outcome) x 10; one AUC over
          all held-out events; 95% interval by resampling events; P against 0.5 by shuffling outcomes (1,000).
  WITHIN MOUSE  firing measures as within-mouse robust z, a constant per mouse in every model; 5-fold CV stratified
          by mouse and outcome x 10; AUC inside each mouse from the held-out predictions, the mean of the five;
          and trained on four mice, tested on the fifth.
Unfitted: each window measure's own AUC (pooled; and inside each mouse, P by shuffling outcomes within mouse).
Added value: likelihood-ratio test of adding the firing windows to current + fast (pooled: no mouse terms; within
mouse: a constant per mouse).
Exploratory: nothing corrected.
"""
import json
import os
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats as st
from sklearn.linear_model import LogisticRegression, LogisticRegressionCV
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
FPR = np.linspace(0, 1, 201)
REPS, NPERM = 10, 1000
rng = np.random.default_rng(15)

E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
E = E.assign(pos=E.groupby("lab").cumcount().to_numpy())
TR = {lab: np.load(os.path.join(TRD, "%s_traces.npz" % lab))["cells_dg"].astype(float) for lab in IEDP}
T = np.load(os.path.join(TRD, "m13_traces.npz"))["t"]
Q = E[(E.grp == "ied") & E.kind.isin(["IED", "BT", "DS"])].copy()
L = np.array([np.log2(TR[l][p] + 0.25) for l, p in zip(Q.lab, Q.pos)])
med = Q[Q.kind == "DS"].groupby("lab")[["up_in", "lo_in"]].median()
Q["lu"] = np.log2(Q.up_in.clip(lower=0.5) / Q.lab.map(med.up_in))
Q["ll"] = np.log2(Q.lo_in.clip(lower=0.5) / Q.lab.map(med.lo_in))
Q["lu_x_ll"] = Q.lu * Q.ll
Q["S3"] = Q.S3.fillna(Q.groupby("lab").S3.transform("median"))
Q["big"] = (Q.lu > 0) & (Q.ll > 0)


def wmean(a, b):
    return L[:, (T >= a - 1e-9) & (T <= b + 1e-9)].mean(axis=1)


Q["early"], Q["middle"] = wmean(-3.0, -2.0), wmean(-2.0, -0.8)
Q["dip"] = Q.middle - Q.early
CUTS = {"0.15": -0.15, "0.30": -0.30}
CURVE = {}
for ck, c in CUTS.items():
    Q["late_" + ck] = wmean(-0.8, c)
    edges = np.arange(-3.0, c + 1e-9, 0.1)
    cols = []
    for k, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        nm = "c%s_%02d" % (ck, k)
        Q[nm] = L[:, (T >= a - 1e-9) & (T < b - 1e-9)].mean(axis=1)
        cols.append(nm)
    CURVE[ck] = cols


def rz(v):
    md = np.nanmedian(v)
    mad = 1.4826 * np.nanmedian(np.abs(v - md))
    return ((v - md) / (mad if mad > 0 else np.nanstd(v))).clip(-5, 5)


ZC = ["early", "middle", "dip", "S3"] + ["late_" + c for c in CUTS] + sum(CURVE.values(), [])
for c in ZC:
    Q[c + "_z"] = Q.groupby("lab")[c].transform(rz).fillna(0.0)
CF = ["lu", "ll", "lu_x_ll", "S3"]


def models(ck):
    win = ["middle", "late_" + ck, "dip"]
    return {"firing windows": win, "firing curve": CURVE[ck], "current + fast": CF,
            "current + fast + firing windows": CF + win, "current + fast + firing curve": CF + CURVE[ck]}


def make_clf(cols, ncurve):
    if ncurve > 6:                                      # many correlated time bins: penalty chosen in the fold
        return make_pipeline(StandardScaler(), LogisticRegressionCV(Cs=np.logspace(-3, 1, 9), cv=3, penalty="l2",
                                                                    class_weight="balanced", max_iter=3000,
                                                                    scoring="roc_auc"))
    return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, class_weight="balanced", max_iter=3000))


def pooled_cv(s, cols):
    X, y = s[cols].to_numpy(float), s.y.to_numpy()
    ncurve = sum(c.startswith("c0") for c in cols)
    preds = np.zeros((REPS, len(y)))
    for r in range(REPS):
        for tr, te in StratifiedKFold(5, shuffle=True, random_state=r).split(X, y):
            preds[r, te] = make_clf(cols, ncurve).fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
    aucs = [roc_auc_score(y, p) for p in preds]
    pm = preds.mean(axis=0)
    bs = []
    for _ in range(1000):
        ix = rng.integers(0, len(y), len(y))
        if 0 < y[ix].sum() < len(ix):
            bs.append(roc_auc_score(y[ix], pm[ix]))
    nullp = np.array([roc_auc_score(rng.permutation(y), pm) for _ in range(NPERM)])
    f_, t_, _ = roc_curve(y, pm)
    return {"auc": float(np.mean(aucs)), "lo": float(np.percentile(bs, 2.5)), "hi": float(np.percentile(bs, 97.5)),
            "p": float((np.sum(nullp >= np.mean(aucs)) + 1) / (NPERM + 1))}, np.interp(FPR, f_, t_), pm


def within_cv(s, cols):
    zc = [c + "_z" if c in ZC else c for c in cols]
    labs, y = s.lab.to_numpy(), s.y.to_numpy()
    D = pd.get_dummies(s.lab).astype(float).to_numpy()
    X = np.column_stack([D, s[zc].to_numpy(float)])
    ncurve = sum(c.startswith("c0") for c in cols)
    strat = np.array(["%s_%d" % (a, b) for a, b in zip(labs, y)])
    per = {l: [] for l in IEDP}
    curves = {l: [] for l in IEDP}
    for r in range(REPS):
        pr = np.zeros(len(y))
        for tr, te in StratifiedKFold(5, shuffle=True, random_state=r).split(X, strat):
            pr[te] = make_clf(cols, ncurve).fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
        for l in IEDP:
            m = labs == l
            if y[m].sum() >= 3:
                per[l].append(roc_auc_score(y[m], pr[m]))
                f_, t_, _ = roc_curve(y[m], pr[m])
                curves[l].append(np.interp(FPR, f_, t_))
    au = {l: float(np.mean(v)) for l, v in per.items() if v}
    lomo = {}
    Xz = s[zc].to_numpy(float)
    for l in IEDP:
        m = labs == l
        if y[m].sum() < 3:
            continue
        mdl = make_clf(cols, ncurve).fit(Xz[~m], y[~m])
        lomo[l] = float(roc_auc_score(y[m], mdl.predict_proba(Xz[m])[:, 1]))
    return ({"within": au, "mean": float(np.mean(list(au.values()))), "lomo": lomo,
             "mean_lomo": float(np.mean(list(lomo.values()))), "mice_above_half": int(sum(v > 0.5 for v in au.values()))},
            {l: np.mean(v, axis=0) for l, v in curves.items() if v})


def unfitted(s, c):
    y, labs = s.y.to_numpy(), s.lab.to_numpy()
    v = s[c].to_numpy(float)
    pooled = roc_auc_score(y, v)
    nullp = np.array([roc_auc_score(rng.permutation(y), v) for _ in range(NPERM)])
    per = {l: float(roc_auc_score(y[labs == l], v[labs == l])) for l in IEDP if y[labs == l].sum() >= 3}
    obs = np.mean(list(per.values()))
    null = []
    idx = {l: np.where(labs == l)[0] for l in per}
    for _ in range(NPERM):
        null.append(np.mean([roc_auc_score(rng.permutation(y[ix]), v[ix]) for ix in idx.values()]))
    null = np.array(null)
    return {"pooled": float(pooled), "p_pooled": float((np.sum(np.abs(nullp - 0.5) >= abs(pooled - 0.5)) + 1) / (NPERM + 1)),
            "within": per, "mean_within": float(obs), "mice_above_half": int(sum(a > 0.5 for a in per.values())),
            "p_within": float((np.sum(np.abs(null - 0.5) >= abs(obs - 0.5)) + 1) / (NPERM + 1))}


def lr_add(s, base, add, mouse):
    def fit(cols):
        X = s[cols].copy()
        if mouse:
            X = pd.concat([pd.get_dummies(s.lab, drop_first=True).astype(float), X], axis=1)
        X = (X - X.mean()) / X.std().replace(0, 1)
        return sm.Logit(s.y.to_numpy(), sm.add_constant(X)).fit(disp=0, maxiter=300)
    zc = (lambda cs: [c + "_z" if (mouse and c in ZC) else c for c in cs])
    f1, f0 = fit(zc(base + add)), fit(zc(base))
    lr = 2 * (f1.llf - f0.llf)
    co = {c: float(f1.params[cz]) for c, cz in zip(add, zc(add))}
    pv = {c: float(f1.pvalues[cz]) for c, cz in zip(add, zc(add))}
    return {"lr": float(lr), "df": len(add), "p": float(st.chi2.sf(lr, len(add))), "coef_sd": co, "p_each": pv}


OUT, CUR = {}, {"fpr": FPR}
for ver, kinds in (("v2", ["IED", "BT"]), ("v1", ["IED"])):
    for setname in ("all", "big"):
        s = Q[Q.kind.isin(kinds + ["DS"])]
        s = s[s.big] if setname == "big" else s
        s = s.assign(y=s.kind.isin(kinds).astype(int).to_numpy())
        key = "%s|%s" % (ver, setname)
        res = {"n_pos": {l: int(s[s.lab == l].y.sum()) for l in IEDP},
               "n_ds": {l: int(((s.lab == l) & (s.y == 0)).sum()) for l in IEDP}, "cuts": {}}
        for ck in CUTS:
            rc = {"unfitted": {c: unfitted(s, c) for c in ("early", "middle", "late_" + ck, "dip")},
                  "pooled": {}, "within": {}}
            for nm, cols in models(ck).items():
                r_, cur, pm = pooled_cv(s, cols)
                rc["pooled"][nm] = r_
                CUR["%s|%s|pooled|%s" % (key, ck, nm)] = cur
                w_, wc = within_cv(s, cols)
                rc["within"][nm] = w_
                for l, c_ in wc.items():
                    CUR["%s|%s|within|%s|%s" % (key, ck, nm, l)] = c_
            win = ["middle", "late_" + ck, "dip"]
            rc["add_pooled"] = lr_add(s, CF, win, mouse=False)
            rc["add_within"] = lr_add(s, CF, win, mouse=True)
            res["cuts"][ck] = rc
            print("== %s cut %s  pos %d ds %d" % (key, ck, sum(res["n_pos"].values()), sum(res["n_ds"].values())))
            for c, v in rc["unfitted"].items():
                print("   unfitted %-10s pooled %.3f P %.3f | within %.3f (%d/5) P %.3f  %s" % (
                    c, v["pooled"], v["p_pooled"], v["mean_within"], v["mice_above_half"], v["p_within"],
                    {k: round(a, 2) for k, a in v["within"].items()}))
            for nm in models(ck):
                a, b = rc["pooled"][nm], rc["within"][nm]
                print("   %-32s pooled %.3f (%.3f-%.3f) P %.3f | within %.3f (%d/5) LOMO %.3f  %s" % (
                    nm, a["auc"], a["lo"], a["hi"], a["p"], b["mean"], b["mice_above_half"], b["mean_lomo"],
                    {k: round(x, 2) for k, x in b["within"].items()}))
            for w in ("add_pooled", "add_within"):
                v = rc[w]
                print("   %s: LR %.1f df %d P %.3g  coef/SD %s  P %s" % (w, v["lr"], v["df"], v["p"],
                                                                     {k: round(x, 2) for k, x in v["coef_sd"].items()},
                                                                     {k: round(x, 4) for k, x in v["p_each"].items()}))
        OUT[key] = res
json.dump(OUT, open(os.path.join(DATA, "ki_roc.json"), "w"), indent=1)
np.savez_compressed(os.path.join(TRD, "roc_curves.npz"), **CUR)
print("written")
