"""Four borders: per event, from the dataset of every event, what the story checks need, kept small: the CSD at the DS peak
(+-3 ms, the battery's csd_peak; bad rows NaN) and the LFP there, the event times, and what the layer finder needs (the hand-drawn
band, the hump cut, the bad rows), so the layers can be set on one border's DS and held for all four (done locally).

  KBAT=<b4>/battery python b4_export.py <set, e.g. v13> <out.npz>
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.environ["KBAT"])
import dsdata  # noqa: E402

es, out = sys.argv[1], sys.argv[2]
res = {}
for r in dsdata.load(es):
    X = np.asarray(r.csd_peak, np.float32)
    X[:, r.bad_rows] = np.nan
    res[r.lab + "|csd_peak"] = X
    res[r.lab + "|lfp_peak"] = np.asarray(r.lfp_peak, np.float32)
    assert r.times_s is not None, r.lab
    res[r.lab + "|t"] = np.asarray(r.times_s, float)
    res[r.lab + "|bad_rows"] = np.asarray(r.bad_rows, int)
    res[r.lab + "|band"] = np.asarray(r.band, int)
    res[r.lab + "|cut"] = np.array([-1 if r.hump_cut_row is None else int(r.hump_cut_row)])
    res[r.lab + "|group"] = np.array([str(r.group)])
    lm = r.landmarks
    print(r.lab, r.group, r.n, X.shape, "band", r.band, "cut", r.hump_cut_row, "layers from all events:",
          None if lm is None else {k: round(float(lm[k]), 2) for k in ("U", "GU", "GL", "L")}, flush=True)
np.savez_compressed(out, **res)
print("wrote", out, flush=True)
