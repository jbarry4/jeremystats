"""EV 4 (Kilosort round, attempt 6). As attempt 5 (ev3), with three changes found there:
  - "outward" is judged against the median of all the recording's events (the DS2 generator's own sinks can sit off the
    DS2 cloud, as in m26);
  - the DS1 group's spread is held near the templates' (their DS1 clusters are compact, ~10-20 um per blade): its
    covariance is shrunk toward the templates' with the weight of NU events, and its center toward the ICA generator
    with the weight of KAPPA events; the DS2 group starts as the bulk of the events (robust center and spread), not
    at the DS2 generator's sinks. Together, a small far cluster (m59's) is not swallowed by the DS2 cloud's tail;
  - the candidate is chosen by the cells' total evidence for its DS1 group (sum over its events of the units' log
    likelihood ratio, DS1 signature against DS2), which works for a group of one (m21).

  python ev4_cells_pick.py [mua|ks] [template labs, default m26,m61] [strength]   -> data/ev4_<tag>.json / .npz
  attempt 7 = the same with a strength: the DS1 center and spread held at the ICA generator and the templates'
  spread with the weight of that many events (e.g. 30), so the DS1 group cannot wander into the DS2 cloud.

(attempt 5's description follows)

Units' measure: residual recruitment (dentate firing in -10..+15 ms beyond what the DS's size predicts), as z of the
recording's own events (median / MAD of all of them, so the measure never depends on a split). Unsorted multi-unit
activity everywhere ("mua"), or Kilosort where there is a sort ("ks").
The units' signature: the templates' ICA DS1s, z mean and spread (DS2: the templates' ICA DS2s, mean and spread).

Per recording:
  1. Candidate DS1 generators: every ICA component (sig8) whose sinks sit outward of the DS2 generator on BOTH blades
     (>= 1.25x on each); none -> the templates' DS1 / DS2 ratio x the DS2 generator.
  2. Each candidate starts the CSD mixture (sig8's 2-group EM over the sink positions). Its DS1 group's cells are
     tested against its DS2 group's (one-sided Mann-Whitney, raw P): are they silent? The candidate whose DS1s are the
     most silent is kept (ties / no test possible -> sig8's own pick).
  3. From the kept candidate: CSD alone, units alone, both (sinks and cells in every EM step). DS1 / DS2 at posterior
     >= 0.8, DS3 between. Certainty: 200 bootstrap refits, an event is stable when it keeps its type in >= 95%.
"""
import json
import os
import sys

import numpy as np
from scipy.stats import mannwhitneyu, multivariate_normal as mvn, norm
from sklearn.covariance import MinCovDet

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = np.load(os.path.join(ROOT, "data", "sig8.npz"))
S8 = json.load(open(os.path.join(ROOT, "data", "sig8.json")))
K6 = np.load(os.path.join(ROOT, "data", "ks6.npz"))
MU = np.load(os.path.join(ROOT, "data", "mua2.npz"))
SRC = sys.argv[1] if len(sys.argv) > 1 else "mua"
TEMPL = sys.argv[2].split(",") if len(sys.argv) > 2 else ["m26", "m61"]
STRENGTH = float(sys.argv[3]) if len(sys.argv) > 3 else None      # attempt 7: NU = KAPPA = STRENGTH
POST, NBOOT, RIDGE, OUTWARD = 0.8, 200, 4.0, 1.25
NU, KAPPA = (10.0, 5.0) if STRENGTH is None else (STRENGTH, STRENGTH)
KS_LABS = ("m26", "m22", "m2", "m21")
ALL = ("m26", "m61", "m60", "m59", "m22", "m2", "m21")
RAT = np.array([1.69, 1.68])


def unit_z(lab):
    if SRC == "ks" and lab in KS_LABS:
        res, src = K6["res|" + lab], "Kilosort"
    else:
        res, src = MU["res|" + lab], "MUA"
    med = np.median(res); sd = 1.4826 * np.median(np.abs(res - med))
    return (res - med) / sd, src


def loglik(P, z, par, unit, use_csd):
    L = np.zeros((P.shape[0], 2)) + np.log(np.maximum(np.asarray(par["pi"]), 1e-9))
    if use_csd:
        for k in (0, 1):
            L[:, k] += mvn(par["mu"][k], par["cov"][k], allow_singular=True).logpdf(P)
    if unit is not None:
        L[:, 0] += norm(unit[0], unit[1]).logpdf(z)
        L[:, 1] += norm(unit[2], unit[3]).logpdf(z)
    return L


def post(L):
    L = L - L.max(axis=1, keepdims=True)
    g = np.exp(L)
    return g / g.sum(axis=1, keepdims=True)


def em(P, z, m1, m2, unit, use_csd, it=500):
    # DS2 starts as the bulk of the events (robust center and spread), so its own tail is not handed to DS1
    mcd = MinCovDet(random_state=0).fit(P)
    par = dict(mu=[np.asarray(m1, float), mcd.location_.copy()],
               cov=[COV1 + np.eye(2) * RIDGE, mcd.covariance_ + np.eye(2) * RIDGE], pi=np.array([0.1, 0.9]))
    for _ in range(it):
        g = post(loglik(P, z, par, unit, use_csd))
        pi = g.mean(axis=0)
        if use_csd:
            for k in (0, 1):
                wk = g[:, k]
                if k == 0:
                    # DS1: the mean held near the ICA generator (KAPPA events' weight), the spread near the templates'
                    par["mu"][0] = ((wk[:, None] * P).sum(axis=0) + KAPPA * np.asarray(m1, float)) / (wk.sum() + KAPPA)
                    d = P - par["mu"][0]
                    S = (wk[:, None, None] * np.einsum("ni,nj->nij", d, d)).sum(axis=0)
                    par["cov"][0] = (S + NU * COV1) / (wk.sum() + NU) + np.eye(2) * RIDGE
                elif wk.sum() >= 2:
                    par["mu"][1] = (wk[:, None] * P).sum(axis=0) / wk.sum()
                    d = P - par["mu"][1]
                    par["cov"][1] = (wk[:, None, None] * np.einsum("ni,nj->nij", d, d)).sum(axis=0) / wk.sum() + np.eye(2) * RIDGE
        done = np.abs(pi - par["pi"]).max() < 1e-7
        par["pi"] = pi
        if done:
            break
    if use_csd and par["mu"][0].sum() < par["mu"][1].sum():
        par = dict(mu=par["mu"][::-1], cov=par["cov"][::-1], pi=par["pi"][::-1])
    return post(loglik(P, z, par, unit, use_csd))[:, 0], par


def types_of(p):
    return np.where(p >= POST, 1, np.where(p <= 1 - POST, 2, 3))


def run(P, z, m1, m2, unit, use_csd, boot=True):
    p, par = em(P, z, m1, m2, unit, use_csd)
    t = types_of(p)
    if not boot:
        return p, t, None, par
    rng = np.random.default_rng(0)
    same = np.zeros(P.shape[0])
    for _ in range(NBOOT):
        b = rng.choice(P.shape[0], P.shape[0], replace=True)
        _, pb = em(P[b], None if z is None else z[b], m1, m2, unit, use_csd)
        same += types_of(post(loglik(P, z, pb, unit, use_csd))[:, 0]) == t
    return p, t, same / NBOOT, par


def silence(z, t):
    a, b = z[t == 1], z[t == 2]
    if a.size < 2 or b.size < 2:
        return dict(n1=int(a.size), p=None, auc=None, med1=float(np.median(a)) if a.size else None)
    u = mannwhitneyu(a, b, alternative="less")
    return dict(n1=int(a.size), p=float(u.pvalue), auc=float(1 - u.statistic / (a.size * b.size)),
                med1=float(np.median(a)), med2=float(np.median(b)))


def summ(t, s, par):
    return dict(n={q: int((t == q).sum()) for q in (1, 2, 3)},
                stable=None if s is None else float((s >= 0.95).mean()),
                ds1_stable=None if s is None or not (t == 1).any() else float((s[t == 1] >= 0.95).mean()),
                mu=[np.asarray(m).tolist() for m in par["mu"]], pi=np.asarray(par["pi"]).tolist())


# ---- the units' signature (templates' ICA types)
z1, z2 = [], []
for tl in TEMPL:
    zt, _ = unit_z(tl)
    tt = np.asarray(Z["types|raw|%s" % tl], int)
    z1.append(zt[tt == 1]); z2.append(zt[tt == 2])
z1, z2 = np.concatenate(z1), np.concatenate(z2)
UNIT = (float(z1.mean()), float(z1.std(ddof=1)), float(z2.mean()), float(z2.std(ddof=1)))
print("units' signature (%s, %s): DS1 z %.2f sd %.2f | DS2 z %.2f sd %.2f" % ("+".join(TEMPL), SRC, *UNIT), flush=True)
# the DS1 spread the templates show (sink positions; per blade, around each template's own DS1 center), pooled
_v = []
for tl in C.TEMPL:
    _t = np.asarray(Z["types|raw|%s" % tl], int)
    _q = Z["P|raw|%s" % tl][_t == 1]
    _v.append(np.nanvar(_q, axis=0, ddof=1))
COV1 = np.diag(np.mean(_v, axis=0))
print("templates' DS1 spread: sd %s um per blade" % np.round(np.sqrt(np.diag(COV1)), 1), flush=True)


def unit_llr(z):
    return norm(UNIT[0], UNIT[1]).logpdf(z) - norm(UNIT[2], UNIT[3]).logpdf(z)

out, save = {"unit_signature": UNIT, "src": SRC, "templates": TEMPL}, {}
for lab in ALL:
    r = C.R[lab]
    P = Z["P|raw|%s" % lab]
    ok = np.isfinite(P).all(axis=1)
    Pk = P[ok]
    z, src = unit_z(lab)
    zk = z[ok]
    o8 = S8["mice"][lab]
    m2 = np.array(o8["comps"][o8["j2"]]["um"]) if o8["j2"] is not None else np.nanmedian(P, axis=0)
    mid = np.median(Pk, axis=0)
    cands = []
    for k, c in enumerate(o8["comps"]):
        um = c["um"]
        if k == o8["j2"] or um[0] is None or um[1] is None:
            continue
        um = np.array(um, float)
        if (um >= OUTWARD * mid).all():
            cands.append(dict(name="ICA component %d" % k + (" (sig8's pick)" if k == o8["j1"] else ""), k=k,
                              um=um.tolist(), start=um))
    if not cands:
        cands.append(dict(name="templates' ratio x DS2 generator", k=None, um=(RAT * m2).tolist(), start=RAT * m2))
    # step 2: which candidate's DS1s are silent (CSD-alone split, cells only tested)
    for c in cands:
        pC, tC, _, parC = run(Pk, None, c["start"], m2, None, True, boot=False)
        c["csd_split"] = [int((tC == q).sum()) for q in (1, 2, 3)]
        c["csd_center"] = np.asarray(parC["mu"][0]).round(1).tolist()
        c["silence"] = silence(zk, tC)
        c["cells_llr"] = float(unit_llr(zk[tC == 1]).sum())
    keep = max(cands, key=lambda c: c["cells_llr"])
    m1 = keep["start"]
    pC, tC, sC, parC = run(Pk, None, m1, m2, None, True)
    pU, tU, sU, parU = run(Pk, zk, m1, m2, UNIT, False)
    pB, tB, sB, parB = run(Pk, zk, m1, m2, UNIT, True)
    o = dict(units_from=src, candidates=[{k: v for k, v in c.items() if k != "start"} for c in cands], kept=keep["name"],
             csd=summ(tC, sC, parC), units=summ(tU, sU, parU), both=summ(tB, sB, parB),
             silence_csd=silence(zk, tC), silence_both=silence(zk, tB))
    t8 = np.asarray(Z["types|raw|%s" % lab], int)[ok]
    o["vs_sig8"] = dict(ds1_kept=int(((t8 == 1) & (tB == 1)).sum()), ds1_lost=int(((t8 == 1) & (tB != 1)).sum()),
                        ds1_added=int(((t8 != 1) & (tB == 1)).sum()))
    o["csd_to_both"] = dict(kept=int(((tC == 1) & (tB == 1)).sum()), lost=int(((tC == 1) & (tB != 1)).sum()),
                            added=int(((tC != 1) & (tB == 1)).sum()), ds3_csd=int((tC == 3).sum()),
                            ds3_both=int((tB == 3).sum()))
    full = {}
    for nm, (t, p, s) in {"C": (tC, pC, sC), "U": (tU, pU, sU), "B": (tB, pB, sB)}.items():
        tt = np.full(r.n, 3); tt[ok] = t
        pp = np.full(r.n, np.nan); pp[ok] = p
        save["t%s|%s" % (nm, lab)], save["p%s|%s" % (nm, lab)] = tt, pp
        if s is not None:
            ss = np.full(r.n, np.nan); ss[ok] = s
            save["s%s|%s" % (nm, lab)] = ss
        full[nm] = tt
    save["z|" + lab] = z
    o["si"] = {nm: r._si_without(t) for nm, t in full.items()}
    out[lab] = o
    f = lambda v: "n/a" if v is None else ("%.2g" % v)
    print("== %s (%s)" % (lab, src))
    for c in cands:
        s = c["silence"]
        print("   candidate %-32s at %s: CSD split %s, DS1 center %s, DS1 cells median z %s, AUC %s, P %s, cells' LLR %.1f" % (
            c["name"], np.round(c["um"]).astype(int).tolist(), c["csd_split"], c["csd_center"], f(s.get("med1")),
            f(s["auc"]), f(s["p"]), c["cells_llr"]))
    print("   kept: %s" % keep["name"])
    for nm in ("csd", "both"):
        q = o[nm]
        print("   %-5s %s stable %.0f%% (DS1 %s) SI %s, cells of its DS1s: AUC %s P %s" % (
            nm, [q["n"][k] for k in (1, 2, 3)], 100 * q["stable"], f(q["ds1_stable"]), f(o["si"][nm[0].upper()]),
            f(o["silence_" + nm]["auc"]), f(o["silence_" + nm]["p"])))
    print("   units alone %s share %.3f | CSD -> both: %s | sig8 -> both: %s" % (
        [o["units"]["n"][k] for k in (1, 2, 3)], o["units"]["pi"][0], o["csd_to_both"], o["vs_sig8"]), flush=True)
tag = SRC + "_" + "+".join(TEMPL) + ("" if STRENGTH is None else "_s%g" % STRENGTH)
json.dump(out, open(os.path.join(ROOT, "data", "ev4_%s.json" % tag), "w"), indent=1, default=float)
np.savez_compressed(os.path.join(ROOT, "data", "ev4_%s.npz" % tag), **save)
