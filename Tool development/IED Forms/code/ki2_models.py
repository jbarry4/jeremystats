"""WHAT SETS UP AN IED (12-18), step 2: models and tests on ki1's features.

  python ki2_models.py -> IED Forms/data/ki_results.json, ki_matched.csv, ki_univariate.csv, ki_auc.csv

Outcome: a DISCHARGE (BT or IED) against a DS2, inside the IED+ mice; IED alone as a check.
1 MATCHED INPUT. Every discharge gets the DS2 of the same mouse whose two sinks are closest (Mahalanobis on the two
  sinks, without replacement), and the WT DS2 whose two sinks are closest (any WT mouse). Same current, three outcomes.
2 UNIVARIATE FINGERPRINT. Each feature, inside each IED+ mouse, residualised on the two sinks (fit on that mouse's
  DS2s), then discharge against DS2 as an AUC; combined over the five mice (Stouffer), how many agree, and a
  within-mouse permutation of the matched pairs (sign flips of each pair's difference, mice weighted equally).
3 PREDICTION, after Klorig: ridge logistic regression, features as within-mouse z-scores, input (the two sinks) as the
  baseline. Within each mouse: repeated stratified 5-fold CV; across mice: leave one mouse out. AUC for the input
  alone, input + each feature family, input + everything, and everything but the families that can see the event
  itself (onset) or the previous one (timing).
4 WT. The gain-free features (rates against the session's own, ratios, intervals, noise units, ms) are compared
  across groups directly; a model trained on the IED+ mice scores the WT DS2s.
"""
import json
import os
import warnings

import numpy as np
import pandas as pd
from scipy import stats as st
from scipy.optimize import linear_sum_assignment
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedKFold

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
rng = np.random.default_rng(23)
F = pd.concat([pd.read_csv(os.path.join(DATA, "ki_features_%s.csv" % l)) for l in CTL + IEDP], ignore_index=True)
META_COLS = ["lab", "grp", "kind", "t_pk", "up_in", "lo_in", "up_ica", "lo_ica", "up_hf", "lo_hf", "up_cells",
             "lo_cells"]
FEATS = [c for c in F.columns if c not in META_COLS]
F["disch"] = F.kind.isin(["BT", "IED"]).astype(int)
F["ied"] = (F.kind == "IED").astype(int)
F["in_mean"] = (F.up_in + F.lo_in) / 2


def family(c):
    if c.startswith("onset") or c.endswith("_onset"):
        return "onset"
    if c.startswith("ctx"):
        return "context"
    if c.startswith("cells"):
        return "cells"
    if c in ("since_any", "since_ds", "since_ied_bt", "n_5s", "n_30s", "prev_ied_bt", "t_frac"):
        return "timing"
    if c.startswith("csd"):
        return "csd"
    if c == "mid_aperiodic":
        return "aperiodic"
    if "hfa" in c:
        return "fast"
    if any(k in c for k in ("linelen", "mobility", "complexity", "blade_")):
        return "dynamics"
    return "slow"


FAM = {c: family(c) for c in FEATS}
FAMS = ["slow", "context", "dynamics", "fast", "aperiodic", "csd", "cells", "timing", "onset"]
GAIN_FREE = [c for c in FEATS if FAM[c] in ("cells", "timing", "csd", "onset", "aperiodic") or
             c.endswith("theta_delta") or c.startswith("blade_") or "complexity" in c or "mobility" in c]

# within-mouse z (and a median fill)
Z = F.copy()
for c in FEATS:
    Z[c] = F.groupby("lab")[c].transform(lambda v: (v - v.median()) / (1.4826 * (v - v.median()).abs().median() + 1e-9)
                                         if v.notna().sum() > 3 else v * 0)
    Z[c] = Z[c].clip(-6, 6).fillna(0)
for c in ("up_in", "lo_in"):
    Z[c + "_z"] = F.groupby("lab")[c].transform(lambda v: (v - v.mean()) / (v.std() + 1e-9))
    Z[c + "_z2"] = Z[c + "_z"] ** 2
BASE = ["up_in_z", "lo_in_z", "up_in_z2", "lo_in_z2"]
I = Z[Z.grp == "ied"].reset_index(drop=True)
FI = F[F.grp == "ied"].reset_index(drop=True)
W = F[(F.grp == "ctl")].reset_index(drop=True)

# ------------------------------------------------------------------ 1 matched input
def match(cases, pool, cols):
    if len(pool) == 0 or len(cases) == 0:
        return []
    A_ = cases[cols].to_numpy(float)
    B_ = pool[cols].to_numpy(float)
    S = np.cov(np.vstack([A_, B_]).T) + np.eye(len(cols)) * 1e-6
    Si = np.linalg.inv(S)
    D = np.array([[float((a - b) @ Si @ (a - b)) for b in B_] for a in A_])
    r, c = linear_sum_assignment(D)
    return [(cases.index[i], pool.index[j], D[i, j]) for i, j in zip(r, c)]


pairs = []
for lab in IEDP:
    q = FI[FI.lab == lab]
    cases = q[q.disch == 1]
    pool = q[q.kind == "DS"]
    for a, b, d in match(cases, pool, ["up_in", "lo_in"]):
        pairs.append({"lab": lab, "case": a, "ctl_ds2": b, "dist": d, "case_kind": FI.kind[a]})
P = pd.DataFrame(pairs)
# the WT partner for every discharge (closest two sinks among all WT DS2s, without replacement)
wt_pairs = match(FI.loc[P.case], W, ["up_in", "lo_in"])
P["wt"] = [b for _a, b, _d in wt_pairs]
P["wt_lab"] = W.lab.to_numpy()[P.wt.to_numpy()]
for c in ("up_in", "lo_in"):
    P["case_" + c] = FI[c].to_numpy()[P.case.to_numpy()]
    P["ds2_" + c] = FI[c].to_numpy()[P.ctl_ds2.to_numpy()]
    P["wt_" + c] = W[c].to_numpy()[P.wt.to_numpy()]
P.to_csv(os.path.join(DATA, "ki_matched.csv"), index=False)
print("matched pairs: %d (BT %d, IED %d); input case vs DS2 partner: up %.1f vs %.1f, lo %.1f vs %.1f; WT %.1f / %.1f"
      % (len(P), (P.case_kind == "BT").sum(), (P.case_kind == "IED").sum(), P.case_up_in.median(),
         P.ds2_up_in.median(), P.case_lo_in.median(), P.ds2_lo_in.median(), P.wt_up_in.median(),
         P.wt_lo_in.median()))


def pair_test(col, Zsrc=I, idx_a="case", idx_b="ctl_ds2", n_perm=10000):
    """Mean over mice of the mean pair difference (within-mouse z), sign-flip permutation of the pairs within mice."""
    d_by = []
    for lab in IEDP:
        pp = P[P.lab == lab]
        if len(pp) == 0:
            continue
        d_by.append(Zsrc[col].to_numpy()[pp[idx_a].to_numpy()] - Zsrc[col].to_numpy()[pp[idx_b].to_numpy()])
    obs = np.mean([d.mean() for d in d_by])
    null = np.empty(n_perm)
    for k in range(n_perm):
        null[k] = np.mean([(d * rng.choice((-1, 1), d.size)).mean() for d in d_by])
    p = (1 + np.sum(np.abs(null) >= abs(obs))) / (n_perm + 1)
    return float(obs), float(p), int(sum(d.mean() > 0 for d in d_by))


# ------------------------------------------------------------------ 2 univariate fingerprint
uni = []
for c in FEATS:
    aucs, zs = [], []
    for lab in IEDP:
        q = FI[FI.lab == lab]
        ds = q[q.kind == "DS"]
        X_ = np.c_[np.ones(len(ds)), ds.up_in, ds.lo_in]
        y_ = ds[c].to_numpy(float)
        ok = np.isfinite(y_)
        if ok.sum() < 10 or q[c].notna().sum() < 10:
            continue
        beta = np.linalg.lstsq(X_[ok], y_[ok], rcond=None)[0]
        res = q[c].to_numpy(float) - np.c_[np.ones(len(q)), q.up_in, q.lo_in] @ beta
        a_ = res[(q.disch == 1).to_numpy() & np.isfinite(res)]
        b_ = res[(q.disch == 0).to_numpy() & np.isfinite(res)]
        if len(a_) < 3 or len(b_) < 3:
            continue
        u = st.mannwhitneyu(a_, b_, alternative="two-sided")
        A = u.statistic / (len(a_) * len(b_))
        aucs.append(A)
        zs.append(np.sign(A - 0.5) * st.norm.isf(max(u.pvalue, 1e-300) / 2))
    if not aucs:
        continue
    obs, p_pair, n_up = pair_test(c, n_perm=2000)
    uni.append({"feature": c, "family": FAM[c], "gain_free": c in GAIN_FREE, "auc_median": float(np.median(aucs)),
                "aucs": " ".join("%.3f" % a for a in aucs), "n_mice": len(aucs),
                "n_above": int(sum(a > 0.5 for a in aucs)), "stouffer_p": float(2 * st.norm.sf(abs(np.sum(zs) /
                                                                                                    np.sqrt(len(zs))))),
                "pair_diff_z": obs, "pair_p": p_pair, "pair_mice_up": n_up})
U = pd.DataFrame(uni).sort_values("stouffer_p")
U.to_csv(os.path.join(DATA, "ki_univariate.csv"), index=False)
pd.set_option("display.width", 250)
print("\nTOP FEATURES (discharge vs DS2 at matched input, inside IED+ mice):")
print(U.head(30)[["feature", "family", "auc_median", "n_above", "n_mice", "stouffer_p", "pair_diff_z", "pair_p",
                  "pair_mice_up"]].round(4).to_string(index=False))

# ------------------------------------------------------------------ 3 prediction


def fit_auc(Xtr, ytr, Xte, yte, C=0.1):
    m = LogisticRegression(C=C, penalty="l2", max_iter=2000, class_weight="balanced")
    m.fit(Xtr, ytr)
    return roc_auc_score(yte, m.predict_proba(Xte)[:, 1]), m


def within_cv(cols, target="disch", reps=5):
    out = {}
    for lab in IEDP:
        q = I[I.lab == lab]
        y = q[target].to_numpy()
        if y.sum() < 5:
            continue
        X = q[cols].to_numpy(float)
        aucs = []
        for r in range(reps):
            skf = StratifiedKFold(n_splits=min(5, int(y.sum())), shuffle=True, random_state=r)
            pr = np.zeros(len(y))
            for tr, te in skf.split(X, y):
                m = LogisticRegression(C=0.1, max_iter=2000, class_weight="balanced").fit(X[tr], y[tr])
                pr[te] = m.predict_proba(X[te])[:, 1]
            aucs.append(roc_auc_score(y, pr))
        out[lab] = float(np.mean(aucs))
    return out


def lomo(cols, target="disch"):
    out = {}
    for lab in IEDP:
        tr = I[I.lab != lab]
        te = I[I.lab == lab]
        if te[target].sum() < 3:
            continue
        a, _m = fit_auc(tr[cols].to_numpy(float), tr[target].to_numpy(), te[cols].to_numpy(float),
                        te[target].to_numpy())
        out[lab] = float(a)
    return out


fam_cols = {f: [c for c in FEATS if FAM[c] == f] for f in FAMS}
SETS = [("input", BASE)] + [("input + %s" % f, BASE + fam_cols[f]) for f in FAMS]
pre_only = [c for c in FEATS if FAM[c] not in ("onset", "timing")]
SETS += [("input + all before the event (no timing, no onset)", BASE + pre_only),
         ("input + all but onset", BASE + [c for c in FEATS if FAM[c] != "onset"]),
         ("input + everything", BASE + FEATS),
         ("everything, no input", FEATS)]
rows = []
for nm, cols in SETS:
    wc = within_cv(cols)
    lo_ = lomo(cols)
    wci = within_cv(cols, "ied")
    rows.append({"set": nm, "within_median": float(np.median(list(wc.values()))), "within": wc,
                 "lomo_median": float(np.median(list(lo_.values()))), "lomo": lo_,
                 "within_ied_median": float(np.median(list(wci.values()))) if wci else np.nan, "within_ied": wci})
    print("%-55s within-mouse AUC %.3f %s | leave-one-mouse-out %.3f | IED only %.3f"
          % (nm, rows[-1]["within_median"], " ".join("%.2f" % v for v in wc.values()), rows[-1]["lomo_median"],
             rows[-1]["within_ied_median"]), flush=True)
AUC = pd.DataFrame(rows)
AUC.to_csv(os.path.join(DATA, "ki_auc.csv"), index=False)

# ------------------------------------------------------------------ 4 the full model's weights (pooled IED+)
Xall = I[BASE + FEATS].to_numpy(float)
mfull = LogisticRegression(C=0.1, max_iter=4000, class_weight="balanced").fit(Xall, I.disch.to_numpy())
coef = pd.Series(mfull.coef_[0], index=BASE + FEATS).sort_values()
print("\nlargest weights (pooled IED+ model):")
print(pd.concat([coef.head(12), coef.tail(12)]).round(3).to_string())

# ------------------------------------------------------------------ 5 WT: the gain-free state, compared directly
G = {"WT DS2": F[(F.grp == "ctl")], "IED+ DS2": F[(F.grp == "ied") & (F.kind == "DS")],
     "IED+ BT": F[F.kind == "BT"], "IED+ IED": F[F.kind == "IED"]}
wt_rows = []
for c in GAIN_FREE:
    med = {g: d.groupby("lab")[c].median() for g, d in G.items()}
    p_wt_ied = st.mannwhitneyu(med["WT DS2"].dropna(), med["IED+ DS2"].dropna(), alternative="two-sided").pvalue \
        if med["WT DS2"].notna().sum() > 2 else np.nan
    # matched: discharge vs its WT partner and vs its DS2 partner (raw, gain-free units)
    a = FI[c].to_numpy()[P.case.to_numpy()]
    b = FI[c].to_numpy()[P.ctl_ds2.to_numpy()]
    w = W[c].to_numpy()[P.wt.to_numpy()]
    wt_rows.append({"feature": c, "family": FAM[c], "wt_mice_median": float(med["WT DS2"].median()),
                    "iedp_ds2_mice_median": float(med["IED+ DS2"].median()),
                    "bt_mice_median": float(med["IED+ BT"].median()), "ied_mice_median": float(med["IED+ IED"].median()),
                    "p_wt_vs_iedp_ds2_mice": float(p_wt_ied),
                    "matched_case_median": float(np.nanmedian(a)), "matched_ds2_median": float(np.nanmedian(b)),
                    "matched_wt_median": float(np.nanmedian(w)),
                    "p_case_vs_wt_events": float(st.mannwhitneyu(a[np.isfinite(a)], w[np.isfinite(w)]).pvalue)})
WT = pd.DataFrame(wt_rows)
WT.to_csv(os.path.join(DATA, "ki_wt.csv"), index=False)
print("\nGAIN-FREE FEATURES, matched input (discharge | its IED+ DS2 partner | its WT partner):")
print(WT.merge(U[["feature", "stouffer_p"]], on="feature").sort_values("stouffer_p").head(20)[
    ["feature", "matched_case_median", "matched_ds2_median", "matched_wt_median", "p_case_vs_wt_events",
     "wt_mice_median", "iedp_ds2_mice_median", "p_wt_vs_iedp_ds2_mice"]].round(3).to_string(index=False))
json.dump({"n_pairs": int(len(P)), "fam_cols": {k: v for k, v in fam_cols.items()},
           "gain_free": GAIN_FREE}, open(os.path.join(DATA, "ki_results.json"), "w"), indent=1)
