"""INPUT/OUTPUT WITH FIRING (12-23), and the P values for the MUA time course (MUA report page 2a).

A  The circuit figure (v6 page 3) with firing as the output instead of fast power. DSs only, each mouse: firing in the
   event (the three 25 ms bins around the peak, -37.5 to +37.5 ms) against the sink (up_in, lo_in: x the recording's
   own noise), a least-squares line, read at the WT median sink; as in ki6 the reading is expressed against the median
   WT mouse. Outputs: sorted units (rate / session rate, log2) and the multi-unit count (crossings / session rate,
   log2); fast power (up_hf, log10) reproduced as the reference. WT (7) against IED+ (5): exact Mann-Whitney and exact
   split permutation. Then, inside each IED+ mouse, IEDs + BTs (and IEDs) against that mouse's DS line: mean residual
   (output above the DS line at the event's own sink), per mouse, sign-flip over the 5 mice.
B  Page 2a: E1 (500-300 ms) P values. IEDs + BTs vs IED+ DSs: within mouse (from ki_mua_sum.json). IEDs + BTs vs WT
   DSs and IED+ DSs vs WT DSs: different mice, so one value per mouse (log2 of the mean count ratio over E1, as the
   curve), exact split permutation (792) and Mann-Whitney; all contacts, upper, lower.

  python ki33_io_units.py -> IED Forms/data/ki_io_units.json
"""
import itertools
import json
import os

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
T = np.load(os.path.join(TRD, "m13_traces.npz"))["t"]


def tsel(a, b):
    return (T >= a - 1e-9) & (T < b - 1e-9)


PK = tsel(-0.0375, 0.0375)
E1 = tsel(-0.5, -0.3)
rows = []
LV = {}
for lab in IEDP + CTL:
    z = np.load(os.path.join(TRD, "%s_mua.npz" % lab))
    q = E[E.lab == lab].reset_index(drop=True)
    cells = np.load(os.path.join(TRD, "%s_traces.npz" % lab))["cells_dg"].astype(float)
    rr, mid = z["rows"], int(z["mid"])
    cr = np.nan_to_num(z["cross"])
    for part, s in (("all", np.ones(len(rr), bool)), ("up", rr < mid), ("lo", rr >= mid)):
        ratio = cr[:, s].sum(axis=1) / float(z["rate"][s].sum() * 0.025)
        for grp, ev in (("ds", q.kind.to_numpy() == "DS"), ("tg", q.kind.isin(["IED", "BT"]).to_numpy())):
            if ev.sum():
                LV[(lab, part, grp)] = float(np.log2(ratio[ev][:, E1].mean()))
        if part == "all":
            q["mua_pk"] = np.log2(ratio[:, PK].mean(axis=1) + 0.05)
    q["units_pk"] = np.log2(cells[:, PK].mean(axis=1) + 0.25)
    rows.append(q)
Q = pd.concat(rows, ignore_index=True)
OUT = {"A": {}, "B": {}}


def exact_split(a, b):
    allv = np.array(a + b, float)
    obs = np.mean(b) - np.mean(a)
    null = []
    for ii in itertools.combinations(range(len(allv)), len(b)):
        m = np.zeros(len(allv), bool)
        m[list(ii)] = True
        null.append(allv[m].mean() - allv[~m].mean())
    return float(obs), float(np.mean(np.abs(np.array(null)) >= abs(obs) - 1e-12))


def signflip(d):
    d = np.asarray(d, float)
    null = [np.mean(d * np.array(s)) for s in itertools.product([1, -1], repeat=len(d))]
    return float(np.mean(np.abs(null) >= abs(d.mean()) - 1e-12))


# ------------------------------------------------------------------------------------------------- A
for xc in ("up_in", "lo_in"):
    xref = float(Q[(Q.grp == "ctl") & (Q.kind == "DS")][xc].median())
    for yc, unit in (("units_pk", "log2"), ("mua_pk", "log2"), ("up_hf" if xc == "up_in" else "lo_hf", "log10")):
        G, fits, res = {}, {}, {}
        for lab in CTL + IEDP:
            q = Q[(Q.lab == lab) & (Q.kind == "DS")]
            ok = np.isfinite(q[yc]) & np.isfinite(q[xc])
            b = np.polyfit(q[xc][ok], q[yc][ok], 1)
            G[lab] = float(np.polyval(b, xref))
            fits[lab] = {"b": [float(v) for v in b], "x5": float(np.percentile(q[xc], 5)),
                         "x95": float(np.percentile(q[xc], 95))}
            if lab in IEDP:
                for tk, kinds in (("tg", ["IED", "BT"]), ("ied", ["IED"])):
                    qt = Q[(Q.lab == lab) & Q.kind.isin(kinds)]
                    okt = np.isfinite(qt[yc]) & np.isfinite(qt[xc])
                    res.setdefault(tk, {})[lab] = float((qt[yc][okt] - np.polyval(b, qt[xc][okt])).mean())
        wmed = float(np.median([G[l] for l in CTL]))
        G = {l: v - wmed for l, v in G.items()}
        a, bb = [G[l] for l in CTL], [G[l] for l in IEDP]
        diff, p_perm = exact_split(a, bb)
        mw = mannwhitneyu(bb, a, alternative="two-sided", method="exact")
        slope = {l: fits[l]["b"][0] for l in CTL + IEDP}
        mws = mannwhitneyu([slope[l] for l in IEDP], [slope[l] for l in CTL], alternative="two-sided", method="exact")
        k = "%s|%s" % (xc, yc)
        OUT["A"][k] = {"unit": unit, "xref": xref, "gain": G, "fits": fits, "diff": diff, "p_perm": p_perm,
                       "p_mw": float(mw.pvalue), "separated": bool(min(bb) > max(a)),
                       "n_ied_above_all_wt": int(sum(v > max(a) for v in bb)), "slope_p_mw": float(mws.pvalue),
                       "resid": {tk: {"per_mouse": v, "mean": float(np.mean(list(v.values()))),
                                      "up": int(sum(x > 0 for x in v.values())), "p": signflip(list(v.values()))}
                                 for tk, v in res.items()}}
        mult = 2 if unit == "log2" else 10
        print("%-6s %-9s gain x: WT %s | IED+ %s | P perm %.4f MW %.4f, IED+ above all WT %d/5, slope P %.3f" % (
            xc, yc, " ".join("%.2f" % mult ** G[l] for l in CTL), " ".join("%.2f" % mult ** G[l] for l in IEDP),
            p_perm, mw.pvalue, OUT["A"][k]["n_ied_above_all_wt"], mws.pvalue))
        for tk in ("tg", "ied"):
            r_ = OUT["A"][k]["resid"][tk]
            print("        %s above own DS line: %s  mean %+.3f  %d/5  P %.4f" % (
                tk, " ".join("%+.2f" % v for v in r_["per_mouse"].values()), r_["mean"], r_["up"], r_["p"]))
# ------------------------------------------------------------------------------------------------- B
WS = json.load(open(os.path.join(DATA, "ki_mua_sum.json")))
for part, key in (("all", "mua"), ("up", "mua_up"), ("lo", "mua_lo")):
    e = WS["v2"]["epochs"]["%s_E1" % key]
    tg = [LV[(l, part, "tg")] for l in IEDP]
    ds = [LV[(l, part, "ds")] for l in IEDP]
    wt = [LV[(l, part, "ds")] for l in CTL]
    d1, p1 = exact_split(wt, tg)
    d2, p2 = exact_split(wt, ds)
    OUT["B"][part] = {"tg_vs_ds": {"p": e["p"], "mice_up": e["mice_up"], "d": e["d"]},
                      "tg_vs_wt": {"diff": d1, "p_perm": p1,
                                   "p_mw": float(mannwhitneyu(tg, wt, alternative="two-sided", method="exact").pvalue),
                                   "above_all_wt": int(sum(v > max(wt) for v in tg))},
                      "ds_vs_wt": {"diff": d2, "p_perm": p2,
                                   "p_mw": float(mannwhitneyu(ds, wt, alternative="two-sided", method="exact").pvalue)},
                      "per_mouse": {"tg": dict(zip(IEDP, tg)), "ds": dict(zip(IEDP, ds)), "wt": dict(zip(CTL, wt))}}
    print("E1 %-3s red vs blue P %.4f (%d/5) | red vs grey diff %+.2f P %.4f MW %.4f | blue vs grey diff %+.2f P %.4f" % (
        part, e["p"], e["mice_up"], d1, p1, OUT["B"][part]["tg_vs_wt"]["p_mw"], d2, p2))
json.dump(OUT, open(os.path.join(DATA, "ki_io_units.json"), "w"), indent=1)
print("done")
