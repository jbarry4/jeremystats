"""IED FORMS V 3 (12-18). Read every DS1 of these recordings, so the DS1 block is all of them and not a sample.

  python iv3_ds1_reads.py [lab ...]   -> %LOCALAPPDATA%/Jarvis/ied_forms/<lab>_ds1.npz

ie1_reads.py drew 80 dentate spikes per recording evenly through the session, to stand for "an ordinary dentate
spike here". That is the right sample for DS2, which is almost all of them, and the wrong one for DS1: the battery
types only 64 DS1s in these seven recordings (m5 has none at all), so an even sample caught 24. Every DS1 the
pipeline's step 3 typed is read here instead.

Same reader and settings as ie1_reads.py, so the windows are comparable event for event: Jarvis's X-ray reader at
2 kHz, +-100 ms, every contact, band (5-100 Hz) and notched broadband, each window centred on the event's DS-band
|CSD| peak within +-20 ms of the stamp. Nothing is written inside Jarvis.

Types come from Tool development/ICA/DS Signatures/data/bat_events.pkl (bat0_events.py), whose stamps match these
recordings' Root Canal times to under 0.5 ms.
"""
import os
import sys
import time
import warnings

warnings.filterwarnings("ignore")
APP = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\app"
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
BAT = (r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\data\bat_events.pkl")
OUT = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ied_forms")
os.makedirs(OUT, exist_ok=True)
os.chdir(APP)
sys.path.insert(0, APP)
import logging  # noqa: E402
logging.getLogger("werkzeug").setLevel(logging.ERROR)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from backend import app as A  # noqa: E402
from backend import dspca  # noqa: E402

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


B = pd.read_pickle(BAT)
rc = pd.read_pickle(os.path.join(DATA, "rc_events.pkl"))
rc = rc[rc.wf == "halo"].copy()
labs = sys.argv[1:] or [l for l in sorted(set(rc.lab) & set(B.lab)) if (B[(B.lab == l) & (B.type == 1)]).shape[0]]
print("reading DS1s for:", ", ".join(labs), flush=True)
for lab in labs:
    t0 = time.time()
    ds1 = B[(B.lab == lab) & (B.type == 1)].sort_values("t")
    if ds1.empty:
        print("%-4s no DS1 in the battery" % lab)
        continue
    ev = rc[(rc.lab == lab) & np.isfinite(rc.t.astype(float))]
    if ev.empty:
        print("%-4s not in the story menu's events" % lab)
        continue
    rec = A.BANK.get(HAND[lab]) if lab in HAND else None
    if rec is None:
        rec = entry_on(ev.gid.iloc[0])
    if rec is None:
        print("%-4s no bank entry for %s" % (lab, ev.gid.iloc[0]))
        continue
    sess, _row = A._braces_session(rec)
    chans = A._braces_channels(sess)
    p = A._dspca_params({"lfp_fs": 2000, "surround_ms": 100, "window_ms": 20, "refine": "nearest"}, sess)
    p.spacing = 20.0
    stamps = [{"t": float(t)} for t in ds1.t]
    bad = {int(c["number"]): "marked bad on this recording" for c in chans if c.get("bad")}
    try:
        bad.update(A.bracesmod.screen(sess, chans, p.spec(), [s["t"] for s in stamps]))
    except Exception as exc:                                              # noqa: BLE001
        print(lab, "screen failed:", exc)
    got = dspca.read(sess, chans, stamps, p, bad)
    rows = got["rows"]
    sub = ds1.iloc[np.array([r["i"] for r in rows], int)]
    np.savez_compressed(
        os.path.join(OUT, "%s_ds1.npz" % lab),
        band=got["sur"]["band"].astype(np.float32), notch=got["sur"]["notch"].astype(np.float32),
        refined_s=np.array([r["refined_s"] for r in rows]), offset_ms=np.array([r["offset_ms"] for r in rows]),
        stamp_s=np.array([r["stamp_s"] for r in rows]),
        kind=np.array(["DS"] * len(rows)), cls=np.array(["ds1"] * len(rows)),
        amp=sub["rc_amp"].to_numpy(float), hf=sub["hf"].to_numpy(float),
        hw=np.full(len(rows), np.nan), rc_i=sub["ev"].to_numpy(),
        nums=np.array(got["nums"]), fs=got["fs"],
        bad=np.array(sorted(int(k) for k in (got["bad"] or {}))), mains_uv=got["mains_uv"],
        wideband_uv=got["wideband_uv"])
    print("%-4s read %3d of %3d DS1 in %.0f s; bad contacts %s"
          % (lab, len(rows), len(stamps), time.time() - t0,
             sorted(int(k) for k in (got["bad"] or {}))), flush=True)
print("done ->", OUT)
