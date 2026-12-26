"""EV 2 (Kilosort round, attempt 4). The ICA split refitted with the units' evidence in every step; certainty from
bootstrap refits.

  python ev2_em.py [ks|mua]      -> data/ev2_<src>.json, data/ev2_<src>.npz

The model, per recording: two groups (DS1, DS2). Within a group, the sink positions (upper, lower blade; sig8) are a 2-D
Gaussian fitted to the data, and the units' residual recruitment (z units of the recording's own DS2 spread; Kilosort,
or the unsorted multi-unit activity) follows the units' signature, FIXED from the template (m26: DS1 well below DS2);
the two are independent within a group (they are measured on different things). EM from sig8's start (the recording's
own ICA DS1 / DS2 generators; without a DS1 generator, the templates' DS1 / DS2 ratio x its DS2 generator).
  CSD alone   = the same EM without the unit term (sig8's split)
  units alone = the units' signature only, the DS1 share fitted
  both        = CSD and units together
DS1 / DS2 at posterior >= 0.8, DS3 between. Certainty: 200 bootstrap refits (events resampled, same start, each refit
applied to every event); an event is stable when it gets the same type in >= 95% of them.
"""
import json
import os
import sys

import numpy as np
from scipy.stats import multivariate_normal as mvn, norm

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = np.load(os.path.join(ROOT, "data", "sig8.npz"))
S8 = json.load(open(os.path.join(ROOT, "data", "sig8.json")))
K6 = np.load(os.path.join(ROOT, "data", "ks6.npz"))
MP = os.path.join(ROOT, "data", "mua2.npz")
MU = dict(np.load(MP)) if os.path.isfile(MP) else {}
SRC = sys.argv[1] if len(sys.argv) > 1 else "ks"
TEMPLATE_UNITS = sys.argv[2].split(",") if len(sys.argv) > 2 else ["m26"]
POST, NBOOT, RIDGE = 0.8, 200, 4.0
KS_LABS = ("m26", "m22", "m2", "m21")
ALL = ("m26", "m61", "m60", "m59", "m22", "m2", "m21")
RAT = np.array([1.69, 1.68])         # ev1: the templates' DS1 / DS2 sink-position ratio (m26, m61)


def unit_res(lab):
    if SRC == "ks" and lab in KS_LABS:
        return K6["res|" + lab], "Kilosort"
    if "res|" + lab in MU:
        return MU["res|" + lab], "MUA"
    return None, None


def zscore(res, ref):
    med = np.median(res[ref]); sd = 1.4826 * np.median(np.abs(res[ref] - med))
    return (res - med) / sd


def loglik(P, z, par, unit, use_csd):
    n = P.shape[0]
    L = np.zeros((n, 2)) + np.log(np.maximum(np.asarray(par["pi"]), 1e-9))
    if use_csd:
        for k in (0, 1):
            L[:, k] += mvn(par["mu"][k], par["cov"][k], allow_singular=True).logpdf(P)
    if unit is not None:
        L[:, 0] += norm(unit[0], unit[1]).logpdf(z)
        L[:, 1] += norm(0, 1).logpdf(z)
    return L


def post(L):
    L = L - L.max(axis=1, keepdims=True)
    g = np.exp(L)
    return g / g.sum(axis=1, keepdims=True)


def em(P, z, m1, m2, unit, use_csd, it=500):
    c0 = np.cov(P.T) * 0.25 + np.eye(2) * RIDGE
    par = dict(mu=[np.asarray(m1, float), np.asarray(m2, float)], cov=[c0.copy(), c0.copy()], pi=np.array([0.1, 0.9]))
    for _ in range(it):
        g = post(loglik(P, z, par, unit, use_csd))
        pi = g.mean(axis=0)
        if use_csd:
            for k in (0, 1):
                wk = g[:, k]
                if wk.sum() < 2:
                    continue
                par["mu"][k] = (wk[:, None] * P).sum(axis=0) / wk.sum()
                d = P - par["mu"][k]
                par["cov"][k] = (wk[:, None, None] * np.einsum("ni,nj->nij", d, d)).sum(axis=0) / wk.sum() + np.eye(2) * RIDGE
        done = np.abs(pi - par["pi"]).max() < 1e-7
        par["pi"] = pi
        if done:
            break
    # the DS1 group is the one farther from the granule layer
    if use_csd and par["mu"][0].sum() < par["mu"][1].sum():
        par = dict(mu=par["mu"][::-1], cov=par["cov"][::-1], pi=par["pi"][::-1])
    return post(loglik(P, z, par, unit, use_csd))[:, 0], par


def types_of(p):
    return np.where(p >= POST, 1, np.where(p <= 1 - POST, 2, 3))


def run(P, z, m1, m2, unit, use_csd):
    p, par = em(P, z, m1, m2, unit, use_csd)
    t = types_of(p)
    rng = np.random.default_rng(0)
    same = np.zeros(P.shape[0])
    for _ in range(NBOOT):
        b = rng.choice(P.shape[0], P.shape[0], replace=True)
        _, pb = em(P[b], None if z is None else z[b], m1, m2, unit, use_csd)
        same += types_of(post(loglik(P, z, pb, unit, use_csd))[:, 0]) == t
    return p, t, same / NBOOT, par


def summ(t, s, par):
    return dict(n={q: int((t == q).sum()) for q in (1, 2, 3)}, stable=float((s >= 0.95).mean()),
                ds1_stable=float((s[t == 1] >= 0.95).mean()) if (t == 1).any() else None,
                mu=[np.asarray(m).tolist() for m in par["mu"]], pi=np.asarray(par["pi"]).tolist())


# ---- the units' signature from the template(s), in z units of each template's DS2s
zs = []
for tl in TEMPLATE_UNITS:
    res_t, _ = unit_res(tl)
    tt = np.asarray(Z["types|raw|%s" % tl], int)
    zt = zscore(res_t, tt == 2)
    zs.append(zt[tt == 1])
zs = np.concatenate(zs)
UNIT = (float(zs.mean()), float(zs.std(ddof=1)))
print("units' signature (%s, %s): DS1 at z %.2f, sd %.2f" % ("+".join(TEMPLATE_UNITS), SRC, UNIT[0], UNIT[1]), flush=True)

out, save = {"unit_signature": UNIT, "src": SRC, "templates": TEMPLATE_UNITS}, {}
for lab in ALL:
    r = C.R[lab]
    P = Z["P|raw|%s" % lab]
    ok = np.isfinite(P).all(axis=1)
    o8 = S8["mice"][lab]
    if o8["j1"] is not None:
        m1, m2 = np.array(o8["raw"]["seed_ds1"]), np.array(o8["raw"]["seed_ds2"])
        start = "own ICA generators"
    else:
        m2 = np.array(o8["comps"][o8["j2"]]["um"]) if o8["j2"] is not None else np.nanmedian(P, axis=0)
        m1 = RAT * m2
        start = "templates' ratio x own DS2 generator"
    res, src = unit_res(lab)
    Pk = P[ok]
    o = dict(start=start, units_from=src)
    pC, tC, sC, parC = run(Pk, None, m1, m2, None, True)
    o["csd"] = summ(tC, sC, parC)
    res_t = {"C": (tC, pC, sC)}
    if res is not None:
        ref = np.zeros(r.n, bool); ref[np.where(ok)[0][tC == 2]] = True
        z = zscore(res, ref)
        zk = z[ok]
        pU, tU, sU, parU = run(Pk, zk, m1, m2, UNIT, False)
        pB, tB, sB, parB = run(Pk, zk, m1, m2, UNIT, True)
        o["units"], o["both"] = summ(tU, sU, parU), summ(tB, sB, parB)
        sel = (tC != 3) & (tU != 3)
        o["agree_csd_units"] = float((tC[sel] == tU[sel]).mean()) if sel.any() else None
        o["csd_ds1_kept"] = int(((tC == 1) & (tB == 1)).sum())
        o["csd_ds1_lost"] = int(((tC == 1) & (tB != 1)).sum())
        o["added"] = int(((tC != 1) & (tB == 1)).sum())
        res_t.update({"U": (tU, pU, sU), "B": (tB, pB, sB)})
        save["z|" + lab] = z
    full = {}
    for nm, (t, p, s) in res_t.items():
        tt = np.full(r.n, 3); tt[ok] = t
        pp = np.full(r.n, np.nan); pp[ok] = p
        ss = np.full(r.n, np.nan); ss[ok] = s
        save["t%s|%s" % (nm, lab)], save["p%s|%s" % (nm, lab)], save["s%s|%s" % (nm, lab)] = tt, pp, ss
        full[nm] = tt
    o["si"] = {nm: r._si_without(t) for nm, t in full.items()}
    out[lab] = o
    f = lambda v: "n/a" if v is None else ("%.2f" % v)
    line = "%-4s CSD %s stable %.0f%% (DS1 %s) SI %s" % (lab, [o["csd"]["n"][q] for q in (1, 2, 3)], 100 * o["csd"]["stable"],
                                                         f(o["csd"]["ds1_stable"]), f(o["si"]["C"]))
    if res is not None:
        line += " | units (%s) %s share %.3f | both %s stable %.0f%% (DS1 %s) SI %s | agree %s | CSD DS1 kept %d lost %d added %d" % (
            src, [o["units"]["n"][q] for q in (1, 2, 3)], o["units"]["pi"][0], [o["both"]["n"][q] for q in (1, 2, 3)],
            100 * o["both"]["stable"], f(o["both"]["ds1_stable"]), f(o["si"]["B"]), f(o["agree_csd_units"]),
            o["csd_ds1_kept"], o["csd_ds1_lost"], o["added"])
    print(line, flush=True)
tag = SRC + ("" if TEMPLATE_UNITS == ["m26"] else "_" + "+".join(TEMPLATE_UNITS))
json.dump(out, open(os.path.join(ROOT, "data", "ev2_%s.json" % tag), "w"), indent=1, default=float)
np.savez_compressed(os.path.join(ROOT, "data", "ev2_%s.npz" % tag), **save)
