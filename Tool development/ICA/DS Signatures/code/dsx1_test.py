"""DSX 1. Match each event to the other recordings' DS1 and DS2 templates (sinks + cells); events too far from both = DSX.

Templates: the controls whose DS1s are settled (m26, m61, m60; ev4 s30 types). Per type: the mean CSD at the peak
(+-3 ms) on a common depth grid (um from midway between the granule layers), each event scaled to unit norm, and the
cells' residual z (median/MAD over all of a recording's events).
Per event: cosine to the DS1 and DS2 templates on the rows the recording has; cells log-likelihood under each type.
Too far = best cosine below the 5th percentile of the template events' own best cosine (leave-one-recording-out),
or the cells outside the 1st..99th percentile of that type. Too far -> DSX. The rest: the nearer template, with cells.
  python dsx1_test.py [labs]
"""
import json
import os
import sys

import numpy as np
from scipy.stats import mannwhitneyu, norm

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402
from sinkpanel import csd_all, index_of, split_row  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
M = np.load(os.path.join(D, "mua2.npz"))
EM = np.load(os.path.join(D, "ev4_mua_m26+m61_s30.npz"))
REF = os.environ.get("DSX_REF", "m26,m61,m60").split(",")
LABS = sys.argv[1].split(",") if len(sys.argv) > 1 else ["m22", "m21", "m59", "m2"]
OUTW = np.arange(-40, 421, 20.0)          # um outward from each blade's own granule layer
SCALE = os.environ.get("DSX_SCALE") == "1"  # 1: in units of the recording's own granule-to-sink distance
GRID = np.r_[-OUTW[::-1], OUTW]


def prof(lab):
    r = C.R[lab]
    X = csd_all(r)
    tm = np.asarray(r.t_ms, float)
    at0 = X[:, :, np.abs(tm) <= 3.0].mean(axis=2)
    rows = C.dentate_rows(r)
    L = r.landmarks
    P = np.full((at0.shape[0], GRID.size), np.nan)
    for half, g0, sg, key in ((slice(0, OUTW.size), L["GU"], -1, "gcl_to_sink_upper_um"),
                              (slice(OUTW.size, None), L["GL"], 1, "gcl_to_sink_lower_um")):
        o = sg * (rows - g0) * C.PITCH                      # outward distance of each row from this blade's GCL
        if SCALE:
            o = o / L[key] * 300.0
        sel = o >= -60
        oo, ix = o[sel], rows[sel]
        order = np.argsort(oo); oo, ix = oo[order], ix[order]
        want = OUTW[::-1] if sg < 0 else OUTW
        ins = (want >= oo.min()) & (want <= oo.max())
        for e in range(at0.shape[0]):
            v = np.full(want.size, np.nan); v[ins] = np.interp(want[ins], oo, at0[e, ix])
            P[e, half] = v
    z = M["res|" + lab]
    z = (z - np.median(z)) / (1.4826 * np.median(np.abs(z - np.median(z))))
    return P, z, at0, rows


def cos(P, T):
    ok = ~np.isnan(P) & ~np.isnan(T)[None, :]
    A = np.where(ok, P, 0.0); B = np.where(ok, T[None, :], 0.0)
    return (A * B).sum(1) / np.maximum(np.linalg.norm(A, axis=1) * np.linalg.norm(B, axis=1), 1e-12)


def templates(labs):
    T, Zs = {1: [], 2: []}, {1: [], 2: []}
    for lab in labs:
        P, z, _, _ = prof(lab)
        t = np.asarray(EM["tB|" + lab], int)
        for c in (1, 2):
            Q = P[t == c] / np.linalg.norm(np.nan_to_num(P[t == c]), axis=1, keepdims=True)
            T[c].append(np.nanmean(Q, axis=0)); Zs[c].append(z[t == c])
    return {c: np.nanmean(T[c], axis=0) for c in (1, 2)}, {c: np.concatenate(Zs[c]) for c in (1, 2)}


# how close a real DS1/DS2 sits to its own template, recording left out
own = []
for lab in REF:
    T, _ = templates([q for q in REF if q != lab])
    P, _, _, _ = prof(lab)
    t = np.asarray(EM["tB|" + lab], int)
    best = np.maximum(cos(P, T[1]), cos(P, T[2]))
    own.append(best[(t == 1) | (t == 2)])
own = np.concatenate(own)
FLOOR = float(np.percentile(own, 5))
T, ZS = templates(REF)
mu = {c: float(np.median(ZS[c])) for c in (1, 2)}
sd = {c: float(1.4826 * np.median(np.abs(ZS[c] - mu[c]))) for c in (1, 2)}
lo = float(min(np.percentile(ZS[1], 1), np.percentile(ZS[2], 1)))
hi = float(max(np.percentile(ZS[1], 99), np.percentile(ZS[2], 99)))
print("templates from %s; cosine floor (5th pct of real events, recording left out) %.2f; cells range %.1f..%.1f"
      % (REF, FLOOR, lo, hi))
print("cells: DS1 z %.2f sd %.2f, DS2 z %.2f sd %.2f" % (mu[1], sd[1], mu[2], sd[2]))
out = {}
for lab in LABS:
    P, z, at0, rows = prof(lab)
    c1, c2 = cos(P, T[1]), cos(P, T[2])
    far = (np.maximum(c1, c2) < FLOOR) | (z < lo) | (z > hi)
    # nearer template on the sinks, weighed with the cells (both as log-likelihoods; sinks via a logistic on cosine gap)
    llr = 20.0 * (c1 - c2) + (norm.logpdf(z, mu[1], sd[1]) - norm.logpdf(z, mu[2], sd[2]))
    t = np.where(llr > 0, 1, 2); t[far] = 3
    sink_only = np.where(c1 > c2, 1, 2); sink_only[far] = 3
    old = np.asarray(C.old_types(C.R[lab]), int); kept = np.asarray(EM["tB|" + lab], int)
    o = dict(n_dsx=int(far.sum()), n=[int((t == q).sum()) for q in (1, 2)],
             n_sink=[int((sink_only == q).sum()) for q in (1, 2)])
    for nm, tt in (("old", old), ("ICA+cells", kept), ("sinks only, DSX out", sink_only), ("sinks+cells, DSX out", t)):
        s = index_of(at0, tt, rows)
        n1, n2 = int((tt == 1).sum()), int((tt == 2).sum())
        a = p = None
        if n1 >= 2 and n2 >= 2:
            u = mannwhitneyu(z[tt == 2], z[tt == 1], alternative="greater")
            a, p = u.statistic / (n1 * n2), u.pvalue
        o[nm] = dict(n1=n1, n2=n2, n3=int((tt == 3).sum()), sep=s, auc=a, p=p)
        print("%-4s %-22s DS1 %3d DS2 %3d DSX/DS3 %3d  sep %s  cells AUC %s P %s" % (
            lab, nm, n1, n2, int((tt == 3).sum()), "n/a" if s is None else "%.2f" % s,
            "n/a" if a is None else "%.2f" % a, "n/a" if p is None else "%.2g" % p))
    print("     DSX: %d of %d (sinks too far %d, cells too far %d); best cosine median %.2f vs real events %.2f"
          % (far.sum(), len(far), int((np.maximum(c1, c2) < FLOOR).sum()), int(((z < lo) | (z > hi)).sum()),
             np.median(np.maximum(c1, c2)), np.median(own)))
    print("     DS1 events:", np.where(t == 1)[0].tolist()[:40])
    o["ds1_events"] = np.where(t == 1)[0].tolist(); o["dsx_events"] = np.where(far)[0].tolist()
    out[lab] = o
json.dump(dict(floor=FLOOR, out=out), open(os.path.join(D, "dsx1.json"), "w"), indent=1, default=float)
