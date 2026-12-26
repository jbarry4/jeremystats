"""PIPE 10c. m22's greedy trim, shown as depth profiles at each stage (12-14, after the user's comments).

  python pipe10c_m22_trim_profiles.py   -> figs/m22_trim_profiles.png, data/m22_trim_order.json

The trim (trim_m22.py, start = ICA's DS1s) has no threshold to turn: it repeatedly drops the ONE event whose removal
raises the separation index most, until the separation reaches 0.80 (m26's level). Here the order of removal is kept,
and the mean DS1 and DS2 CSD profiles are drawn after 0, 50, 100, 150 events dropped and at the end.
"""
import contextlib
import io
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.argv = ["x", "m22"]
G = {"__file__": os.path.join(HERE, "dsx1_test.py")}
with contextlib.redirect_stdout(io.StringIO()):
    exec(open(os.path.join(HERE, "dsx1_test.py")).read().split("out = {}")[0], G)
C, prof = G["C"], G["prof"]
from sinkpanel import split_row  # noqa: E402

D = os.path.join(os.path.dirname(HERE), "data")
FIG = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "deckbuild", "figs")
TARGET = 0.80
r = C.R["m22"]
P, z, at0, rows = prof("m22")
S = np.maximum(-at0[:, rows], 0.0)
S = S / np.maximum(S.sum(1, keepdims=True), 1e-12)
q = np.sqrt(S)
W = np.clip(q @ q.T, 0, 1)
np.fill_diagonal(W, 0.0)


def sep(keep, one):
    a, b = keep & one, keep & ~one
    na, nb = a.sum(), b.sum()
    if na < 2 or nb < 2:
        return -9
    saa = W[np.ix_(a, a)].sum(); sbb = W[np.ix_(b, b)].sum(); sab = W[np.ix_(a, b)].sum()
    return 1 - (sab / (na * nb)) / ((saa / (na * (na - 1)) + sbb / (nb * (nb - 1))) / 2)


one = np.asarray(np.load(os.path.join(D, "sig8.npz"))["types|raw|m22"]) == 1
keep = np.ones(len(one), bool)
order, path = [], [(0, sep(keep, one))]
while path[-1][1] < TARGET:
    best, bi = -9, None
    for i in np.where(keep)[0]:
        if one[i] and (keep & one).sum() <= 3:
            continue
        keep[i] = False
        s = sep(keep, one)
        keep[i] = True
        if s > best:
            best, bi = s, i
    if bi is None:
        break
    keep[bi] = False
    order.append(int(bi))
    path.append((len(order), best))
json.dump(dict(order=order, path=path), open(os.path.join(D, "m22_trim_order.json"), "w"))

stages = [0, 50, 100, 150, len(order)]
sp = split_row(r)
dep = (rows - sp) * C.PITCH
unit = 50.0 / 20.0
fig, axs = plt.subplots(1, len(stages), figsize=(14, 5.2), sharey=True, sharex=True, gridspec_kw=dict(wspace=0.12))
for ax, k in zip(axs, stages):
    kp = np.ones(len(one), bool)
    kp[order[:k]] = False
    for m, col, nm in ((kp & ~one, "#E07B00", "DS2"), (kp & one, "#1F6FEB", "DS1")):
        if m.any():
            ax.plot(at0[m][:, rows].mean(0) * unit, dep, color=col, lw=2.2, label="%s (%d)" % (nm, m.sum()))
    for g in ("GU", "GL"):
        ax.axhline((r.landmarks[g] - sp) * C.PITCH, color="#BBB", lw=0.7, ls=(0, (2, 2)))
    ax.axvline(0, color="#CCC", lw=0.6)
    ax.set_ylim(dep[-1], dep[0])
    ax.set_title("%d dropped\nseparation %.2f" % (k, path[k][1]), loc="left", fontsize=10, fontweight="bold")
    ax.set_xlabel("CSD (µA/mm²), sink left", fontsize=8)
    ax.legend(frameon=False, fontsize=8, loc="lower left")
axs[0].set_ylabel("depth (µm), 0 = midway between the granule layers")
fig.savefig(os.path.join(FIG, "m22_trim_profiles.png"), dpi=200, bbox_inches="tight", pad_inches=0.15)
print("dropped", len(order), "final sep %.2f" % path[-1][1], "DS1 left", int((one & ~np.isin(np.arange(len(one)), order)).sum()))
