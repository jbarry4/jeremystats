"""STEP 6. One page per recording for one question: what do DS2s and IEDs share, and what is left of an IED without it?

  python step6_figure.py m28 m1604      -> out/Remainder_<lab>.png / .pdf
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
from matplotlib.gridspec import GridSpec  # noqa: E402
from scipy import stats  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "out")
SX = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\Sextant_112826"
PAGES = {"m28": ("Sextant_PTEN_112826.pdf", 22, "PTEN m28, session 2 (2024-06-18), 20% PTEN knockout"),
         "m1604": ("Sextant_KCNT1_112826.pdf", 12, "KCNT1 m1604, session 2 (2026-06-29), Hom")}
CC = {"base": "#9A9A9A", "DS1": "#1F6FEB", "DS2": "#E07B00", "DS2big": "#A65A00", "DS3": "#1A9E77", "BT": "#8E44AD",
      "IED": "#D62728"}
NAME = {"DS2": "DS2\n(held out)", "DS2big": "largest\nquarter\nof DS2", "DS3": "DS3", "BT": "BT", "IED": "IED"}
LAYER_C = {"oml": "#F7D2BD", "mml": "#F6C9CE", "iml": "#FBE4E6", "gcl": "#D8E8C8", "hil": "#FFF1B8", "slm": "#E6E0F2"}
PLAIN = {"ca1so": "CA1 oriens", "ca1sp": "CA1 cell layer", "ca1sr": "CA1 radiatum", "ca1slm": "CA1 lac.-mol.",
         "oml1": "upper outer mol.", "mml1": "upper middle mol.", "iml1": "upper inner mol.", "gcl1": "upper granule",
         "hil": "hilus", "gcl2": "lower granule", "iml2": "lower inner mol.", "mml2": "lower middle mol.",
         "oml2": "lower outer mol.", "th": "thalamus", "brain": "below", "wm": "white matter", "alv": "alveus"}
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})


def shade(ax, layers):
    for i, l in enumerate(layers):
        key = next((k for k in LAYER_C if k in l), None)
        if key:
            ax.axhspan(i + 0.5, i + 1.5, color=LAYER_C[key], lw=0, zorder=0)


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


def brackets(ax, pairs, ymax_data, step):
    """pairs: (x1, x2, p). Drawn above the data with room so the text never touches a line."""
    y = ymax_data + step * 0.6
    for x1, x2, p in pairs:
        ax.plot([x1, x1, x2, x2], [y, y + step * 0.25, y + step * 0.25, y], color="k", lw=0.8)
        ax.text((x1 + x2) / 2, y + step * 0.45, stars(p), ha="center", va="bottom", fontsize=9)
        y += step * 1.3
    return y


def strip(ax, vals, keys, rng):
    top = -np.inf
    for j, (k, v) in enumerate(zip(keys, vals)):
        v = np.asarray(v, float)
        v = v[np.isfinite(v)]
        ax.scatter(j + rng.uniform(-0.18, 0.18, v.size), v, s=7, color=CC[k], alpha=0.55, lw=0)
        if v.size:
            ax.plot([j - 0.3, j + 0.3], [np.median(v)] * 2, color="k", lw=1.6)
            top = max(top, v.max())
    ax.set_xticks(range(len(keys)))
    ax.set_xticklabels([NAME[k] + "\nn=%d" % np.isfinite(np.asarray(v, float)).sum() for k, v in zip(keys, vals)], fontsize=7)
    ax.set_xlim(-0.6, len(keys) - 0.4)
    return top


def scatter_fit(ax, x, y, groups, keys, fit):
    groups = {k: v[np.isfinite(x[v]) & (x[v] > 0)] for k, v in groups.items()}   # sizes above 1 uV only
    for k in keys:
        s = groups[k]
        ax.scatter(x[s], y[s], s=8 if k == "DS2" else 14, color=CC[k], alpha=0.5 if k == "DS2" else 0.85, lw=0,
                   label=NAME[k].replace("\n", " "), zorder=3 if k != "DS2" else 2)
    xs = np.linspace(np.nanmin(x[np.concatenate([groups[k] for k in keys])]),
                     np.nanmax(x[np.concatenate([groups[k] for k in keys])]), 50)
    yl = fit["intercept"] + fit["slope"] * xs
    ax.plot(xs, yl, color=CC["DS2"], lw=1.4)
    ax.fill_between(xs, yl - 1.96 * fit["sd"], yl + 1.96 * fit["sd"], color=CC["DS2"], alpha=0.15, lw=0)
    ax.legend(fontsize=7, frameon=False, loc="upper left", handletextpad=0.2)


def logticks(ax, axis="x"):
    lo, hi = (ax.get_xlim() if axis == "x" else ax.get_ylim())
    tk = [v for v in range(int(np.floor(lo)), int(np.ceil(hi)) + 1)]
    lab = ["%g" % (10 ** v) for v in tk]
    if axis == "x":
        ax.set_xticks(tk); ax.set_xticklabels(lab); ax.set_xlim(lo, hi)
    else:
        ax.set_yticks(tk); ax.set_yticklabels(lab); ax.set_ylim(lo, hi)


def head(ax, letter, text, width=48):
    ax.set_title(letter + "   " + "\n".join(textwrap.wrap(text, width)), loc="left", fontsize=10, fontweight="bold")


for lab in sys.argv[1:]:
    S = json.load(open(os.path.join(D, lab + "_remainder.json")))
    Z = np.load(os.path.join(D, lab + "_remainder.npz"), allow_pickle=True)
    I = json.load(open(os.path.join(D, lab + "_ica.json")))
    role, tt, layers = Z["role"], Z["tt"], list(Z["layers"])
    size = Z["size"]
    g = {k: np.where(role == k)[0] for k in ("DS1", "DS2", "DS3", "BT", "IED", "base")}
    d2 = g["DS2"]
    g["DS2big"] = d2[size[d2] >= np.percentile(size[d2], 75)]
    rng = np.random.default_rng(0)
    pdf, pg, title = PAGES[lab]
    pix = fitz.open(os.path.join(SX, pdf))[pg].get_pixmap(dpi=200)
    img = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n)[..., :3]
    img = img[: int(img.shape[0] * 0.80)]

    fig = plt.figure(figsize=(17, 19))
    gs = GridSpec(3, 1, figure=fig, height_ratios=[0.85, 1.0, 1.0], hspace=0.42, left=0.075, right=0.975, top=0.895,
                  bottom=0.065)
    fig.suptitle("What DS2s and IEDs share, and what is left of each IED without it.   %s" % title,
                 fontsize=16, fontweight="bold", x=0.02, ha="left", y=0.985)
    fig.text(0.02, 0.957, "\n".join(textwrap.wrap(
        "Method: ICA (PCA to 99% of the variance, then FastICA) fitted on half of this mouse's DS2s plus as many quiet "
        "moments, 1-100 Hz, +-100 ms. IEDs and BTs never enter the fit. The component that carries DS2 is the shared "
        "part. Its map x its activation is subtracted from every event; what is left is 'the remainder'. The other half "
        "of the DS2s is held out and gets the same treatment as the control. Fast activity is 100-400 Hz. P values "
        "are raw and exploratory (Mann-Whitney unless noted).", 210)), fontsize=9, va="top", color="#333")

    # ---------------------------------------------------------------- row 1: probe and separation
    ax = fig.add_subplot(gs[0]); ax.imshow(img); ax.axis("off")
    head(ax, "A", "Where the probe sat and how DS1 and DS2 separate in this recording (Sextant, 2026-11-28; the battery's "
         "winner classifier: %s, separation index without DS3 %.2f). Layers on every depth axis below are Sextant's."
         % (I["winner"], I["winner_si"]), 150)

    # ---------------------------------------------------------------- row 2: the shared part
    r2 = gs[1].subgridspec(1, 3, width_ratios=[0.8, 1.05, 3.3], wspace=0.28)
    # B: the shared map against DS2 and IED
    a = fig.add_subplot(r2[0]); shade(a, layers)
    prof = Z["prof"]                       # DS1, DS2, BT, IED at the peak
    y = np.arange(1, 65)
    hip = Z["hip"]
    for v, c, lw, nm in ((Z["Acsd"][:, 0], "k", 2.2, "shared component"), (prof[1], CC["DS2"], 1.2, "mean DS2"),
                         (prof[3], CC["IED"], 1.2, "mean IED"), (prof[0], CC["DS1"], 1.0, "mean DS1")):
        vv = np.where(hip, v, np.nan)
        a.plot(vv / np.nanmax(np.abs(vv)), y, color=c, lw=lw, label=nm, ls="--" if nm == "mean DS1" else "-")
    a.axvline(0, color="#888", lw=0.5)
    ticks(a, layers); a.set_xlabel("CSD at the peak\n(each scaled to its largest; sink < 0)")
    a.legend(fontsize=6.5, frameon=False, loc="best")
    rm = S["r_map"]
    head(a, "B", "One component is the DS2 itself: its map matches DS2 (r %.2f) and IED (r %.2f), not DS1 (r %.2f)"
         % (rm["DS2"][0], rm["IED"][0], rm["DS1"][0]), 34)

    # C: its time course
    a = fig.add_subplot(r2[1])
    Ss = Z["S_shared"]
    tw = (tt >= -60) & (tt <= 80)
    norm = np.linalg.norm(Z["Ash"][:, 0])
    for k in ("DS1", "DS2", "BT", "IED"):
        if g[k].size:
            M = Ss[g[k]][:, tw] * norm
            m, se = M.mean(axis=0), M.std(axis=0) / np.sqrt(M.shape[0])
            a.plot(tt[tw], m, color=CC[k], lw=1.5, label="%s (n=%d)" % (k if k != "DS2" else "DS2 held out", g[k].size))
            a.fill_between(tt[tw], m - se, m + se, color=CC[k], alpha=0.2, lw=0)
    a.axvline(0, color="#888", lw=0.5); a.axhline(0, color="#888", lw=0.5)
    a.set_xlabel("ms from the event"); a.set_ylabel("shared component (uV, map units)")
    a.legend(fontsize=7, frameon=False)
    sf = S["shared_frac_median"]
    w = S["width_ms"]
    head(a, "C", "IEDs use the same component, %.1fx larger than a DS2, with the same width (%.0f vs %.0f ms at half "
         "height). It holds %.0f%% of a DS2's CSD energy and %.0f%% of an IED's"
         % (S["size_median"]["IED"] / S["size_median"]["DS2"], w.get("IED", np.nan), w["DS2"], 100 * sf["DS2"],
            100 * sf["IED"]), 42)

    # D: whole / shared / remainder as CSD images (one scale for the mouse)
    r3 = r2[2].subgridspec(1, 7, width_ratios=[1, 1, 1, 0.12, 1, 1, 1], wspace=0.12)
    TW = (tt >= -40) & (tt <= 60)
    mats = [(Z["CL_mean"][0], "DS2 (held out):\nwhole"), (Z["CS_mean"][0], "DS2:\nshared component"),
            (Z["CR_mean"][0], "DS2:\nremainder"), None,
            (Z["CL_mean"][2], "IED:\nwhole"), (Z["CS_mean"][2], "IED:\nshared component"),
            (Z["CR_mean"][2], "IED:\nremainder")]
    vmax = np.nanpercentile(np.abs(Z["CL_mean"][2][hip][:, TW]), 99)
    first = True
    for j, m in enumerate(mats):
        if m is None:
            continue
        a = fig.add_subplot(r3[j])
        M = np.where(hip[:, None], m[0], np.nan)[:, TW]
        im = a.imshow(M, aspect="auto", cmap="RdBu", vmin=-vmax, vmax=vmax, extent=[-40, 60, 64.5, 0.5],
                      interpolation="nearest")
        a.axvline(0, color="k", lw=0.4)
        ticks(a, layers, show=first)
        a.set_title(m[1], fontsize=8.5)
        a.set_xlabel("ms")
        if first:
            fig.canvas.draw()
            ps = a.get_position()
            fig.text(ps.x0, ps.y1 + 0.032, "D   Taking the shared component out of the mean DS2 and the mean IED "
                     "(CSD, one color scale, sinks red)", fontsize=10, fontweight="bold", va="bottom")
            first = False
    cax = a.inset_axes([1.06, 0.25, 0.06, 0.5])
    cb = fig.colorbar(im, cax=cax)
    cb.set_label("CSD (uV/contact^2)", fontsize=7)
    cb.ax.tick_params(labelsize=6)

    # ---------------------------------------------------------------- row 3: the remainder
    r4 = gs[2].subgridspec(1, 5, width_ratios=[1.1, 0.62, 1.0, 1.0, 1.1], wspace=0.5)

    # E: how big is the remainder for its size
    a = fig.add_subplot(r4[0])
    lx = np.log10(np.maximum(size, 1e-6))
    ly = np.log10(Z["e_rem"] / Z["e_base"])
    scatter_fit(a, lx, ly, g, ("DS2", "BT", "IED"), S["size_fit"])
    logticks(a, "x"); logticks(a, "y")
    a.set_xlabel("size of the shared component (uV)"); a.set_ylabel("remainder CSD energy (x quiet moments)")
    ab = S["above"]["IED"]
    head(a, "E", "What is left of an IED is about what a DS2 of the same size leaves: %d of %d IEDs above the DS2 band "
         "(median %.0f%% more, P %.2g)" % (ab["n_above_band"], ab["n"], 100 * (10 ** ab["median_resid"] - 1),
                                            ab["p_vs_DS2"]), 38)
    a.text(0.98, 0.02, "line and band: DS2s (fit, 95% band)", transform=a.transAxes, ha="right", fontsize=6.5, color="#555")

    # F1: mean remainder profile at the peak vs DS1
    a = fig.add_subplot(r4[1]); shade(a, layers)
    rp = Z["rem_prof"]                    # DS2, BT, IED
    for v, c, nm, ls in ((rp[0], CC["DS2"], "remainder, DS2", "-"), (rp[2], CC["IED"], "remainder, IED", "-"),
                         (prof[0], CC["DS1"], "mean DS1", "--")):
        vv = np.where(hip, v, np.nan)
        a.plot(vv / np.nanmax(np.abs(vv)), y, color=c, lw=1.4, label=nm, ls=ls)
    a.axvline(0, color="#888", lw=0.5)
    ticks(a, layers); a.set_xlabel("CSD at the peak\n(scaled; sink < 0)")
    a.legend(fontsize=6.5, frameon=False, loc="lower left")
    rr = S["r_remainder_peak"]
    head(a, "F", "The IED remainder's depth profile vs DS1: r %.2f (DS2's: r %.2f)" % (rr["IED"]["DS1"], rr["DS2"]["DS1"]), 22)

    # F2: per event, does the remainder look like a DS1?
    a = fig.add_subplot(r4[2])
    keys = ["DS2", "DS2big", "DS3", "BT", "IED"]
    rl = Z["r_like_DS1"]
    top = strip(a, [rl[g[k]] for k in keys], keys, rng)
    a.axhline(0, color="#888", lw=0.5)
    pr = [(0, 4, stats.mannwhitneyu(rl[g["IED"]], rl[g["DS2"]]).pvalue),
          (1, 4, stats.mannwhitneyu(rl[g["IED"]], rl[g["DS2big"]]).pvalue),
          (0, 3, stats.mannwhitneyu(rl[g["BT"]], rl[g["DS2"]]).pvalue)]
    ytop = brackets(a, pr, top, 0.16)
    a.set_ylim(-1.0, ytop + 0.05)
    a.set_ylabel("each event's remainder vs DS1\n(r of CSD depth profiles at the peak)")
    lk = S["looks_like"]
    head(a, "", "Event by event, the IED remainder looks more like a DS1 than a DS2's does (median r %.2f vs %.2f; "
         "largest DS2s %.2f)" % (lk["IED"]["DS1"], lk["DS2"]["DS1"], lk["DS2_largest_quarter"]["DS1"]), 36)

    # G: the same remainder in every IED? and is it an IED-only pattern?
    a = fig.add_subplot(r4[3])
    co, ov = S["consistency"], S["own_vs_other"]
    keys = ["DS2", "BT", "IED"]
    top = strip(a, [co[k]["r"] if k in co else [] for k in keys], keys, rng)
    nulls = [co[k]["null_median"] for k in keys if k in co]
    a.axhspan(min(nulls) - 0.02, max(nulls) + 0.02, color="#ddd", lw=0, zorder=0)
    a.text(len(keys) - 0.45, np.mean(nulls), "time-shifted\nnull", fontsize=6.5, va="center", ha="right", color="#555")
    a.set_ylim(-0.6, 1.05)
    a.set_ylabel("each event's remainder vs the mean of\nthe others in its class (r, -30..+30 ms)")
    iv = ov["IED_vs_DS2"]
    ib = ov["IED_vs_DS2big"]
    head(a, "G", "%d of %d IEDs leave the same remainder, but so do %d of %d DS2s, and the two mean remainders "
         "match (r %.2f). Closer to other IEDs than to the largest DS2s' remainder: %d of %d (Wilcoxon P %.2g)"
         % (co["IED"]["n_match"], co["IED"]["n"], co["DS2"]["n_match"], co["DS2"]["n"],
            S["r_mean_remainders_IED_DS2"], ib["n_own_better"], ib["n"], ib["p"]), 34)

    # H: fast activity
    a = fig.add_subplot(r4[4])
    lf = np.log10(Z["f_tot"] / Z["f_base"])
    scatter_fit(a, lx, lf, g, ("DS2", "BT", "IED"), S["fast_fit"])
    logticks(a, "x"); logticks(a, "y")
    a.set_xlabel("size of the shared component (uV)"); a.set_ylabel("fast power, 100-400 Hz (x quiet moments)")
    ab = S["above"]["IED"]
    fs = S["fast"]
    frac_i = fs["IED"]["remainder"] / (fs["IED"]["remainder"] + fs["IED"]["shared"])
    frac_d = fs["DS2"]["remainder"] / (fs["DS2"]["remainder"] + fs["DS2"]["shared"])
    head(a, "H", "IEDs carry more fast activity than a DS2 of their size (%d of %d above the band, P %.2g), "
         "split inside and outside the shared component as in a DS2 (%.0f%% vs %.0f%% outside, P %.2g)"
         % (ab["fast_n_above_band"], ab["n"], ab["fast_p_vs_DS2"], 100 * frac_i, 100 * frac_d,
            S["tests"]["fast_share_in_remainder_IED_vs_DS2"]), 31)

    fig.text(0.02, 0.012, "\n".join(textwrap.wrap("Stars: * P < 0.05, ** P < 0.01, *** P < 0.001 (raw). Remainder = event minus the shared "
             "component's map x activation (ICA unmixing, 1-100 Hz); for fast power the shared part is the projection "
             "onto the map. Classes: %s. Code: Tool development/ICA/Recording by Recording/code/step5_remainder.py."
             % ("Halo run 6fa7fef7b7a3 v5 (PTEN poster v13)" if S["proj"] == "PTEN" else
                "the tight border of the KCNT1 poster (30 hand-sorted IEDs left out)"), 230)), fontsize=7.5, color="#444")
    fig.savefig(os.path.join(OUT, "Remainder_%s.png" % lab), dpi=150)
    fig.savefig(os.path.join(OUT, "Remainder_%s.pdf" % lab))
    plt.close(fig)
    print("wrote", lab)
