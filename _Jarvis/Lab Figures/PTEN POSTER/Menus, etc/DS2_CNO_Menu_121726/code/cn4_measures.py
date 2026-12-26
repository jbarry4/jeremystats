"""CNO 4 (12-17). The final report's measures, event by event, on the CNO recordings.

  python cn4_measures.py      -> data/cno_events.pkl, data/cno_units.json

The same measures as bat0_events.py builds for the baseline recordings, on the same relative depth axis (u = 0 at the
recording's own upper-blade mean DS sink, 1 at its lower-blade one), CSD x 2.5 so amplitudes are uA/mm^2:
  up_amp, lo_amp   each blade's peak DS sink
  deep_amp         the deepest sink anywhere in the band (what the common scale is built on)
  up_pos, lo_pos   where those sinks sit, in u
  share            the upper blade's share of this event's own sink, up / (up + lo): the balance, placement-free
  hf               Root Canal's fast power (240-420 Hz, dB), matched to the event by time
  type_refit       the pipeline refitted on the CNO recordings (cn2_types.py)
  type_carry       the mouse's own baseline model carried over (cn3_carry.py)
Per mouse (data/cno_units.json): the share of its dentate Kilosort units recruited by its DS2s under the rate rule the
final report uses (mean spike count in -10..+15 ms at least twice the count the unit's session-average rate predicts;
units in the DS frame u -0.6..1.6 firing above 0.05 Hz), under both typings, and the median unit rate.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sigcommon as C  # noqa: E402
import cn0_common as N  # noqa: E402
import cn1_spikes as S  # noqa: E402
from drift1_estimate import correct  # noqa: E402

D = os.path.join(os.path.dirname(HERE), "data")
SPK = np.load(os.path.join(D, "cno_spk.npz"))
_pp = os.path.join(D, "cno_pipe.npz")
PIPE = np.load(_pp) if os.path.isfile(_pp) else None           # cn2_types.py (the refit); -1 where it has not run
CARRY = np.load(os.path.join(D, "cno_carry.npz"))
UNIT = 2.5
LO, HI = -0.010, 0.015


def sub_row(y, i):
    """Parabolic sub-sample position of an extremum at index i of y (bat0_events.py's own, kept here because that
    script builds the baseline events when it is imported)."""
    if 0 < i < y.size - 1 and np.all(np.isfinite(y[i - 1:i + 2])):
        a, b, c = y[i - 1], y[i], y[i + 1]
        den = a - 2 * b + c
        if den != 0:
            return i + 0.5 * (a - c) / den
    return float(i)

rows_out, units = [], {}
for lab in N.LABS:
    r = N.R[lab]
    d = SPK["d|" + lab]
    X = np.moveaxis(C.dsdata.fill_bad(np.moveaxis(np.asarray(r.csd, float), 1, -1), list(r.bad_rows)), -1, 1)
    X = correct(X, d) * UNIT
    tm = np.asarray(r.t_ms, float)
    at0 = X[:, :, np.abs(tm) <= 3.0].mean(axis=2)
    L = r.landmarks
    span = float(L["L"] - L["U"])
    u = (np.arange(64) - L["U"]) / span
    band = (u >= -0.6) & (u <= 1.6)
    blades = {"up": np.flatnonzero(band & (u < 0.5)), "lo": np.flatnonzero(band & (u >= 0.5))}
    rec = {k: np.full(r.n, np.nan) for k in ("up_amp", "up_pos", "lo_amp", "lo_pos", "deep_amp")}
    for e in range(r.n):
        p = at0[e]
        for b, rr in blades.items():
            y = -p[rr]
            i = int(np.argmax(y))
            if y[i] <= 0:
                continue
            rec[b + "_amp"][e] = y[i]
            rec[b + "_pos"][e] = (rr[0] + sub_row(y, i) - L["U"]) / span
        rec["deep_amp"][e] = -np.min(p[band])
    df = pd.DataFrame(rec)
    df.insert(0, "lab", lab)
    df.insert(1, "ev", np.arange(r.n))
    df["t"] = np.asarray(r.times_s, float)
    df["share"] = df.up_amp / (df.up_amp + df.lo_amp)
    df["hf"] = N.hf(lab)
    # The refit's types are step 3's with the DS3s removed. The pipeline's last step also removes "DSX" - an event
    # whose CSD profile matches the reference recordings' template of its own type worse than 95% of those recordings'
    # own events do - and that step is not used here: its references are m26, m61 and m60's CNO recordings, one of
    # which (m61) walks during the session, so the floor it sets is not a floor. It would have taken 118 of m28's 156
    # DSs and 92 of m34's 234, which is not quality control but a measurement of how unlike m26 those mice are. The
    # flags are kept in the dsx column so the menu can say what the step would have done.
    t3 = PIPE["both|" + lab].astype(int) if PIPE is not None else None
    df["type_refit"] = np.where(t3 == 3, 0, t3) if t3 is not None else -1
    df["dsx"] = PIPE["dsx|" + lab].astype(bool) if PIPE is not None else False
    df["type_carry"] = CARRY["t|" + lab].astype(int)
    df["group"] = "CTL" if lab in N.CTL else "PTEN"
    df["subgroup"] = N.SUB[lab]
    df["ko"] = N.KO[lab]
    df["dur_min"] = r.dur_min
    rows_out.append(df)
    # ---- units recruited by the DS2s, the final report's rate rule, under each typing
    s = S.sort_of(lab)
    uu = SPK["units|" + lab]                                   # cw (unused here), cb_sess, u, rate, good
    inb = (uu[:, 2] >= -0.6) & (uu[:, 2] <= 1.6) & (uu[:, 3] > 0.05)
    o = {"n_units_frame": int(inb.sum()), "unit_rate_median": float(np.median(uu[inb, 3])) if inb.any() else None}
    for key, col in (("refit", "type_refit"), ("carry", "type_carry")):
        T2 = df.t.to_numpy()[df[col].to_numpy() == 2]
        if T2.size >= 5 and inb.any():
            rr = []
            for q, keep in zip(s.units, inb):
                if not keep:
                    continue
                tq = s.t[s.clu == q]
                cw = float(np.mean(np.searchsorted(tq, T2 + HI) - np.searchsorted(tq, T2 + LO)))
                rr.append(cw >= 2 * (tq.size / s.dur * (HI - LO)))
            o[key] = float(np.mean(rr))
            o["n_ds2_" + key] = int(T2.size)
        else:
            o[key] = None
            o["n_ds2_" + key] = int(T2.size)
    units[lab] = o
    print("%-4s %4d DSs | refit DS1/DS2 %3d/%4d, carried %3d/%4d | units recruited refit %s carried %s" % (
        lab, r.n, int((df.type_refit == 1).sum()), int((df.type_refit == 2).sum()), int((df.type_carry == 1).sum()),
        int((df.type_carry == 2).sum()), "n/a" if o["refit"] is None else "%.2f" % o["refit"],
        "n/a" if o["carry"] is None else "%.2f" % o["carry"]), flush=True)
ev = pd.concat(rows_out, ignore_index=True)
ev.to_pickle(os.path.join(D, "cno_events.pkl"))
json.dump(units, open(os.path.join(D, "cno_units.json"), "w"), indent=1)
print("saved", ev.shape)
