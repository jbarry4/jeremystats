"""THE ACTIVE DENTATE, MEASURED BETTER, second pass (12-22): the multi-unit count summed over the epoch before the log.

Why a second pass. ki26 took the log of each 25 ms bin and then averaged over the epoch. The crossings come in bursts
(in m13, 36% of 25 ms bins hold no crossing on any dentate contact, the top 1% hold 250 or more), so a mean of logs
mostly counts empty bins. Here each epoch's crossings are summed first, then compared with what the contacts' session
rates would give: log2((count + 0.5) / (expected + 0.5)). Everything else as ki26 (same events, epochs, models, folds),
with fast label shuffles (vectorized, 20,000 for the differences, 5,000 for the slopes).

  python ki26b_mua_sum.py -> IED Forms/data/ki_mua_sum.json, %LOCALAPPDATA%/Jarvis/ki/mua_sum_curves.npz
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
REPS, NPERM, NPERM_S = 10, 20000, 5000
rng = np.random.default_rng(261)
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
T = np.load(os.path.join(TRD, "m13_traces.npz"))["t"]
EPOCH = {"E1": (-0.5, -0.3), "late": (-0.8, -0.3), "base": (-2.0, -1.0), "fastwin": (-0.13, -0.03)}
LAGS = np.round(np.arange(-2.0, -0.09, 0.1), 2)


def tsel(a, b):
    return (T >= a - 1e-9) & (T < b - 1e-9)


# ---------------------------------------------------------------- per-event counts, per lab
COUNT, EXPB, RATIO, FAST, CELLS, MUAP = {}, {}, {}, {}, {}, {}
for lab in IEDP + CTL:
    z = np.load(os.path.join(TRD, "%s_mua.npz" % lab))
    q = E[E.lab == lab]
    assert np.allclose(z["t_pk"], q.t_pk.to_numpy(float))
    rows, mid = z["rows"], int(z["mid"])
    cr = np.nan_to_num(z["cross"])
    for part, sel in (("all", np.ones(len(rows), bool)), ("up", rows < mid), ("lo", rows >= mid)):
        COUNT[(lab, part)] = cr[:, sel].sum(axis=1)                       # (ev, t) crossings per 25 ms bin
        EXPB[(lab, part)] = float(z["rate"][sel].sum() * 0.025)            # expected per 25 ms bin
    RATIO[lab] = COUNT[(lab, "all")] / EXPB[(lab, "all")]
    FAST[lab] = np.log10(z["fast_up"] / float(z["fmed"]))
    MUAP[lab] = np.nanmean(np.log10(z["power"] / z["pmed"][None, :, None]), axis=1)
    CELLS[lab] = np.load(os.path.join(TRD, "%s_traces.npz" % lab))["cells_dg"].astype(float)

Q = pd.concat([E[E.lab == l] for l in IEDP + CTL]).reset_index(drop=True)
LABS = Q.lab.to_numpy()


def epoch_count(part, a, b):
    out = []
    for l in IEDP + CTL:
        m = tsel(a, b)
        out.append(np.log2((COUNT[(l, part)][:, m].sum(axis=1) + 0.5) / (EXPB[(l, part)] * m.sum() + 0.5)))
    return np.concatenate(out)


def epoch_mean(D, a, b, log=False):
    m = tsel(a, b)
    return np.concatenate([(np.log2(D[l][:, m].mean(axis=1) + 0.25) if log else np.nanmean(D[l][:, m], axis=1))
                           for l in IEDP + CTL])


for ek, (a, b) in EPOCH.items():
    for part in ("all", "up", "lo"):
        Q["mua%s_%s" % ("" if part == "all" else "_" + part, ek)] = epoch_count(part, a, b)
    Q["cells_%s" % ek] = epoch_mean(CELLS, a, b, log=True)
    Q["muap_%s" % ek] = epoch_mean(MUAP, a, b)
Q["fast_fw"] = epoch_mean(FAST, -0.13, -0.03)


def rz(v):
    v = np.asarray(v, float)
    md = np.nanmedian(v)
    mad = 1.4826 * np.nanmedian(np.abs(v - md))
    return ((v - md) / (mad if mad > 0 else np.nanstd(v))).clip(-5, 5)


ZC = [c for c in Q.columns if c.split("_")[0] in ("mua", "cells", "muap") or c in ("fast_fw", "S3")]
for c in ZC:
    out = np.full(len(Q), np.nan)
    for l in IEDP + CTL:
        m = LABS == l
        out[m] = rz(Q[c].to_numpy(float)[m])
    Q[c + "_z"] = np.nan_to_num(out)
med = Q[Q.kind == "DS"].groupby("lab")[["up_in", "lo_in"]].median()
Q["lu"] = np.log2(Q.up_in.clip(lower=0.5) / Q.lab.map(med.up_in))
Q["ll"] = np.log2(Q.lo_in.clip(lower=0.5) / Q.lab.map(med.lo_in))
Q["lu_x_ll"] = Q.lu * Q.ll
DUM = pd.get_dummies(Q.lab).astype(float).to_numpy()
CF = ["lu", "ll", "lu_x_ll", "S3_z"]
CUR_ = ["lu", "ll", "lu_x_ll"]


def dval(v, y):
    a, b = v[y == 1], v[y == 0]
    return float((a.mean() - b.mean()) / np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2))


def perm_diff(v, y, labs):
    """mean over mice of (target - DS); within-mouse label shuffle, vectorized."""
    obs, null, up = [], np.zeros(NPERM), 0
    for l in IEDP:
        g = np.where(labs == l)[0]
        vv, yy = v[g], y[g].astype(bool)
        d = vv[yy].mean() - vv[~yy].mean()
        obs.append(d)
        up += int(d > 0)
        k = int(yy.sum())
        perm = np.argsort(rng.random((NPERM, len(g))), axis=1)
        s = vv[perm]
        null += s[:, :k].mean(axis=1) - s[:, k:].mean(axis=1)
    obs = float(np.mean(obs))
    null /= len(IEDP)
    return obs, up, float((1 + np.sum(np.abs(null) >= abs(obs))) / (NPERM + 1))


def oof(idx, y, cols_list):
    labs = LABS[idx]
    strat = np.array(["%s_%d" % (a, b) for a, b in zip(labs, y)])
    aucs = {k: [] for k in range(len(cols_list))}
    for r in range(REPS):
        pr = {k: np.zeros(len(idx)) for k in range(len(cols_list))}
        for tr, te in StratifiedKFold(5, shuffle=True, random_state=r).split(idx, strat):
            for k, cols in enumerate(cols_list):
                X = np.column_stack([DUM[idx]] + ([Q[cols].to_numpy(float)[idx]] if cols else []))
                m = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=3000)).fit(X[tr], y[tr])
                pr[k][te] = m.decision_function(X[te])
        for k in pr:
            aucs[k].append(np.mean([roc_auc_score(y[labs == l], pr[k][labs == l]) for l in IEDP]))
    return {k: np.array(v) for k, v in aucs.items()}


def demean(v, keys):
    u, inv = np.unique(keys, return_inverse=True)
    return v - (np.bincount(inv, v) / np.bincount(inv))[inv]


def slope_r(fz, sz, labs):
    fr, sr = demean(fz, labs), demean(sz, labs)
    return float((fr * sr).sum() / (sr * sr).sum()), float(np.corrcoef(fr, sr)[0, 1])


OUT, CUR = {}, {"t": T, "lag_t": LAGS + 0.05}
fz_all = Q["fast_fw_z"].to_numpy(float)
wt = np.where(((Q.grp == "ctl") & (Q.kind == "DS")).to_numpy())[0]
for vk, tg in (("v2", ["IED", "BT"]), ("v1", ["IED"])):
    idx = np.where(((Q.grp == "ied") & Q.kind.isin(tg + ["DS"])).to_numpy())[0]
    y = Q.kind.isin(tg).to_numpy()[idx].astype(int)
    labs = LABS[idx]
    R = {"n": int(len(idx)), "n_target": int(y.sum()), "epochs": {}}
    # ---- curves: crossings against the session rate (mean count / expected, then log2), per group
    for part in ("all", "up", "lo"):
        def ratio_of(lab_list, ev_sel):
            return np.concatenate([COUNT[(l, part)][ev_sel(l)] / EXPB[(l, part)] for l in lab_list])
        tgt = np.concatenate([COUNT[(l, part)][(Q.kind[LABS == l].isin(tg)).to_numpy()] / EXPB[(l, part)]
                              for l in IEDP])
        dss = np.concatenate([COUNT[(l, part)][(Q.kind[LABS == l] == "DS").to_numpy()] / EXPB[(l, part)]
                              for l in IEDP])
        wts = np.concatenate([COUNT[(l, part)] / EXPB[(l, part)] for l in CTL])
        for g, X in (("tg", tgt), ("ds", dss), ("wt", wts)):
            mu = X.mean(axis=0)
            se = X.std(axis=0) / np.sqrt(len(X))
            CUR["%s_cnt%s_%s" % (vk, part, g)] = np.log2(mu)
            CUR["%s_cnt%s_%s_lo" % (vk, part, g)] = np.log2(np.clip(mu - se, 1e-3, None))
            CUR["%s_cnt%s_%s_hi" % (vk, part, g)] = np.log2(mu + se)
        pm = []
        for l in IEDP:
            kk = Q.kind[LABS == l].to_numpy()
            Xl = COUNT[(l, part)] / EXPB[(l, part)]
            pm.append(np.log2(Xl[np.isin(kk, tg)].mean(axis=0)) - np.log2(Xl[kk == "DS"].mean(axis=0)))
        CUR["%s_cnt%s_permouse" % (vk, part)] = np.array(pm)
    # ---- per-epoch effect sizes
    for m in ("mua", "mua_up", "mua_lo", "muap", "cells"):
        for ek in ("E1", "late", "base", "fastwin"):
            v = Q["%s_%s_z" % (m, ek)].to_numpy(float)[idx]
            diff, up, p = perm_diff(v, y, labs)
            R["epochs"]["%s_%s" % (m, ek)] = {
                "d": dval(v, y), "diff_z": diff, "mice_up": up, "p": p,
                "auc_within": float(np.mean([roc_auc_score(y[labs == l], v[labs == l]) for l in IEDP])),
                "auc_per_mouse": {l: float(roc_auc_score(y[labs == l], v[labs == l])) for l in IEDP}}
        e1 = R["epochs"][m + "_E1"]
        print(vk, "%-7s E1 d %+.3f up %d P %.4f AUC %.3f | late d %+.3f | base d %+.3f up %d P %.4f" % (
            m, e1["d"], e1["mice_up"], e1["p"], e1["auc_within"], R["epochs"][m + "_late"]["d"],
            R["epochs"][m + "_base"]["d"], R["epochs"][m + "_base"]["mice_up"], R["epochs"][m + "_base"]["p"]),
            flush=True)
    # ---- how well the E1 count tracks the sorted units, event by event, within mouse
    R["mua_vs_cells_E1_r"] = {l: float(np.corrcoef(Q["mua_E1"].to_numpy(float)[idx][labs == l],
                                                   Q["cells_E1"].to_numpy(float)[idx][labs == l])[0, 1])
                              for l in IEDP}
    # ---- models
    models = {"current + fast": CF, "current + fast + MUA E1": CF + ["mua_E1_z"],
              "current + fast + MUA late": CF + ["mua_late_z"],
              "current + fast + MUA E1 upper + lower": CF + ["mua_up_E1_z", "mua_lo_E1_z"],
              "current + fast + cells E1": CF + ["cells_E1_z"],
              "current + MUA E1 (no fast)": CUR_ + ["mua_E1_z"], "current alone": CUR_,
              "MUA E1 alone": ["mua_E1_z"], "MUA 2-1 s alone": ["mua_base_z"], "fast alone": ["S3_z"]}
    keys = list(models)
    au = oof(idx, y, [models[k] for k in keys])
    base = au[keys.index("current + fast")]
    R["models"] = {k: {"auc": float(au[i].mean()), "gain_vs_cf": float((au[i] - base).mean()),
                       "gain_lo": float((au[i] - base).min()), "gain_hi": float((au[i] - base).max())}
                   for i, k in enumerate(keys)}
    for k in keys:
        print(vk, "%-40s %.4f  gain %+.4f" % (k, R["models"][k]["auc"], R["models"][k]["gain_vs_cf"]), flush=True)
    # ---- the lead: fast (130-30 ms) on the state, by group, a constant per mouse
    R["lead"] = {}
    fz = fz_all[idx]
    for sc in ("mua_E1_z", "mua_up_E1_z", "cells_E1_z", "muap_E1_z", "mua_base_z", "mua_fastwin_z"):
        sz = Q[sc].to_numpy(float)[idx]
        s0, s1 = slope_r(fz[y == 0], sz[y == 0], labs[y == 0]), slope_r(fz[y == 1], sz[y == 1], labs[y == 1])
        obs = s1[0] - s0[0]
        null = np.empty(NPERM_S)
        yy = y.copy()
        groups = [np.where(labs == l)[0] for l in IEDP]
        for i in range(NPERM_S):
            for g in groups:
                yy[g] = rng.permutation(y[g])
            null[i] = slope_r(fz[yy == 1], sz[yy == 1], labs[yy == 1])[0] - slope_r(fz[yy == 0], sz[yy == 0],
                                                                                     labs[yy == 0])[0]
        p = float((1 + np.sum(np.abs(null) >= abs(obs))) / (NPERM_S + 1))
        sw = slope_r(fz_all[wt], Q[sc].to_numpy(float)[wt], LABS[wt])
        R["lead"][sc] = {"ds_slope": s0[0], "ds_r": s0[1], "tg_slope": s1[0], "tg_r": s1[1], "diff": obs,
                         "p_diff": p, "wt_slope": sw[0], "wt_r": sw[1]}
        print(vk, "lead %-14s DS r %.3f, target r %.3f, WT r %.3f, slope diff %+.3f P %.4f" % (
            sc, s0[1], s1[1], sw[1], obs, p), flush=True)
    # ---- lag map: r(fast 130-30 ms, summed MUA in each 100 ms window), within mouse, by group
    for part in ("all", "up"):
        rr = {"ds": [], "tg": [], "wt": []}
        for a in LAGS:
            s = epoch_count(part, a, a + 0.1)
            for l in IEDP + CTL:
                ml = LABS == l
                s[ml] = rz(s[ml])
            for g, ii in (("ds", idx[y == 0]), ("tg", idx[y == 1]), ("wt", wt)):
                rr[g].append(slope_r(fz_all[ii], s[ii], LABS[ii])[1])
        for g in rr:
            CUR["%s_lag_mua%s_%s" % (vk, part, g)] = np.array(rr[g])
    rr = {"ds": [], "tg": [], "wt": []}
    for a in LAGS:
        s = epoch_mean(CELLS, a, a + 0.1, log=True)
        for l in IEDP + CTL:
            ml = LABS == l
            s[ml] = rz(s[ml])
        for g, ii in (("ds", idx[y == 0]), ("tg", idx[y == 1]), ("wt", wt)):
            rr[g].append(slope_r(fz_all[ii], s[ii], LABS[ii])[1])
    for g in rr:
        CUR["%s_lag_cells_%s" % (vk, g)] = np.array(rr[g])
    print(vk, "lag mua tg", np.round(CUR["%s_lag_muaall_tg" % vk], 2), flush=True)
    print(vk, "lag mua ds", np.round(CUR["%s_lag_muaall_ds" % vk], 2), flush=True)
    OUT[vk] = R

# ---- fast curves by group (for the figure)
for vk, tg in (("v2", ["IED", "BT"]), ("v1", ["IED"])):
    for g, X in (("tg", np.concatenate([FAST[l][Q.kind[LABS == l].isin(tg).to_numpy()] for l in IEDP])),
                 ("ds", np.concatenate([FAST[l][(Q.kind[LABS == l] == "DS").to_numpy()] for l in IEDP])),
                 ("wt", np.concatenate([FAST[l] for l in CTL]))):
        CUR["%s_fast_%s" % (vk, g)] = np.nanmean(X, axis=0)
        CUR["%s_fast_%s_se" % (vk, g)] = np.nanstd(X, axis=0) / np.sqrt(len(X))
# burstiness, for the methods note
OUT["zero_bins"] = {l: float((COUNT[(l, "all")][:, tsel(-2, -0.3)] == 0).mean()) for l in IEDP + CTL}
json.dump(OUT, open(os.path.join(DATA, "ki_mua_sum.json"), "w"), indent=1)
np.savez_compressed(os.path.join(TRD, "mua_sum_curves.npz"), **CUR)
print("done")
