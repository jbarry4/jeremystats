"""PIPE 7. The final report: a cover page, then one page per control (12-14).

  python pipe7_final_report.py   -> out/Final_Report_DS1_DS2.pdf

Per mouse, left to right:
  1. Every DS in the order it happened (the battery's CSD, before anything is done)
  2. Drift-corrected (still in time order)
  3. ICA + Kilosort (typed: DS1, DS2, DS3)
  4. DS3s and garbage removed (garbage = a DS that looks like no other control's DS of its type, by sinks or cells)
  5. Optional, faint: the same final types, sinks concentrated for display only (a thought, not part of the method)
"""
import json
import os
import sys
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pipe2_figures as F  # noqa: E402
import sigcommon as C  # noqa: E402
from pipe6_conc_pages import sharpen  # noqa: E402

D, OUT = F.D, F.OUT
SEPS = json.load(open(os.path.join(D, "pipe_seps%s.json" % F.SUF)))
HEADS = json.load(open(os.path.join(D, "pipe_heads.json")))
HEADS = {k: v.replace("DSXs", "garbage DSs").replace("DSX", "garbage") for k, v in HEADS.items()}
FAINT = "#8A9690"


def plain_heat(ax, r, X, order, vmax, rows, show):
    ax.imshow(X[order][:, rows].T, aspect="auto", cmap="RdBu_r", vmin=-vmax, vmax=vmax, interpolation="nearest",
              extent=[0, len(order), rows[-1] + 0.5, rows[0] - 0.5])
    ax.axvspan(0, len(order), ymin=1.0, ymax=1.05, color="#C9CFCC", clip_on=False)
    F.layer_ticks(ax, r, rows, show)
    ax.set_xlabel("events (in the order they happened)", fontsize=7)


def plain_profile(ax, r, X, rows, lim):
    ax.plot(X[:, rows].mean(0), rows, color="#555", lw=1.5)
    ax.axvline(0, color="#888", lw=0.5)
    ax.set_xlim(-lim, lim * 0.6)
    F.layer_ticks(ax, r, rows, False)
    ax.set_xticks([0])
    ax.set_xlabel("mean CSD (sink left)", fontsize=7)


def counts(t, final=False, lab=None):
    if final and lab in F.DS1_RULE:
        return "DS2 only: DS2 %d" % (t == 2).sum()
    if final:
        return "DS1 %d  DS2 %d" % ((t == 1).sum(), (t == 2).sum())
    return "DS1 %d  DS2 %d  DS3 %d" % ((t == 1).sum(), (t == 2).sum(), (t == 3).sum())


def page(pdf, lab):
    r, raw, cor, a_raw, a_cor, typs = F.data(lab)
    rows = C.dentate_rows(r)
    o = F.PJ["mice"][lab]
    both, final = typs[3], typs[4]
    vmax = np.nanpercentile(np.abs(raw[:, rows]), 98)
    score = F.PP["c1|" + lab] - F.PP["c2|" + lab]
    order = np.argsort(np.asarray(r.times_s), kind="stable")
    lim = max(np.abs(np.r_[[cor[t == k][:, rows].mean(0) for t in (both, final) for k in (1, 2) if (t == k).sum()]]).max(),
              np.abs(raw[:, rows].mean(0)).max(), 1e-6)
    sp = SEPS[lab]
    f = lambda s: "n/a" if s is None else "%.2f" % s
    fig = plt.figure(figsize=(11, 8.5))
    if F.GROUP == "PTEN":
        head = ("%s (PTEN knockout %.1f%%): DS2 only, %d DS2s after every step; %s" % (
            lab, F.KO[lab], (final == 2).sum(), F.rule_note(lab).split(": ", 1)[1]) if lab in F.DS1_RULE else
            "%s (PTEN knockout %.1f%%): %d DS1s and %d DS2s after every step; separation %s" % (
                lab, F.KO[lab], (final == 1).sum(), (final == 2).sum(), f(sp[4])))
    else:
        head = F.heading(lab) if F.DS1_RULE.get(lab) else HEADS.get(lab)
    fig.text(0.02, 0.965, "\n".join(textwrap.wrap(head, 95)), fontsize=12, va="top", fontweight="bold", color=F.INK)
    fin = ("Final: DS2 only, %d DS2s; %s." % ((final == 2).sum(), F.rule_note(lab).split(": ", 1)[1])
           if lab in F.DS1_RULE else "Final: DS1 %d, DS2 %d." % ((final == 1).sum(), (final == 2).sum()))
    fig.text(0.02, 0.905, "%s  Removed: %d DS3 (in between), %d garbage (%d by sinks, %d by cells).  "
             "Separation (1 = no overlap): old types %s, final %s.  Drift: %s." % (
                 fin, o["ds3"], o["dsx"], o["dsx_by_sinks"], o["dsx_by_cells"],
                 f(sp[0]), f(sp[4]), ("%.1f um at most (Kilosort's units)" % F.DJ[lab]["max_abs_um"])
                 if F.DJ[lab]["src"] == "Kilosort" else "none the raw spikes can see"), fontsize=8, color="#333", va="top", wrap=True)
    gs = fig.add_gridspec(2, 6, left=0.08, right=0.99, top=0.79, bottom=0.05, wspace=0.3, hspace=0.6, width_ratios=[2, 1] * 3)
    slot = [(0, 0), (0, 2), (0, 4), (1, 0), (1, 2)]
    titles = ["1. Every DS, in the order it happened\n%d DSs, no types yet" % r.n,
              "2. Drift-corrected\nstill in time order",
              "3. ICA + Kilosort\n%s\nseparation %s" % (counts(both), f(sp[3])),
              "4. DS3s and garbage removed\n%s  (removed %d)\nseparation %s" % (counts(final, True, lab), (final == 0).sum(), f(sp[4])),
              "Optional: concentrated, visual only\nsame types as 4, strongest sinks\nemphasized; not part of the method"]
    for i in range(5):
        rr, cc = slot[i]
        a = fig.add_subplot(gs[rr, cc]); b = fig.add_subplot(gs[rr, cc + 1])
        if i == 0:
            plain_heat(a, r, raw, order, vmax, rows, True); plain_profile(b, r, raw, rows, lim)
        elif i == 1:
            plain_heat(a, r, cor, order, vmax, rows, False); plain_profile(b, r, cor, rows, lim)
        elif i in (2, 3):
            t = both if i == 2 else final
            F.heat(a, r, cor, t, score, vmax, rows, show=(i == 3), final=(i == 3)); F.profile(b, r, cor, t, rows, lim)
        else:
            S = sharpen(cor)
            pos = -np.nansum(F.S8["P|raw|" + lab], axis=1)
            F.heat(a, r, S, final, pos, vmax, rows, show=False, final=True); F.profile(b, r, S, final, rows, lim)
            for ax in (a, b):
                for im in ax.get_images():
                    im.set_alpha(0.45)
                for ln in ax.get_lines():
                    ln.set_alpha(0.45)
                for p in ax.patches:
                    p.set_alpha(0.35)
                ax.tick_params(colors=FAINT); ax.xaxis.label.set_color(FAINT)
                for s in ax.spines.values():
                    s.set_color(FAINT)
            pa, pb = a.get_position(), b.get_position()
            x0 = pa.x0 - 0.01; x1 = pb.x1 + 0.006
            fig.patches.append(FancyBboxPatch((x0, pa.y0 - 0.05), x1 - x0, pa.height + 0.13, boxstyle="round,pad=0.004",
                                              transform=fig.transFigure, fill=True, fc="#F6F8F7", ec=FAINT, lw=1.0,
                                              ls=(0, (4, 3)), zorder=-1))
        a.set_title(titles[i], loc="left", fontsize=8, pad=30, color=FAINT if i == 4 else F.INK,
                    style="italic" if i == 4 else "normal")
    fig.text(0.72, 0.38, "Heat maps: every DS's CSD at the DS peak, blue = sink, one scale per page. Colored bar: blue DS1, "
             "orange DS2, green DS3, grey removed. Beside each map, the mean CSD per group.", fontsize=8, color="#444", va="top", wrap=True)
    pdf.savefig(fig); plt.close(fig)


def cover(pdf):
    fig = plt.figure(figsize=(11, 8.5))
    fig.text(0.04, 0.92, "DS1 and DS2 in the PTEN %s: final report" % ("knockout mice (baseline)" if F.GROUP == "PTEN" else "controls"), fontsize=20, fontweight="bold", color=F.INK)
    txt = [
        ("1. Start", "every DS of the recording, in the order it happened, with no types: what the method is handed."),
        ("2. Drift correction", "the probe's movement through the session, measured from the spikes the way Kilosort does "
         "it (60 s blocks of spike depths, each slid to match the session), and each DS's CSD shifted back. The probe "
         "moved 5 um or less everywhere, so this changes little."),
        ("3. ICA + Kilosort", "ICA unmixes each DS's CSD into fixed generators; the DS1 generator's sinks sit further out "
         "than DS2's on both blades. The dentate cells (Kilosort's units, or the raw spikes where there is no sort) stay "
         "quiet on DS1s and fire on DS2s; they pick which ICA generator is DS1, and sinks and cells together type every "
         "DS. DS1 or DS2 at 80% certainty or more; DS3 in between."),
        ("4. DS3s and garbage removed", "DS3s are dropped. Garbage: a DS1 or DS2 whose CSD matches the other controls' "
         "DSs of its type worse than 95% of theirs do, or whose cells point to the other type beyond 99% of theirs "
         "(templates from m26, m61 and m60, each left out of its own check). A mouse left with 4 or fewer DS1s is "
         "reported as DS2 only, and those few DS1s are set aside too (12-15)."),
        ("Optional", "a visual aid only: each DS's sinks concentrated (divided by its own peak and cubed), so the "
         "strongest part stands out. The types are not changed. Sorting on concentrated sinks instead was tried and "
         "did not improve any split."),
    ]
    y = 0.84
    for h, t in txt:
        fig.text(0.04, y, h, fontsize=10, fontweight="bold", color=F.INK, va="top")
        lines = textwrap.wrap(t, 100)
        fig.text(0.27, y, "\n".join(lines), fontsize=9.5, color="#333", va="top", linespacing=1.4)
        y -= 0.02 + 0.022 * len(lines)
    rows_t = []
    for lab in F.LABS:
        o, sp = F.PJ["mice"][lab], SEPS[lab]
        f = lambda s: "n/a" if s is None else "%.2f" % s
        rows_t.append([lab, str(sum(o["both"])), f(sp[0]),
                       ("DS2 only: %d" % o["final"][1]) if lab in F.DS1_RULE else "%d / %d" % tuple(o["final"]),
                       "%d + %d" % (o["ds3"], o["dsx"]) + (" + %d DS1" % F.DS1_RULE[lab] if F.DS1_RULE.get(lab) else ""),
                       f(sp[4])])
    ax = fig.add_axes([0.04, 0.01, 0.92, y - 0.03]); ax.axis("off")
    tb = ax.table(cellText=rows_t, colLabels=["Mouse", "DSs", "Old\nseparation", "Final\nDS1 / DS2", "Removed:\nDS3 + garbage\n(+ DS1s set aside)",
                                              "Final\nseparation"], loc="upper center", cellLoc="center")
    tb.auto_set_font_size(False); tb.set_fontsize(9.5); tb.scale(1, 1.4)
    for (i, j), c in tb.get_celld().items():
        if i == 0:
            c.set_height(c.get_height() * 2.5)
    for (i, j), c in tb.get_celld().items():
        if i == 0:
            c.set_text_props(fontweight="bold"); c.set_facecolor("#EEF2F7")
    pdf.savefig(fig); plt.close(fig)


if __name__ == "__main__":
    with PdfPages(os.path.join(OUT, "Final_Report_DS1_DS2%s.pdf" % F.SUF)) as pdf:
        cover(pdf)
        for lab in F.LABS:
            page(pdf, lab)
            print(lab, flush=True)
