"""Diagnostic: each control's sink-position plane (sig8, um from the granule layer), events colored by their MUA residual
recruitment (z of DS2s; blue = silent), ICA components marked (DS1 generator square, DS2 generator triangle, others x),
the templates' DS1 point (1.69 x the DS2 generator) as a star.  -> out/diag_plane.png
"""
import json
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
S8 = json.load(open(os.path.join(ROOT, "data", "sig8.json")))
M = np.load(os.path.join(ROOT, "data", "mua2.npz"))
ALL = ("m26", "m61", "m60", "m59", "m22", "m2", "m21")
RAT = np.array([1.69, 1.68])
fig, ax = plt.subplots(1, 7, figsize=(28, 4.6))
for j, lab in enumerate(ALL):
    a = ax[j]
    t = np.asarray(Z["types|raw|%s" % lab], int)
    P = Z["P|raw|%s" % lab]
    res = M["res|" + lab]
    ref = t == 2
    med = np.median(res[ref]); sd = 1.4826 * np.median(np.abs(res[ref] - med))
    z = (res - med) / sd
    o = np.argsort(-z)
    sc = a.scatter(P[o, 0], P[o, 1], c=np.clip(z[o], -3, 2), cmap="coolwarm_r", s=14, vmin=-3, vmax=2, edgecolors="none")
    a.scatter(P[t == 1, 0], P[t == 1, 1], s=40, facecolors="none", edgecolors="k", lw=0.6)
    o8 = S8["mice"][lab]
    for k, c in enumerate(o8["comps"]):
        um = c["um"]
        if um[0] is None or um[1] is None:
            continue
        mk = "s" if k == o8["j1"] else ("^" if k == o8["j2"] else "x")
        a.scatter([um[0]], [um[1]], marker=mk, s=90, c="none" if mk != "x" else "g", edgecolors="g", lw=1.6)
        a.annotate(str(k), um, fontsize=8, color="g")
    if o8["j2"] is not None:
        m2 = np.array(o8["comps"][o8["j2"]]["um"])
        a.scatter(*(RAT * m2), marker="*", s=160, c="gold", edgecolors="k")
    a.set_title(lab + "  (circled: ICA DS1)")
    a.set_xlabel("upper-blade sink (um)")
    if j == 0:
        a.set_ylabel("lower-blade sink (um)")
fig.colorbar(sc, ax=ax, shrink=0.8, label="MUA residual z (blue = silent)")
fig.savefig(os.path.join(ROOT, "out", "diag_plane.png"), dpi=75, bbox_inches="tight")
