"""WHAT SETS UP AN IED, version 4 (12-21): section 2 (the moment) again, with IEDs alone.

  python ki8_v4_compute.py -> IED Forms/data/ki_v4.json, %LOCALAPPDATA%/Jarvis/ki/v4_curves.npz

Version 2's page 4 paired every IED or BT with the DS of its own mouse that had the closest two sinks (one to one),
and with the closest WT DS. Here the pairing is redone with the same rule for IEDs alone, so BTs neither enter the
averages nor compete for partners; and, for comparison, for BTs alone. Pairing IEDs and BTs together again must give
version 2's pairs exactly (checked).

a  The four state measures and the state index: each IED minus its partner, per-mouse means, within-mouse sign flips.
b  The dentate's units over the 3 s before (25 ms traces), mice averaged: IEDs, their DS partners, their WT partners.
c  Window by window, against the own-mouse partner and the WT partner.
d  Among IEDs and DSs (BTs set aside): the share that are IEDs by the last second's firing (thirds within mouse), and
   the odds per doubling of that firing with both sinks in the model (logistic, a constant per mouse).
IEDs against BTs: is an IED's pair difference larger than a BT's? Per mouse, the IED pairs' mean difference minus the
BT pairs'; mice averaged; P from shuffling the IED / BT labels among each mouse's pairs.
"""
import json
import os
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.optimize import linear_sum_assignment

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
rng = np.random.default_rng(1223)
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
P2 = pd.read_csv(os.path.join(DATA, "ki_pairs_final.csv"))
OUT, CURVES = {}, {}

# the dentate's units, window by window (as version 2)
TR = {lab: np.load(os.path.join(TRD, "%s_traces.npz" % lab)) for lab in CTL + IEDP}
T = TR["m13"]["t"]
pos = E.groupby("lab").cumcount().to_numpy()
WINS = [(-3.0, -2.0), (-2.0, -1.0), (-1.0, -0.5), (-0.5, -0.2), (-0.2, -0.04), (-1.0, -0.04)]
WNAME = ["3–2 s", "2–1 s", "1–0.5 s", "0.5–0.2 s", "200–40 ms", "the last second (1 s–40 ms)"]
LAST = len(WINS) - 1
V = np.full((len(E), len(WINS)), np.nan)
for lab in CTL + IEDP:
    idx = np.flatnonzero(E.lab.to_numpy() == lab)
    tr = TR[lab]["cells_dg"].astype(float)[pos[idx]]
    for j, (a, b) in enumerate(WINS):
        m = (T >= a - 1e-9) & (T + 0.0125 <= b + 1e-9)
        V[idx, j] = np.log2((np.nanmean(tr[:, m], axis=1) + 0.1) / 1.1)
E["fire1s"] = V[:, LAST]


def match(cases, pool):
    """one to one, the closest two sinks"""
    A = E.loc[cases, ["up_in", "lo_in"]].to_numpy()
    B = E.loc[pool, ["up_in", "lo_in"]].to_numpy()
    r, c = linear_sum_assignment(((A[:, None] - B[None]) ** 2).sum(-1))
    return np.asarray(cases)[r], np.asarray(pool)[c]


W_IDX = E.index[E.grp == "ctl"].to_numpy()
PAIRS = {}
for nm, kinds in (("ied", ("IED",)), ("bt", ("BT",)), ("both", ("IED", "BT"))):
    rows = []
    for l in IEDP:
        q = E[E.lab == l]
        a, b = match(q.index[q.kind.isin(kinds)].to_numpy(), q.index[q.kind == "DS"].to_numpy())
        rows += [(l, x, y) for x, y in zip(a, b)]
    Pk = pd.DataFrame(rows, columns=["lab", "case", "ds2"])
    a, w = match(Pk.case.to_numpy(), W_IDX)
    wmap = dict(zip(a, w))
    Pk["wt"] = Pk.case.map(wmap)
    PAIRS[nm] = Pk
# the IED + BT pairing must be version 2's
assert set(zip(PAIRS["both"].case, PAIRS["both"].ds2)) == set(zip(P2.case, P2.ds2))
print("pairs:", {k: len(v) for k, v in PAIRS.items()}, "| IEDs per mouse",
      PAIRS["ied"].groupby("lab").size().reindex(IEDP).to_dict())
# how close the partners are (log2 sink ratio, median |.|)
OUT["match_quality"] = {nm: {s: float(np.median(np.abs(np.log2(E.loc[Pk.case, s].to_numpy() /
                                                               E.loc[Pk.ds2, s].to_numpy()))))
                             for s in ("up_in", "lo_in")} for nm, Pk in PAIRS.items()}


def flip(by, n_perm=20000):
    by = [np.asarray(d, float)[np.isfinite(d)] for d in by]
    obs = np.mean([d.mean() for d in by])
    null = np.array([np.mean([(d * rng.choice((-1, 1), d.size)).mean() for d in by]) for _ in range(n_perm)])
    return {"mean_diff": float(obs), "p": float((1 + np.sum(np.abs(null) >= abs(obs))) / (n_perm + 1)),
            "per_mouse": [float(d.mean()) for d in by], "mice_up": int(sum(d.mean() > 0 for d in by)),
            "n": [int(d.size) for d in by]}


def ied_vs_bt(di, db, n_perm=5000):
    """per mouse: mean IED pair difference minus mean BT pair difference; labels shuffled within mouse"""
    obs_m = [np.nanmean(a) - np.nanmean(b) for a, b in zip(di, db)]
    obs = float(np.mean(obs_m))
    null = np.zeros(n_perm)
    for a, b in zip(di, db):
        a, b = a[np.isfinite(a)], b[np.isfinite(b)]
        allv = np.r_[a, b]
        na = len(a)
        perm = np.argsort(rng.random((n_perm, len(allv))), axis=1)
        sh = allv[perm]
        null += sh[:, :na].mean(1) - sh[:, na:].mean(1)
    null /= len(di)
    return {"diff": obs, "per_mouse": [float(v) for v in obs_m], "mice_up": int(sum(v > 0 for v in obs_m)),
            "p": float((1 + np.sum(np.abs(null) >= abs(obs))) / (n_perm + 1))}


KEYS = ["S1", "S2", "S3", "S4", "state"]
res = {}
for nm, Pk in PAIRS.items():
    r = {"keys": {}, "win_ds2": [], "win_wt": [], "n": Pk.groupby("lab").size().reindex(IEDP).astype(int).tolist()}
    for k in KEYS:
        r["keys"][k] = flip([E.loc[Pk[Pk.lab == l].case, k].to_numpy() - E.loc[Pk[Pk.lab == l].ds2, k].to_numpy()
                             for l in IEDP])
    for j in range(len(WINS)):
        r["win_ds2"].append(flip([V[Pk[Pk.lab == l].case, j] - V[Pk[Pk.lab == l].ds2, j] for l in IEDP]))
        r["win_wt"].append(flip([V[Pk[Pk.lab == l].case, j] - V[Pk[Pk.lab == l].wt, j] for l in IEDP]))
    res[nm] = r
    # traces, per mouse (as version 2's page 4 b)
    for part in ("case", "ds2", "wt"):
        CURVES["tr_%s_%s" % (nm, part)] = np.array([
            np.nanmean(np.log2(np.array([TR[E.lab[e]]["cells_dg"][pos[e]].astype(float) for e in Pk[Pk.lab == l][part]])
                               + 0.25), axis=0) for l in IEDP])
    print("%-4s %s" % (nm, " | ".join("%s %+.2f %d/5 P %.3g" % (k, v["mean_diff"], v["mice_up"], v["p"])
                                      for k, v in r["keys"].items())))
    for j in range(len(WINS)):
        a_, b_ = r["win_ds2"][j], r["win_wt"][j]
        print("     %-28s vs DS %+.3f %d/5 P %.4f | vs WT %+.3f %d/5 P %.4f" % (
            WNAME[j], a_["mean_diff"], a_["mice_up"], a_["p"], b_["mean_diff"], b_["mice_up"], b_["p"]))
CURVES["t"] = T
OUT["pairs"] = res
OUT["windows"] = {"names": WNAME, "edges": WINS}
# IEDs against BTs, pair differences
PI, PB = PAIRS["ied"], PAIRS["bt"]
cmp_ = {"keys": {}, "win_ds2": []}
for k in KEYS:
    cmp_["keys"][k] = ied_vs_bt([E.loc[PI[PI.lab == l].case, k].to_numpy() - E.loc[PI[PI.lab == l].ds2, k].to_numpy()
                                 for l in IEDP],
                                [E.loc[PB[PB.lab == l].case, k].to_numpy() - E.loc[PB[PB.lab == l].ds2, k].to_numpy()
                                 for l in IEDP])
for j in range(len(WINS)):
    cmp_["win_ds2"].append(ied_vs_bt([V[PI[PI.lab == l].case, j] - V[PI[PI.lab == l].ds2, j] for l in IEDP],
                                     [V[PB[PB.lab == l].case, j] - V[PB[PB.lab == l].ds2, j] for l in IEDP]))
OUT["ied_minus_bt"] = cmp_
print("IED minus BT:", {k: "%+.2f %d/5 P %.3g" % (v["diff"], v["mice_up"], v["p"]) for k, v in cmp_["keys"].items()})
print("   windows:", ["%+.2f %d/5 P %.3g" % (v["diff"], v["mice_up"], v["p"]) for v in cmp_["win_ds2"]])

# d: among IEDs and DSs, the share that are IEDs by the last second's firing; odds per doubling
I = E[E.grp == "ied"].copy()
med = I[I.kind == "DS"].groupby("lab")[["up_in", "lo_in"]].median()
I["lu"] = np.log2(I.up_in.clip(lower=0.5) / I.lab.map(med.up_in))
I["ll"] = np.log2(I.lo_in.clip(lower=0.5) / I.lab.map(med.lo_in))
dd = {}
for nm, kind in (("ied", "IED"), ("bt", "BT")):
    s = I[I.kind.isin([kind, "DS"])].copy()
    s["y"] = (s.kind == kind).astype(int)
    s["ft"] = s.groupby("lab").fire1s.transform(lambda v: pd.qcut(v.rank(method="first"), 3, labels=False))
    pm = {l: [float(s[(s.lab == l) & (s.ft == k)].y.mean()) for k in range(3)] for l in IEDP}
    X = pd.get_dummies(s.lab, drop_first=True).astype(float)
    X[["lu", "ll", "fire1s"]] = s[["lu", "ll", "fire1s"]]
    ok = np.isfinite(X).all(axis=1)
    f = sm.Logit(s.y[ok], sm.add_constant(X[ok])).fit(disp=0)
    ci = f.conf_int().loc["fire1s"].to_numpy()
    per = {}
    for l in IEDP:
        q = s[(s.lab == l)]
        q = q[np.isfinite(q[["lu", "ll", "fire1s"]]).all(axis=1)]
        try:
            per[l] = float(np.exp(sm.Logit(q.y, sm.add_constant(q[["lu", "ll", "fire1s"]])).fit(disp=0).params["fire1s"]))
        except Exception:                                    # noqa: BLE001
            per[l] = float("nan")
    dd[nm] = {"per_mouse": pm, "mean": [float(np.mean([pm[l][k] for l in IEDP])) for k in range(3)],
              "rising": int(sum(pm[l][2] > pm[l][0] for l in IEDP)), "or": float(np.exp(f.params["fire1s"])),
              "ci": [float(np.exp(ci[0])), float(np.exp(ci[1]))], "p": float(f.pvalues["fire1s"]), "or_per_mouse": per}
    print("d %-3s P(%s) by firing thirds %s rising %d/5 | OR per doubling %.2f (%.2f-%.2f) P %.3g per mouse %s" % (
        nm, kind, np.round(dd[nm]["mean"], 3), dd[nm]["rising"], dd[nm]["or"], *dd[nm]["ci"], dd[nm]["p"],
        {k: round(v, 2) for k, v in per.items()}))
OUT["d"] = dd
OUT["n_pairs"] = {k: int(len(v)) for k, v in PAIRS.items()}
json.dump(OUT, open(os.path.join(DATA, "ki_v4.json"), "w"), indent=1)
np.savez_compressed(os.path.join(TRD, "v4_curves.npz"), **{k: np.asarray(v) for k, v in CURVES.items()})
print("written")
