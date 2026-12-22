"""CA1, clean: sweep the cutoff (12-18). For each z cut, brief sinks only, steps set aside: per-mouse counts,
per-mouse AUC of the upper DS2 sink, Stouffer over mice, and mouse fixed-effects OR. Reads the z4 events csv."""
import os

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats as st

E0 = pd.read_csv(r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\CA1_Clean_z4_121826"
                 r"\CA1_clean_events.csv")
LABS = ["m13", "m28", "m5", "m34", "m3"]
rows = []
for z in np.arange(3.0, 8.01, 0.5):
    E = E0.copy()
    E["over"] = E.ca1_z >= z
    E["step"] = E.over & ~(E.persist < 0.5)
    E["y"] = (E.over & (E.persist < 0.5)).astype(int)
    S = E[~E.step].copy()
    S["w"] = S.groupby("lab").up_sink_rel.transform(lambda v: st.norm.ppf((v.rank() - 0.5) / v.notna().sum()))
    r = {"z": z, "steps": int(E.step.sum())}
    zs, aucs = [], []
    for lab in LABS:
        q = S[S.lab == lab]
        a, b = q[q.y == 1].up_sink_rel.dropna(), q[q.y == 0].up_sink_rel.dropna()
        r["n_" + lab] = len(a)
        if len(a) >= 3:
            u = st.mannwhitneyu(a, b, alternative="two-sided")
            auc = u.statistic / (len(a) * len(b))
            aucs.append(auc)
            zs.append(np.sign(auc - 0.5) * st.norm.isf(max(u.pvalue, 1e-300) / 2))
            r["auc_" + lab] = round(auc, 2)
    r["mice"] = len(aucs)
    r["auc_med"] = round(float(np.median(aucs)), 3)
    r["stouffer_z"] = round(sum(zs) / np.sqrt(len(zs)), 2)
    keep = S.groupby("lab").y.transform("sum") > 0
    f = smf.logit("y ~ w + C(lab)", data=S[keep]).fit(disp=0)
    r["fe_or"] = round(float(np.exp(f.params["w"])), 2)
    r["fe_z"] = round(float(f.params["w"] / f.bse["w"]), 2)
    rows.append(r)
R = pd.DataFrame(rows)
pd.set_option("display.width", 250)
print(R.to_string(index=False))
R.to_csv(os.path.join(os.path.dirname(E0.columns[0]) or ".", "ca1c_sweep.csv"), index=False)
