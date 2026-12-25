"""THE LOW-CURRENT DISCHARGES, part 5: the time course of the upper blade's 100-220 Hz before the matched pairs.

  python ki5e_ramp_stats.py -> IED Forms/data/ki_ramp.json, %LOCALAPPDATA%/Jarvis/ki/ramp_summary.npz

Each event's envelope (ki5d_ramp) minus its mouse's median at 1.0-0.6 s before (log10). Per mouse: mean over its
low-current discharges and over their matched low-current dentate spikes (ki5c pairs); the difference per 10 ms bin,
the mice where it is up, and a within-mouse sign-flip permutation in fixed windows. WT low-current dentate spikes and
IED+ high-current discharges for reference.
"""
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
rng = np.random.default_rng(53)
I = pd.read_csv(os.path.join(DATA, "ki_low.csv"))
I["occ"] = I.groupby(["lab", "t_pk"]).cumcount()
PR = pd.read_csv(os.path.join(DATA, "ki_low_pairs.csv"))
WINS = [(-1.0, -0.5), (-0.5, -0.2), (-0.2, -0.13), (-0.13, -0.08), (-0.08, -0.03), (-0.03, 0.0), (-0.13, -0.03)]
R = {}
for lab in IEDP + CTL:
    z = np.load(os.path.join(TRD, "ramp_%s.npz" % lab), allow_pickle=True)
    t = z["t"]
    key = {(round(float(a), 6), int(o)): i for i, (a, o) in enumerate(zip(z["t_pk"], z["occ"]))}
    base = np.nanmedian(np.nanmean(z["up"][:, (t >= -1.0) & (t < -0.6)], axis=1))
    baselo = np.nanmedian(np.nanmean(z["lo"][:, (t >= -1.0) & (t < -0.6)], axis=1))
    R[lab] = {"t": t, "up": z["up"] - base, "lo": z["lo"] - baselo, "key": key}
T = R["m13"]["t"]


def rows(lab, idx):
    out = []
    for i in idx:
        k = (round(float(I.t_pk[i]), 6), int(I.occ[i]))
        out.append(R[lab]["key"][k])
    return np.array(out)


S = {"dis": {}, "ds2": {}, "hi_dis": {}, "hi_ds2": {}, "wt": {}}
for site in ("up", "lo"):
    for lab in IEDP:
        sub = PR[PR.lab == lab]
        S["dis"][(lab, site)] = R[lab][site][rows(lab, sub.case)]
        S["ds2"][(lab, site)] = R[lab][site][rows(lab, sub.ds2)]
        q = I[(I.lab == lab) & ~I.low]
        S["hi_dis"][(lab, site)] = R[lab][site][rows(lab, q[q.dis == 1].index)]
        S["hi_ds2"][(lab, site)] = R[lab][site][rows(lab, q[q.dis == 0].index)]
    for lab in CTL:
        S["wt"][(lab, site)] = R[lab][site]
out = {"t": T.tolist(), "windows": {}}
summ = {}
for site in ("up", "lo"):
    D = np.array([S["dis"][(l, site)].mean(0) - S["ds2"][(l, site)].mean(0) for l in IEDP])
    summ[site + "_diff_mice"] = D
    for nm in ("dis", "ds2", "hi_dis", "hi_ds2"):
        summ["%s_%s_mice" % (site, nm)] = np.array([S[nm][(l, site)].mean(0) for l in IEDP])
    summ[site + "_wt_mice"] = np.array([S["wt"][(l, site)].mean(0) for l in CTL])
    out[site + "_mice_up_by_bin"] = (D > 0).sum(0).tolist()
    for a, b in WINS:
        m = (T >= a) & (T < b)
        by = [S["dis"][(l, site)][:, m].mean(1) - S["ds2"][(l, site)][:, m].mean(1) for l in IEDP]
        obs = np.mean([d.mean() for d in by])
        null = np.array([np.mean([(d * rng.choice((-1, 1), d.size)).mean() for d in by]) for _ in range(20000)])
        p = float((1 + np.sum(np.abs(null) >= abs(obs))) / 20001)
        wd = {"diff": float(obs), "p": p, "mice_up": int(sum(d.mean() > 0 for d in by)),
              "per_mouse": [float(d.mean()) for d in by]}
        out["windows"]["%s_%d_%d" % (site, round(a * 1000), round(b * 1000))] = wd
        print("%s %5d..%5d ms  diff %+.3f  P %.4f  up %d/5  %s" % (site, a * 1000, b * 1000, obs, p, wd["mice_up"],
                                                                   " ".join("%+.2f" % v for v in wd["per_mouse"])))
# first bin from which the difference stays up in all 5 mice (upper blade), and in >= 4
for need in (5, 4):
    up = np.array(out["up_mice_up_by_bin"]) >= need
    first = None
    for i in range(len(T)):
        if T[i] >= -0.5 and up[i:np.searchsorted(T, -0.03)].all() and i < np.searchsorted(T, -0.03):
            first = float(T[i])
            break
    out["up_first_bin_all_%d" % need] = first
    print("upper blade: difference up in >= %d/5 mice in every bin from %s ms to -30 ms" % (
        need, "%.0f" % (first * 1000) if first is not None else "none"))
# WT: does the upper blade's pre-event 100-220 Hz (-130..-30) relate to its DS2s' fast power? (WT has no discharges)
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
np.savez_compressed(os.path.join(TRD, "ramp_summary.npz"), t=T, **summ)
json.dump(out, open(os.path.join(DATA, "ki_ramp.json"), "w"), indent=1)
