"""SIG 9. The pages: the DS1 / DS2 signature (m26, m61), old against new separation in every control, and the de-blur check.

  python sig9_figures.py      -> out/Signature.png/.pdf, out/OldVsNew.png/.pdf, out/Deblur.png/.pdf
"""
import json
import os
import sys
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.ndimage import gaussian_filter1d  # noqa: E402
from sklearn.metrics import roc_auc_score  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402
from sig5_figure import TC, panel_pair, shade, ticks  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "out")
S = json.load(open(os.path.join(D, "sig8.json")))
Z = np.load(os.path.join(D, "sig8.npz"))
R = C.R
plt.rcParams.update({"font.size": 8.5, "axes.spines.top": False, "axes.spines.right": False})


def wrap(s, n):
    return "\n".join(textwrap.wrap(s, n))


def plane(ax, lab, typ, title, tk="raw", show_comps=True):
    P = Z["P|%s|%s" % (tk, lab)]
    for q in (3, 2, 1):
        m = typ == q
        ax.scatter(P[m, 0], P[m, 1], s=7, color=TC[q], alpha=0.65, lw=0, label="DS%d (%d)" % (q, m.sum()), zorder=2)
    o = S["mice"][lab]
    if show_comps:
        for key, mk, nm in (("j1", "*", "ICA DS1 generator"), ("j2", "P", "ICA DS2 generator")):
            j = o[key]
            if j is not None:
                um = o["comps"][j]["um"]
                ax.scatter([um[0]], [um[1]], marker=mk, s=150, color="k", zorder=4, label=nm, edgecolor="w", lw=0.8)
    ax.set_xlabel("upper blade: sink, um from the granule layer")
    ax.set_ylabel("lower blade: sink, um from the granule layer")
    ax.legend(fontsize=6.5, frameon=False, loc="upper left")
    ax.set_title(wrap(title, 46), loc="left", fontsize=9, fontweight="bold")


# ======================================================================== page 1: the signature
fig = plt.figure(figsize=(17, 11.5))
fig.suptitle("The signature of a DS1 and of a DS2, from the two controls with perfect separation (m26, m61)", fontsize=15,
             fontweight="bold", x=0.01, ha="left")
fig.text(0.01, 0.945, wrap(
    "Method: event-wise ICA, one observation per DS (its CSD depth profile at the peak, 5-100 Hz, bad contacts filled, "
    "lightly smoothed, dentate contacts), so each component is a generator that some DSs switch on and others do not. "
    "Sink positions are the centroid of each sink's upper half, in um from that blade's granule-layer source (H3, 20 um "
    "contacts). Old types are the battery's winner classifier; layers are Sextant's.", 230), fontsize=8.5, va="top",
    color="#333")
gs = fig.add_gridspec(2, 4, width_ratios=[1, 1, 0.8, 1.3], hspace=0.45, wspace=0.35, left=0.06, right=0.985, top=0.86,
                      bottom=0.06)
for i, lab in enumerate(C.TEMPL):
    r = R[lab]
    L = C.layers_of(r)
    rows = C.dentate_rows(r)
    t = C.old_types(r)
    X = C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows))
    o = S["mice"][lab]
    tp = S["templates"][lab]
    for k, (key, nm, col) in enumerate((("map1", "DS1 generator", TC[1]), ("map2", "DS2 generator", TC[2]))):
        a = fig.add_subplot(gs[i, k])
        shade(a, L, rows)
        mp = Z["%s|%s" % (key, lab)][rows]
        a.plot(mp / np.abs(mp).max(), rows, color="k", lw=2, label="ICA component map")
        q = 1 if k == 0 else 2
        mm = X[t == q][:, rows].mean(axis=0)
        a.plot(mm / np.abs(mm).max(), rows, color=col, lw=1.2, ls="--", label="mean of the old DS%d" % q)
        a.axvline(0, color="#888", lw=0.5)
        ticks(a, L, rows, show=k == 0)
        a.set_xlabel("CSD (scaled; sink < 0)")
        a.legend(fontsize=6.5, frameon=False, loc="lower right")
        j = o["j1"] if k == 0 else o["j2"]
        um = o["comps"][j]["um"]
        a.set_title(wrap("%s %s: sinks %.0f um (upper) and %.0f um (lower) from the granule layer" % (lab, nm, um[0], um[1]), 40),
                    loc="left", fontsize=9, fontweight="bold")
    # activation strip
    a = fig.add_subplot(gs[i, 2])
    from sig7_distal import decompose  # noqa: E402  (same decomposition as sig8)
    s1 = decompose(lab, None)["comps"][o["j1"]]["s"]
    rng = np.random.default_rng(0)
    for q in (1, 2):
        v = s1[t == q]
        a.scatter(q + rng.uniform(-0.18, 0.18, v.size), v, s=8, color=TC[q], alpha=0.6, lw=0)
        a.plot([q - 0.3, q + 0.3], [np.median(v)] * 2, color="k", lw=1.5)
    a.set_xticks([1, 2]); a.set_xticklabels(["old DS1\nn=%d" % (t == 1).sum(), "old DS2\nn=%d" % (t == 2).sum()])
    a.set_xlim(0.4, 2.6)
    a.set_ylabel("DS1 generator, strength in each event")
    a.set_title(wrap("It switches on in the old DS1s and only there (AUC %.2f)" % tp["auc"], 32), loc="left", fontsize=9,
                fontweight="bold")
    a = fig.add_subplot(gs[i, 3])
    plane(a, lab, t, "%s: in the plane of sink positions the DS1s are a cluster of their own, outward on both blades" % lab)
fig.savefig(os.path.join(OUT, "Signature.png"), dpi=130)
fig.savefig(os.path.join(OUT, "Signature.pdf"))
plt.close(fig)
print("wrote Signature")

# ======================================================================== page 2: old against new
labs = C.TARGETS + C.TEMPL
H = 3.6
fig = plt.figure(figsize=(18, H * len(labs) + 2.0))
fig.suptitle("DS1 / DS2 separation in every control: old (the battery's winner) against new (each recording's own ICA "
             "generators, split in the plane of sink positions)", fontsize=14, fontweight="bold", x=0.01, ha="left")
fig.text(0.01, 1 - 0.9 / (H * len(labs) + 2.0), wrap(
    "New: each recording's event-wise ICA is searched for the signature learned from m26 and m61, a generator with its "
    "sinks outward of the recording's main DS sink on both blades (the DS1 generator), and one with its sinks at the main "
    "sink (the DS2 generator). Their sink positions start a 2-group Gaussian mixture over the events' sink positions; DS1 / "
    "DS2 at posterior >= 0.8, DS3 between. A recording without a DS1 generator is left as one family. m26 and m61 are "
    "checked with each other's signature only. Old: the battery's winner classifier (m21 has none: its best "
    "classifier). The separation index (DS3 out) is secondary: the old classifier often typed only the tails (m60: 55 of "
    "562 events) and the index ignores DS3. One CSD color scale per mouse.", 250), fontsize=8.3, va="top", color="#333")
gs = fig.add_gridspec(len(labs), 4, width_ratios=[0.85, 0.85, 1.6, 1.6], hspace=0.75, wspace=0.28, left=0.05, right=0.99,
                      top=1 - 1.75 / (H * len(labs) + 2.0), bottom=0.02)
VERD = {}
for i, lab in enumerate(labs):
    r = R[lab]
    old = C.old_types(r)
    new = Z["types|raw|%s" % lab]
    o = S["mice"][lab]
    X = C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows))
    vmax = np.nanpercentile(np.abs(X[:, C.dentate_rows(r)]), 98)
    plane(fig.add_subplot(gs[i, 0]), lab, old, "%s old types" % lab)
    nt = "%s new types" % lab
    if o["j1"] is None:
        nt += ": no DS1 generator, one family"
    plane(fig.add_subplot(gs[i, 1]), lab, new, nt)
    osc = r.labels[C.old_clf(r)].get("axis")
    osc = np.asarray(osc, float) if osc is not None else np.zeros(r.n)
    panel_pair(fig, gs[i, 2].subgridspec(1, 2, width_ratios=[2.2, 1], wspace=0.08), r, old, osc, "%s old" % lab, vmax, True)
    panel_pair(fig, gs[i, 3].subgridspec(1, 2, width_ratios=[2.2, 1], wspace=0.08), r, new,
               np.nan_to_num(Z["p1|raw|%s" % lab]), "%s new" % lab, vmax, True)
fig.savefig(os.path.join(OUT, "OldVsNew.png"), dpi=110)
fig.savefig(os.path.join(OUT, "OldVsNew.pdf"))
plt.close(fig)
print("wrote OldVsNew")

# ======================================================================== page 3: the de-blur check
labs = C.TEMPL + C.TARGETS
fig, axs = plt.subplots(2, len(labs), figsize=(3.2 * len(labs), 8))
fig.suptitle("De-blurring in depth does not create a separation that is not there: per-event sink positions, raw "
             "(top) and after a taper that grows steeper away from each event's deepest sink (bottom, exp(-(d/100 um)^4))",
             fontsize=12, fontweight="bold", x=0.01, ha="left")
for i, lab in enumerate(labs):
    new = Z["types|raw|%s" % lab]
    for k, tk in enumerate(("raw", "deblur100")):
        plane(axs[k, i], lab, new, "%s, %s" % (lab, "raw" if tk == "raw" else "de-blurred"), tk=tk, show_comps=False)
        axs[k, i].legend().set_visible(i == 0)
fig.tight_layout(rect=[0, 0, 1, 0.93])
fig.savefig(os.path.join(OUT, "Deblur.png"), dpi=110)
fig.savefig(os.path.join(OUT, "Deblur.pdf"))
plt.close(fig)
print("wrote Deblur")
