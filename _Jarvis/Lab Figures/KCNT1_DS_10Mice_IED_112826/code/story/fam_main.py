"""Family-level look at the main battery: per measure name (its variants pooled), the mean gene-dose rank correlation against
every relabeling of the nine mice (exact). Also WT-vs-mutant and Het-vs-Hom standardized differences.
python fam_main.py <folder with timing/waveform/laminar/structure.pkl>"""
import ast
import collections
import itertools
import os
import pickle
import sys

import numpy as np
from scipy import stats as st

LABS = ["m1619", "m526", "m1609", "m576", "m1606", "m530", "m1603", "m306", "m1604"]
GENO = {"m1619": 0, "m526": 0, "m1609": 1, "m576": 1, "m1606": 1, "m530": 1, "m1603": 2, "m306": 2, "m1604": 2}
dose = np.array([GENO[l] for l in LABS], float)
perms = []
for wt in itertools.combinations(range(9), 2):
    rest = [i for i in range(9) if i not in wt]
    for het in itertools.combinations(rest, 4):
        g = np.full(9, 2.0)
        g[list(wt)] = 0
        g[list(het)] = 1
        perms.append(g)
perms = np.array(perms)
rows = []
for fam in ("timing", "waveform", "laminar", "structure"):
    p = os.path.join(sys.argv[1], fam + ".pkl")
    if not os.path.isfile(p):
        continue
    d = pickle.load(open(p, "rb"))
    for k, m in d["measures"].items():
        v = m["values"]
        if isinstance(v, str):
            v = ast.literal_eval(v.replace("nan", "None"))
        x = np.array([np.nan if v.get(l) is None else float(v.get(l)) for l in LABS])
        if np.isfinite(x).sum() < 8 or np.nanstd(x) == 0:
            continue
        rows.append((fam, m["name"], m["event_set"], m.get("variant"), x, m.get("desc", "")))


def rho_all(X, G):
    out = np.zeros((X.shape[0], G.shape[0]))
    for i, x in enumerate(X):
        ok = np.isfinite(x)
        rx = st.rankdata(x[ok])
        rx = (rx - rx.mean()) / rx.std()
        rg = np.apply_along_axis(st.rankdata, 1, G[:, ok])
        rg = (rg - rg.mean(1, keepdims=True)) / rg.std(1, keepdims=True)
        out[i] = (rg @ rx) / ok.sum()
    return out


X = np.array([r[4] for r in rows])
real = rho_all(X, dose[None, :])[:, 0]
null = rho_all(X, perms)
fams = collections.defaultdict(list)
for i, r in enumerate(rows):
    fams[(r[0], r[1])].append(i)
res = []
for fk, idx in fams.items():
    obs = real[idx].mean()
    nul = null[idx].mean(0)
    p = 2 * min((nul <= obs).mean(), (nul >= obs).mean())
    res.append((min(p, 1.0), fk, len(idx), obs, rows[idx[0]][5][:110]))
res.sort()
print("measures", len(rows), "families", len(res))
for p, fk, n, obs, desc in res[:35]:
    print("P %.4f %-11s %-34s n %3d rho %+.2f | %s" % (p, fk[0], fk[1], n, obs, desc))
