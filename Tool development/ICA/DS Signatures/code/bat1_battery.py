"""BATTERY 1 (12-14). One number per mouse per measure, from bat0's events, and every lens on each:

  group     the story menus' generous tests (control / IED- / IED+, control / low / high KO, % knockout, PTEN vs control)
  either    are PTEN mice farther from the control center than controls are, in either direction? (robust z against
            the controls' median and MAD, each control left out of its own reference; Mann-Whitney and Welch on |z|;
            Brown-Forsythe and Fligner-Killeen on the values; generous = smallest P)
  single    each PTEN mouse alone against the 7 controls (Crawford & Howell 1998 single-case t, df 6)

  python bat1_battery.py   -> data/bat_permouse.csv, data/bat_results.csv
"""
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats as st
from scipy.stats import theilslopes

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bat_stats as S  # noqa: E402
import sinkpanel  # noqa: E402

D = os.path.join(os.path.dirname(HERE), "data")
EV = pd.read_pickle(os.path.join(D, "bat_events.pkl"))
PS = np.load(os.path.join(D, "bat_psth.npz"))
CTL = ["m26", "m61", "m60", "m59", "m22", "m21", "m2"]
PTEN = ["m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]
LABS = CTL + PTEN
MIN_N = 5                       # a type's per-mouse number needs at least this many events


def med(x, q=50):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    return float(np.percentile(x, q)) if x.size >= MIN_N else np.nan


def iqr_ratio(x):
    x = np.asarray(x, float)
    x = x[np.isfinite(x) & (x > 0)]
    if x.size < MIN_N:
        return np.nan
    return float((np.percentile(x, 75) - np.percentile(x, 25)) / np.median(x))


def auc(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    if a.size < 3 or b.size < 3:
        return np.nan
    return float(st.mannwhitneyu(b, a).statistic / (a.size * b.size))


VAL = {}          # measure -> {lab: value}
INFO = {}         # measure -> (family, words, unit, kind)


def put(name, family, words, unit, kind, fn):
    VAL[name] = {}
    INFO[name] = (family, words, unit, kind)
    for lab in LABS:
        try:
            v = fn(EV[EV.lab == lab], lab)
        except Exception:  # noqa: BLE001
            v = np.nan
        VAL[name][lab] = float(v) if v is not None and np.isfinite(v) else np.nan


SETS = {"all": lambda d: d, "DS1": lambda d: d[d.type == 1], "DS2": lambda d: d[d.type == 2]}

# ---------------------------------------------------------------- strength (sizes; log2 so "x control" reads evenly)
for s, f in SETS.items():
    for col, words in (("deep_amp", "deepest DS sink anywhere in the dentate (the poster's 6A number)"),
                       ("up_amp", "upper-blade sink peak"), ("lo_amp", "lower-blade sink peak"),
                       ("up_area", "upper-blade total sink (area of the sink lobe)"),
                       ("lo_area", "lower-blade total sink (area of the sink lobe)"),
                       ("mid_src", "source between the blades")):
        put("%s|%s|median" % (col, s), "strength", words + ", " + s, "uA/mm^2", "log",
            lambda d, lab, col=col, f=f: med(f(d)[col]))
        put("%s|%s|p90" % (col, s), "strength", words + ", " + s + ", the biggest 10% (90th percentile)", "uA/mm^2", "log",
            lambda d, lab, col=col, f=f: med(f(d)[col], 90))
        put("%s|%s|spread" % (col, s), "uniformity", words + ", " + s + ": spread from DS to DS (IQR / median)", "", "lin",
            lambda d, lab, col=col, f=f: iqr_ratio(f(d)[col]))
    put("total_area|%s|median" % s, "strength", "total sink, both blades, " + s, "uA/mm^2 x mm", "log",
        lambda d, lab, f=f: med(f(d).up_area + f(d).lo_area))
    put("balance|%s|median" % s, "place", "blade balance log2(lower / upper sink peak), " + s, "log2", "lin",
        lambda d, lab, f=f: med(np.log2(f(d).lo_amp / f(d).up_amp)))
    put("balance_area|%s|median" % s, "place", "blade balance log2(lower / upper total sink), " + s, "log2", "lin",
        lambda d, lab, f=f: med(np.log2(f(d).lo_area / f(d).up_area)))
    put("balance|%s|spread" % s, "place", "blade balance, spread from DS to DS (SD of log2 lower / upper), " + s, "log2",
        "lin", lambda d, lab, f=f: float(np.nanstd(np.log2(f(d).lo_amp / f(d).up_amp))) if len(f(d)) >= MIN_N else np.nan)
    put("srcsink|%s|median" % s, "strength", "source between the blades / mean of the two sink peaks, " + s, "ratio", "log",
        lambda d, lab, f=f: med(f(d).mid_src / ((f(d).up_amp + f(d).lo_amp) / 2)))
    # ---------------------------------------------------------------- shape, relative to the recording itself
    for b, bw in (("up", "upper"), ("lo", "lower")):
        put("%s_fw_u|%s|median" % (b, s), "shape", "%s-blade sink width at half peak, share of the sink-to-sink span, %s" % (bw, s),
            "u", "log", lambda d, lab, b=b, f=f: med(f(d)[b + "_fw"] / (f(d).span_um / 20.0)))
        put("%s_fw_um|%s|median" % (b, s), "adjustment", "%s-blade sink width at half peak in um (not used for stories), %s" % (bw, s),
            "um", "log", lambda d, lab, b=b, f=f: med(f(d)[b + "_fw"] * 20.0))
        put("%s_effw|%s|median" % (b, s), "shape", "%s-blade sink effective width (total / peak), share of span, %s" % (bw, s),
            "u", "log", lambda d, lab, b=b, f=f: med(f(d)[b + "_area"] / f(d)[b + "_amp"] * 1000 / f(d).span_um))
        put("%s_pos_sd|%s" % (b, s), "shape", "%s-blade sink depth, scatter from DS to DS (SD, share of span), %s" % (bw, s),
            "u", "log", lambda d, lab, b=b, f=f: float(np.nanstd(f(d)[b + "_pos"])) if len(f(d)) >= MIN_N else np.nan)
        for k, kw, un in (("rise", "10-90% rise", "ms"), ("decay", "90-10% decay", "ms"), ("tfw", "duration at half peak", "ms")):
            put("%s_%s|%s|median" % (b, k, s), "timing", "%s-blade sink %s, %s" % (bw, kw, s), un, "log",
                lambda d, lab, b=b, k=k, f=f: med(f(d)[b + "_" + k]))
    put("mid_src_pos|%s|median" % s, "shape", "where the source sits between the two sinks (0 upper, 1 lower), " + s, "u", "lin",
        lambda d, lab, f=f: med(f(d).mid_src_pos))
    put("lag|%s|median" % s, "timing", "lower-blade sink peak minus upper-blade, " + s, "ms", "lin",
        lambda d, lab, f=f: med(f(d).lo_tpk - f(d).up_tpk))
    put("lag|%s|spread" % s, "timing", "lower minus upper sink peak time, spread from DS to DS (SD), " + s, "ms", "log",
        lambda d, lab, f=f: float(np.nanstd(f(d).lo_tpk - f(d).up_tpk)) if len(f(d)) >= MIN_N else np.nan)
    # ---------------------------------------------------------------- fast power
    put("hf|%s|median" % s, "fast power", "fast (240-420 Hz) power at the DS, " + s, "dB", "lin", lambda d, lab, f=f: med(f(d).hf))
    # ---------------------------------------------------------------- cells
    put("mua_rec|%s|median" % s, "cells", "cell recruitment (crossings in the DS window over baseline, log2), " + s, "log2",
        "lin", lambda d, lab, f=f: med(f(d).mua_rec))
    put("mua_u|%s|median" % s, "cells", "where the cells fire during the DS (u; 0 upper sink, 1 lower sink), " + s, "u", "lin",
        lambda d, lab, f=f: med(f(d).mua_u))
    put("ks_burst_share|%s" % s, "cells", "share of the DS window's Kilosort spikes that are bursts, " + s, "share", "lin",
        lambda d, lab, f=f: float(f(d).ks_burst_w.sum() / max(f(d).ks_w.sum(), 1)) if len(f(d)) >= MIN_N and np.isfinite(f(d).ks_w).all() else np.nan)
    put("ks_burst_gain|%s" % s, "cells", "burst spikes per DS window over baseline (log2), " + s, "log2", "lin",
        lambda d, lab, f=f: float(np.log2((f(d).ks_burst_w.mean() + 1) / (f(d).ks_burst_b.mean() + 1))) if len(f(d)) >= MIN_N and np.isfinite(f(d).ks_w).all() else np.nan)
    put("ks_units_fire|%s" % s, "cells", "share of the dentate Kilosort units that fire in a DS window, " + s, "share", "lin",
        lambda d, lab, f=f: float((f(d).ks_nunits_fire / f(d).ks_units).median()) if len(f(d)) >= MIN_N and np.isfinite(f(d).ks_w).all() else np.nan)

# ---------------------------------------------------------------- types and their structure
put("n_rate", "types", "DSs per minute", "/min", "log", lambda d, lab: len(d) / d.dur_min.iloc[0])
put("ds1_rate", "types", "DS1s per minute", "/min", "lin", lambda d, lab: (d.type == 1).sum() / d.dur_min.iloc[0])
put("ds1_share", "types", "DS1 share of typed DSs", "share", "lin", lambda d, lab: (d.type == 1).sum() / max(((d.type == 1) | (d.type == 2)).sum(), 1))
put("ds3_share", "types", "DS3 (in between) share of DSs", "share", "lin", lambda d, lab: (d.type == 3).mean())
put("conflict", "types", "waveform and cells name different types (both confident)", "share", "lin",
    lambda d, lab: float((((d.tC == 1) | (d.tC == 2)) & ((d.tU == 1) | (d.tU == 2)) & (d.tC != d.tU)).sum()
                         / max((((d.tC == 1) | (d.tC == 2)) & ((d.tU == 1) | (d.tU == 2))).sum(), 1)))
put("conflict_ds1shape", "types", "DS1-shaped sinks the cells call DS2", "share", "lin",
    lambda d, lab: float(((d.tC == 1) & (d.tU == 2)).sum() / max(((d.tC == 1) | (d.tC == 2)).sum(), 1)))
put("agree_tC_tB", "types", "step 3 type = the sinks-only type", "share", "lin",
    lambda d, lab: float((d.tC == d.type).mean()))
for b, bw in (("up", "upper"), ("lo", "lower")):
    put("%s_offset12" % b, "types", "%s blade: DS1 sink beyond DS2 sink, outward, share of span" % bw, "u", "lin",
        lambda d, lab, b=b: ((-1 if b == "up" else 1) * (np.nanmedian(d[d.type == 1][b + "_pos"]) - np.nanmedian(d[d.type == 2][b + "_pos"])))
        if (d.type == 1).sum() >= 3 else np.nan)
    put("%s_auc12" % b, "types", "%s blade: DS1 and DS2 sink depths apart (AUC, 1 = no overlap)" % bw, "AUC", "lin",
        lambda d, lab, b=b: (lambda a: max(a, 1 - a))(auc(d[d.type == 2][b + "_pos"], d[d.type == 1][b + "_pos"])) if (d.type == 1).sum() >= 3 else np.nan)
    put("%s_ds2_out" % b, "types", "%s blade: DS2s whose sink reaches 2 SD outward of the mouse's own DS2s" % bw, "share", "lin",
        lambda d, lab, b=b: float((d[d.type == 2][b + "_out_z2"] > 2).mean()))
put("discord", "types", "DSs whose blades disagree (one blade at its own DS1 depth, the other at its DS2 depth)", "share", "lin",
    lambda d, lab: float((((d.up_rel12 >= 0.5) & (d.lo_rel12 < 0.5)) | ((d.up_rel12 < 0.5) & (d.lo_rel12 >= 0.5)))[d.up_rel12.notna() & d.lo_rel12.notna()].mean())
    if (d.type == 1).sum() >= 3 else np.nan)
put("discord_upDS1", "types", "DSs at DS1 depth on the upper blade only", "share", "lin",
    lambda d, lab: float(((d.up_rel12 >= 0.5) & (d.lo_rel12 < 0.5))[d.up_rel12.notna() & d.lo_rel12.notna()].mean()) if (d.type == 1).sum() >= 3 else np.nan)
put("discord_loDS1", "types", "DSs at DS1 depth on the lower blade only", "share", "lin",
    lambda d, lab: float(((d.up_rel12 < 0.5) & (d.lo_rel12 >= 0.5))[d.up_rel12.notna() & d.lo_rel12.notna()].mean()) if (d.type == 1).sum() >= 3 else np.nan)


def sep(d, lab):
    at0 = PS["at0|" + lab].astype(float)
    u = PS["u|" + lab]
    rows = np.flatnonzero((u >= -0.6) & (u <= 1.6))
    v = sinkpanel.index_of(at0, d.type.to_numpy(), rows)
    return np.nan if v is None else v


put("separation", "types", "DS1-DS2 separation index (step 3; 1 = no overlap)", "index", "lin", sep)
put("cells_auc12", "cells", "cells tell DS1 from DS2 (AUC of recruitment, 1 = every DS1 quieter)", "AUC", "lin",
    lambda d, lab: auc(d[d.type == 1].mua_rec, d[d.type == 2].mua_rec) if (d.type == 1).sum() >= 3 else np.nan)
put("cells_d12", "cells", "DS2 minus DS1 recruitment (log2)", "log2", "lin",
    lambda d, lab: (np.nanmedian(d[d.type == 2].mua_rec) - np.nanmedian(d[d.type == 1].mua_rec)) if (d.type == 1).sum() >= 3 else np.nan)
put("ks_burst_d12", "cells", "DS2 minus DS1 burst share", "share", "lin",
    lambda d, lab: (d[d.type == 2].ks_burst_w.sum() / max(d[d.type == 2].ks_w.sum(), 1) - d[d.type == 1].ks_burst_w.sum() / max(d[d.type == 1].ks_w.sum(), 1))
    if (d.type == 1).sum() >= 3 and np.isfinite(d.ks_w).all() else np.nan)


def gain(y, x):
    ok = np.isfinite(y) & np.isfinite(x)
    if ok.sum() < 10:
        return np.nan
    return theilslopes(y[ok], x[ok])[0]


put("mua_gain", "cells", "recruitment per doubling of the DS sink (Theil-Sen slope within the mouse)", "log2/doubling", "lin",
    lambda d, lab: gain(d.mua_rec.to_numpy(), np.log2(d.deep_amp.to_numpy())))
put("hf_gain", "fast power", "fast power per doubling of the DS sink (Theil-Sen within the mouse)", "dB/doubling", "lin",
    lambda d, lab: gain(d.hf.to_numpy(), np.log2(d.deep_amp.to_numpy())))
REF = np.nanmean([np.nanmedian(EV[EV.lab == l].deep_amp) for l in CTL])


def hf_std(d, lab, col="deep_amp", ref=None):
    x = np.log2(d[col].to_numpy() / (ref or REF))
    y = d.hf.to_numpy()
    ok = np.isfinite(x) & np.isfinite(y)
    sl = theilslopes(y[ok], x[ok])[0]
    return float(np.median((y - sl * x)[ok]))


put("hf_std|all", "fast power", "fast power for a standard sink (the poster's 6B number)", "dB", "lin", hf_std)
for b in ("up", "lo"):
    rb = np.nanmean([np.nanmedian(EV[EV.lab == l][b + "_amp"]) for l in CTL])
    put("hf_std_%s|all" % b, "fast power", "fast power for a standard %s-blade sink" % ("upper" if b == "up" else "lower"), "dB", "lin",
        lambda d, lab, b=b, rb=rb: hf_std(d, lab, b + "_amp", rb))

# ---------------------------------------------------------------- firing around the DS (population PSTH)
E = PS["edges"]
cen = (E[:-1] + E[1:]) / 2 * 1000


def psth_numbers(lab, key, sel=None):
    if key + "|" + lab not in PS.files:
        return [np.nan] * 4
    H = PS[key + "|" + lab].astype(float)
    if sel is not None:
        H = H[sel]
    if H.shape[0] < MIN_N:
        return [np.nan] * 4
    m = H.mean(0)
    base = m[(cen >= -100) & (cen < -50)].mean()
    pre = m[(cen >= -30) & (cen < -5)].mean()
    w = (cen >= -20) & (cen <= 40)
    i = int(np.argmax(np.where(w, m, -np.inf)))
    pk = m[i]
    half = base + (pk - base) / 2
    a = i
    while a > 0 and m[a - 1] >= half:
        a -= 1
    b = i
    while b < m.size - 1 and m[b + 1] >= half:
        b += 1
    return [cen[i], (b - a + 1) * 1.0, np.log2((pk + 1e-3) / (base + 1e-3)), np.log2((pre + 1e-3) / (base + 1e-3))]


for key, kw in (("mua", "crossings"), ("ks", "Kilosort spikes")):
    for s in ("all", "DS1", "DS2"):
        for k, (nm, words, un) in enumerate((("lat", "time of peak firing after the DS peak", "ms"), ("dur", "firing burst duration (width at half height)", "ms"),
                                             ("peak", "peak firing over baseline (log2)", "log2"), ("pre", "firing in the 30 ms before the DS over baseline (log2)", "log2"))):
            put("%s_psth_%s|%s" % (key, nm, s), "cells", "%s: %s, %s" % (kw, words, s), un, "lin",
                lambda d, lab, key=key, k=k, s=s: psth_numbers(lab, key, None if s == "all" else (d.type == (1 if s == "DS1" else 2)).to_numpy())[k])

# ---------------------------------------------------------------- Kilosort units: participation
for s, c, t in (("DS1", 2, 1), ("DS2", 3, 2)):
    put("unit_part|%s" % s, "cells", "median dentate unit: chance of a spike in a %s window minus its baseline chance" % s, "share", "lin",
        lambda d, lab, c=c, t=t: float(np.nanmedian(PS["ks_units|" + lab][c] - PS["ks_units|" + lab][4]))
        if "ks_units|" + lab in PS.files and (d.type == t).sum() >= MIN_N else np.nan)
put("units_per_100um", "cells", "dentate Kilosort units per 100 um of probe inside u -0.6..1.6", "n", "lin",
    lambda d, lab: d.ks_units.iloc[0] / (2.2 * d.span_um.iloc[0] / 100.0))


# ---------------------------------------------------------------- shape in the mouse's own frame (u), against the controls'
UG = np.linspace(-0.6, 1.6, 45)


def uprof(lab):
    at0 = PS["at0|" + lab].astype(float)
    u = PS["u|" + lab]
    o = np.argsort(u)
    P = np.array([np.interp(UG, u[o], a[o], left=np.nan, right=np.nan) for a in at0])
    return P / np.linalg.norm(np.nan_to_num(P), axis=1, keepdims=True)


UP = {lab: uprof(lab) for lab in LABS}
TY = {lab: EV[EV.lab == lab].type.to_numpy() for lab in LABS}


def ucos(P, T):
    ok = ~np.isnan(P) & ~np.isnan(T)[None, :]
    A = np.where(ok, P, 0.0); B = np.where(ok, T[None, :], 0.0)
    return (A * B).sum(1) / np.maximum(np.linalg.norm(A, axis=1) * np.linalg.norm(B, axis=1), 1e-12)


def utpl(labs, c):
    return np.nanmean([np.nanmean(UP[l][TY[l] == c], axis=0) for l in labs if (TY[l] == c).sum() >= 3], axis=0)


UCOS = {}
for lab in LABS:
    ref = [q for q in CTL if q != lab]
    tp = {1: utpl(ref, 1), 2: utpl(ref, 2)}
    t = TY[lab]
    cc = np.full(t.size, np.nan)
    for c in (1, 2):
        cc[t == c] = ucos(UP[lab][t == c], tp[c])
    cc[t == 3] = np.maximum(ucos(UP[lab][t == 3], tp[1]), ucos(UP[lab][t == 3], tp[2]))
    UCOS[lab] = cc
FLOOR_U = float(np.nanpercentile(np.concatenate([UCOS[l][TY[l] == 2] for l in CTL]), 5))
np.savez_compressed(os.path.join(D, "bat_ucos.npz"), floor=FLOOR_U, grid=UG, **{"cos|" + l: UCOS[l] for l in LABS},
                    **{"tpl2|" + l: utpl([q for q in CTL if q != l], 2) for l in LABS},
                    **{"tpl1|" + l: utpl([q for q in CTL if q != l], 1) for l in LABS})
put("ushape_match|DS2", "shape", "DS2 depth profile in the mouse's own frame: match to the other controls' DS2 (cosine)", "cos", "lin",
    lambda d, lab: med(UCOS[lab][TY[lab] == 2]))
put("ushape_odd", "shape", "DSs whose own-frame profile matches the controls' worse than 95% of control DS2s do", "share", "lin",
    lambda d, lab: float(np.mean(UCOS[lab][(TY[lab] == 1) | (TY[lab] == 2)] < FLOOR_U)))


# ---------------------------------------------------------------- sequence
def ieis(d):
    t = np.sort(d.t.to_numpy())
    return np.diff(t)


put("iei_cv", "sequence", "irregularity of the intervals between DSs (CV)", "CV", "lin", lambda d, lab: float(np.std(ieis(d)) / np.mean(ieis(d))))
put("doublets", "sequence", "DSs within 0.5 s of the previous DS", "share", "lin", lambda d, lab: float(np.mean(ieis(d) < 0.5)))
put("iei_median", "sequence", "median interval between DSs", "s", "log", lambda d, lab: float(np.median(ieis(d))))


def ds1_after_ds2(d, lab):
    d = d.sort_values("t")
    t = d.type.to_numpy()
    keep = (t == 1) | (t == 2)
    t = t[keep]
    if (t == 1).sum() < MIN_N:
        return np.nan
    obs = np.mean(t[1:][t[:-1] == 1] == 1) if (t[:-1] == 1).sum() else np.nan
    return obs / np.mean(t == 1)


put("ds1_clustering", "sequence", "a DS1 followed by another DS1, over chance", "ratio", "log", ds1_after_ds2)


# ---------------------------------------------------------------- giant DSs: share beyond the controls' own 95th percentile
def pooled_q(col, labs, q=95):
    """the q-th percentile of the controls' DSs, each control weighted equally (pooled ECDF)."""
    xs = [EV[(EV.lab == l)][col].dropna().to_numpy() for l in labs]
    allx = np.concatenate(xs)
    w = np.concatenate([np.full(x.size, 1.0 / x.size) for x in xs])
    o = np.argsort(allx)
    cw = np.cumsum(w[o]) / w.sum()
    return float(allx[o][np.searchsorted(cw, q / 100.0)])


for col, words in (("deep_amp", "deepest sink"), ("up_amp", "upper-blade sink"), ("lo_amp", "lower-blade sink"),
                   ("up_area", "upper-blade total sink"), ("lo_area", "lower-blade total sink")):
    put("giant|%s" % col, "strength", "DSs whose %s is beyond 95%% of the controls' DSs (each control weighted equally)" % words,
        "share", "lin", lambda d, lab, col=col: float(np.mean(d[col].to_numpy() > pooled_q(col, [q for q in CTL if q != lab]))))
    put("tiny|%s" % col, "strength", "DSs whose %s is below 95%% of the controls' DSs" % words,
        "share", "lin", lambda d, lab, col=col: float(np.mean(d[col].to_numpy() < pooled_q(col, [q for q in CTL if q != lab], 5))))
put("unit_recruited|DS2", "cells", "share of dentate units with a spike in 2x their baseline chance of DS2 windows", "share", "lin",
    lambda d, lab: float(np.mean(PS["ks_units|" + lab][3] >= 2 * PS["ks_units|" + lab][4])) if "ks_units|" + lab in PS.files else np.nan)
put("unit_burstiness", "cells", "median dentate unit's share of spikes in bursts (whole session)", "share", "lin",
    lambda d, lab: float(np.nanmedian(PS["ks_units|" + lab][5])) if "ks_units|" + lab in PS.files else np.nan)
put("n_units", "cells", "dentate Kilosort units", "n", "lin", lambda d, lab: d.ks_units.iloc[0])
put("span_um", "adjustment", "the recording's own sink-to-sink span (um), the ruler for every unitless depth", "um", "log",
    lambda d, lab: d.span_um.iloc[0])


# ================================================================ lenses
def either(vals):
    c = np.array([vals[l] for l in CTL if np.isfinite(vals[l])])
    p = np.array([vals[l] for l in PTEN if np.isfinite(vals[l])])
    if c.size < 4 or p.size < 4:
        return dict(p=np.nan)
    def rz(x, ref):
        m = np.median(ref)
        s = 1.4826 * np.median(np.abs(ref - m))
        s = s if s > 0 else np.std(ref, ddof=1)
        return np.abs(x - m) / s if s > 0 else np.nan
    cl = [l for l in CTL if np.isfinite(vals[l])]
    zc = np.array([rz(vals[l], np.array([vals[q] for q in cl if q != l])) for l in cl])
    zp = rz(p, c)
    ps = {}
    try:
        ps["MW |z|"] = st.mannwhitneyu(zp, zc, alternative="greater").pvalue
    except Exception:  # noqa: BLE001
        pass
    try:
        t = st.ttest_ind(zp, zc, equal_var=False)
        ps["Welch |z|"] = t.pvalue / 2 if t.statistic > 0 else 1 - t.pvalue / 2
    except Exception:  # noqa: BLE001
        pass
    if np.var(p, ddof=1) > np.var(c, ddof=1):            # one-sided: PTEN MORE spread than controls, never less
        ps["Brown-Forsythe"] = st.levene(p, c, center="median").pvalue / 2
        ps["Fligner"] = st.fligner(p, c).pvalue / 2
    ps = {k: v for k, v in ps.items() if np.isfinite(v)}
    if not ps:
        return dict(p=np.nan)
    k = min(ps, key=ps.get)
    return dict(p=float(ps[k]), test=k, z_pten=float(np.median(zp)), z_ctl=float(np.median(zc)),
                spread_ratio=float(np.std(p, ddof=1) / np.std(c, ddof=1)) if np.std(c, ddof=1) > 0 else np.nan)


def single(vals):
    c = np.array([vals[l] for l in CTL if np.isfinite(vals[l])])
    out = {}
    if c.size < 4:
        return out
    n = c.size
    m, s = c.mean(), c.std(ddof=1)
    for l in PTEN:
        x = vals[l]
        if not np.isfinite(x) or s <= 0:
            continue
        t = (x - m) / (s * np.sqrt((n + 1) / n))
        out[l] = (float(t), float(2 * st.t.sf(abs(t), n - 1)))
    return out


per = pd.DataFrame(VAL)
per.index.name = "mouse"
per.to_csv(os.path.join(D, "bat_permouse.csv"))
rows = []
for name, vals in VAL.items():
    fam, words, unit, kind = INFO[name]
    v = {l: (np.log2(x) if kind == "log" and np.isfinite(x) and x > 0 else (np.nan if kind == "log" else x)) for l, x in vals.items()}
    T = {r_["contrast"]: r_ for r_ in S.contrasts(v)}
    E2 = either(v)
    SG = single(v)
    sig = {l: tp for l, tp in SG.items() if tp[1] < 0.05}
    row = dict(measure=name, family=fam, words=words, unit=unit, scale=kind,
               n_ctl=int(np.isfinite([vals[l] for l in CTL]).sum()), n_pten=int(np.isfinite([vals[l] for l in PTEN]).sum()),
               ctl_median=float(np.nanmedian([vals[l] for l in CTL])), pten_median=float(np.nanmedian([vals[l] for l in PTEN])),
               either_p=E2.get("p"), either_test=E2.get("test"), either_spread_ratio=E2.get("spread_ratio"),
               single_n=len(sig), single_up=" ".join(l for l in sig if sig[l][0] > 0),
               single_down=" ".join(l for l in sig if sig[l][0] < 0))
    for cid in ("PTEN_vs_CTL", "IEDneg_vs_CTL", "IEDpos_vs_CTL", "IEDpos_vs_IEDneg", "IED3", "lowKO_vs_CTL", "highKO_vs_CTL",
                "highKO_vs_lowKO", "KO3", "KO_dose_all", "KO_dose_PTEN"):
        row[cid + "_p"] = T.get(cid, {}).get("p", np.nan)
        row[cid + "_effect"] = T.get(cid, {}).get("effect", np.nan)
    row["best_group_p"] = np.nanmin([row[c + "_p"] for c in ("PTEN_vs_CTL", "IEDneg_vs_CTL", "IEDpos_vs_CTL", "IEDpos_vs_IEDneg",
                                                              "IED3", "lowKO_vs_CTL", "highKO_vs_CTL", "KO3", "KO_dose_PTEN")] + [1.0])
    for l in PTEN:
        row["ch_" + l] = SG.get(l, (np.nan, np.nan))[1]
        row["t_" + l] = SG.get(l, (np.nan, np.nan))[0]
    rows.append(row)
res = pd.DataFrame(rows)
res.to_csv(os.path.join(D, "bat_results.csv"), index=False)
print("%d measures" % len(res))
for col, lab_ in (("PTEN_vs_CTL_p", "PTEN vs control"), ("either_p", "either direction"), ("best_group_p", "best group lens")):
    print("\nTop 25 by %s" % lab_)
    t = res.sort_values(col).head(25)
    for _, r_ in t.iterrows():
        print("  %-28s %-8s P %.4f | PTEN vs CTL %.3g | either %.3g | single %d (+%s / -%s) | ctl %.3g pten %.3g" % (
            r_.measure, r_.family, r_[col], r_.PTEN_vs_CTL_p, r_.either_p if r_.either_p == r_.either_p else np.nan, r_.single_n,
            r_.single_up, r_.single_down, r_.ctl_median, r_.pten_median))
