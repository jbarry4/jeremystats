"""THE LOW-CURRENT DISCHARGES, part 3: the matched pairs, tested, and their mean maps.

  python ki5c_lowpairs.py -> IED Forms/data/ki_low_pairs.csv, ki_low3.json, %LOCALAPPDATA%/Jarvis/ki/low_maps.npz

Inside each IED+ mouse, every discharge whose two sinks are below the mouse's median dentate spike is paired with a
low-current dentate spike of the same mouse with the closest two sinks (linear_sum_assignment, as in ki5). For each
measure: the mean pair difference per mouse, the mice where it is up, and a within-mouse sign-flip permutation
(20,000 flips, each mouse weighted the same). Mean CSD and fast-power maps of the pairs (mice weighted the same).
"""
import json
import os
import warnings

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
rng = np.random.default_rng(47)
I = pd.read_csv(os.path.join(DATA, "ki_low.csv"))
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
_fm = np.load(os.path.join(TRD, "fine_maps.npz"))
FM = {k: _fm[k] for k in ("ug", "t", "csd", "hfa2")}
pairs = []
for lab in IEDP:
    q = I[(I.lab == lab) & I.low]
    A, B = q[q.dis == 1], q[q.dis == 0]
    r_, c_ = linear_sum_assignment(((A[["up_in", "lo_in"]].to_numpy()[:, None] -
                                     B[["up_in", "lo_in"]].to_numpy()[None]) ** 2).sum(-1))
    for a, b in zip(A.index[r_], B.index[c_]):
        pairs.append({"lab": lab, "case": a, "ds2": b, "kind": I.kind[a]})
PR = pd.DataFrame(pairs)
PR.to_csv(os.path.join(DATA, "ki_low_pairs.csv"), index=False)
print("low-current pairs:", len(PR), PR.groupby("lab").size().to_dict())

MEAS = {"state": "state index", "S1": "interneurons, 2 s", "S2": "bursts, 2 s", "S3": "upper-blade 100-220 Hz, 100 ms",
        "S4": "dentate firing, 2 s", "up_in": "upper sink (matched)", "lo_in": "lower sink (matched)",
        "off_share": "share of current off the two sinks", "max_sink_u": "depth of the deepest sink",
        "mid_sink": "sink between the blades", "mid_leads_ms": "between-blade sink leads",
        "hfa_first_u": "depth where fast activity starts", "since_any": "time since the last event",
        "fine_up_hw": "upper sink width"}


def rsd(v):
    v = v[np.isfinite(v)]
    s = 1.4826 * np.median(np.abs(v - np.median(v)))
    return s if s > 0 else np.std(v)


def flip(k):
    """pair differences in units of the measure's robust spread over the mouse's low-current events"""
    by = [(I.loc[PR[PR.lab == l].case, k].to_numpy() - I.loc[PR[PR.lab == l].ds2, k].to_numpy()) /
          rsd(I.loc[(I.lab == l) & I.low, k].to_numpy(float)) for l in IEDP]
    by = [d[np.isfinite(d)] for d in by]
    obs = np.mean([d.mean() for d in by])
    null = np.array([np.mean([(d * rng.choice((-1, 1), d.size)).mean() for d in by]) for _ in range(20000)])
    return {"mean_diff": float(obs), "p": float((1 + np.sum(np.abs(null) >= abs(obs))) / 20001),
            "per_mouse": [float(d.mean()) for d in by], "mice_up": int(sum(d.mean() > 0 for d in by)),
            "n": [int(d.size) for d in by]}


T = {}
for k, w in MEAS.items():
    T[k] = flip(k)
    T[k]["words"] = w
    print("%-14s diff %+.3f  P %.4f  up %d/5  per mouse %s" % (k, T[k]["mean_diff"], T[k]["p"], T[k]["mice_up"],
                                                               " ".join("%+.2f" % v for v in T[k]["per_mouse"])))
# BT and IED separately for the state index and S3
for kind in ("BT", "IED"):
    sub = PR[PR.kind == kind]
    for k in ("state", "S3"):
        by = [I.loc[sub[sub.lab == l].case, k].to_numpy() - I.loc[sub[sub.lab == l].ds2, k].to_numpy() for l in IEDP]
        by = [d for d in by if d.size]
        T["%s_%s" % (k, kind)] = {"mice_up": int(sum(d.mean() > 0 for d in by)), "mice": len(by),
                                  "n": int(sum(d.size for d in by))}
        print("  %s only, %s: up in %d/%d mice (n %d)" % (kind, k, T["%s_%s" % (k, kind)]["mice_up"], len(by),
                                                          T["%s_%s" % (k, kind)]["n"]))
# mean maps, mice weighted the same
maps = {}
for key in ("csd", "hfa2"):
    mc, md = [], []
    for lab in IEDP:
        sub = PR[PR.lab == lab]
        rc = I.loc[sub.case, "row"].dropna().astype(int).to_numpy()
        rd = I.loc[sub.ds2, "row"].dropna().astype(int).to_numpy()
        mc.append(np.nanmean(FM[key][rc].astype(float), axis=0))
        md.append(np.nanmean(FM[key][rd].astype(float), axis=0))
    maps[key + "_dis"] = np.nanmean(mc, axis=0)
    maps[key + "_ds2"] = np.nanmean(md, axis=0)
    maps[key + "_dis_mice"] = np.array(mc)
    maps[key + "_ds2_mice"] = np.array(md)
# WT low-current DS2s for reference
W = E[E.grp == "ctl"].copy()
FD = pd.read_csv(os.path.join(DATA, "ki_fine.csv"))
FD["occ"] = FD.groupby(["lab", "t_pk"]).cumcount()
W["occ"] = W.groupby(["lab", "t_pk"]).cumcount()
FD["row"] = np.arange(len(FD))
W = W.merge(FD[["lab", "t_pk", "occ", "row"]], on=["lab", "t_pk", "occ"], how="left")
W = W[W.input < W.lab.map(W.groupby("lab").input.median())]
for key in ("csd", "hfa2"):
    mw = []
    for lab in CTL:
        rw = W[W.lab == lab].row.dropna().astype(int).to_numpy()
        if rw.size:
            mw.append(np.nanmean(FM[key][rw].astype(float), axis=0))
    maps[key + "_wt"] = np.nanmean(mw, axis=0)
np.savez_compressed(os.path.join(TRD, "low_maps.npz"), ug=FM["ug"], t=FM["t"], **maps)
# where the CSD peak sits: sink profile at the peak (+-2 ms) for discharge vs DS2 vs WT, and its correlation
pk = np.abs(FM["t"]) <= 2
prof = {k: np.nanmean(maps["csd_" + k][:, pk], axis=1) for k in ("dis", "ds2", "wt")}
ok = np.isfinite(prof["dis"]) & np.isfinite(prof["ds2"])
T["profile_r_dis_ds2"] = float(np.corrcoef(prof["dis"][ok], prof["ds2"][ok])[0, 1])
ok = np.isfinite(prof["dis"]) & np.isfinite(prof["wt"])
T["profile_r_dis_wt"] = float(np.corrcoef(prof["dis"][ok], prof["wt"][ok])[0, 1])
rm = []
for i in range(len(IEDP)):
    a = np.nanmean(maps["csd_dis_mice"][i][:, pk], axis=1)
    b = np.nanmean(maps["csd_ds2_mice"][i][:, pk], axis=1)
    ok = np.isfinite(a) & np.isfinite(b)
    rm.append(float(np.corrcoef(a[ok], b[ok])[0, 1]))
T["profile_r_per_mouse"] = rm
print("sink profile at the peak, discharge vs matched DS2: r %.3f (per mouse %s); vs WT low DS2: r %.3f" % (
    T["profile_r_dis_ds2"], " ".join("%.2f" % v for v in rm), T["profile_r_dis_wt"]))
T["n_pairs"] = int(len(PR))
T["n_by_kind"] = PR.kind.value_counts().to_dict()
json.dump(T, open(os.path.join(DATA, "ki_low3.json"), "w"), indent=1)
