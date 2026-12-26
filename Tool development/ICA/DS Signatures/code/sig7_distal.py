"""SIG 7 (attempt 6). The DS1 signature as m26 and m61 show it: a component of its own whose sinks sit OUTWARD of the
recording's main DS sink on both sides of the granule layer at once. Every recording's own event-wise ICA is searched
for that component; the split is calibrated on the two templates.

  python sig7_distal.py

1. Event-wise ICA per recording: one observation per DS (CSD at the peak, battery csd_peak), bad contacts filled,
   smoothed across contacts (sigma 0.8 contact), dentate rows; optional depth de-blur first (taper exp(-(d/s)^4) around
   each side's deepest sink, s = 60 um). PCA to 95% (2-8 components), FastICA. Each component oriented so its
   activation is right-skewed (it switches ON in some events).
2. Where each component's sinks are, on the battery's axis per side (dsdata r.v: 0 at the granule-layer source, 1 at
   the recording's main DS sink): its deepest sink on each side.
3. The DS1 component: sinks at v >= 1.25 on BOTH sides (outward of the main sink), the closest to where the templates'
   DS1 components sit. The DS2 component: sinks within 0.75-1.25 on both sides, the most used. A recording without a
   both-sides-outward component has no DS1 generator to find (said so, not forced).
4. Each event: c1 and c2, the two components' absolute sink strength in that event (the unmixing applied to the profile
   itself, mean included, x the map's sink; negatives as 0);
   DS1 share = c1 / (c1 + c2). The cut theta is the one that best splits the old types in the templates (balanced
   accuracy) in each template; it does NOT carry across mice (component scales differ), so every recording is split on
   its own: a 2-group Gaussian mixture on log(c1 / c2), DS1 / DS2 at posterior >= 0.8, DS3 between.
5. Checks: m26 typed with m61's DS1 position and theta only, and the reverse.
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
OUTD = os.path.join(ROOT, "data")
R = C.R
LABS = C.TEMPL + C.TARGETS
BAND = 0.1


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


def decompose(lab, taper, seed=0):
    r = R[lab]
    rows = C.dentate_rows(r)
    X = gaussian_filter1d(C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows)), 0.8, axis=1, mode="nearest")
    if taper:
        X = taper_prof(r, X, taper)
    Xr = X[:, rows]
    p = PCA().fit(Xr - Xr.mean(axis=0))
    k = int(np.clip(np.searchsorted(np.cumsum(p.explained_variance_ratio_), 0.95) + 1, 2, 8))
    ica = FastICA(n_components=k, whiten="unit-variance", max_iter=5000, tol=1e-6, random_state=seed).fit(Xr)
    S = ica.transform(Xr)
    S_abs = Xr @ ica.components_.T            # absolute strengths: the unmixing on the profile itself, mean included
    A = np.zeros((64, k)); A[rows] = ica.mixing_
    lm = r.landmarks
    allr = np.arange(64)
    vu, vl = r.v(allr, "upper"), r.v(allr, "lower")
    up = (allr <= lm["GU"]) & (vu > 0.2) & (vu < 2.6) & np.isin(allr, rows[1:-1])
    lo = (allr >= lm["GL"]) & (vl > 0.2) & (vl < 2.6) & np.isin(allr, rows[1:-1])
    comps = []
    for j in range(k):
        sg = np.sign(skew(S[:, j])) or 1.0
        s, a = S_abs[:, j] * sg, A[:, j] * sg
        iu, il = allr[up][np.argmin(a[up])], allr[lo][np.argmin(a[lo])]
        top = np.abs(a[rows]).max()
        comps.append(dict(s=s, a=a, vu=float(vu[iu]), vl=float(vl[il]), su=float(-a[iu] / top), sl=float(-a[il] / top),
                          iu=int(iu), il=int(il), use=float(np.abs(s).mean() * top)))
    return dict(r=r, comps=comps, K=k, X=X, rows=rows)


def pick(D, pos1):
    c = D["comps"]
    out1 = [j for j, q in enumerate(c) if q["vu"] >= 1.25 and q["vl"] >= 1.25 and q["su"] > 0.2 and q["sl"] > 0.2]
    mid = [j for j, q in enumerate(c) if 0.75 <= q["vu"] <= 1.25 and 0.75 <= q["vl"] <= 1.25 and q["su"] > 0.2 and q["sl"] > 0.2]
    if not mid:      # fall back: the most used component with a sink near the main sink on either side
        mid = [j for j, q in enumerate(c) if (0.75 <= q["vu"] <= 1.25) or (0.75 <= q["vl"] <= 1.25)]
    j1 = min(out1, key=lambda j: np.hypot(c[j]["vu"] - pos1[0], c[j]["vl"] - pos1[1])) if out1 else None
    j2 = max([j for j in mid if j != j1], key=lambda j: c[j]["use"]) if [j for j in mid if j != j1] else None
    return j1, j2


def share(D, j1, j2):
    c = D["comps"]
    if j1 is None or j2 is None:
        return None, None, None
    q1, q2 = c[j1], c[j2]
    # sink strength in each event: activation x the map's sink depth (mean of the two sides)
    k1 = (q1["su"] + q1["sl"]) / 2 * np.abs(q1["a"]).max()
    k2 = (q2["su"] + q2["sl"]) / 2 * np.abs(q2["a"]).max()
    c1, c2 = np.maximum(q1["s"], 0) * k1, np.maximum(q2["s"], 0) * k2
    sh = np.where(c1 + c2 > 0, c1 / np.maximum(c1 + c2, 1e-12), np.nan)
    return sh, c1, c2


def best_theta(sh, t):
    m = ((t == 1) | (t == 2)) & np.isfinite(sh)
    best = None
    for th in np.arange(0.05, 0.951, 0.01):
        p = sh[m] >= th
        tpr = (p & (t[m] == 1)).sum() / max((t[m] == 1).sum(), 1)
        tnr = (~p & (t[m] == 2)).sum() / max((t[m] == 2).sum(), 1)
        ba = (tpr + tnr) / 2
        if best is None or ba > best[0]:
            best = (ba, th)
    return float(best[1]), float(best[0])


def types_from(sh, th, c1=None, c2=None):
    """Within the recording: a 2-group Gaussian mixture on log(c1 / c2), DS1 / DS2 at posterior >= 0.8 (the templates'
    cut does not carry across mice: component scales differ)."""
    from sklearn.mixture import GaussianMixture
    lr = np.log((c1 + 1e-3 * np.median(c1 + c2)) / (c2 + 1e-3 * np.median(c1 + c2)))
    g = GaussianMixture(2, n_init=5, random_state=0).fit(lr[:, None])
    hi = int(np.argmax(g.means_.ravel()))
    p1 = g.predict_proba(lr[:, None])[:, hi]
    return np.where(p1 >= 0.8, 1, np.where(p1 <= 0.2, 2, 3)), lr


out, save = {}, {}
for taper in (None, 60.0):
    tk = "none" if taper is None else str(int(taper))
    D = {lab: decompose(lab, taper) for lab in LABS}
    # templates: their own DS1 component (best AUC) gives the signature position; theta from their own split
    tpl = {}
    for lab in C.TEMPL:
        t = C.old_types(R[lab])
        m = (t == 1) | (t == 2)
        aucs = [roc_auc_score((t[m] == 1).astype(int), q["s"][m]) for q in D[lab]["comps"]]
        j1 = int(np.argmax(aucs))
        q = D[lab]["comps"][j1]
        _, j2 = pick(D[lab], (q["vu"], q["vl"]))
        sh, _, _ = share(D[lab], j1, j2)
        th, ba = best_theta(sh, t)
        tpl[lab] = dict(j1=j1, j2=j2, pos=(q["vu"], q["vl"]), auc=float(aucs[j1]), theta=th, bal_acc=ba)
        print(tk, lab, "template DS1 comp", j1, "AUC %.2f" % aucs[j1], "sinks v %.2f / %.2f" % (q["vu"], q["vl"]),
              "DS2 comp", j2, "theta %.2f (balanced accuracy %.2f)" % (th, ba))
    pos = tuple(np.mean([tpl[l]["pos"] for l in C.TEMPL], axis=0))
    theta = float(np.mean([tpl[l]["theta"] for l in C.TEMPL]))
    res = dict(templates=tpl, pos=pos, theta=theta, mice={})
    for lab in LABS:
        if lab in C.TEMPL:
            other = tpl[[l for l in C.TEMPL if l != lab][0]]
            p_, th_ = other["pos"], other["theta"]
        else:
            p_, th_ = pos, theta
        j1, j2 = pick(D[lab], p_)
        sh, c1, c2 = share(D[lab], j1, j2)
        r = R[lab]
        old = C.old_types(r)
        comps = [dict(vu=q["vu"], vl=q["vl"], su=q["su"], sl=q["sl"], use=q["use"]) for q in D[lab]["comps"]]
        if sh is None:
            res["mice"][lab] = dict(j1=j1, j2=j2, comps=comps, verdict="no DS1 component (no sinks outward of the main "
                                                                         "sink on both sides)")
            print(tk, lab, "no DS1 component; comps", [(round(q["vu"], 2), round(q["vl"], 2)) for q in D[lab]["comps"]])
            save["types|%s|%s" % (tk, lab)] = np.full(r.n, 2)
            save["share|%s|%s" % (tk, lab)] = np.zeros(r.n)
            continue
        typ, lr = types_from(sh, th_, c1, c2)
        bo = (old != 3) & (typ != 3)
        o = dict(j1=j1, j2=j2, theta=th_, comps=comps,
                 new={q: int((typ == q).sum()) for q in (1, 2, 3)}, old={q: int((old == q).sum()) for q in (1, 2, 3)},
                 agree=float((old[bo] == typ[bo]).mean()) if bo.any() else None,
                 si_old=r._si_without(old), si_new=r._si_without(typ))
        res["mice"][lab] = o
        save["types|%s|%s" % (tk, lab)] = typ
        save["share|%s|%s" % (tk, lab)] = lr
        save["map1|%s|%s" % (tk, lab)] = D[lab]["comps"][j1]["a"]
        save["map2|%s|%s" % (tk, lab)] = D[lab]["comps"][j2]["a"]
        print(tk, lab, "DS1 comp %d (v %.2f/%.2f) DS2 comp %d (v %.2f/%.2f)" % (
            j1, D[lab]["comps"][j1]["vu"], D[lab]["comps"][j1]["vl"], j2, D[lab]["comps"][j2]["vu"], D[lab]["comps"][j2]["vl"]),
            "theta %.2f" % th_, "new", o["new"], "old", o["old"], "agree", None if o["agree"] is None else round(o["agree"], 2),
            "SI old", None if o["si_old"] is None else round(o["si_old"], 2),
            "new", None if o["si_new"] is None else round(o["si_new"], 2))
    out[tk] = res
json.dump(out, open(os.path.join(OUTD, "sig7.json"), "w"), indent=1, default=float)
np.savez_compressed(os.path.join(OUTD, "sig7.npz"), **save)
