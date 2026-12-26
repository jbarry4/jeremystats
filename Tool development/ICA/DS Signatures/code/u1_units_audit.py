"""UNITS AUDIT (12-16). Why does m26 recruit so few units? Every check applied to every mouse the same way.

  python u1_units_audit.py   -> data/u1_units_audit.json

Per mouse, from the same Kilosort sort, DS2 times and blade landmarks the battery used:
  1. recruitment as the battery measures it: a unit's chance of a spike in the DS2 window (-10 to +15 ms) against its
     chance in any 25 ms of the whole session (session-average rate).
  2. recruitment against a state-matched baseline: the same unit's chance in 25 ms taken from just before each DS2
     (-500 to -100 ms), so a unit that fires a lot in other behavioural states is not held to that rate.
  3. where the units sit: rows of every unit, and the DS2-locked firing of all sorted spikes, row by row.
  4. how stable the units are: share of 1-minute blocks in which each unit fires; DS2s per block.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bm_common as B  # noqa: E402
import kscommon as K  # noqa: E402
import sigcommon as C  # noqa: E402

LO, HI, B0, B1 = -0.010, 0.015, -0.5, -0.1
OUT = os.path.join(os.path.dirname(HERE), "data", "u1_units_audit.json")
res = json.load(open(OUT)) if os.path.isfile(OUT) else {}
labs = sys.argv[1:] or B.LABS
for lab in labs:
    s = K.Sort(lab, "nlx")
    r = C.R[lab]
    L = r.landmarks
    span = float(L["L"] - L["U"])
    d = B.EV[(B.EV.lab == lab) & (B.EV.type == 2)]
    T0 = np.sort(d.t.to_numpy())
    units = []
    for q in s.units:
        u = (s.unit_row[q] - L["U"]) / span
        tq = s.t[s.clu == q]
        cnt = np.searchsorted(tq, T0 + HI) - np.searchsorted(tq, T0 + LO)
        win = cnt > 0
        pb_sess = 1 - np.exp(-tq.size / s.dur * (HI - LO))
        nb = np.searchsorted(tq, T0 + B1) - np.searchsorted(tq, T0 + B0)
        pb_loc = 1 - np.exp(-nb.mean() * (HI - LO) / (B1 - B0))
        blocks = np.unique((tq // 60).astype(int)).size / max(int(s.dur // 60) + 1, 1)
        units.append(dict(cw=float(cnt.mean()), cb_loc=float(nb.mean() * (HI - LO) / (B1 - B0)),
                          cb_sess=float(tq.size / s.dur * (HI - LO)),
                          u=float(u), row=float(s.unit_row[q]), rate=float(tq.size / s.dur), p2=float(win.mean()),
                          pb_sess=float(pb_sess), pb_loc=float(pb_loc), present=float(blocks), good=bool(q in s.good)))
    # DS2-locked firing of all sorted spikes by row (window vs the local baseline)
    rows = np.arange(0, 64)
    gain = []
    for rr in rows:
        sel = np.abs(s.row - rr) < 0.5
        ts = s.t[sel]
        w = (np.searchsorted(ts, T0 + HI) - np.searchsorted(ts, T0 + LO)).sum()
        b = (np.searchsorted(ts, T0 + B1) - np.searchsorted(ts, T0 + B0)).sum() * (HI - LO) / (B1 - B0)
        gain.append(float(np.log2((w + 1) / (b + 1))))
    ds_blocks = np.bincount((T0 // 60).astype(int), minlength=int(s.dur // 60) + 1)
    res[lab] = dict(U=float(L["U"]), L=float(L["L"]), span=span, dur=float(s.dur), n_ds2=int(T0.size), units=units,
                    row_gain=gain, ds2_per_min=ds_blocks.tolist())
    uu = [x for x in units if -0.6 <= x["u"] <= 1.6]
    print("%-4s frame units %3d | rec(session) %.2f rec(local) %.2f | median rate %.1f Hz | units present in %.0f%% of "
          "minutes | DS2s in %d of %d minutes" % (
              lab, len(uu), np.mean([x["p2"] >= 2 * x["pb_sess"] for x in uu]),
              np.mean([x["p2"] >= 2 * x["pb_loc"] for x in uu]), np.median([x["rate"] for x in uu]),
              100 * np.median([x["present"] for x in uu]), (ds_blocks > 0).sum(), ds_blocks.size), flush=True)
    json.dump(res, open(OUT, "w"))
