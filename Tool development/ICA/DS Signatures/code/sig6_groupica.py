"""SIG 6 (attempt 5). Group ICA: one event-wise ICA over the DSs of every control at once, on a common depth axis, so the
component that splits DS1 from DS2 is learned from all recordings together and named by the two perfect ones.

  python sig6_groupica.py

1. Per DS: CSD at the peak (battery csd_peak), bad contacts filled, light smoothing (sigma 0.8 contact); optional depth
   de-blur first (taper exp(-(d/s)^4) around each side's deepest sink). Resampled onto the battery's DS-sink axis (dsdata
   r.v: 0 at the granule-layer source, 1 at the blade's main sink), upper side then lower side, v -0.3..2.2. Each
   recording is divided by its median event size, so no mouse dominates by gain; size differences within a mouse stay.
2. Fit: PCA (99%, at most 12) + FastICA on 150 events per recording (all of them when fewer), every control
   (m26, m61, m2, m21, m22, m59, m60).
3. The type component: the one that best splits the old DS1 from DS2 in m26 AND m61 (the smaller of the two AUCs, best
   first). Its sign: DS1 positive.
4. Every recording: its events' activation of that component; 2-group Gaussian mixture within the recording; DS1 / DS2 at
   posterior >= 0.8, DS3 between. No old label is used outside the two templates.
5. Checks: the component chosen with m61's labels only, scored on m26; and the reverse.
"""
import json
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d
from sklearn.decomposition import PCA, FastICA
from sklearn.metrics import roc_auc_score
from sklearn.mixture import GaussianMixture

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTD = os.path.join(ROOT, "data")
R = C.R
LABS = C.TEMPL + C.TARGETS
VG = np.round(np.arange(-0.3, 2.2001, 0.05), 3)
POST = 0.8
NFIT = 150


def taper_prof(r, X, s):
    xs = C.sextant_x(r)
    W = np.ones_like(X)
    for side in ("upper", "lower"):
        rows = np.where(np.isfinite(xs[side]))[0]
        mol = rows[xs[side][rows] >= 0]
        if mol.size < 2:
            continue
        for e in range(r.n):
            pk = mol[int(np.argmin(X[e, mol]))]
            W[e, rows] = np.exp(-((np.abs(rows - pk) * C.PITCH) / s) ** 4)
    return X * W


def features(r, taper):
    X = C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows))
    X = gaussian_filter1d(X, 0.8, axis=1, mode="nearest")
    if taper:
        X = taper_prof(r, X, taper)
    rows = np.arange(64)
    F = []
    for side in ("upper", "lower"):
        v = r.v(rows, side)
        keep = (side == "upper") & (rows <= r.landmarks["GU"] + 1) | (side == "lower") & (rows >= r.landmarks["GL"] - 1)
        v, rr = v[keep], rows[keep]
        o = np.argsort(v)
        F.append(np.stack([np.interp(VG, v[o], X[e, rr[o]], left=np.nan, right=np.nan) for e in range(r.n)]))
    F = np.concatenate(F, axis=1)
    F = np.where(np.isfinite(F), F, 0.0)
    F /= np.median(np.linalg.norm(F, axis=1))
    return F


def split(z):
    g = GaussianMixture(2, n_init=5, random_state=0).fit(z[:, None])
    hi = int(np.argmax(g.means_.ravel()))
    p1 = g.predict_proba(z[:, None])[:, hi]
    return np.where(p1 >= POST, 1, np.where(p1 <= 1 - POST, 2, 3)), p1


def auc_of(z, t):
    m = (t == 1) | (t == 2)
    return roc_auc_score((t[m] == 1).astype(int), z[m])


out, save = {}, {}
for taper in (None, 60.0):
    tk = "none" if taper is None else str(int(taper))
    F = {lab: features(R[lab], taper) for lab in LABS}
    rng = np.random.default_rng(0)
    fit = np.concatenate([F[l][rng.choice(R[l].n, min(NFIT, R[l].n), replace=False)] for l in LABS])
    p = PCA().fit(fit - fit.mean(axis=0))
    k = int(np.clip(np.searchsorted(np.cumsum(p.explained_variance_ratio_), 0.99) + 1, 3, 12))
    ica = FastICA(n_components=k, whiten="unit-variance", max_iter=5000, tol=1e-6, random_state=0).fit(fit)
    S = {l: ica.transform(F[l]) for l in LABS}
    T = {l: C.old_types(R[l]) for l in C.TEMPL}
    A = {l: np.array([auc_of(S[l][:, j], T[l]) for j in range(k)]) for l in C.TEMPL}
    strength = {l: np.abs(A[l] - 0.5) for l in C.TEMPL}
    both = np.minimum(strength["m26"] * np.sign(A["m26"] - 0.5), strength["m61"] * np.sign(A["m61"] - 0.5))
    both_neg = np.minimum(-strength["m26"] * np.sign(A["m26"] - 0.5), -strength["m61"] * np.sign(A["m61"] - 0.5))
    score = np.maximum(both, both_neg)
    j = int(np.argmax(score))
    sg = 1.0 if both[j] >= both_neg[j] else -1.0
    # leave-one-template-out choice
    pick_by = {l: int(np.argmax(np.abs(A[l] - 0.5))) for l in C.TEMPL}
    print("== taper", tk, "K", k, "AUC m26", np.round(A["m26"], 2), "AUC m61", np.round(A["m61"], 2), "-> type comp", j)
    res = dict(K=k, auc={l: A[l].tolist() for l in C.TEMPL}, comp=j, sign=sg,
               loo={"m26_by_m61": pick_by["m61"], "m61_by_m26": pick_by["m26"]}, mice={})
    for l in LABS:
        z = sg * S[l][:, j]
        typ, p1 = split(z)
        r = R[l]
        old = C.old_types(r)
        bo = (old != 3) & (typ != 3)
        o = dict(new={q: int((typ == q).sum()) for q in (1, 2, 3)}, old={q: int((old == q).sum()) for q in (1, 2, 3)},
                 agree=float((old[bo] == typ[bo]).mean()) if bo.any() else None,
                 si_old=r._si_without(old), si_new=r._si_without(typ))
        if l in C.TEMPL:
            other = [q for q in C.TEMPL if q != l][0]
            jj = pick_by[other]
            sgo = 1.0 if A[other][jj] >= 0.5 else -1.0
            tl, _ = split(sgo * S[l][:, jj])
            b2 = (old != 3) & (tl != 3)
            o["loo"] = dict(comp=jj, new={q: int((tl == q).sum()) for q in (1, 2, 3)},
                            agree=float((old[b2] == tl[b2]).mean()) if b2.any() else None, si=r._si_without(tl))
        res["mice"][l] = o
        save["z|%s|%s" % (tk, l)] = z
        save["types|%s|%s" % (tk, l)] = typ
        save["p1|%s|%s" % (tk, l)] = p1
        print("  ", l, "new", o["new"], "old", o["old"], "agree", None if o["agree"] is None else round(o["agree"], 2),
              "SI old", None if o["si_old"] is None else round(o["si_old"], 2),
              "new", None if o["si_new"] is None else round(o["si_new"], 2), o.get("loo", ""))
    save["map|%s" % tk] = sg * ica.mixing_[:, j]
    save["vg"] = VG
    out[tk] = res
json.dump(out, open(os.path.join(OUTD, "sig6.json"), "w"), indent=1)
np.savez_compressed(os.path.join(OUTD, "sig6.npz"), **save)
