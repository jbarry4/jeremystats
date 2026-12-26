"""PREDICTING IEDs: A BETTER MEASURE OF EACH EVENT'S FIRING (12-22). Route 2 after IED_Firing_ROC: the pooled count of
all dentate units, one event at a time, separated IEDs + BTs from IED+ DSs only at AUC ~0.55 (d = 0.22). Here the
firing before each event is measured from the single units instead.

  python ki17_units_compute.py -> IED Forms/data/ki_units.json, %LOCALAPPDATA%/Jarvis/ki/units_curves.npz

Units: Kilosort, the lab's sorts (Neuralynx clock), all units from 2 rows above the upper sink to 2 rows below the lower
sink (the same dentate units as the pooled traces). Rate classes by each unit's session rate: sparse (< 2 spikes/s)
and fast-firing (>= 5 spikes/s); no cell types are claimed.
Windows: middle 2-0.8 s, late 0.8-0.3 s before the peak (the strict forecast of IED_Firing_ROC).
Measures per event and window
  all units      log2 of the window's spikes against the session's (as the pooled traces; the reference)
  sparse units   the same, sparse units only
  fast units     the same, fast-firing units only
  recruitment    how many sparse units fire at least once, against how many would at their session rates
                 ((n - E) / sqrt(var), Poisson-binomial)
  synchrony      5 ms bins with two or more units firing, against what the units' own rates in that window give if
                 they fired independently (log2): co-firing beyond the rate
  each unit      log(1 + spikes) of every unit in both windows; a penalized model learns the weights, inside each
                 mouse only (units are a mouse's own)
Tests: as IED_Firing_ROC: pooled (5-fold x 10, one AUC over held-out events) and within mouse (a constant per mouse,
measures as within-mouse z, AUC inside each mouse); the "each unit" model is fitted inside each mouse alone (5-fold x
10, its penalty chosen inside the training fold). Effect size d (pooled SD) for each measure; likelihood-ratio test of
adding the new measures to current + fast. Targets: IEDs + BTs (main) and IEDs alone, against IED+ DSs.
"""
import json
import os
import sys
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats as st
from sklearn.linear_model import LogisticRegression, LogisticRegressionCV
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

warnings.filterwarnings("ignore")
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import kscommon as K  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
META = json.load(open(os.path.join(DATA, "io_meta.json")))
FPR = np.linspace(0, 1, 201)
REPS, NPERM = 10, 1000
rng = np.random.default_rng(17)
WINS = {"mid": (-2.0, -0.8), "late": (-0.8, -0.3)}
BIN = 0.005

E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
Q = E[(E.grp == "ied") & E.kind.isin(["IED", "BT", "DS"])].copy().reset_index(drop=True)
med = Q[Q.kind == "DS"].groupby("lab")[["up_in", "lo_in"]].median()
Q["lu"] = np.log2(Q.up_in.clip(lower=0.5) / Q.lab.map(med.up_in))
Q["ll"] = np.log2(Q.lo_in.clip(lower=0.5) / Q.lab.map(med.lo_in))
Q["lu_x_ll"] = Q.lu * Q.ll
Q["S3"] = Q.S3.fillna(Q.groupby("lab").S3.transform("median"))
CF = ["lu", "ll", "lu_x_ll", "S3"]


def p_two_plus(p):
    """P(two or more of independent Bernoullis with probabilities p fire)."""
    q = 1 - p
    p0 = np.prod(q)
    p1 = np.sum(p * p0 / np.where(q > 0, q, 1))
    return max(0.0, 1 - p0 - p1)


UNITS = {}
rows = []
for lab in IEDP:
    s = K.Sort(lab, "nlx")
    ur = s.unit_row
    mt = META[lab]
    dg = [u for u in s.units if mt["up"] - 2 <= ur[u] <= mt["lo"] + 2]
    sp = {u: np.sort(s.t[s.clu == u]) for u in dg}
    rate = {u: len(sp[u]) / s.dur for u in dg}
    dg = [u for u in dg if rate[u] > 0]
    sparse = [u for u in dg if rate[u] < 2.0]
    fast = [u for u in dg if rate[u] >= 5.0]
    UNITS[lab] = {"n_units": len(dg), "n_sparse": len(sparse), "n_fast": len(fast),
                  "rates": [float(rate[u]) for u in dg]}
    print(lab, "dentate units", len(dg), "sparse", len(sparse), "fast", len(fast), flush=True)
    q = Q[Q.lab == lab]
    for idx, tp in zip(q.index, q.t_pk.astype(float)):
        f = {"idx": idx}
        for wn, (a, b) in WINS.items():
            T_ = b - a
            cnt = {u: int(np.searchsorted(sp[u], tp + b) - np.searchsorted(sp[u], tp + a)) for u in dg}
            for cls, us in (("all", dg), ("sparse", sparse), ("fast", fast)):
                obs = sum(cnt[u] for u in us)
                exp_ = sum(rate[u] for u in us) * T_
                f["%s_%s" % (cls, wn)] = np.log2((obs + 0.5) / (exp_ + 0.5))
            pa = np.array([1 - np.exp(-rate[u] * T_) for u in sparse])
            na = sum(cnt[u] > 0 for u in sparse)
            f["recruit_%s" % wn] = (na - pa.sum()) / np.sqrt(max((pa * (1 - pa)).sum(), 1e-6))
            # synchrony: 5 ms bins with >= 2 units, against independence at the window's own rates
            nb = int(round(T_ / BIN))
            occ = np.zeros(nb, int)
            pw = []
            for u in dg:
                if cnt[u] == 0:
                    continue
                t0 = sp[u][np.searchsorted(sp[u], tp + a):np.searchsorted(sp[u], tp + b)]
                bins = np.unique(np.clip(((t0 - (tp + a)) / BIN).astype(int), 0, nb - 1))
                occ[bins] += 1
                pw.append(len(bins) / nb)
            obs2 = int(np.sum(occ >= 2))
            exp2 = nb * p_two_plus(np.array(pw)) if pw else 0.0
            f["sync_%s" % wn] = np.log2((obs2 + 0.5) / (exp2 + 0.5))
            for u in dg:
                f["u_%s_%d_%s" % (lab, u, wn)] = np.log1p(cnt[u])
        rows.append(f)
F = pd.DataFrame(rows).set_index("idx")
Q = Q.join(F)
NEW = ["%s_%s" % (m, w) for m in ("all", "sparse", "fast", "recruit", "sync") for w in WINS]


def rz(v):
    md = np.nanmedian(v)
    mad = 1.4826 * np.nanmedian(np.abs(v - md))
    return ((v - md) / (mad if mad > 0 else np.nanstd(v))).clip(-5, 5)


ZC = NEW + ["S3"]
for c in ZC:
    Q[c + "_z"] = Q.groupby("lab")[c].transform(rz).fillna(0.0)
MODELS = {"all units (the pooled count)": ["all_mid", "all_late"],
          "sparse units": ["sparse_mid", "sparse_late"],
          "fast-firing units": ["fast_mid", "fast_late"],
          "recruitment": ["recruit_mid", "recruit_late"],
          "synchrony": ["sync_mid", "sync_late"],
          "all five measures": NEW,
          "current + fast": CF,
          "current + fast + all five measures": CF + NEW}


def clf(n):
    return make_pipeline(StandardScaler(), LogisticRegression(C=1.0, class_weight="balanced", max_iter=3000))


def pooled_cv(s, cols):
    X, y = s[cols].to_numpy(float), s.y.to_numpy()
    preds = np.zeros((REPS, len(y)))
    for r in range(REPS):
        for tr, te in StratifiedKFold(5, shuffle=True, random_state=r).split(X, y):
            preds[r, te] = clf(len(cols)).fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
    pm = preds.mean(axis=0)
    auc = float(np.mean([roc_auc_score(y, p) for p in preds]))
    bs = [roc_auc_score(y[ix], pm[ix]) for ix in (rng.integers(0, len(y), len(y)) for _ in range(1000))]
    nullp = np.array([roc_auc_score(rng.permutation(y), pm) for _ in range(NPERM)])
    f_, t_, _ = roc_curve(y, pm)
    return {"auc": auc, "lo": float(np.percentile(bs, 2.5)), "hi": float(np.percentile(bs, 97.5)),
            "p": float((np.sum(nullp >= auc) + 1) / (NPERM + 1))}, np.interp(FPR, f_, t_)


def within_cv(s, cols):
    zc = [c + "_z" if c in ZC else c for c in cols]
    labs, y = s.lab.to_numpy(), s.y.to_numpy()
    X = np.column_stack([pd.get_dummies(s.lab).astype(float).to_numpy(), s[zc].to_numpy(float)])
    strat = np.array(["%s_%d" % (a, b) for a, b in zip(labs, y)])
    per = {l: [] for l in IEDP}
    for r in range(REPS):
        pr = np.zeros(len(y))
        for tr, te in StratifiedKFold(5, shuffle=True, random_state=r).split(X, strat):
            pr[te] = clf(len(cols)).fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
        for l in IEDP:
            m = labs == l
            per[l].append(roc_auc_score(y[m], pr[m]))
    au = {l: float(np.mean(v)) for l, v in per.items()}
    return {"within": au, "mean": float(np.mean(list(au.values()))),
            "mice_above_half": int(sum(v > 0.5 for v in au.values()))}


def each_unit(s, lab):
    """Inside one mouse: every unit's log(1+spikes) in both windows, penalized logistic, nested penalty."""
    q = s[s.lab == lab]
    cols = [c for c in q.columns if c.startswith("u_%s_" % lab)]
    X, y = q[cols].to_numpy(float), q.y.to_numpy()
    aucs, curves = [], []
    for r in range(REPS):
        pr = np.zeros(len(y))
        for tr, te in StratifiedKFold(5, shuffle=True, random_state=r).split(X, y):
            m = make_pipeline(StandardScaler(), LogisticRegressionCV(Cs=np.logspace(-4, 0, 9), cv=3, penalty="l2",
                                                                     class_weight="balanced", max_iter=3000,
                                                                     scoring="roc_auc"))
            pr[te] = m.fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
        aucs.append(roc_auc_score(y, pr))
        f_, t_, _ = roc_curve(y, pr)
        curves.append(np.interp(FPR, f_, t_))
    return float(np.mean(aucs)), np.mean(curves, axis=0), len(cols)


def lr_add(s, base, add, mouse):
    def fit(cols):
        X = s[cols].copy()
        if mouse:
            X = pd.concat([pd.get_dummies(s.lab, drop_first=True).astype(float), X], axis=1)
        X = (X - X.mean()) / X.std().replace(0, 1)
        return sm.Logit(s.y.to_numpy(), sm.add_constant(X)).fit(disp=0, maxiter=300)
    zc = (lambda cs: [c + "_z" if (mouse and c in ZC) else c for c in cs])
    f1, f0 = fit(zc(base + add)), fit(zc(base))
    lr = 2 * (f1.llf - f0.llf)
    return {"lr": float(lr), "df": len(add), "p": float(st.chi2.sf(lr, len(add))),
            "p_each": {c: float(f1.pvalues[cz]) for c, cz in zip(add, zc(add))},
            "coef_sd": {c: float(f1.params[cz]) for c, cz in zip(add, zc(add))}}


OUT, CUR = {"units": UNITS}, {"fpr": FPR}
for ver, kinds in (("v2", ["IED", "BT"]), ("v1", ["IED"])):
    s = Q[Q.kind.isin(kinds + ["DS"])]
    s = s.assign(y=s.kind.isin(kinds).astype(int).to_numpy())
    res = {"n_pos": {l: int(s[s.lab == l].y.sum()) for l in IEDP},
           "n_ds": {l: int(((s.lab == l) & (s.y == 0)).sum()) for l in IEDP}, "d": {}, "unfitted": {}}
    for c in NEW:
        a, b = s[s.y == 1][c], s[s.y == 0][c]
        sd = np.sqrt((a.var() + b.var()) / 2)
        az, bz = s[s.y == 1][c + "_z"], s[s.y == 0][c + "_z"]
        per = {l: float(roc_auc_score(s[s.lab == l].y, s[s.lab == l][c])) for l in IEDP}
        res["d"][c] = {"d": float((a.mean() - b.mean()) / sd), "diff": float(a.mean() - b.mean()),
                       "d_within": float((az.mean() - bz.mean()) / np.sqrt((az.var() + bz.var()) / 2)),
                       "auc_pooled": float(roc_auc_score(s.y, s[c])), "auc_within": per,
                       "auc_within_mean": float(np.mean(list(per.values()))),
                       "mice_above_half": int(sum(v > 0.5 for v in per.values())),
                       "p_welch": float(st.ttest_ind(a, b, equal_var=False).pvalue)}
    res["pooled"], res["within"] = {}, {}
    for nm, cols in MODELS.items():
        r_, cur = pooled_cv(s, cols)
        res["pooled"][nm] = r_
        CUR["%s|pooled|%s" % (ver, nm)] = cur
        res["within"][nm] = within_cv(s, cols)
    res["each_unit"] = {}
    for l in IEDP:
        a_, c_, n_ = each_unit(s, l)
        res["each_unit"][l] = {"auc": a_, "n_features": n_}
        CUR["%s|each_unit|%s" % (ver, l)] = c_
    res["each_unit_mean"] = float(np.mean([v["auc"] for v in res["each_unit"].values()]))
    res["add_pooled"] = lr_add(s, CF, NEW, mouse=False)
    res["add_within"] = lr_add(s, CF, NEW, mouse=True)
    OUT[ver] = res
    print("== %s  pos %d  ds %d" % (ver, sum(res["n_pos"].values()), sum(res["n_ds"].values())))
    for c, v in res["d"].items():
        print("   %-14s d %+.2f (within %+.2f) P %.3g | AUC pooled %.3f within %.3f (%d/5) %s" % (
            c, v["d"], v["d_within"], v["p_welch"], v["auc_pooled"], v["auc_within_mean"], v["mice_above_half"],
            {k: round(x, 2) for k, x in v["auc_within"].items()}))
    for nm in MODELS:
        a, b = res["pooled"][nm], res["within"][nm]
        print("   %-36s pooled %.3f (%.3f-%.3f) P %.3f | within %.3f (%d/5) %s" % (
            nm, a["auc"], a["lo"], a["hi"], a["p"], b["mean"], b["mice_above_half"],
            {k: round(x, 2) for k, x in b["within"].items()}))
    print("   each unit, inside each mouse:", {l: round(v["auc"], 3) for l, v in res["each_unit"].items()},
          "mean %.3f" % res["each_unit_mean"])
    for w in ("add_pooled", "add_within"):
        v = res[w]
        print("   %s LR %.1f df %d P %.3g  %s" % (w, v["lr"], v["df"], v["p"],
                                               {k: round(x, 3) for k, x in v["p_each"].items() if x < 0.1}))
json.dump(OUT, open(os.path.join(DATA, "ki_units.json"), "w"), indent=1)
np.savez_compressed(os.path.join(TRD, "units_curves.npz"), **CUR)
print("written")
