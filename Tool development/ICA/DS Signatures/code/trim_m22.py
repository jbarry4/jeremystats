"""Trim m22: how many events must be thrown away for a good DS1/DS2 separation?

Start from a split (DSX, ICA DS1, old DS1, cells-quiet), then greedily drop the one event whose removal raises the
separation index most (keeping >= 3 DS1s), until separation >= 0.80 (m26 is 0.81). Reports the cost and the cells.
"""
import contextlib
import io
import json
import os
import sys

import numpy as np
from scipy.stats import mannwhitneyu

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.argv = ["x", "m22"]
G = {"__file__": os.path.join(HERE, "dsx1_test.py")}
with contextlib.redirect_stdout(io.StringIO()):
    exec(open(os.path.join(HERE, "dsx1_test.py")).read().split("out = {}")[0], G)
C, prof, cos, T, FLOOR = (G[k] for k in ("C", "prof", "cos", "T", "FLOOR"))
D = os.path.join(os.path.dirname(HERE), "data")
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


def trim(one):
    keep = np.ones(len(one), bool)
    path = [(0, sep(keep, one))]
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
        path.append((int((~keep).sum()), best))
    return keep, path


c1, c2 = cos(P, T[1]), cos(P, T[2])
starts = {
    "DSX (template miss)": np.maximum(c1, c2) < FLOOR,
    "ICA DS1": np.asarray(G["np"].load(os.path.join(D, "sig8.npz"))["types|raw|m22"]) == 1,
    "old DS1": np.asarray(C.old_types(r)) == 1,
    "cells quiet (z < -1.5)": z < -1.5,
}
out = {}
for nm, one in starts.items():
    keep, path = trim(one.copy())
    a, b = keep & one, keep & ~one
    u = mannwhitneyu(z[b], z[a], alternative="greater")
    auc = u.statistic / (a.sum() * b.sum())
    marks = {k: next((p for p in path if p[1] >= k), None) for k in (0.5, 0.7, 0.8)}
    out[nm] = dict(start_sep=path[0][1], dropped=int((~keep).sum()), ds1_kept=int(a.sum()), ds1_start=int(one.sum()),
                   ds2_kept=int(b.sum()), final_sep=path[-1][1], cells_auc=float(auc), cells_p=float(u.pvalue),
                   ds1_events=np.where(a)[0].tolist(), dropped_events=np.where(~keep)[0].tolist(),
                   path=[(int(n), float(s)) for n, s in path])
    print("%-24s start %.2f (DS1 %d) | to 0.5: %s  0.7: %s  0.8: %s | end: drop %d, DS1 %d / DS2 %d, sep %.2f, "
          "cells AUC %.2f P %.2g" % (nm, path[0][1], one.sum(), *[("drop %d" % m[0]) if m else "never" for m in
                                     marks.values()], (~keep).sum(), a.sum(), b.sum(), path[-1][1], auc, u.pvalue))
    print("    DS1 kept:", np.where(a)[0].tolist(), "cells z", np.round(z[a], 1).tolist())
json.dump(out, open(os.path.join(D, "trim_m22.json"), "w"), indent=1)
