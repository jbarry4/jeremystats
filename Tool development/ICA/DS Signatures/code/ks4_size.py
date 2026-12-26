"""KS 4. Is "a DS1 barely recruits the dentate units" more than "a DS1 is small"? (m26 first, then the others)

  python ks4_size.py      -> out/diag_ks4.png

1. m26: recruitment against size among the DS2s (a straight line in log-log); each DS1's residual from it.
2. m26: every DS1 against its 5 nearest-size DS2s: recruitment, the population time course (1 ms bins), and the depth
   profile of the DS-locked firing.
3. Every mouse: residual recruitment (from the line fitted on ALL its events) against sink position.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy import stats  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402
import kscommon as K  # noqa: E402
from sig5_figure import TC  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = np.load(os.path.join(ROOT, "data", "sig8.npz"))
F = np.load(os.path.join(ROOT, "data", "ks3.npz"))
fig, axs = plt.subplots(2, 4, figsize=(18, 9))

lab = "m26"
r = C.R[lab]
typ = np.asarray(Z["types|raw|%s" % lab], int)
rec, size = F["rec|" + lab], F["size|" + lab]
ls = np.log2(size)
m2 = typ == 2
b = np.polyfit(ls[m2], rec[m2], 1)
res = rec - np.polyval(b, ls)
print("m26 DS2 line: rec = %.2f * log2 size + %.2f; DS1 residuals mean %.2f (sd %.2f), DS2 residual sd %.2f; t-test P %.2g" % (
    b[0], b[1], res[typ == 1].mean(), res[typ == 1].std(), res[m2].std(), stats.ttest_ind(res[typ == 1], res[m2]).pvalue))
# nearest-size DS2s
i1 = np.where(typ == 1)[0]; i2 = np.where(m2)[0]
match = np.unique(np.concatenate([i2[np.argsort(np.abs(ls[i2] - ls[i]))[:5]] for i in i1]))
print("m26 size: DS1 median %.3f, matched DS2 median %.3f; recruitment DS1 %.2f, matched DS2 %.2f, Mann-Whitney P %.2g" % (
    np.median(size[i1]), np.median(size[match]), rec[i1].mean(), rec[match].mean(),
    stats.mannwhitneyu(rec[i1], rec[match]).pvalue))
s = K.Sort(lab, "nlx")
dent = F["dent|" + lab]
units = F["units|" + lab]
sel = np.isin(s.clu, units[dent])
times = np.asarray(r.times_s, float)
h, c = K.peri(s, times, -0.1, 0.15, 0.002, sel)
base = h[:, c < -0.05].mean()
a = axs[0, 0]
for idx, nm, col in ((i1, "DS1 (%d)" % i1.size, TC[1]), (match, "DS2 of the same size (%d)" % match.size, TC[2]),
                     (i2, "all DS2 (%d)" % i2.size, "#999")):
    a.plot(c * 1000, h[idx].mean(axis=0) / base, color=col, lw=1.6, label=nm)
a.axhline(1, color="#888", lw=0.6); a.axvline(0, color="#888", lw=0.6)
a.set_xlabel("ms from the DS peak"); a.set_ylabel("dentate units' firing / baseline")
a.set_title("m26: the population around a DS1, a same-size DS2, any DS2", loc="left", fontsize=9, fontweight="bold")
a.legend(fontsize=7, frameon=False)
a = axs[0, 1]
a.scatter(ls[m2], rec[m2], s=8, color=TC[2], alpha=0.6, lw=0, label="DS2")
a.scatter(ls[i1], rec[i1], s=14, color=TC[1], label="DS1")
xx = np.linspace(ls.min(), ls.max(), 10)
a.plot(xx, np.polyval(b, xx), color="k", lw=1)
a.set_xlabel("DS size: deepest sink, log2"); a.set_ylabel("recruitment, log2")
a.set_title("m26: DS1s sit %.2f log2 below the DS2 line" % res[typ == 1].mean(), loc="left", fontsize=9, fontweight="bold")
a.legend(fontsize=7, frameon=False)
# depth profile of DS-locked firing
D, Db = F["D|" + lab], F["Db|" + lab]
a = axs[0, 2]
rows = C.dentate_rows(r)
for idx, nm, col in ((i1, "DS1", TC[1]), (match, "same-size DS2", TC[2])):
    v = (D[idx] - Db[idx]).mean(axis=0)
    a.plot(v[rows], rows, color=col, lw=1.6, label=nm)
a.axvline(0, color="#888", lw=0.6)
L = C.layers_of(r)
from sig5_figure import shade, ticks  # noqa: E402
shade(a, L, rows); ticks(a, L, rows)
a.set_xlabel("DS-locked spikes per row (window minus baseline)")
a.set_title("m26: where the firing is", loc="left", fontsize=9, fontweight="bold")
a.legend(fontsize=7, frameon=False)
axs[0, 3].axis("off")

for j, lab in enumerate(("m26", "m22", "m2", "m21")):
    r = C.R[lab]
    rec, size = F["rec|" + lab], F["size|" + lab]
    ls = np.log2(size)
    bb = np.polyfit(ls, rec, 1)
    res = rec - np.polyval(bb, ls)
    P = Z["P|raw|%s" % lab]
    old = C.old_types(r)
    a = axs[1, j]
    for q in (2, 3, 1):
        m = old == q
        a.scatter(P[m].mean(axis=1), res[m], s=9, color=TC[q], alpha=0.7, lw=0, label="old DS%d (%d)" % (q, m.sum()))
    a.axhline(0, color="#888", lw=0.6)
    a.set_xlabel("sink position, mean of the blades (um)"); a.set_ylabel("recruitment beyond size (residual, log2)")
    ok = np.isfinite(P).all(axis=1)
    rho = stats.spearmanr(P[ok].mean(axis=1), res[ok])
    a.set_title("%s: rho %.2f (P %.2g)" % (lab, rho.correlation, rho.pvalue), loc="left", fontsize=9, fontweight="bold")
    a.legend(fontsize=7, frameon=False)
    print(lab, "residual recruitment vs sink position: Spearman rho %.2f P %.2g" % (rho.correlation, rho.pvalue))
fig.tight_layout()
fig.savefig(os.path.join(ROOT, "out", "diag_ks4.png"), dpi=90)
