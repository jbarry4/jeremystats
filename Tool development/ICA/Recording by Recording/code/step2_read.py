"""STEP 2. The whole recording, every contact, at 1 kHz, read once with Jarvis's own CSC reader. Read only.

  python step2_read.py m28 [m1604 ...]

Per channel: Jarvis's reader (csc._read_channel_window), anti-aliased decimation to 1 kHz (incisor._decimate), in 120 s pieces
with 2 s of overlap trimmed. No other filter here (step 3 filters). Bad contacts are NOT filled here.
Writes %LOCALAPPDATA%/Jarvis/ica_cache/<lab>_lfp1k.npy (64 x samples, float32, CSC1..CSC64 order) and <lab>_lfp1k.json.
"""
import json
import os
import sys
import time
import warnings

warnings.filterwarnings("ignore")
APP = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\app"
os.chdir(APP)
sys.path.insert(0, APP)
import numpy as np  # noqa: E402
from backend import app as A  # noqa: E402
from backend import csc, incisor  # noqa: E402

D = r"C:\Users\Z390\Desktop\jeremystats\Tool development\ICA\Recording by Recording\data"
CACHE = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ica_cache")
PIECE, PAD = 120.0, 2.0

for lab in sys.argv[1:]:
    out = os.path.join(CACHE, lab + "_lfp1k.npy")
    if os.path.isfile(out):
        print(lab, "already read"); continue
    L = np.load(os.path.join(D, lab + "_labels.npz"))
    ent = A._dspca_entry(str(L["entry_id"]))
    sess, _ = A._braces_session(ent)
    chans = sorted(A._braces_channels(sess), key=lambda c: int(c["number"]))
    dur = float(sess["duration_s"])
    t0 = time.time()
    rows, anchor = [], None
    for ci, ch in enumerate(chans):
        parts, a = [], 0.0
        while a < dur:
            b = min(dur, a + PIECE)
            lo, hi = max(0.0, a - PAD), min(dur, b + PAD)
            raw, got_t0, fs = csc._read_channel_window(sess, ch, lo, hi)
            q = incisor.decimation_for(fs, 1000.0)
            dec = incisor._decimate(np.asarray(raw, float), q)
            fs1 = fs / q
            i0 = int(round((a - got_t0) * fs1))
            i1 = int(round((b - got_t0) * fs1))
            parts.append(dec[max(0, i0):i1])
            if anchor is None:
                anchor = float(got_t0)
            a = b
        rows.append(np.concatenate(parts).astype(np.float32))
        if ci % 8 == 7:
            print("  %s ch %d/%d  %.0f s" % (lab, ci + 1, len(chans), time.time() - t0), flush=True)
    n = min(r.size for r in rows)
    X = np.vstack([r[:n] for r in rows])
    np.save(out + ".part.npy", X)
    os.replace(out + ".part.npy", out)
    json.dump({"lab": lab, "fs": 1000.0, "t0": anchor, "dur": dur, "numbers": [int(c["number"]) for c in chans],
               "labels": [c["label"] for c in chans], "bad_jarvis": [int(c["number"]) for c in chans if c.get("bad")],
               "path": sess.get("path"), "units": sess.get("units"), "invert": sess.get("invert")},
              open(out[:-4] + ".json", "w"), indent=1)
    print(lab, "done", X.shape, "%.0f s" % (time.time() - t0), flush=True)
