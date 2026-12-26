"""SIG 5. Old against new DS1/DS2 separation, one row per control, judged by eye.

  python sig5_figure.py <npz> <key pattern with {lab}> <score pattern with {lab}> <label>

Per recording: every DS's CSD at the peak (rows = depth, columns = events, sorted by type and then by score), the mean
CSD profile of each type (one scale per mouse), and the separation index with DS3 out (secondary). Depth runs down.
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

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "out")
TC = {1: "#1F6FEB", 2: "#E07B00", 3: "#1A9E77"}
LAYER_C = {"oml": "#F7D2BD", "mml": "#F6C9CE", "iml": "#FBE4E6", "gcl": "#D8E8C8", "hil": "#FFF1B8", "slm": "#E6E0F2"}
PLAIN = {"ca1so": "CA1 oriens", "ca1sp": "CA1 cell layer", "ca1sr": "CA1 radiatum", "ca1slm": "CA1 lac.-mol.",
         "oml1": "outer mol.", "mml1": "middle mol.", "iml1": "inner mol.", "gcl1": "granule",
         "hil": "hilus", "gcl2": "granule", "iml2": "inner mol.", "mml2": "middle mol.",
         "oml2": "outer mol.", "th": "thalamus", "brain": "below", "wm": "white matter", "alv": "alveus", "mb": "midbrain"}
plt.rcParams.update({"font.size": 8.5, "axes.spines.top": False, "axes.spines.right": False})


def shade(ax, L, rows):
    for i in rows:
        key = next((k for k in LAYER_C if k in L[i]), None)
        if key:
            ax.axhspan(i - 0.5, i + 0.5, color=LAYER_C[key], lw=0, zorder=0)


def ticks(ax, L, rows, show=True):
    runs, s = [], rows[0]
    for i in list(rows[1:]) + [None]:
        if i is None or L[i] != L[s]:
            e = (i - 1) if i is not None else rows[-1]
            runs.append((s, e, L[s])); s = i
    ax.set_yticks([(a + b) / 2 for a, b, _ in runs])
    ax.set_yticklabels([PLAIN.get(l, l) for *_, l in runs] if show else [], fontsize=6.5)
    ax.set_ylim(rows[-1] + 0.5, rows[0] - 0.5)


def panel_pair(fig, gsub, r, typ, score, title, vmax, show):
    L = C.layers_of(r)
    rows = C.dentate_rows(r)
    X = C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows))
    order = np.lexsort((-np.nan_to_num(score), typ))
    a = fig.add_subplot(gsub[0])
    a.imshow(X[order][:, rows].T, aspect="auto", cmap="RdBu_r", vmin=-vmax, vmax=vmax, interpolation="nearest",
             extent=[0, r.n, rows[-1] + 0.5, rows[0] - 0.5])
    x0 = 0
    for k in (1, 2, 3):
        n = int((typ == k).sum())
        if n:
            a.axvspan(x0, x0 + n, ymin=1.0, ymax=1.04, color=TC[k], clip_on=False)
            a.text(x0 + n / 2, rows[0] - 0.5 - 1.6, "DS%d %d" % (k, n), ha="center", va="bottom", fontsize=6.5, color=TC[k])
            x0 += n
    ticks(a, L, rows, show)
    a.set_xlabel("events (sorted by type)")
    a.set_title(title, loc="left", fontsize=9, fontweight="bold", pad=14)
    b = fig.add_subplot(gsub[1])
    shade(b, L, rows)
    for k in (1, 2, 3):
        if (typ == k).sum() >= 2:
            b.plot(X[typ == k][:, rows].mean(axis=0), rows, color=TC[k], lw=1.6, label="DS%d" % k)
    b.axvline(0, color="#888", lw=0.5)
    ticks(b, L, rows, False)
    b.set_xlabel("mean CSD at the peak")
    b.legend(fontsize=6.5, frameon=False, loc="lower right")
    si = r._si_without(np.asarray(typ, int))
    b.set_title("separation index %s" % ("n/a" if si is None else "%.2f" % si), fontsize=8, loc="left")


def draw(labs, new, label, fname, note):
    fig = plt.figure(figsize=(17, 4.1 * len(labs) + 1.6))
    gs = fig.add_gridspec(len(labs), 2, hspace=0.6, wspace=0.12, left=0.07, right=0.985, top=1 - 1.25 / (4.1 * len(labs) + 1.6),
                          bottom=0.04)
    fig.suptitle("DS1 / DS2 separation, old (the battery's winner) against new (%s)" % label, fontsize=14,
                 fontweight="bold", x=0.01, ha="left")
    fig.text(0.01, 1 - 0.75 / (4.1 * len(labs) + 1.6), "\n".join(textwrap.wrap(note, 230)), fontsize=8, va="top", color="#333")
    for i, lab in enumerate(labs):
        r = C.R[lab]
        X = C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows))
        vmax = np.nanpercentile(np.abs(X[:, C.dentate_rows(r)]), 98)
        old = C.old_types(r)
        oc = C.old_clf(r)
        osc = r.labels[oc].get("axis")
        osc = np.asarray(osc, float) if osc is not None else np.zeros(r.n)
        for j, (typ, sc, ttl) in enumerate(((old, osc, "%s  old (%s)" % (lab, r.winner or "best classifier: " + oc)),
                                            (new[lab][0], new[lab][1], "%s  new (%s)" % (lab, label)))):
            g = gs[i, j].subgridspec(1, 2, width_ratios=[2.2, 1], wspace=0.08)
            panel_pair(fig, g, r, np.asarray(typ, int), sc, ttl, vmax, show=True)
    fig.savefig(os.path.join(OUT, fname + ".png"), dpi=110)
    fig.savefig(os.path.join(OUT, fname + ".pdf"))
    plt.close(fig)
    print("wrote", fname)


if __name__ == "__main__":
    npz, kpat, spat, label = sys.argv[1:5]
    Z = np.load(npz)
    labs = C.TEMPL + C.TARGETS
    new = {lab: (Z[kpat.format(lab=lab)], Z[spat.format(lab=lab)]) for lab in labs}
    draw(labs, new, label, "OldVsNew_" + label.replace(" ", "_"), "")
