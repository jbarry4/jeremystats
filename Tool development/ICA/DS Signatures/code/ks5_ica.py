"""KS 5. Event-wise ICA on the units (Kilosort alone), and a joint ICA on CSD + units, per matched control.

  python ks5_ica.py      -> data/ks5.npz, data/ks5.json

U (events x units): each dentate unit's DS-locked count (-10..+15 ms), log2((count + 1) / (its mean baseline count + 1)),
units in the Sextant dentate rows with at least 0.5 Hz baseline. The same event-wise recipe as sig7 for CSD: PCA to 90%
(2-6 components), FastICA, each component oriented to switch ON (right-skewed activation).
Joint: [CSD at the peak over the dentate rows (sig7's smoothing), U], each block scaled to the same total variance.
For each component: AUC against the ICA types (sig8), correlation with DS size, the mean loading on the units (negative =
the component marks events with LESS firing), and for the joint ICA the component's CSD sinks (dsdata r.v per blade).
"""
import json
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.stats import skew
from sklearn.decomposition import PCA, FastICA
from sklearn.metrics import roc_auc_score

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = np.load(os.path.join(ROOT, "data", "sig8.npz"))
F = np.load(os.path.join(ROOT, "data", "ks3.npz"))
WIN = 0.025


def unit_matrix(lab):
    M, Bm = F["M|" + lab], F["Bm|" + lab]
    dent = F["dent|" + lab]
    base_rate = Bm.mean(axis=0) / WIN
    keep = dent & (base_rate >= 0.5)
    U = np.log2((M[:, keep] + 1) / (Bm[:, keep].mean(axis=0) + 1))
    return U, keep


def csd_block(lab):
    r = C.R[lab]
    rows = C.dentate_rows(r)
    X = gaussian_filter1d(C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows)), 0.8, axis=1, mode="nearest")
    return X[:, rows], rows


def ica(X, var=0.90, kmin=2, kmax=6, seed=0):
    p = PCA().fit(X - X.mean(axis=0))
    k = int(np.clip(np.searchsorted(np.cumsum(p.explained_variance_ratio_), var) + 1, kmin, kmax))
    f = FastICA(n_components=k, whiten="unit-variance", max_iter=5000, tol=1e-6, random_state=seed).fit(X)
    S = f.transform(X)
    A = f.mixing_.copy()
    for j in range(k):
        sg = np.sign(skew(S[:, j])) or 1.0
        S[:, j] *= sg; A[:, j] *= sg
    return S, A, k


def auc(y, x):
    try:
        return float(roc_auc_score(y, x))
    except ValueError:
        return float("nan")


out, save = {}, {}
for lab in ("m26", "m22", "m2", "m21"):
    r = C.R[lab]
    typ = np.asarray(Z["types|raw|%s" % lab], int)
    old = C.old_types(r)
    size = np.log2(F["size|" + lab])
    U, keep = unit_matrix(lab)
    Xc, rows = csd_block(lab)
    o = {"n_units": int(keep.sum()), "ks": [], "joint": []}
    m = (typ == 1) | (typ == 2)
    y = (typ[m] == 1).astype(int)
    mo = (old == 1) | (old == 2)
    yo = (old[mo] == 1).astype(int)
    S, A, k = ica(U)
    for j in range(k):
        o["ks"].append(dict(auc_ica=auc(y, S[m, j]), auc_old=auc(yo, S[mo, j]), r_size=float(np.corrcoef(S[:, j], size)[0, 1]),
                            unit_mean=float(A[:, j].mean() / np.abs(A[:, j]).max()),
                            pos_share=float((A[:, j] > 0).mean())))
    save["ksS|" + lab], save["ksA|" + lab] = S, A
    # joint
    Ub = (U - U.mean(axis=0)); Cb = (Xc - Xc.mean(axis=0))
    Ub /= np.sqrt((Ub ** 2).sum() / Ub.shape[0]); Cb /= np.sqrt((Cb ** 2).sum() / Cb.shape[0])
    J = np.hstack([Cb, Ub])
    S, A, k = ica(J, var=0.90, kmin=2, kmax=8)
    lm = r.landmarks
    vu, vl = r.v(rows, "upper"), r.v(rows, "lower")
    up = (rows <= lm["GU"]) & (vu > 0.2) & (vu < 2.6)
    lo = (rows >= lm["GL"]) & (vl > 0.2) & (vl < 2.6)
    nc = rows.size
    for j in range(k):
        a = A[:nc, j]
        iu = rows[up][np.argmin(a[up])] if up.any() else None
        il = rows[lo][np.argmin(a[lo])] if lo.any() else None
        au = A[nc:, j]
        o["joint"].append(dict(auc_ica=auc(y, S[m, j]), auc_old=auc(yo, S[mo, j]), r_size=float(np.corrcoef(S[:, j], size)[0, 1]),
                               v=(None if iu is None else float(r.v(np.array([iu]), "upper")[0]),
                                  None if il is None else float(r.v(np.array([il]), "lower")[0])),
                               unit_mean=float(au.mean() / max(np.abs(au).max(), 1e-12)),
                               csd_share=float((a ** 2).sum() / ((a ** 2).sum() + (au ** 2).sum()))))
    save["jS|" + lab], save["jA|" + lab] = S, A
    out[lab] = o
    print("==", lab, "units used", o["n_units"])
    for nm in ("ks", "joint"):
        for j, q in enumerate(o[nm]):
            print("  %-5s comp %d  AUC(ICA types) %.2f  AUC(old) %.2f  r(size) %+.2f  unit loading mean %+.2f" % (
                nm, j, q["auc_ica"], q["auc_old"], q["r_size"], q["unit_mean"]),
                ("" if nm == "ks" else " sinks v %s  CSD share %.2f" % (
                    tuple(None if v is None else round(v, 2) for v in q["v"]), q["csd_share"])))
json.dump(out, open(os.path.join(ROOT, "data", "ks5.json"), "w"), indent=1)
np.savez_compressed(os.path.join(ROOT, "data", "ks5.npz"), **save)
