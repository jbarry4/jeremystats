"""WHY THE CELLS' TIMING ADDS NOTHING TO CURRENT + FAST (12-22).

  python ki22_why_cells_compute.py -> IED Forms/data/ki_why.json, %LOCALAPPDATA%/Jarvis/ki/why_curves.npz

The pooled time course (IED_Firing_Before_Pooled p4) shows the dentate firing more before IEDs + BTs than before IED+
DSs from 0.9 to 0.3 s before; yet in every model the firing adds nothing to current + fast (v5 p4d; IED_Firing_ROC;
IED_Firing_Units). Three questions, IED+ mice only, IEDs + BTs (v2, main) and IEDs alone (v1) against IED+ DSs:

1. SIZE. How much could a predictor of the firing's size add, even if it were fully independent of current + fast?
   Two Gaussian predictors with separations d1 (current + fast) and d2 (firing) and correlation rho give the best
   combined AUC = Phi(D / sqrt 2), D^2 = [d1 d2] S^-1 [d1 d2]', S = [[1, rho], [rho, 1]]. d's are measured within
   mouse (each measure as within-mouse z; d = target mean - DS mean, pooled over mice).
2. TIMING. Window by window (200 ms windows every 100 ms, 3 s to 0.3 s before): the firing's own d, its d after
   removing what current + fast predict (residual inside each mouse, fit over the mouse's DSs), and the AUC gained by
   adding that window to current + fast (within mouse: a constant per mouse; 5-fold x 10; the same folds for both
   models, so the gain is paired). Plus the whole curve (every window, penalized) added to current + fast.
3. OVERLAP. The time course again, with the DSs matched to each IED or BT on the current + fast score (3 nearest DSs
   of the same mouse): does the firing gap survive when current + fast are held fixed?
Exploratory: nothing corrected.
"""
import json
import os
import warnings

import numpy as np
import pandas as pd
from scipy import stats as st
from sklearn.linear_model import LogisticRegression, LogisticRegressionCV
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
REPS, NBOOT, NPERM = 10, 2000, 2000
rng = np.random.default_rng(22)

E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
E = E.assign(pos=E.groupby("lab").cumcount().to_numpy())
TR = {lab: np.load(os.path.join(TRD, "%s_traces.npz" % lab))["cells_dg"].astype(float) for lab in IEDP}
T = np.load(os.path.join(TRD, "m13_traces.npz"))["t"]
Q = E[(E.grp == "ied") & E.kind.isin(["IED", "BT", "DS"])].copy().reset_index(drop=True)
L = np.array([np.log2(TR[l][p] + 0.25) for l, p in zip(Q.lab, Q.pos)])
K8 = np.ones(8) / 8.0
LS = np.array([np.convolve(r, K8, mode="same") for r in L])          # 200 ms smoothing, as the figure
med = Q[Q.kind == "DS"].groupby("lab")[["up_in", "lo_in"]].median()
Q["lu"] = np.log2(Q.up_in.clip(lower=0.5) / Q.lab.map(med.up_in))
Q["ll"] = np.log2(Q.lo_in.clip(lower=0.5) / Q.lab.map(med.lo_in))
Q["lu_x_ll"] = Q.lu * Q.ll
Q["S3"] = Q.S3.fillna(Q.groupby("lab").S3.transform("median"))
LABS = Q.lab.to_numpy()


def rz(v):
    v = np.asarray(v, float)
    md = np.nanmedian(v)
    mad = 1.4826 * np.nanmedian(np.abs(v - md))
    return ((v - md) / (mad if mad > 0 else np.nanstd(v))).clip(-5, 5)


def zin(v):
    out = np.zeros(len(v))
    for l in IEDP:
        m = LABS == l
        out[m] = rz(v[m])
    return out


def wmean(a, b):
    return L[:, (T >= a - 1e-9) & (T < b - 1e-9)].mean(axis=1)


Q["S3_z"] = zin(Q.S3.to_numpy())
CF = ["lu", "ll", "lu_x_ll", "S3_z"]
WSTART = np.round(np.arange(-3.0, -0.49, 0.1), 2)                    # windows [s, s + 0.2), last ends at -0.3
for s in WSTART:
    Q["w%+.1f" % s] = zin(wmean(s, s + 0.2))
WC = ["w%+.1f" % s for s in WSTART]
Q["late"] = zin(wmean(-0.8, -0.3))
Q["middle"] = zin(wmean(-2.0, -0.8))
D = pd.get_dummies(Q.lab).astype(float).to_numpy()


def clf(n):
    if n > 8:
        return make_pipeline(StandardScaler(), LogisticRegressionCV(Cs=np.logspace(-3, 1, 9), cv=3, penalty="l2",
                                                                    max_iter=3000, scoring="roc_auc"))
    return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=3000))


def within_auc(y, p, idx):
    return float(np.mean([roc_auc_score(y[idx][LABS[idx] == l], p[LABS[idx] == l]) for l in IEDP]))


def oof(idx, cols_list):
    """out-of-fold predictions (a constant per mouse + cols), same folds for every model in cols_list."""
    y = Q.y.to_numpy()[idx]
    strat = np.array(["%s_%d" % (a, b) for a, b in zip(LABS[idx], y)])
    out = {k: np.zeros((REPS, len(idx))) for k in range(len(cols_list))}
    for r in range(REPS):
        for tr, te in StratifiedKFold(5, shuffle=True, random_state=r).split(idx, strat):
            for k, cols in enumerate(cols_list):
                X = np.column_stack([D[idx]] + ([Q[cols].to_numpy(float)[idx]] if cols else []))
                out[k][r, te] = clf(len(cols)).fit(X[tr], y[tr]).decision_function(X[te])
    return out


def dval(v, y, labs):
    """within-mouse d: mean over events of (target - DS), each measure already within-mouse z; pooled SD."""
    a, b = v[y == 1], v[y == 0]
    return float((a.mean() - b.mean()) / np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2))


def theory(d1, d2, rho):
    S = np.array([[1, rho], [rho, 1]])
    dv = np.array([d1, d2])
    return float(st.norm.cdf(np.sqrt(dv @ np.linalg.solve(S, dv)) / np.sqrt(2)))


OUT, CUR = {}, {"t": T, "wstart": WSTART}
for vk, tg in (("v2", ["IED", "BT"]), ("v1", ["IED"])):
    Q["y"] = Q.kind.isin(tg).astype(int)
    idx = np.where(Q.kind.isin(tg + ["DS"]).to_numpy())[0]
    y = Q.y.to_numpy()[idx]
    labs = LABS[idx]
    print(vk, "events", len(idx), "targets", int(y.sum()), flush=True)
    # ---- current + fast score (out of fold), and paired gains window by window
    models = [CF, CF + ["late"], CF + ["middle", "late"], CF + WC] + [CF + [w] for w in WC]
    pr = oof(idx, models)
    base = pr[0].mean(axis=0)
    cf_score = base - np.array([base[labs == l].mean() for l in labs])  # remove the mouse constant
    auc_rep = {k: [within_auc(Q.y.to_numpy(), pr[k][r], idx) for r in range(REPS)] for k in pr}
    a0 = np.array(auc_rep[0])
    gains = {k: (np.array(auc_rep[k]) - a0) for k in pr}
    res = {"auc_cf": float(a0.mean()),
           "auc_cf_late": float(np.mean(auc_rep[1])), "gain_late": [float(gains[1].mean()), float(gains[1].min()),
                                                                     float(gains[1].max())],
           "auc_cf_mid_late": float(np.mean(auc_rep[2])), "gain_mid_late": float(gains[2].mean()),
           "auc_cf_curve": float(np.mean(auc_rep[3])), "gain_curve": float(gains[3].mean()),
           "gain_by_window": [float(gains[4 + i].mean()) for i in range(len(WC))],
           "gain_by_window_lo": [float(gains[4 + i].min()) for i in range(len(WC))],
           "gain_by_window_hi": [float(gains[4 + i].max()) for i in range(len(WC))]}
    # ---- sizes and correlation
    cfz = zin_sub = np.zeros(len(idx))
    for l in IEDP:
        m = labs == l
        cfz[m] = rz(cf_score[m])
    late = Q.late.to_numpy()[idx]
    res["d_cf"] = dval(cfz, y, labs)
    res["d_late"] = dval(late, y, labs)
    res["d_mid"] = dval(Q.middle.to_numpy()[idx], y, labs)
    res["d_S3"] = dval(Q.S3_z.to_numpy()[idx], y, labs)
    res["rho_late_cf_ds"] = float(np.corrcoef(late[y == 0], cfz[y == 0])[0, 1])
    res["rho_late_cf_all"] = float(np.corrcoef(late, cfz)[0, 1])
    res["rho_late_S3_ds"] = float(np.corrcoef(late[y == 0], Q.S3_z.to_numpy()[idx][y == 0])[0, 1])
    res["rho_late_lu_ds"] = float(np.corrcoef(late[y == 0], Q.lu.to_numpy()[idx][y == 0])[0, 1])
    res["auc_late_alone"] = float(np.mean([roc_auc_score(y[labs == l], late[labs == l]) for l in IEDP]))
    res["theory_cf_only"] = theory(res["d_cf"], 0.0, 0.0)
    res["theory_independent"] = theory(res["d_cf"], res["d_late"], 0.0)
    res["theory_observed_rho"] = theory(res["d_cf"], res["d_late"], res["rho_late_cf_all"])
    dgrid = np.linspace(0, 1.0, 101)
    CUR[vk + "_dgrid"] = dgrid
    CUR[vk + "_theory_gain"] = np.array([theory(res["d_cf"], d2, 0.0) - theory(res["d_cf"], 0, 0) for d2 in dgrid])
    for tgt in (0.01, 0.02, 0.05):
        res["d_needed_%.2f" % tgt] = float(dgrid[np.argmax(CUR[vk + "_theory_gain"] >= tgt)]) \
            if (CUR[vk + "_theory_gain"] >= tgt).any() else None
    # per-event distributions (for the overlap panel)
    CUR[vk + "_late"], CUR[vk + "_cfz"], CUR[vk + "_y"] = late, cfz, y
    # ---- window by window: d, and d after removing current + fast
    dw, dw_res = [], []
    for w in WC:
        v = Q[w].to_numpy()[idx]
        r_ = np.zeros(len(v))
        for l in IEDP:
            m = labs == l
            dm = m & (y == 0)
            b1, b0 = np.polyfit(cfz[dm], v[dm], 1)
            r_[m] = v[m] - (b0 + b1 * cfz[m])
        dw.append(dval(v, y, labs))
        dw_res.append(dval(r_, y, labs))
    res["d_by_window"], res["d_by_window_resid"] = dw, dw_res
    # ---- matched time course: 3 nearest DSs (same mouse) on the current + fast score
    tix = np.where(y == 1)[0]
    match = []
    for i in tix:
        cand = np.where((labs == labs[i]) & (y == 0))[0]
        match.append(cand[np.argsort(np.abs(cfz[cand] - cfz[i]))[:3]])
    match = np.array(match)
    LSi = LS[idx]
    CUR[vk + "_tg"] = LSi[tix].mean(axis=0)
    CUR[vk + "_ds"] = LSi[y == 0].mean(axis=0)
    CUR[vk + "_mds"] = LSi[match.ravel()].mean(axis=0)
    CUR[vk + "_tg_se"] = LSi[tix].std(axis=0, ddof=1) / np.sqrt(len(tix))
    CUR[vk + "_mds_se"] = LSi[match.ravel()].std(axis=0, ddof=1) / np.sqrt(len(tix))
    CUR[vk + "_ds_se"] = LSi[y == 0].std(axis=0, ddof=1) / np.sqrt((y == 0).sum())
    lw = (T >= -0.8 - 1e-9) & (T < -0.3 - 1e-9)
    lt = LSi[:, lw].mean(axis=1)
    diff_all = lt[tix].mean() - lt[y == 0].mean()
    diff_m = lt[tix].mean() - lt[match.ravel()].mean()
    bs_m = []
    for _ in range(NBOOT):
        b = rng.integers(0, len(tix), len(tix))
        bs_m.append(lt[tix[b]].mean() - lt[match[b].ravel()].mean())
    # control: DSs of the same mouse drawn at random (holds the mouse mix fixed, not current + fast)
    rc, rl = [], []
    for _ in range(200):
        rm = np.array([rng.choice(np.where((labs == labs[i]) & (y == 0))[0], 3) for i in tix])
        rc.append(LSi[rm.ravel()].mean(axis=0))
        rl.append(lt[tix].mean() - lt[rm.ravel()].mean())
    CUR[vk + "_rds"] = np.mean(rc, axis=0)
    res["late_diff_mouse_matched"] = float(np.mean(rl))
    res["late_diff_mouse_matched_ci"] = [float(np.percentile(rl, 2.5)), float(np.percentile(rl, 97.5))]
    bs_r = []
    for _ in range(NBOOT):
        b = rng.integers(0, len(tix), len(tix))
        rm = np.array([rng.choice(np.where((labs == labs[i]) & (y == 0))[0], 3) for i in tix[b]])
        bs_r.append(lt[tix[b]].mean() - lt[rm.ravel()].mean())
    res["late_diff_mouse_matched_boot"] = [float(np.percentile(bs_r, 2.5)), float(np.percentile(bs_r, 97.5))]
    res["matched_cf_spread"] = float(np.mean(np.abs(cfz[tix] - cfz[match].mean(axis=1))))
    res["late_diff_all_ds"] = float(diff_all)
    res["late_diff_matched"] = float(diff_m)
    res["late_diff_matched_ci"] = [float(np.percentile(bs_m, 2.5)), float(np.percentile(bs_m, 97.5))]
    # the cf score of the targets vs DSs, before and after matching (should be equal after)
    res["cf_gap_all"] = float(cfz[tix].mean() - cfz[y == 0].mean())
    res["cf_gap_matched"] = float(cfz[tix].mean() - cfz[match.ravel()].mean())
    OUT[vk] = res
    print(vk, json.dumps({k: v for k, v in res.items() if not isinstance(v, list)}, indent=0), flush=True)
    print(vk, "gain_by_window max %.4f" % max(res["gain_by_window"]), flush=True)

json.dump(OUT, open(os.path.join(DATA, "ki_why.json"), "w"), indent=1)
np.savez_compressed(os.path.join(TRD, "why_curves.npz"), **CUR)
print("done")
