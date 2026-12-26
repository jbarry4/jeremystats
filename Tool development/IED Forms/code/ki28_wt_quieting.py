"""DOES THE DENTATE QUIET LESS BEFORE IED+ DSs THAN BEFORE WT DSs? (12-23) Mouse by mouse: 7 WT against 5 IED+.

Per mouse, DSs only: the multi-unit count (ki25 crossings) over the dentate contacts, all / upper blade / lower blade,
  level  = log2(mean crossings in the window / the contacts' session rate), windows 500-300 ms (E1) and 800-300 ms;
  dip    = level in the window minus level at 2.0-1.5 s before (the quieting itself, free of the session rate).
Test: WT mice against IED+ mice, every split of the 12 mice into 7 + 5 (792, exact) on the difference of means; plus
  Mann-Whitney U (exact). Also the blade contrast (lower minus upper). And, inside the IED+ mice, DSs against IEDs + BTs
  per mouse for the same measures (paired, sign-flip exact over 5 mice).

  python ki28_wt_quieting.py -> IED Forms/data/ki_wt_quieting.json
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
WIN = {"E1": (-0.5, -0.3), "late": (-0.8, -0.3)}
PRE = (-2.0, -1.5)


def sel(a, b):
    return (T >= a - 1e-9) & (T < b - 1e-9)


V = {}
for lab in IEDP + CTL:
    z = np.load(os.path.join(TRD, "%s_mua.npz" % lab))
    kk = E[E.lab == lab].kind.to_numpy()
    rows, mid = z["rows"], int(z["mid"])
    cr = np.nan_to_num(z["cross"])
    for part, s in (("all", np.ones(len(rows), bool)), ("up", rows < mid), ("lo", rows >= mid)):
        ex = float(z["rate"][s].sum() * 0.025)
        c = cr[:, s].sum(axis=1) / ex                      # (ev, t) ratio to session rate
        for grp, ev in (("ds", kk == "DS"), ("tg", np.isin(kk, ["IED", "BT"])), ("ied", kk == "IED")):
            if ev.sum() == 0:
                continue
            pre = np.log2(c[ev][:, sel(*PRE)].mean())
            for w, (a, b) in WIN.items():
                lv = np.log2(c[ev][:, sel(a, b)].mean())
                V[(lab, part, grp, w, "level")] = float(lv)
                V[(lab, part, grp, w, "dip")] = float(lv - pre)
            V[(lab, part, grp, "pre", "level")] = float(pre)


def exact_split(a, b):
    allv = np.array(a + b)
    obs = np.mean(b) - np.mean(a)
    null = []
    for ii in itertools.combinations(range(len(allv)), len(b)):
        m = np.zeros(len(allv), bool)
        m[list(ii)] = True
        null.append(allv[m].mean() - allv[~m].mean())
    null = np.array(null)
    return float(obs), float(np.mean(np.abs(null) >= abs(obs) - 1e-12))


def signflip(d):
    d = np.array(d, dtype=np.float64)
    obs = d.mean()
    null = [np.mean(d * np.array(s)) for s in itertools.product([1, -1], repeat=len(d))]
    return float(obs), float(np.mean(np.abs(null) >= abs(obs) - 1e-12))


OUT = {"per_mouse": {}, "wt_vs_iedp": {}, "within_iedp": {}}
for (lab, part, grp, w, kind), v in V.items():
    OUT["per_mouse"]["|".join((lab, part, grp, w, kind))] = float(v)
print("WT DSs against IED+ DSs, per mouse (7 vs 5); positive = less quieting / higher before IED+ DSs")
for part in ("all", "up", "lo", "lo-up"):
    for w in ("E1", "late", "pre"):
        for kind in (("level", "dip") if w != "pre" else ("level",)):
            def g(lab):
                if part == "lo-up":
                    return V[(lab, "lo", "ds", w, kind)] - V[(lab, "up", "ds", w, kind)]
                return V[(lab, part, "ds", w, kind)]
            a, b = [g(l) for l in CTL], [g(l) for l in IEDP]
            diff, p = exact_split(a, b)
            u = mannwhitneyu(b, a, alternative="two-sided", method="exact")
            above = int(sum(x > max(a) for x in b))
            k = "%s|%s|%s" % (part, w, kind)
            OUT["wt_vs_iedp"][k] = {"wt": a, "iedp": b, "diff": diff, "p_perm": p, "p_mw": float(u.pvalue),
                                    "iedp_above_all_wt": above}
            print("%-6s %-5s %-5s WT %s | IED+ %s | diff %+.2f  P perm %.4f  MW %.4f  IED+ above every WT %d/5" % (
                part, w, kind, " ".join("%+.2f" % x for x in a), " ".join("%+.2f" % x for x in b), diff, p,
                u.pvalue, above))
print("\nInside IED+ mice: IEDs + BTs (tg) or IEDs alone minus DSs, per mouse (sign-flip, 5 mice: smallest P 0.0625)")
for tgk in ("tg", "ied"):
    for part in ("all", "up", "lo"):
        for w in ("E1", "late"):
            for kind in ("level", "dip"):
                d = [V[(l, part, tgk, w, kind)] - V[(l, part, "ds", w, kind)] for l in IEDP]
                m, p = signflip(d)
                OUT["within_iedp"]["%s|%s|%s|%s" % (tgk, part, w, kind)] = {"per_mouse": d, "mean": m, "p": p}
                print("%-3s %-4s %-5s %-5s %s  mean %+.2f  up %d/5  P %.4f" % (
                    tgk, part, w, kind, " ".join("%+.2f" % x for x in d), m, sum(x > 0 for x in d), p))
json.dump(OUT, open(os.path.join(DATA, "ki_wt_quieting.json"), "w"), indent=1)
print("done")
