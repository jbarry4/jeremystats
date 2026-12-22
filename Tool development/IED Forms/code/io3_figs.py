"""INPUT-OUTPUT BATTERY, the polished pages (12-18).

  python io3_figs.py -> Menus, etc/IO_Battery_121826/IO_battery_v2.pdf (+ io2_p*.png)

Reads what io1_measure.py and io2_pages.py left (events with every measure, the tests, the maps); computes only what
the pictures need (smooth fits, per-mouse lines). One colour system throughout: a deep diverging map for the input
(sink navy, source crimson), one warm sequential map for both outputs, and the house class colours.
"""
import json
import os
import sys
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from scipy import stats as st  # noqa: E402

warnings.filterwarnings("ignore")
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
CACHE = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "io_battery")
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\IO_Battery_121826"
E = pd.read_csv(os.path.join(OUT, "io_events.csv"))
SD = pd.read_csv(os.path.join(OUT, "io_stats.csv"))
M = np.load(os.path.join(CACHE, "maps.npz"), allow_pickle=True)
META = json.load(open(os.path.join(DATA, "io_meta.json")))
FREQS, T, PT = M["freqs"], M["t"], M["psth_t"]
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
LABS = CTL + IEDP
plt.rcParams.update({"font.family": "Arial", "axes.linewidth": 0.5, "xtick.major.width": 0.5,
                     "ytick.major.width": 0.5, "xtick.major.size": 2.0, "ytick.major.size": 2.0,
                     "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42})

# ---- the colour system
INK, SOFT, FAINT = F.INK, F.SOFT, "#b9bec7"
WT_C, DS_C, BT_C, IED_C = "#8a8f98", "#2f6db5", "#8e44ad", "#d62728"
GROUPS = [("WT DS2", "ctl", "DS", WT_C), ("IED+ DS2", "ied", "DS", DS_C), ("IED+ BT", "ied", "BT", BT_C),
          ("IED+ IED", "ied", "IED", IED_C)]
KC = {"DS": DS_C, "BT": BT_C, "IED": IED_C}
MCOL = {"m13": "#1f6f8b", "m28": "#c47a2c", "m5": "#2a9d8f", "m34": "#7a4fa3", "m3": "#c2185b"}
WT_SHADES = {l: c for l, c in zip(CTL, ["#c9ccd1", "#b9bdc4", "#a9aeb6", "#999fa8", "#89909a", "#79808c", "#69717e"])}
CM_IN = LinearSegmentedColormap.from_list("in", ["#081a3a", "#1d4e89", "#6f9fd0", "#e9eef3", "#f7f4ef", "#f0b8a0",
                                                 "#c4473a", "#6b0f14"])
CM_OUT = LinearSegmentedColormap.from_list("out", ["#0c0b1d", "#261a4b", "#4f2a6f", "#86336f", "#bd4a5f", "#e5764f",
                                                   "#f6aa5f", "#fde3b4"])
BAND_TXT = "250\u2013475 Hz"
F.FOOTER = ("Input-output battery \u00b7 7 WT and 5 IED+ recordings, %d events \u00b7 the two largest DS2 sinks, no "
            "layer labels \u00b7 exploratory, P values uncorrected \u00b7 2026-12-18" % len(E))
rng = np.random.default_rng(5)
BWORD = {"up": "upper blade", "lo": "lower blade"}
LB = {"hf": 10.0, "cells": 2.0}


def gsel(D, g):
    _n, grp, k, _c = GROUPS[g]
    return D[(D.grp == grp) & (D.kind == k)]


def stat(b, o, inp="sink"):
    return SD[(SD.blade == BWORD[b]) & (SD.output == o) & (SD.input == inp)].iloc[0]


def xr(d, o):
    return "\u00d7%.1f" % (LB[o] ** d)


def clean(ax, size=5.4, left=True):
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    for s_ in ("left", "bottom"):
        ax.spines[s_].set_color("#6b7280")
    if not left:
        ax.spines["left"].set_visible(False)
    ax.tick_params(labelsize=size, color="#6b7280", labelcolor="#4b5563")


def heat(ax, A, ext, vmin, vmax, cmap):
    return ax.imshow(A, aspect="auto", cmap=cmap, vmin=vmin, vmax=vmax, origin="upper", extent=ext,
                     interpolation="bilinear", rasterized=True)


def cbar(fig, im, x, y, h, label, ticks):
    cax = F.axes_in(fig, x, y, 0.06, h)
    cb = fig.colorbar(im, cax=cax, ticks=ticks)
    cb.outline.set_visible(False)
    cax.tick_params(labelsize=4.8, length=0, pad=2, labelcolor="#4b5563")
    cax.set_ylabel(label, fontsize=5.0, color=SOFT, labelpad=3)


def running(A, w):
    k = np.ones(w)
    num = np.apply_along_axis(lambda v: np.convolve(np.nan_to_num(v), k, mode="same"), 0, A)
    den = np.apply_along_axis(lambda v: np.convolve(np.isfinite(v).astype(float), k, mode="same"), 0, A)
    return np.where(den > 0.5 * w, num / np.maximum(den, 1), np.nan)


def side_label(fig, y, txt, sub):
    fig.text(0.34 / 8.5, 1 - y / 11, txt, rotation=90, fontsize=6.4, weight="bold", color=INK, ha="center",
             va="center")
    fig.text(0.5 / 8.5, 1 - y / 11, sub, rotation=90, fontsize=5.0, color=SOFT, ha="center", va="center")


def big_number(fig, x, y, num, line1, line2, col, w=1.7):
    fig.text(x / 8.5, 1 - y / 11, num, fontsize=24, weight="bold", color=col, ha="left", va="baseline")
    h = F.put(fig, x, y + 0.12, line1, w, size=6.0, color=INK, weight="bold")
    F.put(fig, x, y + 0.14 + h, line2, w, size=5.4, color=SOFT)


# ---- per-event pictures
UG = np.linspace(-0.6, 1.6, 111)
BJ = slice(int(np.argmin(np.abs(FREQS - 250))), int(np.argmin(np.abs(FREQS - 475))) + 1)
EVT = (T >= -40) & (T <= 40)
TT = T[EVT]


def ev_maps(lab):
    mt = META[lab]
    C = M[lab + "|csd"].astype(float)
    u = (np.arange(C.shape[1]) - mt["up"]) / float(mt["lo"] - mt["up"])
    nz = 0.5 * (mt["noise_up"] + mt["noise_lo"])
    V = np.full((C.shape[0], len(UG)), np.nan)
    for e in range(C.shape[0]):
        ok = np.isfinite(C[e])
        V[e] = np.interp(UG, u[ok], C[e, ok], left=np.nan, right=np.nan) / nz
    Sp = M[lab + "|spec"].astype(np.float32)[:, BJ, :].mean(axis=1)[:, EVT]
    H = (M[lab + "|psth_up"] + M[lab + "|psth_lo"]).astype(float)
    H = H / max(H[:, PT < -30].mean(), 1e-9)
    return V, Sp, H


EVM = {lab: ev_maps(lab) for lab in LABS}
IDX = {lab: np.flatnonzero((E.lab == lab).to_numpy()) for lab in LABS}


def block(sel):
    D = E[sel]
    out = [[], [], [], [], [], []]
    for r in D.sort_values("in_mean").itertuples():
        j = int(np.searchsorted(IDX[r.lab], r.Index))
        v, s_, h = EVM[r.lab]
        for lst, val in zip(out, (v[j], s_[j], h[j], r.lab, r.kind, r.in_mean)):
            lst.append(val)
    return [np.array(o) if k < 3 or k == 5 else o for k, o in enumerate(out)]


pdf = PdfPages(os.path.join(OUT, "IO_battery_v2.pdf"))


def save(fig, n):
    pdf.savefig(fig, dpi=300)
    fig.savefig(os.path.join(OUT, "io2_p%d.png" % n), dpi=200)
    plt.close(fig)


# ================================================================== page 1: the picture
hu, hl, cu = stat("up", "hf"), stat("lo", "hf"), stat("up", "cells")
fig, y = F.page("Same sink, more output: in IED+ mice the dentate spike buys %s the fast power, and BTs and IEDs "
                "buy far more again" % xr(hu.at_ied - hu.at_wt, "hf"), "INPUT\u2013OUTPUT \u00b7 THE PICTURE", 1)
y += 0.08
F.note(fig, 0.5, y, "Every event, sorted by the size of its two DS2 sinks. Left, the WT dentate spikes; right, "
       "everything the IED+ mice make. One column per event; the outputs are averaged over 41 neighboring columns.",
       7.5, size=6.2, color=SOFT)
y += 0.42
Bw = block(((E.grp == "ctl") & (E.kind == "DS")).to_numpy())
Bi = block((E.grp == "ied").to_numpy())
X0, WT_ = 1.0, 6.5
nw, ni = len(Bw[0]), len(Bi[0])
gap = 0.16
ws = [(WT_ - gap) * nw / (nw + ni), (WT_ - gap) * ni / (nw + ni)]
xs = [X0, X0 + ws[0] + gap]
HTR, HV, HS, HH, G = 0.55, 1.9, 1.42, 1.42, 0.07
for k, (Bb, ttl, col) in enumerate(((Bw, "WT  \u00b7  dentate spikes (DS2)  \u00b7  %d" % nw, WT_C),
                                     (Bi, "IED+  \u00b7  DS2, BT and IED  \u00b7  %d" % ni, F.C_POS))):
    V, S, H, labs_, kinds_, xv = Bb
    x0, w_ = xs[k], ws[k]
    yy = y
    fig.text(x0 / 8.5, 1 - (yy - 0.04) / 11, ttl, fontsize=6.6, weight="bold", color=col, ha="left", va="bottom")
    ax = F.axes_in(fig, x0, yy, w_, HTR)
    xx = np.arange(len(xv)) + 0.5
    ax.fill_between(xx, 0, xv, color=col, alpha=0.18, lw=0)
    ax.plot(xx, running(xv[:, None], 41)[:, 0], color=col, lw=1.3)
    ax.set_xlim(0, len(xv))
    ax.set_ylim(0, 30)
    ax.set_xticks([])
    ax.set_yticks([0, 15, 30] if k == 0 else [])
    clean(ax, 4.8, left=(k == 0))
    if k == 0:
        ax.set_ylabel("sink", fontsize=5.0, color=SOFT, labelpad=1)
    yy += HTR + 0.05
    for j, (nm, cols) in enumerate((("mouse", [WT_SHADES.get(l, MCOL.get(l)) for l in labs_]),
                                     ("class", [KC[c] for c in kinds_]))):
        b = F.axes_in(fig, x0, yy + j * 0.07, w_, 0.055)
        b.imshow(np.array([matplotlib.colors.to_rgb(c) for c in cols])[None], aspect="auto",
                 extent=[0, len(cols), 0, 1], interpolation="nearest", rasterized=True)
        b.axis("off")
    yy += 0.17
    ax = F.axes_in(fig, x0, yy, w_, HV)
    im1 = heat(ax, running(V, 5).T, [0, len(V), UG[-1], UG[0]], -8, 8, CM_IN)
    ax.set_xticks([])
    ax.set_yticks([0, 1] if k == 0 else [])
    if k == 0:
        ax.set_yticklabels(["upper sink", "lower sink"])
    clean(ax, 5.0, left=(k == 0))
    ax.spines["bottom"].set_visible(False)
    yy += HV + G
    ax = F.axes_in(fig, x0, yy, w_, HS)
    im2 = heat(ax, running(S, 41).T, [0, len(S), TT[-1], TT[0]], 0, 2.2, CM_OUT)
    ax.set_xticks([])
    ax.set_yticks([-30, 0, 30] if k == 0 else [])
    clean(ax, 5.0, left=(k == 0))
    ax.spines["bottom"].set_visible(False)
    yy += HS + G
    ax = F.axes_in(fig, x0, yy, w_, HH)
    im3 = heat(ax, np.log2(np.maximum(running(H, 41), 1e-3)).T, [0, len(H), PT[-1], PT[0]], 0, 4.2, CM_OUT)
    ax.set_ylim(40, -40)
    ax.set_yticks([-30, 0, 30] if k == 0 else [])
    ax.set_xticks([0, len(xv)])
    ax.set_xticklabels(["smallest sink", "largest"])
    ax.get_xticklabels()[0].set_ha("left")
    ax.get_xticklabels()[1].set_ha("right")
    clean(ax, 5.0, left=(k == 0))
yV = y + HTR + 0.22
side_label(fig, yV + HV / 2, "INPUT", "CSD at the peak, own V")
side_label(fig, yV + HV + G + HS / 2, "FAST POWER", BAND_TXT + ", ms")
side_label(fig, yV + HV + HS + 2 * G + HH / 2, "CELLS", "Kilosort, ms")
xc = X0 + WT_ + 0.1
cbar(fig, im1, xc, yV, HV, "sink \u2190 noise units \u2192 source", [-8, 0, 8])
cbar(fig, im2, xc, yV + HV + G, HS, "log10 power vs baseline", [0, 1, 2])
cbar(fig, im3, xc, yV + HV + HS + 2 * G, HH, "log2 rate vs baseline", [0, 2, 4])
y = yV + HV + HS + HH + 2 * G + 0.32
hs = [Line2D([], [], ls="", marker="s", ms=4.2, mfc=c, mec="none", label=w) for w, c in
      (("DS2", DS_C), ("borderline transient (BT)", BT_C), ("IED", IED_C))]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(xs[1] / 8.5, 1 - y / 11), ncol=3, frameon=False,
           fontsize=5.4, handletextpad=0.3, columnspacing=1.0, borderaxespad=0)
y += 0.62
fig.add_artist(Line2D([0.5 / 8.5, 8.0 / 8.5], [1 - (y - 0.32) / 11] * 2, color="#e5e7eb", lw=0.8))
bt_ = stat("up", "hf")
bn = [(xr(hu.at_ied - hu.at_wt, "hf"), "fast power, IED+ DS2 over WT DS2",
       "same sink \u00b7 every IED+ mouse above every WT \u00b7 P %s" % F.pnum(hu.p_at), DS_C),
      (xr(cu.at_ied - cu.at_wt, "cells"), "cells, IED+ DS2 over WT DS2",
       "upper blade \u00b7 P %s (mice)" % F.pnum(cu.p_at), DS_C),
      (xr(bt_.excess_BT, "hf"), "fast power, BT over its own DS2s",
       "same sink, same mouse \u00b7 5 of 5 \u00b7 P %s" % F.pnum(bt_.p_excess_BT), BT_C),
      (xr(bt_.excess_IED, "hf"), "fast power, IED over its own DS2s",
       "same sink, same mouse \u00b7 5 of 5 \u00b7 P %s" % F.pnum(bt_.p_excess_IED), IED_C)]
for i, (n_, a_, b_, c_) in enumerate(bn):
    big_number(fig, 0.6 + i * 1.9, y + 0.1, n_, a_, b_, c_)
y += 0.85
F.note(fig, 0.5, y, "Yet the cells do not follow fast power past the DS2s: at the same sink a BT or an IED fires the "
       "blade's units as much as a DS2 (\u00d71.0, upper blade), not six to fifteen times more \u2014 more power, "
       "the same cells.", 7.5, size=6.0, color=INK)
save(fig, 1)

# ================================================================== page 2: mouse by mouse


def repel(vals, gap):
    """Label positions (log2 space) at least `gap` apart, in the same order as vals."""
    v = np.log2(np.asarray(vals, float))
    o = np.argsort(v)
    pos = v[o].copy()
    for _it in range(60):
        moved = False
        for k in range(1, len(pos)):
            if pos[k] - pos[k - 1] < gap - 1e-9:
                d = (gap - (pos[k] - pos[k - 1])) / 2
                pos[k] += d
                pos[k - 1] -= d
                moved = True
        if not moved:
            break
    out = np.empty_like(pos)
    out[o] = pos
    return 2 ** out


def ratio_axis(ax, o):
    lo_, hi_ = ax.get_ylim()
    cand = [1, 2, 4, 8, 16, 32, 64, 128] if o == "hf" else [0.25, 0.5, 0.7, 1, 1.4, 2, 2.8, 4]
    tk = [t_ for t_ in cand if lo_ <= t_ <= hi_]
    ax.yaxis.set_major_locator(matplotlib.ticker.FixedLocator(tk))
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda t_, _p: "\u00d7%g" % t_))
    ax.yaxis.set_minor_locator(matplotlib.ticker.NullLocator())


def top_text(ax, x, txt, col):
    ax.text(x, 1.04, txt, transform=matplotlib.transforms.blended_transform_factory(ax.transData, ax.transAxes),
            ha="center", va="bottom", fontsize=5.6, color=col, weight="bold")


def mouse_lines(b, o):
    x, yv = "%s_in" % b, "%s_%s" % (b, o)
    xref = float(gsel(E, 0)[x].median())
    out = {}
    for lab in LABS:
        q = E[(E.lab == lab) & (E.kind == "DS")][[x, yv]].dropna()
        bb = np.polyfit(q[x], q[yv], 1)
        out[lab] = np.polyval(bb, xref)
    wt_med = np.median([out[l] for l in CTL])
    return {l: v - wt_med for l, v in out.items()}


fig, y = F.page("Mouse by mouse: every IED+ mouse sits above every WT mouse in fast power at the same sink, and "
                "every one's BTs and IEDs sit above its own DS2s", "INPUT\u2013OUTPUT \u00b7 MOUSE BY MOUSE", 2)
y += 0.3
F.note(fig, 0.5, y, "Left: each mouse's DS2s, read off its own input\u2013output line at the WT median sink, against "
       "the median WT mouse (\u00d71). Right: each IED+ mouse's BTs and IEDs against its own DS2 line at the same "
       "sink (its DS2s are \u00d71).", 7.5, size=6.0, color=SOFT)
y += 0.45
ROWS = [("up", "hf"), ("lo", "hf"), ("up", "cells"), ("lo", "cells")]
HR, WL, WRt = 1.52, 2.7, 3.4
for i, (b, o) in enumerate(ROWS):
    r = stat(b, o)
    yy = y + i * (HR + 0.52)
    fig.text(0.5 / 8.5, 1 - (yy - 0.08) / 11, "%s \u00b7 %s" % ("Fast power" if o == "hf" else "Cells", BWORD[b]),
             fontsize=7.0, weight="bold", color=INK, ha="left", va="bottom")
    # left: lift
    ax = F.axes_in(fig, 1.0, yy + 0.05, WL, HR)
    v = mouse_lines(b, o)
    for gi, (grp, labs_) in enumerate((("WT", CTL), ("IED+", IEDP))):
        vals = np.array([LB[o] ** v[l] for l in labs_])
        xj = gi + np.linspace(-0.16, 0.16, len(labs_))
        for xv_, l, val in zip(xj, labs_, vals):
            ax.scatter(xv_, val, s=30, color=(WT_SHADES[l] if grp == "WT" else MCOL[l]), edgecolor="white",
                       lw=0.6, zorder=4)
        ax.plot([gi - 0.28, gi + 0.28], [np.median(vals)] * 2, color=INK, lw=1.4, zorder=3)
        if grp == "IED+":
            span_ = np.log2(max(vals.max(), 1.0) / min(vals.min(), 1.0)) + 1e-9
            for l, ly, val, xv_ in zip(labs_, repel(vals, 0.11 * max(span_, 1.0)), vals, xj):
                ax.plot([xv_ + 0.03, 1.33], [val, ly], color=MCOL[l], lw=0.4, alpha=0.6)
                ax.text(1.35, ly, l, fontsize=5.0, color=MCOL[l], va="center")
    ax.axhline(1, color=FAINT, lw=0.5, ls=(0, (2, 2)))
    ax.set_yscale("log", base=2)
    ratio_axis(ax, o)
    ax.set_xlim(-0.55, 1.75)
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["WT DS2 (7)", "IED+ DS2 (5)"], fontsize=5.6)
    clean(ax, 5.2)
    top_text(ax, 0.5, "P %s" % F.pnum(r.p_at), F.C_POS if r.p_at < 0.05 else SOFT)
    # right: excess
    ax = F.axes_in(fig, 4.45, yy + 0.05, WRt, HR)
    eb = [float(t_) for t_ in str(r.each_BT).split()]
    ei = [float(t_) for t_ in str(r.each_IED).split()]
    ends = [LB[o] ** c_ for c_ in ei]
    allv = [1.0] + [LB[o] ** a_ for a_ in eb] + ends
    span_ = np.log2(max(allv) / min(allv)) + 1e-9
    for l, a_, c_, ly in zip(IEDP, eb, ei, repel(ends, 0.075 * max(span_, 1.0))):
        ys_ = [1.0, LB[o] ** a_, LB[o] ** c_]
        ax.plot([0, 1, 2], ys_, color=MCOL[l], lw=1.2, alpha=0.9, zorder=3)
        ax.scatter([0, 1, 2], ys_, s=20, color=[DS_C, BT_C, IED_C], edgecolor="white", lw=0.5, zorder=4)
        ax.plot([2.04, 2.13], [ys_[2], ly], color=MCOL[l], lw=0.4, alpha=0.6)
        ax.text(2.15, ly, l, fontsize=5.0, color=MCOL[l], va="center")
    ax.axhline(1, color=FAINT, lw=0.5, ls=(0, (2, 2)))
    ax.set_yscale("log", base=2)
    ratio_axis(ax, o)
    ax.set_xlim(-0.3, 2.5)
    ax.set_xticks([0, 1, 2])
    ax.set_xticklabels(["own DS2", "BT", "IED"], fontsize=5.6)
    clean(ax, 5.2)
    top_text(ax, 1, "%s \u00b7 %d/5" % (F.pstr(r.p_excess_BT), r.up_BT),
             F.C_POS if r.p_excess_BT < 0.05 else SOFT)
    top_text(ax, 2, "%s \u00b7 %d/5" % (F.pstr(r.p_excess_IED), r.up_IED),
             F.C_POS if r.p_excess_IED < 0.05 else SOFT)
y += 4 * (HR + 0.52) + 0.05
F.note(fig, 0.5, y,
       "Left: exact Mann-Whitney, 7 against 5 mice (the smallest P it can reach is 0.0025, which is complete "
       "separation). Right: within-mouse permutation, 5,000 shuffles of the DS2 / BT (IED) labels inside each mouse, "
       "the DS2 line refitted each time. The one cell result that falls below its DS2s, lower-blade IEDs, rests on m3, "
       "which has 7 IEDs.", 7.5, size=5.8)
save(fig, 2)

# ================================================================== page 3: the curves


def smooth_fit(D, x, yv, n_boot=200):
    D = D[[x, yv, "lab"]].dropna()
    D = D[D[x] > 0]
    lx = np.log(D[x].to_numpy())
    grid = np.linspace(np.percentile(lx, 5), np.percentile(lx, 95), 60)
    b = np.polyfit(lx, D[yv], 1)
    fit = np.polyval(b, grid)
    labs = D.lab.unique()
    boots = []
    for _r in range(n_boot):
        parts = []
        for l in rng.choice(labs, len(labs)):
            d = D[D.lab == l]
            parts.append(d.iloc[rng.integers(0, len(d), len(d))])
        B = pd.concat(parts)
        boots.append(np.polyval(np.polyfit(np.log(B[x]), B[yv], 1), grid))
    boots = np.array(boots)
    return np.exp(grid), fit, np.percentile(boots, 2.5, axis=0), np.percentile(boots, 97.5, axis=0)


fig, y = F.page("The input\u2013output curves, blade by blade: the IED+ curves are lifted, not steepened",
                "INPUT\u2013OUTPUT \u00b7 THE CURVES", 3)
y += 0.3
F.note(fig, 0.5, y, "Each event a faint point; each group's line is output against the logarithm of its input, with a "
       "95% band from resampling mice and then events within them. The arrow is the lift of IED+ DS2s over WT DS2s "
       "at the WT median sink.", 7.5, size=6.0, color=SOFT)
y += 0.45
W_, H_ = 3.15, 2.85
for i, b in enumerate(("up", "lo")):
    for j, o in enumerate(("hf", "cells")):
        x0, y0 = 0.95 + j * 3.75, y + i * (H_ + 0.85)
        x, yv = "%s_in" % b, "%s_%s" % (b, o)
        ax = F.axes_in(fig, x0, y0 + 0.12, W_, H_)
        for g in range(4):
            D = gsel(E, g)
            ax.scatter(D[x], D[yv], s=1.2, color=GROUPS[g][3], alpha=0.10 if g < 2 else 0.22, lw=0,
                       rasterized=True, zorder=1)
        fits = {}
        for g in range(4):
            gx, fy, lo_, hi_ = smooth_fit(gsel(E, g), x, yv)
            fits[g] = (gx, fy)
            ax.fill_between(gx, lo_, hi_, color=GROUPS[g][3], alpha=0.20, lw=0, zorder=2)
            ax.plot(gx, fy, color=GROUPS[g][3], lw=2.0, zorder=4, solid_capstyle="round")
        gx, fy, _l, _h = smooth_fit(E, x, yv, n_boot=0) if False else smooth_fit(E, x, yv, n_boot=50)
        ax.plot(gx, fy, color=INK, lw=0.9, ls=(0, (4, 2)), zorder=5)
        r = stat(b, o)
        xref = r.xref
        y_w = np.interp(np.log(xref), np.log(fits[0][0]), fits[0][1])
        y_i = np.interp(np.log(xref), np.log(fits[1][0]), fits[1][1])
        ax.annotate("", xy=(xref, y_i), xytext=(xref, y_w), zorder=6,
                    arrowprops=dict(arrowstyle="-|>", color=INK, lw=0.9, shrinkA=0, shrinkB=0, mutation_scale=7))
        ax.text(xref * 1.1, (y_w + y_i) / 2, xr(r.at_ied - r.at_wt, o), fontsize=7.0, weight="bold", color=INK,
                va="center", zorder=7, bbox=dict(boxstyle="round,pad=0.2", fc="white", ec="none", alpha=0.9))
        ax.set_xscale("log")
        lo_x = np.nanpercentile(E[x][E[x] > 0], 1)
        hi_x = np.nanpercentile(E[x], 99.5)
        ax.set_xlim(max(lo_x, 0.5), hi_x)
        tk = [t_ for t_ in (1, 2, 5, 10, 20, 50) if max(lo_x, 0.5) <= t_ <= hi_x]
        ax.set_xticks(tk)
        ax.set_xticklabels(["%g" % t_ for t_ in tk])
        ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
        ylo, yhi = np.nanpercentile(E[yv], [1, 99])
        ax.set_ylim(ylo, yhi)
        ax.set_xlabel("%s sink (\u00d7 the recording's own noise)" % BWORD[b], fontsize=5.8, color="#4b5563")
        ax.set_ylabel(("fast power, %s (log10 vs baseline)" % BAND_TXT) if o == "hf"
                      else "cells (log2 vs baseline)", fontsize=5.8, color="#4b5563")
        clean(ax, 5.2)
        fig.text(x0 / 8.5, 1 - (y0 + 0.05) / 11, "%s \u00b7 %s" % ("Fast power" if o == "hf" else "Cells", BWORD[b]),
                 fontsize=7.2, weight="bold", color=INK, ha="left", va="bottom")
hs = [Line2D([], [], color=GROUPS[g][3], lw=2.0, label=GROUPS[g][0]) for g in range(4)]
hs.append(Line2D([], [], color=INK, lw=0.9, ls=(0, (4, 2)), label="type-blind, every event"))
yl = y + 2 * (H_ + 0.85) + 0.05
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.95 / 8.5, 1 - yl / 11), ncol=5, frameon=False,
           fontsize=6.0, handletextpad=0.4, columnspacing=1.4)
F.note(fig, 0.5, yl + 0.32,
       "The lines are straight on a logarithmic input, which is what each group's binned medians do (io_curves.csv). "
       "Gain (the slope) does not differ between WT and IED+ DS2s at the mouse level for any blade or output (P "
       "0.20\u20130.88), so the IED+ curve is the WT curve moved up. BTs and IEDs sit above their own DS2s in fast "
       "power across their whole range, and on them in cells.", 7.5, size=5.8)
save(fig, 3)

# ================================================================== page 4: the band
fig, y = F.page("The output's band, chosen by the data: %s is where fast power follows the sink" % BAND_TXT,
                "INPUT\u2013OUTPUT \u00b7 THE BAND", 4)
y += 0.4
F.letter(fig, 0.5, y, "a", "The average event's spectrum, depth-averaged, over time.", width=7.5)
y += 0.18
for g in range(4):
    per = []
    for lab in LABS:
        q = E[E.lab == lab].reset_index(drop=True)
        m = ((q.grp == GROUPS[g][1]) & (q.kind == GROUPS[g][2])).to_numpy()
        if m.sum() >= 5:
            per.append(M[lab + "|spec"][m].astype(np.float32).mean(axis=0))
    A = np.mean(per, axis=0)[:, EVT]
    ax = F.axes_in(fig, 0.95 + g * 1.66, y, 1.52, 2.3)
    im = ax.imshow(A, aspect="auto", cmap=CM_OUT, vmin=0, vmax=2.6, origin="lower",
                   extent=[TT[0], TT[-1], FREQS[0], FREQS[-1]], interpolation="bilinear", rasterized=True)
    for f_ in (250, 475):
        ax.axhline(f_, color="white", lw=0.6, ls=(0, (3, 2)), alpha=0.9)
    ax.set_title(GROUPS[g][0], fontsize=6.6, color=GROUPS[g][3], weight="bold", pad=4)
    ax.set_yticks([100, 250, 475, 800] if g == 0 else [])
    ax.set_xticks([-40, 0, 40])
    ax.set_xlabel("ms", fontsize=5.4, color="#4b5563")
    if g == 0:
        ax.set_ylabel("Hz", fontsize=5.6, color="#4b5563")
    clean(ax, 5.0, left=(g == 0))
cbar(fig, im, 0.95 + 4 * 1.66 - 0.08, y, 2.3, "log10 power vs baseline", [0, 1, 2])
y += 2.95
F.letter(fig, 0.5, y, "b", "How far each frequency rises, by group.", width=3.5)
F.letter(fig, 4.4, y, "c", "How closely each frequency follows the sink.", width=3.5)
y += 0.15
ax = F.axes_in(fig, 0.95, y, 3.0, 2.3)
rho_all = []
for lab in LABS:
    hf_ = (M[lab + "|hf_up"] + M[lab + "|hf_lo"]) / 2
    xin = E[E.lab == lab].in_mean.to_numpy()
    rho_all.append([st.spearmanr(xin, hf_[:, j])[0] for j in range(len(FREQS))])
rho_all = np.array(rho_all)
for g in range(4):
    per = []
    for lab in LABS:
        q = E[E.lab == lab].reset_index(drop=True)
        hf_ = (M[lab + "|hf_up"] + M[lab + "|hf_lo"]) / 2
        m = ((q.grp == GROUPS[g][1]) & (q.kind == GROUPS[g][2])).to_numpy()
        if m.sum() >= 5:
            per.append(np.median(hf_[m], axis=0))
    per = np.array(per)
    mu, se = per.mean(axis=0), per.std(axis=0, ddof=1) / np.sqrt(len(per))
    ax.fill_between(FREQS, mu - se, mu + se, color=GROUPS[g][3], alpha=0.18, lw=0)
    ax.plot(FREQS, mu, color=GROUPS[g][3], lw=1.8, label=GROUPS[g][0])
ax.axvspan(250, 475, color="#fde3b4", alpha=0.55, lw=0, zorder=0)
ax.set_xlabel("Hz", fontsize=5.8, color="#4b5563")
ax.set_ylabel("event over baseline, log10 power", fontsize=5.8, color="#4b5563")
ax.legend(fontsize=5.4, frameon=False, loc="upper right")
clean(ax, 5.2)
ax = F.axes_in(fig, 4.75, y, 3.0, 2.3)
for r_ in rho_all:
    ax.plot(FREQS, r_, color=FAINT, lw=0.6)
mr = np.nanmean(rho_all, axis=0)
ax.plot(FREQS, mr, color=INK, lw=2.0)
ax.axvspan(250, 475, color="#fde3b4", alpha=0.55, lw=0, zorder=0)
ax.axhline(0.95 * np.nanmax(mr), color=F.C_POS, lw=0.7, ls=(0, (3, 2)))
ax.text(FREQS[-1], 0.95 * np.nanmax(mr) + 0.01, "95% of the best", fontsize=5.0, color=F.C_POS, ha="right",
        va="bottom")
ax.set_xlabel("Hz", fontsize=5.8, color="#4b5563")
ax.set_ylabel("Spearman with the sink, within mouse", fontsize=5.8, color="#4b5563")
clean(ax, 5.2)
y += 2.85
F.note(fig, 0.5, y, "Morlet wavelets, 7 cycles, every 25 Hz from 100 to 800 Hz on the 2 kHz reads; each blade's "
       "contacts averaged; the event window \u22125 to +10 ms over the same event's \u221275 to \u221245 ms. Thin "
       "lines in c: each mouse. Below 250 Hz the dentate spike's own slow waveform fills the spectrum (the WT curve "
       "peaks there); 250\u2013475 Hz is every frequency within 5% of the best tracking. A sharp IED edge also spreads "
       "power upward, a caveat for the BT and IED excess, less for IED+ against WT.", 7.5, size=5.8)
save(fig, 4)

# ================================================================== page 5: the cells
fig, y = F.page("The cells: a 10 ms burst at the peak, bigger in IED+ mice; after BTs and IEDs the firing falls off "
                "faster", "INPUT\u2013OUTPUT \u00b7 THE CELLS", 5)
y += 0.4
F.letter(fig, 0.5, y, "a", "The blade's Kilosort units around the event (each mouse's average, then the mice's, "
         "\u00b11 SE across mice).", width=7.5)
y += 0.15
CWIN = (-7, 3)
for i, b in enumerate(("up", "lo")):
    ax = F.axes_in(fig, 0.95 + i * 3.75, y, 3.1, 2.2)
    for g in range(4):
        per = []
        for lab in LABS:
            q = E[E.lab == lab].reset_index(drop=True)
            m = ((q.grp == GROUPS[g][1]) & (q.kind == GROUPS[g][2])).to_numpy()
            if m.sum() >= 5:
                H = M["%s|psth_%s" % (lab, b)].astype(float)
                per.append(H[m].mean(axis=0) / max(H[:, PT < -30].mean(), 1e-9))
        per = np.array(per)
        mu = per.mean(axis=0)
        se = per.std(axis=0, ddof=1) / np.sqrt(len(per))
        ax.fill_between(PT, mu - se, mu + se, color=GROUPS[g][3], alpha=0.18, lw=0)
        ax.plot(PT, mu, color=GROUPS[g][3], lw=1.6, label=GROUPS[g][0])
    ax.axvspan(*CWIN, color="#e8f3e3", lw=0, zorder=0)
    ax.axhline(1, color=FAINT, lw=0.5, ls=(0, (2, 2)))
    ax.set_yscale("log", base=2)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda t_, _p: "\u00d7%g" % t_))
    ax.set_xlim(-40, 40)
    ax.set_xlabel("ms from the event's peak", fontsize=5.8, color="#4b5563")
    ax.set_ylabel("rate, \u00d7 the pre-event rate", fontsize=5.8, color="#4b5563")
    fig.text((0.95 + i * 3.75) / 8.5, 1 - (y - 0.04) / 11, BWORD[b].capitalize(), fontsize=7, weight="bold",
             color=INK, ha="left", va="bottom")
    clean(ax, 5.2)
    if i == 0:
        ax.legend(fontsize=5.4, frameon=False, loc="upper left")
y += 2.75
F.letter(fig, 0.5, y, "b", "Every event's units over time, each group sorted by its sink, smallest at the left.",
         width=7.5)
y += 0.18
for g in range(4):
    D = gsel(E, g)
    rows_ = []
    for r in D.sort_values("in_mean").itertuples():
        j = int(np.searchsorted(IDX[r.lab], r.Index))
        rows_.append(EVM[r.lab][2][j])
    A = np.log2(np.maximum(running(np.array(rows_), 25 if g < 2 else 9), 1e-3))
    ax = F.axes_in(fig, 0.95 + g * 1.66, y, 1.52, 2.1)
    im = heat(ax, A.T, [0, len(A), PT[-1], PT[0]], 0, 4.2, CM_OUT)
    ax.set_ylim(40, -40)
    ax.set_title("%s \u00b7 %d" % (GROUPS[g][0], len(A)), fontsize=6.4, color=GROUPS[g][3], weight="bold", pad=4)
    ax.set_xticks([])
    ax.set_yticks([-30, 0, 30] if g == 0 else [])
    if g == 0:
        ax.set_ylabel("ms", fontsize=5.6, color="#4b5563")
    clean(ax, 5.0, left=(g == 0))
cbar(fig, im, 0.95 + 4 * 1.66 - 0.08, y, 2.1, "log2 rate vs baseline", [0, 2, 4])
y += 2.55
F.letter(fig, 0.5, y, "c", "How many units each blade has.", width=7.5)
y += 0.12
ax = F.axes_in(fig, 0.95, y, 6.8, 1.05)
xx = np.arange(len(LABS))
ax.bar(xx - 0.19, [META[l]["units_up"] for l in LABS], 0.36, color="#c9d6e6", label="upper blade", lw=0)
ax.bar(xx + 0.19, [META[l]["units_lo"] for l in LABS], 0.36, color=DS_C, label="lower blade", lw=0)
ax.set_xticks(xx)
ax.set_xticklabels(LABS, fontsize=5.4)
for t_ in ax.get_xticklabels():
    t_.set_color(WT_C if t_.get_text() in CTL else F.C_POS)
ax.set_ylabel("units", fontsize=5.6, color="#4b5563")
ax.legend(fontsize=5.2, frameon=False, ncol=2, loc="upper left")
clean(ax, 5.0)
y += 1.4
F.note(fig, 0.5, y, "The lab's own Kilosort sorts of these sessions (no re-sorting), Neuralynx clock: the population "
       "burst peaks within 2.5 ms of the sink peak in all 12. Every unit, good and multi-unit, placed at its median "
       "depth; a blade's units sit between its sink and halfway to the other. Green: the window the cells are counted "
       "in, where the type-blind population rate stands above half its peak, set before any group was compared.",
       7.5, size=5.8)
save(fig, 5)

# ================================================================== page 6: the ICA
fig, y = F.page("ICA, event by event: in 10 of 12 recordings one generator drives both blades together",
                "INPUT\u2013OUTPUT \u00b7 THE ICA", 6)
y += 0.4
F.note(fig, 0.5, y, "Type-blind ICA over every event's CSD at the peak, recording by recording (PCA to 90% of the "
       "variance, 2\u20136 components). Each component's loading against depth on the recording's own V; filled: the "
       "generator whose sink sits on the blades' sinks.", 7.5, size=6.0, color=SOFT)
y += 0.5
pal = ["#9aa5b1", "#c9b79c", "#a3b18a", "#b8a1c9", "#d1a3a4", "#9fb8c9"]
wq, hq = 1.05, 1.6
for k, lab in enumerate(LABS):
    rr, cc_ = divmod(k, 6)
    ax = F.axes_in(fig, 0.72 + cc_ * (wq + 0.2), y + rr * (hq + 0.5), wq, hq)
    mt = META[lab]
    A = M[lab + "|ica_A"]
    span = M[lab + "|ica_span"]
    u = (span - mt["up"]) / float(mt["lo"] - mt["up"])
    pick = mt["ica_pick"]["up"]
    col = WT_C if lab in CTL else MCOL[lab]
    for j in range(A.shape[1]):
        a_ = A[:, j] / np.max(np.abs(A[:, j]))
        if j == pick:
            ax.fill_betweenx(u, 0, a_, where=a_ < 0, interpolate=True, color=CM_IN(0.15), alpha=0.85, lw=0, zorder=3)
            ax.fill_betweenx(u, 0, a_, where=a_ >= 0, interpolate=True, color=CM_IN(0.85), alpha=0.85, lw=0, zorder=3)
            ax.plot(a_, u, color=INK, lw=0.8, zorder=4)
        else:
            ax.plot(a_, u, color=pal[j % len(pal)], lw=0.7, zorder=2)
    if mt["ica_pick"]["lo"] != pick:
        a_ = A[:, mt["ica_pick"]["lo"]] / np.max(np.abs(A[:, mt["ica_pick"]["lo"]]))
        ax.plot(a_, u, color=INK, lw=0.8, ls=(0, (2, 1)), zorder=4)
    for uu in (0, 1):
        ax.axhline(uu, color=FAINT, lw=0.4, ls=(0, (2, 2)))
    ax.axvline(0, color=FAINT, lw=0.4)
    ax.set_ylim(1.45, -0.45)
    ax.set_xlim(-1.1, 1.1)
    ax.set_xticks([])
    ax.set_yticks([0, 1] if cc_ == 0 else [])
    if cc_ == 0:
        ax.set_yticklabels(["upper sink", "lower sink"])
    clean(ax, 4.8, left=(cc_ == 0))
    ax.spines["bottom"].set_visible(False)
    shared = mt["ica_pick"]["up"] == mt["ica_pick"]["lo"]
    ax.set_title("%s\n%s" % (lab, "one for both" if shared else "one per blade"), fontsize=5.6, color=col, pad=3,
                 linespacing=1.15, weight="bold")
y += 2 * (hq + 0.5) + 0.05
rs_up = [st.spearmanr(E[E.lab == l].up_in, E[E.lab == l].up_ica)[0] for l in LABS]
rs_lo = [st.spearmanr(E[E.lab == l].lo_in, E[E.lab == l].lo_ica)[0] for l in LABS]
F.letter(fig, 0.5, y, "b", "The generator's sink follows the raw sink event by event (Spearman, each mouse).",
         width=7.5)
y += 0.15
ax = F.axes_in(fig, 0.95, y, 6.8, 1.3)
xx = np.arange(len(LABS))
ax.scatter(xx - 0.12, rs_up, s=26, color="#c9d6e6", edgecolor=INK, lw=0.4, label="upper blade", zorder=3)
ax.scatter(xx + 0.12, rs_lo, s=26, color=DS_C, edgecolor="white", lw=0.4, label="lower blade", zorder=3)
ax.set_ylim(0, 1.02)
ax.set_xticks(xx)
ax.set_xticklabels(LABS, fontsize=5.4)
for t_ in ax.get_xticklabels():
    t_.set_color(WT_C if t_.get_text() in CTL else F.C_POS)
ax.set_ylabel("Spearman", fontsize=5.6, color="#4b5563")
ax.legend(fontsize=5.2, frameon=False, ncol=2, loc="lower left")
clean(ax, 5.0)
y += 1.7
ic = [stat(b, o, "ICA generator's sink") for b in ("up", "lo") for o in ("hf", "cells")]
F.letter(fig, 0.5, y, "c", "With the generator's sink as the input, the answers stand.", width=7.5)
y += 0.15
labels_ = ["fast power, upper", "cells, upper", "fast power, lower", "cells, lower"]
for k, (r, nm) in enumerate(zip(ic, labels_)):
    o = "hf" if "fast" in nm else "cells"
    x0 = 0.6 + k * 1.9
    big_number(fig, x0, y + 0.42, xr(r.at_ied - r.at_wt, o), "IED+ over WT, " + nm, "mice P %s" % F.pnum(r.p_at),
               DS_C)
    fig.text(x0 / 8.5, 1 - (y + 1.0) / 11, "BT %s \u00b7 IED %s over own DS2" % (xr(r.excess_BT, o),
                                                                                    xr(r.excess_IED, o)),
             fontsize=5.6, color=INK, ha="left", va="top")
save(fig, 6)

# ================================================================== page 7: the numbers
fig, y = F.page("Every test", "INPUT\u2013OUTPUT \u00b7 THE NUMBERS", 7)
y += 0.3
cols = [0.55, 1.45, 2.2, 3.15, 3.95, 4.7, 5.65, 6.6, 7.45]
heads = ["blade", "output", "input", "IED+ / WT\nsame sink", "P mice", "P mixed", "BT / own\nDS2", "IED / own\nDS2",
         "type-blind\nSpearman"]
for x_, h in zip(cols, heads):
    F.put(fig, x_, y, h, 0.9, size=5.8, weight="bold", color=SOFT)
y += 0.4
for k, r in enumerate(SD.itertuples()):
    o = r.output
    if k % 2 == 0:
        fig.add_artist(matplotlib.patches.Rectangle((0.5 / 8.5, 1 - (y + 0.33) / 11), 7.5 / 8.5, 0.4 / 11,
                                                    transform=fig.transFigure, color="#f6f7f9", lw=0, zorder=0))
    cells_ = [r.blade.replace(" blade", ""), "fast power" if o == "hf" else "cells",
              "sink" if r.input == "sink" else "ICA", xr(r.at_ied - r.at_wt, o), F.pstr(r.p_at),
              F.pstr(r.p_mixed_offset), "%s  %d/5\n%s" % (xr(r.excess_BT, o), r.up_BT, F.pstr(r.p_excess_BT)),
              "%s  %d/5\n%s" % (xr(r.excess_IED, o), r.up_IED, F.pstr(r.p_excess_IED)),
              "%.2f  %d/12\n%s" % (r.blind_rho, r.blind_up, F.pstr(r.blind_p))]
    ps_ = [None, None, None, None, r.p_at, r.p_mixed_offset, r.p_excess_BT, r.p_excess_IED, r.blind_p]
    for x_, c_, p_ in zip(cols, cells_, ps_):
        F.put(fig, x_, y, c_, 0.92, size=5.6, color=(F.C_POS if (p_ is not None and p_ < 0.05) else INK))
    y += 0.4
y += 0.2
F.note(fig, 0.5, y,
       "IED+ / WT: each mouse's own DS2 line (output on input, least squares) read at the WT DS2s' median input; the "
       "median IED+ mouse over the median WT mouse; P mice = exact Mann-Whitney, 7 against 5 (smallest possible "
       "0.0025); P mixed = every DS2 event, output ~ input \u00d7 group, random intercept per mouse. BT (IED) / own "
       "DS2: inside each IED+ mouse, its BTs (IEDs) against its own DS2 line at the same input; how many of the five "
       "lie above; within-mouse permutation, 5,000 shuffles (smallest P 0.0002). Type-blind: Spearman over every "
       "event inside each mouse, the mean of 12, how many are positive, Stouffer. Fast power as \u00d7 power, cells "
       "as \u00d7 spikes. Exploratory: raw P, no correction.", 7.5, size=5.8)
save(fig, 7)
pdf.close()
print("wrote", os.path.join(OUT, "IO_battery_v2.pdf"))
