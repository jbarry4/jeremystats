"""KS 6 (attempt 1 of the Kilosort round). Three classifiers per matched control, and how certain each is.

  python ks6_combine.py      -> data/ks6.json, data/ks6.npz

  A  CSD alone (sig8): each recording's own ICA DS1 / DS2 generators seed a 2-group Gaussian mixture over the events'
     sink positions (upper, lower blade).
  B  Kilosort alone: event-wise ICA on the units' DS-locked firing (ks5); the "silence" component (the one whose units
     load most negatively: events where the dentate units fire LESS than usual for a DS) seeds nothing by itself, so its
     activation is split by a 2-group Gaussian mixture (DS1 = the group with the component switched on).
     Also B2: the residual recruitment (recruitment beyond what the DS's size predicts, Theil-Sen line per recording),
     a 1-D mixture started at m26's signature (DS1 0.85 log2 below the line, DS2 on it).
  C  Combined: joint event-wise ICA on CSD + units (ks5); the DS1 component must have BOTH signatures (sinks outward of
     the main sink on both blades, v >= 1.25, and its units loading negatively, mean < -0.1). Its sink positions and m26's
     recruitment deficit seed a 3-D Gaussian mixture over (upper sink, lower sink, residual recruitment); the DS2 seed is
     sig8's DS2 generator's sinks with no deficit. No such component: one family, not split.
All: DS1 / DS2 at posterior >= 0.8, DS3 between. Certainty: 200 bootstrap refits (events resampled, same seeds); an
event is "stable" when its type is the same in >= 95% of them.
"""
import json
import os
import sys

import numpy as np
from scipy.stats import theilslopes
from sklearn.mixture import GaussianMixture

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = np.load(os.path.join(ROOT, "data", "sig8.npz"))
S8 = json.load(open(os.path.join(ROOT, "data", "sig8.json")))
F = np.load(os.path.join(ROOT, "data", "ks3.npz"))
K5 = json.load(open(os.path.join(ROOT, "data", "ks5.json")))
Z5 = np.load(os.path.join(ROOT, "data", "ks5.npz"))
POST, NBOOT = 0.8, 200
DEFICIT = -0.85                          # m26: DS1s sit 0.85 log2 below the DS2 recruitment line (ks4)


def mol_rows(r, side):
    lm = r.landmarks
    rows = np.arange(64)
    v = r.v(rows, side)
    sel = ((rows <= lm["GU"]) if side == "upper" else (rows >= lm["GL"])) & (v > 0.15) & (v < 2.8)
    return rows[sel & np.isin(rows, C.dentate_rows(r)[1:-1])]


def centroid_um(r, prof, side):
    mol = mol_rows(r, side)
    g = r.landmarks["GU"] if side == "upper" else r.landmarks["GL"]
    p = np.maximum(-np.asarray(prof, float)[mol], 0)
    if p.max() <= 0:
        return np.nan
    i0 = int(np.argmax(p)); h = p[i0] / 2; lo = hi = i0
    while lo > 0 and p[lo - 1] > h:
        lo -= 1
    while hi < p.size - 1 and p[hi + 1] > h:
        hi += 1
    w = p[lo:hi + 1] - h
    return float(abs((w * mol[lo:hi + 1]).sum() / w.sum() - g) * C.PITCH)


def residual(lab):
    rec, ls = F["rec|" + lab], np.log2(F["size|" + lab])
    sl, ic, _, _ = theilslopes(rec, ls)
    return rec - (ic + sl * ls)


def fit(X, means, weights, cov="full"):
    return GaussianMixture(2, covariance_type=cov, means_init=np.asarray(means, float), weights_init=weights,
                           random_state=0, max_iter=500, reg_covar=1e-4).fit(X)


def classify(X, means, d1_rule, weights=(0.1, 0.9)):
    """Fit, then the DS1 group by d1_rule(means) -> index; posterior; types; bootstrap stability."""
    ok = np.isfinite(X).all(axis=1)
    g = fit(X[ok], means, list(weights))
    d1 = d1_rule(g.means_)
    p1 = np.full(X.shape[0], np.nan)
    p1[ok] = g.predict_proba(X[ok])[:, d1]
    typ = np.where(~np.isfinite(p1), 3, np.where(p1 >= POST, 1, np.where(p1 <= 1 - POST, 2, 3)))
    rng = np.random.default_rng(0)
    same = np.zeros(X.shape[0])
    idx = np.where(ok)[0]
    for _ in range(NBOOT):
        b = rng.choice(idx, idx.size, replace=True)
        try:
            gb = fit(X[b], means, list(weights))
        except Exception:  # noqa: BLE001
            continue
        db = d1_rule(gb.means_)
        pb = np.full(X.shape[0], np.nan)
        pb[ok] = gb.predict_proba(X[ok])[:, db]
        tb = np.where(~np.isfinite(pb), 3, np.where(pb >= POST, 1, np.where(pb <= 1 - POST, 2, 3)))
        same += tb == typ
    return typ, p1, same / NBOOT, g


def summary(typ, stab):
    return dict(n={q: int((typ == q).sum()) for q in (1, 2, 3)}, stable=float((stab >= 0.95).mean()),
                stable_ds1=float((stab[typ == 1] >= 0.95).mean()) if (typ == 1).any() else None)


out, save = {}, {}
for lab in ("m26", "m22", "m2", "m21"):
    r = C.R[lab]
    o8 = S8["mice"][lab]
    P = Z["P|raw|%s" % lab]
    res = residual(lab)
    rows = C.dentate_rows(r)
    o = {}
    # ---- A: CSD alone (sig8, with the same bootstrap)
    if o8["j1"] is not None:
        m1, m2 = np.array(o8["raw"]["seed_ds1"]), np.array(o8["raw"]["seed_ds2"])
        tA, pA, sA, _ = classify(P, [m1, m2], lambda M: int(np.argmax(M.sum(axis=1))))
    else:
        tA, pA, sA = np.full(r.n, 2), np.zeros(r.n), np.ones(r.n)
    o["A"] = summary(tA, sA)
    # ---- B: Kilosort alone, ICA on units
    comps = K5[lab]["ks"]
    cand = [j for j, q in enumerate(comps) if q["unit_mean"] < -0.1]
    if cand:
        j = min(cand, key=lambda j: comps[j]["unit_mean"])
        s = Z5["ksS|" + lab][:, j:j + 1]
        tB, pB, sB, _ = classify(s, [[np.percentile(s, 95)], [np.median(s)]], lambda M: int(np.argmax(M.ravel())))
        o["B"] = dict(summary(tB, sB), comp=j, unit_mean=comps[j]["unit_mean"])
    else:
        tB, pB, sB = np.full(r.n, 2), np.zeros(r.n), np.ones(r.n)
        o["B"] = dict(summary(tB, sB), comp=None)
    # ---- B2: residual recruitment alone
    tB2, pB2, sB2, gB2 = classify(res[:, None], [[DEFICIT], [0.0]], lambda M: int(np.argmin(M.ravel())))
    o["B2"] = dict(summary(tB2, sB2), centers=gB2.means_.ravel().tolist())
    # ---- C: combined (joint ICA component with both signatures -> 3-D mixture)
    jc = K5[lab]["joint"]
    cand = [j for j, q in enumerate(jc) if q["v"][0] is not None and q["v"][1] is not None and q["v"][0] >= 1.25
            and q["v"][1] >= 1.25 and q["unit_mean"] < -0.1]
    X3 = np.column_stack([P, res])
    if cand and o8["j2"] is not None:
        j = min(cand, key=lambda j: np.hypot(jc[j]["v"][0] - 1.8, jc[j]["v"][1] - 1.49) + abs(jc[j]["unit_mean"] + 0.29))
        A = Z5["jA|" + lab][:rows.size, j]
        full = np.zeros(64); full[rows] = A
        s1 = [centroid_um(r, full, sd) for sd in ("upper", "lower")]
        s2 = o8["comps"][o8["j2"]]["um"]
        if not np.isfinite(s1).all():
            s1 = list(np.nanmean(P, axis=0) * 1.6)
        tC, pC, sC, gC = classify(X3, [list(s1) + [DEFICIT], list(s2) + [0.0]],
                                  lambda M: int(np.argmax(M[:, 0] + M[:, 1] - 100 * M[:, 2])))
        o["C"] = dict(summary(tC, sC), comp=j, seed_ds1=list(map(float, s1)) + [DEFICIT], centers=gC.means_.tolist())
    else:
        tC, pC, sC = np.full(r.n, 2), np.zeros(r.n), np.ones(r.n)
        o["C"] = dict(summary(tC, sC), comp=None, verdict="no component with both signatures: one family")
    # agreement
    both = lambda a, b: float((a[(a != 3) & (b != 3)] == b[(a != 3) & (b != 3)]).mean()) if ((a != 3) & (b != 3)).any() else None
    o["agree_A_B"], o["agree_A_B2"], o["agree_A_C"] = both(tA, tB), both(tA, tB2), both(tA, tC)
    o["si"] = {k: r._si_without(t) for k, t in (("A", tA), ("B", tB), ("B2", tB2), ("C", tC))}
    for k, t, p, st in (("A", tA, pA, sA), ("B", tB, pB, sB), ("B2", tB2, pB2, sB2), ("C", tC, pC, sC)):
        save["types|%s|%s" % (k, lab)], save["p1|%s|%s" % (k, lab)], save["stab|%s|%s" % (k, lab)] = t, p, st
    save["res|" + lab] = res
    out[lab] = o
    f = lambda v: "n/a" if v is None else "%.2f" % v
    print("==", lab)
    for k in ("A", "B", "B2", "C"):
        q = o[k]
        print("  %-2s DS1/DS2/DS3 %s  stable %.0f%%  DS1 stable %s  SI %s  %s" % (
            k, [q["n"][1], q["n"][2], q["n"][3]], 100 * q["stable"], f(q["stable_ds1"]), f(o["si"][k]),
            {kk: q[kk] for kk in ("comp", "centers", "seed_ds1", "verdict") if kk in q}))
    print("  agreement with A: B %s, B2 %s, C %s" % (f(o["agree_A_B"]), f(o["agree_A_B2"]), f(o["agree_A_C"])))
json.dump(out, open(os.path.join(ROOT, "data", "ks6.json"), "w"), indent=1, default=float)
np.savez_compressed(os.path.join(ROOT, "data", "ks6.npz"), **save)
