"""Diagnostic: the unsorted multi-unit activity around DS1 and DS2, every control.  -> out/diag_mua.png
Row 1: dentate MUA around the DS (x baseline), ICA DS1 / ICA DS2 / old DS1.
Row 2: where the MUA is (contacts, depth on y): extra crossings in -10..+15 ms per DS, by type.
Row 3: each DS: its sink position (mean of the blades, um from the granule layer) against its residual recruitment (z).
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = np.load(os.path.join(ROOT, "data", "sig8.npz"))
M = np.load(os.path.join(ROOT, "data", "mua2.npz"))
ALL = ("m26", "m61", "m60", "m59", "m22", "m2", "m21")
tt = M["psth_t"] * 1000
fig, ax = plt.subplots(3, 7, figsize=(26, 11))
for j, lab in enumerate(ALL):
    r = C.R[lab]
    t = np.asarray(Z["types|raw|%s" % lab], int)
    to = np.asarray(C.old_types(r), int)
    ps = M["psth|" + lab]
    base = ps[:, tt < -50].mean()
    a = ax[0, j]
    for sel, c, nm in ((t == 2, "tab:orange", "ICA DS2"), (t == 1, "tab:blue", "ICA DS1"), (to == 1, "k", "old DS1")):
        if sel.sum():
            k = np.ones(3) / 3
            a.plot(tt, np.convolve(ps[sel].mean(0) / base, k, "same"), c=c, lw=1.4 if c != "k" else 0.9,
                   ls="-" if c != "k" else "--", label="%s (%d)" % (nm, sel.sum()))
    a.axhline(1, c="0.6", lw=0.6); a.axvline(0, c="0.6", lw=0.6)
    a.set_title(lab); a.legend(fontsize=7)
    if j == 0:
        a.set_ylabel("dentate MUA (x baseline)")
    a.set_xlabel("ms from DS peak")
    a = ax[1, j]
    E = M["D|" + lab] - M["Db|" + lab]
    rows = C.dentate_rows(r)
    for sel, c in ((t == 2, "tab:orange"), (t == 1, "tab:blue"), (to == 1, "k")):
        if sel.sum():
            prof = E[sel][:, rows].mean(0)
            a.plot(prof / max(np.abs(prof).max(), 1e-9), rows * C.PITCH, c=c, ls="-" if c != "k" else "--")
    for k_ in ("GU", "GL"):
        a.axhline(r.landmarks[k_] * C.PITCH, c="0.5", lw=0.6, ls=":")
    a.invert_yaxis()
    if j == 0:
        a.set_ylabel("depth (um), granule layers dotted")
    a.set_xlabel("extra crossings (max = 1)")
    a = ax[2, j]
    res = M["res|" + lab]
    ref = t == 2
    med = np.median(res[ref]); sd = 1.4826 * np.median(np.abs(res[ref] - med))
    z = (res - med) / sd
    P = Z["P|raw|%s" % lab]
    pos = np.nanmean(P, axis=1)
    a.scatter(pos[t == 2], z[t == 2], s=6, c="tab:orange", alpha=0.5)
    a.scatter(pos[t == 3], z[t == 3], s=10, c="0.5")
    a.scatter(pos[t == 1], z[t == 1], s=18, c="tab:blue")
    a.scatter(pos[to == 1], z[to == 1], s=40, facecolors="none", edgecolors="k", lw=0.6)
    a.axhline(0, c="0.6", lw=0.6); a.axhline(-1, c="0.6", lw=0.6, ls=":")
    a.set_xlabel("sink position (um from granule layer)")
    if j == 0:
        a.set_ylabel("residual recruitment (z of DS2s)")
fig.tight_layout()
fig.savefig(os.path.join(ROOT, "out", "diag_mua.png"), dpi=80)
