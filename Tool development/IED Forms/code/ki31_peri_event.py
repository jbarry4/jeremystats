"""AROUND THE PEAK, 200 ms BEFORE TO 100 ms AFTER (and to 500 ms after for context), 12-23. MUA report page 7.

Single 25 ms bins (the finest the saved traces hold), each event:
  units   sorted dentate units, rate against the session rate (cells_dg)
  count   multi-unit threshold crossings, all dentate contacts, against the session rate
  fast    upper sink row 100-220 Hz power, log10 against the recording's median
  mean time course by group (WT DS, IED+ DS, IED, BT), 95% interval by resampling events inside each mouse;
  same-bin r (fast vs units, fast vs count), robust z inside each mouse, the mouse mean removed, 95% interval;
  for IEDs + BTs at the peak bin: is the r below zero in each mouse, and is it the biggest events (current) that lose
  units while the fast power rises (r of each with the event's current)?

  python ki31_peri_event.py -> IED Forms/data/ki_peri_event.json, %LOCALAPPDATA%/Jarvis/ki/peri_event.npz
"""
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
NB = 500
rng = np.random.default_rng(31)
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
T = np.load(os.path.join(TRD, "m13_traces.npz"))["t"]
TM = (T > -0.3 - 1e-9) & (T < 0.5 + 1e-9)
U, C, F = [], [], []
for lab in IEDP + CTL:
    z = np.load(os.path.join(TRD, "%s_mua.npz" % lab))
    U.append(np.load(os.path.join(TRD, "%s_traces.npz" % lab))["cells_dg"].astype(float)[:, TM])
    C.append((np.nan_to_num(z["cross"]).sum(axis=1) / float(z["rate"].sum() * 0.025))[:, TM])
    F.append(np.log10(z["fast_up"] / float(z["fmed"]))[:, TM])
U, C, F = np.concatenate(U), np.concatenate(C), np.concatenate(F)
Q = pd.concat([E[E.lab == l] for l in IEDP + CTL]).reset_index(drop=True)
LABS = Q.lab.to_numpy()
TT = T[TM]
G = {"wt": (Q.grp == "ctl") & (Q.kind == "DS"), "ds": (Q.grp == "ied") & (Q.kind == "DS"),
     "ied": (Q.grp == "ied") & (Q.kind == "IED"), "bt": (Q.grp == "ied") & (Q.kind == "BT"),
     "tg": (Q.grp == "ied") & Q.kind.isin(["IED", "BT"])}
G = {k: np.where(v.to_numpy())[0] for k, v in G.items()}


def boots(ii):
    labs = LABS[ii]
    out = []
    for _ in range(NB):
        out.append(np.concatenate([ii[labs == l][rng.integers(0, (labs == l).sum(), (labs == l).sum())]
                                   for l in np.unique(labs)]))
    return out


B = {g: boots(ii) for g, ii in G.items()}


def rz(v):
    md = np.nanmedian(v)
    mad = 1.4826 * np.nanmedian(np.abs(v - md))
    return ((v - md) / (mad if mad > 0 else np.nanstd(v))).clip(-5, 5)


def zcol(X):
    out = np.zeros_like(X)
    for l in np.unique(LABS):
        m = LABS == l
        for j in range(X.shape[1]):
            out[m, j] = rz(X[m, j])
    return np.nan_to_num(out)


def r_dm(x, y, labs):
    u, inv = np.unique(labs, return_inverse=True)
    n = np.bincount(inv)
    a = x - (np.bincount(inv, x) / n)[inv]
    b = y - (np.bincount(inv, y) / n)[inv]
    return float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum()))


CUR = {"t": TT}
for nm, X in (("units", U), ("count", C), ("fast", F)):
    for g, ii in G.items():
        mu = np.nanmean(X[ii], axis=0)
        bb = np.array([np.nanmean(X[b], axis=0) for b in B[g]])
        CUR["mean_%s_%s" % (nm, g)] = mu
        CUR["mean_%s_%s_lo" % (nm, g)] = np.percentile(bb, 2.5, axis=0)
        CUR["mean_%s_%s_hi" % (nm, g)] = np.percentile(bb, 97.5, axis=0)
ZU = zcol(np.log2(U + 0.25))
ZC = zcol(np.log2(C + 0.05))
ZF = zcol(F)
for nm, ZS in (("units", ZU), ("count", ZC)):
    for g, ii in G.items():
        r, lo, hi = [], [], []
        for j in range(len(TT)):
            r.append(r_dm(ZF[ii, j], ZS[ii, j], LABS[ii]))
            bb = np.array([r_dm(ZF[b, j], ZS[b, j], LABS[b]) for b in B[g][:300]])
            lo.append(np.percentile(bb, 2.5))
            hi.append(np.percentile(bb, 97.5))
        CUR["r_%s_%s" % (nm, g)], CUR["r_%s_%s_lo" % (nm, g)], CUR["r_%s_%s_hi" % (nm, g)] = map(np.array, (r, lo, hi))
    print(nm, "tg r", np.round(CUR["r_%s_tg" % nm][(TT > -0.21) & (TT < 0.11)], 2), flush=True)
    print(nm, "ds r", np.round(CUR["r_%s_ds" % nm][(TT > -0.21) & (TT < 0.11)], 2), flush=True)
# ---- the peak bin, IEDs + BTs: per mouse r, and what goes with the event's size
j0 = int(np.argmin(np.abs(TT)))
OUT = {"peak_bin_t": float(TT[j0]), "per_mouse_r_peak": {}, "with_current": {}}
med = Q[Q.kind == "DS"].groupby("lab")[["up_in"]].median()
cur = np.log2(Q.up_in.clip(lower=0.5) / Q.lab.map(med.up_in)).to_numpy()
for g in ("tg", "ds", "wt"):
    ii = G[g]
    OUT["per_mouse_r_peak"][g] = {l: float(np.corrcoef(ZF[ii, j0][LABS[ii] == l], ZU[ii, j0][LABS[ii] == l])[0, 1])
                                  for l in np.unique(LABS[ii])}
    zc = np.zeros(len(Q))
    for l in np.unique(LABS):
        zc[LABS == l] = rz(cur[LABS == l])
    OUT["with_current"][g] = {"r_fast_current": r_dm(ZF[ii, j0], zc[ii], LABS[ii]),
                              "r_units_current": r_dm(ZU[ii, j0], zc[ii], LABS[ii]),
                              "r_count_current": r_dm(ZC[ii, j0], zc[ii], LABS[ii])}
    print(g, "peak bin r(fast, units) per mouse", {k: round(v, 2) for k, v in OUT["per_mouse_r_peak"][g].items()})
    print(g, "with the upper-sink current at the peak:", {k: round(v, 2) for k, v in OUT["with_current"][g].items()})
# post-event: is there a silence? minimum of the mean unit rate 25-500 ms after, per group, against the pre-event level
for g in G:
    mu = CUR["mean_units_%s" % g]
    pre = mu[(TT > -0.31) & (TT < -0.19)].mean()
    post = mu[(TT > 0.04) & (TT < 0.51)]
    OUT.setdefault("post", {})[g] = {"pre_300_200": float(pre), "post_min": float(post.min()),
                                    "post_min_t": float(TT[(TT > 0.04) & (TT < 0.51)][post.argmin()]),
                                    "post_mean_50_500": float(post.mean())}
    print(g, "units pre %.2f, after 50-500 ms mean %.2f, min %.2f at %.3f s" % (pre, post.mean(), post.min(),
                                                                                 OUT["post"][g]["post_min_t"]))
json.dump(OUT, open(os.path.join(DATA, "ki_peri_event.json"), "w"), indent=1)
np.savez_compressed(os.path.join(TRD, "peri_event.npz"), **CUR)
print("done")
