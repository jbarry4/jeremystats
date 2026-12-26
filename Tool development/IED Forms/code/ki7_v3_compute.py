"""WHAT SETS UP AN IED, version 3 (12-21): IEDs on their own, and one quadrant of the two sinks at a time.

  python ki7_v3_compute.py -> IED Forms/data/ki_v3.json, %LOCALAPPDATA%/Jarvis/ki/v3_curves.npz

TERMS. Root Canal's Halo run (the DS story menu's) classes every event: IED (inside the IED border, or its halo),
BT (borderline transient: inside both borders at once, or in the halo's ambiguous zone), DS (dentate spike; here DS2
only, DS1 taken out). Versions 1-2 pooled IEDs and BTs as "discharges"; version 3 keeps them apart.

1  COUNTS. IEDs, BTs and DSs in each quadrant of the two sinks (each sink against the mouse's median DS), pooled and
   per mouse. The WT recordings' own Root Canal IEDs and BTs, which the battery never took in (it took WT DSs only).
2  DOES LUMPING CHANGE THE AUC? Version 2's models (its page 9), refitted exactly as there (logistic, 5-fold x 10
   inside each mouse; and trained on the other four mice), for three targets: IEDs + BTs against DSs (version 2),
   IEDs against DSs (BTs set aside), BTs against DSs (IEDs set aside).
3  ONE QUADRANT AT A TIME: "both big" (both sinks above the mouse's median DS) and "both small" (both at or below).
   Targets: IEDs against DSs; IEDs + BTs against DSs.
   a A short list, named before looking: the two sinks, the state index and its four measures, the dentate's firing
     in the last second, the time since the last event, theta/delta over the 10 s before. Each scored as it is.
     Within-mouse AUC for every mouse with >= 5 of the target events in the quadrant (their mean is the headline);
     pooled AUC over all five mice (measures as within-mouse robust z). P: labels shuffled within each mouse.
   b Fitted models, trained on the other four mice and tested on the fifth (inside a quadrant there are too few IEDs
     per mouse to fit within one): the sinks (both, with their interaction), the dentate's activity (S1-S4 and the
     last second's firing), and the whole short list. AUC of the held-out predictions, pooled and per mouse;
     bootstrap CI (events resampled within mouse and outcome).
   c A screen of every pre-event measure (each window ends at least 30 ms before the peak), ranked by the mean
     within-mouse AUC.
4  TWO TYPES? For each short-list measure (the sinks aside, since they define the quadrants): does it separate IEDs
   from DSs differently when both sinks are small than when both are big? Logistic on the two quadrants together, a
   constant per mouse: measure x quadrant.
"""
import json
import os
import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import rankdata
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
rng = np.random.default_rng(1222)
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
V2 = json.load(open(os.path.join(DATA, "ki_v2.json")))
FPR = np.linspace(0, 1, 201)
OUT, CURVES = {}, {}
QN = ["both_small", "upper_only", "lower_only", "both_big"]
TGT = {"ied_bt": ("IED", "BT"), "ied": ("IED",), "bt": ("BT",)}
MIN_POS = 5

# ------------------------------------------------------------------ the dentate's units, window by window (as v2)
TR = {lab: np.load(os.path.join(TRD, "%s_traces.npz" % lab)) for lab in CTL + IEDP}
T = TR["m13"]["t"]
pos = E.groupby("lab").cumcount().to_numpy()
WINS = [(-3.0, -2.0), (-2.0, -1.0), (-1.0, -0.5), (-0.5, -0.2), (-0.2, -0.04), (-1.0, -0.04)]
UKEY = ["u_3_2", "u_2_1", "u_1_05", "u_05_02", "u_02_004", "fire1s"]
for lab in CTL + IEDP:
    idx = np.flatnonzero(E.lab.to_numpy() == lab)
    tr = TR[lab]["cells_dg"].astype(float)[pos[idx]]
    for j, (a, b) in enumerate(WINS):
        m = (T >= a - 1e-9) & (T + 0.0125 <= b + 1e-9)
        E.loc[idx, UKEY[j]] = np.log2((np.nanmean(tr[:, m], axis=1) + 0.1) / 1.1)

I = E[E.grp == "ied"].copy().reset_index(drop=True)
med = I[I.kind == "DS"].groupby("lab")[["up_in", "lo_in"]].median()
I["lu"] = np.log2(I.up_in.clip(lower=0.5) / I.lab.map(med.up_in))
I["ll"] = np.log2(I.lo_in.clip(lower=0.5) / I.lab.map(med.lo_in))
I["quad"] = np.select([(I.lu > 0) & (I.ll > 0), (I.lu > 0) & (I.ll <= 0), (I.lu <= 0) & (I.ll > 0)],
                      ["both_big", "upper_only", "lower_only"], "both_small")

# =========================================================================== 1. counts
cnt = {}
for q in QN:
    s = I[I.quad == q]
    cnt[q] = {"pooled": {k: int((s.kind == k).sum()) for k in ("IED", "BT", "DS")},
              "per_mouse": {l: {k: int(((s.lab == l) & (s.kind == k)).sum()) for k in ("IED", "BT", "DS")}
                            for l in IEDP}}
    cnt[q]["pooled"]["all"] = int(len(s))
    # share of the quadrant's events that are IEDs / BTs, mean of the mice
    for k in ("IED", "BT"):
        cnt[q]["share_%s_mice" % k] = {l: float(((s.lab == l) & (s.kind == k)).sum() / max(1, (s.lab == l).sum()))
                                       for l in IEDP}
        cnt[q]["share_%s_mean" % k] = float(np.mean(list(cnt[q]["share_%s_mice" % k].values())))
tot = {k: int((I.kind == k).sum()) for k in ("IED", "BT", "DS")}
for q in QN:
    for k in ("IED", "BT"):
        cnt[q]["of_all_%s" % k] = cnt[q]["pooled"][k] / tot[k]
        cnt[q]["of_all_%s_mice" % k] = {l: cnt[q]["per_mouse"][l][k] / max(1, int(((I.lab == l) & (I.kind == k)).sum()))
                                        for l in IEDP}
OUT["counts"] = {"quadrants": cnt, "totals": tot,
                 "per_mouse_totals": {l: {k: int(((I.lab == l) & (I.kind == k)).sum()) for k in ("IED", "BT", "DS")}
                                      for l in IEDP}}
rc = pd.read_pickle(os.path.join(DATA, "rc_events.pkl"))
rc = rc[rc.wf == "halo"]
OUT["rootcanal"] = {l: {k: int(((rc.lab == l) & (rc.kind == k)).sum()) for k in ("IED", "BT", "DS", "far")}
                    for l in CTL + IEDP}
wt_rc = {k: sum(OUT["rootcanal"][l][k] for l in CTL) for k in ("IED", "BT", "DS")}
OUT["wt_rootcanal"] = wt_rc
print("IEDs by quadrant:", {q: cnt[q]["pooled"]["IED"] for q in QN}, "BTs:", {q: cnt[q]["pooled"]["BT"] for q in QN})
print("WT Root Canal:", wt_rc)


# =========================================================================== helpers
def fast_auc(y, s):
    r = rankdata(s)
    n1 = int(y.sum())
    n0 = len(y) - n1
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def rz(v):
    v = v.astype(float)
    md = np.nanmedian(v)
    mad = 1.4826 * np.nanmedian(np.abs(v - md))
    if not mad > 0:
        mad = np.nanstd(v) or 1.0
    return ((v - md) / mad).clip(-5, 5)


def subset(df, tgt):
    keep = df.kind.isin(("DS",) + TGT[tgt])
    s = df[keep]
    return s, s.kind.isin(TGT[tgt]).astype(int).to_numpy()


# =========================================================================== 2. does lumping change the AUC?
zf = lambda v: (np.log2(v.clip(lower=0.5)) - np.log2(v.clip(lower=0.5)).mean()) / np.log2(v.clip(lower=0.5)).std()  # noqa: E731
I["in_up_z"] = I.groupby("lab").up_in.transform(zf)
I["in_lo_z"] = I.groupby("lab").lo_in.transform(zf)
I["in_x"] = I.in_up_z * I.in_lo_z
I["both_min"] = np.minimum(I.lu, I.ll)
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
KEEP_CURVES = ("current (both sinks, with interaction)", "current + state", "current (with interaction) + state",
               "state, four measures fitted")
lump = {}
for t in TGT:
    lump[t] = {"fitted": {}, "unfitted": {}, "n_pos": {}}
    for l in IEDP:
        s, y = subset(I[I.lab == l], t)
        lump[t]["n_pos"][l] = int(y.sum())
    for nm, cols in MODELS.items():
        w, lomo, curves = {}, {}, []
        for l in IEDP:
            q, y = subset(I[I.lab == l], t)
            Xm = q[cols].fillna(0).to_numpy()
            a, cv = [], []
            for r in range(10):
                pr = np.zeros(len(y))
                for tr_, te_ in StratifiedKFold(5, shuffle=True, random_state=r).split(Xm, y):
                    pr[te_] = LogisticRegression(C=1.0, class_weight="balanced").fit(Xm[tr_], y[tr_]).predict_proba(
                        Xm[te_])[:, 1]
                a.append(roc_auc_score(y, pr))
                f_, t_, _ = roc_curve(y, pr)
                cv.append(np.interp(FPR, f_, t_))
            w[l] = float(np.mean(a))
            curves.append(np.mean(cv, axis=0))
            trn, ytr = subset(I[I.lab != l], t)
            mdl = LogisticRegression(C=1.0, class_weight="balanced").fit(trn[cols].fillna(0), ytr)
            lomo[l] = float(roc_auc_score(y, mdl.predict_proba(q[cols].fillna(0))[:, 1]))
        lump[t]["fitted"][nm] = {"within": w, "lomo": lomo, "mean_within": float(np.mean(list(w.values()))),
                                 "mean_lomo": float(np.mean(list(lomo.values())))}
        if nm in KEEP_CURVES:
            CURVES["lump_%s_fit_%s" % (t, nm)] = np.array(curves)
        if t == "ied_bt":
            for l in IEDP:
                assert abs(w[l] - V2["fitted_auc"][nm]["within"][l]) < 1e-9, (nm, l)
    for nm, col in (("upper sink", "lu"), ("lower sink", "ll"), ("state index", "state")):
        au, cur = {}, []
        for l in IEDP:
            q, y = subset(I[I.lab == l], t)
            v = q[col].fillna(q[col].median()).to_numpy()
            au[l] = float(roc_auc_score(y, v))
            f_, t_, _ = roc_curve(y, v)
            cur.append(np.interp(FPR, f_, t_))
        lump[t]["unfitted"][nm] = {"within": au, "mean_within": float(np.mean(list(au.values())))}
        CURVES["lump_%s_un_%s" % (t, nm)] = np.array(cur)
    print("target %-6s" % t, " | ".join("%s %.3f" % (nm[:28], v["mean_within"]) for nm, v in lump[t]["fitted"].items()
                                         if nm in KEEP_CURVES),
          "| upper sink %.3f state idx %.3f" % (lump[t]["unfitted"]["upper sink"]["mean_within"],
                                                 lump[t]["unfitted"]["state index"]["mean_within"]))
# mouse by mouse: is IEDs-alone better than IEDs + BTs?
lump["ied_vs_ied_bt"] = {nm: int(sum(lump["ied"]["fitted"][nm]["within"][l] > lump["ied_bt"]["fitted"][nm]["within"][l]
                                     for l in IEDP)) for nm in MODELS}
OUT["lumping"] = lump

# =========================================================================== 3. one quadrant at a time
SHORT = [("lu", "upper sink (size)"), ("ll", "lower sink (size)"), ("state", "state index (the four, unfitted)"),
         ("S1", "interneurons, 2 s before"), ("S2", "dentate bursts, 2 s before"),
         ("S3", "upper-blade 100–220 Hz, 130–30 ms before"), ("S4", "dentate firing, 2 s before"),
         ("fire1s", "dentate firing, last second"), ("since_any", "time since the last event"),
         ("ctx10_theta_delta", "theta/delta, 10 s before")]
SITES = {"up": "upper blade", "lo": "lower blade", "mid": "between the blades", "top": "toward CA1"}
BW = {"delta": "delta 1–4 Hz", "theta": "theta 5–10 Hz", "beta": "beta 12–30 Hz",
      "lgam": "gamma 30–60 Hz", "hgam": "gamma 60–100 Hz", "hfa1": "100–220 Hz", "hfa2": "250–475 Hz",
      "theta_delta": "theta/delta", "linelen": "line length", "mobility": "Hjorth mobility",
      "complexity": "Hjorth complexity"}
LABEL = {}
for s_, sw in SITES.items():
    for b_, bw in BW.items():
        if s_ in ("up", "lo") and b_ in ("hfa1", "hfa2"):
            continue                                      # the fast family below has these, in three windows
        LABEL["%s_%s" % (s_, b_)] = "%s, %s, 2 s" % (sw, bw)
LABEL.update({"mid_aperiodic": "1/f exponent between the blades, 2 s",
              "blade_corr": "upper–lower blade correlation, 2 s",
              "blade_theta_coh": "upper–lower theta coherence, 2 s",
              "blade_gamma_coh": "upper–lower gamma coherence, 2 s"})
for w_, ww in (("10", "10 s"), ("60", "60 s")):
    for b_, bw in (("theta", "theta power"), ("delta", "delta power"), ("theta_delta", "theta/delta")):
        LABEL["ctx%s_%s" % (w_, b_)] = "%s, %s before" % (bw, ww)
for s_ in ("up", "lo"):
    for b_ in ("hfa1", "hfa2"):
        for w_, ww in (("2s", "2 s"), ("500", "500 ms"), ("100", "100 ms")):
            LABEL["%s_%s_%s" % (s_, b_, w_)] = "%s %s, %s before" % (SITES[s_], BW[b_], ww)
        LABEL["fine_%s_%s_60_30" % (s_, b_)] = "%s %s, 60–30 ms before" % (SITES[s_], BW[b_])
for s_ in ("up", "lo", "mid"):
    sw = {"up": "upper sink row", "lo": "lower sink row", "mid": "between-blade row"}[s_]
    LABEL["csd_%s_200" % s_] = "%s CSD, 200 ms before (vs 2–1 s)" % sw
    LABEL["csd_%s_50" % s_] = "%s CSD, 50 ms before (vs 2–1 s)" % sw
    LABEL["csd_%s_sd2s" % s_] = "%s CSD variability, 2 s" % sw
for g_, gw in (("up", "upper-blade units"), ("lo", "lower-blade units"), ("dg", "all dentate units")):
    for w_, ww in (("2s", "rate, 2 s"), ("500", "rate, 500 ms"), ("100", "rate, 100 ms"), ("20", "rate, 20 ms"),
                   ("burst", "bursts, 2 s"), ("sync", "synchrony, 2 s")):
        LABEL["cells_%s_%s" % (g_, w_)] = "%s, %s" % (gw, ww)
LABEL.update({"since_any": "time since the last event", "since_ds": "time since the last DS",
              "since_ied_bt": "time since the last IED or BT", "n_5s": "events in the 5 s before",
              "n_30s": "events in the 30 s before", "prev_ied_bt": "the previous event was an IED or BT",
              "t_frac": "time into the session",
              "int_2s": "interneurons (units ≥ 8 Hz), rate, 2 s", "int_500": "interneurons, rate, 500 ms",
              "int_100": "interneurons, rate, 100 ms", "pyr_2s": "slower dentate units (< 8 Hz), rate, 2 s",
              "pyr_500": "slower dentate units, rate, 500 ms", "pyr_100": "slower dentate units, rate, 100 ms",
              "dc_500": "slow voltage shift between the blades, last 500 ms",
              "theta_cos": "theta phase at the event (cosine)", "theta_sin": "theta phase at the event (sine)",
              "u_3_2": "all dentate units, 3–2 s", "u_2_1": "all dentate units, 2–1 s",
              "u_1_05": "all dentate units, 1–0.5 s", "u_05_02": "all dentate units, 0.5–0.2 s",
              "u_02_004": "all dentate units, 200–40 ms", "fire1s": "all dentate units, the last second"})
SCREEN = [k for k in LABEL if k in I.columns]
assert len(SCREEN) == len(LABEL), set(LABEL) - set(I.columns)
for k, w in SHORT:
    LABEL.setdefault(k, w)
ZC = sorted(set(SCREEN) | {k for k, _w in SHORT} - {"lu", "ll"})
Z = pd.DataFrame(index=I.index)
for c in ZC:
    Z[c] = I.groupby("lab")[c].transform(rz)
    Z[c] = Z[c].fillna(0.0)
Z["lu"], Z["ll"] = I.lu, I.ll
Z["lu_x_ll"] = I.lu * I.ll
MQ = {"sinks": ["lu", "ll", "lu_x_ll"], "dentate": ["S1", "S2", "S3", "S4", "fire1s"],
      "short": ["lu", "ll", "lu_x_ll", "S1", "S2", "S3", "S4", "fire1s", "since_any", "ctx10_theta_delta"]}
UNF = {"upper_sink": "lu", "state_index": "state", "fast": "S3"}


def perm_groups(labs, y, n_perm):
    gs = []
    for l in IEDP:
        idx = np.flatnonzero(labs == l)
        n1 = int(y[idx].sum())
        if len(idx) == 0:
            continue
        picks = np.argsort(rng.random((n_perm, len(idx))), axis=1)[:, :n1] if 0 < n1 < len(idx) else None
        gs.append((l, idx, n1, picks))
    return gs


def score(x, y, gs, n_perm):
    """Within-mouse AUC (mice with >= MIN_POS of each), their mean; the pooled AUC; labels shuffled within mouse."""
    N1 = int(y.sum())
    N0 = len(y) - N1
    R = rankdata(x)
    pooled = float((R[y == 1].sum() - N1 * (N1 + 1) / 2) / (N1 * N0))
    null_pool = np.zeros(n_perm)
    null_mean = np.zeros(n_perm)
    per, k = {}, 0
    for l, idx, n1, picks in gs:
        n0 = len(idx) - n1
        if picks is None:
            null_pool += R[idx].sum() if n1 == len(idx) else 0.0
            continue
        null_pool += R[idx][picks].sum(axis=1)
        if n1 >= MIN_POS and n0 >= MIN_POS:
            r = rankdata(x[idx])
            per[l] = float((r[y[idx] == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))
            null_mean += (r[picks].sum(axis=1) - n1 * (n1 + 1) / 2) / (n1 * n0)
            k += 1
    null_pool = (null_pool - N1 * (N1 + 1) / 2) / (N1 * N0)
    out = {"pooled": pooled, "p_pooled": float((1 + np.sum(np.abs(null_pool - 0.5) >= abs(pooled - 0.5))) / (n_perm + 1)),
           "per_mouse": per}
    if k:
        mm = float(np.mean(list(per.values())))
        null_mean /= k
        out.update({"mean_mice": mm, "n_mice": k, "mice_up": int(sum(v > 0.5 for v in per.values())),
                    "p_mice": float((1 + np.sum(np.abs(null_mean - 0.5) >= abs(mm - 0.5))) / (n_perm + 1))})
    return out


def boot_idx(labs, y, n_boot):
    """Resample events within mouse and outcome."""
    cells = [np.flatnonzero((labs == l) & (y == v)) for l in IEDP for v in (0, 1)]
    cells = [c for c in cells if len(c)]
    for _ in range(n_boot):
        yield np.concatenate([c[rng.integers(0, len(c), len(c))] for c in cells])


QUADS = {}
for qd in ("both_big", "both_small"):
    QUADS[qd] = {}
    for t in ("ied", "ied_bt"):
        s, y = subset(I[I.quad == qd], t)
        labs = s.lab.to_numpy()
        zs = Z.loc[s.index]
        res = {"n_pos": {l: int(y[labs == l].sum()) for l in IEDP}, "n_neg": {l: int((y[labs == l] == 0).sum()) for l in IEDP}}
        res["eligible"] = [l for l in IEDP if res["n_pos"][l] >= MIN_POS]
        gs = perm_groups(labs, y, 5000)
        res["short"] = {k: score(zs[k].to_numpy(float), y, gs, 5000) for k, _w in SHORT}
        gs2 = perm_groups(labs, y, 2000)
        res["screen"] = {k: score(zs[k].to_numpy(float), y, gs2, 2000) for k in SCREEN}
        # fitted, trained on the other four mice
        preds = {}
        for nm, cols in MQ.items():
            pr = np.full(len(y), np.nan)
            for l in IEDP:
                te = labs == l
                trm = ~te
                if te.sum() == 0 or y[trm].sum() < 2:
                    continue
                mdl = LogisticRegression(C=1.0, class_weight="balanced").fit(zs[cols].to_numpy()[trm], y[trm])
                pr[te] = mdl.predict_proba(zs[cols].to_numpy()[te])[:, 1]
            preds[nm] = pr
        for nm, col in UNF.items():
            preds[nm] = zs[col].to_numpy(float)
        fit = {}
        for nm, pr in preds.items():
            ok = np.isfinite(pr)
            f_, t_, _ = roc_curve(y[ok], pr[ok])
            CURVES["q_%s_%s_%s" % (qd, t, nm)] = np.interp(FPR, f_, t_)
            per = {l: fast_auc(y[ok & (labs == l)], pr[ok & (labs == l)]) for l in IEDP
                   if res["n_pos"][l] >= MIN_POS and res["n_neg"][l] >= MIN_POS}
            fit[nm] = {"pooled": fast_auc(y[ok], pr[ok]), "per_mouse": per,
                       "mean_mice": float(np.mean(list(per.values()))) if per else float("nan")}
        # bootstrap: CI of each pooled AUC and of the differences that matter
        bs = {nm: [] for nm in preds}
        for bi in boot_idx(labs, y, 2000):
            for nm, pr in preds.items():
                bs[nm].append(fast_auc(y[bi], pr[bi]))
        for nm in preds:
            b = np.array(bs[nm])
            fit[nm]["ci"] = [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]
        cmp_ = {}
        for a_, b_ in (("short", "sinks"), ("dentate", "sinks"), ("short", "dentate"), ("state_index", "upper_sink"),
                       ("short", "state_index")):
            d = np.array(bs[a_]) - np.array(bs[b_])
            cmp_["%s_minus_%s" % (a_, b_)] = {"diff": fit[a_]["pooled"] - fit[b_]["pooled"],
                                              "ci": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))],
                                              "p": float(min(1.0, 2 * min(np.mean(d <= 0), np.mean(d >= 0))))}
        # pooled AUC bootstrap CI for the short-list measures (for the side-by-side)
        sb = {k: [] for k, _w in SHORT}
        X_ = {k: zs[k].to_numpy(float) for k, _w in SHORT}
        for bi in boot_idx(labs, y, 1000):
            for k in sb:
                sb[k].append(fast_auc(y[bi], X_[k][bi]))
        for k in sb:
            res["short"][k]["ci_pooled"] = [float(np.percentile(sb[k], 2.5)), float(np.percentile(sb[k], 97.5))]
        res["fitted"] = fit
        res["compare"] = cmp_
        QUADS[qd][t] = res
        print("%-10s %-6s pos %s | sinks %.3f dentate %.3f short %.3f state idx %.3f upper %.3f fast %.3f" % (
            qd, t, res["n_pos"], fit["sinks"]["pooled"], fit["dentate"]["pooled"], fit["short"]["pooled"],
            fit["state_index"]["pooled"], fit["upper_sink"]["pooled"], fit["fast"]["pooled"]))
        for k, w in SHORT:
            r_ = res["short"][k]
            print("    %-42s pooled %.3f P %.4f | mice %s" % (
                w, r_["pooled"], r_["p_pooled"],
                ("%.3f %d/%d P %.4f" % (r_["mean_mice"], r_["mice_up"], r_["n_mice"], r_["p_mice"])) if "mean_mice" in r_ else "-"))
        top = sorted(SCREEN, key=lambda k: -abs(res["screen"][k].get("mean_mice", res["screen"][k]["pooled"]) - 0.5))[:12]
        for k in top:
            r_ = res["screen"][k]
            print("      screen %-55s mice %.3f (%s) P %.4f | pooled %.3f P %.4f" % (
                LABEL[k], r_.get("mean_mice", np.nan), "%d/%d" % (r_.get("mice_up", 0), r_.get("n_mice", 0)),
                r_.get("p_mice", np.nan), r_["pooled"], r_["p_pooled"]))
OUT["quadrants"] = QUADS
OUT["labels"] = LABEL
OUT["short"] = SHORT
OUT["screen_keys"] = SCREEN

# =========================================================================== 4. two types?
TT = {}
two = I[I.quad.isin(["both_big", "both_small"])]
for t in ("ied", "ied_bt"):
    s, y = subset(two, t)
    small = (s.quad == "both_small").astype(float).to_numpy()
    D = pd.get_dummies(s.lab, drop_first=True).astype(float).to_numpy()
    TT[t] = {}
    for k, w in SHORT:
        if k in ("lu", "ll"):
            continue
        f = Z.loc[s.index, k].to_numpy(float)
        X = np.column_stack([np.ones(len(y)), D, small, f, f * small])
        try:
            m = sm.Logit(y, X).fit(disp=0)
            b, p = m.params, m.pvalues
            TT[t][k] = {"or_big": float(np.exp(b[-2])), "or_small": float(np.exp(b[-2] + b[-1])),
                        "p_big": float(p[-2]), "p_interaction": float(p[-1])}
            # the odds ratio in the small quadrant on its own, with its own P
            ms = s.quad.to_numpy() == "both_small"
            Xs = np.column_stack([np.ones(ms.sum()), pd.get_dummies(s.lab[ms], drop_first=True).astype(float).to_numpy(),
                                  f[ms]])
            m2 = sm.Logit(y[ms], Xs).fit(disp=0)
            TT[t][k]["p_small"] = float(m2.pvalues[-1])
        except Exception as e:                                # noqa: BLE001
            TT[t][k] = {"error": str(e)}
        print("two types %-6s %-42s OR big %.2f (P %.3g) small %.2f (P %.3g) interaction P %.3g" % (
            t, w, TT[t][k].get("or_big", np.nan), TT[t][k].get("p_big", np.nan), TT[t][k].get("or_small", np.nan),
            TT[t][k].get("p_small", np.nan), TT[t][k].get("p_interaction", np.nan)))
OUT["two_types"] = TT
json.dump(OUT, open(os.path.join(DATA, "ki_v3.json"), "w"), indent=1)
np.savez_compressed(os.path.join(TRD, "v3_curves.npz"), fpr=FPR, **{k: np.asarray(v) for k, v in CURVES.items()})
print("written")
