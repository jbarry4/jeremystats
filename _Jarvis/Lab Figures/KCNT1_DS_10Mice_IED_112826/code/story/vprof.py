"""The mean DS's depth profile on the folded blade axis v (0 at each blade's cell-layer source, 1 at its main sink, above 1
toward the outer molecular layer), per mouse and per genotype. Light.  python vprof.py <prelude.pkl> <out.png> [key]"""
import pickle
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats as st

P = pickle.load(open(sys.argv[1], "rb"))["halo"]
KEY = sys.argv[3] if len(sys.argv) > 3 else "mean_csd_peak"
LABS = ["m1619", "m526", "m1609", "m576", "m1606", "m530", "m1603", "m306", "m1604"]
GENO = {"m1619": "WT", "m526": "WT", "m1609": "Het", "m576": "Het", "m1606": "Het", "m530": "Het", "m1603": "Hom", "m306": "Hom", "m1604": "Hom"}
DOSE = {"WT": 0, "Het": 1, "Hom": 2}
GC = {"WT": "#555555", "Het": "#e08a1e", "Hom": "#6a3d9a"}
V = np.linspace(-0.6, 2.4, 61)


def folded(l):
    d = P[l]
    m = np.asarray(d[KEY], float)
    k = d["landmarks"]
    rows = np.arange(m.size)
    out = []
    for src, snk, sign in ((k["GU"], k["U"], -1), (k["GL"], k["L"], 1)):
        v = (rows - src) / (snk - src)                 # 0 at the source, 1 at the sink, >1 beyond it (outward)
        ref = -np.interp(1.0, v[np.argsort(v)], m[np.argsort(v)])
        o = np.argsort(v)
        prof = np.interp(V, v[o], m[o] / max(ref, 1e-12), left=np.nan, right=np.nan)
        out.append(prof)
    return np.nanmean(out, axis=0), out


fig, axs = plt.subplots(1, 3, figsize=(15, 5))
F = {l: folded(l)[0] for l in LABS}
for l in LABS:
    axs[0].plot(F[l], V, color=GC[GENO[l]], lw=1)
for g in ("WT", "Het", "Hom"):
    axs[1].plot(np.nanmean([F[l] for l in LABS if GENO[l] == g], axis=0), V, color=GC[g], lw=2.5, label=g)
for ax in axs[:2]:
    ax.set_ylim(2.4, -0.6)
    ax.axvline(0, color="k", lw=0.5)
    ax.axhline(1, color="k", lw=0.4, ls=":")
    ax.axhline(0, color="k", lw=0.4, ls=":")
    ax.set_ylabel("v (0 cell-layer source, 1 main sink, >1 outer molecular layer)")
    ax.set_xlabel("CSD at the DS peak (main sink = -1)")
axs[1].legend()
r = []
for i, v in enumerate(V):
    x = [F[l][i] for l in LABS]
    if np.all(np.isfinite(x)):
        r.append(st.spearmanr([DOSE[GENO[l]] for l in LABS], x)[0])
    else:
        r.append(np.nan)
axs[2].plot(r, V)
axs[2].set_ylim(2.4, -0.6)
axs[2].axvline(0, color="k", lw=0.5)
axs[2].set_xlabel("gene-dose rho at each depth")
fig.tight_layout()
fig.savefig(sys.argv[2], dpi=80)
print({l: np.round(F[l][[np.argmin(abs(V - x)) for x in (0.2, 1.0, 1.4, 1.7, 2.0)]], 2).tolist() for l in LABS})
