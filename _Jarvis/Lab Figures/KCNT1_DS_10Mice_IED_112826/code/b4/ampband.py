"""Other filters and other bands for every event of the KCNT1 10-mouse pool (2026-11-30).

The user, on the poster's Figure 6 (amplitude measured at 10-150 Hz, fast power at 240-420 Hz): "Why at the filter? Did we
check the others? If not, check em." Root Canal's Meta Workflow chose those settings on PTEN data (fewest events ambiguous
between the DS and IED borders); nobody had asked whether the KCNT1 genotype result depends on them.

This reads Root Canal's own reads of the ten mice (b4 step R: contacts 42 and 43 rebuilt) and measures every event again
with Root Canal's own code (rootcanal.measure, rootcanal.hf_db), one setting at a time, from the pool's base setting:
custom 10-150 Hz, mains out, order 3, peak +-33 ms, half-width search +-75 ms, HF 240-420 Hz. The base setting is measured
too, so its numbers can be checked against the pool's. Nothing is written but the output file.

  python ampband.py <apprc> <kmice.json> <out.npz>
"""
import json
import os
import sys
import time

import numpy as np

APP, KMICE, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, APP)
os.chdir(APP)
from backend import rootcanal as RC  # noqa: E402

BASE = {"filt": "custom", "mains_out": True, "order": 3, "lo_hz": 10.0, "hi_hz": 150.0, "win_ms": 33.0, "cross_ms": 75.0,
        "flank_ms": [30.0, 60.0], "band_lo": 240.0, "band_hi": 420.0, "retry": []}
FILTERS = [("none", 0.0, 0.0)] + [("custom", lo, hi) for lo in (1.0, 5.0, 10.0, 20.0) for hi in (50.0, 100.0, 150.0, 300.0)]
BANDS = [(50, 100), (100, 150), (150, 200), (100, 250), (150, 250), (200, 300), (240, 420), (250, 350), (300, 400),
         (300, 500), (400, 500), (420, 600), (500, 700), (500, 1000), (700, 1000), (1000, 1500), (1500, 2000)]
KM = json.load(open(KMICE, encoding="utf-8"))["mice"]
CACHE = os.path.join(APP, "GUI_logs", ".cache", "rootcanal")

out = {"filters": np.array(["%s_%g_%g" % f for f in FILTERS]), "bands": np.array(["%d_%d" % b for b in BANDS])}
for m in KM:
    lab, gid, rh = m["lab"], m["gid"], m["rc_read"]
    path = os.path.join(CACHE, "%s__%s.npz" % (gid, rh))
    t0 = time.time()
    got = RC.load_read(path)
    out[lab + "|t"] = np.asarray(got["t"], float)
    for (filt, lo, hi) in FILTERS:
        q = dict(BASE, filt=filt)
        if filt == "custom":
            q.update(lo_hz=lo, hi_hz=hi)
        p = RC.Params(**q)
        r = RC.measure(got, p)
        key = "%s_%g_%g" % (filt, lo, hi)
        out[lab + "|amp|" + key] = np.asarray(r["amp"], float)
        out[lab + "|hw|" + key] = np.asarray(r["hw"], float)
    for (b0, b1) in BANDS:
        p = RC.Params(**dict(BASE, band_lo=float(b0), band_hi=float(b1)))
        try:
            best = RC.hf_db(got, p)[1]
        except Exception as exc:  # noqa: BLE001
            print("  %s band %d-%d: %s" % (lab, b0, b1, exc), flush=True)
            best = np.full(len(got["t"]), np.nan)
        out[lab + "|hf|%d_%d" % (b0, b1)] = np.asarray(best, float)
    print("%-6s %-3s %4d events, %.0f s" % (lab, m["geno"], len(got["t"]), time.time() - t0), flush=True)
    del got
np.savez_compressed(OUT, **out)
print("wrote", OUT, flush=True)
