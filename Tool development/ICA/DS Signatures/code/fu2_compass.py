"""FOLLOW-UP 2 (12-15). Stories 1 and 2 as one measure: how far, and which way, each mouse's DSs sit from the
control pattern of the two blades' sinks. Story 3's fast power the same way, against the sink it rides on.

  python fu2_compass.py   -> data/fu_compass.pkl (every DS's coordinates), data/fu_compass.json (per mouse, stats)

THE SINK COMPASS
  Every DS2 (step-3 type; DS1s and DS3s left out, 12-16) gets two numbers, each against
  the control DS2 pattern (the mean over controls of each control's median, log2):
      a = log2(upper-blade sink peak / control),   b = log2(lower-blade sink peak / control)
  turned 45 degrees so the four one-blade changes sit on the diagonals:
      x = (b - a) / sqrt2   balance: + = toward the lower blade
      y = (a + b) / sqrt2   size:    + = both sinks bigger
  So a DS whose lower sink alone doubled sits one unit to the north-east; upper alone halved, one unit south-east;
  both doubled, 1.41 units north. Distance = sqrt(a^2 + b^2), in doublings.
THE INPUT-OUTPUT COMPASS (fast power)
      s = (a + b) / 2       the DS's sink size against control (log2; 1 = both sinks twice the control's)
      h = fast power - the control's, same type (dB)
  The controls' own DS-to-DS relation (dB per doubling, pooled within mice) is the line a control DS moves along.
DEVIATION (one number per mouse, per compass)
  The mouse's typical DS (median of each coordinate) against the 7 controls' typical DSs: Mahalanobis distance with
  the controls' covariance (a control against the other six), single-case P by Hotelling's T^2 for one case against
  a small sample (F with 2 and n-2 df), the 95% ellipse = where a new control mouse would fall.
SPREAD
  The control DS zone: every control DS (each mouse weighted equally) around the control pattern; a DS is outside
  when its Mahalanobis radius passes the controls' own 95th percentile (a control against the other six). Per mouse:
  the share outside, and which of eight directions they leave by.
THE THREE AXES TOGETHER (balance, size, fast power)
  Standardized distance: each axis in units of the controls' spread (SD of the 7 typical DSs; a control against the
  other six), combined as the root of the sum of squares, so no 3x3 covariance is fitted to 7 mice.
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from scipy import stats as st
from scipy.stats import theilslopes

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bat_stats as S  # noqa: E402

D = os.path.join(os.path.dirname(HERE), "data")
EV = pd.read_pickle(os.path.join(D, "bat_events.pkl"))
CTL = ["m26", "m61", "m60", "m59", "m22", "m21", "m2"]
PTEN = ["m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]
LABS = CTL + PTEN
MIN_DS1 = 5
R2 = np.sqrt(2.0)
DIRS = ["tips lower", "lower bigger", "both bigger", "upper bigger", "tips upper", "lower smaller", "both smaller",
        "upper smaller"]                                         # E, NE, N, NW, W, SW, S, SE

n1 = EV[EV.type == 1].groupby("lab").size().reindex(LABS).fillna(0).astype(int)
DS2_ONLY = [l for l in LABS if n1[l] < MIN_DS1]
E = EV[EV.type == 2].copy()          # 12-16: DS2s only; DS1s and DS3s are not in the "DS" analysis
E = E[(E.up_amp > 0) & (E.lo_amp > 0) & np.isfinite(E.hf)].copy()

REF = {}
for t in (2,):
    cl = [l for l in CTL if ((E.lab == l) & (E.type == t)).sum() >= MIN_DS1]
    REF[t] = dict(mice=cl,
                  up=float(np.mean([np.median(np.log2(E[(E.lab == l) & (E.type == t)].up_amp)) for l in cl])),
                  lo=float(np.mean([np.median(np.log2(E[(E.lab == l) & (E.type == t)].lo_amp)) for l in cl])),
                  hf=float(np.mean([np.median(E[(E.lab == l) & (E.type == t)].hf) for l in cl])))
E["a"] = np.log2(E.up_amp) - E.type.map({t: REF[t]["up"] for t in REF})
E["b"] = np.log2(E.lo_amp) - E.type.map({t: REF[t]["lo"] for t in REF})
E["x"], E["y"] = (E.b - E.a) / R2, (E.a + E.b) / R2
E["s"] = (E.a + E.b) / 2
E["h"] = E.hf - E.type.map({t: REF[t]["hf"] for t in REF})


def slope_within(labs):
    """dB per doubling of the sink, pooled within mice (each mouse centered on its own medians)."""
    xs, ys = [], []
    for l in labs:
        d = E[E.lab == l]
        xs.append(d.s - d.s.median()); ys.append(d.h - d.h.median())
    return float(theilslopes(np.concatenate(ys), np.concatenate(xs))[0])


SLOPE = slope_within(CTL)
E["g"] = E.h - SLOPE * E.s                                       # fast power beyond what the sink predicts


def centers(cols):
    return E.groupby("lab")[cols].median().reindex(LABS)


def hotelling_single(x, ref):
    """one case x (p,) against ref (n, p): Mahalanobis distance, T^2, F, P (Crawford, Garthwaite et al.)."""
    n, p = ref.shape
    m = ref.mean(axis=0)
    Sg = np.cov(ref.T, ddof=1)
    d = x - m
    md2 = float(d @ np.linalg.solve(Sg, d))
    T2 = n / (n + 1.0) * md2
    F = T2 * (n - p) / (p * (n - 1.0))
    return float(np.sqrt(md2)), float(T2), float(F), float(st.f.sf(F, p, n - p))


def ellipse95(ref):
    """the single-case 95% region: points whose Hotelling single-case P is 0.05, as (mean, cov, Mahalanobis radius)."""
    n, p = ref.shape
    Fc = st.f.ppf(0.95, p, n - p)
    T2c = Fc * p * (n - 1.0) / (n - p)
    return ref.mean(axis=0), np.cov(ref.T, ddof=1), float(np.sqrt(T2c * (n + 1.0) / n))


def deviation(cols):
    C = centers(cols)
    out = {}
    for l in LABS:
        ref = C.loc[[q for q in CTL if q != l], cols].to_numpy()
        md, T2, F, p = hotelling_single(C.loc[l, cols].to_numpy(), ref)
        out[l] = dict(center=C.loc[l, cols].tolist(), dist=md, T2=T2, F=F, p=p)
    m, cov, rad = ellipse95(C.loc[CTL, cols].to_numpy())
    return out, dict(mean=m.tolist(), cov=cov.tolist(), radius=rad)


def zone(cols):
    """share of each mouse's DSs outside the control DS zone, and the direction each leaves by (8 sectors of the
    compass, 0 = east, counterclockwise)."""
    out = {}
    for l in LABS:
        cl = [q for q in CTL if q != l]
        pts = [E[E.lab == q][cols].to_numpy() for q in cl]
        w = np.concatenate([np.full(len(p_), 1.0 / len(p_)) for p_ in pts])
        P_ = np.concatenate(pts)
        mu = np.zeros(2)
        Cw = np.cov(P_.T, aweights=w)
        r_ctl = np.sqrt(np.einsum("ni,ij,nj->n", P_ - mu, np.linalg.inv(Cw), P_ - mu))
        o = np.argsort(r_ctl)
        cw = np.cumsum(w[o]) / w.sum()
        R95 = float(r_ctl[o][np.searchsorted(cw, 0.95)])
        d = E[E.lab == l][cols].to_numpy()
        r = np.sqrt(np.einsum("ni,ij,nj->n", d - mu, np.linalg.inv(Cw), d - mu))
        ang = np.degrees(np.arctan2(d[:, 1], d[:, 0])) % 360
        sec = ((ang + 22.5) // 45).astype(int) % 8
        outside = r > R95
        out[l] = dict(n=int(len(d)), outside=float(outside.mean()), R95=R95,
                      sectors=[float(np.mean(outside & (sec == k))) for k in range(8)])
    return out


def lenses(vals):
    """the battery's lenses on a per-mouse distance (controls measured against the other six): PTEN farther than
    control (one-sided Mann-Whitney and Welch; smallest P), and every group contrast (generous, two-sided)."""
    c = np.array([vals[l] for l in CTL]); p_ = np.array([vals[l] for l in PTEN])
    ps = {"Mann-Whitney": st.mannwhitneyu(p_, c, alternative="greater").pvalue}
    t = st.ttest_ind(p_, c, equal_var=False)
    ps["Welch"] = t.pvalue / 2 if t.statistic > 0 else 1 - t.pvalue / 2
    k = min(ps, key=ps.get)
    T = {r["contrast"]: dict(p=float(r["p"]), test=r["test"], effect=float(r.get("effect", np.nan)))
         for r in S.contrasts(vals)}
    return dict(farther_p=float(ps[k]), farther_test=k, contrasts=T,
                n_beyond_all_ctl=int(sum(vals[l] > max(c) for l in PTEN)))


def direction_word(x, y):
    ang = np.degrees(np.arctan2(y, x)) % 360
    return DIRS[int((ang + 22.5) // 45) % 8], float(ang)


res = {"ds2_only": DS2_ONLY, "n_ds1": n1.to_dict(), "ref": REF, "slope_db_per_doubling": SLOPE, "dirs": DIRS}
# ---- the sink compass
dev, ell = deviation(["x", "y"])
res["sink"] = dict(dev=dev, ellipse=ell, zone=zone(["x", "y"]))
for l in LABS:
    res["sink"]["dev"][l]["word"], res["sink"]["dev"][l]["angle"] = direction_word(*dev[l]["center"])
res["sink"]["lenses"] = lenses({l: dev[l]["dist"] for l in LABS})
res["sink"]["zone_lenses"] = lenses({l: res["sink"]["zone"][l]["outside"] for l in LABS})
# the control DS zone drawn on the page: every control DS, each control weighted equally
_pts = [E[E.lab == q][["x", "y"]].to_numpy() for q in CTL]
_w = np.concatenate([np.full(len(p_), 1.0 / len(p_)) for p_ in _pts])
_P = np.concatenate(_pts)
_C = np.cov(_P.T, aweights=_w)
_r = np.sqrt(np.einsum("ni,ij,nj->n", _P, np.linalg.inv(_C), _P))
_o = np.argsort(_r)
res["sink"]["zone_all7"] = dict(cov=_C.tolist(), R95=float(_r[_o][np.searchsorted(np.cumsum(_w[_o]) / _w.sum(), 0.95)]))
# per type, as a check (DS2 alone: every mouse has them)
E_all = E
for t, nm in ((2, "sink_DS2"),):
    E = E_all[E_all.type == t]
    labs_t = [l for l in LABS if (E.lab == l).sum() >= MIN_DS1]
    if t == 1:
        C1 = centers(["x", "y"]).loc[labs_t]
        res[nm] = dict(labs=labs_t, center={l: C1.loc[l].tolist() for l in labs_t})
    else:
        dv, el = deviation(["x", "y"])
        res[nm] = dict(dev=dv, ellipse=el, lenses=lenses({l: dv[l]["dist"] for l in LABS}))
E = E_all
# ---- the input-output compass
dev2, ell2 = deviation(["s", "h"])
res["io"] = dict(dev=dev2, ellipse=ell2)
Cg = centers(["g"])
res["io"]["gain"] = {l: float(Cg.loc[l, "g"]) for l in LABS}
res["io"]["lenses"] = lenses({l: dev2[l]["dist"] for l in LABS})
res["io"]["gain_lenses"] = {r["contrast"]: dict(p=float(r["p"]), test=r["test"]) for r in S.contrasts(res["io"]["gain"])}
# ---- the three axes together
C3 = centers(["x", "y", "h"])
tot, parts = {}, {}
for l in LABS:
    ref = C3.loc[[q for q in CTL if q != l]]
    z = (C3.loc[l] - ref.mean()) / ref.std(ddof=1)
    tot[l] = float(np.sqrt((z ** 2).sum()))
    parts[l] = dict(balance=float(z["x"]), size=float(z["y"]), fast=float(z["h"]))
res["whole"] = dict(dist=tot, z=parts, lenses=lenses(tot))
# a null for the standardized distance: a new control mouse drawn from the controls' own normal spread
rng = np.random.default_rng(1)
Cc = C3.loc[CTL].to_numpy()
sim = []
for _ in range(20000):
    k = rng.multivariate_normal(Cc.mean(0), np.cov(Cc.T), size=7)
    ref, new = k[:6], k[6]
    sim.append(np.sqrt((((new - ref.mean(0)) / ref.std(0, ddof=1)) ** 2).sum()))
sim = np.array(sim)
res["whole"]["null_95"] = float(np.percentile(sim, 95))
res["whole"]["null_90"] = float(np.percentile(sim, 90))
res["whole"]["single_p"] = {l: float((sim >= tot[l]).mean()) for l in LABS}

E.to_pickle(os.path.join(D, "fu_compass.pkl"))
json.dump(res, open(os.path.join(D, "fu_compass.json"), "w"), indent=1, default=float)

print("DS2 only:", DS2_ONLY, "| slope %.2f dB per doubling" % SLOPE)
print("sink 95%% ellipse radius %.2f" % ell["radius"])
for l in LABS:
    d, z, d2, w = dev[l], res["sink"]["zone"][l], dev2[l], res["whole"]
    print("%-4s sink: (%+.2f, %+.2f) %-13s dist %.2f P %.3g | outside %3.0f%% | io: (%+.2f, %+.2f dB) dist %.2f P %.3g "
          "gain %+.1f dB | whole %.2f P %.3g  z bal %+.1f size %+.1f fast %+.1f" % (
              l, *d["center"], d["word"], d["dist"], d["p"], 100 * z["outside"], *d2["center"], d2["dist"], d2["p"],
              res["io"]["gain"][l], w["dist"][l], w["single_p"][l], *w["z"][l].values()))
for k in ("sink", "sink_DS2", "io", "whole"):
    L = res[k]["lenses"]
    print(k, "PTEN farther P %.3g (%s); beyond every control: %d of 9;" % (L["farther_p"], L["farther_test"], L["n_beyond_all_ctl"]),
          {c: round(v["p"], 4) for c, v in L["contrasts"].items()})
print("gain lenses", {c: round(v["p"], 4) for c, v in res["io"]["gain_lenses"].items()})
print("whole null 95%%: %.2f" % res["whole"]["null_95"])
