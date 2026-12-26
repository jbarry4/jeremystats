"""MUA 0. Can Jarvis's CSC reader reach the raw 30 kHz recordings of the battery's controls, and how fast?"""
import os
import sys
import time
import warnings

warnings.filterwarnings("ignore")
APP = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\app"
HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(APP)
sys.path.insert(0, APP)
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from backend import app as A  # noqa: E402
from backend import csc  # noqa: E402
import sigcommon as C  # noqa: E402

for lab in sys.argv[1:]:
    r = C.R[lab]
    try:
        sess, _ = A._braces_session({"gid": r.gid})
    except Exception as e:  # noqa: BLE001
        print(lab, r.gid, "NOT REACHABLE:", e)
        continue
    chans = sorted(A._braces_channels(sess), key=lambda c: int(c["number"]))
    print(lab, r.gid, "path", sess.get("path"), "dur", sess.get("duration_s"), "n chans", len(chans),
          "bad", [c["number"] for c in chans if c.get("bad")], "invert", sess.get("invert"), "units", sess.get("units"))
    t0 = time.time()
    raw, got_t0, fs = csc._read_channel_window(sess, chans[40], 100.0, 120.0)
    print("   20 s of one channel: %.2f s, fs %.0f, got_t0 %.4f, n %d, dtype %s, sd %.1f" % (
        time.time() - t0, fs, got_t0, len(raw), np.asarray(raw).dtype, np.std(raw)))
