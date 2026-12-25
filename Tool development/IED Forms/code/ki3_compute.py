"""WHAT SETS UP AN IED (12-18), step 3: the numbers the two reports show.

  python ki3_compute.py -> IED Forms/data/ki_final.json, ki_events_final.csv

THE STATE INDEX (fixed before it was tested on the outcome, equal weights, nothing fitted): the mean of four within-mouse
z-scores (median / MAD of that mouse's events), each a measure of how active the dentate is just before the event:
  S1 interneurons     putative interneurons (dentate units firing >= 8 Hz over the session), rate in the 2 s before
  S2 bursts           share of dentate unit spikes in bursts (ISI < 6 ms), the 2 s before
  S3 fast activity    upper-blade 100-220 Hz power in the 100 ms before (ending 30 ms before the peak), vs its median
  S4 firing           all dentate units, rate in the 2 s before, against the session's own rate
Each was one of the features that rose before discharges in all five IED+ mice at matched input (ki2), and each is
measured against the recording's own baseline, so the index means the same thing in every recording.

THE CIRCUIT'S GAIN (a property of the mouse): its DS2s' fast power at the WT median sink (its own DS2 line), against
the median WT mouse -- io battery.
"""
import json
import os
import warnings

import numpy as np
import pandas as pd
from scipy import stats as st
from scipy.optimize import linear_sum_assignment
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
rng = np.random.default_rng(31)
F = pd.concat([pd.read_csv(os.path.join(DATA, "ki_features_%s.csv" % l)) for l in CTL + IEDP], ignore_index=True)
X = pd.read_csv(os.path.join(DATA, "ki_extra.csv"))
FD = pd.read_csv(os.path.join(DATA, "ki_fine.csv"))
# a few events share a peak time with another (9 pairs in 3859); the k-th of them matches the k-th
for d in (F, X, FD):
    d["occ"] = d.groupby(["lab", "t_pk"]).cumcount()
F = F.merge(X.drop(columns=["grp", "kind", "up_in", "lo_in"]), on=["lab", "t_pk", "occ"], how="left")
F = F.merge(FD.drop(columns=["grp", "kind", "up_in", "lo_in"]), on=["lab", "t_pk", "occ"], how="left")
assert len(F) == sum(len(pd.read_csv(os.path.join(DATA, "ki_features_%s.csv" % l))) for l in CTL + IEDP)
F["up_hfa1_100_rel"] = F.up_hfa1_100 - F.groupby("lab").up_hfa1_100.transform("median")
F["dis"] = F.kind.isin(["BT", "IED"]).astype(int)
F["input"] = (F.up_in + F.lo_in) / 2
S = {"S1": "int_2s", "S2": "cells_dg_burst", "S3": "up_hfa1_100_rel", "S4": "cells_dg_2s"}
SWORD = {"S1": "interneurons firing, 2 s before", "S2": "dentate bursts, 2 s before",
         "S3": "upper-blade 100–220 Hz, 100 ms before", "S4": "dentate firing, 2 s before"}
for k, c in S.items():
    F[k] = F.groupby("lab")[c].transform(
        lambda v: ((v - v.median()) / (1.4826 * (v - v.median()).abs().median() + 1e-9)).clip(-5, 5))
F["state"] = F[list(S)].mean(axis=1)
I = F[F.grp == "ied"].copy()
W = F[F.grp == "ctl"].copy()
R = {"state_features": S, "state_words": SWORD}

# ---- per mouse: matched pairs (same mouse, closest two sinks) and AUCs
pairs = []
per_mouse = {}
for lab in IEDP:
    q = I[I.lab == lab]
    A = q[q.dis == 1][["up_in", "lo_in"]].to_numpy()
    B = q[q.dis == 0][["up_in", "lo_in"]].to_numpy()
    r, c = linear_sum_assignment(((A[:, None] - B[None]) ** 2).sum(-1))
    ia, ib = q[q.dis == 1].index[r], q[q.dis == 0].index[c]
    for a, b in zip(ia, ib):
        pairs.append((lab, a, b))
    d = {}
    for k in list(S) + ["state"]:
        diff = F.loc[ia, k].to_numpy() - F.loc[ib, k].to_numpy()
        d[k] = {"pair_median_diff": float(np.nanmedian(diff)), "pair_mean_diff": float(np.nanmean(diff)),
                "auc_all": float(roc_auc_score(q.dis, q[k].fillna(0)))}
    d["auc_input"] = float(roc_auc_score(q.dis, q.input))
    d["n_dis"] = int(q.dis.sum())
    d["n_ds2"] = int((q.dis == 0).sum())
    d["n_ied"] = int((q.kind == "IED").sum())
    d["n_bt"] = int((q.kind == "BT").sum())
    per_mouse[lab] = d
R["per_mouse"] = per_mouse
P = pd.DataFrame(pairs, columns=["lab", "case", "ds2"])


def pair_perm(k, n_perm=20000):
    by = [F.loc[P[P.lab == l].case, k].to_numpy() - F.loc[P[P.lab == l].ds2, k].to_numpy() for l in IEDP]
    obs = np.mean([np.nanmean(d) for d in by])
    null = np.array([np.mean([np.nanmean(d * rng.choice((-1, 1), d.size)) for d in by]) for _ in range(n_perm)])
    return float(obs), float((1 + np.sum(np.abs(null) >= abs(obs))) / (n_perm + 1)), int(sum(np.nanmean(d) > 0 for d in by))


R["pair_tests"] = {k: dict(zip(("mean_diff", "p", "mice_up"), pair_perm(k))) for k in list(S) + ["state"]}
print("matched pairs:", len(P))
for k, v in R["pair_tests"].items():
    print("  %-6s diff %+.3f  P %.2g  mice up %d/5" % (k, v["mean_diff"], v["p"], v["mice_up"]))

# ---- prediction: input alone, state alone (unfitted index), and both (fitted), within mouse and leave-one-mouse-out
I["in_up_z"] = I.groupby("lab").up_in.transform(lambda v: (np.log2(v.clip(lower=0.5)) - np.log2(v.clip(lower=0.5)).mean()) / np.log2(v.clip(lower=0.5)).std())
I["in_lo_z"] = I.groupby("lab").lo_in.transform(lambda v: (np.log2(v.clip(lower=0.5)) - np.log2(v.clip(lower=0.5)).mean()) / np.log2(v.clip(lower=0.5)).std())


def cv_auc(cols):
    w, lo_ = {}, {}
    for lab in IEDP:
        q = I[I.lab == lab]
        y = q.dis.to_numpy()
        Xm = q[cols].fillna(0).to_numpy()
        a = []
        for r in range(10):
            pr = np.zeros(len(y))
            for tr, te in StratifiedKFold(5, shuffle=True, random_state=r).split(Xm, y):
                pr[te] = LogisticRegression(C=1.0, class_weight="balanced").fit(Xm[tr], y[tr]).predict_proba(Xm[te])[:, 1]
            a.append(roc_auc_score(y, pr))
        w[lab] = float(np.mean(a))
        tr = I[I.lab != lab]
        m = LogisticRegression(C=1.0, class_weight="balanced").fit(tr[cols].fillna(0), tr.dis)
        lo_[lab] = float(roc_auc_score(q.dis, m.predict_proba(q[cols].fillna(0))[:, 1]))
    return w, lo_


R["auc"] = {}
for nm, cols in (("input", ["in_up_z", "in_lo_z"]), ("state (fitted)", list(S)),
                 ("input + state", ["in_up_z", "in_lo_z"] + list(S))):
    w, lo_ = cv_auc(cols)
    R["auc"][nm] = {"within": w, "lomo": lo_}
R["auc"]["state index (unfitted)"] = {"within": {l: per_mouse[l]["state"]["auc_all"] for l in IEDP},
                                      "lomo": {l: per_mouse[l]["state"]["auc_all"] for l in IEDP}}
for nm, v in R["auc"].items():
    print("  %-24s within %s | LOMO %s" % (nm, " ".join("%.2f" % x for x in v["within"].values()),
                                           " ".join("%.2f" % x for x in v["lomo"].values())))

# ---- P(discharge) by input and state (IED+, mouse-balanced), and output vs state in WT and IED+
I["in_t"] = I.groupby("lab").input.transform(lambda v: pd.qcut(v.rank(method="first"), 3, labels=False))
I["st_t"] = I.groupby("lab").state.transform(lambda v: pd.qcut(v.rank(method="first"), 3, labels=False))
grid = np.zeros((3, 3))
for a in range(3):
    for b in range(3):
        grid[a, b] = np.mean([I[(I.lab == l) & (I.in_t == a) & (I.st_t == b)].dis.mean() for l in IEDP])
R["grid_p_dis"] = grid.tolist()
print("P(discharge), rows input tertile low->high, cols state tertile low->high:\n", np.round(grid, 3))
F["st_t"] = F.groupby("lab").state.transform(lambda v: pd.qcut(v.rank(method="first"), 3, labels=False))
F.loc[F.grp == "ied", "st_t"] = I.st_t
out_by = {}
for grp, sub in (("WT", F[F.grp == "ctl"]), ("IED+", F[F.grp == "ied"])):
    out_by[grp] = {}
    for t_ in range(3):
        vals = [sub[(sub.lab == l) & (sub.st_t == t_)].up_hf.median() for l in sub.lab.unique()]
        pd_ = [sub[(sub.lab == l) & (sub.st_t == t_)].dis.mean() for l in sub.lab.unique()]
        out_by[grp][t_] = {"hf_median_of_mice": float(np.median(vals)), "p_dis": float(np.mean(pd_))}
R["output_by_state"] = out_by
print("output by state tertile:", out_by)

# ---- the flower: gain-free values, per mouse and group, against the WT DS2 reference
GAIN = {}
xref = float(F[F.grp == "ctl"].up_in.median())
for lab in CTL + IEDP:
    q = F[(F.lab == lab) & (F.kind == "DS")]
    b = np.polyfit(q.up_in, q.up_hf, 1)
    GAIN[lab] = float(np.polyval(b, xref))
wmed = np.median([GAIN[l] for l in CTL])
GAIN = {l: v - wmed for l, v in GAIN.items()}
R["gain_log10"] = GAIN
PET = {"input": "input", "S1": "int_2s", "S2": "cells_dg_burst", "S3": "up_hfa1_100_rel", "S4": "cells_dg_2s"}
ref = F[F.grp == "ctl"]
scale = {}
for k, c in PET.items():
    v = ref[c] if k != "input" else np.log2(ref.input.clip(lower=0.5))
    scale[k] = (float(v.median()), float(1.4826 * (v - v.median()).abs().median()))
flower = {}
for lab in CTL + IEDP:
    q = F[F.lab == lab]
    groups = {"DS2": q[q.dis == 0]} if lab in CTL else {"DS2": q[q.dis == 0], "discharge": q[q.dis == 1]}
    flower[lab] = {}
    for g, d in groups.items():
        pet = {}
        for k, c in PET.items():
            v = d[c] if k != "input" else np.log2(d.input.clip(lower=0.5))
            pet[k] = float((v.median() - scale[k][0]) / scale[k][1])
        pet["gain"] = GAIN[lab] / (np.std([GAIN[l] for l in CTL]) + 1e-9)
        flower[lab][g] = pet
R["flower"] = flower
R["gain_sd_wt"] = float(np.std([GAIN[l] for l in CTL]))
# low-input discharges
med_in = I[I.dis == 0].groupby("lab").input.median()
low = I[I.input < I.lab.map(med_in)]
R["low_input"] = {"n_dis_low": int(low.dis.sum()), "n_dis": int(I.dis.sum()),
                  "per_mouse": {l: [int(low[low.lab == l].dis.sum()), int(I[I.lab == l].dis.sum())] for l in IEDP}}
R["n"] = {"events": int(len(F)), "wt_ds2": int((F.grp == "ctl").sum()), "ied_ds2": int(((F.grp == "ied") & (F.dis == 0)).sum()),
          "bt": int((F.kind == "BT").sum()), "ied": int((F.kind == "IED").sum()), "pairs": int(len(P))}
F.to_csv(os.path.join(DATA, "ki_events_final.csv"), index=False)
P.to_csv(os.path.join(DATA, "ki_pairs_final.csv"), index=False)
json.dump(R, open(os.path.join(DATA, "ki_final.json"), "w"), indent=1)
print("low-input discharges:", R["low_input"])
print("gain:", {k: round(v, 2) for k, v in GAIN.items()})
