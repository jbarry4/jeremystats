"""IED FORMS V 2 (12-18). The report: the same IEDs on the anatomy axis and on an axis built from the dentate V.

  python iv2_pages.py            -> Menus, etc/IED_Forms_V_121826/pages/*.pdf + .png
  python iv2_pages.py merge      -> the one PDF

Pages: 1 the ruler each recording got, 2 the same events on both axes, 3 PCA on both, 4 where the sinks are --
by mouse and by detector, 5 how it was made and what it cannot say.

Every aggregate says which mouse each event is from (colour) and whether Incisor found it (filled dot) or only
Doppler did (cross).
"""
import json
import os
import sys

OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\IED_Forms_V_121826"
NAME = "IED_Forms_V_121826.pdf"
ORDER = ["01_ruler", "02_both_axes", "03_pca", "04_sinks", "05_how"]
if len(sys.argv) > 1 and sys.argv[1] == "merge":
    import fitz
    doc = fitz.open()
    for p in ORDER:
        doc.insert_pdf(fitz.open(os.path.join(OUT, "pages", p + ".pdf")))
    doc.save(os.path.join(OUT, NAME))
    print("merged", len(ORDER), "pages ->", os.path.join(OUT, NAME))
    sys.exit(0)

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F  # noqa: E402

DATA = os.path.join(os.path.dirname(HERE), "data")
PAGES = os.path.join(OUT, "pages")
os.makedirs(PAGES, exist_ok=True)
Z = np.load(os.path.join(DATA, "iv1.npz"))
E = pd.read_pickle(os.path.join(DATA, "iv1_events.pkl"))
J = json.load(open(os.path.join(DATA, "iv1.json")))
AG, UG = Z["agrid"], Z["ugrid"]
AANA, AMATCH, UANA5 = Z["aana"], Z["amatch"], Z["uana5"]
PA, PU = Z["pa"], Z["pu"]
MARKS = J["marks"]
LABS = [l for l in J["labs"] if l in MARKS]
IED_PLUS = J["ied_plus"]
NI = int((E.kind == "IED").sum())
F.FOOTER = ("Interictal discharges of the DS story menu on a dentate-V depth axis \u00b7 %d IEDs, %d recordings "
            "\u00b7 exploratory, P values uncorrected \u00b7 2026-12-18" % (NI, E[E.kind == "IED"].lab.nunique()))
TX, TW = 5.58, 2.42
PX = [0.78, 3.18]                    # the two panel columns, 2.05 wide, left of the text column

# one colour per mouse, the five that carry the IEDs first
MCOL = {"m13": "#1f6f8b", "m28": "#b5651d", "m5": "#2a8c82", "m34": "#7a4fa3", "m3": "#a8326e",
        "m1": "#6b7280", "m26": "#9aa1ad", "m6": "#c3c8d0"}
REG = [(1, "CA1 pyr"), (2, "CA1 rad"), (3, "CA1 l-m"), (4, "OML"), (5, "MML"), (6, "GCL"), (7, "Hilus"),
       (8, "GCL"), (9, "MML"), (10, "OML")]
UTICK = [(-1.0, "\u22121.0"), (-0.5, "\u22120.5"), (0.0, "0"), (0.5, "0.5"), (1.0, "1.0"), (1.5, "1.5")]
C_INC, C_DOP = "#1f4e79", "#d98032"


def save(fig, name):
    F.finish(fig)
    fig.savefig(os.path.join(PAGES, name + ".png"), dpi=300)
    fig.savefig(os.path.join(PAGES, name + ".pdf"), dpi=600)
    plt.close(fig)
    print(name, flush=True)


def text_column(fig, y0, blocks, x=TX, w=TW):
    y = y0
    for h, t in blocks:
        # measured, not assumed: a heading that wraps to two lines used to be written over its own body
        y += F.put(fig, x, y, h, w, size=8.2, weight="bold") + 0.08
        y += F.put(fig, x, y, t, w, size=6.9, color="#333333", line=1.32) + 0.24
    return y


def mouse_key(fig, x, y, labs=None, ncol=None, markers=True):
    hs = [Line2D([], [], ls="", marker="o", ms=4, mfc=MCOL[l], mec="none", label=l)
          for l in (labs or LABS)]
    if markers:
        hs += [Line2D([], [], ls="", marker="o", ms=4, mfc="#444", mec="none", label="Incisor found it"),
               Line2D([], [], ls="", marker="x", ms=4.6, mec="#444", mew=1.0, label="only Doppler did")]
    W, H = fig.get_size_inches()
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(x / W, 1 - y / H),
               ncol=(ncol or min(len(hs), 6)), frameon=False, fontsize=6.0, handletextpad=0.3,
               columnspacing=0.85)


def depth_axis(ax, labels=True):
    ax.set_ylim(9.9, 3.3)
    for p, _ in REG:
        ax.axhline(p, color="#dfe2e8", lw=0.4, zorder=0)
    ax.axhline(7, color="#b9bfca", lw=0.6, zorder=0)
    ax.set_yticks([p for p, _ in REG])
    ax.set_yticklabels([n for _, n in REG] if labels else [""] * len(REG), fontsize=5.4)


def v_axis(ax, labels=True, lo=-1.05, hi=1.25):
    ax.set_ylim(hi, lo)
    for u, _ in UTICK:
        ax.axhline(u, color="#dfe2e8", lw=0.4, zorder=0)
    for u in (0.0, 1.0):
        ax.axhline(u, color="#8aa7c8", lw=0.7, zorder=0)
    ax.axhline(0.5, color="#e0c49a", lw=0.7, zorder=0)
    ax.set_yticks([u for u, _ in UTICK])
    ax.set_yticklabels([n for _, n in UTICK] if labels else [""] * len(UTICK), fontsize=5.4)
    if labels:
        for u, nm, col in ((0.0, "upper sink", "#1f4e79"), (0.5, "source", "#c2571a"),
                           (1.0, "lower sink", "#1f4e79")):
            ax.text(0.015, u - 0.03, nm, transform=ax.get_yaxis_transform(), fontsize=5.2, color=col,
                    ha="left", va="bottom", zorder=6)


def dots(ax, x, y, labs, inc, s=9, alpha=0.85, z=4):
    """One dot per event: colour = mouse, filled = Incisor found it, cross = only Doppler did."""
    labs, inc = np.asarray(labs), np.asarray(inc, object)
    for l in LABS:
        for want, mk, ss in ((True, "o", s), (False, "x", s * 1.25)):
            m = (labs == l) & (inc == want)
            if not m.any():
                continue
            if mk == "o":
                ax.scatter(np.asarray(x)[m], np.asarray(y)[m], s=ss, marker="o", color=MCOL[l],
                           linewidths=0, alpha=alpha, zorder=z, rasterized=True)
            else:
                ax.scatter(np.asarray(x)[m], np.asarray(y)[m], s=ss, marker="x", color=MCOL[l],
                           linewidths=0.75, alpha=alpha, zorder=z + 0.5, rasterized=True)


def heat(ax, M, grid, vmax=1.0, cmap="RdBu_r"):
    ax.imshow(M, aspect="auto", cmap=cmap, vmin=-vmax, vmax=vmax, origin="upper",
              extent=[0, M.shape[1], grid[-1], grid[0]], interpolation="nearest", rasterized=True)


# ======================================================================= page 1
def page_ruler():
    fig, y = F.page("Every recording gets its own ruler: the two blade sinks and the source between them",
                    "IED FORMS \u00b7 THE DENTATE V AS A DEPTH AXIS", 1)
    F.letter(fig, 0.4, y, "a", "One recording's mean dentate spike, and the three landmarks taken off it")
    y += 0.3
    lab = "m34"
    m = MARKS[lab]
    prof = np.asarray(m["mean_ds_csd"], float)
    xc = np.asarray(m["ana_contacts"], float)
    uc = np.asarray(m["u_contacts"], float)
    ax = F.axes_in(fig, PX[0], y, 2.05, 2.55)
    k = np.isfinite(xc)
    ax.plot(prof[k], xc[k], color=F.INK, lw=0.9)
    ax.axvline(0, color="#c3c8d0", lw=0.5)
    ax.fill_betweenx(xc[k], 0, np.minimum(prof[k], 0), color="#2f6db5", alpha=0.22, lw=0)
    ax.fill_betweenx(xc[k], 0, np.maximum(prof[k], 0), color="#d62728", alpha=0.16, lw=0)
    for v, c, nm in ((m["U_ana"], "#1f4e79", "upper sink"), (m["S_ana"], "#c2571a", "source"),
                     (m["L_ana"], "#1f4e79", "lower sink")):
        if v is None:
            continue
        ax.axhline(v, color=c, lw=0.9, ls="--")
        ax.text(0.985, v - 0.07, nm, transform=ax.get_yaxis_transform(), fontsize=5.2, color=c, ha="right",
                va="bottom")
    depth_axis(ax)
    ax.set_xlim(-1.1, 1.1)
    ax.set_xlabel("mean DS current source density (share of its largest)", fontsize=6.0)
    ax.tick_params(labelsize=5.4)
    ax.set_title("%s, on the anatomy axis" % lab, fontsize=6.6, color=F.INK, pad=3)

    ax2 = F.axes_in(fig, PX[1], y, 2.05, 2.55)
    ku = np.isfinite(uc) & np.isfinite(xc)
    ax2.plot(prof[ku], uc[ku], color=F.INK, lw=0.9)
    ax2.axvline(0, color="#c3c8d0", lw=0.5)
    ax2.fill_betweenx(uc[ku], 0, np.minimum(prof[ku], 0), color="#2f6db5", alpha=0.22, lw=0)
    ax2.fill_betweenx(uc[ku], 0, np.maximum(prof[ku], 0), color="#d62728", alpha=0.16, lw=0)
    v_axis(ax2)
    ax2.set_xlim(-1.1, 1.1)
    ax2.set_xlabel("the same trace, warped so the landmarks land on 0, 0.5 and 1", fontsize=6.0)
    ax2.tick_params(labelsize=5.4)
    ax2.set_title("%s, on the V axis" % lab, fontsize=6.6, color=F.INK, pad=3)
    y += 2.55 + 0.52

    F.letter(fig, 0.4, y, "b", "All %d recordings' mean dentate spikes, before and after" % len(LABS))
    y += 0.3
    for col, (grid, which, ttl, axfn) in enumerate(
            [(AG, "ana", "anatomy axis", depth_axis), (UG, "u", "V axis", v_axis)]):
        ax = F.axes_in(fig, PX[col], y, 2.05, 2.50)
        for lab in LABS:
            m = MARKS[lab]
            prof = np.asarray(m["mean_ds_csd"], float)
            x = np.asarray(m["ana_contacts" if which == "ana" else "u_contacts"], float)
            k = np.isfinite(x) & np.isfinite(prof)
            o = np.argsort(x[k])
            ax.plot(prof[k][o], x[k][o], color=MCOL[lab], lw=0.8,
                    alpha=0.95 if lab in IED_PLUS else 0.45)
        ax.axvline(0, color="#c3c8d0", lw=0.5)
        axfn(ax, labels=(col == 0))
        ax.set_xlim(-1.1, 1.1)
        ax.tick_params(labelsize=5.4)
        ax.set_title(ttl, fontsize=6.6, color=F.INK, pad=3)
        ax.set_xlabel("mean DS CSD (share of largest)", fontsize=6.0)
    y += 2.50 + 0.52

    F.letter(fig, 0.4, y, "c", "What each recording's ruler is")
    y += 0.30
    # drawn straight on the page in inches: a table is not data, and an axes would have its own opinion
    W, H = fig.get_size_inches()

    def cell(x, yy, s, size=6.0, color=F.INK, weight="normal"):
        fig.text(x / W, 1 - yy / H, s, fontsize=size, color=color, weight=weight, va="top", ha="left")
    hdr = ["", "blade gap", "DS showing", "source", "upper sink", "lower sink"]
    sub = ["", "(\u00b5m)", "the V", "knot", "vs upper MML", "vs lower MML"]
    xs = [PX[0] + d for d in (0.0, 0.62, 1.42, 2.28, 2.90, 3.80)]
    for xx, h, s in zip(xs, hdr, sub):
        cell(xx, y, h, 6.0, F.INK, "bold")
        cell(xx, y + 0.115, s, 5.4, F.SOFT)
    for i, lab in enumerate(LABS):
        m, g = MARKS[lab], J["label_gap"][lab]
        yy = y + 0.30 + i * 0.137
        cell(xs[0], yy, lab, 6.0, MCOL[lab], "bold")
        cell(xs[1], yy, "%.0f" % m["blade_um"])
        cell(xs[2], yy, "%d of %d" % (m["n_ds_with_V"], m["n_ds"]))
        cell(xs[3], yy, "yes" if m["S"] is not None else "\u2014",
             color=F.INK if m["S"] is not None else F.FAINT)
        for xx, v in ((xs[4], g["upper_vs_MML1"]), (xs[5], g["lower_vs_MML2"])):
            cell(xx, yy, "%+.2f" % v, color=F.C_POS if abs(v) > 0.6 else F.INK)
    fig.text(PX[0] / W, 1 - (y + 0.30 + len(LABS) * 0.137 + 0.08) / H,
             "pink: the recording's own dentate spike puts that sink more than 0.6 of a layer from where the "
             "labels say it belongs", fontsize=5.4, color=F.SOFT, va="top", ha="left")

    text_column(fig, 1.02, [
        ("The ruler",
         "A dentate spike's current source density is a V: a sink in the upper blade's molecular layer, the "
         "granule cells' return source between the blades, a sink in the lower blade. Those three are found on "
         "each of a recording's sampled dentate spikes by the lab's own recipe (backend/sextant/evidence.py, "
         "dentate_pattern), and the recording's ruler is their MEDIAN. The depth axis is then the piecewise-"
         "linear map that puts the upper sink at 0, the source at 0.5 and the lower sink at 1, running on "
         "linearly past both ends."),
        ("One warp per recording",
         "The landmarks come from the recording's dentate spikes, and every event of that recording \u2014 DS, "
         "borderline transient and IED alike \u2014 is warped by the same map. Warping each event onto its own "
         "sinks would assume the answer: a discharge whose sinks were in the wrong place would be stretched "
         "until they were not."),
        ("Why it is needed",
         "The gap between the blades runs from %.0f to %.0f \u00b5m across these eight recordings \u2014 a factor "
         "of %.1f. On an axis made of layer labels, that difference is still in the data, and any average over "
         "mice is partly an average over probe geometry. %d of 8 recordings also put their own lower-blade sink "
         "on the granule layer the labels call GCL2, nearly a whole layer inward of the molecular layer where a "
         "DS2's sink belongs (column 6, pink). Nobody has an expert-labelled benchmark for these recordings, so "
         "that is a disagreement rather than a correction \u2014 and on the V axis it cannot arise, because the "
         "sink IS the coordinate."
         % (min(m["blade_um"] for m in MARKS.values()), max(m["blade_um"] for m in MARKS.values()),
            max(m["blade_um"] for m in MARKS.values()) / min(m["blade_um"] for m in MARKS.values()),
            sum(1 for g in J["label_gap"].values() if g["lower_vs_MML2"] < -0.6))),
        ("Where the middle knot is dropped",
         "Two recordings (m28, m5) have no source properly between their sinks \u2014 the largest one sits at "
         "85% and 20% of the way down \u2014 so their axis is the two sinks alone, which is the same map with "
         "one knot instead of two. Column 4 says which."),
    ])
    save(fig, "01_ruler")


# ======================================================================= page 2
def page_both_axes():
    fig, y = F.page("The same %d discharges, drawn on both axes" % NI,
                    "IED FORMS \u00b7 ANATOMY AGAINST THE V", 2)
    ied = (E.kind == "IED").to_numpy()
    order = np.lexsort((E.t.to_numpy()[ied], np.array([LABS.index(l) for l in E.lab[ied]])))
    labs = E.lab.to_numpy()[ied][order]
    inc = E.inc.to_numpy()[ied][order]

    F.letter(fig, 0.4, y, "a", "Every IED's own profile, sorted by mouse")
    y += 0.3
    for col, (M, grid, win, ttl, axfn) in enumerate(
            [(PA[ied][order], AG, AANA, "anatomy axis", depth_axis),
             (PU[ied][order], UG, UANA5, "V axis", v_axis)]):
        fig.text((PX[col] + 1.02) / 8.5, 1 - (y - 0.05) / 11, ttl, fontsize=6.6, color=F.INK, ha="center",
                 va="bottom")
        ax = F.axes_in(fig, PX[col], y + 0.20, 2.05, 2.35)
        heat(ax, M.T, grid)
        axfn(ax)
        ax.set_xlim(0, M.shape[0])
        ax.set_xlabel("every IED, sorted by mouse then time", fontsize=6.0)
        ax.tick_params(labelsize=5.4)
        # the mouse bar above, and a tick under each Doppler-only one
        bar = F.axes_in(fig, PX[col], y + 0.04, 2.05, 0.10)
        for i, l in enumerate(labs):
            bar.add_patch(plt.Rectangle((i, 0), 1, 1, color=MCOL[l], lw=0))
        for i, v in enumerate(inc):
            if not v:
                bar.plot([i + 0.5], [0.5], marker="|", ms=3.0, color="#111111", mew=0.6)
        bar.set_xlim(0, len(labs))
        bar.set_ylim(0, 1)
        bar.axis("off")
        if col == 0:
            bar.text(-0.012, 0.5, "mouse", transform=bar.transAxes, fontsize=5.4, color=F.SOFT, ha="right",
                     va="center")
    y += 0.20 + 2.35 + 0.44
    fig.text(PX[0] / 8.5, 1 - y / 11, "black ticks in the mouse bar: the %d IEDs only Doppler found"
             % sum(1 for v in inc if not v), fontsize=5.6, color=F.SOFT, va="top")
    y += 0.34

    F.letter(fig, 0.4, y, "b", "Each mouse's average IED, laid over the others")
    y += 0.32
    for col, (M, grid, ttl, axfn) in enumerate([(PA, AG, "anatomy axis", depth_axis),
                                                (PU, UG, "V axis", v_axis)]):
        ax = F.axes_in(fig, PX[col], y, 2.05, 2.35)
        for lab in LABS:
            s = ied & (E.lab == lab).to_numpy()
            if s.sum() < 3:
                continue
            p = np.nanmean(M[s], axis=0)
            k = np.isfinite(p)
            ax.plot(p[k], grid[k], color=MCOL[lab], lw=1.0, label=lab)
        ax.axvline(0, color="#c3c8d0", lw=0.5)
        axfn(ax)
        ax.set_xlim(-1.05, 1.05)
        ax.set_xlabel("mean IED CSD (share of each event's largest)", fontsize=6.0)
        ax.tick_params(labelsize=5.4)
        ax.set_title(ttl, fontsize=6.6, color=F.INK, pad=3)
    y += 2.35 + 0.46
    mouse_key(fig, PX[0], y, labs=[l for l in IED_PLUS if (ied & (E.lab == l).to_numpy()).sum() >= 3],
              markers=False)
    y += 0.30

    text_column(fig, 1.02, [
        ("What changes",
         "Nothing about the events. The same %d discharges, the same current source densities, read onto two "
         "different depth axes. On the left each mouse's sinks land wherever its layer labels put them; on the "
         "right every recording's upper sink is at 0 and its lower sink at 1 by construction, so what is left "
         "to see is the SHAPE of the discharge rather than the geometry of the probe." % NI),
        ("The two blades line up, and that is the point",
         "In panel b the five IED-carrying mice's average discharges are four different pictures on the left "
         "and nearly one picture on the right. The sinks were never in different places physiologically \u2014 "
         "they were in different places on an axis made of labels."),
        ("What it does not fix",
         "The V axis scales distance by the gap between the blades, so it is a dentate ruler and only that. One "
         "fixed anatomical place drifts as soon as it is outside the dentate: CA1 pyramidale sits at u %+.2f in "
         "one of these recordings and u %+.2f in another. That is why the stretch every recording shares stops "
         "at u %+.2f and the panels above are cut there. CA1 questions belong on the anatomy axis; the sinks "
         "belong on this one."
         % (max(J["ca1_u"].values()), min(J["ca1_u"].values()), J["u_window_ied_plus"][0])),
    ])
    save(fig, "02_both_axes")


# ======================================================================= page 3
def page_pca():
    ms = J["mouse_structure"]
    fig, y = F.page("PCA on both axes: the V axis takes out a third of what was just \u201cwhich mouse\u201d",
                    "IED FORMS \u00b7 THE SHAPE SPACE", 3)
    ied = (E.kind == "IED").to_numpy()
    sets = [("A", Z["a_scores"], Z["a_evr"], Z["a_comps"], AG, AANA, "anatomy axis, 1.0\u20139.6", depth_axis),
            ("A*", Z["a2_scores"], Z["a2_evr"], Z["a2_comps"], AG, AMATCH, "anatomy axis, the V's tissue",
             depth_axis),
            ("B", Z["b_scores"], Z["b_evr"], Z["b_comps"], UG, UANA5, "V axis", v_axis)]

    F.letter(fig, 0.4, y, "a", "PC1 against PC2, one dot per IED \u2014 colour is the mouse")
    y += 0.3
    for i, (nm, S, evr, comps, grid, win, ttl, axfn) in enumerate(sets):
        ax = F.axes_in(fig, 0.78 + i * 1.58, y, 1.36, 1.36)
        s = ied & np.isfinite(S[:, 0])
        dots(ax, S[s, 0], S[s, 1], E.lab.to_numpy()[s], E.inc.to_numpy()[s], s=7)
        ax.axhline(0, color="#e6e8ec", lw=0.5, zorder=0)
        ax.axvline(0, color="#e6e8ec", lw=0.5, zorder=0)
        ax.set_xlabel("PC1  (%.0f%%)" % (100 * evr[0]), fontsize=6.0)
        if i == 0:
            ax.set_ylabel("PC2", fontsize=6.0)
        ax.tick_params(labelsize=5.2)
        ax.set_title("%s  %s" % (nm, ttl), fontsize=6.4, color=F.INK, pad=3)
    y += 1.36 + 0.46
    mouse_key(fig, 0.78, y, labs=IED_PLUS + [l for l in LABS if l not in IED_PLUS], ncol=6)
    y += 0.52

    F.letter(fig, 0.4, y, "b", "What PC1 and PC2 are: the shapes they add to the average")
    y += 0.32
    for i, (nm, S, evr, comps, grid, win, ttl, axfn) in enumerate(sets):
        ax = F.axes_in(fig, 0.78 + i * 1.58, y, 1.36, 1.72)
        g = grid[win]
        for c, col, lw in ((0, "#1f4e79", 1.0), (1, "#d98032", 1.0)):
            ax.plot(comps[c], g, color=col, lw=lw, label="PC%d (%.0f%%)" % (c + 1, 100 * evr[c]))
        ax.axvline(0, color="#c3c8d0", lw=0.5)
        # A and A* share the anatomy labels, so only the first carries them; B is a different axis and
        # must carry its own, or it would be read against the panel to its left
        axfn(ax, labels=(i != 1))
        ax.set_ylim(g.max(), g.min())
        ax.tick_params(labelsize=5.2)
        ax.legend(fontsize=5.2, frameon=False, loc="lower right", handlelength=1.0, labelspacing=0.2)
        ax.set_xlabel("loading", fontsize=6.0)
    y += 1.72 + 0.52

    F.letter(fig, 0.4, y, "c", "How much of the cloud is only which mouse it came from")
    y += 0.34
    ax = F.axes_in(fig, 0.95, y, 1.60, 1.30)
    names = ["A\nanatomy", "A*\nsame tissue", "B\nthe V"]
    keys = ["A", "A2", "B"]
    sil = [ms[k]["silhouette"] for k in keys]
    r2 = [ms[k]["r2_between_mice"] for k in keys]
    xx = np.arange(3)
    ax.bar(xx - 0.19, sil, 0.36, color="#8aa7c8", lw=0, label="silhouette on mouse")
    ax.bar(xx + 0.19, r2, 0.36, color="#c2571a", lw=0, label="between-mouse R\u00b2")
    for k, (a, b) in enumerate(zip(sil, r2)):
        ax.text(k - 0.19, a + 0.015, "%.2f" % a, fontsize=5.4, ha="center", color=F.INK)
        ax.text(k + 0.19, b + 0.015, "%.2f" % b, fontsize=5.4, ha="center", color=F.INK)
    ax.axhline(ms["B"]["r2_null_median"], color=F.FAINT, lw=0.7, ls="--")
    ax.text(2.46, ms["B"]["r2_null_median"] + 0.015, "shuffled", fontsize=5.2, color=F.FAINT, ha="right")
    ax.set_xticks(xx)
    ax.set_xticklabels(names, fontsize=5.6)
    ax.set_ylim(0, 0.98)
    ax.set_ylabel("lower is better", fontsize=6.0)
    ax.tick_params(labelsize=5.4)
    ax.legend(fontsize=5.4, frameon=False, loc="upper left", handlelength=1.0,
              bbox_to_anchor=(0.0, 1.17), ncol=2, columnspacing=0.8, handletextpad=0.4)

    ax2 = F.axes_in(fig, 3.05, y, 1.55, 1.30)
    for i, (nm, S, evr, comps, grid, win, ttl, axfn) in enumerate(sets):
        ax2.plot(np.arange(1, len(evr) + 1), 100 * np.cumsum(evr), marker="o", ms=2.4, lw=0.9,
                 color=["#8aa7c8", "#1f4e79", "#c2571a"][i], label=nm)
    ax2.axhline(90, color=F.FAINT, lw=0.7, ls="--")
    ax2.set_xlabel("principal components", fontsize=6.0)
    ax2.set_ylabel("variance explained (%)", fontsize=6.0)
    ax2.set_ylim(0, 102)
    ax2.tick_params(labelsize=5.4)
    ax2.legend(fontsize=5.4, frameon=False, loc="lower right", handlelength=1.0)
    y += 1.40

    text_column(fig, 1.02, [
        ("The one number that matters",
         "If the V axis has taken the probe's geometry out, the IED cloud should be less organised by WHICH "
         "MOUSE an event came from. Measured two ways over the components holding 90%% of the variance: the "
         "silhouette on the mouse labels (1 = each mouse its own island) and the between-mouse share of the sum "
         "of squares, against %d shuffles of those labels. On the same stretch of tissue, silhouette falls from "
         "%.2f to %.2f and R\u00b2 from %.2f to %.2f."
         % (5000, ms["A2"]["silhouette"], ms["B"]["silhouette"], ms["A2"]["r2_between_mice"],
            ms["B"]["r2_between_mice"])),
        ("And the honest half of it",
         "Both are still far above the %.2f a shuffle gives, on either axis (P %.4f). Which mouse an IED came "
         "from remains the largest thing in this space. The V axis removes some of that \u2014 about a third of "
         "the mouse variance by R\u00b2 \u2014 and it is not an answer to it. With five recordings carrying "
         "almost every discharge, a cluster in this space is still at risk of being a mouse."
         % (ms["B"]["r2_null_median"], ms["B"]["r2_p"])),
        ("Reading the components",
         "Each PCA is fitted on the IEDs alone, so dentate spikes and borderline transients do not shape the "
         "space. A is the window the first report used, A* is the same axis cut to the tissue the V axis "
         "covers, so A* and B are the fair pair. PC1 on the V axis is a single-sign shift of weight between the "
         "two blades; on the anatomy axis PC1 and PC2 are partly spent on where the sinks happen to sit."),
    ])
    save(fig, "03_pca")


# ======================================================================= page 4
def page_sinks():
    fig, y = F.page("Where the sinks sit, once every recording is on its own V",
                    "IED FORMS \u00b7 THE ANSWER, BY MOUSE AND BY DETECTOR", 4)
    I = E[E.kind == "IED"]
    D = E[E.kind == "DS"]

    F.letter(fig, 0.4, y, "a", "Each discharge's two sinks, against the places its own recording's "
                               "dentate spikes put theirs")
    y += 0.32
    ax = F.axes_in(fig, PX[0], y, 2.25, 2.35)
    ax.scatter(D.u_up, D.u_lo, s=4, color="#c9ccd3", alpha=0.6, lw=0, zorder=2, rasterized=True)
    dots(ax, I.u_up, I.u_lo, I.lab, I.inc, s=11)
    ax.axvline(0, color="#8aa7c8", lw=0.7, zorder=1)
    ax.axhline(1, color="#8aa7c8", lw=0.7, zorder=1)
    ax.set_xlim(-0.45, 0.45)
    ax.set_ylim(0.6, 1.45)
    ax.set_xlabel("upper blade's sink  (0 = where this recording's DSs put it)", fontsize=6.0)
    ax.set_ylabel("lower blade's sink  (1 = the same)", fontsize=6.0)
    ax.tick_params(labelsize=5.4)
    ax.text(0.02, 1.02, "gray: this set's dentate spikes", transform=ax.transAxes, fontsize=5.4, color=F.SOFT,
            va="bottom")

    ax2 = F.axes_in(fig, 3.38, y, 1.62, 2.35)
    rows = []
    for lab in IED_PLUS:
        a = I[I.lab == lab]
        b = D[D.lab == lab]
        if len(a) < 3:
            continue
        rows.append((lab, a, b))
    for i, (lab, a, b) in enumerate(rows):
        for j, col in enumerate(("u_up", "u_lo")):
            base = 1.0 if col == "u_lo" else 0.0
            yy = i * 2 + j * 0.42
            v = a[col].dropna() - base
            w = b[col].dropna() - base
            ax2.plot([np.nanmedian(w)], [yy], marker="|", ms=7, color="#9aa1ad", mew=1.1, zorder=3)
            ax2.plot([np.nanmedian(v)], [yy], marker="o", ms=3.4, color=MCOL[lab], zorder=4)
            ax2.plot([np.nanpercentile(v, 25), np.nanpercentile(v, 75)], [yy, yy], color=MCOL[lab], lw=1.0,
                     zorder=3, alpha=0.8)
            ax2.text(-0.33, yy, "%s %s" % (lab, "lower" if col == "u_lo" else "upper"), fontsize=5.2,
                     color=MCOL[lab], ha="left", va="center")
    ax2.axvline(0, color="#8aa7c8", lw=0.8)
    ax2.set_xlim(-0.35, 0.35)
    ax2.set_ylim(-0.6, len(rows) * 2 - 1.0)
    ax2.set_yticks([])
    ax2.set_xlabel("IED sink minus its own DS sink (blade units)", fontsize=6.0)
    ax2.tick_params(labelsize=5.4)
    ax2.set_title("gray tick: the DSs' own median", fontsize=5.8, color=F.SOFT, pad=3)
    y += 2.35 + 0.46
    mouse_key(fig, PX[0], y, labs=IED_PLUS, ncol=4)
    y += 0.58

    F.letter(fig, 0.4, y, "b", "What the discharges Incisor missed look like \u2014 and why that is a "
                               "question about m28")
    y += 0.32
    det = J["by_detector"]
    ax3 = F.axes_in(fig, PX[0], y, 1.85, 2.05)
    groups = [("Incisor\nfound it", I[I.inc == True], C_INC), ("only Doppler\nfound it", I[I.inc == False], C_DOP)]
    for k, (nm, q, col) in enumerate(groups):
        for j, (flag, off) in enumerate((("both_blades", -0.18), ("has_ca1", 0.18))):
            v = 100.0 * q[flag].mean()
            ax3.bar(k + off, v, 0.33, color=col, alpha=1.0 if flag == "both_blades" else 0.55, lw=0)
            ax3.text(k + off, v + 1.6, "%.0f%%" % v, fontsize=5.6, ha="center", color=F.INK)
    ax3.set_xticks([0, 1])
    ax3.set_xticklabels([g[0] for g in groups], fontsize=5.8)
    ax3.set_ylim(0, 118)
    ax3.set_ylabel("share of IEDs (%)", fontsize=6.0)
    ax3.tick_params(labelsize=5.4)
    ax3.text(0.5, 1.055, "left bar: a sink in each blade      right bar: a sink in CA1 as well",
             transform=ax3.transAxes, fontsize=5.4, color=F.SOFT, ha="center", va="bottom")
    ax3.text(0.5, 0.955, "all mice pooled: Fisher %s" % F.pstr(det["has_ca1"]["p"]), transform=ax3.transAxes,
             fontsize=5.6, color=F.C_POS, ha="center", va="top")

    ax4 = F.axes_in(fig, 3.20, y, 1.80, 2.05)
    labs2 = [l for l in IED_PLUS if (I.lab == l).sum() >= 5]
    w = 0.36
    for k, lab in enumerate(labs2):
        q = I[I.lab == lab]
        for j, (want, col) in enumerate(((True, C_INC), (False, C_DOP))):
            s = q[q.inc == want]
            if not len(s):
                continue
            v = 100.0 * s.has_ca1.mean()
            ax4.bar(k + (j - 0.5) * w, v, w * 0.9, color=col, lw=0)
            ax4.text(k + (j - 0.5) * w, v + 1.6, "%d" % len(s), fontsize=5.0, ha="center", color=F.SOFT)
    ax4.set_xticks(range(len(labs2)))
    ax4.set_xticklabels(labs2, fontsize=5.8)
    # m3's four and three discharges are all CA1, so this axis has to reach 100 -- at 70 their bars were cut
    # off at the frame and their counts floated off the panel
    ax4.set_yticks([0, 20, 40, 60, 80, 100])
    ax4.set_ylim(0, 116)
    ax4.set_ylabel("IEDs with a CA1 sink (%)", fontsize=6.0)
    ax4.tick_params(labelsize=5.4)
    ax4.text(0.5, 1.055, "the same split, mouse by mouse (n above each bar)", transform=ax4.transAxes,
             fontsize=5.4, color=F.SOFT, ha="center", va="bottom")
    ax4.text(0.5, 0.955, "within m28 alone: Fisher %s" % F.pstr(det["has_ca1_m28"]["p"]),
             transform=ax4.transAxes, fontsize=5.6, color=F.SOFT, ha="center", va="top")
    y += 2.05 + 0.40

    ps = J["paired_shifts"]
    text_column(fig, 1.02, [
        ("The sinks are in the dentate spike's own places",
         "On the V axis an IED's upper sink sits at %+.2f and its lower at %+.2f (medians over %d discharges), "
         "against 0 and 1 for the recording that produced it. Within each recording the shift between its IEDs "
         "and its own dentate spikes is zero at the grid's resolution (0.02 of a blade gap, about 6 \u00b5m) in "
         "%d of 5 recordings for the upper blade and %d of 5 for the lower. %.0f%% of discharges have a sink in "
         "each blade."
         % (I.u_up.median(), I.u_lo.median(), len(I),
            5 - ps["V_upper"]["n_nonzero"], 5 - ps["V_lower"]["n_nonzero"], 100 * I.both_blades.mean())),
        ("The pooled number said something else",
         "Pooled across mice on the anatomy axis, the IEDs' lower sink sits %+.2f of a layer from the dentate "
         "spikes' \u2014 the first report's \u201ca third of a layer inward\u201d. That difference is "
         "composition: the IEDs come from five recordings in very unequal numbers (m28 56, m3 7) while the "
         "dentate spikes are 80 from each of eight, and four of those recordings put their own lower sink a "
         "layer inward of the other four. Within a recording there is nothing there, on either axis."
         % ps["anatomy_lower"]["pooled_shift"]),
        ("Incisor, Doppler, and m28",
         "Pooled, the %d discharges only Doppler found are more likely to carry a CA1 sink than the %d Incisor "
         "found: %.0f%% against %.0f%% (Fisher %s). But %d of those %d are m28's, and m28's discharges involve "
         "CA1 far more than the rest whichever detector found them \u2014 within m28 the same comparison is "
         "%.0f%% against %.0f%% (Fisher %s). So this is mostly a fact about which mouse Incisor missed, not "
         "about what Incisor misses."
         % (int((~I.inc).sum()), int(I.inc.sum()), 100 * I[~I.inc].has_ca1.mean(),
            100 * I[I.inc].has_ca1.mean(), F.pstr(det["has_ca1"]["p"]),
            int(((~I.inc) & (I.lab == "m28")).sum()), int((~I.inc).sum()),
            100 * I[(~I.inc) & (I.lab == "m28")].has_ca1.mean(),
            100 * I[I.inc & (I.lab == "m28")].has_ca1.mean(), F.pstr(det["has_ca1_m28"]["p"]))),
    ])
    save(fig, "04_sinks")


# ======================================================================= page 5
def page_how():
    fig, y = F.page("How it was made, and what it cannot say", "IED FORMS \u00b7 METHOD", 5)
    blocks = [
        ("The events",
         "The %d IED-class events of the PTEN baseline Halo run (6fa7fef7b7a3 v5), with every borderline "
         "transient of the same recordings and 80 dentate spikes per recording drawn evenly through the session "
         "to stand for \u201can ordinary dentate spike here\u201d. Read back through Jarvis's X-ray reader at "
         "2 kHz, \u00b1100 ms, every contact, 5\u2013100 Hz with the mains notched, each window centred on the "
         "event's own DS-band |CSD| peak within \u00b120 ms of its stamp (the story menu's own settings). The "
         "current source density is the second difference across contacts with bad contacts interpolated first, "
         "averaged over \u00b13 ms of that peak, and each event is divided by its own largest |CSD| \u2014 so "
         "every question here is about WHERE the current is, never how much."
         % NI),
        ("The two axes",
         "ANATOMY: StrataScope's label for each contact, spread evenly inside each label's run, CA1 oriens 0 to "
         "the lower blade's outer molecular layer 10. THE V: the piecewise-linear map that puts the recording's "
         "own upper blade sink at 0, the source between the blades at 0.5 and the lower blade sink at 1, taken "
         "as the median of the landmarks found on each of its 80 sampled dentate spikes by "
         "backend/sextant/evidence.py's recipe. Where the largest source between the sinks is not properly "
         "between them (m28 at 85%, m5 at 20% of the way down) the middle knot is dropped and the axis is the "
         "two sinks. Profiles are read onto a 0.05-unit grid (anatomy) or a 0.02-blade grid (V)."),
        ("Which detector found each one",
         "From pv0_origins.py, which recovers every pooled event's origin by running each recording's "
         "Confluence again on the two detector sets the pool records and checking the result against the counts "
         "the pool itself recorded. All %d events here are placed. \u201cIncisor found it\u201d means Incisor "
         "alone or both detectors; \u201conly Doppler\u201d means Doppler (method Storm) alone."
         % len(E)),
        ("What this cannot say",
         "It cannot say there are kinds of IED. Five recordings carry %d of the %d discharges and the mouse is "
         "still the biggest thing in the space on either axis, so any cluster found here would have to be shown "
         "not to be a mouse first. It cannot settle the layer labels: the recording's own dentate spike and the "
         "hand-placed labels disagree about the lower blade in %d of 8 recordings, and with no expert-labelled "
         "benchmark for these recordings there is nothing here that says which is right \u2014 only that an "
         "average taken across mice on the label axis is averaging over that disagreement. It cannot say "
         "anything about CA1 on the V axis, which is a dentate ruler. And the CA1 difference between the "
         "detectors is confounded with m28, as page 4 says."
         % (int(E[E.kind == "IED"].lab.isin(IED_PLUS).sum()), NI,
            sum(1 for g in J["label_gap"].values() if g["lower_vs_MML2"] < -0.6))),
        ("Exploratory",
         "Raw P values, no correction for multiple comparisons, each test named where it is used: Fisher exact "
         "for the detector splits, Mann-Whitney for two groups of events, Hodges-Lehmann shifts within each "
         "recording for the sink positions, and a label-shuffling permutation for the between-mouse share of "
         "the variance. Nothing here is a confirmatory test."),
        ("The code",
         "iv1_vaxis.py builds both axes, both PCAs and the statistics; iv2_pages.py draws these pages. They "
         "read the windows ie1_reads.py pulled and pv_origins.csv, and open no recording of their own. "
         "Tool development/IED Forms/code."),
    ]
    y2 = y + 0.1
    half = 3
    y_left = text_column(fig, y2, blocks[:half], x=0.5, w=3.55)
    text_column(fig, y2, blocks[half:], x=4.45, w=3.55)
    save(fig, "05_how")


page_ruler()
page_both_axes()
page_pca()
page_sinks()
page_how()
print("\nnow:  python iv2_pages.py merge")
