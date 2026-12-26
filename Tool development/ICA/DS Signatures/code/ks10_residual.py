"""KS 10. Kilosort residual recruitment for the newly matched sorts (m6 + the 9 PTEN mice), added to data/ks6.npz.

  python ks10_residual.py

Exactly ks3_features.py's recruitment (every unit whose median depth is on the Sextant dentate rows; spikes in
-10..+15 ms over the same units' -500..-100 ms expectation, log2) and ks6_combine.py's residual (minus the Theil-Sen
line on log2 DS size, the deepest sink at the peak). The four original controls' entries are left as they are.
"""
import os
import sys

import numpy as np
from scipy.stats import theilslopes

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402
import kscommon as K  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P6 = os.path.join(ROOT, "data", "ks6.npz")
LO, HI, B0, B1 = -0.010, 0.015, -0.5, -0.1
save = dict(np.load(P6))
for lab in [l for l in K.SESS if "res|" + l not in save or l == "m6"]:
    r = C.R[lab]
    s = K.Sort(lab, "nlx")
    rows = C.dentate_rows(r)
    dent_u = np.array([rows[0] <= s.unit_row[u] <= rows[-1] for u in s.units])
    dent_set = set(s.units[dent_u].tolist())
    keep = np.array([c in dent_set for c in s.clu])
    td = s.t[keep]
    w = np.zeros(r.n); b = np.zeros(r.n)
    for e, t0 in enumerate(np.asarray(r.times_s, float)):
        w[e] = np.searchsorted(td, t0 + HI) - np.searchsorted(td, t0 + LO)
        b[e] = np.searchsorted(td, t0 + B1) - np.searchsorted(td, t0 + B0)
    b *= (HI - LO) / (B1 - B0)
    rec = np.log2((w + 1) / (b.mean() + 1))
    X = C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows))
    ls = np.log2(-X[:, rows].min(axis=1))
    sl, ic, _, _ = theilslopes(rec, ls)
    save["res|" + lab] = rec - (ic + sl * ls)
    print("%-4s %d dentate units of %d, %.1f spikes per DS window vs %.1f baseline" % (
        lab, dent_u.sum(), s.units.size, w.mean(), b.mean()), flush=True)
np.savez_compressed(P6, **save)
