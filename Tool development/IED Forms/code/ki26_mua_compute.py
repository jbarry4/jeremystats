"""THE ACTIVE DENTATE, MEASURED BETTER (12-22): multi-unit activity (ki25) as the per-event state, and whether the state
300-500 ms before leads to the upper blade's fast activity 130-30 ms before.

  python ki26_mua_compute.py -> IED Forms/data/ki_mua.json, %LOCALAPPDATA%/Jarvis/ki/mua_curves.npz

Measures per event (25 ms bins, -3 .. +0.5 s):
  mua     threshold crossings summed over the dentate contacts, log2 against the contacts' session rate (+0.5 / bin)
  mua_up / mua_lo   the same, upper-blade contacts (rows < mid) / lower-blade contacts (rows >= mid)
  muap    300-3,000 Hz power, mean over the dentate contacts of log10(power / the contact's session median)
  cells   the sorted dentate units (cells_dg of ki1), log2(rate / session rate + 0.25)
  fast    upper sink row 100-220 Hz power, log10 against the recording's median (the S3 signal on a time grid)
Epochs, fixed before looking: E1 = 500-300 ms before the peak (the user's epoch); late = 800-300 ms; base = 2-1 s.
PART 1, the better state estimate (IED+ mice, IEDs + BTs and IEDs alone against IED+ DSs):
  per-mouse difference curves; d (within-mouse z) per epoch, mice up, within-mouse label shuffle P (20,000, mean of
  the mice's differences); AUC inside each mouse; split-half reliability (odd vs even contacts; odd vs even units);
  added to current + fast and in place of the fast activity (within-mouse CV, a constant per mouse, 5-fold x 10,
  the same folds for every model).
PART 2, the lead: inside each IED+ mouse, the fast activity (130-30 ms) regressed on the state at E1 (within-mouse z,
  a constant per mouse), separately before DSs and before IEDs + BTs; the difference of slopes by shuffling labels
  inside each mouse (5,000). The same for WT DSs. A lag map: the correlation of the fast activity with the state in
  every 100 ms window from 2 s to 100 ms before, by group. Controls: the state at 2-1 s; the MUA inside 130-30 ms.
Exploratory: nothing corrected.
"""
import json
import os
import warnings

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
REPS, NPERM = 10, 20000
rng = np.random.default_rng(26)
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
E = E.assign(pos=E.groupby("lab").cumcount().to_numpy())
T = np.load(os.path.join(TRD, "m13_traces.npz"))["t"]

TRC = {}
for lab in IEDP + CTL:
    z = np.load(os.path.join(TRD, "%s_mua.npz" % lab))
    q = E[E.lab == lab]
    assert np.allclose(z["t_pk"], q.t_pk.to_numpy(float))
    rows, mid = z["rows"], int(z["mid"])
    exp_ = z["rate"][None, :, None] * 0.025
    cr = z["cross"]

    def lg(sel):
        return np.log2((np.nansum(cr[:, sel], axis=1) + 0.5) / (exp_[:, sel].sum(axis=1) + 0.5))
    TRC[lab] = {"mua": lg(np.ones(len(rows), bool)), "mua_up": lg(rows < mid), "mua_lo": lg(rows >= mid),
                "mua_odd": lg(np.arange(len(rows)) % 2 == 1), "mua_even": lg(np.arange(len(rows)) % 2 == 0),
                "muap": np.nanmean(np.log10(z["power"] / z["pmed"][None, :, None]), axis=1),
                "fast": np.log10(z["fast_up"] / float(z["fmed"])),
                "cells": np.log2(np.load(os.path.join(TRD, "%s_traces.npz" % lab))["cells_dg"].astype(float) + 0.25)}
MEAS = ["mua", "mua_up", "mua_lo", "muap", "cells"]
TRACE = {m: np.concatenate([TRC[l][m] for l in IEDP + CTL]) for m in MEAS + ["fast", "mua_odd", "mua_even"]}
Q = pd.concat([E[E.lab == l] for l in IEDP + CTL]).reset_index(drop=True)
LABS = Q.lab.to_numpy()


def wmean(x, a, b):
    return np.nanmean(x[:, (T >= a - 1e-9) & (T < b - 1e-9)], axis=1)


EPOCH = {"E1": (-0.5, -0.3), "late": (-0.8, -0.3), "base": (-2.0, -1.0), "fastwin": (-0.13, -0.03)}
for m in MEAS + ["mua_odd", "mua_even"]:
    for ek, (a, b) in EPOCH.items():
        Q["%s_%s" % (m, ek)] = wmean(TRACE[m], a, b)
Q["fast_fw"] = wmean(TRACE["fast"], -0.13, -0.03)


def rz(v):
    v = np.asarray(v, float)
    md = np.nanmedian(v)
    mad = 1.4826 * np.nanmedian(np.abs(v - md))
    return ((v - md) / (mad if mad > 0 else np.nanstd(v))).clip(-5, 5)


def zin(col, labs_):
    v = Q[col].to_numpy(float)
    out = np.full(len(v), np.nan)
    for l in labs_:
        m = LABS == l
        out[m] = rz(v[m])
    return out


ZC = [c for c in Q.columns if any(c.startswith(m + "_") for m in MEAS + ["mua_odd", "mua_even"])] + ["fast_fw", "S3"]
for c in ZC:
    Q[c + "_z"] = np.nan_to_num(zin(c, IEDP + CTL))
med = Q[Q.kind == "DS"].groupby("lab")[["up_in", "lo_in"]].median()
Q["lu"] = np.log2(Q.up_in.clip(lower=0.5) / Q.lab.map(med.up_in))
Q["ll"] = np.log2(Q.lo_in.clip(lower=0.5) / Q.lab.map(med.lo_in))
Q["lu_x_ll"] = Q.lu * Q.ll
D = pd.get_dummies(Q.lab).astype(float).to_numpy()


def dval(v, y):
    a, b = v[y == 1], v[y == 0]
    return float((a.mean() - b.mean()) / np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2))


def perm_test(v, y, labs):
    groups = [np.where(labs == l)[0] for l in IEDP]

    def stat(yy):
        return np.mean([v[g][yy[g]].mean() - v[g][~yy[g]].mean() for g in groups])
    yb = y.astype(bool)
    obs = stat(yb)
    up = int(sum(v[g][yb[g]].mean() > v[g][~yb[g]].mean() for g in groups))
    null = np.empty(NPERM)
    yy = yb.copy()
    for i in range(NPERM):
        for g in groups:
            yy[g] = rng.permutation(yb[g])
        null[i] = stat(yy)
    return float(obs), up, float((1 + np.sum(np.abs(null) >= abs(obs))) / (NPERM + 1))


def oof(idx, y, cols_list):
    labs = LABS[idx]
    strat = np.array(["%s_%d" % (a, b) for a, b in zip(labs, y)])
    aucs = {k: [] for k in range(len(cols_list))}
    for r in range(REPS):
        pr = {k: np.zeros(len(idx)) for k in range(len(cols_list))}
        for tr, te in StratifiedKFold(5, shuffle=True, random_state=r).split(idx, strat):
            for k, cols in enumerate(cols_list):
                X = np.column_stack([D[idx]] + ([Q[cols].to_numpy(float)[idx]] if cols else []))
                m = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=3000)).fit(X[tr], y[tr])
                pr[k][te] = m.decision_function(X[te])
        for k in pr:
            aucs[k].append(np.mean([roc_auc_score(y[labs == l], pr[k][labs == l]) for l in IEDP]))
    return {k: np.array(v) for k, v in aucs.items()}


OUT, CUR = {"n_contacts": {}, "rates": {}}, {"t": T}
for lab in IEDP + CTL:
    z = np.load(os.path.join(TRD, "%s_mua.npz" % lab))
    OUT["n_contacts"][lab] = int(len(z["rows"]))
    OUT["rates"][lab] = float(np.mean(z["rate"]))
CF = ["lu", "ll", "lu_x_ll", "S3_z"]
CUR_ = ["lu", "ll", "lu_x_ll"]
for vk, tg in (("v2", ["IED", "BT"]), ("v1", ["IED"])):
    sel = (Q.grp == "ied") & Q.kind.isin(tg + ["DS"])
    idx = np.where(sel.to_numpy())[0]
    y = Q.kind.isin(tg).to_numpy()[idx].astype(int)
    labs = LABS[idx]
    R = {"n": int(len(idx)), "n_target": int(y.sum())}
    # ---- curves: pooled (IED+ DS, target, WT DS) and per-mouse difference
    wt = np.where(((Q.grp == "ctl") & (Q.kind == "DS")).to_numpy())[0]
    for m in MEAS + ["fast"]:
        X = TRACE[m]
        CUR["%s_%s_tg" % (vk, m)] = np.nanmean(X[idx][y == 1], axis=0)
        CUR["%s_%s_ds" % (vk, m)] = np.nanmean(X[idx][y == 0], axis=0)
        CUR["%s_%s_tg_se" % (vk, m)] = np.nanstd(X[idx][y == 1], axis=0) / np.sqrt((y == 1).sum())
        CUR["%s_%s_ds_se" % (vk, m)] = np.nanstd(X[idx][y == 0], axis=0) / np.sqrt((y == 0).sum())
        CUR["%s_%s_wt" % (vk, m)] = np.nanmean(X[wt], axis=0)
        CUR["%s_%s_wt_se" % (vk, m)] = np.nanstd(X[wt], axis=0) / np.sqrt(len(wt))
        pm = []
        for l in IEDP:
            ml = labs == l
            pm.append(np.nanmean(X[idx][ml & (y == 1)], axis=0) - np.nanmean(X[idx][ml & (y == 0)], axis=0))
        CUR["%s_%s_permouse" % (vk, m)] = np.array(pm)
    # ---- per-epoch effect sizes
    R["epochs"] = {}
    for m in MEAS:
        for ek in ("E1", "late", "base"):
            c = "%s_%s_z" % (m, ek)
            v = Q[c].to_numpy(float)[idx]
            diff, up, p = perm_test(v, y, labs)
            R["epochs"]["%s_%s" % (m, ek)] = {
                "d": dval(v, y), "diff_z": diff, "mice_up": up, "p": p,
                "auc_within": float(np.mean([roc_auc_score(y[labs == l], v[labs == l]) for l in IEDP])),
                "auc_per_mouse": {l: float(roc_auc_score(y[labs == l], v[labs == l])) for l in IEDP}}
        print(vk, m, "E1 d %+.3f up %d P %.4f | late d %+.3f" % (
            R["epochs"][m + "_E1"]["d"], R["epochs"][m + "_E1"]["mice_up"], R["epochs"][m + "_E1"]["p"],
            R["epochs"][m + "_late"]["d"]), flush=True)
    # ---- reliability (split halves, within mouse, Spearman-Brown) of the E1 estimate
    rel = {}
    for l in IEDP:
        ml = labs == l
        a_, b_ = Q["mua_odd_E1"].to_numpy(float)[idx][ml], Q["mua_even_E1"].to_numpy(float)[idx][ml]
        r_ = np.corrcoef(a_, b_)[0, 1]
        rel[l] = float(2 * r_ / (1 + r_))
    R["reliability_mua_E1"] = rel
    # ---- models
    models = {"current + fast": CF, "current + fast + MUA E1": CF + ["mua_E1_z"],
              "current + fast + MUA late": CF + ["mua_late_z"],
              "current + fast + cells E1": CF + ["cells_E1_z"],
              "current + fast + MUA E1 + MUA power E1": CF + ["mua_E1_z", "muap_E1_z"],
              "current + MUA E1 (no fast)": CUR_ + ["mua_E1_z"], "current alone": CUR_,
              "MUA E1 alone": ["mua_E1_z"], "cells E1 alone": ["cells_E1_z"], "fast alone": ["S3_z"]}
    keys = list(models)
    au = oof(idx, y, [models[k] for k in keys])
    base = au[keys.index("current + fast")]
    R["models"] = {k: {"auc": float(au[i].mean()), "gain_vs_cf": float((au[i] - base).mean()),
                       "gain_lo": float((au[i] - base).min()), "gain_hi": float((au[i] - base).max())}
                   for i, k in enumerate(keys)}
    for k in keys:
        print(vk, "%-40s %.4f  gain %+.4f" % (k, R["models"][k]["auc"], R["models"][k]["gain_vs_cf"]), flush=True)
    # ---- PART 2: the lead. fast (130-30 ms) on state at E1, by group, a constant per mouse
    def slopes(state_col, idx_, grp_):
        out = {}
        fz = Q["fast_fw_z"].to_numpy(float)[idx_]
        sz = Q[state_col].to_numpy(float)[idx_]
        lb = LABS[idx_]
        for g in np.unique(grp_):
            m = grp_ == g
            Xd = np.column_stack([pd.get_dummies(lb[m]).astype(float).to_numpy(), sz[m]])
            beta = np.linalg.lstsq(Xd, fz[m], rcond=None)[0][-1]
            fr = fz[m] - np.array([fz[m][lb[m] == l].mean() for l in lb[m]])
            sr = sz[m] - np.array([sz[m][lb[m] == l].mean() for l in lb[m]])
            out[int(g)] = (float(beta), float(np.corrcoef(fr, sr)[0, 1]))
        return out

    R["lead"] = {}
    for sc in ("mua_E1_z", "cells_E1_z", "muap_E1_z", "mua_base_z", "mua_fastwin_z", "muap_fastwin_z"):
        s_ = slopes(sc, idx, y)
        diff_obs = s_[1][0] - s_[0][0]
        null = []
        yy = y.copy()
        for _ in range(5000):
            for l in IEDP:
                g = np.where(labs == l)[0]
                yy[g] = rng.permutation(y[g])
            s2 = slopes(sc, idx, yy)
            null.append(s2[1][0] - s2[0][0])
        p = float((1 + np.sum(np.abs(null) >= abs(diff_obs))) / 5001)
        wt_s = slopes(sc, wt, np.zeros(len(wt), int))[0]
        R["lead"][sc] = {"ds_slope": s_[0][0], "ds_r": s_[0][1], "tg_slope": s_[1][0], "tg_r": s_[1][1],
                         "diff": diff_obs, "p_diff": p, "wt_slope": wt_s[0], "wt_r": wt_s[1]}
        print(vk, "lead", sc, "DS r %.3f, target r %.3f, WT r %.3f, slope diff %+.3f P %.4f" % (
            s_[0][1], s_[1][1], wt_s[1], diff_obs, p), flush=True)
    # ---- lag map: corr(fast 130-30, state in 100 ms windows), within mouse, by group
    lag_t = np.round(np.arange(-2.0, -0.09, 0.1), 2)
    fz_all = Q["fast_fw_z"].to_numpy(float)
    for m in ("mua", "cells", "muap"):
        rr = {"ds": [], "tg": [], "wt": []}
        for a in lag_t:
            s = np.nan_to_num(np.array([0.0] * len(Q)))
            v = wmean(TRACE[m], a, a + 0.1)
            for l in IEDP + CTL:
                ml = LABS == l
                s[ml] = rz(v[ml])
            for gname, ii in (("ds", idx[y == 0]), ("tg", idx[y == 1]), ("wt", wt)):
                fr = fz_all[ii] - np.array([fz_all[ii][LABS[ii] == l].mean() for l in LABS[ii]])
                sr = s[ii] - np.array([s[ii][LABS[ii] == l].mean() for l in LABS[ii]])
                rr[gname].append(float(np.corrcoef(fr, sr)[0, 1]))
        for g in rr:
            CUR["%s_lag_%s_%s" % (vk, m, g)] = np.array(rr[g])
    CUR["lag_t"] = lag_t + 0.05
    OUT[vk] = R

json.dump(OUT, open(os.path.join(DATA, "ki_mua.json"), "w"), indent=1)
np.savez_compressed(os.path.join(TRD, "mua_curves.npz"), **CUR)
print("done")
