"""WHAT SETS UP AN IED, version 2 (12-21): the numbers asked for in the review of the Final Answer.

  python ki6_v2_compute.py -> IED Forms/data/ki_v2.json, %LOCALAPPDATA%/Jarvis/ki/v2_curves.npz

1  THE CIRCUIT, LOWER BLADE. The upper-blade gain (page 2 a-b) redone at the lower sink: each mouse's DS2s, fast power
   250-475 Hz at the lower sink against the lower sink (least squares), read at the WT median lower sink, against the
   median WT mouse. Exact Mann-Whitney, 7 WT against 5 IED+.
2  THE DENTATE'S UNITS, WINDOW BY WINDOW. All dentate units (the 25 ms traces of page 3 b), log2 rate against the
   session, in fixed windows from 3 s to 40 ms before the peak. Each discharge minus its same-mouse DS2 partner, and
   minus its WT partner (closest two sinks); per-mouse means, within-mouse sign flips (20,000). P(discharge) by the
   last second's firing (thirds within mouse), and the odds per doubling of that firing with both sinks in the model
   (logistic, a constant per mouse).
3  BOTH SINKS. Each sink against its mouse's median DS2 (log2). Unfitted within-mouse AUC for the upper sink, the
   lower sink, both together (the sum: their geometric mean) and both big (the smaller of the two); fitted (5-fold x
   10, as page 7) additive and with an interaction. Bootstrap (events within mouse, 2,000) for the AUC differences.
   P(discharge) by quadrant (each sink above or below its median DS2).
4  SMALL CURRENTS, THE TIMING SHOWN. Among small-current events (both sinks' mean below the mouse's DS2 median):
   P(discharge) by the upper blade's 100-220 Hz in the 130-30 ms before (S3) and by the slower state (S1, S2, S4),
   thirds and a 2 x 2 split at the medians, within mouse; WT for reference. The small-current pairs' dentate firing,
   window by window.
5  PREDICTION. ROC curves per mouse (vertical average over the 10 repeats) for the current, the state index and both.
"""
import json
import os
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats as st
from scipy.optimize import linear_sum_assignment
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
rng = np.random.default_rng(1221)
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
P = pd.read_csv(os.path.join(DATA, "ki_pairs_final.csv"))
R1 = json.load(open(os.path.join(DATA, "ki_final.json")))
OUT = {}
CURVES = {}
FPR = np.linspace(0, 1, 201)


def flip(by, n_perm=20000):
    """by: one array of pair differences per mouse. Mean of the mouse means; within-mouse sign flips."""
    by = [np.asarray(d, float)[np.isfinite(d)] for d in by]
    obs = np.mean([d.mean() for d in by])
    null = np.array([np.mean([(d * rng.choice((-1, 1), d.size)).mean() for d in by]) for _ in range(n_perm)])
    return {"mean_diff": float(obs), "p": float((1 + np.sum(np.abs(null) >= abs(obs))) / (n_perm + 1)),
            "per_mouse": [float(d.mean()) for d in by], "mice_up": int(sum(d.mean() > 0 for d in by)),
            "n": [int(d.size) for d in by]}


# =========================================================================== 1. the circuit, lower blade
def gain(xc, yc):
    xref = float(E[E.grp == "ctl"][xc].median())
    G, fits = {}, {}
    for lab in CTL + IEDP:
        q = E[(E.lab == lab) & (E.kind == "DS")]
        b = np.polyfit(q[xc], q[yc], 1)
        G[lab] = float(np.polyval(b, xref))
        fits[lab] = {"b": [float(v) for v in b], "x5": float(np.percentile(q[xc], 5)),
                     "x95": float(np.percentile(q[xc], 95))}
    wmed = np.median([G[l] for l in CTL])
    G = {l: v - wmed for l, v in G.items()}
    mw = st.mannwhitneyu([G[l] for l in IEDP], [G[l] for l in CTL], alternative="two-sided", method="exact")
    return {"gain_log10": G, "xref": xref, "fits": fits, "mw_p": float(mw.pvalue),
            "ied_min": float(min(G[l] for l in IEDP)), "wt_max": float(max(G[l] for l in CTL)),
            "separated": bool(min(G[l] for l in IEDP) > max(G[l] for l in CTL))}


OUT["gain_up"] = gain("up_in", "up_hf")
OUT["gain_lo"] = gain("lo_in", "lo_hf")
assert all(abs(OUT["gain_up"]["gain_log10"][l] - R1["gain_log10"][l]) < 1e-9 for l in CTL + IEDP)
gu, gl = OUT["gain_up"]["gain_log10"], OUT["gain_lo"]["gain_log10"]
OUT["gain_r_up_lo"] = float(np.corrcoef([gu[l] for l in CTL + IEDP], [gl[l] for l in CTL + IEDP])[0, 1])
# slopes: do the IED+ lines steepen at the lower blade?
sl = {l: OUT["gain_lo"]["fits"][l]["b"][0] for l in CTL + IEDP}
OUT["gain_lo"]["slope_mw_p"] = float(st.mannwhitneyu([sl[l] for l in IEDP], [sl[l] for l in CTL],
                                                     alternative="two-sided", method="exact").pvalue)
print("lower-blade gain x:", {l: round(10 ** v, 2) for l, v in gl.items()}, "MW P %.4f" % OUT["gain_lo"]["mw_p"],
      "separated", OUT["gain_lo"]["separated"], "r(up,lo) %.2f" % OUT["gain_r_up_lo"])

# =========================================================================== 2. the dentate's units, window by window
TR = {lab: np.load(os.path.join(TRD, "%s_traces.npz" % lab)) for lab in CTL + IEDP}
T = TR["m13"]["t"]                                           # bin centers, 25 ms bins
pos = E.groupby("lab").cumcount().to_numpy()
WINS = [(-3.0, -2.0), (-2.0, -1.0), (-1.0, -0.5), (-0.5, -0.2), (-0.2, -0.04), (-1.0, -0.04)]
WNAME = ["3–2 s", "2–1 s", "1–0.5 s", "0.5–0.2 s", "200–40 ms", "the last second (1 s–40 ms)"]
V = np.full((len(E), len(WINS)), np.nan)
for lab in CTL + IEDP:
    idx = np.flatnonzero(E.lab.to_numpy() == lab)
    tr = TR[lab]["cells_dg"].astype(float)[pos[idx]]
    for j, (a, b) in enumerate(WINS):
        m = (T >= a - 1e-9) & (T + 0.0125 <= b + 1e-9)       # whole bins inside the window
        V[idx, j] = np.log2((np.nanmean(tr[:, m], axis=1) + 0.1) / 1.1)
LAST = len(WINS) - 1
W_ = E[E.grp == "ctl"]
cases = E.loc[P.case]
r_, c_ = linear_sum_assignment(((cases[["up_in", "lo_in"]].to_numpy()[:, None] -
                                 W_[["up_in", "lo_in"]].to_numpy()[None]) ** 2).sum(-1))
wt_partner = W_.index[c_].to_numpy()
win = {"names": WNAME, "edges": WINS, "vs_ds2": [], "vs_wt": [], "ds2_vs_wt": []}
for j in range(len(WINS)):
    by_d = [V[P[P.lab == l].case, j] - V[P[P.lab == l].ds2, j] for l in IEDP]
    by_w = [V[P[P.lab == l].case, j] - V[wt_partner[(P.lab == l).to_numpy()], j] for l in IEDP]
    by_dw = [V[P[P.lab == l].ds2, j] - V[wt_partner[(P.lab == l).to_numpy()], j] for l in IEDP]
    win["vs_ds2"].append(flip(by_d))
    win["vs_wt"].append(flip(by_w))
    win["ds2_vs_wt"].append(flip(by_dw))
    print("units %-28s vs DS2 %+.3f P %.4f up %d/5 | vs WT %+.3f P %.4f up %d/5" % (
        WNAME[j], win["vs_ds2"][-1]["mean_diff"], win["vs_ds2"][-1]["p"], win["vs_ds2"][-1]["mice_up"],
        win["vs_wt"][-1]["mean_diff"], win["vs_wt"][-1]["p"], win["vs_wt"][-1]["mice_up"]))
OUT["units_windows"] = win
E["fire1s"] = V[:, LAST]
# P(discharge) by the last second's firing, thirds within mouse
E["fire_t"] = E.groupby("lab").fire1s.transform(lambda v: pd.qcut(v.rank(method="first"), 3, labels=False))
pf = {l: [float(E[(E.lab == l) & (E.fire_t == k)].dis.mean()) for k in range(3)] for l in CTL + IEDP}
fire_lvl = {l: [float(E[(E.lab == l) & (E.fire_t == k)].fire1s.median()) for k in range(3)] for l in CTL + IEDP}
OUT["p_by_fire"] = {"per_mouse": pf, "ied_mean": [float(np.mean([pf[l][k] for l in IEDP])) for k in range(3)],
                    "wt_mean": [float(np.mean([pf[l][k] for l in CTL])) for k in range(3)],
                    "ied_rising": int(sum(pf[l][2] > pf[l][0] for l in IEDP)),
                    "fire_level_ied": [float(np.median([fire_lvl[l][k] for l in IEDP])) for k in range(3)],
                    "fire_level_wt": [float(np.median([fire_lvl[l][k] for l in CTL])) for k in range(3)],
                    "n_wt_top": int(sum((E.lab == l).values @ (E.fire_t == 2).values for l in CTL))}
# odds per doubling of the last second's firing, both sinks in the model, a constant per mouse
I = E[E.grp == "ied"].copy()
med = I[I.dis == 0].groupby("lab")[["up_in", "lo_in"]].median()
I["lu"] = np.log2(I.up_in.clip(lower=0.5) / I.lab.map(med.up_in))
I["ll"] = np.log2(I.lo_in.clip(lower=0.5) / I.lab.map(med.lo_in))
Xd = pd.get_dummies(I.lab, drop_first=True).astype(float)
Xd[["lu", "ll", "fire1s"]] = I[["lu", "ll", "fire1s"]]
ok = np.isfinite(Xd).all(axis=1)
fit = sm.Logit(I.dis[ok], sm.add_constant(Xd[ok])).fit(disp=0)
ci = fit.conf_int().loc["fire1s"].to_numpy()
OUT["fire_odds"] = {"or_per_doubling": float(np.exp(fit.params["fire1s"])), "ci": [float(np.exp(ci[0])), float(np.exp(ci[1]))],
                    "p": float(fit.pvalues["fire1s"]), "or_upper_sink_per_doubling": float(np.exp(fit.params["lu"])),
                    "or_lower_sink_per_doubling": float(np.exp(fit.params["ll"])), "per_mouse": {}}
for l in IEDP:
    q = I[(I.lab == l)]
    q = q[np.isfinite(q[["lu", "ll", "fire1s"]]).all(axis=1)]
    try:
        f1 = sm.Logit(q.dis, sm.add_constant(q[["lu", "ll", "fire1s"]])).fit(disp=0)
        OUT["fire_odds"]["per_mouse"][l] = float(np.exp(f1.params["fire1s"]))
    except Exception:                                        # noqa: BLE001
        OUT["fire_odds"]["per_mouse"][l] = float("nan")
diff_last = OUT["units_windows"]["vs_ds2"][LAST]["mean_diff"]
OUT["fire_odds"]["or_at_observed_rise"] = float(OUT["fire_odds"]["or_per_doubling"] ** diff_last)
print("P(dis) by last-second firing thirds, IED+ mean:", np.round(OUT["p_by_fire"]["ied_mean"], 3),
      "rising", OUT["p_by_fire"]["ied_rising"], "| OR per doubling %.2f (%.2f-%.2f) P %.2g" % (
          OUT["fire_odds"]["or_per_doubling"], *OUT["fire_odds"]["ci"], OUT["fire_odds"]["p"]),
      "per mouse", {k: round(v, 2) for k, v in OUT["fire_odds"]["per_mouse"].items()})

# =========================================================================== 3. both sinks
I["both_sum"] = I.lu + I.ll
I["both_min"] = np.minimum(I.lu, I.ll)
SC = {"upper": "lu", "lower": "ll", "both_sum": "both_sum", "both_min": "both_min", "v1_mean": "input"}
auc = {k: {} for k in SC}
rocs = {k: [] for k in SC}
for l in IEDP:
    q = I[I.lab == l]
    for k, c in SC.items():
        auc[k][l] = float(roc_auc_score(q.dis, q[c]))
        f_, t_, _ = roc_curve(q.dis, q[c])
        rocs[k].append(np.interp(FPR, f_, t_))
for k in SC:
    CURVES["sinks_" + k] = np.array(rocs[k])
# bootstrap the differences (events within mouse, stratified by outcome)
BOOT = 2000
pairs_cmp = [("both_min", "upper"), ("both_min", "lower"), ("both_min", "both_sum"), ("both_sum", "upper"),
             ("both_sum", "lower"), ("upper", "lower")]
bd = {pc: [] for pc in pairs_cmp}
K4 = ("upper", "lower", "both_sum", "both_min")
groups = {l: (I[(I.lab == l) & (I.dis == 1)][[SC[k] for k in K4]].to_numpy(),
              I[(I.lab == l) & (I.dis == 0)][[SC[k] for k in K4]].to_numpy()) for l in IEDP}
for _ in range(BOOT):
    acc = {pc: [] for pc in pairs_cmp}
    for l in IEDP:
        a, b = groups[l]
        qa = a[rng.integers(0, len(a), len(a))]
        qb = b[rng.integers(0, len(b), len(b))]
        y = np.r_[np.ones(len(qa)), np.zeros(len(qb))]
        aa = {k: roc_auc_score(y, np.r_[qa[:, i], qb[:, i]]) for i, k in enumerate(K4)}
        for pc in pairs_cmp:
            acc[pc].append(aa[pc[0]] - aa[pc[1]])
    for pc in pairs_cmp:
        bd[pc].append(np.mean(acc[pc]))
cmp_out = {}
for pc in pairs_cmp:
    d = np.array(bd[pc])
    obs = float(np.mean([auc[pc[0]][l] - auc[pc[1]][l] for l in IEDP]))
    cmp_out["%s_minus_%s" % pc] = {"mean_diff": obs, "ci": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))],
                                   "p": float(min(1.0, 2 * min(np.mean(d <= 0), np.mean(d >= 0)))),
                                   "mice_up": int(sum(auc[pc[0]][l] > auc[pc[1]][l] for l in IEDP))}
OUT["sinks_auc"] = {"unfitted": auc, "compare": cmp_out}
for k in SC:
    print("AUC %-9s %s  mean %.3f" % (k, " ".join("%.2f" % auc[k][l] for l in IEDP), np.mean(list(auc[k].values()))))
for k, v in cmp_out.items():
    print("  %-26s %+.3f [%+.3f, %+.3f] P %.3f up %d/5" % (k, v["mean_diff"], *v["ci"], v["p"], v["mice_up"]))
# quadrants
quad = {}
for l in IEDP:
    q = I[I.lab == l]
    quad[l] = {}
    for nm, m in (("both_small", (q.lu <= 0) & (q.ll <= 0)), ("upper_only", (q.lu > 0) & (q.ll <= 0)),
                  ("lower_only", (q.lu <= 0) & (q.ll > 0)), ("both_big", (q.lu > 0) & (q.ll > 0))):
        quad[l][nm] = {"n": int(m.sum()), "n_dis": int(q.dis[m].sum()), "p": float(q.dis[m].mean()) if m.sum() else float("nan"),
                       "share_of_dis": float(q.dis[m].sum() / q.dis.sum())}
qn = ["both_small", "upper_only", "lower_only", "both_big"]
OUT["quadrants"] = {"per_mouse": quad, "mean_p": {k: float(np.nanmean([quad[l][k]["p"] for l in IEDP])) for k in qn},
                    "mean_share": {k: float(np.mean([quad[l][k]["share_of_dis"] for l in IEDP])) for k in qn},
                    "n_dis": {k: int(sum(quad[l][k]["n_dis"] for l in IEDP)) for k in qn},
                    "n": {k: int(sum(quad[l][k]["n"] for l in IEDP)) for k in qn},
                    "both_big_highest": int(sum(quad[l]["both_big"]["p"] >= max(quad[l][k]["p"] for k in qn[:3]) for l in IEDP))}
print("quadrants mean P:", {k: round(v, 3) for k, v in OUT["quadrants"]["mean_p"].items()},
      "share of discharges:", {k: round(v, 3) for k, v in OUT["quadrants"]["mean_share"].items()},
      "both big highest in", OUT["quadrants"]["both_big_highest"])
# interaction: does 'both big' add beyond the two sinks? logistic, constant per mouse
Xi = pd.get_dummies(I.lab, drop_first=True).astype(float)
Xi["lu"], Xi["ll"], Xi["lu_x_ll"] = I.lu, I.ll, I.lu * I.ll
fi = sm.Logit(I.dis, sm.add_constant(Xi)).fit(disp=0)
OUT["sinks_interaction"] = {"coef": float(fi.params["lu_x_ll"]), "p": float(fi.pvalues["lu_x_ll"]),
                            "or_upper": float(np.exp(fi.params["lu"])), "or_lower": float(np.exp(fi.params["ll"]))}
Xa = Xi.drop(columns=["lu_x_ll"])
fa = sm.Logit(I.dis, sm.add_constant(Xa)).fit(disp=0)
OUT["sinks_additive"] = {"or_upper": float(np.exp(fa.params["lu"])), "p_upper": float(fa.pvalues["lu"]),
                         "or_lower": float(np.exp(fa.params["ll"])), "p_lower": float(fa.pvalues["ll"])}
print("interaction coef %+.3f P %.3g; additive OR upper %.2f (P %.2g) lower %.2f (P %.2g)" % (
    OUT["sinks_interaction"]["coef"], OUT["sinks_interaction"]["p"], OUT["sinks_additive"]["or_upper"],
    OUT["sinks_additive"]["p_upper"], OUT["sinks_additive"]["or_lower"], OUT["sinks_additive"]["p_lower"]))

# =========================================================================== 5. prediction: fitted models, ROC curves
z = lambda v: (np.log2(v.clip(lower=0.5)) - np.log2(v.clip(lower=0.5)).mean()) / np.log2(v.clip(lower=0.5)).std()  # noqa: E731
I["in_up_z"] = I.groupby("lab").up_in.transform(z)
I["in_lo_z"] = I.groupby("lab").lo_in.transform(z)
I["in_x"] = I.in_up_z * I.in_lo_z
I["in_min"] = I.groupby("lab").both_min.transform(lambda v: (v - v.mean()) / v.std())
S4 = ["S1", "S2", "S3", "S4"]
MODELS = {"current (both sinks, added)": ["in_up_z", "in_lo_z"],
          "current (both sinks, with interaction)": ["in_up_z", "in_lo_z", "in_x"],
          "current (both big)": ["in_min"],
          "current (upper sink)": ["in_up_z"],
          "current (lower sink)": ["in_lo_z"],
          "state, four measures fitted": S4,
          "current + state": ["in_up_z", "in_lo_z"] + S4,
          "current (with interaction) + state": ["in_up_z", "in_lo_z", "in_x"] + S4,
          "current + state index": ["in_up_z", "in_lo_z", "state"]}
fitted = {}
for nm, cols in MODELS.items():
    w, lomo, curves = {}, {}, []
    for l in IEDP:
        q = I[I.lab == l]
        y = q.dis.to_numpy()
        Xm = q[cols].fillna(0).to_numpy()
        a, cv = [], []
        for r in range(10):
            pr = np.zeros(len(y))
            for tr, te in StratifiedKFold(5, shuffle=True, random_state=r).split(Xm, y):
                pr[te] = LogisticRegression(C=1.0, class_weight="balanced").fit(Xm[tr], y[tr]).predict_proba(Xm[te])[:, 1]
            a.append(roc_auc_score(y, pr))
            f_, t_, _ = roc_curve(y, pr)
            cv.append(np.interp(FPR, f_, t_))
        w[l] = float(np.mean(a))
        curves.append(np.mean(cv, axis=0))
        trn = I[I.lab != l]
        m = LogisticRegression(C=1.0, class_weight="balanced").fit(trn[cols].fillna(0), trn.dis)
        lomo[l] = float(roc_auc_score(q.dis, m.predict_proba(q[cols].fillna(0))[:, 1]))
    fitted[nm] = {"within": w, "lomo": lomo, "mean_within": float(np.mean(list(w.values())))}
    CURVES["fit_" + nm] = np.array(curves)
    print("fit %-38s %s  mean %.3f | LOMO %s" % (nm, " ".join("%.2f" % w[l] for l in IEDP), np.mean(list(w.values())),
                                                 " ".join("%.2f" % lomo[l] for l in IEDP)))
st_curves = []
for l in IEDP:
    q = I[I.lab == l]
    f_, t_, _ = roc_curve(q.dis, q.state.fillna(0))
    st_curves.append(np.interp(FPR, f_, t_))
CURVES["state_index"] = np.array(st_curves)
fitted["state index (unfitted)"] = {"within": {l: float(roc_auc_score(I[I.lab == l].dis, I[I.lab == l].state.fillna(0)))
                                               for l in IEDP}}
fitted["state index (unfitted)"]["mean_within"] = float(np.mean(list(fitted["state index (unfitted)"]["within"].values())))
OUT["fitted_auc"] = fitted
# does current + state beat each alone, mouse by mouse?
OUT["cs_beats"] = {"current": int(sum(fitted["current + state"]["within"][l] > fitted["current (both sinks, added)"]["within"][l] for l in IEDP)),
                   "state": int(sum(fitted["current + state"]["within"][l] > fitted["state, four measures fitted"]["within"][l] for l in IEDP))}

# =========================================================================== 4. small currents: the timing shown
L = pd.read_csv(os.path.join(DATA, "ki_low.csv"))
L["occ"] = L.groupby(["lab", "t_pk"]).cumcount()
E["occ2"] = E.groupby(["lab", "t_pk"]).cumcount()
key = {(r.lab, round(r.t_pk, 6), r.occ2): i for i, r in E[["lab", "t_pk", "occ2"]].iterrows()}
L["eidx"] = [key[(r.lab, round(r.t_pk, 6), r.occ)] for r in L[["lab", "t_pk", "occ"]].itertuples()]
E["low"] = False
E.loc[L.eidx[L.low].to_numpy(), "low"] = True
wmed_in = E[(E.grp == "ctl")].groupby("lab").input.median()
wl = E.grp == "ctl"
E.loc[wl, "low"] = (E.input[wl] < E.lab[wl].map(wmed_in)).to_numpy()
E["slow"] = E[["S1", "S2", "S4"]].mean(axis=1)
sm_ = {}
for nm, c in (("fast", "S3"), ("slow", "slow"), ("state", "state")):
    pm, lv = {}, {}
    for l in CTL + IEDP:
        q = E[(E.lab == l) & E.low]
        tt = pd.qcut(q[c].rank(method="first"), 3, labels=False)
        pm[l] = [float(q.dis[tt == k].mean()) for k in range(3)]
        lv[l] = [float(q[c][tt == k].median()) for k in range(3)]
    sm_[nm] = {"per_mouse": pm, "ied_mean": [float(np.mean([pm[l][k] for l in IEDP])) for k in range(3)],
               "ied_rising": int(sum(pm[l][2] > pm[l][0] for l in IEDP)),
               "level_ied": [float(np.median([lv[l][k] for l in IEDP])) for k in range(3)],
               "level_wt": [float(np.median([lv[l][k] for l in CTL])) for k in range(3)],
               "n_wt_top": int(sum(((E.lab == l) & E.low).sum() // 3 for l in CTL))}
    print("small currents, P(dis) by %-5s thirds: %s  rising %d/5; level IED+ %s WT %s" % (
        nm, np.round(sm_[nm]["ied_mean"], 3), sm_[nm]["ied_rising"], np.round(sm_[nm]["level_ied"], 2),
        np.round(sm_[nm]["level_wt"], 2)))
# 2 x 2: fast activity (S3) above/below the mouse's median x slower state above/below, small currents
g2 = {}
for l in CTL + IEDP:
    q = E[(E.lab == l) & E.low]
    hf = q.S3 > q.S3.median()
    hs = q.slow > q.slow.median()
    g2[l] = {"%s_%s" % (a_, b_): {"p": float(q.dis[(hf == (a_ == "fast")) & (hs == (b_ == "active"))].mean()),
                                  "n": int(((hf == (a_ == "fast")) & (hs == (b_ == "active"))).sum()),
                                  "n_dis": int(q.dis[(hf == (a_ == "fast")) & (hs == (b_ == "active"))].sum())}
             for a_ in ("quiet", "fast") for b_ in ("quiet", "active")}
cells = ["quiet_quiet", "quiet_active", "fast_quiet", "fast_active"]
sm_["grid2"] = {"per_mouse": g2, "ied_mean": {k: float(np.mean([g2[l][k]["p"] for l in IEDP])) for k in cells},
                "wt_n": {k: int(sum(g2[l][k]["n"] for l in CTL)) for k in cells},
                "wt_dis": {k: int(sum(g2[l][k]["n_dis"] for l in CTL)) for k in cells},
                "ied_n": {k: int(sum(g2[l][k]["n"] for l in IEDP)) for k in cells},
                "ied_dis": {k: int(sum(g2[l][k]["n_dis"] for l in IEDP)) for k in cells},
                "both_highest": int(sum(g2[l]["fast_active"]["p"] >= max(g2[l][k]["p"] for k in cells[:3]) for l in IEDP))}
print("small currents 2x2 IED+ mean:", {k: round(v, 3) for k, v in sm_["grid2"]["ied_mean"].items()},
      "highest in", sm_["grid2"]["both_highest"], "| WT n", sm_["grid2"]["wt_n"], "dis", sm_["grid2"]["wt_dis"])
# the small-current pairs' dentate firing, window by window
PR = pd.read_csv(os.path.join(DATA, "ki_low_pairs.csv"))
PR["ce"] = L.eidx[PR.case].to_numpy()
PR["de"] = L.eidx[PR.ds2].to_numpy()
sw = []
for j in range(len(WINS)):
    sw.append(flip([V[PR[PR.lab == l].ce, j] - V[PR[PR.lab == l].de, j] for l in IEDP]))
    print("small pairs units %-28s %+.3f P %.4f up %d/5" % (WNAME[j], sw[-1]["mean_diff"], sw[-1]["p"], sw[-1]["mice_up"]))
sm_["units_windows"] = sw
# per-mouse firing difference curves, small pairs and all pairs (25 ms, smoothed over 8 bins)
k8 = np.ones(8) / 8
for nm, cs, ds in (("small", "ce", "de"), ("all", "case", "ds2")):
    src = PR if nm == "small" else P
    D = []
    for l in IEDP:
        sub = src[src.lab == l]
        a = np.array([np.log2(TR[l]["cells_dg"][pos[e]].astype(float) + 0.25) for e in sub[cs]])
        b = np.array([np.log2(TR[l]["cells_dg"][pos[e]].astype(float) + 0.25) for e in sub[ds]])
        D.append(np.convolve(np.nanmean(a, 0) - np.nanmean(b, 0), k8, mode="same"))
    CURVES["units_diff_%s" % nm] = np.array(D)
CURVES["units_t"] = T
OUT["small"] = sm_
OUT["fpr"] = "np.linspace(0, 1, 201)"
json.dump(OUT, open(os.path.join(DATA, "ki_v2.json"), "w"), indent=1)
np.savez_compressed(os.path.join(TRD, "v2_curves.npz"), fpr=FPR, **{k: np.asarray(v) for k, v in CURVES.items()})
print("written")
