"""PANEL J REDO, step 1 (12-18): read the twelve Jeremy-menu recordings again, so that the two MML-sink panels
can be recomputed PER EVENT with DS1 taken out.

  python jx1_reads.py [lab ...]   -> %LOCALAPPDATA%/Jarvis/jmenu_reads/<lab>.npz

Why: jeremy_freq_tight.pkl holds ONE scalar per mouse, class and layer, and the 2 kHz reads it was built from are
gone (the menu's reads/ and reads_ds/ folders are empty). Taking DS1 out of the sink panels needs a per-event sink,
so the recordings have to be read again.

Settings are copied exactly from the menu's own m2_extract.py (the five IED+ mice) and m10_reads_all.py (the
others): Jarvis's X-ray reader at 2 kHz, +-100 ms, every contact, 5-100 Hz band and notched broadband, each window
centred on the event's DS-band |CSD| peak within +-20 ms of the stamp, bad contacts from the recording's marks plus
bracesmod.screen over the same stamp list.

The stamp list per mouse is the one those two scripts used, so that the screen -- and therefore the bad contacts,
and therefore the layer rows -- come out the same as in the published run:
  IED+ (m13 m28 m3 m5 m34)   every Halo Root Canal event of that recording (DS, BT, IED and the few far / unclassed)
  controls (the other seven) its DS only
Nothing is written inside Jarvis; the windows go to %LOCALAPPDATA% because they are large and the repo is public.
"""
import os
import sys
import time
import warnings

warnings.filterwarnings("ignore")
APP = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\app"
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
OUT = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "jmenu_reads")
os.makedirs(OUT, exist_ok=True)
os.chdir(APP)
sys.path.insert(0, APP)
import logging  # noqa: E402
logging.getLogger("werkzeug").setLevel(logging.ERROR)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from backend import app as A  # noqa: E402
from backend import dspca  # noqa: E402

CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
HAND = {"m13": "964aac87949e", "m28": "15de830c8b35", "m3": "754a4ab49e03", "m5": "51c1d1150100",
        "m34": "2bcb129a3db5"}
ALL = None


def entry_on(gid):
    global ALL
    if ALL is None:
        ALL = A.BANK.all()
    for r in (ALL.values() if isinstance(ALL, dict) else ALL):
        if isinstance(r, dict) and r.get("gid") == gid:
            return A.BANK.get(r.get("id")) or r
    return None


rc = pd.read_pickle(os.path.join(DATA, "rc_events.pkl"))
rc = rc[rc.wf == "halo"].copy()
labs = sys.argv[1:] or (IEDP + CTL)
print("reading:", ", ".join(labs), "->", OUT, flush=True)
for lab in labs:
    t0 = time.time()
    dest = os.path.join(OUT, "%s.npz" % lab)
    if os.path.exists(dest):
        print("%-4s already read" % lab, flush=True)
        continue
    ev = rc[(rc.lab == lab) & np.isfinite(rc.t.astype(float))].copy()
    if lab not in IEDP:
        ev = ev[ev.kind == "DS"]
    ev = ev.sort_index()
    if ev.empty:
        print("%-4s nothing to read" % lab, flush=True)
        continue
    rec = A.BANK.get(HAND[lab]) if lab in HAND else None
    if rec is None:
        rec = entry_on(ev.gid.iloc[0])
    if rec is None:
        print("%-4s NO BANK ENTRY for %s" % (lab, ev.gid.iloc[0]), flush=True)
        continue
    try:
        sess, _row = A._braces_session(rec)
        chans = A._braces_channels(sess)
        p = A._dspca_params({"lfp_fs": 2000, "surround_ms": 100, "window_ms": 20, "refine": "nearest"}, sess)
        p.spacing = 20.0
        stamps = [{"t": float(t)} for t in ev.t]
        bad = {int(c["number"]): "marked bad on this recording" for c in chans if c.get("bad")}
        try:
            bad.update(A.bracesmod.screen(sess, chans, p.spec(), [s["t"] for s in stamps]))
        except Exception as exc:                                           # noqa: BLE001
            print("%-4s screen failed: %s" % (lab, exc), flush=True)
        got = dspca.read(sess, chans, stamps, p, bad)
    except Exception as exc:                                               # noqa: BLE001
        print("%-4s READ FAILED: %s: %s" % (lab, type(exc).__name__, exc), flush=True)
        continue
    rows = got["rows"]
    sub = ev.iloc[np.array([r["i"] for r in rows], int)]
    tmp = dest + ".part"
    np.savez_compressed(
        tmp,
        band=got["sur"]["band"].astype(np.float32), notch=got["sur"]["notch"].astype(np.float32),
        refined_s=np.array([r["refined_s"] for r in rows]), offset_ms=np.array([r["offset_ms"] for r in rows]),
        stamp_s=np.array([r["stamp_s"] for r in rows]), ev_t=sub["t"].to_numpy(float),
        kind=sub["kind"].astype(str).to_numpy(), cls=sub["cls"].astype(str).to_numpy(),
        amp=sub["amp"].to_numpy(float), hf=sub["hf"].to_numpy(float), hw=sub["hw"].to_numpy(float),
        rc_i=sub["i"].to_numpy(), nums=np.array(got["nums"]), fs=got["fs"],
        bad=np.array(sorted(int(k) for k in (got["bad"] or {}))),
        mains_uv=got["mains_uv"], wideband_uv=got["wideband_uv"])
    os.replace(tmp + ".npz" if os.path.exists(tmp + ".npz") else tmp, dest)
    print("%-4s read %4d of %4d (%s) in %.0f s; bad contacts %s" % (
        lab, len(rows), len(stamps), dict(sub.kind.value_counts()), time.time() - t0,
        sorted(int(k) for k in (got["bad"] or {}))), flush=True)
print("done ->", OUT, flush=True)
