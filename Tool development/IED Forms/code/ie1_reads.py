"""IED FORMS 1 (12-17). Read every IED of the story menu back out of the recordings, with dentate spikes and
borderline transients beside them for comparison.

  python ie1_reads.py [lab ...]      -> %LOCALAPPDATA%/Jarvis/ied_forms/<lab>.npz

One pipeline for every class, as the story menu had it (its m2_extract.py, same reader and settings): Jarvis's X-ray
reader at 2 kHz, +-100 ms around each event, every contact, band (5-100 Hz) and notched broadband, each window
centred on the event's DS-band |CSD| peak within +-20 ms of the stamp. Nothing is written inside Jarvis.

Taken per recording: every IED and every borderline transient, and a sample of DSs (SAMPLE_DS per mouse, drawn
evenly through the session) to stand for "an ordinary dentate spike in this mouse". The five IED+ mice carry all but
three of the IEDs; the three strays (m1, m26, m6) are read too and kept apart.
"""
import os
import sys
import time
import warnings

warnings.filterwarnings("ignore")
APP = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\app"
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
OUT = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ied_forms")      # windows are big; never in git
os.makedirs(OUT, exist_ok=True)
os.chdir(APP)
sys.path.insert(0, APP)
import logging  # noqa: E402
logging.getLogger("werkzeug").setLevel(logging.ERROR)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from backend import app as A  # noqa: E402
from backend import dspca  # noqa: E402

IED_PLUS = ["m13", "m28", "m5", "m34", "m3"]
STRAY = ["m1", "m26", "m6"]
HAND = {"m13": "964aac87949e", "m28": "15de830c8b35", "m3": "754a4ab49e03", "m5": "51c1d1150100", "m34": "2bcb129a3db5"}
SAMPLE_DS = 80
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
labs = sys.argv[1:] or (IED_PLUS + STRAY)
for lab in labs:
    t0 = time.time()
    ev = rc[(rc.lab == lab) & np.isfinite(rc.t.astype(float))]
    take = [ev[ev.kind == "IED"], ev[ev.kind == "BT"]]
    ds = ev[ev.kind == "DS"].sort_values("t")
    if len(ds):
        k = np.linspace(0, len(ds) - 1, min(SAMPLE_DS, len(ds))).round().astype(int)
        take.append(ds.iloc[np.unique(k)])
    ev = pd.concat(take).sort_values("t")
    if ev.empty:
        print(lab, "nothing to read")
        continue
    rec = A.BANK.get(HAND[lab]) if lab in HAND else None
    if rec is None:
        rec = entry_on(ev.gid.iloc[0])
    if rec is None:
        print(lab, "no bank entry for", ev.gid.iloc[0])
        continue
    sess, _row = A._braces_session(rec)
    chans = A._braces_channels(sess)
    p = A._dspca_params({"lfp_fs": 2000, "surround_ms": 100, "window_ms": 20, "refine": "nearest"}, sess)
    p.spacing = 20.0
    stamps = [{"t": float(t)} for t in ev.t]
    bad = {int(c["number"]): "marked bad on this recording" for c in chans if c.get("bad")}
    try:
        bad.update(A.bracesmod.screen(sess, chans, p.spec(), [s["t"] for s in stamps]))
    except Exception as exc:                                              # noqa: BLE001
        print(lab, "screen failed:", exc)
    got = dspca.read(sess, chans, stamps, p, bad)
    rows = got["rows"]
    sub = ev.iloc[np.array([r["i"] for r in rows], int)]
    np.savez_compressed(
        os.path.join(OUT, "%s.npz" % lab),
        band=got["sur"]["band"].astype(np.float32), notch=got["sur"]["notch"].astype(np.float32),
        refined_s=np.array([r["refined_s"] for r in rows]), offset_ms=np.array([r["offset_ms"] for r in rows]),
        stamp_s=np.array([r["stamp_s"] for r in rows]), kind=sub["kind"].to_numpy().astype(str),
        cls=sub["cls"].astype(str).to_numpy(), amp=sub["amp"].to_numpy(float), hf=sub["hf"].to_numpy(float),
        hw=sub["hw"].to_numpy(float), rc_i=sub["i"].to_numpy(), nums=np.array(got["nums"]), fs=got["fs"],
        bad=np.array(sorted(int(k) for k in (got["bad"] or {}))), mains_uv=got["mains_uv"],
        wideband_uv=got["wideband_uv"])
    print("%-4s read %3d of %3d (%s) in %.0f s; bad contacts %s" % (
        lab, len(rows), len(stamps), dict(sub.kind.value_counts()), time.time() - t0,
        sorted(int(k) for k in (got["bad"] or {}))), flush=True)
print("done ->", OUT)
