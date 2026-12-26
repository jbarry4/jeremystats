"""STEP 8. One page per recording: what has to come out of an IED to leave the DS underneath it?

  python step8_figure.py m28 m1604      -> out/Underlying_<lab>.png / .pdf
"""
import json
import os
import sys
import textwrap

import fitz
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LogNorm  # noqa: E402
from matplotlib.gridspec import GridSpec  # noqa: E402
from scipy import stats  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "out")
SX = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\Sextant_112826"
PAGES = {"m28": ("Sextant_PTEN_112826.pdf", 22, "PTEN m28, session 2 (2024-06-18), 20% PTEN knockout"),
         "m1604": ("Sextant_KCNT1_112826.pdf", 12, "KCNT1 m1604, session 2 (2026-06-29), Hom")}
CC = {"DS": "#E07B00", "DSbig": "#A65A00", "BT": "#8E44AD", "IED": "#D62728", "base": "#9A9A9A"}
NAME = {"DS": "DS\n(held out)", "DSbig": "largest\nquarter\nof DSs", "BT": "BT", "IED": "IED"}
LAYER_C = {"oml": "#F7D2BD", "mml": "#F6C9CE", "iml": "#FBE4E6", "gcl": "#D8E8C8", "hil": "#FFF1B8", "slm": "#E6E0F2"}
PLAIN = {"ca1so": "CA1 oriens", "ca1sp": "CA1 cell layer", "ca1sr": "CA1 radiatum", "ca1slm": "CA1 lac.-mol.",
         "oml1": "upper outer mol.", "mml1": "upper middle mol.", "iml1": "upper inner mol.", "gcl1": "upper granule",
         "hil": "hilus", "gcl2": "lower granule", "iml2": "lower inner mol.", "mml2": "lower middle mol.",
         "oml2": "lower outer mol.", "th": "thalamus", "brain": "below", "wm": "white matter", "alv": "alveus"}
BHEAD = {
    "m28": "B   An IED = a large DS2 + a burst of fast activity centered on the granule cells. The slow leftover is small, "
           "about what the largest DSs leave (one scale per kind; CSD sinks red)",
    "m1604": "B   An IED = a large DS2 + a burst of fast activity centered on the granule cells + a late slow piece at the "
             "granule cell layers and hilus that the largest DSs do not have (one scale per kind; CSD sinks red)"}
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})


def ticks(ax, layers, show=True):
    runs, s = [], 0
    for i in range(1, 65):
        if i == 64 or layers[i] != layers[s]:
            runs.append((s, i - 1, layers[s])); s = i
    ax.set_yticks([(a + b) / 2 + 1 for a, b, _ in runs])
    ax.set_yticklabels([PLAIN.get(l, l) for *_, l in runs] if show else [], fontsize=6.5)
    ax.set_ylim(64.5, 0.5)


def stars(p):
    return "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else "n.s."


def brackets(ax, pairs, ymax, step, log=False):
    y = ymax + step * 0.6 if not log else ymax * 10 ** (step * 0.6)
    for x1, x2, p in pairs:
        up = (y + step * 0.25) if not log else y * 10 ** (step * 0.25)
        ax.plot([x1, x1, x2, x2], [y, up, up, y], color="k", lw=0.8)
        ax.text((x1 + x2) / 2, (y + step * 0.45) if not log else y * 10 ** (step * 0.45), stars(p), ha="center",
                va="bottom", fontsize=9)
        y = (y + step * 1.3) if not log else y * 10 ** (step * 1.3)
    return y


def strip(ax, vals, keys, rng):
    top = -np.inf
    for j, (k, v) in enumerate(zip(keys, vals)):
        v = np.asarray(v, float)
        v = v[np.isfinite(v)]
        ax.scatter(j + rng.uniform(-0.18, 0.18, v.size), v, s=7, color=CC[k], alpha=0.55, lw=0)
        ax.plot([j - 0.3, j + 0.3], [np.median(v)] * 2, color="k", lw=1.6)
        top = max(top, v.max())
    ax.set_xticks(range(len(keys)))
    ax.set_xticklabels([NAME[k] + "\nn=%d" % len(v) for k, v in zip(keys, vals)], fontsize=7)
    ax.set_xlim(-0.6, len(keys) - 0.4)
    return top


def head(ax, letter, text, width):
    ax.set_title(letter + "   " + "\n".join(textwrap.wrap(text, width)), loc="left", fontsize=10, fontweight="bold")


def mw(a, b):
    return float(stats.mannwhitneyu(a, b).pvalue)


for lab in sys.argv[1:]:
    S = json.load(open(os.path.join(D, lab + "_underlying.json")))
    Z = np.load(os.path.join(D, lab + "_underlying.npz"), allow_pickle=True)
    I = json.load(open(os.path.join(D, lab + "_ica.json")))
    role, t2, layers, hip = Z["role"], Z["t2"], list(Z["layers"]), Z["hip"]
    g = {"DS": np.isin(role, ["DS1", "DS2", "DS3"]), "BT": role == "BT", "IED": role == "IED"}
    g["DSbig"] = Z["dsbig"]
    rng = np.random.default_rng(0)
    pdf, pg, title = PAGES[lab]
    pix = fitz.open(os.path.join(SX, pdf))[pg].get_pixmap(dpi=200)
    img = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n)[..., :3]
    img = img[: int(img.shape[0] * 0.80)]

    fig = plt.figure(figsize=(17, 20))
    gs = GridSpec(3, 1, figure=fig, height_ratios=[0.72, 1.15, 0.95], hspace=0.45, left=0.075, right=0.94, top=0.9,
                  bottom=0.06)
    fig.suptitle("What has to come out of an IED to leave the DS underneath it?   %s" % title, fontsize=16,
                 fontweight="bold", x=0.02, ha="left", y=0.985)
    fig.text(0.02, 0.962, "\n".join(textwrap.wrap(
        "Method: 'a DS' is any depth x time pattern this mouse's own DSs make. Half of the DSs (DS1, DS2 and DS3 alike) "
        "teach the patterns (+-50 ms, every contact, 1-400 Hz); %d patterns are kept, the number that come back the same "
        "from two independent halves of the DSs. Each IED is split into the closest pattern a DS could make (the DS "
        "underneath, best shift within +-5 ms) and the rest, which is the least that has to come out. The other half of "
        "the DSs goes through the same split as the control: what comes out of a real DS is the floor. Slow = 1-100 Hz "
        "(shown as CSD), fast = 100-400 Hz. P values are raw and exploratory (Mann-Whitney)." % S["k"], 215)),
        fontsize=9, va="top", color="#333")

    # ---------------------------------------------------------------- A
    ax = fig.add_subplot(gs[0]); ax.imshow(img); ax.axis("off")
    head(ax, "A", "Where the probe sat and how DS1 and DS2 separate in this recording (Sextant, 2026-11-28; the "
         "battery's winner classifier: %s, separation index without DS3 %.2f). Layers on every depth axis are Sextant's."
         % (I["winner"], I["winner_si"]), 150)

    # ---------------------------------------------------------------- B: the split, as pictures
    r2 = gs[1].subgridspec(2, 5, width_ratios=[1, 1, 1, 0.12, 1], wspace=0.13, hspace=0.32)
    TW = np.abs(t2) <= 50
    vmax = np.nanpercentile(np.abs(Z["X_mean"][2][hip]), 99)
    fmax = max(np.nanmax(Z["FP"][3][hip]), np.nanmax(Z["FP"][1][hip]))
    rows_ = [("IED (n=%d)" % g["IED"].sum(), Z["X_mean"][2], Z["U_mean"][2], Z["T_mean"][2], Z["FP"][3]),
             ("Largest quarter of DSs (n=%d), the control" % g["DSbig"].sum(), Z["Xbig"], Z["Ubig"], Z["Tbig"], Z["FP"][1])]
    for ri, (nm, Xm, Um, Tm, Fm) in enumerate(rows_):
        for ci, (M, cap) in enumerate(((Xm, "whole"), (Um, "= the DS underneath"), (Tm, "+ slow part to take out"))):
            a = fig.add_subplot(r2[ri, ci])
            im = a.imshow(np.where(hip[:, None], M, np.nan), aspect="auto", cmap="RdBu", vmin=-vmax, vmax=vmax,
                          extent=[-50, 50, 64.5, 0.5], interpolation="nearest")
            a.axvline(0, color="k", lw=0.4)
            ticks(a, layers, show=ci == 0)
            a.set_title("%s: %s" % (nm.split(" (")[0] if ci else nm, cap), fontsize=8.5, loc="left")
            a.set_xlabel("ms")
            if ri == 0 and ci == 0:
                fig.canvas.draw()
                ps = a.get_position()
                fig.text(ps.x0, ps.y1 + 0.022, BHEAD[lab], fontsize=10, fontweight="bold", va="bottom")
        cax = a.inset_axes([1.04, 0.2, 0.05, 0.6]); cb = fig.colorbar(im, cax=cax); cb.ax.tick_params(labelsize=6)
        cb.set_label("CSD", fontsize=7)
        a = fig.add_subplot(r2[ri, 4])
        im2 = a.imshow(np.where(hip[:, None], np.maximum(Fm, 1e-2), np.nan), aspect="auto", cmap="magma",
                       norm=LogNorm(vmin=1, vmax=fmax), extent=[-50, 50, 64.5, 0.5], interpolation="nearest")
        a.axvline(0, color="w", lw=0.4)
        ticks(a, layers, show=False)
        a.set_title("+ fast part to take out (100-400 Hz power)", fontsize=8.5, loc="left")
        a.set_xlabel("ms")
        cax = a.inset_axes([1.04, 0.2, 0.05, 0.6]); cb = fig.colorbar(im2, cax=cax); cb.ax.tick_params(labelsize=6)
        cb.set_label("x quiet moments", fontsize=7)

    # ---------------------------------------------------------------- row 3: the numbers
    r3 = gs[2].subgridspec(1, 5, width_ratios=[1, 1, 1, 1, 1.1], wspace=0.5)
    ds_c = Z["cnorm"][g["DS"]]
    rel = Z["cnorm"] / np.median(ds_c)

    # C: the DS underneath
    a = fig.add_subplot(r3[0])
    keys = ["DS", "DSbig", "BT", "IED"]
    top = strip(a, [rel[g[k]] for k in keys], keys, rng)
    a.axhline(rel[g["DS"]].max(), color="#888", lw=0.7, ls="--")
    a.text(-0.5, rel[g["DS"]].max(), "largest held-out DS", fontsize=6.5, va="bottom", color="#555")
    a.set_ylim(0, max(top, rel[g["DS"]].max()) * 1.15)
    a.set_ylabel("size of the DS underneath\n(x the median DS)")
    ut = S["underlying_type"]["IED"]
    head(a, "C", "The DS underneath an IED is an ordinary DS2, only large: %.1fx the median DS (percentile %.0f of "
         "real DSs), %d of %d beyond the largest; DS2-shaped in %d of %d (r with DS2 %.2f)"
         % (S["underlying_size_ratio"]["IED"], S["underlying_size_percentile"]["IED"], S["n_beyond_largest_DS"]["IED"],
            ut["n"], ut["n_DS2_like"], ut["n"], ut["r_DS2"]), 34)

    # D: how much slow has to come out
    a = fig.add_subplot(r3[1])
    tf = Z["take_frac"]
    top = strip(a, [tf[g[k]] for k in keys], keys, rng)
    ytop = brackets(a, [(1, 3, mw(tf[g["IED"]], tf[g["DSbig"]])), (0, 3, mw(tf[g["IED"]], tf[g["DS"]]))], top, 0.1)
    a.set_ylim(0, ytop + 0.02)
    a.set_ylabel("slow part taken out\n(share of the CSD energy, +-20 ms)")
    tm = S["take_frac_median"]
    head(a, "D", "Slow part to take out: %.0f%% of an IED, against %.0f%% of a real DS and %.0f%% of the largest DSs"
         % (100 * tm["IED"], 100 * tm["DS"], 100 * tm["DSbig"]), 34)

    # E: is it the same piece in every IED
    a = fig.add_subplot(r3[2])
    cons = [Z["cons_DS"], Z["cons_BT"], Z["cons_IED"]]
    k3 = ["DS", "BT", "IED"]
    top = strip(a, cons, k3, rng)
    ytop = brackets(a, [(0, 2, mw(Z["cons_IED"], Z["cons_DS"]))], top, 0.12)
    a.axhline(0, color="#888", lw=0.5)
    a.set_ylim(-0.6, ytop + 0.03)
    a.set_ylabel("each event's slow part vs the mean of\nthe others in its class (r, -30..+30 ms)")
    cm = S["consistency_median"]
    head(a, "E", "That slow piece repeats from IED to IED more than a DS's leftover does (median r %.2f vs %.2f): "
         "a weak common part" % (cm["IED"], cm["DS"]), 34)

    # F: fast
    a = fig.add_subplot(r3[3])
    ft = Z["f_take"]
    top = strip(a, [ft[g[k]] for k in keys], keys, rng)
    a.set_yscale("log")
    ytop = brackets(a, [(1, 3, mw(ft[g["IED"]], ft[g["DSbig"]])), (0, 3, mw(ft[g["IED"]], ft[g["DS"]]))], top, 0.25,
                    log=True)
    a.set_ylim(np.nanmin(ft[g["DS"]]) * 0.7, ytop * 1.5)
    a.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: "%g" % v))
    a.set_ylabel("fast part taken out, 100-400 Hz\n(x quiet moments, +-20 ms)")
    fa = S["fast_all_median"]
    head(a, "F", "Fast part to take out: all of it, since no DS pattern carries fast activity. An IED has %.0fx a "
         "quiet moment, a DS %.0fx, the largest DSs %.0fx" % (fa["IED"], fa["DS"], fa["DSbig"]), 34)

    # G: when
    a = fig.add_subplot(r3[4])
    tc = Z["tcourse"]; xc = Z["xcourse"]
    a.plot(t2, xc[2] / xc[2].max(), color=CC["IED"], lw=1.0, ls=":", label="IED, whole (slow)")
    a.plot(t2, tc[2] / xc[2].max(), color=CC["IED"], lw=1.8, label="IED, slow part taken out")
    a.plot(t2, tc[0] / xc[2].max(), color=CC["DS"], lw=1.4, label="DS, slow part taken out")
    fi = Z["FP"][3][hip].mean(axis=0); fd = Z["FP"][1][hip].mean(axis=0)
    a.plot(t2, fi / fi.max(), color="#222", lw=1.4, label="IED, fast power")
    a.plot(t2, fd / fi.max(), color="#888", lw=1.2, label="largest DSs, fast power")
    a.axvline(0, color="#888", lw=0.5)
    a.set_xlim(-40, 50); a.set_xlabel("ms from the event"); a.set_ylabel("energy (each kind scaled to the IED's peak)")
    a.set_ylim(-0.02, 1.6); a.legend(fontsize=6.5, frameon=False, loc="upper left")
    head(a, "G", "When: the fast burst peaks with the DS, the slow piece %d ms later" % int(t2[np.argmax(tc[2])]), 30)

    fig.text(0.02, 0.012, "\n".join(textwrap.wrap(
        "Stars: * P < 0.05, ** P < 0.01, *** P < 0.001 (raw). Classes: %s. The DS underneath is the least-squares "
        "projection onto the DS patterns, so the part taken out is the least that has to go. Code: Tool development/ICA/"
        "Recording by Recording/code/step7_underlying.py." % ("Halo run 6fa7fef7b7a3 v5 (PTEN poster v13)"
                                                             if lab == "m28" else "the tight border of the KCNT1 poster "
                                                             "(30 hand-sorted IEDs left out)"), 230)),
        fontsize=7.5, color="#444")
    fig.savefig(os.path.join(OUT, "Underlying_%s.png" % lab), dpi=150)
    fig.savefig(os.path.join(OUT, "Underlying_%s.pdf" % lab))
    plt.close(fig)
    print("wrote", lab)
