"""SIG 4 (attempt 4). Signature-guided ICA ("ICA with reference", one unit): in every recording, the most non-Gaussian
direction of its own DS profiles that stays close to the DS1-vs-DS2 signature learned from m26 + m61.

  python sig4_icar.py

Data: each DS's CSD depth profile at the peak (battery csd_peak), bad contacts filled, smoothed across contacts (sigma
0.8 contact), dentate rows; optional depth de-blur (taper exp(-(d/s)^4) around each side's deepest sink; s = 60 um).
Each profile is scaled to unit length (shape, not size: a DS1 and a DS2 differ in where the sinks are, not how big).

Signature (from sig3's event-wise ICA): in m26 and in m61, the component whose activation best splits the old DS1 from
DS2, its depth map with DS1 positive, on the battery's DS-sink axis (Sextant's layers did not line the two templates up).
The reference in a target is that map, slid along the axis by up to +-0.6 (per side, in units of the granule-to-sink
distance): the slide is the only fitted parameter, and the slide chosen is the one whose ICA component splits the events
most clearly into two groups (Gaussian-mixture BIC gain), with each group at least 5% of the events. The old labels are
never used in a target.

ICA-R: whiten (PCA, 99%); start from the reference direction; FastICA fixed-point steps (log-cosh), each followed by a
pull back inside a cone around the reference (cosine >= 0.6). Split: 2-group Gaussian mixture on the component,
DS1 / DS2 at posterior >= 0.8, DS3 between.
Checks: m26 guided by m61's signature only, m61 by m26's.
"""
import json
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d
from sklearn.decomposition import PCA
from sklearn.mixture import GaussianMixture

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTD = os.path.join(ROOT, "data")
R = C.R
AL = "sinks"
GRID = C.GRID[AL]
SHIFTS = np.round(np.arange(-0.6, 0.601, 0.1), 2)
CONE = 0.6
POST = 0.8
MINFRAC = 0.05
sig3 = np.load(os.path.join(OUTD, "sig3.npz"))


def profiles(r, taper, shape=True):
    X = C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows))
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
                W[e, rows] = np.exp(-((np.abs(rows - pk) * C.PITCH) / taper) ** 4)
        X = X * W
    rows = C.dentate_rows(r)
    Xr = X[:, rows]
    if shape:
        Xr = Xr / np.maximum(np.linalg.norm(Xr, axis=1, keepdims=True), 1e-12)
    return Xr, rows, X


def ref_on(r, rows, sig, shift):
    """The signature (on the sinks axis grid, upper then lower) on this recording's rows, slid by `shift` per side."""
    xs = C.sinks_x(r)
    n = GRID.size
    vals = []
    for j, side in enumerate(("upper", "lower")):
        g = sig[j * n:(j + 1) * n]
        ok = np.isfinite(g)
        x = xs[side][rows]
        vals.append(np.interp(x - shift[j], GRID[ok], g[ok], left=np.nan, right=np.nan))
    V = np.stack(vals)
    return np.nan_to_num(np.nanmean(V, axis=0))


def icar(X, ref, seed=0, iters=300):
    mu = X.mean(axis=0)
    Xc = X - mu
    p = PCA().fit(Xc)
    k = int(np.clip(np.searchsorted(np.cumsum(p.explained_variance_ratio_), 0.99) + 1, 2, 20))
    E, d = p.components_[:k], p.explained_variance_[:k]
    Z = (Xc @ E.T) / np.sqrt(d)                       # n x k, white
    sref = Xc @ ref
    w0 = Z.T @ sref
    if np.linalg.norm(w0) == 0:
        return None
    w0 /= np.linalg.norm(w0)
    w = w0.copy()
    for _ in range(iters):
        u = Z @ w
        g, gp = np.tanh(u), 1 - np.tanh(u) ** 2
        wn = (Z * g[:, None]).mean(axis=0) - gp.mean() * w
        wn /= np.linalg.norm(wn)
        if wn @ w0 < 0:
            wn = -wn
        c = wn @ w0
        if c < CONE:                                   # back inside the cone around the reference
            perp = wn - c * w0
            perp /= max(np.linalg.norm(perp), 1e-12)
            wn = CONE * w0 + np.sqrt(1 - CONE ** 2) * perp
        if abs(abs(wn @ w) - 1) < 1e-9:
            w = wn
            break
        w = wn
    s = Z @ w
    amap = E.T @ (np.sqrt(d) * w)                      # the component's depth map (profile units)
    if amap @ ref < 0:
        s, amap = -s, -amap
    return s, amap, float(w @ w0)


def split(z):
    g = GaussianMixture(2, n_init=5, random_state=0).fit(z[:, None])
    g1 = GaussianMixture(1, random_state=0).fit(z[:, None])
    hi = int(np.argmax(g.means_.ravel()))
    p1 = g.predict_proba(z[:, None])[:, hi]
    typ = np.where(p1 >= POST, 1, np.where(p1 <= 1 - POST, 2, 3))
    frac = min((typ == 1).mean(), (typ == 2).mean())
    return typ, p1, float(g1.bic(z[:, None]) - g.bic(z[:, None])), float(frac)


def run(lab, sig, taper):
    r = R[lab]
    X, rows, Xfull = profiles(r, taper)
    best = None
    for su in SHIFTS:
        for sl in SHIFTS:
            ref = ref_on(r, rows, sig, (su, sl))
            if not np.any(ref):
                continue
            res = icar(X, ref / np.linalg.norm(ref))
            if res is None:
                continue
            s, amap, cosv = res
            typ, p1, dbic, frac = split(s)
            ok = frac >= MINFRAC
            key = (ok, dbic)
            if best is None or key > best[0]:
                best = (key, dict(shift=(float(su), float(sl)), s=s, amap=amap, cos=cosv, typ=typ, p1=p1, dbic=dbic,
                                  frac=frac, ok=ok, rows=rows))
    return best[1]


out, save = {}, {}
for taper in (None, 60.0):
    tk = "none" if taper is None else str(int(taper))
    sigs = {l: sig3["sig|%s|sinks|%s" % (tk, l)] for l in C.TEMPL}
    sigs["avg"] = np.nanmean(np.stack([sigs[l] for l in C.TEMPL]), axis=0)
    out[tk] = {}
    for lab in C.TEMPL + C.TARGETS:
        sig = sigs[[l for l in C.TEMPL if l != lab][0]] if lab in C.TEMPL else sigs["avg"]
        b = run(lab, sig, taper)
        r = R[lab]
        old = C.old_types(r)
        typ = b["typ"]
        both = (old != 3) & (typ != 3)
        o = dict(shift=b["shift"], cos=b["cos"], dBIC=b["dbic"], minfrac=b["frac"], ok=b["ok"],
                 new={k: int((typ == k).sum()) for k in (1, 2, 3)}, old={k: int((old == k).sum()) for k in (1, 2, 3)},
                 agree=float((old[both] == typ[both]).mean()) if both.any() else None,
                 si_old=r._si_without(old), si_new=r._si_without(typ))
        out[tk][lab] = o
        save["s|%s|%s" % (tk, lab)] = b["s"]
        save["types|%s|%s" % (tk, lab)] = typ
        save["p1|%s|%s" % (tk, lab)] = b["p1"]
        m = np.zeros(64); m[b["rows"]] = b["amap"]
        save["map|%s|%s" % (tk, lab)] = m
        print(tk, lab, "shift", o["shift"], "cos %.2f dBIC %.0f minfrac %.2f" % (o["cos"], o["dBIC"], o["minfrac"]),
              "new", o["new"], "old", o["old"], "agree", None if o["agree"] is None else round(o["agree"], 2),
              "SI old", None if o["si_old"] is None else round(o["si_old"], 2),
              "new", None if o["si_new"] is None else round(o["si_new"], 2), flush=True)
json.dump(out, open(os.path.join(OUTD, "sig4.json"), "w"), indent=1)
np.savez_compressed(os.path.join(OUTD, "sig4.npz"), **save)
