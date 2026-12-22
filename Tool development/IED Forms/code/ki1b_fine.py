"""WHAT SETS UP AN IED (12-18), step 1b: the last 100 ms, at 2 kHz, every contact (the +-100 ms reads).

  python ki1b_fine.py -> IED Forms/data/ki_fine.csv, %LOCALAPPDATA%/Jarvis/ki/fine_maps.npz

Per event (the io battery's 3859):
  maps      depth (each recording's own V: upper sink 0, lower 1) x time (-100..+50 ms): CSD (noise units) and fast
            power 100-220 and 250-475 Hz (log10 against the event's own -100..-70 ms)
  shape     each blade's sink at its own contacts: peak, time it passes 10 / 25 / 50 / 90% of the peak (ms before),
            width at half peak, and the charge (the sink's area -40..+15 ms) -- the same PEAK can carry more current
  fast      100-220 and 250-475 Hz at each blade, -60..-30 and -30..-10 ms (log10 vs -100..-70), and when it first
            passes 2x its baseline
"""
import json
import os
import pickle
import warnings

import numpy as np
import pandas as pd
from scipy import signal

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "jmenu_reads")
OUTC = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
PITCH_MM = 0.020
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
E = pd.read_csv(r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\IO_Battery_121826"
                r"\io_events.csv")
META = json.load(open(os.path.join(DATA, "io_meta.json")))
SINKS = pickle.load(open(os.path.join(READS, "sinks.pkl"), "rb"))["mice"]
UG = np.round(np.linspace(-0.5, 1.5, 81), 4)
TW = (-100.0, 50.0)


def fill_rows(x, bad_rows):
    x = np.array(x, float, copy=True)
    n = x.shape[-2]
    good = np.array([i for i in range(n) if i not in bad_rows])
    for b in sorted(bad_rows):
        below, above = good[good < b], good[good > b]
        if below.size and above.size:
            g0, g1 = below[-1], above[0]
            w = (b - g0) / float(g1 - g0)
            x[..., b, :] = (1 - w) * x[..., g0, :] + w * x[..., g1, :]
        else:
            x[..., b, :] = x[..., (below[-1] if below.size else above[0]), :]
    return x


def csd_of(x):
    s = x.copy()
    s[..., 1:-1, :] = 0.25 * x[..., :-2, :] + 0.5 * x[..., 1:-1, :] + 0.25 * x[..., 2:, :]
    c = np.full_like(s, np.nan)
    c[..., 1:-1, :] = -(s[..., :-2, :] - 2 * s[..., 1:-1, :] + s[..., 2:, :]) / (PITCH_MM ** 2)
    return c


rows, MAPS = [], {}
for lab in CTL + IEDP:
    z = np.load(os.path.join(READS, "%s.npz" % lab), allow_pickle=True)
    fs = float(z["fs"])
    kind = z["kind"].astype(str)
    keep = np.isin(kind, ["DS", "BT", "IED"])
    tz = z["refined_s"][keep].astype(float)
    bad = [int(b) - 1 for b in z["bad"]]
    X = fill_rows(z["notch"][keep].astype(float), bad)
    T = X.shape[-1]
    t = (np.arange(T) - T // 2) / fs * 1000
    tw = (t >= TW[0]) & (t <= TW[1])
    mt = META[lab]
    up, lo, mid = mt["up"], mt["lo"], mt["mid"]
    sign = float(SINKS[lab]["sign"])
    C = csd_of(X) * sign
    nz = 0.5 * (mt["noise_up"] + mt["noise_lo"])
    rows_u = (np.arange(X.shape[1]) - up) / float(lo - up)
    # fast power per contact, two bands
    HF = {}
    for nm, (a, b) in (("hfa1", (100, 220)), ("hfa2", (250, 475))):
        sos = signal.butter(4, [a, b], btype="band", fs=fs, output="sos")
        y = signal.sosfiltfilt(sos, X, axis=-1)
        env = np.abs(signal.hilbert(y, axis=-1)) ** 2
        k = np.ones(int(0.005 * fs)) / int(0.005 * fs)
        env = np.apply_along_axis(lambda v: np.convolve(v, k, mode="same"), -1, env)
        base = env[..., (t >= -100) & (t <= -70)].mean(axis=-1, keepdims=True)
        HF[nm] = np.log10(env / (base + 1e-12) + 1e-12)
    sel = E[E.lab == lab]
    for r in sel.itertuples():
        j = int(np.argmin(np.abs(tz - r.t_pk)))
        if abs(tz[j] - r.t_pk) > 0.005:
            continue
        f = {"lab": lab, "grp": r.grp, "kind": r.kind, "t_pk": r.t_pk, "up_in": r.up_in, "lo_in": r.lo_in}
        for site, rr in (("up", up), ("lo", lo), ("mid", mid)):
            idx = [q for q in (rr - 1, rr, rr + 1) if 1 <= q < X.shape[1] - 1]
            tr = C[j, idx, :].mean(axis=0) / nz
            tr = tr - np.mean(tr[(t >= -30) & (t <= -20)])
            s_ = -tr                                                   # sink positive
            if site == "mid":
                f["fine_mid_at_peak"] = float(np.mean(s_[np.abs(t) <= 3]))
                f["fine_mid_pre"] = float(np.mean(s_[(t >= -15) & (t <= -5)]))
                continue
            pk = float(np.max(s_[np.abs(t) <= 5]))
            f["fine_%s_peak" % site] = pk
            for frac in (0.10, 0.25, 0.50, 0.90):
                ii = np.flatnonzero((t >= -40) & (t <= 5) & (s_ >= frac * pk))
                f["fine_%s_t%02d" % (site, int(frac * 100))] = float(t[ii[0]]) if ii.size and pk > 0 else np.nan
            above = np.flatnonzero((t >= -40) & (t <= 40) & (s_ >= 0.5 * pk))
            f["fine_%s_hw" % site] = float((above[-1] - above[0]) / fs * 1000) if above.size else np.nan
            win_ = (t >= -40) & (t <= 15)
            f["fine_%s_charge" % site] = float(np.sum(np.clip(s_[win_], 0, None)) / fs * 1000)
            f["fine_%s_charge_per_peak" % site] = f["fine_%s_charge" % site] / pk if pk > 0 else np.nan
            for nm in ("hfa1", "hfa2"):
                bl_rows = list(range(min(rr, mid), max(rr, mid) + 1))
                h = HF[nm][j, bl_rows, :].mean(axis=0)
                f["fine_%s_%s_60_30" % (site, nm)] = float(np.mean(h[(t >= -60) & (t <= -30)]))
                f["fine_%s_%s_30_10" % (site, nm)] = float(np.mean(h[(t >= -30) & (t <= -10)]))
                ii = np.flatnonzero((t >= -60) & (t <= 5) & (h >= np.log10(2)))
                f["fine_%s_%s_t2x" % (site, nm)] = float(t[ii[0]]) if ii.size else np.nan
        f["fine_lead_lo_ms"] = f.get("fine_up_t25", np.nan) - f.get("fine_lo_t25", np.nan)
        rows.append(f)
        # depth x time maps on the V grid
        for nm, A in (("csd", -C[j] / nz), ("hfa1", HF["hfa1"][j]), ("hfa2", HF["hfa2"][j])):
            M_ = np.full((len(UG), tw.sum()), np.nan, np.float32)
            okr = np.isfinite(A[:, tw]).all(axis=1)
            for q, col in enumerate(np.flatnonzero(tw)):
                M_[:, q] = np.interp(UG, rows_u[okr], A[okr, col], left=np.nan, right=np.nan)
            MAPS.setdefault(nm, []).append(M_)
    print(lab, "done", len(sel), flush=True)
FD = pd.DataFrame(rows)
FD.to_csv(os.path.join(DATA, "ki_fine.csv"), index=False)
np.savez_compressed(os.path.join(OUTC, "fine_maps.npz"), ug=UG, t=t[tw],
                    **{k: np.array(v, np.float16) for k, v in MAPS.items()})
print("wrote", len(FD))
