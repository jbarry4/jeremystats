"""Edge 1. Type events by the edges of the strongest sink on each blade only (ignores weaker streaks).

Per event (CSD at the peak, +-3 ms): on each blade, the strongest sink row, grown outward and inward while the sink
stays >= half its peak. Features: the 4 edges (um). A 2-group GMM (many starts); DS1 = the group whose sinks sit
further out. Reports split, separation index, and the cells (MUA residual) of the DS1s.
  python edge1_test.py [labs]
"""
import json
import os
import sys

import numpy as np
from scipy.stats import mannwhitneyu
from sklearn.mixture import GaussianMixture

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402
from sinkpanel import csd_all, index_of, split_row  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
M = np.load(os.path.join(D, "mua2.npz"))
EM = np.load(os.path.join(D, "ev4_mua_m26+m61_s30.npz"))
LABS = sys.argv[1].split(",") if len(sys.argv) > 1 else ["m26", "m61", "m60", "m21", "m59", "m22", "m2"]


def edges(r):
    X = csd_all(r)
    tm = np.asarray(r.t_ms, float)
    at0 = X[:, :, np.abs(tm) <= 3.0].mean(axis=2)
    rows = C.dentate_rows(r)
    sp = split_row(r)
    F = np.full((at0.shape[0], 4), np.nan)
    for e in range(at0.shape[0]):
        s = np.maximum(-at0[e, rows], 0)
        for b, blade in enumerate((rows <= sp, rows > sp)):
            idx = np.where(blade)[0]
            v = s[idx]
            if v.max() <= 0:
                continue
            k = int(np.argmax(v)); h = v[k] / 2
            a = k
            while a > 0 and v[a - 1] >= h:
                a -= 1
            z = k
            while z < v.size - 1 and v[z + 1] >= h:
                z += 1
            F[e, 2 * b] = (rows[idx[a]] - sp) * C.PITCH - C.PITCH / 2
            F[e, 2 * b + 1] = (rows[idx[z]] - sp) * C.PITCH + C.PITCH / 2
    return F, at0, rows


def fit(F):
    ok = ~np.isnan(F).any(axis=1)
    g = GaussianMixture(2, covariance_type="full", n_init=20, random_state=0, reg_covar=25.0).fit(F[ok])
    out = g.means_[:, 3] - g.means_[:, 0]          # lower-blade bottom minus upper-blade top: span of the sinks
    d1 = int(np.argmax(out))
    p = np.zeros(len(F)); p[ok] = g.predict_proba(F[ok])[:, d1]
    t = np.where(p >= 0.8, 1, np.where(p <= 0.2, 2, 3)); t[~ok] = 3
    return t, g.means_[d1], g.means_[1 - d1]


res = {}
for lab in LABS:
    r = C.R[lab]
    F, at0, rows = edges(r)
    t, m1, m2 = fit(F)
    z = M["res|" + lab]
    z = (z - np.median(z)) / (1.4826 * np.median(np.abs(z - np.median(z))))
    n = [int((t == q).sum()) for q in (1, 2, 3)]
    si = index_of(at0, t, rows)
    a = p = None
    if n[0] >= 2:
        u = mannwhitneyu(z[t == 2], z[t == 1], alternative="greater")
        a, p = float(u.statistic / (n[0] * n[1])), float(u.pvalue)
    kept = np.asarray(EM["tB|" + lab], int)
    both = int(((t == 1) & (kept == 1)).sum())
    res[lab] = dict(n=n, sep=si, auc=a, p=p, ds1_ev=np.where(t == 1)[0].tolist() if n[0] <= 25 else None,
                    m1=np.round(m1).tolist(), m2=np.round(m2).tolist(), agree_with_ica_cells=both)
    print("%-4s DS1/DS2/DS3 %s  sep %s  cells AUC %s P %s  | DS1 edges %s vs DS2 %s | DS1 also in ICA+cells: %d of %d"
          % (lab, n, "n/a" if si is None else "%.2f" % si, "n/a" if a is None else "%.2f" % a,
             "n/a" if p is None else "%.2g" % p, res[lab]["m1"], res[lab]["m2"], both, int((kept == 1).sum())))
    if n[0] <= 25:
        print("     DS1 events", res[lab]["ds1_ev"], "cells z", np.round(z[t == 1], 1).tolist())
json.dump(res, open(os.path.join(D, "edge1.json"), "w"), indent=1)
