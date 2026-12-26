"""IS THE DROP IN THE SAME-WINDOW r JUST BEFORE THE EVENT MEANINGFUL? (12-23) Detail for MUA report page 6.

Fast power (upper sink row, 100-220 Hz) against the spike count (multi-unit, all dentate contacts) and the sorted units,
in the same window, event by event inside each mouse (both robust-z inside the mouse, then the mouse's mean removed).
  map      50 ms windows every 25 ms, 2 s before to 100 ms after the peak; 95% interval by resampling events inside
           each mouse (1,000); per IED+ mouse curves.
  the drop equal 100 ms windows: reference 400-300 ms before, the fast window 130-30 ms before, the last 100 ms
           (100-0 ms), and the event (0-100 ms after). Drop = r(reference) - r(window), paired on the same events,
           95% interval by the same resampling; per mouse; IEDs + BTs against IED+ DSs (difference of drops, the
           interval from independent resamples of the two groups).
  why      for each window, the SD (across events, inside each mouse) of fast power and of the count: a drop in r with a
           rise in the fast power's spread means something other than spikes is adding to the fast power.

  python ki30_same_window_drop.py -> IED Forms/data/ki_same_window_drop.json, %LOCALAPPDATA%/Jarvis/ki/same_window_drop.npz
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
NB = 1000
rng = np.random.default_rng(30)
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
T = np.load(os.path.join(TRD, "m13_traces.npz"))["t"]


def tsel(a, b):
    return (T >= a - 1e-9) & (T < b - 1e-9)


CNT, EXP, FAST, CELLS = {}, {}, {}, {}
for lab in IEDP + CTL:
    z = np.load(os.path.join(TRD, "%s_mua.npz" % lab))
    CNT[lab] = np.nan_to_num(z["cross"]).sum(axis=1)
    EXP[lab] = float(z["rate"].sum() * 0.025)
    FAST[lab] = np.log10(z["fast_up"] / float(z["fmed"]))
    CELLS[lab] = np.load(os.path.join(TRD, "%s_traces.npz" % lab))["cells_dg"].astype(float)
Q = pd.concat([E[E.lab == l] for l in IEDP + CTL]).reset_index(drop=True)
LABS = Q.lab.to_numpy()
GRP = {"ds": ((Q.grp == "ied") & (Q.kind == "DS")).to_numpy(), "tg": ((Q.grp == "ied") & Q.kind.isin(["IED", "BT"])).to_numpy(),
       "wt": ((Q.grp == "ctl") & (Q.kind == "DS")).to_numpy()}
GRP = {k: np.where(v)[0] for k, v in GRP.items()}


def rz(v):
    md = np.nanmedian(v)
    mad = 1.4826 * np.nanmedian(np.abs(v - md))
    return ((v - md) / (mad if mad > 0 else np.nanstd(v))).clip(-5, 5)


def zlab(v):
    out = np.zeros(len(v))
    for l in IEDP + CTL:
        m = LABS == l
        out[m] = rz(v[m])
    return np.nan_to_num(out)


def win(a, b):
    m = tsel(a, b)
    f = np.concatenate([np.nanmean(FAST[l][:, m], axis=1) for l in IEDP + CTL])
    c = np.concatenate([np.log2((CNT[l][:, m].sum(axis=1) + 0.5) / (EXP[l] * m.sum() + 0.5)) for l in IEDP + CTL])
    u = np.concatenate([np.log2(CELLS[l][:, m].mean(axis=1) + 0.25) for l in IEDP + CTL])
    return zlab(f), zlab(c), zlab(u)


def r_dm(x, y, labs):
    u, inv = np.unique(labs, return_inverse=True)
    n = np.bincount(inv)
    a = x - (np.bincount(inv, x) / n)[inv]
    b = y - (np.bincount(inv, y) / n)[inv]
    return float((a * b).sum() / np.sqrt((a * a).sum() * (b * b).sum()))


def boots(ii):
    """NB resamples of the events ii, inside each mouse."""
    labs = LABS[ii]
    out = []
    for _ in range(NB):
        parts = []
        for l in np.unique(labs):
            g = ii[labs == l]
            parts.append(g[rng.integers(0, len(g), len(g))])
        out.append(np.concatenate(parts))
    return out


BOOT = {g: boots(ii) for g, ii in GRP.items()}
# ---- map: 50 ms windows every 25 ms
starts = np.round(np.arange(-2.0, 0.051, 0.025), 3)
CUR = {"map_t": starts + 0.025}
for g, ii in GRP.items():
    for key in ("mua", "cells"):
        CUR["map_%s_%s" % (key, g)], CUR["map_%s_%s_lo" % (key, g)], CUR["map_%s_%s_hi" % (key, g)] = [], [], []
    for l in (IEDP if g != "wt" else []):
        CUR["map_mua_%s_%s" % (g, l)], CUR["map_cells_%s_%s" % (g, l)] = [], []
    CUR["sd_fast_%s" % g], CUR["sd_mua_%s" % g] = [], []
for a in starts:
    f, c, u = win(a, a + 0.05)
    for g, ii in GRP.items():
        for key, s in (("mua", c), ("cells", u)):
            CUR["map_%s_%s" % (key, g)].append(r_dm(f[ii], s[ii], LABS[ii]))
            bb = np.array([r_dm(f[b], s[b], LABS[b]) for b in BOOT[g][:300]])
            CUR["map_%s_%s_lo" % (key, g)].append(np.percentile(bb, 2.5))
            CUR["map_%s_%s_hi" % (key, g)].append(np.percentile(bb, 97.5))
        if g != "wt":
            for l in IEDP:
                jj = ii[LABS[ii] == l]
                CUR["map_mua_%s_%s" % (g, l)].append(float(np.corrcoef(f[jj], c[jj])[0, 1]))
                CUR["map_cells_%s_%s" % (g, l)].append(float(np.corrcoef(f[jj], u[jj])[0, 1]))
    # spread (raw units, inside each mouse) of fast power and count, for the "why"
    m = tsel(a, a + 0.05)
    fr = np.concatenate([np.nanmean(FAST[l][:, m], axis=1) for l in IEDP + CTL])
    cr = np.concatenate([np.log2((CNT[l][:, m].sum(axis=1) + 0.5) / (EXP[l] * m.sum() + 0.5)) for l in IEDP + CTL])
    for g, ii in GRP.items():
        CUR["sd_fast_%s" % g].append(np.mean([np.nanstd(fr[ii][LABS[ii] == l]) for l in np.unique(LABS[ii])]))
        CUR["sd_mua_%s" % g].append(np.mean([np.nanstd(cr[ii][LABS[ii] == l]) for l in np.unique(LABS[ii])]))
CUR = {k: np.asarray(v) for k, v in CUR.items()}
print("map done", flush=True)
# ---- the drop, equal 100 ms windows
WINS = {"ref": (-0.40, -0.30), "fw": (-0.13, -0.03), "last": (-0.10, 0.0), "event": (0.0, 0.10)}
WV = {k: win(*v) for k, v in WINS.items()}
OUT = {"windows": WINS, "r": {}, "drop": {}, "drop_per_mouse": {}, "tg_vs_ds": {}}
for key, si in (("mua", 1), ("cells", 2)):
    for g, ii in GRP.items():
        for w in WINS:
            f, s = WV[w][0], WV[w][si]
            bb = np.array([r_dm(f[b], s[b], LABS[b]) for b in BOOT[g]])
            OUT["r"]["%s|%s|%s" % (key, g, w)] = {"r": r_dm(f[ii], s[ii], LABS[ii]), "lo": float(np.percentile(bb, 2.5)),
                                                 "hi": float(np.percentile(bb, 97.5)), "boot": bb}
        for w in ("fw", "last", "event"):
            d = OUT["r"]["%s|%s|ref" % (key, g)]["boot"] - OUT["r"]["%s|%s|%s" % (key, g, w)]["boot"]
            obs = OUT["r"]["%s|%s|ref" % (key, g)]["r"] - OUT["r"]["%s|%s|%s" % (key, g, w)]["r"]
            OUT["drop"]["%s|%s|%s" % (key, g, w)] = {"drop": obs, "lo": float(np.percentile(d, 2.5)),
                                                    "hi": float(np.percentile(d, 97.5)),
                                                    "p_boot": float(min(1.0, 2 * min((d <= 0).mean(), (d >= 0).mean())))}
            if g != "wt":
                pm = {}
                for l in IEDP:
                    jj = ii[LABS[ii] == l]
                    pm[l] = float(np.corrcoef(WV["ref"][0][jj], WV["ref"][si][jj])[0, 1] -
                                  np.corrcoef(WV[w][0][jj], WV[w][si][jj])[0, 1])
                OUT["drop_per_mouse"]["%s|%s|%s" % (key, g, w)] = pm
            print("%-5s %-2s %-5s r ref %.3f -> %.3f  drop %+.3f (%+.3f to %+.3f) P %.3f" % (
                key, g, w, OUT["r"]["%s|%s|ref" % (key, g)]["r"], OUT["r"]["%s|%s|%s" % (key, g, w)]["r"], obs,
                np.percentile(d, 2.5), np.percentile(d, 97.5), OUT["drop"]["%s|%s|%s" % (key, g, w)]["p_boot"]),
                flush=True)
    for w in ("fw", "last", "event"):
        dt = OUT["r"]["%s|tg|ref" % key]["boot"] - OUT["r"]["%s|tg|%s" % (key, w)]["boot"]
        dd = OUT["r"]["%s|ds|ref" % key]["boot"] - OUT["r"]["%s|ds|%s" % (key, w)]["boot"]
        x = dt - dd
        obs = OUT["drop"]["%s|tg|%s" % (key, w)]["drop"] - OUT["drop"]["%s|ds|%s" % (key, w)]["drop"]
        OUT["tg_vs_ds"]["%s|%s" % (key, w)] = {"diff": obs, "lo": float(np.percentile(x, 2.5)),
                                              "hi": float(np.percentile(x, 97.5)),
                                              "p_boot": float(min(1.0, 2 * min((x <= 0).mean(), (x >= 0).mean())))}
        print("%-5s %-5s drop IEDs+BTs minus drop DSs %+.3f (%+.3f to %+.3f) P %.3f" % (
            key, w, obs, np.percentile(x, 2.5), np.percentile(x, 97.5), OUT["tg_vs_ds"]["%s|%s" % (key, w)]["p_boot"]))
for k in OUT["r"]:
    OUT["r"][k].pop("boot")
json.dump(OUT, open(os.path.join(DATA, "ki_same_window_drop.json"), "w"), indent=1)
np.savez_compressed(os.path.join(TRD, "same_window_drop.npz"), **CUR)
print("done")
