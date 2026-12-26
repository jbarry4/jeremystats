"""KS 3. Per-event Kilosort features next to the CSD ones, for the four matched controls; a diagnostic picture.

  python ks3_features.py      -> data/ks3.npz, out/diag_ks3.png

Per DS (Neuralynx clock):
  rec      recruitment: spikes of every unit within the dentate (Sextant dentate rows) in -10..+15 ms, over that unit
           set's own baseline expectation (-500..-100 ms before the same DS), log2
  M        events x units counts in the window (every Kilosort unit, good and mua), and the baseline counts
  D        events x rows: DS-locked spikes per battery row (Kilosort y / 20 um), window minus baseline expectation
  size     the DS's size: its deepest sink at the peak (CSD, dentate rows)
  P        sig8's sink positions (um from the granule-layer source, upper / lower)
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402
import kscommon as K  # noqa: E402
from sig5_figure import TC  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = np.load(os.path.join(ROOT, "data", "sig8.npz"))
LO, HI, B0, B1 = -0.010, 0.015, -0.5, -0.1
LABS = ("m26", "m22", "m2", "m21")
save = {}
fig, axs = plt.subplots(3, 4, figsize=(17, 12))
for j, lab in enumerate(LABS):
    r = C.R[lab]
    s = K.Sort(lab, "nlx")
    times = np.asarray(r.times_s, float)
    ui = {u: i for i, u in enumerate(s.units)}
    rows = C.dentate_rows(r)
    M = np.zeros((r.n, s.units.size)); Bm = np.zeros_like(M)
    D = np.zeros((r.n, 64)); Db = np.zeros((r.n, 64))
    for e, t0 in enumerate(times):
        a, b = s.window_idx(t0, LO, HI)
        np.add.at(M[e], [ui[u] for u in s.clu[a:b]], 1)
        np.add.at(D[e], np.clip(np.round(s.row[a:b]).astype(int), 0, 63), 1)
        a, b = s.window_idx(t0, B0, B1)
        np.add.at(Bm[e], [ui[u] for u in s.clu[a:b]], 1)
        np.add.at(Db[e], np.clip(np.round(s.row[a:b]).astype(int), 0, 63), 1)
    k = (HI - LO) / (B1 - B0)
    Bm *= k; Db *= k
    dent = np.array([lo <= s.unit_row[u] <= hi for u in s.units for lo, hi in [(rows[0], rows[-1])]])
    rec = np.log2((M[:, dent].sum(axis=1) + 1) / (Bm[:, dent].sum(axis=1).mean() + 1))
    X = C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows))
    size = -X[:, rows].min(axis=1)
    P = Z["P|raw|%s" % lab]
    typ = np.asarray(Z["types|raw|%s" % lab], int)
    old = C.old_types(r)
    save.update({"M|" + lab: M, "Bm|" + lab: Bm, "D|" + lab: D, "Db|" + lab: Db, "rec|" + lab: rec, "size|" + lab: size,
                 "units|" + lab: s.units, "urow|" + lab: np.array([s.unit_row[u] for u in s.units]),
                 "good|" + lab: np.array([u in s.good for u in s.units]), "dent|" + lab: dent})
    out = P.mean(axis=1)
    for i, (xv, xl) in enumerate(((out, "sink position, mean of the two blades (um from the granule layer)"),
                                  (np.log2(size), "DS size: deepest sink, log2"))):
        a = axs[i, j]
        for q in (2, 3, 1):
            m = old == q
            a.scatter(xv[m], rec[m], s=9, color=TC[q], alpha=0.7, lw=0, label="old DS%d (%d)" % (q, m.sum()))
        a.set_xlabel(xl); a.set_ylabel("recruitment, log2 (dentate units, -10..+15 ms over baseline)")
        a.set_title(lab, loc="left", fontweight="bold"); a.legend(fontsize=7, frameon=False)
    a = axs[2, j]
    a.hist(rec, 40, color="#555")
    a.set_xlabel("recruitment, log2"); a.set_title("%s: recruitment, every DS" % lab, loc="left")
    print(lab, "rec by old type", {q: np.round(np.percentile(rec[old == q], [10, 50, 90]), 2).tolist() for q in (1, 2, 3) if (old == q).any()},
          "corr(rec, log size) %.2f" % np.corrcoef(rec, np.log(size))[0, 1], "corr(rec, sink pos) %.2f" % np.corrcoef(rec[np.isfinite(out)], out[np.isfinite(out)])[0, 1])
fig.tight_layout()
fig.savefig(os.path.join(ROOT, "out", "diag_ks3.png"), dpi=90)
np.savez_compressed(os.path.join(ROOT, "data", "ks3.npz"), **save)
