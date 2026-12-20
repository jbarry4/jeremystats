"""THE LOW-CURRENT DISCHARGES (12-18/19). A quarter of the IED+ discharges ride a DS2 sink smaller than the mouse's
typical dentate spike. Are they entorhinal events at all?

  python ki5_lowcurrent.py -> IED Forms/data/ki_low.csv, ki_low.json, %LOCALAPPDATA%/Jarvis/ki/low_maps.npz

From the +-100 ms reads (fine_maps: CSD in noise units, sink +, on each recording's own V; fast power by depth):
  sink_total     the whole dentate span's sink at the peak (u -0.4..1.4, +-2 ms), summed
  sink_ds2       the part inside the two DS2 sink zones (|u| <= 0.15, |u - 1| <= 0.15)
  off_share      1 - sink_ds2 / sink_total: how much of the event's current is NOT where the entorhinal input lands
  max_sink_u     where on the V the event's deepest sink sits
  mid_sink       the sink between the blades (u 0.3..0.7) at the peak; its onset (25% of peak) vs the DS2 sinks'
  hfa_first_u    where the 250-475 Hz activity first passes 2x its baseline in the last 40 ms (depth of origin)
Compared: low-current discharges against low-current DS2s of the same mouse with the closest two sinks (matched),
and against high-current discharges. Mouse by mouse.
"""
import json
import os
import warnings

import numpy as np
import pandas as pd
from scipy import stats as st
from scipy.optimize import linear_sum_assignment

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
rng = np.random.default_rng(41)
_fm = np.load(os.path.join(TRD, "fine_maps.npz"))
FM = {k: _fm[k] for k in _fm.files}
UG, TT = FM["ug"], FM["t"]
FD = pd.read_csv(os.path.join(DATA, "ki_fine.csv"))
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
FD["occ"] = FD.groupby(["lab", "t_pk"]).cumcount()
E["occ"] = E.groupby(["lab", "t_pk"]).cumcount()
FD["row"] = np.arange(len(FD))
E = E.merge(FD[["lab", "t_pk", "occ", "row"]], on=["lab", "t_pk", "occ"], how="left")
pk = np.abs(TT) <= 2
span = (UG >= -0.4) & (UG <= 1.4)
ds2z = (np.abs(UG) <= 0.15) | (np.abs(UG - 1) <= 0.15)
midz = (UG >= 0.3) & (UG <= 0.7)
rows = []
for i, r in E.iterrows():
    if not np.isfinite(r.row):
        rows.append({})
        continue
    j = int(r.row)
    C = FM["csd"][j].astype(float)                      # depth x time, sink +
    prof = np.nanmean(C[:, pk], axis=1)
    pos = np.clip(prof, 0, None)
    tot = np.nansum(pos[span])
    ds = np.nansum(pos[span & ds2z])
    f = {"sink_total": tot, "sink_ds2": ds, "off_share": 1 - ds / tot if tot > 0 else np.nan,
         "max_sink_u": float(UG[span][np.nanargmax(prof[span])]) if np.isfinite(prof[span]).any() else np.nan,
         "mid_sink": float(np.nanmean(prof[midz]))}
    # onsets: 25% of each zone's own peak, last 40 ms
    for nm, z in (("ds2", ds2z & span), ("mid", midz)):
        tr = np.nanmean(C[z, :], axis=0)
        p_ = np.nanmax(np.abs(tr[np.abs(TT) <= 3]))
        ii = np.flatnonzero((TT >= -40) & (TT <= 3) & (np.abs(tr) >= 0.25 * p_))
        f["t25_" + nm] = float(TT[ii[0]]) if ii.size and p_ > 0 else np.nan
    f["mid_leads_ms"] = f["t25_ds2"] - f["t25_mid"] if np.isfinite(f["t25_ds2"]) and np.isfinite(f["t25_mid"]) else np.nan
    H = FM["hfa2"][j].astype(float)
    first = []
    for k_, u in enumerate(UG):
        if not span[k_]:
            continue
        ii = np.flatnonzero((TT >= -40) & (TT <= 2) & (H[k_] >= np.log10(2)))
        first.append((TT[ii[0]] if ii.size else np.inf, u))
    first.sort()
    f["hfa_first_t"] = float(first[0][0]) if np.isfinite(first[0][0]) else np.nan
    f["hfa_first_u"] = float(np.median([u for t_, u in first[:5] if np.isfinite(t_)])) if np.isfinite(first[0][0]) else np.nan
    rows.append(f)
X = pd.DataFrame(rows)
E = pd.concat([E.reset_index(drop=True), X], axis=1)
I = E[E.grp == "ied"].copy()
med = I[I.dis == 0].groupby("lab").input.median()
I["low"] = I.input < I.lab.map(med)
I.to_csv(os.path.join(DATA, "ki_low.csv"), index=False)
print("low-current discharges: %d (BT %d, IED %d); high-current: %d" % (
    (I.low & (I.dis == 1)).sum(), (I.low & (I.kind == "BT")).sum(), (I.low & (I.kind == "IED")).sum(),
    (~I.low & (I.dis == 1)).sum()))
MEAS = ["sink_total", "sink_ds2", "off_share", "max_sink_u", "mid_sink", "mid_leads_ms", "hfa_first_t", "hfa_first_u",
        "S1", "S2", "S3", "S4", "state", "up_hf", "fine_up_hw", "fine_lo_hw", "since_any"]
res = {}
for c in MEAS:
    s = "%-14s" % c
    diffs = []
    for lab in IEDP:
        q = I[(I.lab == lab) & I.low]
        A, B = q[q.dis == 1], q[q.dis == 0]
        if len(A) < 3:
            s += "  %s  n<3" % lab
            continue
        r_, c_ = linear_sum_assignment(((A[["up_in", "lo_in"]].to_numpy()[:, None] -
                                         B[["up_in", "lo_in"]].to_numpy()[None]) ** 2).sum(-1))
        a, b = A[c].to_numpy()[r_], B[c].to_numpy()[c_]
        hi = I[(I.lab == lab) & ~I.low & (I.dis == 1)][c]
        d = np.nanmean(a - b)
        diffs.append(d)
        s += "  %s %+.2f|%+.2f|hi %+.2f%s" % (lab, np.nanmedian(a), np.nanmedian(b), hi.median(), "*" if d > 0 else " ")
    res[c] = diffs
    print(s, "  up %d/%d" % (sum(d > 0 for d in diffs), len(diffs)))
json.dump({k: [float(x) for x in v] for k, v in res.items()}, open(os.path.join(DATA, "ki_low.json"), "w"), indent=1)
