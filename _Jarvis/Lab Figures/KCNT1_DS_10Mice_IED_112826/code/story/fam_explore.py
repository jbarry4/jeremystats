"""Family-level look at the before / after battery: for each family of measures (kind x band x window x variant), the mean
gene-dose rank correlation across its measures, against every relabeling of the nine mice that keeps the group sizes (exact).
Light: numpy on a few thousand per-mouse values.  python fam_explore.py <around.pkl>"""
import ast
import collections
import itertools
import pickle
import sys

import numpy as np
from scipy import stats as st

d = pickle.load(open(sys.argv[1], "rb"))
LABS = ["m1619", "m526", "m1609", "m576", "m1606", "m530", "m1603", "m306", "m1604"]
GENO = {"m1619": 0, "m526": 0, "m1609": 1, "m576": 1, "m1606": 1, "m530": 1, "m1603": 2, "m306": 2, "m1604": 2}
dose = np.array([GENO[l] for l in LABS], float)
# every relabeling keeping 2 WT / 4 Het / 3 Hom
perms = []
for wt in itertools.combinations(range(9), 2):
    rest = [i for i in range(9) if i not in wt]
    for het in itertools.combinations(rest, 4):
        g = np.full(9, 2.0)
        g[list(wt)] = 0
        g[list(het)] = 1
        perms.append(g)
perms = np.array(perms)                     # 1260 x 9
print("relabelings", len(perms))
rows = []
for k, m in d["measures"].items():
    v = m["values"]
    if isinstance(v, str):
        v = ast.literal_eval(v.replace("nan", "None"))
    x = np.array([np.nan if v.get(l) is None else float(v.get(l)) for l in LABS])
    if np.isfinite(x).sum() < 8 or np.nanstd(x) == 0:
        continue
    rows.append((k, m["name"], m["event_set"], m["variant"], x))
print("measures", len(rows))


def ranks_nan(x):
    r = np.full_like(x, np.nan)
    ok = np.isfinite(x)
    r[ok] = st.rankdata(x[ok])
    return r


def rho_all(X, G):
    """Spearman rho of each row of X (measures x mice) with each labeling in G (labelings x mice), NaN-aware (pairwise)."""
    out = np.zeros((X.shape[0], G.shape[0]))
    for i, x in enumerate(X):
        ok = np.isfinite(x)
        rx = st.rankdata(x[ok])
        rx = (rx - rx.mean()) / rx.std()
        rg = np.apply_along_axis(st.rankdata, 1, G[:, ok])
        rg = (rg - rg.mean(1, keepdims=True)) / rg.std(1, keepdims=True)
        out[i] = (rg @ rx) / ok.sum()
    return out


def fam_key(name, es, var):
    p = name.split("_")
    kind, band = p[0], p[1]
    rest = "_".join(p[2:])
    win = "pre" if "_pre_" in "_" + rest + "_" else "post" if "_post_" in "_" + rest + "_" else "both"
    return (kind, band, win, var, es)


fams = collections.defaultdict(list)
for i, (k, name, es, var, x) in enumerate(rows):
    fams[fam_key(name, es, var)].append(i)
X = np.array([r[4] for r in rows])
real = rho_all(X, dose[None, :])[:, 0]
null = rho_all(X, perms)            # measures x 1260
res = []
for fk, idx in fams.items():
    if len(idx) < 4:
        continue
    obs = real[idx].mean()
    nul = null[idx].mean(0)
    p_lo = (nul <= obs).mean()
    p_hi = (nul >= obs).mean()
    res.append((min(p_lo, p_hi) * 2, fk, len(idx), obs, (real[idx] < 0).mean()))
res.sort()
print("families", len(res))
for p, fk, n, obs, neg in res[:40]:
    print("P %.4f  %-58s n %3d  mean rho %+.3f  share negative %.2f" % (min(p, 1), " / ".join(fk), n, obs, neg))
