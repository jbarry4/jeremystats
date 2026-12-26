"""BATTERY 0 (12-14). Every DS of the 16 mice (7 controls, 9 PTEN; m6 out), typed by the pipeline's step 3 (ICA +
Kilosort: DS1 / DS2 / DS3), measured event by event with nothing that guesses a cell layer or assumes a fixed geometry.

  python bat0_events.py      -> data/bat_events.pkl (one row per DS), data/bat_psth.npz (per-mouse firing around DSs)

Depth is only ever relative to the recording's own dentate spike: u = 0 at the upper blade's mean DS sink, 1 at the
lower blade's (the battery's DS landmarks U and L, from the mean CSD of all its DSs). Upper blade = u < 0.5, lower =
u >= 0.5, inside u -0.6..1.6. Distances are reported in u (share of the recording's own sink-to-sink span) and, for the
record only, in um (20 um per contact) so the adjustment itself can be shown. CSD x 2.5 (the battery's 50 um
assumption; H3 is 20 um), so amplitudes are uA/mm^2 as in the final pipeline figure.
Per DS and blade: sink depth (sub-contact), peak, width at half peak, total sink (area of the negative lobe), position
relative to the same mouse's own DS1 and DS2 sinks (0 = its DS2, 1 = its DS1); the source between the blades; the sink's
time course at its own contact (peak time, 10-90% rise, decay, width at half peak) and the lag between blades.
Fast (240-420 Hz) power: the Root Canal number of the same events (the poster's battery, matched by time, all match).
Cells: raw threshold crossings (all 16 mice) on the contacts inside u -0.6..1.6, -10..+15 ms over -500..-100 ms, and
where they fire (u); Kilosort units (sorted mice) with their bursts (a spike within 6 ms of the same unit's previous).
"""
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sigcommon as C  # noqa: E402
import kscommon as K  # noqa: E402
from drift1_estimate import correct  # noqa: E402

ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "data")
CTL = ["m26", "m61", "m60", "m59", "m22", "m21", "m2"]
PTEN = ["m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]
LABS = CTL + PTEN
UNIT = 2.5
PP = np.load(os.path.join(D, "pipe.npz"))
E4 = np.load(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.npz"))
DR = np.load(os.path.join(D, "drift1.npz"))
JB = pickle.load(open(r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\_PTEN POSTER\code\v10\data\jeremy_battery_tight.pkl", "rb"))
MC = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "mua_cache")
META = {m["lab"]: m for m in json.load(open(os.path.join(C.BAT, "data", "meta.json")))}
LO, HI, B0, B1 = -0.010, 0.015, -0.5, -0.1


def sub_row(y, i):
    """Parabolic sub-sample position of an extremum at index i of y."""
    if 0 < i < y.size - 1 and np.all(np.isfinite(y[i - 1:i + 2])):
        a, b, c = y[i - 1], y[i], y[i + 1]
        den = a - 2 * b + c
        if den != 0:
            return i + 0.5 * (a - c) / den
    return float(i)


def half_width(y, i, level):
    """Width (samples) of the lobe around index i where y stays beyond level (y positive here), by linear crossing;
    nan when the lobe runs off either end."""
    def walk(step):
        j = i
        while 0 <= j + step < y.size:
            k = j + step
            if y[k] < level:
                return j + step * (y[j] - level) / (y[j] - y[k])
            j = k
        return np.nan
    a, b = walk(-1), walk(+1)
    return b - a, a, b


def lobe_area(y, i):
    """Sum of y over the contiguous positive run that holds index i."""
    a = i
    while a > 0 and y[a - 1] > 0:
        a -= 1
    b = i
    while b < y.size - 1 and y[b + 1] > 0:
        b += 1
    return float(y[a:b + 1].sum()), a, b


def time_course(s, tm):
    """s: sink time course (sink positive) at one contact. Peak time (ms, within +-8 ms), 10-90% rise, 90-10% decay,
    width at half peak (ms)."""
    c = np.flatnonzero(np.abs(tm) <= 8)
    i = int(c[np.argmax(s[c])])
    P = s[i]
    if not np.isfinite(P) or P <= 0:
        return [np.nan] * 4
    dt = float(np.median(np.diff(tm)))

    def cross(level, step):
        j = i
        while 0 <= j + step < s.size:
            k = j + step
            if s[k] < level:
                return j + step * (s[j] - level) / (s[j] - s[k])
            j = k
        return np.nan
    t_pk = tm[0] + sub_row(s, i) * dt
    rise = (cross(0.9 * P, -1) - cross(0.1 * P, -1)) * dt
    decay = (cross(0.1 * P, 1) - cross(0.9 * P, 1)) * dt
    fw = (cross(0.5 * P, 1) - cross(0.5 * P, -1)) * dt
    return [t_pk, rise, decay, fw]


rows_out, psth = [], {}
for lab in LABS:
    r = C.R[lab]
    d = DR["d|" + lab]
    X = np.moveaxis(C.dsdata.fill_bad(np.moveaxis(np.asarray(r.csd, float), 1, -1), list(r.bad_rows)), -1, 1)
    X = correct(X, d) * UNIT                                       # events x contacts x time, uA/mm^2
    tm = np.asarray(r.t_ms, float)
    at0 = X[:, :, np.abs(tm) <= 3.0].mean(axis=2)
    L = r.landmarks
    span = float(L["L"] - L["U"])                                  # contacts between the two blades' mean DS sinks
    u = (np.arange(64) - L["U"]) / span
    band = (u >= -0.6) & (u <= 1.6)
    blades = {"up": np.flatnonzero(band & (u < 0.5)), "lo": np.flatnonzero(band & (u >= 0.5))}
    mid = np.flatnonzero((u >= 0.15) & (u <= 0.85))
    typ = PP["both|" + lab].astype(int)
    jb = JB["events_v6"][lab]
    assert np.allclose(jb["times_s"], r.times_s)
    n = r.n
    rec = {k: np.full(n, np.nan) for k in (
        "up_amp", "up_pos", "up_fw", "up_area", "lo_amp", "lo_pos", "lo_fw", "lo_area", "mid_src", "mid_src_pos",
        "up_tpk", "up_rise", "up_decay", "up_tfw", "lo_tpk", "lo_rise", "lo_decay", "lo_tfw", "deep_amp")}
    for e in range(n):
        p = at0[e]
        for b, rr in blades.items():
            y = -p[rr]
            i = int(np.argmax(y))
            if y[i] <= 0:
                continue
            pos = rr[0] + sub_row(y, i)
            fw, _a, _b = half_width(y, i, y[i] / 2)
            area, _a2, _b2 = lobe_area(y, i)
            rec[b + "_amp"][e] = y[i]
            rec[b + "_pos"][e] = (pos - L["U"]) / span
            rec[b + "_fw"][e] = fw
            rec[b + "_area"][e] = area * C.PITCH / 1000.0          # uA/mm^2 x mm
            tc = time_course(-X[e, rr[i], :], tm)
            for k, v in zip(("tpk", "rise", "decay", "tfw"), tc):
                rec[b + "_" + k][e] = v
        if mid.size:
            j = int(np.argmax(p[mid]))
            rec["mid_src"][e] = p[mid][j]
            rec["mid_src_pos"][e] = u[mid][j]
        rec["deep_amp"][e] = -np.min(p[band])
    df = pd.DataFrame(rec)
    df.insert(0, "lab", lab)
    df.insert(1, "ev", np.arange(n))
    df["t"] = np.asarray(r.times_s, float)
    df["type"] = typ
    for k in ("tC", "tU", "pC", "pU"):
        df[k] = E4[k + "|" + lab]
    df["hf"] = jb["hf"]
    df["rc_amp"] = jb["amp"]
    df["span_um"] = span * C.PITCH
    # each blade's sink relative to this mouse's own DS1 and DS2 sinks (0 = its DS2, 1 = its DS1)
    for b in ("up", "lo"):
        m1 = np.nanmedian(df.loc[typ == 1, b + "_pos"]) if (typ == 1).sum() >= 3 else np.nan
        m2 = np.nanmedian(df.loc[typ == 2, b + "_pos"]) if (typ == 2).sum() >= 3 else np.nan
        df[b + "_rel12"] = (df[b + "_pos"] - m2) / (m1 - m2) if np.isfinite(m1) and np.isfinite(m2) and m1 != m2 else np.nan
        sd2 = np.nanstd(df.loc[typ == 2, b + "_pos"]) if (typ == 2).sum() >= 5 else np.nan
        outward = -1.0 if b == "up" else 1.0                       # away from the other blade
        df[b + "_out_z2"] = outward * (df[b + "_pos"] - m2) / sd2 if np.isfinite(sd2) and sd2 > 0 else np.nan
    # ---- cells: raw crossings on the DS's own band
    M = np.load(os.path.join(MC, lab + "_mua.npz"))
    mt, mr = M["t"], M["row"].astype(int)
    keep = band[mr]
    tb = np.sort(mt[keep])
    T0 = df["t"].to_numpy()
    w = np.searchsorted(tb, T0 + HI) - np.searchsorted(tb, T0 + LO)
    bl = (np.searchsorted(tb, T0 + B1) - np.searchsorted(tb, T0 + B0)) * (HI - LO) / (B1 - B0)
    df["mua_w"], df["mua_b"] = w, bl
    df["mua_rec"] = np.log2((w + 1) / (bl.mean() + 1))
    # where the cells fire during the DS (excess crossings per contact, u-weighted)
    o = np.argsort(mt)
    st, sr = mt[o], mr[o]
    cen = np.full(n, np.nan)
    for e, t0 in enumerate(T0):
        a, b_ = np.searchsorted(st, t0 + LO), np.searchsorted(st, t0 + HI)
        rr = sr[a:b_]
        rr = rr[band[rr]]
        if rr.size >= 3:
            cen[e] = np.mean(u[rr])
    df["mua_u"] = cen
    edges = np.arange(-0.100, 0.1501, 0.001)
    H = np.zeros((n, edges.size - 1))
    for e, t0 in enumerate(T0):
        a, b_ = np.searchsorted(tb, t0 + edges[0]), np.searchsorted(tb, t0 + edges[-1])
        H[e] = np.histogram(tb[a:b_] - t0, edges)[0]
    psth["mua|" + lab] = H.astype(np.float32)
    # ---- Kilosort units, where sorted
    for k in ("ks_units", "ks_w", "ks_b", "ks_burst_w", "ks_burst_b", "ks_nunits_fire"):
        df[k] = np.nan
    if lab in K.SESS:
        s = K.Sort(lab, "nlx")
        ur = {q: (s.unit_row[q] - L["U"]) / span for q in s.units}
        uu = np.array([q for q in s.units if -0.6 <= ur[q] <= 1.6])
        sel = np.isin(s.clu, uu)
        tt, cc = s.t[sel], s.clu[sel]
        o = np.lexsort((tt, cc))
        tt2, cc2 = tt[o], cc[o]
        isi = np.r_[np.inf, np.diff(tt2)]
        isi[np.r_[True, cc2[1:] != cc2[:-1]]] = np.inf
        burst = isi < 0.006
        oo = np.argsort(tt2)
        ta, ca, ba = tt2[oo], cc2[oo], burst[oo]
        tbur = ta[ba]
        df["ks_units"] = uu.size
        df["ks_w"] = np.searchsorted(ta, T0 + HI) - np.searchsorted(ta, T0 + LO)
        df["ks_b"] = (np.searchsorted(ta, T0 + B1) - np.searchsorted(ta, T0 + B0)) * (HI - LO) / (B1 - B0)
        df["ks_burst_w"] = np.searchsorted(tbur, T0 + HI) - np.searchsorted(tbur, T0 + LO)
        df["ks_burst_b"] = (np.searchsorted(tbur, T0 + B1) - np.searchsorted(tbur, T0 + B0)) * (HI - LO) / (B1 - B0)
        nf = np.zeros(n)
        for e, t0 in enumerate(T0):
            a, b_ = np.searchsorted(ta, t0 + LO), np.searchsorted(ta, t0 + HI)
            nf[e] = np.unique(ca[a:b_]).size
        df["ks_nunits_fire"] = nf
        # per unit: DS1 and DS2 participation, and baseline chance of a spike in a window of the same length
        P1, P2, PB, BR = [], [], [], []
        for q in uu:
            tq = np.sort(tt[cc == q])
            win = (np.searchsorted(tq, T0 + HI) - np.searchsorted(tq, T0 + LO)) > 0
            rate = tq.size / max(s.dur, 1.0)
            PB.append(1 - np.exp(-rate * (HI - LO)))
            P1.append(win[typ == 1].mean() if (typ == 1).any() else np.nan)
            P2.append(win[typ == 2].mean() if (typ == 2).any() else np.nan)
            bq = ba[ca == q]
            BR.append(bq.mean() if bq.size else np.nan)
        psth["ks_units|" + lab] = np.array([uu, [ur[q] for q in uu], P1, P2, PB, BR], float)
        H2 = np.zeros((n, edges.size - 1))
        for e, t0 in enumerate(T0):
            a, b_ = np.searchsorted(ta, t0 + edges[0]), np.searchsorted(ta, t0 + edges[-1])
            H2[e] = np.histogram(ta[a:b_] - t0, edges)[0]
        psth["ks|" + lab] = H2.astype(np.float32)
    df["group"] = "CTL" if lab in CTL else "PTEN"
    df["subgroup"] = META[lab]["subgroup"]
    df["ko"] = META[lab]["ko"]
    df["dur_min"] = r.dur_min
    rows_out.append(df)
    psth["at0|" + lab] = at0.astype(np.float32)
    psth["u|" + lab] = u
    print("%-4s %3d DSs (DS1 %d, DS2 %d, DS3 %d) span %.0f um, units %s" % (
        lab, n, (typ == 1).sum(), (typ == 2).sum(), (typ == 3).sum(), span * C.PITCH,
        int(df["ks_units"].iloc[0]) if np.isfinite(df["ks_units"].iloc[0]) else "-"), flush=True)
ev = pd.concat(rows_out, ignore_index=True)
ev.to_pickle(os.path.join(D, "bat_events.pkl"))
psth["edges"] = np.arange(-0.100, 0.1501, 0.001)
np.savez_compressed(os.path.join(D, "bat_psth.npz"), **psth)
print("saved", ev.shape)
