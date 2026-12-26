"""IS THE EARLY FAST BUMP THE ACTIVE DENTATE? (12-23) The upper blade's fast activity (100-220 Hz) in the SAME window as
the multi-unit count, 500-300 ms before the peak.

  1  event by event, inside each mouse: r(multi-unit count, fast power), same window, by group (IED+ DS, IEDs + BTs,
     IEDs, WT DS), and the same for every 100 ms window from 2 s to 100 ms before (same-window map);
  2  fast power at 500-300 ms, IEDs + BTs (and IEDs) against IED+ DSs, mouse by mouse (d, mice up, within-mouse label
     shuffle 20,000); and the same after removing what the multi-unit count explains (residual, inside each mouse);
  3  added to current + fast (within-mouse CV, 5-fold x 10, the same folds as ki26b).

  python ki29_fast_early.py -> IED Forms/data/ki_fast_early.json, %LOCALAPPDATA%/Jarvis/ki/fast_early_curves.npz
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
rng = np.random.default_rng(29)
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
T = np.load(os.path.join(TRD, "m13_traces.npz"))["t"]
LAGS = np.round(np.arange(-2.0, -0.09, 0.1), 2)


def tsel(a, b):
    return (T >= a - 1e-9) & (T < b - 1e-9)


CNT, EXP, FAST, CELLS = {}, {}, {}, {}
for lab in IEDP + CTL:
    z = np.load(os.path.join(TRD, "%s_mua.npz" % lab))
    assert np.allclose(z["t_pk"], E[E.lab == lab].t_pk.to_numpy(float))
    rows, mid = z["rows"], int(z["mid"])
    cr = np.nan_to_num(z["cross"])
    for part, s in (("all", np.ones(len(rows), bool)), ("up", rows < mid), ("lo", rows >= mid)):
        CNT[(lab, part)] = cr[:, s].sum(axis=1)
        EXP[(lab, part)] = float(z["rate"][s].sum() * 0.025)
    FAST[lab] = np.log10(z["fast_up"] / float(z["fmed"]))
    CELLS[lab] = np.load(os.path.join(TRD, "%s_traces.npz" % lab))["cells_dg"].astype(float)
Q = pd.concat([E[E.lab == l] for l in IEDP + CTL]).reset_index(drop=True)
LABS = Q.lab.to_numpy()


def rz(v):
    v = np.asarray(v, float)
    md = np.nanmedian(v)
    mad = 1.4826 * np.nanmedian(np.abs(v - md))
    return ((v - md) / (mad if mad > 0 else np.nanstd(v))).clip(-5, 5)


def zlab(v):
    out = np.full(len(v), np.nan)
    for l in IEDP + CTL:
        m = LABS == l
        out[m] = rz(v[m])
    return np.nan_to_num(out)


def mua(part, a, b):
    m = tsel(a, b)
    return np.concatenate([np.log2((CNT[(l, part)][:, m].sum(axis=1) + 0.5) / (EXP[(l, part)] * m.sum() + 0.5))
                           for l in IEDP + CTL])


def fast(a, b):
    m = tsel(a, b)
    return np.concatenate([np.nanmean(FAST[l][:, m], axis=1) for l in IEDP + CTL])


def cells(a, b):
    m = tsel(a, b)
    return np.concatenate([np.log2(CELLS[l][:, m].mean(axis=1) + 0.25) for l in IEDP + CTL])


Q["mua_E1_z"] = zlab(mua("all", -0.5, -0.3))
Q["mua_up_E1_z"] = zlab(mua("up", -0.5, -0.3))
Q["mua_lo_E1_z"] = zlab(mua("lo", -0.5, -0.3))
Q["cells_E1_z"] = zlab(cells(-0.5, -0.3))
Q["fast_E1_z"] = zlab(fast(-0.5, -0.3))
Q["fast_fw_z"] = zlab(fast(-0.13, -0.03))
Q["mua_fw_z"] = zlab(mua("all", -0.13, -0.03))
Q["cells_fw_z"] = zlab(cells(-0.13, -0.03))
Q["S3_z"] = zlab(Q.S3.to_numpy(float))
med = Q[Q.kind == "DS"].groupby("lab")[["up_in", "lo_in"]].median()
Q["lu"] = np.log2(Q.up_in.clip(lower=0.5) / Q.lab.map(med.up_in))
Q["ll"] = np.log2(Q.lo_in.clip(lower=0.5) / Q.lab.map(med.lo_in))
Q["lu_x_ll"] = Q.lu * Q.ll
DUM = pd.get_dummies(Q.lab).astype(float).to_numpy()


def demean(v, keys):
    u, inv = np.unique(keys, return_inverse=True)
    return v - (np.bincount(inv, v) / np.bincount(inv))[inv]


def r_within(x, y, labs):
    a, b = demean(x, labs), demean(y, labs)
    return float(np.corrcoef(a, b)[0, 1])


def resid(y_, x_, labs):
    """y minus what x explains, inside each mouse."""
    out = np.zeros(len(y_))
    for l in np.unique(labs):
        m = labs == l
        A = np.column_stack([np.ones(m.sum()), x_[m]])
        out[m] = y_[m] - A @ np.linalg.lstsq(A, y_[m], rcond=None)[0]
    return out


def dval(v, y):
    a, b = v[y == 1], v[y == 0]
    return float((a.mean() - b.mean()) / np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2))


def perm_diff(v, y, labs):
    obs, null, up, per = [], np.zeros(NPERM), 0, {}
    for l in IEDP:
        g = np.where(labs == l)[0]
        vv, yy = v[g], y[g].astype(bool)
        d = vv[yy].mean() - vv[~yy].mean()
        obs.append(d)
        per[l] = float(d)
        up += int(d > 0)
        k = int(yy.sum())
        s = vv[np.argsort(rng.random((NPERM, len(g))), axis=1)]
        null += s[:, :k].mean(axis=1) - s[:, k:].mean(axis=1)
    obs = float(np.mean(obs))
    null /= len(IEDP)
    return obs, up, float((1 + np.sum(np.abs(null) >= abs(obs))) / (NPERM + 1)), per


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


GROUPS = {"ds": (Q.grp == "ied") & (Q.kind == "DS"), "tg": (Q.grp == "ied") & Q.kind.isin(["IED", "BT"]),
          "ied": (Q.grp == "ied") & (Q.kind == "IED"), "wt": (Q.grp == "ctl") & (Q.kind == "DS")}
GROUPS = {k: np.where(v.to_numpy())[0] for k, v in GROUPS.items()}
OUT, CUR = {"r_E1": {}, "r_E1_per_mouse": {}}, {"lag_t": LAGS + 0.05}
# ---- 1 same-window correlation at E1, and the same-window map
for sk in ("mua_E1_z", "mua_up_E1_z", "mua_lo_E1_z", "cells_E1_z"):
    OUT["r_E1"][sk] = {g: r_within(Q[sk].to_numpy(float)[ii], Q["fast_E1_z"].to_numpy(float)[ii], LABS[ii])
                       for g, ii in GROUPS.items()}
    print("r(%s, fast E1) same window: %s" % (sk, "  ".join("%s %.3f" % kv for kv in OUT["r_E1"][sk].items())))
for g in ("ds", "tg", "wt"):
    ii = GROUPS[g]
    OUT["r_E1_per_mouse"][g] = {l: float(np.corrcoef(Q.mua_E1_z.to_numpy(float)[ii][LABS[ii] == l],
                                                     Q.fast_E1_z.to_numpy(float)[ii][LABS[ii] == l])[0, 1])
                                for l in np.unique(LABS[ii])}
print("per mouse r(mua, fast) E1:", {g: {k: round(v, 2) for k, v in d.items()}
                                      for g, d in OUT["r_E1_per_mouse"].items()})
for key, fn in (("mua", lambda a: mua("all", a, a + 0.1)), ("muaup", lambda a: mua("up", a, a + 0.1)),
                ("cells", lambda a: cells(a, a + 0.1))):
    rr = {g: [] for g in ("ds", "tg", "wt")}
    for a in LAGS:
        sv, fv = zlab(fn(a)), zlab(fast(a, a + 0.1))
        for g in rr:
            ii = GROUPS[g]
            rr[g].append(r_within(sv[ii], fv[ii], LABS[ii]))
    for g in rr:
        CUR["same_%s_%s" % (key, g)] = np.array(rr[g])
    print("same-window map", key, "tg", np.round(CUR["same_%s_tg" % key], 2))
    print("same-window map", key, "ds", np.round(CUR["same_%s_ds" % key], 2))
# fast curves per mouse difference (for the figure)
for vk, tg in (("v2", ["IED", "BT"]), ("v1", ["IED"])):
    pm = []
    for l in IEDP:
        kk = Q.kind[LABS == l].to_numpy()
        pm.append(np.nanmean(FAST[l][np.isin(kk, tg)], axis=0) - np.nanmean(FAST[l][kk == "DS"], axis=0))
    CUR["%s_fast_permouse" % vk] = np.array(pm)
CUR["t"] = T
# ---- 2 and 3
for vk, tg in (("v2", ["IED", "BT"]), ("v1", ["IED"])):
    idx = np.where(((Q.grp == "ied") & Q.kind.isin(tg + ["DS"])).to_numpy())[0]
    y = Q.kind.isin(tg).to_numpy()[idx].astype(int)
    labs = LABS[idx]
    R = {"n": int(len(idx)), "n_target": int(y.sum()), "diff": {}}
    f1 = Q.fast_E1_z.to_numpy(float)[idx]
    m1 = Q.mua_E1_z.to_numpy(float)[idx]
    Q.loc[idx, "fast_E1_res_%s" % vk] = resid(f1, m1, labs)
    Q.loc[idx, "mua_E1_res_%s" % vk] = resid(m1, f1, labs)
    for nm, v in (("fast_E1", f1), ("fast_E1_minus_mua", resid(f1, m1, labs)), ("mua_E1", m1),
                  ("mua_E1_minus_fast", resid(m1, f1, labs)), ("fast_fw", Q.fast_fw_z.to_numpy(float)[idx]),
                  ("mua_fw", Q.mua_fw_z.to_numpy(float)[idx]),
                  ("fast_fw_minus_mua", resid(Q.fast_fw_z.to_numpy(float)[idx], Q.mua_fw_z.to_numpy(float)[idx], labs)),
                  ("fast_fw_minus_cells", resid(Q.fast_fw_z.to_numpy(float)[idx], Q.cells_fw_z.to_numpy(float)[idx],
                                                labs))):
        diff, up, p, per = perm_diff(v, y, labs)
        R["diff"][nm] = {"d": dval(v, y), "diff_z": diff, "mice_up": up, "p": p, "per_mouse": per,
                         "auc_within": float(np.mean([roc_auc_score(y[labs == l], v[labs == l]) for l in IEDP])),
                         "auc_per_mouse": {l: float(roc_auc_score(y[labs == l], v[labs == l])) for l in IEDP}}
        print(vk, "%-20s d %+.3f  up %d/5  P %.4f  AUC %.3f" % (nm, R["diff"][nm]["d"], up, p,
                                                              R["diff"][nm]["auc_within"]), flush=True)
    Q["fast_E1_res"] = 0.0
    Q.loc[idx, "fast_E1_res"] = Q.loc[idx, "fast_E1_res_%s" % vk]
    CF = ["lu", "ll", "lu_x_ll", "S3_z"]
    models = {"current + fast": CF, "current + fast + fast E1": CF + ["fast_E1_z"],
              "current + fast + fast E1 + MUA E1": CF + ["fast_E1_z", "mua_E1_z"],
              "current + fast + MUA E1": CF + ["mua_E1_z"], "current + fast E1 (no late fast)":
              ["lu", "ll", "lu_x_ll", "fast_E1_z"], "current alone": ["lu", "ll", "lu_x_ll"],
              "fast E1 alone": ["fast_E1_z"], "fast E1 + MUA E1": ["fast_E1_z", "mua_E1_z"],
              "fast 130-30 alone": ["S3_z"]}
    keys = list(models)
    au = oof(idx, y, [models[k] for k in keys])
    base = au[keys.index("current + fast")]
    R["models"] = {k: {"auc": float(au[i].mean()), "gain_vs_cf": float((au[i] - base).mean()),
                       "gain_lo": float((au[i] - base).min()), "gain_hi": float((au[i] - base).max())}
                   for i, k in enumerate(keys)}
    for k in keys:
        print(vk, "%-38s %.4f  gain %+.4f (%+.4f to %+.4f)" % (k, R["models"][k]["auc"], R["models"][k]["gain_vs_cf"],
                                                             R["models"][k]["gain_lo"], R["models"][k]["gain_hi"]),
              flush=True)
    R["r_fastE1_fastfw_ds"] = r_within(Q.fast_E1_z.to_numpy(float)[GROUPS["ds"]],
                                       Q.fast_fw_z.to_numpy(float)[GROUPS["ds"]], LABS[GROUPS["ds"]])
    R["r_fastE1_fastfw_tg"] = r_within(Q.fast_E1_z.to_numpy(float)[idx][y == 1],
                                       Q.fast_fw_z.to_numpy(float)[idx][y == 1], labs[y == 1])
    for g, ii in (("ds", GROUPS["ds"]), ("tg", idx[y == 1]), ("wt", GROUPS["wt"])):
        R["r_fw_mua_%s" % g] = r_within(Q.mua_fw_z.to_numpy(float)[ii], Q.fast_fw_z.to_numpy(float)[ii], LABS[ii])
        R["r_fw_cells_%s" % g] = r_within(Q.cells_fw_z.to_numpy(float)[ii], Q.fast_fw_z.to_numpy(float)[ii], LABS[ii])
    print(vk, "r 130-30 same window mua/cells:", {k: round(v, 3) for k, v in R.items() if k.startswith("r_fw")})
    print(vk, "r(fast E1, fast 130-30): DS %.3f, target %.3f" % (R["r_fastE1_fastfw_ds"], R["r_fastE1_fastfw_tg"]))
    OUT[vk] = R
json.dump(OUT, open(os.path.join(DATA, "ki_fast_early.json"), "w"), indent=1)
np.savez_compressed(os.path.join(TRD, "fast_early_curves.npz"), **CUR)
print("done")
