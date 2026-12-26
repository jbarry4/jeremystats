"""MUA 2. Per-event features from the unsorted multi-unit activity (mua1), for every control it exists for; checked
against Kilosort on the four matched ones.

  python mua2_features.py      -> data/mua2.npz, prints the check

Per DS (battery times, Jarvis's clock = the Neuralynx clock):
  D / Db   events x rows: crossings per contact in -10..+15 ms, and the expectation from -500..-100 ms (same length)
  rec      recruitment: crossings on the Sextant dentate contacts in the window over the session-mean baseline, log2
  res      residual recruitment: rec minus the Theil-Sen line on log2 size (the DS's deepest sink at the peak)
  psth     dentate crossings, 2 ms bins, -100..+150 ms (for the pictures)
"""
import os
import sys

import numpy as np
from scipy.stats import theilslopes

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MUA = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "mua_cache")
LO, HI, B0, B1 = -0.010, 0.015, -0.5, -0.1
LABS = ["m26", "m61", "m60", "m59", "m22", "m2", "m21", "m6", "m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]
save = {}
for lab in LABS:
    f = os.path.join(MUA, lab + "_mua.npz")
    if not os.path.isfile(f):
        print(lab, "no MUA yet"); continue
    M = np.load(f)
    t, row = M["t"], M["row"].astype(int)
    r = C.R[lab]
    times = np.asarray(r.times_s, float)
    rows = C.dentate_rows(r)
    dent = np.isin(row, rows)
    D = np.zeros((r.n, 64)); Db = np.zeros((r.n, 64))
    edges = np.arange(-0.1, 0.1501, 0.002)
    psth = np.zeros((r.n, edges.size - 1))
    for e, t0 in enumerate(times):
        a, b = np.searchsorted(t, t0 + LO), np.searchsorted(t, t0 + HI)
        np.add.at(D[e], row[a:b], 1)
        a, b = np.searchsorted(t, t0 + B0), np.searchsorted(t, t0 + B1)
        np.add.at(Db[e], row[a:b], 1)
        a, b = np.searchsorted(t, t0 - 0.1), np.searchsorted(t, t0 + 0.15)
        psth[e] = np.histogram((t[a:b] - t0)[dent[a:b]], edges)[0]
    Db *= (HI - LO) / (B1 - B0)
    rec = np.log2((D[:, rows].sum(axis=1) + 1) / (Db[:, rows].sum(axis=1).mean() + 1))
    X = C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows))
    size = -X[:, rows].min(axis=1)
    sl, ic, _, _ = theilslopes(rec, np.log2(size))
    res = rec - (ic + sl * np.log2(size))
    save.update({"D|" + lab: D, "Db|" + lab: Db, "rec|" + lab: rec, "res|" + lab: res, "size|" + lab: size,
                 "psth|" + lab: psth})
    print(lab, "MUA: %d crossings, dentate %.0f per DS window vs %.1f baseline" % (
        t.size, D[:, rows].sum(axis=1).mean(), Db[:, rows].sum(axis=1).mean()))
save["psth_t"] = (np.arange(-0.1, 0.1501, 0.002)[:-1] + 0.001)
np.savez_compressed(os.path.join(ROOT, "data", "mua2.npz"), **save)

# the check against Kilosort
F = np.load(os.path.join(ROOT, "data", "ks3.npz"))
Z = np.load(os.path.join(ROOT, "data", "sig8.npz"))
for lab in ("m26", "m22", "m2", "m21"):
    if "rec|" + lab not in save:
        continue
    a, b = save["rec|" + lab], F["rec|" + lab]
    typ = np.asarray(Z["types|raw|%s" % lab], int)
    line = "%s MUA vs Kilosort recruitment per DS: r = %.2f" % (lab, np.corrcoef(a, b)[0, 1])
    if (typ == 1).sum() >= 2:
        line += "; MUA residual DS1 %.2f vs DS2 %.2f" % (save["res|" + lab][typ == 1].mean(), save["res|" + lab][typ == 2].mean())
    print(line)
