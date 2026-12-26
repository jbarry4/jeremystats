"""SIG 3 (attempt 3). Event-wise ICA: one observation per DS (its CSD depth profile at the peak), so the independent
sources are per-event generator strengths, not time courses. A DS1 generator and a DS2 generator that take turns across
events make a sparse, bimodal source, which is what ICA pulls out best.

  python sig3_eventica.py

Per recording: CSD at the DS peak (battery csd_peak, +-3 ms, 5-100 Hz), bad contacts filled, light smoothing across
contacts (sigma 0.8 contact), dentate rows (Sextant's dentate +-6 contacts). Optional depth de-blur first: each event's
profile, side by side (upper / lower of the granule layer), times w = exp(-(d / s)^4) around that side's deepest sink.
PCA to 95% of the variance (2-8 components), FastICA.

Signature: in m26 and m61 the "type component" is the one whose activation best splits the old DS1 from DS2 (AUC); its
depth map, sign set so DS1 is positive, on a common depth axis (Sextant layers or the battery's DS-sink landmarks),
scaled to its largest value. The two mice's maps are averaged.
Other controls: the component whose map matches the signature best (|r| on the common axis); its sign from the match.
Split: a 2-group Gaussian mixture on that component's activation; DS1 / DS2 when the posterior is >= 0.8, DS3 between.
Checks: m26 with m61's signature only and m61 with m26's.
Writes ../data/sig3.json, ../data/sig3.npz.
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
TAPERS = [None, 40.0, 60.0, 100.0]
POST = 0.8


def profiles(r, taper):
    bad = list(r.bad_rows)
    X = C.dsdata.fill_bad(np.asarray(r.csd_peak, float), bad)
    X = gaussian_filter1d(X, 0.8, axis=1, mode="nearest")
    if taper:
        xs = C.sextant_x(r)
        W = np.ones_like(X)
        for side in ("upper", "lower"):
            rows = np.where(np.isfinite(xs[side]))[0]
            mol = rows[xs[side][rows] >= 0]
            if mol.size < 2:
                continue
            for e in range(r.n):
                pk = mol[int(np.argmin(X[e, mol]))]
                d = np.abs(rows - pk) * C.PITCH
                W[e, rows] = np.exp(-(d / taper) ** 4)
        X = X * W
    return X


def evica(r, taper, seed=0):
    rows = C.dentate_rows(r)
    X = profiles(r, taper)[:, rows]
    p = PCA().fit(X - X.mean(axis=0))
    k = int(np.clip(np.searchsorted(np.cumsum(p.explained_variance_ratio_), 0.95) + 1, 2, 8))
    ica = FastICA(n_components=k, whiten="unit-variance", max_iter=5000, tol=1e-6, random_state=seed).fit(X)
    S = ica.transform(X)
    A = np.zeros((64, k)); A[rows] = ica.mixing_
    return dict(S=S, A=A, rows=rows, K=k)


def norm(v):
    m = np.nanmax(np.abs(v))
    return v / m if m > 0 else v


def gridmap(r, m, al):
    return norm(C.to_grid(m, C.ALIGN[al](r), C.GRID[al]))


def rr(a, b):
    m = np.isfinite(a) & np.isfinite(b)
    return float(np.corrcoef(a[m], b[m])[0, 1]) if m.sum() > 5 else np.nan


def split(z):
    g = GaussianMixture(2, n_init=5, random_state=0).fit(z[:, None])
    g1 = GaussianMixture(1, random_state=0).fit(z[:, None])
    hi = int(np.argmax(g.means_.ravel()))
    p1 = g.predict_proba(z[:, None])[:, hi]
    typ = np.where(p1 >= POST, 1, np.where(p1 <= 1 - POST, 2, 3))
    return typ, p1, float(g1.bic(z[:, None]) - g.bic(z[:, None]))


out, save = {}, {}
for tp in TAPERS:
    tk = "none" if tp is None else str(int(tp))
    F = {lab: evica(R[lab], tp) for lab in C.TEMPL + C.TARGETS}
    res = {"templates": {}, "mice": {}}
    sigs = {al: {} for al in C.ALIGN}
    for lab in C.TEMPL:
        r, f = R[lab], F[lab]
        t = C.old_types(r)
        m = (t == 1) | (t == 2)
        auc = np.array([roc_auc_score((t[m] == 1).astype(int), f["S"][m, j]) for j in range(f["K"])])
        j = int(np.argmax(np.abs(auc - 0.5)))
        sg = 1.0 if auc[j] >= 0.5 else -1.0
        for al in C.ALIGN:
            sigs[al][lab] = gridmap(r, sg * f["A"][:, j], al)
        res["templates"][lab] = dict(K=f["K"], auc=auc.tolist(), comp=j, sign=sg)
    for al in C.ALIGN:
        sigs[al]["avg"] = np.nanmean(np.stack([sigs[al][l] for l in C.TEMPL]), axis=0)
        res["templates"]["agreement_" + al] = rr(sigs[al]["m26"], sigs[al]["m61"])
        save["sig|%s|%s" % (tk, al)] = sigs[al]["avg"]
        for l in C.TEMPL:
            save["sig|%s|%s|%s" % (tk, al, l)] = sigs[al][l]
    for al in C.ALIGN:
        for lab in C.TEMPL + C.TARGETS:
            r, f = R[lab], F[lab]
            ref = sigs[al][[l for l in C.TEMPL if l != lab][0]] if lab in C.TEMPL else sigs[al]["avg"]
            rs = np.array([rr(gridmap(r, f["A"][:, j], al), ref) for j in range(f["K"])])
            j = int(np.nanargmax(np.abs(rs)))
            z = np.sign(rs[j]) * f["S"][:, j]
            typ, p1, dbic = split(z)
            old = C.old_types(r)
            both = (old != 3) & (typ != 3)
            o = dict(K=f["K"], r_each=rs.tolist(), comp=j, r=float(rs[j]), bimodal_dBIC=dbic,
                     new={k: int((typ == k).sum()) for k in (1, 2, 3)}, old={k: int((old == k).sum()) for k in (1, 2, 3)},
                     agree=float((old[both] == typ[both]).mean()) if both.any() else None,
                     si_old=r._si_without(old), si_new=r._si_without(typ))
            if lab in C.TEMPL:
                o["picked_own_type_comp"] = j == res["templates"][lab]["comp"]
            res["mice"]["%s|%s" % (al, lab)] = o
            save["z|%s|%s|%s" % (tk, al, lab)] = z
            save["types|%s|%s|%s" % (tk, al, lab)] = typ
            save["p1|%s|%s|%s" % (tk, al, lab)] = p1
            save["map|%s|%s|%s" % (tk, al, lab)] = np.sign(rs[j]) * f["A"][:, j]
    out[tk] = res
    print("== taper", tk, "| templates", {l: (res["templates"][l]["comp"], round(max(res["templates"][l]["auc"]), 2),
                                            round(min(res["templates"][l]["auc"]), 2)) for l in C.TEMPL},
          "| agreement sextant %.2f sinks %.2f" % (res["templates"]["agreement_sextant"], res["templates"]["agreement_sinks"]))
    for key, o in res["mice"].items():
        print("  ", key, "comp", o["comp"], "r %.2f" % o["r"], "dBIC %.0f" % o["bimodal_dBIC"], "new", o["new"], "old", o["old"],
              "agree", None if o["agree"] is None else round(o["agree"], 2),
              "SI old", None if o["si_old"] is None else round(o["si_old"], 2),
              "new", None if o["si_new"] is None else round(o["si_new"], 2), o.get("picked_own_type_comp", ""))
json.dump(out, open(os.path.join(OUTD, "sig3.json"), "w"), indent=1)
np.savez_compressed(os.path.join(OUTD, "sig3.npz"), **save)
