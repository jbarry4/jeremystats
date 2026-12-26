"""Is recruitment of quiet units more than the rate? (follow-up to IED_Firing_Units)

For each event and window, among the sparse dentate units (< 2 spikes/s over the session):
  N   = their total spike count in the window
  k   = how many of them fire at least once
Two ways to remove the rate:
  A. regression: inside each mouse, regress k's z score (recruit) on the sparse rate measure over that mouse's DSs;
     the residual is recruitment beyond rate.
  B. count-matched null: given N spikes shared among the sparse units in proportion to their session rates, the
     expected number of distinct units is sum_i 1 - (1 - w_i)^N. breadth = k - that. Positive = the spikes are
     spread over more units than their usual rates would give; negative = concentrated in fewer.
Also run on all dentate units (B only). Targets: IEDs + BTs and IEDs alone, against IED+ DSs.
Test: mean over mice of (target mean - DS mean), within-mouse label shuffle (20,000); mice up; pooled d.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import kscommon as K  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
META = json.load(open(os.path.join(DATA, "io_meta.json")))
WINS = {"mid": (-2.0, -0.8), "late": (-0.8, -0.3)}
rng = np.random.default_rng(19)
NPERM = 20000

E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
Q = E[(E.grp == "ied") & E.kind.isin(["IED", "BT", "DS"])].copy().reset_index(drop=True)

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
    print(lab, len(dg), len(sparse), flush=True)
    sets = {"sparse": sparse, "all": dg}
    q = Q[Q.lab == lab]
    for idx, tp in zip(q.index, q.t_pk.astype(float)):
        f = {"idx": idx}
        for wn, (a, b) in WINS.items():
            T_ = b - a
            cnt = {u: int(np.searchsorted(sp[u], tp + b) - np.searchsorted(sp[u], tp + a)) for u in dg}
            for sn, us in sets.items():
                r = np.array([rate[u] for u in us])
                c = np.array([cnt[u] for u in us])
                N, k = int(c.sum()), int((c > 0).sum())
                w = r / r.sum()
                f["%s_%s_N" % (sn, wn)] = N
                f["%s_%s_k" % (sn, wn)] = k
                f["%s_%s_rate" % (sn, wn)] = np.log2((N + 0.5) / (r.sum() * T_ + 0.5))
                f["%s_%s_breadth" % (sn, wn)] = k - np.sum(1 - (1 - w) ** N)
                if sn == "sparse":
                    pa = 1 - np.exp(-r * T_)
                    f["sparse_%s_recruit" % wn] = (k - pa.sum()) / np.sqrt(max((pa * (1 - pa)).sum(), 1e-6))
        rows.append(f)
F = pd.DataFrame(rows).set_index("idx")
Q = Q.join(F)

# A. recruitment beyond rate: residual from a within-mouse fit over the mouse's DSs
for wn in WINS:
    res = np.full(len(Q), np.nan)
    for lab in IEDP:
        m = (Q.lab == lab).values
        d = m & (Q.kind == "DS").values
        x, y = Q.loc[d, "sparse_%s_rate" % wn].values, Q.loc[d, "sparse_%s_recruit" % wn].values
        b1, b0 = np.polyfit(x, y, 1)
        res[m] = Q.loc[m, "sparse_%s_recruit" % wn].values - (b0 + b1 * Q.loc[m, "sparse_%s_rate" % wn].values)
    Q["sparse_%s_recruit_resid" % wn] = res
    Q["sparse_%s_rho" % wn] = np.nan


def test(col, tgt):
    s = Q[Q.kind.isin(tgt + ["DS"])]
    y = s.kind.isin(tgt).values
    v = s[col].values.astype(float)
    labs = s.lab.values
    groups = [(np.where(labs == lab)[0]) for lab in IEDP]

    def stat(yy):
        return np.mean([v[g][yy[g]].mean() - v[g][~yy[g]].mean() for g in groups])
    obs = stat(y)
    up = sum(v[g][y[g]].mean() > v[g][~y[g]].mean() for g in groups)
    per = {lab: float(v[g][y[g]].mean() - v[g][~y[g]].mean()) for lab, g in zip(IEDP, groups)}
    null = np.empty(NPERM)
    yy = y.copy()
    for i in range(NPERM):
        for g in groups:
            yy[g] = rng.permutation(y[g])
        null[i] = stat(yy)
    p = (1 + np.sum(np.abs(null) >= abs(obs))) / (NPERM + 1)
    sd = np.sqrt((v[y].var(ddof=1) + v[~y].var(ddof=1)) / 2)
    return {"diff": float(obs), "d": float((v[y].mean() - v[~y].mean()) / sd), "up": int(up), "P": float(p),
            "per_mouse": per}


# correlation recruit vs rate inside mice (how much of recruitment is rate)
CORR = {}
for wn in WINS:
    CORR[wn] = {lab: float(np.corrcoef(Q.loc[Q.lab == lab, "sparse_%s_rate" % wn],
                                        Q.loc[Q.lab == lab, "sparse_%s_recruit" % wn])[0, 1]) for lab in IEDP}

OUT = {"corr_recruit_rate": CORR, "tests": {}}
TG = {"IEDs + BTs": ["IED", "BT"], "IEDs alone": ["IED"]}
COLS = []
for wn in WINS:
    COLS += ["sparse_%s_rate" % wn, "sparse_%s_recruit" % wn, "sparse_%s_recruit_resid" % wn,
             "sparse_%s_breadth" % wn, "all_%s_breadth" % wn, "sparse_%s_N" % wn, "sparse_%s_k" % wn]
for tn, tg in TG.items():
    OUT["tests"][tn] = {}
    for c in COLS:
        r = test(c, tg)
        OUT["tests"][tn][c] = r
        print(tn, c, "diff %+.3f d %+.3f up %d/5 P %.4f" % (r["diff"], r["d"], r["up"], r["P"]), flush=True)
print("corr recruit~rate", json.dumps(CORR))
json.dump(OUT, open(os.path.join(DATA, "ki_recruit.json"), "w"), indent=1)
Q[["lab", "kind"] + COLS].to_csv(os.path.join(DATA, "ki_recruit_events.csv"))
print("done")
