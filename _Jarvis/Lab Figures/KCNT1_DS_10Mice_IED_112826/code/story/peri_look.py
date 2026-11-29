"""A first look at the peri-DS time courses (prototype on round 2). Light: plots from a 16 MB file.
python peri_look.py <peri.npz> <prelude.pkl> <out.png>"""
import pickle
import sys

import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats as st

z = np.load(sys.argv[1])
P = pickle.load(open(sys.argv[2], "rb"))["halo"]
LABS = ["m1619", "m526", "m1609", "m576", "m1606", "m530", "m1603", "m306", "m1604"]
GENO = {"m1619": "WT", "m526": "WT", "m1609": "Het", "m576": "Het", "m1606": "Het", "m530": "Het", "m1603": "Hom", "m306": "Hom", "m1604": "Hom"}
DOSE = {"WT": 0, "Het": 1, "Hom": 2}
GC = {"WT": "#555555", "Het": "#e08a1e", "Hom": "#6a3d9a"}
BANDS = list(z["bands"])
t = np.arange(101) * 10 - 500.0


def region_rows(l, which):
    k = P[l]["landmarks"]
    a, b = P[l]["band"]
    if which == "between":            # from the upper sink to the lower sink (both blades and the hilus)
        return np.arange(int(round(k["U"])), int(round(k["L"])) + 1)
    if which == "hilus":              # between the two blades' sources (cell layers and hilus)
        return np.arange(int(np.floor(k["GU"])) - 1, int(np.ceil(k["GL"])) + 2)
    if which == "band":
        return np.arange(a, b + 1)
    return np.arange(0, 64)


def curve(l, bi, which):
    ev, rn = z[l + "|ev_mean"][bi], z[l + "|rnd_mean"][bi]
    rows = region_rows(l, which)
    base = rn[rows].mean(axis=1, keepdims=True)
    return np.log2((ev[rows] / base).mean(axis=0))


fig, axs = plt.subplots(4, 4, figsize=(16, 13))
for col, (bname, bi) in enumerate((("MUA", 6), ("30-60", 3), ("60-100", 4), ("15-30", 2))):
    for row, which in enumerate(("between", "hilus", "band", "shank")):
        ax = axs[row, col]
        post_vals = {}
        for l in LABS:
            c = curve(l, bi, which)
            ax.plot(t, c, color=GC[GENO[l]], lw=1.0, alpha=0.9)
            post_vals[l] = c[(t >= 200) & (t <= 500)].mean()
        for g in ("WT", "Het", "Hom"):
            m = np.mean([curve(l, bi, which) for l in LABS if GENO[l] == g], axis=0)
            ax.plot(t, m, color=GC[g], lw=3, alpha=0.5)
        ax.axvline(0, color="k", lw=0.5)
        ax.axhline(0, color="k", lw=0.5)
        r, p = st.spearmanr([DOSE[GENO[l]] for l in LABS], [post_vals[l] for l in LABS])
        ax.set_title("%s, %s: post 200-500 ms vs dose rho %+.2f P %.3f" % (bname, which, r, p), fontsize=8)
        ax.set_xlim(-500, 500)
fig.tight_layout()
fig.savefig(sys.argv[3], dpi=80)
