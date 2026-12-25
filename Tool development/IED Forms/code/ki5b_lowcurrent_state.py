"""THE LOW-CURRENT DISCHARGES, part 2: does the state matter more when the current is small, and does a recent event
prime the dentate? -> IED Forms/data/ki_low2.json

Per IED+ mouse, inside its low-current events (below its DS2 median) and inside its high-current events:
  - AUC of the state index (discharge vs DS2)
  - share of discharges in the quiet / middle / active thirds of the state (thirds within mouse)
  - share of discharges when another event came < 1 s before vs later
And in WT: the same thirds for their low-current DS2s (no discharges, by definition) and their fast power.
"""
import json
import os
import warnings

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
rng = np.random.default_rng(43)
I = pd.read_csv(os.path.join(DATA, "ki_low.csv"))
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
I["st_t"] = I.groupby("lab").state.transform(lambda v: pd.qcut(v.rank(method="first"), 3, labels=False))
I["recent"] = 10 ** I.since_any < 1.0
out = {"per_mouse": {}}
for lab in IEDP:
    q = I[I.lab == lab]
    d = {}
    for nm, s in (("low", q[q.low]), ("high", q[~q.low])):
        d[nm] = {"auc_state": float(roc_auc_score(s.dis, s.state)) if s.dis.nunique() == 2 else np.nan,
                 "p_by_state": [float(s[s.st_t == t].dis.mean()) for t in range(3)],
                 "n_by_state": [int((s.st_t == t).sum()) for t in range(3)],
                 "p_recent": float(s[s.recent].dis.mean()) if s.recent.any() else np.nan,
                 "p_later": float(s[~s.recent].dis.mean()),
                 "n_recent": int(s.recent.sum()), "n_dis": int(s.dis.sum())}
    out["per_mouse"][lab] = d
    print("%-4s LOW: AUC state %.2f  P by state %s  recent %.2f vs later %.2f (n recent %d) | HIGH: AUC %.2f  P %s  "
          "recent %.2f vs %.2f" % (lab, d["low"]["auc_state"], " ".join("%.2f" % x for x in d["low"]["p_by_state"]),
                                    d["low"]["p_recent"], d["low"]["p_later"], d["low"]["n_recent"],
                                    d["high"]["auc_state"], " ".join("%.2f" % x for x in d["high"]["p_by_state"]),
                                    d["high"]["p_recent"], d["high"]["p_later"]))
for nm in ("low", "high"):
    P = np.array([out["per_mouse"][l][nm]["p_by_state"] for l in IEDP])
    out[nm + "_p_by_state_mean"] = P.mean(axis=0).tolist()
    out[nm + "_ratio_active_quiet"] = float(P.mean(axis=0)[2] / max(P.mean(axis=0)[0], 1e-9))
    out[nm + "_mice_rising"] = int(sum(P[:, 2] > P[:, 0]))
    out[nm + "_auc_median"] = float(np.median([out["per_mouse"][l][nm]["auc_state"] for l in IEDP]))
    out[nm + "_auc_above"] = int(sum(out["per_mouse"][l][nm]["auc_state"] > 0.5 for l in IEDP))
    rec = [(out["per_mouse"][l][nm]["p_recent"], out["per_mouse"][l][nm]["p_later"]) for l in IEDP]
    out[nm + "_recent_mice_higher"] = int(sum(a > b for a, b in rec if np.isfinite(a)))
    print("%s current: P(discharge) by state third (mouse mean) %s, active/quiet x%.1f, rising in %d/5; state AUC median "
          "%.2f (%d/5 > 0.5); recent > later in %d/5" % (nm, np.round(P.mean(axis=0), 3), out[nm + "_ratio_active_quiet"],
                                                          out[nm + "_mice_rising"], out[nm + "_auc_median"],
                                                          out[nm + "_auc_above"], out[nm + "_recent_mice_higher"]))
# within-mouse permutation for the low-current state effect: AUC of the state index, mean over mice
lows = [I[(I.lab == l) & I.low] for l in IEDP]
obs = np.mean([roc_auc_score(s.dis, s.state) for s in lows])
null = np.array([np.mean([roc_auc_score(s.dis, rng.permutation(s.state.to_numpy())) for s in lows])
                 for _ in range(5000)])
out["low_auc_mean"] = float(obs)
out["low_auc_perm_p"] = float((1 + np.sum(np.abs(null - 0.5) >= abs(obs - 0.5))) / 5001)
print("low current, state index AUC mean over mice %.3f, within-mouse permutation P %.4f" % (obs, out["low_auc_perm_p"]))
# WT: low-current DS2s by state third, their fast power
W = E[E.grp == "ctl"].copy()
medw = W.groupby("lab").input.median()
W = W[W.input < W.lab.map(medw)]
W["st_t"] = W.groupby("lab").state.transform(lambda v: pd.qcut(v.rank(method="first"), 3, labels=False))
out["wt_low_hf_by_state"] = [float(np.median([W[(W.lab == l) & (W.st_t == t)].up_hf.median() for l in CTL]))
                             for t in range(3)]
Ii = I[I.low]
out["ied_low_hf_by_state"] = [float(np.median([Ii[(Ii.lab == l) & (Ii.st_t == t)].up_hf.median() for l in IEDP]))
                              for t in range(3)]
print("low-current fast power by state third: WT %s | IED+ %s" % (np.round(out["wt_low_hf_by_state"], 2),
                                                                  np.round(out["ied_low_hf_by_state"], 2)))
json.dump(out, open(os.path.join(DATA, "ki_low2.json"), "w"), indent=1)
