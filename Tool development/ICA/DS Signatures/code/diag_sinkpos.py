"""Per-event sink position on each blade, with and without the depth de-blur, for every control."""
import sys, os, numpy as np, warnings
warnings.filterwarnings("ignore")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from scipy.ndimage import gaussian_filter1d
from sklearn.mixture import GaussianMixture
TC = {1: "#1F6FEB", 2: "#E07B00", 3: "#1A9E77"}
def sinkpos(r, X, taper):
    lm = r.landmarks; rows = np.arange(64); out = np.full((r.n, 2), np.nan)
    for j, side in enumerate(("upper", "lower")):
        v = r.v(rows, side)
        mol = rows[((rows <= lm["GU"]) if side == "upper" else (rows >= lm["GL"])) & (v > 0.15) & (v < 2.8) & np.isin(rows, C.dentate_rows(r)[1:-1])]
        g = lm["GU"] if side == "upper" else lm["GL"]
        for e in range(r.n):
            p = -X[e, mol]
            if taper:
                i0 = int(np.argmax(p)); d = np.abs(mol - mol[i0]) * C.PITCH; p = p * np.exp(-(d / taper) ** 4)
            p = np.maximum(p, 0)
            if p.max() <= 0: continue
            i0 = int(np.argmax(p)); h = p[i0] / 2; lo = i0; hi = i0
            while lo > 0 and p[lo - 1] > h: lo -= 1
            while hi < p.size - 1 and p[hi + 1] > h: hi += 1
            w = p[lo:hi + 1] - h; c = (w * mol[lo:hi + 1]).sum() / w.sum()
            out[e, j] = abs(c - g) * C.PITCH
    return out
labs = C.TEMPL + C.TARGETS
fig, axs = plt.subplots(2, len(labs), figsize=(3.3 * len(labs), 7))
for i, lab in enumerate(labs):
    r = C.R[lab]; t = C.old_types(r)
    X = gaussian_filter1d(C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows)), 0.8, axis=1, mode="nearest")
    for k, tp in enumerate((None, 60.0)):
        P = sinkpos(r, X, tp); a = axs[k, i]
        for q in (3, 2, 1):
            m = t == q
            a.scatter(P[m, 0], P[m, 1], s=6, color=TC[q], alpha=0.6, lw=0, label="old DS%d (%d)" % (q, m.sum()))
        ok = np.isfinite(P).all(1)
        g1 = GaussianMixture(1).fit(P[ok]); g2 = GaussianMixture(2, n_init=5, random_state=0).fit(P[ok])
        a.set_title("%s %s\n2 clusters vs 1: BIC gain %.0f" % (lab, "raw" if tp is None else "de-blurred 60 um", g1.bic(P[ok]) - g2.bic(P[ok])), fontsize=8)
        a.set_xlabel("upper blade sink, um from granule source", fontsize=7); a.set_ylabel("lower blade sink, um", fontsize=7)
        if i == 0 and k == 0: a.legend(fontsize=6)
fig.tight_layout(); fig.savefig(r"..\out\diag_sinkpos.png", dpi=80)
