"""WHAT SETS UP AN IED, section 2 (12-22): the dentate's firing 2 to 1 s before the event.

  python ki12_window_compute.py -> IED Forms/data/ki_window.json, %LOCALAPPDATA%/Jarvis/ki/window_curves.npz

Questions
1  In the IED+ mice, 2 to 1 s before the event: is the dentate's firing higher, or more variable, before IEDs than
   before DSs?
2  The same window in WT and IED+: before WT DSs against before IED+ IEDs (and, for reference, IED+ DSs).

Data: the 25 ms bins of all dentate units pooled (ki1_extract's cells_dg = the bin's rate / the session's rate). The
bins are whole spike counts divided by one constant per mouse; the smallest non-zero value is one spike, so the counts
are recovered exactly. Window: the 40 bins centered at -2.000 ... -1.025 s (-2.0125 to -1.0125 s).
Measures per event
  rate      log2 of the window's mean rate against the session (offset 0.1, as fire1s): 0 = the session's rate
  fano      log2 of variance / mean of the 40 bin counts (0 = Poisson; above 0 = firing that comes in surges)
  fano_adj  fano beyond what the rate predicts (within mouse, fitted on the mouse's DSs); question 1 only
  cv        SD / mean of the 40 bin counts
Variability across events: per mouse, the SD of `rate` among its IEDs and among its DSs.
Tests
  1  within mouse: mean IED minus mean DS per mouse; P from shuffling IED/DS labels within each mouse (20,000 times),
     the five mice weighted the same. Across-event SD: log ratio IED/DS per mouse, same shuffle.
  2  between mice: one value per mouse (7 WT, 5 IED+); exact permutation over all 792 splits of the 12 mice, and
     Mann-Whitney. Nothing corrected (exploratory).
Curves: the plain 3 s averages before WT DSs (all, and with both sinks above the WT mouse's median DS) for page 4c a.
"""
import itertools
import json
import os

import numpy as np
import pandas as pd
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
NPERM = 20000
rng = np.random.default_rng(12)

E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
E["pos"] = E.groupby("lab").cumcount().to_numpy()
TR = {lab: np.load(os.path.join(TRD, "%s_traces.npz" % lab)) for lab in IEDP + CTL}
T = TR["m13"]["t"]
W = (T >= -2.0 - 1e-9) & (T <= -1.025 + 1e-9)
assert W.sum() == 40
UNIT, RATE = {}, {}
for lab in IEDP + CTL:
    c = TR[lab]["cells_dg"].astype(float)
    UNIT[lab] = float(c[c > 0].min())
    RATE[lab] = 1.0 / (UNIT[lab] * 0.025)                 # pooled dentate spikes per second in the session
    assert np.abs(c / UNIT[lab] - np.round(c / UNIT[lab])).max() < 1e-3

S = E[((E.grp == "ied") & E.kind.isin(["IED", "DS"])) | ((E.grp == "ctl") & (E.kind == "DS"))].copy()
S["set"] = np.where(S.grp == "ctl", "WT DS", np.where(S.kind == "IED", "IED+ IED", "IED+ DS"))
rows = []
for lab, p in zip(S.lab, S.pos):
    c = TR[lab]["cells_dg"][p].astype(float)
    n = np.round(c[W] / UNIT[lab])
    m = n.mean()
    rows.append((np.log2((c[W].mean() + 0.1) / 1.1), np.log2(n.var(ddof=1) / m) if m > 0 else np.nan,
                 n.std(ddof=1) / m if m > 0 else np.nan, n.sum()))
S[["rate", "fano", "cv", "spikes"]] = np.array(rows)
med = S[S.kind == "DS"].groupby("lab")[["up_in", "lo_in"]].median()
S["big"] = (S.up_in > S.lab.map(med.up_in)) & (S.lo_in > S.lab.map(med.lo_in))
# fano beyond the rate: within each mouse, log2 Fano regressed on the rate over the mouse's DSs; the residual
for lab in S.lab.unique():
    q = S[(S.lab == lab) & (S.kind == "DS")].dropna(subset=["fano"])
    b = np.polyfit(q.rate, q.fano, 1)
    S.loc[S.lab == lab, "fano_adj"] = S.loc[S.lab == lab, "fano"] - np.polyval(b, S.loc[S.lab == lab, "rate"])
    OUT_SLOPE = OUT_SLOPE if "OUT_SLOPE" in dir() else {}
    OUT_SLOPE[lab] = float(b[0])
MEAS = ["rate", "fano", "cv", "fano_adj"]
OUT = {"n": S.groupby("set").size().to_dict(), "pooled_rate_hz": RATE, "window": [-2.0125, -1.0125],
       "fano_rate_slope": OUT_SLOPE, "n_spikes_median": {s: float(v) for s, v in S.groupby("set").spikes.median().items()}}


def q1(s):
    """IED minus DS within each IED+ mouse; shuffled labels within mouse."""
    res = {}
    g = {lab: s[s.lab == lab] for lab in IEDP}
    for m in MEAS + ["sd_rate"]:
        per, null = {}, np.zeros(NPERM)
        for lab in IEDP:
            q = g[lab].dropna(subset=["rate", "fano"])
            y = (q.kind == "IED").to_numpy()
            x = q["rate" if m == "sd_rate" else m].to_numpy()
            if m == "sd_rate":
                stat = lambda yy: np.log2(x[yy].std(ddof=1) / x[~yy].std(ddof=1))   # noqa: E731
            else:
                stat = lambda yy: x[yy].mean() - x[~yy].mean()                       # noqa: E731
            per[lab] = float(stat(y))
            for i in range(NPERM):
                null[i] += stat(rng.permutation(y)) / len(IEDP)
        obs = float(np.mean(list(per.values())))
        res[m] = {"per_mouse": per, "mean": obs, "mice_up": int(sum(v > 0 for v in per.values())),
                  "p": float((np.sum(np.abs(null) >= abs(obs)) + 1) / (NPERM + 1))}
        if m != "sd_rate":
            res[m]["ied"] = {lab: float(g[lab][g[lab].kind == "IED"][m].mean()) for lab in IEDP}
            res[m]["ds"] = {lab: float(g[lab][g[lab].kind == "DS"][m].mean()) for lab in IEDP}
        else:
            res[m]["ied"] = {lab: float(g[lab][g[lab].kind == "IED"].rate.std(ddof=1)) for lab in IEDP}
            res[m]["ds"] = {lab: float(g[lab][g[lab].kind == "DS"].rate.std(ddof=1)) for lab in IEDP}
    return res


def mouse_vals(s, setname, m):
    q = s[s.set == setname]
    if m == "sd_rate":
        return q.groupby("lab").rate.std(ddof=1)
    return q.groupby("lab")[m].mean()


def between(a, b):
    """a, b: one value per mouse. Exact permutation over all splits; Mann-Whitney."""
    v = np.r_[a, b]
    obs = a.mean() - b.mean()
    null = [v[list(ix)].mean() - np.delete(v, list(ix)).mean() for ix in itertools.combinations(range(len(v)), len(a))]
    null = np.array(null)
    return {"diff": float(obs), "p_perm": float(np.mean(np.abs(null) >= abs(obs) - 1e-12)),
            "p_mw": float(st.mannwhitneyu(a, b, alternative="two-sided").pvalue), "n_splits": len(null)}


for setname, s in (("all", S), ("big", S[S.big])):
    r = {"n": s.groupby("set").size().to_dict(), "q1": q1(s[s.grp == "ied"]), "q2": {}}
    for m in MEAS + ["sd_rate"]:
        wt = mouse_vals(s, "WT DS", m).reindex(CTL)
        ied = mouse_vals(s, "IED+ IED", m).reindex(IEDP)
        ids = mouse_vals(s, "IED+ DS", m).reindex(IEDP)
        r["q2"][m] = {"wt_ds": wt.to_dict(), "iedp_ied": ied.to_dict(), "iedp_ds": ids.to_dict(),
                      "ied_vs_wt": between(ied.to_numpy(), wt.to_numpy()),
                      "iedds_vs_wt": between(ids.to_numpy(), wt.to_numpy())}
    OUT[setname] = r
    print("== %s" % setname, r["n"])
    for m, v in r["q1"].items():
        print("  Q1 %-8s IED-DS %+.3f  %d/5 up  P %.4f  %s" % (m, v["mean"], v["mice_up"], v["p"],
                                                             {k: round(x, 3) for k, x in v["per_mouse"].items()}))
    for m, v in r["q2"].items():
        a, b = v["ied_vs_wt"], v["iedds_vs_wt"]
        print("  Q2 %-8s IED+IED - WT %+.3f P %.3f (MW %.3f) | IED+DS - WT %+.3f P %.3f | WT %s" % (
            m, a["diff"], a["p_perm"], a["p_mw"], b["diff"], b["p_perm"],
            {k: round(x, 3) for k, x in v["wt_ds"].items()}))

# the 3 s curves before WT DSs, for page 4c a (mean of each WT mouse, as the IED+ lines)
CURVES = {"t": T}
for setname, s in (("all", S), ("big", S[S.big])):
    q = s[s.set == "WT DS"]
    CURVES["%s|trace|WT" % setname] = np.array([
        np.nanmean(np.log2(np.array([TR[lab]["cells_dg"][p].astype(float) for p in q[q.lab == lab].pos]) + 0.25), axis=0)
        for lab in CTL])
    # every event's window values, for the distributions on page 4e
    for st_ in ("WT DS", "IED+ DS", "IED+ IED"):
        qq = s[s.set == st_]
        for m in MEAS:
            CURVES["%s|ev|%s|%s" % (setname, st_, m)] = qq[m].to_numpy(float)
        CURVES["%s|evlab|%s" % (setname, st_)] = qq.lab.to_numpy().astype("U4")
json.dump(OUT, open(os.path.join(DATA, "ki_window.json"), "w"), indent=1)
np.savez_compressed(os.path.join(TRD, "window_curves.npz"), **CURVES)
print("written")
