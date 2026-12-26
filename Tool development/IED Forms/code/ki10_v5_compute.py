"""WHAT SETS UP AN IED, version 5 (12-22): section 2 without partners. IEDs against DSs in the IED+ mice (BTs set
aside), current, fast activity and cell activity in one model.

  python ki10_v5_compute.py -> IED Forms/data/ki_v5.json, %LOCALAPPDATA%/Jarvis/ki/v5_curves.npz

No matched partners and no WT partners: the input/output difference between IED+ and WT is a property of the mouse
(page 3); here the question is which events of an IED+ mouse are IEDs. Current enters the model as covariates instead
of being matched away.

Two sets of events: every IED and DS of the five IED+ mice, and those inside page 5 a's upper-right quadrant (both
sinks above the mouse's median DS).
Predictors (all measured before the event, except the sinks' own size):
  current   upper and lower sink, log2 against the mouse's median DS (per doubling), and their interaction
  fast      upper-blade 100-220 Hz over the 130-30 ms before (S3)
  cells     interneurons 2 s (S1), bursts 2 s (S2), dentate firing 2 s (S4), dentate firing in the last second
  Activity measures as within-mouse robust z (median / MAD, clipped at +-5): odds per spread.
1  One logistic model with a constant per mouse: each predictor's odds ratio, CI and P with the others held fixed;
   each block's own contribution (likelihood-ratio test of dropping it).
2  Prediction: the same model's blocks alone and together. Cross-validated with the five mice pooled (5 folds
   stratified by mouse and outcome, repeated 10 times; a constant per mouse), AUC inside each mouse from the held-out
   predictions; and trained on four mice, tested on the fifth. ROC curves per mouse.
3  Plain averages of the dentate's units over the 3 s before IEDs and before DSs (per mouse, then mice averaged).
"""
import json
import os
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats as st
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
FPR = np.linspace(0, 1, 201)
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
OUT, CURVES = {}, {}

pos = E.groupby("lab").cumcount().to_numpy()
TR = {lab: np.load(os.path.join(TRD, "%s_traces.npz" % lab)) for lab in IEDP}
T = TR["m13"]["t"]
I = E[(E.grp == "ied") & E.kind.isin(["IED", "DS"])].copy()
I["pos"] = pos[I.index]
mlast = (T >= -1.0 - 1e-9) & (T + 0.0125 <= -0.04 + 1e-9)
I["fire1s"] = [np.log2((np.nanmean(TR[l]["cells_dg"][p].astype(float)[mlast]) + 0.1) / 1.1)
               for l, p in zip(I.lab, I.pos)]
med = I[I.kind == "DS"].groupby("lab")[["up_in", "lo_in"]].median()
I["lu"] = np.log2(I.up_in.clip(lower=0.5) / I.lab.map(med.up_in))
I["ll"] = np.log2(I.lo_in.clip(lower=0.5) / I.lab.map(med.lo_in))
I["lu_x_ll"] = I.lu * I.ll
I["y"] = (I.kind == "IED").astype(int)


def rz(v):
    md = np.nanmedian(v)
    mad = 1.4826 * np.nanmedian(np.abs(v - md))
    return ((v - md) / (mad if mad > 0 else np.nanstd(v))).clip(-5, 5)


for c in ("S1", "S2", "S3", "S4", "fire1s"):
    I[c + "_z"] = I.groupby("lab")[c].transform(rz).fillna(0.0)
BLOCKS = {"current": ["lu", "ll", "lu_x_ll"], "fast": ["S3_z"], "cells": ["S1_z", "S2_z", "S4_z", "fire1s_z"]}
WORD = {"lu": "upper sink (per doubling)", "ll": "lower sink (per doubling)", "lu_x_ll": "upper \u00d7 lower sink",
        "S3_z": "upper-blade 100\u2013220 Hz, 130\u201330 ms", "S1_z": "interneurons, 2 s",
        "S2_z": "dentate bursts, 2 s", "S4_z": "dentate firing, 2 s", "fire1s_z": "dentate firing, last second"}
ALL = BLOCKS["current"] + BLOCKS["fast"] + BLOCKS["cells"]
MODELS = {"current": BLOCKS["current"], "fast": BLOCKS["fast"], "cells": BLOCKS["cells"],
          "fast + cells": BLOCKS["fast"] + BLOCKS["cells"], "current + fast": BLOCKS["current"] + BLOCKS["fast"],
          "current + cells": BLOCKS["current"] + BLOCKS["cells"], "all three": ALL}


def logit(s, cols):
    X = pd.get_dummies(s.lab, drop_first=True).astype(float)
    for c in cols:
        X[c] = s[c].to_numpy()
    return sm.Logit(s.y.to_numpy(), sm.add_constant(X)).fit(disp=0, maxiter=200)


def cv_auc(s, cols, reps=10):
    labs = s.lab.to_numpy()
    y = s.y.to_numpy()
    D = pd.get_dummies(s.lab).astype(float).to_numpy()
    X = np.column_stack([D, s[cols].to_numpy()])
    strat = np.array(["%s_%d" % (a, b) for a, b in zip(labs, y)])
    per = {l: [] for l in IEDP}
    curves = {l: [] for l in IEDP}
    for r in range(reps):
        pr = np.zeros(len(y))
        for tr, te in StratifiedKFold(5, shuffle=True, random_state=r).split(X, strat):
            pr[te] = LogisticRegression(C=1.0, class_weight="balanced", max_iter=2000).fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
        for l in IEDP:
            m = labs == l
            if y[m].sum() >= 3:
                per[l].append(roc_auc_score(y[m], pr[m]))
                f_, t_, _ = roc_curve(y[m], pr[m])
                curves[l].append(np.interp(FPR, f_, t_))
    au = {l: float(np.mean(v)) for l, v in per.items() if v}
    lomo = {}
    for l in IEDP:
        m = labs == l
        if y[m].sum() < 3:
            continue
        mdl = LogisticRegression(C=1.0, class_weight="balanced", max_iter=2000).fit(s[cols].to_numpy()[~m], y[~m])
        lomo[l] = float(roc_auc_score(y[m], mdl.predict_proba(s[cols].to_numpy()[m])[:, 1]))
    return {"within": au, "mean": float(np.mean(list(au.values()))), "lomo": lomo,
            "mean_lomo": float(np.mean(list(lomo.values())))}, {l: np.mean(v, axis=0) for l, v in curves.items() if v}


for setname, s in (("all", I), ("big", I[(I.lu > 0) & (I.ll > 0)])):
    s = s.copy()
    res = {"n_ied": {l: int(s[(s.lab == l)].y.sum()) for l in IEDP},
           "n_ds": {l: int(((s.lab == l) & (s.y == 0)).sum()) for l in IEDP}}
    full = logit(s, ALL)
    ci = full.conf_int()
    res["coef"] = {c: {"or": float(np.exp(full.params[c])), "lo": float(np.exp(ci.loc[c, 0])),
                       "hi": float(np.exp(ci.loc[c, 1])), "p": float(full.pvalues[c])} for c in ALL}
    res["blocks"] = {}
    for b, cols in BLOCKS.items():
        red = logit(s, [c for c in ALL if c not in cols])
        lr = 2 * (full.llf - red.llf)
        res["blocks"][b] = {"lr": float(lr), "df": len(cols), "p": float(st.chi2.sf(lr, len(cols)))}
    # the same, mouse by mouse: does each mouse's fitted odds ratio point the same way? (no interaction, few IEDs)
    res["per_mouse_or"] = {}
    for l in IEDP:
        q = s[s.lab == l]
        try:
            X = sm.add_constant(q[["lu", "ll", "S3_z", "S1_z", "S2_z", "S4_z", "fire1s_z"]])
            f = sm.Logit(q.y, X).fit(disp=0, maxiter=200)
            res["per_mouse_or"][l] = {c: float(np.exp(f.params[c])) for c in X.columns if c != "const"}
        except Exception:                                    # noqa: BLE001
            res["per_mouse_or"][l] = None
    res["models"] = {}
    for nm, cols in MODELS.items():
        r_, cur = cv_auc(s, cols)
        res["models"][nm] = r_
        for l, c in cur.items():
            CURVES["%s|%s|%s" % (setname, nm, l)] = c
    # plain averages of the dentate's units before IEDs and before DSs
    for kind in ("IED", "DS"):
        CURVES["%s|trace|%s" % (setname, kind)] = np.array([
            np.nanmean(np.log2(np.array([TR[l]["cells_dg"][p].astype(float) for p in s[(s.lab == l) & (s.kind == kind)].pos])
                               + 0.25), axis=0) for l in IEDP])
    OUT[setname] = res
    print("== %s: IEDs %s DSs %s" % (setname, res["n_ied"], res["n_ds"]))
    for c in ALL:
        v = res["coef"][c]
        print("   %-36s OR %.2f (%.2f-%.2f) P %.3g" % (WORD[c], v["or"], v["lo"], v["hi"], v["p"]))
    print("   blocks:", {b: "LR %.1f df %d P %.3g" % (v["lr"], v["df"], v["p"]) for b, v in res["blocks"].items()})
    for nm, v in res["models"].items():
        print("   %-16s %s mean %.3f | LOMO %.3f" % (nm, " ".join("%s %.2f" % (l, a) for l, a in v["within"].items()),
                                                    v["mean"], v["mean_lomo"]))
    for l, d in res["per_mouse_or"].items():
        print("   %s" % l, {k: round(x, 2) for k, x in d.items()} if d else None)
OUT["words"] = WORD
OUT["blocks"] = BLOCKS
CURVES["t"] = T
CURVES["fpr"] = FPR
json.dump(OUT, open(os.path.join(DATA, "ki_v5.json"), "w"), indent=1)
np.savez_compressed(os.path.join(TRD, "v5_curves.npz"), **{k: np.asarray(v) for k, v in CURVES.items()})
print("written")
