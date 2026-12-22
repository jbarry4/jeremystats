"""THE LOW-CURRENT DISCHARGES, part 4: when does the upper blade wake up?

  python ki5d_ramp.py [lab ...] -> %LOCALAPPDATA%/Jarvis/ki/ramp_<lab>.npz

S3 (upper-blade 100-220 Hz, the 100 ms ending 30 ms before the peak) is higher before every mouse's low-current
discharges than before its low-current dentate spikes of the same sinks; the 500 ms and 2 s windows are not. So the
difference is close in. Here: the 100-220 Hz envelope at the two sink rows, in 10 ms bins from 1 s before to 50 ms
after every IED+ event and every WT low-current dentate spike, read window by window with Jarvis's CSC reader (2 kHz,
notched), log10, against the mouse's own median at 1.0-0.6 s before. Bad rows are filled from their good neighbors.
"""
import json
import os
import pickle
import sys
import time
import warnings

import numpy as np
import pandas as pd
from scipy import signal

warnings.filterwarnings("ignore")
APP = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\app"
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
READS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "jmenu_reads")
OUTC = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
os.chdir(APP)
sys.path.insert(0, APP)
import logging  # noqa: E402
logging.getLogger("werkzeug").setLevel(logging.ERROR)
from backend import app as A  # noqa: E402
from backend import csc, incisor  # noqa: E402

FS = 2000.0
PRE, POST, EDGE = 1.0, 0.05, 0.25
BIN = 0.010
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
HAND = {"m13": "964aac87949e", "m28": "15de830c8b35", "m3": "754a4ab49e03", "m5": "51c1d1150100",
        "m34": "2bcb129a3db5"}
META = json.load(open(os.path.join(DATA, "io_meta.json")))
SINKS = pickle.load(open(os.path.join(READS, "sinks.pkl"), "rb"))["mice"]
rc = pd.read_pickle(os.path.join(DATA, "rc_events.pkl"))
rc = rc[rc.wf == "halo"].copy()
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
E["occ"] = E.groupby(["lab", "t_pk"]).cumcount()
SOS = signal.butter(4, [100, 220], btype="band", fs=FS, output="sos")
NOTCH = [signal.iirnotch(f0, 30.0, FS) for f0 in (60.0, 120.0, 180.0)]
EDGES = np.arange(-PRE, POST + 1e-9, BIN)
ALL = None


def entry_on(gid):
    global ALL
    if ALL is None:
        ALL = A.BANK.all()
    for r in (ALL.values() if isinstance(ALL, dict) else ALL):
        if isinstance(r, dict) and r.get("gid") == gid:
            return A.BANK.get(r.get("id")) or r
    return None


def read_win(sess, ch, a, b):
    raw, t0, fs = csc._read_channel_window(sess, ch, a, b)
    q = incisor.decimation_for(fs, FS)
    x = incisor._decimate(np.asarray(raw, float), q)
    return x, float(t0)


def env_bins(x, t0, tp):
    for b_, a_ in NOTCH:
        x = signal.filtfilt(b_, a_, x)
    e = np.abs(signal.hilbert(signal.sosfiltfilt(SOS, x))) ** 2
    tt = t0 + np.arange(x.size) / FS - tp
    k = np.digitize(tt, EDGES) - 1
    ok = (k >= 0) & (k < EDGES.size - 1)
    s = np.bincount(k[ok], weights=e[ok], minlength=EDGES.size - 1)
    c = np.bincount(k[ok], minlength=EDGES.size - 1)
    return np.log10(s / np.maximum(c, 1) + 1e-12)


labs = sys.argv[1:] or (IEDP + CTL)
for lab in labs:
    dest = os.path.join(OUTC, "ramp_%s.npz" % lab)
    if os.path.exists(dest):
        print(lab, "done already", flush=True)
        continue
    t_start = time.time()
    mt = META[lab]
    bad = set(int(b) for b in SINKS[lab]["bad"])
    good = [r for r in range(mt["n_contacts"]) if r not in bad]
    ev = E[E.lab == lab]
    if lab in CTL:
        ev = ev[ev.input < ev.input.median()]
    rec = A.BANK.get(HAND[lab]) if lab in HAND else None
    if rec is None:
        rec = entry_on(rc[rc.lab == lab].gid.iloc[0])
    sess, _row = A._braces_session(rec)
    by_num = {int(c["number"]): c for c in A._braces_channels(sess)}
    plan = {}
    for site in ("up", "lo"):
        r = mt[site]
        if r in bad:
            lo_ = [g for g in good if g < r]
            hi_ = [g for g in good if g > r]
            g0, g1 = (lo_[-1] if lo_ else hi_[0]), (hi_[0] if hi_ else lo_[-1])
            w = 0.0 if g1 == g0 else (r - g0) / float(g1 - g0)
            plan[site] = [(g0, 1 - w), (g1, w)]
        else:
            plan[site] = [(r, 1.0)]
    out = {"up": [], "lo": []}
    for _, e in ev.iterrows():
        tp = float(e.t_pk)
        a, b = tp - PRE - EDGE, tp + POST + EDGE
        for site in ("up", "lo"):
            x, t0 = None, None
            for r, w in plan[site]:
                if w == 0:
                    continue
                xr, t0r = read_win(sess, by_num[r + 1], a, b)
                if x is None:
                    x, t0 = w * xr, t0r
                else:
                    n = min(x.size, xr.size)
                    x = x[:n] + w * xr[:n]
            out[site].append(env_bins(x, t0, tp))
    np.savez_compressed(dest, t=EDGES[:-1] + BIN / 2, up=np.array(out["up"], np.float32),
                        lo=np.array(out["lo"], np.float32), t_pk=ev.t_pk.to_numpy(float), occ=ev.occ.to_numpy(int),
                        kind=ev.kind.astype(str).to_numpy(), input=ev.input.to_numpy(float))
    print("%-4s %d events in %.0f s" % (lab, len(ev), time.time() - t_start), flush=True)
