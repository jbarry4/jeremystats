"""PIPE 6. Every stage, three ways, one page per control (12-14).

  python pipe6_conc_pages.py   -> out/Pipeline_Stages_Concentration.pdf

Row A: no concentrating (pipe.npz labels, the CSD as it is).
Row B: concentrating only visually (same labels as A; each DS's CSD sharpened for display, events ordered by their
       concentrated sink position).
Row C: concentrating through the method (pipec.npz labels from pipe5_conc.py; shown sharpened, same ordering).
Sharpening: per DS, sinks and sources each divided by their own largest value, raised to the power 3, and scaled back,
so the peak keeps its size and weaker parts fade (90% -> 73%, 50% -> 12%, 30% -> 3%).
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pipe2_figures as F  # noqa: E402
import sigcommon as C  # noqa: E402

D, OUT = F.D, F.OUT
PC = np.load(os.path.join(D, "pipec.npz"))
SC = np.load(os.path.join(D, "pipec_sig8.npz"))
CONC = 3.0


def sharpen(X):
    X = np.asarray(X, float)
    out = np.zeros_like(X)
    for sgn in (-1, 1):
        part = np.maximum(sgn * X, 0)
        mx = part.max(axis=1, keepdims=True)
        mx[mx <= 0] = 1
        out += sgn * mx * (part / mx) ** CONC
    return out


def row(fig, gs, r_i, lab, r, raw, cor, typs, score, rows, vmax, title, sharp):
    seps = [F.sep(raw if i == 0 else cor, t, rows) for i, t in enumerate(typs)]
    Xs = [sharpen(raw) if sharp else raw] + [sharpen(cor) if sharp else cor] * 4
    lim = max(np.abs(np.r_[[Xs[i][t == k][:, rows].mean(0) for i, t in enumerate(typs) for k in (1, 2)
                            if (t == k).sum()]]).max(), 1e-6)
    for i, t in enumerate(typs):
        a = fig.add_subplot(gs[r_i, 2 * i])
        F.heat(a, r, Xs[i], t, score, vmax, rows, show=(i == 0), final=(i == 4))
        a.set_title("%d. %s\n%s\nseparation %s" % (i, F.STAGES[i], F.counts(t, i == 4),
                                                  "n/a" if seps[i] is None else "%.2f" % seps[i]),
                    loc="left", fontsize=7, pad=14)
        b = fig.add_subplot(gs[r_i, 2 * i + 1])
        F.profile(b, r, Xs[i], t, rows, lim)
    fig.text(0.01, gs[r_i, 0].get_position(fig).y1 + 0.055, title, fontsize=11, fontweight="bold", color=F.INK)
    return seps


def page(pdf, lab):
    r, raw, cor, a_raw, a_cor, typs = F.data(lab)
    rows = C.dentate_rows(r)
    vmax = np.nanpercentile(np.abs(raw[:, rows]), 98)
    typs_c = [typs[0], typs[1]] + [np.asarray(PC[k + "|" + lab], int) for k in ("ica", "both", "final")]
    score = F.PP["c1|" + lab] - F.PP["c2|" + lab]
    pos = -np.nansum(SC["P|raw|" + lab], axis=1)          # order by the concentrated sink position (outer first)
    fig = plt.figure(figsize=(18, 20))
    gs = fig.add_gridspec(3, 10, left=0.06, right=0.99, top=0.875, bottom=0.04, hspace=0.42, wspace=0.25,
                          width_ratios=[2, 1] * 5)
    sa = row(fig, gs, 0, lab, r, raw, cor, typs, score, rows, vmax, "A. No concentrating", False)
    sb = row(fig, gs, 1, lab, r, raw, cor, typs, pos, rows, vmax,
             "B. Concentrating only visually (same types as A; sinks sharpened for display, ordered by the peak's depth)", True)
    sc = row(fig, gs, 2, lab, r, raw, cor, typs_c, pos, rows, vmax,
             "C. Concentrating through the method (the split itself sorts on the sharpened sink's position)", True)
    f = lambda s: "n/a" if s is None else "%.2f" % s
    fig.text(0.01, 0.975, "%s: final DS1/DS2  A %d/%d,  C %d/%d;  final separation  A %s,  C %s" % (
        lab, (typs[4] == 1).sum(), (typs[4] == 2).sum(), (typs_c[4] == 1).sum(), (typs_c[4] == 2).sum(), f(sa[4]), f(sc[4])),
        fontsize=14, fontweight="bold", color=F.INK)
    fig.text(0.01, 0.955, "Separation is always measured on the unsharpened CSD, so A and B match. Sharpening: each DS's sinks "
             "and sources divided by their own peak, cubed, scaled back (90% of the peak keeps 73%, 50% keeps 12%).",
             fontsize=8.5, color="#444")
    pdf.savefig(fig); plt.close(fig)
    return sa, sc


if __name__ == "__main__":
    res = {}
    with PdfPages(os.path.join(OUT, "Pipeline_Stages_Concentration.pdf")) as pdf:
        for lab in F.LABS:
            res[lab] = page(pdf, lab)
            print(lab, "A", ["n/a" if s is None else round(s, 2) for s in res[lab][0]],
                  "C", ["n/a" if s is None else round(s, 2) for s in res[lab][1]], flush=True)
