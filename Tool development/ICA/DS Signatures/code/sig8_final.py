"""SIG 8 (attempt 7, the method kept). ICA finds each recording's DS1 and DS2 generators; their sink positions seed the
split of the events in the plane of per-event sink positions (upper blade x lower blade).

  python sig8_final.py

What the two perfectly separated controls (m26, m61) teach (the signature):
  In an event-wise ICA (one observation per DS: its CSD depth profile at the peak), DS1 has a component of its own whose
  sinks sit OUTWARD of the recording's main DS sink on BOTH blades at once (about 1.5-1.8 x the granule-to-main-sink
  distance); its activation marks the old DS1s almost perfectly (AUC 0.99, 1.00). In the plane of per-event sink
  positions the DS1s form a separate cluster there.

Per recording:
 1. Event-wise ICA (sig7 decompose: battery csd_peak, bad contacts filled, sigma 0.8 contact smoothing, dentate rows,
    PCA 95%, FastICA). The DS1 component: sinks outward of the main sink on both blades (v >= 1.25), nearest the
    templates' DS1 positions; the DS2 component: sinks at the main sink on both blades (v 0.75-1.25), most used. In the
    templates, the DS1 component is the one that best marks their old DS1s; in the leave-one-out check, the one nearest
    the other template's position.
 2. Each event's sink position on each blade: the centroid of the sink's upper half, in um from that blade's
    granule-layer source (H3, 20 um contacts). The two components' sinks measured the same way.
 3. A 2-group Gaussian mixture in that plane, started at the DS1 and the DS2 components' sink positions (weights 0.1 /
    0.9). DS1 / DS2 at posterior >= 0.8, DS3 between. A recording with no DS1 component is not split.
 4. Also with the depth de-blur (taper exp(-(d/100 um)^4) around each event's deepest sink, per blade) for comparison.
"""
import json
import os
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d
from sklearn.metrics import roc_auc_score
from sklearn.mixture import GaussianMixture

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402

_src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sig7_distal.py"), encoding="utf-8").read()
exec(_src.split("out, save = {}, {}")[0])          # decompose, pick, share (the ICA side of attempt 6)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUTD = os.path.join(ROOT, "data")
POST = 0.8


def mol_rows(r, side):
    lm = r.landmarks
    rows = np.arange(64)
    v = r.v(rows, side)
    sel = ((rows <= lm["GU"]) if side == "upper" else (rows >= lm["GL"])) & (v > 0.15) & (v < 2.8)
    return rows[sel & np.isin(rows, C.dentate_rows(r)[1:-1])]


def centroid_um(r, prof, side, taper=None):
    mol = mol_rows(r, side)
    g = r.landmarks["GU"] if side == "upper" else r.landmarks["GL"]
    p = -np.asarray(prof, float)[mol]
    if taper:
        i0 = int(np.argmax(p))
        p = p * np.exp(-((np.abs(mol - mol[i0]) * C.PITCH) / taper) ** 4)
    p = np.maximum(p, 0)
    if p.max() <= 0:
        return np.nan
    i0 = int(np.argmax(p))
    h = p[i0] / 2
    lo = hi = i0
    while lo > 0 and p[lo - 1] > h:
        lo -= 1
    while hi < p.size - 1 and p[hi + 1] > h:
        hi += 1
    w = p[lo:hi + 1] - h
    return float(abs((w * mol[lo:hi + 1]).sum() / w.sum() - g) * C.PITCH)


def positions(r, taper=None):
    X = gaussian_filter1d(C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows)), 0.8, axis=1, mode="nearest")
    return np.array([[centroid_um(r, X[e], s, taper) for s in ("upper", "lower")] for e in range(r.n)])


def comp_pos(r, a):
    return np.array([centroid_um(r, a, s) for s in ("upper", "lower")])


def gmm_split(P, m1, m2):
    ok = np.isfinite(P).all(axis=1)
    g = GaussianMixture(2, covariance_type="full", means_init=np.stack([m1, m2]), weights_init=[0.1, 0.9],
                        random_state=0, max_iter=500).fit(P[ok])
    # the DS1 group is the one whose center is farther from the granule layer
    d1 = np.argmax(g.means_.sum(axis=1))
    p1 = np.full(P.shape[0], np.nan)
    p1[ok] = g.predict_proba(P[ok])[:, d1]
    typ = np.where(~np.isfinite(p1), 3, np.where(p1 >= POST, 1, np.where(p1 <= 1 - POST, 2, 3)))
    return typ, p1, g.means_[d1], g.means_[1 - d1]


D = {lab: decompose(lab, None) for lab in C.TEMPL + C.TARGETS}
tpl = {}
for lab in C.TEMPL:
    t = C.old_types(R[lab])
    m = (t == 1) | (t == 2)
    aucs = [roc_auc_score((t[m] == 1).astype(int), q["s"][m]) for q in D[lab]["comps"]]
    j1 = int(np.argmax(aucs))
    q = D[lab]["comps"][j1]
    tpl[lab] = dict(j1=j1, auc=float(aucs[j1]), v=(q["vu"], q["vl"]), um=comp_pos(R[lab], q["a"]).tolist())
vpos = tuple(np.mean([tpl[l]["v"] for l in C.TEMPL], axis=0))

out, save = {"templates": tpl, "mice": {}}, {}
for lab in C.TEMPL + C.TARGETS:
    r = R[lab]
    if lab in C.TEMPL:
        other = tpl[[l for l in C.TEMPL if l != lab][0]]
        j1, j2 = pick(D[lab], other["v"])
        j1_own = tpl[lab]["j1"]
    else:
        j1, j2 = pick(D[lab], vpos)
        j1_own = None
    old = C.old_types(r)
    o = dict(old={q: int((old == q).sum()) for q in (1, 2, 3)}, si_old=r._si_without(old), j1=j1, j2=j2,
             comps=[dict(v=(q["vu"], q["vl"]), um=comp_pos(r, q["a"]).tolist()) for q in D[lab]["comps"]])
    for tk, taper in (("raw", None), ("deblur100", 100.0)):
        P = positions(r, taper)
        save["P|%s|%s" % (tk, lab)] = P
        if j1 is None or j2 is None:
            typ, p1 = np.full(r.n, 2), np.zeros(r.n)
            o[tk] = dict(verdict="no DS1 component: one family of DSs, not split",
                         new={1: 0, 2: int(r.n), 3: 0})
        else:
            m1, m2 = comp_pos(r, D[lab]["comps"][j1]["a"]), comp_pos(r, D[lab]["comps"][j2]["a"])
            if not (np.isfinite(m1).all() and np.isfinite(m2).all()):
                m1 = np.nanmean(P, axis=0) * 1.6
                m2 = np.nanmean(P, axis=0)
            typ, p1, c1, c2 = gmm_split(P, m1, m2)
            bo = (old != 3) & (typ != 3)
            o[tk] = dict(seed_ds1=m1.tolist(), seed_ds2=m2.tolist(), center_ds1=c1.tolist(), center_ds2=c2.tolist(),
                         new={q: int((typ == q).sum()) for q in (1, 2, 3)},
                         agree=float((old[bo] == typ[bo]).mean()) if bo.any() else None, si_new=r._si_without(typ))
        save["types|%s|%s" % (tk, lab)] = typ
        save["p1|%s|%s" % (tk, lab)] = p1
        print(lab, tk, "DS1 comp", j1, "DS2 comp", j2, "| new", o[tk]["new"], "old", o["old"],
              "agree", None if o[tk].get("agree") is None else round(o[tk]["agree"], 2),
              "SI old", None if o["si_old"] is None else round(o["si_old"], 2),
              "new", None if o[tk].get("si_new") is None else round(o[tk]["si_new"], 2),
              "| DS1 center", np.round(o[tk].get("center_ds1", [np.nan, np.nan]), 0),
              "DS2 center", np.round(o[tk].get("center_ds2", [np.nan, np.nan]), 0))
    if lab in C.TEMPL:
        o["picked_own_DS1_comp"] = j1 == j1_own
    if j1 is not None:
        save["map1|%s" % lab] = D[lab]["comps"][j1]["a"]
    if j2 is not None:
        save["map2|%s" % lab] = D[lab]["comps"][j2]["a"]
    out["mice"][lab] = o
json.dump(out, open(os.path.join(OUTD, "sig8.json"), "w"), indent=1, default=float)
np.savez_compressed(os.path.join(OUTD, "sig8.npz"), **save)
