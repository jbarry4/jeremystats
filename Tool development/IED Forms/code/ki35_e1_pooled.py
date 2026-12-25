"""E1 POOLED P VALUES FOR THE DRESSED TIME COURSE (12-23): the test as the curves are drawn.

  python ki35_e1_pooled.py -> data/ki_e1_pooled.json

The time-course curves pool every event of a group (all mice together): per 25 ms bin, the mean of
count / expected over the group's events, then log2. Here each event gets one E1 value, its mean count / expected over
the 500-300 ms bins, and two groups are compared the same way the curves show them:
  statistic = log2(mean of group A) - log2(mean of group B), events pooled across mice;
  P = event labels shuffled across the pooled events (20,000), two-sided; plus Mann-Whitney on the per-event values.
"""
import json
import os

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
T = np.load(os.path.join(TRD, "m13_traces.npz"))["t"]
E1 = (T >= -0.5 - 1e-9) & (T < -0.3 - 1e-9)
RNG = np.random.default_rng(23)
NPERM = 20000

V = {p: {"tg": [], "ds": [], "wt": []} for p in ("all", "up", "lo")}
for lab in IEDP + CTL:
    z = np.load(os.path.join(TRD, "%s_mua.npz" % lab))
    q = E[E.lab == lab].reset_index(drop=True)
    rr, mid = z["rows"], int(z["mid"])
    cr = np.nan_to_num(z["cross"])
    for part, s in (("all", np.ones(len(rr), bool)), ("up", rr < mid), ("lo", rr >= mid)):
        ratio = cr[:, s].sum(axis=1) / float(z["rate"][s].sum() * 0.025)
        e1 = ratio[:, E1].mean(axis=1)
        if lab in CTL:
            V[part]["wt"].append(e1)
        else:
            V[part]["ds"].append(e1[(q.kind == "DS").to_numpy()])
            V[part]["tg"].append(e1[q.kind.isin(["IED", "BT"]).to_numpy()])


def pooled(a, b):
    obs = np.log2(a.mean()) - np.log2(b.mean())
    x = np.concatenate([a, b])
    na = len(a)
    null = np.empty(NPERM)
    for i in range(NPERM):
        RNG.shuffle(x)
        null[i] = np.log2(x[:na].mean()) - np.log2(x[na:].mean())
    p = (1 + np.sum(np.abs(null) >= abs(obs))) / (NPERM + 1)
    return {"diff_log2": float(obs), "ratio": float(2 ** obs), "p_perm": float(p),
            "p_mw": float(mannwhitneyu(a, b, alternative="two-sided").pvalue),
            "mean_a_log2": float(np.log2(a.mean())), "mean_b_log2": float(np.log2(b.mean())),
            "n_a": int(len(a)), "n_b": int(len(b))}


OUT = {}
for part in ("all", "up", "lo"):
    g = {k: np.concatenate(v) for k, v in V[part].items()}
    OUT[part] = {"tg_vs_ds": pooled(g["tg"], g["ds"]), "tg_vs_wt": pooled(g["tg"], g["wt"]),
                 "ds_vs_wt": pooled(g["ds"], g["wt"])}
    for k, r in OUT[part].items():
        print("%-3s %-9s x%.2f  P perm %.5f  MW %.5f  (n %d vs %d)" % (part, k, r["ratio"], r["p_perm"], r["p_mw"],
                                                                     r["n_a"], r["n_b"]))
json.dump(OUT, open(os.path.join(DATA, "ki_e1_pooled.json"), "w"), indent=1)
