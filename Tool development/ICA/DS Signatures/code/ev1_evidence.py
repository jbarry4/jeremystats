"""EV 1 (Kilosort round, attempt 3). Two kinds of evidence per DS, each from its own signature, added together.

  python ev1_evidence.py      -> data/ev1.json, data/ev1.npz

CSD evidence (the ICA side, unchanged): where the event's sinks are (sig8's sink positions, um from the granule layer).
  - a recording with its own ICA DS1 generator: sig8's 2-group mixture (started at its own DS1 / DS2 generators) gives
    each event's likelihood ratio, DS1 against DS2;
  - a recording without one (m2): the ICA signature carried over instead: DS1 centered at the templates' DS1 / DS2
    ratio (m26, m61: the DS1 cluster sits at ~1.7x the DS2 cluster's distance from the granule layer, per blade) times
    this recording's DS2 generator's sinks, with the templates' DS1 spread (in the same ratio units); DS2 = this
    recording's bulk (robust covariance).
Unit evidence (Kilosort, or the unsorted multi-unit activity where there is no sort): how much the dentate fires in
  -10..+15 ms, beyond what the DS's size predicts (residual recruitment, log2; Theil-Sen line per recording). In z units
  of the recording's own DS2 spread (median / MAD of the events the CSD evidence calls DS2), DS1 is expected at the
  templates' offset and spread (m26 Kilosort: its DS1s sit well below its DS2s); DS2 at 0 with spread 1.
Combined: log odds = log prior + CSD log likelihood ratio + unit log likelihood ratio (the two are measured on different
  things: sink depth in the CSD, firing of the cells). Prior: the CSD mixture's DS1 weight (0.05 without a generator).
Each alone and combined: DS1 / DS2 at posterior >= 0.8, DS3 between.
"""
import json
import os
import sys

import numpy as np
from scipy.stats import multivariate_normal as mvn, norm
from sklearn.covariance import MinCovDet
from sklearn.mixture import GaussianMixture

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = np.load(os.path.join(ROOT, "data", "sig8.npz"))
S8 = json.load(open(os.path.join(ROOT, "data", "sig8.json")))
K6 = np.load(os.path.join(ROOT, "data", "ks6.npz"))
MU = np.load(os.path.join(ROOT, "data", "mua2.npz")) if os.path.isfile(os.path.join(ROOT, "data", "mua2.npz")) else {}
POST = 0.8
KS_LABS = ("m26", "m22", "m2", "m21")
ALL = ("m26", "m61", "m60", "m59", "m22", "m2", "m21")
SRC = sys.argv[1] if len(sys.argv) > 1 else "ks"           # "ks": Kilosort where sorted; "mua": MUA everywhere


def unit_res(lab):
    if SRC == "ks" and lab in KS_LABS:
        return K6["res|" + lab], "Kilosort"
    if "res|" + lab in MU:
        return MU["res|" + lab], "MUA"
    return None, None


def csd_mixture(lab):
    """sig8's mixture refitted (same seeds) -> (log LR DS1 vs DS2 per event, DS1 weight, csd types) or None."""
    o = S8["mice"][lab]
    if o["j1"] is None:
        return None
    P = Z["P|raw|%s" % lab]
    ok = np.isfinite(P).all(axis=1)
    g = GaussianMixture(2, covariance_type="full", means_init=np.stack([o["raw"]["seed_ds1"], o["raw"]["seed_ds2"]]),
                        weights_init=[0.1, 0.9], random_state=0, max_iter=500).fit(P[ok])
    d1 = int(np.argmax(g.means_.sum(axis=1)))
    llr = np.zeros(P.shape[0])
    l1 = mvn(g.means_[d1], g.covariances_[d1]).logpdf(P[ok])
    l2 = mvn(g.means_[1 - d1], g.covariances_[1 - d1]).logpdf(P[ok])
    llr[ok] = l1 - l2
    return llr, float(g.weights_[d1]), g.means_[d1], g.means_[1 - d1]


# ---- the templates' position signature, in ratio units of each template's DS2 center
rat_mu, rat_cov = [], []
for lab in C.TEMPL:
    P = Z["P|raw|%s" % lab]
    t = np.asarray(Z["types|raw|%s" % lab], int)
    c2 = np.nanmedian(P[t == 2], axis=0)
    R1 = P[t == 1] / c2
    rat_mu.append(np.nanmean(R1, axis=0)); rat_cov.append(np.cov(R1[np.isfinite(R1).all(axis=1)].T))
RAT_MU, RAT_COV = np.mean(rat_mu, axis=0), np.mean(rat_cov, axis=0)

# ---- the units' signature (template m26; Kilosort or MUA according to SRC)
res26, _ = unit_res("m26")
t26 = np.asarray(Z["types|raw|m26"], int)
med2 = np.median(res26[t26 == 2]); sd2 = 1.4826 * np.median(np.abs(res26[t26 == 2] - med2))
z1 = (res26[t26 == 1] - med2) / sd2
U_MU, U_SD = float(z1.mean()), float(z1.std(ddof=1))
print("templates: DS1 position ratio %s (spread %s); units: DS1 at z %.2f (sd %.2f) from m26 (%s)" % (
    np.round(RAT_MU, 2), np.round(np.sqrt(np.diag(RAT_COV)), 2), U_MU, U_SD, SRC))


def to_types(p):
    return np.where(~np.isfinite(p), 3, np.where(p >= POST, 1, np.where(p <= 1 - POST, 2, 3)))


def sigmoid(x):
    return 1 / (1 + np.exp(-np.clip(x, -50, 50)))


out, save = {"signature": dict(pos_ratio=RAT_MU.tolist(), pos_ratio_sd=np.sqrt(np.diag(RAT_COV)).tolist(), unit_z=U_MU,
                               unit_sd=U_SD, src=SRC)}, {}
for lab in ALL:
    r = C.R[lab]
    res, src = unit_res(lab)
    P = Z["P|raw|%s" % lab]
    ok = np.isfinite(P).all(axis=1)
    m = csd_mixture(lab)
    if m is not None:
        llr_c, w1, c1, c2 = m
        how = "own ICA generators"
    else:
        o = S8["mice"][lab]
        j2 = o["j2"]
        c2 = np.array(o["comps"][j2]["um"]) if j2 is not None else np.nanmedian(P, axis=0)
        mcd = MinCovDet(random_state=0).fit(P[ok])
        c1 = RAT_MU * c2
        cov1 = RAT_COV * np.outer(c2, c2)
        llr_c = np.zeros(r.n)
        llr_c[ok] = mvn(c1, cov1).logpdf(P[ok]) - mvn(mcd.location_, mcd.covariance_).logpdf(P[ok])
        w1 = 0.05
        how = "templates' signature (no own DS1 generator)"
    prior = np.log(w1 / (1 - w1))
    pC = sigmoid(prior + llr_c)
    tC = to_types(pC)
    o = dict(csd_from=how, prior_ds1=w1, csd=dict(n={q: int((tC == q).sum()) for q in (1, 2, 3)}))
    if res is not None:
        ref = tC == 2 if (tC == 2).sum() > 10 else np.ones(r.n, bool)
        med = np.median(res[ref]); sd = 1.4826 * np.median(np.abs(res[ref] - med))
        z = (res - med) / sd
        llr_u = norm(U_MU, U_SD).logpdf(z) - norm(0, 1).logpdf(z)
        pU = sigmoid(prior + llr_u)
        pB = sigmoid(prior + llr_c + llr_u)
        tU, tB = to_types(pU), to_types(pB)
        agreeable = (tC != 3) & (tU != 3)
        o.update(units_from=src, units=dict(n={q: int((tU == q).sum()) for q in (1, 2, 3)}),
                 both=dict(n={q: int((tB == q).sum()) for q in (1, 2, 3)}),
                 agree_csd_units=float((tC[agreeable] == tU[agreeable]).mean()) if agreeable.any() else None,
                 ds1_csd_confirmed=int(((tC == 1) & (tB == 1)).sum()), ds1_csd_dropped=int(((tC == 1) & (tB != 1)).sum()),
                 ds1_added=int(((tC != 1) & (tB == 1)).sum()),
                 ds3_csd=int((tC == 3).sum()), ds3_both=int((tB == 3).sum()),
                 sure_csd=float(np.mean(np.abs(pC - 0.5) * 2)), sure_both=float(np.mean(np.abs(pB - 0.5) * 2)),
                 si=dict(csd=r._si_without(tC), both=r._si_without(tB)))
        save.update({"pU|" + lab: pU, "pB|" + lab: pB, "tU|" + lab: tU, "tB|" + lab: tB, "z|" + lab: z,
                     "llr_u|" + lab: llr_u})
    save.update({"pC|" + lab: pC, "tC|" + lab: tC, "llr_c|" + lab: llr_c, "c1|" + lab: c1, "c2|" + lab: c2})
    out[lab] = o
    f = lambda v: "n/a" if v is None else ("%.2f" % v)
    if res is None:
        print("%-4s CSD (%s): %s | no unit data" % (lab, how, o["csd"]["n"]))
    else:
        print("%-4s CSD %s | units (%s) %s | both %s | agree %s | CSD DS1 kept %d dropped %d, added %d | DS3 %d -> %d | "
              "certainty %.2f -> %.2f | SI %s -> %s" % (
                  lab, [o["csd"]["n"][q] for q in (1, 2, 3)], src, [o["units"]["n"][q] for q in (1, 2, 3)],
                  [o["both"]["n"][q] for q in (1, 2, 3)], f(o["agree_csd_units"]), o["ds1_csd_confirmed"],
                  o["ds1_csd_dropped"], o["ds1_added"], o["ds3_csd"], o["ds3_both"], o["sure_csd"], o["sure_both"],
                  f(o["si"]["csd"]), f(o["si"]["both"])))
json.dump(out, open(os.path.join(ROOT, "data", "ev1_%s.json" % SRC), "w"), indent=1, default=float)
np.savez_compressed(os.path.join(ROOT, "data", "ev1_%s.npz" % SRC), **save)
