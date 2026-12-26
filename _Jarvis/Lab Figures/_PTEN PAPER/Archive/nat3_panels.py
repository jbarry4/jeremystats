"""PAPER FIGURE 1, the panels on their own (12-17), so that three layouts can arrange the same drawings.

Every function draws one panel (or one row of three) into a box given in millimetres from the figure's top-left.
nat3_layouts.py places them. The drawings are nat1_figure.py's, unchanged except where a box replaces a fixed
position; the one addition is the fast-power group row, which that figure did not have.

Measures, in the order the layouts use: size (the two blades' sinks), balance, fast power, units; then the four
together.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Ellipse, Polygon, Rectangle  # noqa: E402
from scipy import stats as st  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fr1_final as R  # noqa: E402
import bp1_ds2_blades as M  # noqa: E402
import bm_common as B  # noqa: E402
from bm_common import F, CTL, PTEN, LABS, UG  # noqa: E402
import fu3_pages as U  # noqa: E402

OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\_PTEN PAPER"
MM = 1 / 25.4
INK, SOFT, FAINT = "#1d2433", "#5a6273", "#9aa1ad"
IEDN = [l for l in PTEN if F.subgroup(l) == "IED-"]
IEDP = [l for l in PTEN if F.subgroup(l) == "IED+"]
LOW = [l for l in PTEN if F.ko(l) < 15]
HIGH = [l for l in PTEN if F.ko(l) >= 15]
IO = U.CJ["io"]
GAIN = IO["gain"]                                  # fast power beyond what the sink predicts (dB), per mouse
AXW = {"balance": "Balance", "size": "Size", "fast": "Fast power", "units": "Units recruited"}
RC = {
    "font.family": "Arial", "font.size": 6, "axes.labelsize": 6, "axes.titlesize": 6, "xtick.labelsize": 5.5,
    "ytick.labelsize": 5.5, "axes.linewidth": 0.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
    "xtick.major.size": 2, "ytick.major.size": 2, "xtick.major.pad": 1.5, "ytick.major.pad": 1.5,
    "axes.labelpad": 1.5, "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 0.8,
    "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none", "legend.fontsize": 5.5, "legend.frameon": False}
CTX = {}
STATS = []


def start(w_mm, h_mm):
    plt.rcParams.update(RC)
    fig = plt.figure(figsize=(w_mm * MM, h_mm * MM))
    CTX.clear()
    CTX.update(fig=fig, W=w_mm, H=h_mm, _ov=None)
    del STATS[:]
    return fig


def ax_at(x, y, w, h):
    ax = CTX["fig"].add_axes([x / CTX["W"], 1 - (y + h) / CTX["H"], w / CTX["W"], h / CTX["H"]])
    ax.patch.set_alpha(0)                      # the tinted card behind a measure's panels shows through
    return ax


def letter(x, y, s):
    CTX["fig"].text(x / CTX["W"], 1 - y / CTX["H"], s, fontsize=8, weight="bold", va="top", ha="left")


def head(x, y, s, size=6, color=None, weight="normal"):
    CTX["fig"].text(x / CTX["W"], 1 - y / CTX["H"], s, fontsize=size, va="top", ha="left", color=color or INK,
                    weight=weight)


def _overlay():
    """a transparent axes in millimetre coordinates, for rules and marks that sit outside any panel."""
    if CTX.get("_ov") is None:
        ax = CTX["fig"].add_axes([0, 0, 1, 1], zorder=-5)
        ax.set_xlim(0, CTX["W"])
        ax.set_ylim(CTX["H"], 0)
        ax.axis("off")
        ax.patch.set_alpha(0)
        CTX["_ov"] = ax
    return CTX["_ov"]


def rule(x, y, w, color="#c3c8d1", lw=0.6):
    _overlay().plot([x, x + w], [y, y], color=color, lw=lw, solid_capstyle="butt", zorder=-4)


def block(x, y, w, h, title, kind, note=None):
    """One measure's section: a hairline across the top with its name under it. No fill - the rule and the white
    space around it do the grouping, which is what a journal's typesetter would do."""
    fig = CTX["fig"]
    rule(x, y, w)
    if title:
        n, _, rest = title.partition("  ")
        fig.text(x / CTX["W"], 1 - (y + 2.4) / CTX["H"], n, fontsize=6.8, weight="bold", va="top", color=F.C_POS)
        fig.text((x + 3.4) / CTX["W"], 1 - (y + 2.4) / CTX["H"], rest or n, fontsize=6.8, weight="bold", va="top",
                 color=INK)
    if note:
        fig.text((x + w) / CTX["W"], 1 - (y + 2.6) / CTX["H"], note, fontsize=5, va="top", ha="right", color=SOFT)


def legend_block(x, y, w, title, body, size=5.6):
    """the figure legend, set under the panels at the figure's own width."""
    fig = CTX["fig"]
    rule(x, y, w, color="#9aa1ad", lw=0.8)
    hin = F.put(fig, x * MM, (y + 3.0) * MM, title, w * MM, size=size + 0.4, weight="bold", line=1.3)
    return F.put(fig, x * MM, (y + 3.0) * MM + hin + 0.03, body, w * MM, size=size, color="#2b3240", line=1.42) / MM


def pstr(p):
    return "P = %.2g" % p if p >= 0.001 else "P = %.0e" % p


def dot(ax, x, y, l, s=None, z=4):
    ax.scatter([x], [y], s=s or (7 if l != "m7" else 8), marker=F.marker_of(l), color=F.color_of(l),
               edgecolor="white", linewidth=0.3, zorder=z)


def welch(a, b):
    return float(st.ttest_ind(b, a, equal_var=False).pvalue)


def other_tests(a, b):
    import itertools
    a, b = np.asarray(a, float), np.asarray(b, float)
    mw = float(st.mannwhitneyu(b, a, alternative="two-sided", method="exact").pvalue)
    x = np.r_[a, b]
    n, k = x.size, b.size
    d0, tot = abs(b.mean() - a.mean()), x.sum()
    hits = cnt = 0
    for idx in itertools.combinations(range(n), k):
        sb = x[list(idx)].sum()
        hits += abs(sb / k - (tot - sb) / (n - k)) >= d0 - 1e-12
        cnt += 1
    return mw, hits / cnt


def groups_panel(ax, v, kind, ylabel=None, names=(), what="", small=False):
    order = ([("Ctrl", CTL), ("IED\u2212", IEDN), ("IED+", IEDP)] if kind == "ied" else
             [("Ctrl", CTL), ("Low\nKO", LOW), ("High\nKO", HIGH)])
    rng = np.random.RandomState(3)
    for k, (_, mice) in enumerate(order):
        xs = k + (rng.rand(len(mice)) - 0.5) * 0.32
        for x, l in zip(xs, mice):
            dot(ax, x, v[l], l, s=5.5 if small else None)
        ax.plot([k - 0.27, k + 0.27], [np.mean([v[l] for l in mice])] * 2, color=INK, lw=0.8, zorder=5,
                solid_capstyle="butt")
    vals = [v[l] for l in LABS]
    lo, hi = min(vals), max(vals)
    span = hi - lo
    sig = []
    for i, j in ((0, 1), (0, 2), (1, 2)):
        aa, bb = [v[l] for l in order[i][1]], [v[l] for l in order[j][1]]
        p = welch(aa, bb)
        mw, pm = other_tests(aa, bb)
        STATS.append((what, ("%s vs %s" % (order[i][0], order[j][0])).replace("\n", " "), "Welch", p, mw, pm))
        if p < 0.05:
            sig.append((i, j, p))
    top = hi + 0.08 * span
    for n_, (i, j, p) in enumerate(sorted(sig, key=lambda t: t[1] - t[0])):
        yb = top + n_ * 0.27 * span
        ax.plot([i, i, j, j], [yb - 0.03 * span, yb, yb, yb - 0.03 * span], color=INK, lw=0.5)
        ax.text((i + j) / 2, yb + 0.015 * span, pstr(p), ha="center", va="bottom", fontsize=4.8)
    ax.set_ylim(lo - 0.08 * span, top + max(len(sig), 0.4) * 0.27 * span + 0.02 * span)
    ax.set_xticks(range(3))
    # a panel narrower than about 19 mm cannot carry "IED-" and "IED+" side by side
    w_mm = ax.get_position().width * CTX["W"]
    short = ["Ctrl", "IED−", "IED+"] if kind == "ied" else ["Ctrl", "Low\nKO", "High\nKO"]
    if w_mm < 19:
        short = ["Ctrl", "IED−", "IED+"] if kind == "ied" else ["Ctrl", "Low", "High"]
        short = [s.replace("\n", " ") for s in short]
    ax.set_xticklabels(short, fontsize=4.6 if w_mm < 19 else (5 if small else 5.5))
    ax.tick_params(axis="x", length=0)
    ax.set_xlim(-0.55, 2.55)
    if ylabel:
        ax.set_ylabel(ylabel)


def ko_panel(ax, v, ylim, names=(), what="", small=False):
    for l in LABS:
        dot(ax, F.ko(l), v[l], l, s=5.5 if small else None)
        if l in names:
            ax.text(F.ko(l) + 1.0, v[l], l, fontsize=4.5, color=SOFT, va="center")
    x = np.array([F.ko(l) for l in LABS])
    y = np.array([v[l] for l in LABS])
    sl, ic = st.theilslopes(y, x)[:2]
    xx = np.array([0, 29])
    ax.plot(xx, ic + sl * xx, color=INK, lw=0.7, ls=(0, (3, 1.5)), zorder=2)
    rho, p = st.spearmanr(x, y)
    STATS.append((what, "against % knockout, all mice", "Spearman rho %+.2f" % rho, float(p), None, None))
    ax.text(0.98, 1.0, "\u03c1 = %+.2f\n%s" % (rho, pstr(p)), transform=ax.transAxes, ha="right", va="top",
            fontsize=4.8, color=SOFT)
    ax.set_xlim(-3, 31)
    ax.set_xticks([0, 10, 20, 30])
    ax.set_ylim(*ylim)
    ax.set_xlabel("PTEN knockout (%)")


def measure_row(x, y, w, h, v, ylabel, names=(), what="", gap=3.0, small=False):
    """the three ways of cutting one measure, sharing a y range: IED groups | knockout groups | against % knockout."""
    w1 = (w - 2 * gap) * 0.33
    w2 = (w - 2 * gap) * 0.30
    w3 = w - 2 * gap - w1 - w2
    a1 = ax_at(x, y, w1, h)
    a2 = ax_at(x + w1 + gap, y, w2, h)
    a3 = ax_at(x + w1 + w2 + 2 * gap, y, w3, h)
    groups_panel(a1, v, "ied", ylabel, names, what, small)
    groups_panel(a2, v, "ko", None, (), what, small)
    lo = min(a1.get_ylim()[0], a2.get_ylim()[0])
    hi = max(a1.get_ylim()[1], a2.get_ylim()[1])
    a1.set_ylim(lo, hi)
    a2.set_ylim(lo, hi)
    a2.set_yticklabels([])
    ko_panel(a3, v, (lo, hi), names, what, small)
    a3.set_yticklabels([])
    return a1, a2, a3


def profiles(x, y, w, h, titles=True):
    """the representative shape: every mouse's average DS2, by group."""
    gap = 1.6
    pw = (w - 2 * gap) / 3
    axs = []
    for k, (title, mice) in enumerate([("Control (7)", CTL), ("Low KO, 4\u20135% (3)", LOW),
                                       ("High KO, 19\u201328% (6)", HIGH)]):
        ax = ax_at(x + k * (pw + gap), y, pw, h)
        for l in mice:
            p = B.uprofile(l, (2,), scale=False) / M.REF2
            ax.plot(p, UG, color=F.C_CTL if l in CTL else F.color_of(l), lw=0.6 if l in CTL else 0.8,
                    ls=(0, (2, 1)) if l == "m7" else "-")
        ax.axvline(0, color=FAINT, lw=0.4)
        for yv in (0, 1):
            ax.axhline(yv, color=FAINT, lw=0.4, ls=(0, (1, 1)))
        ax.set_ylim(1.6, -0.6)
        ax.set_xlim(-2.6, 1.6)
        ax.set_xticks([-2, -1, 0, 1])
        if titles:
            ax.set_title(title, fontsize=5.3, pad=2)
        ax.set_yticks([0, 0.5, 1])
        ax.set_yticklabels(["Upper\nblade", "Mid", "Lower\nblade"] if k == 0 else [], fontsize=5)
        if k == 1:
            ax.set_xlabel("CSD (sink left)")
        axs.append(ax)
    return axs


def compass(ax, xs, ys, ell, slope, ylabel, ylim, labels_more, labels_less, more_right=False, names=True):
    xl = (-2.6, 1.6)
    ax.set_xlim(*xl)
    ax.set_ylim(*ylim)
    xx = np.array(xl)
    ax.fill_between(xx, slope * xx, ylim[1], color="#f7eef3", lw=0, zorder=0)
    ax.fill_between(xx, ylim[0], slope * xx, color="#eef3f7", lw=0, zorder=0)
    m, cov, r_ = ell
    w, vv = np.linalg.eigh(np.asarray(cov, float))
    ang = np.degrees(np.arctan2(vv[1, 1], vv[0, 1]))
    ax.add_patch(Ellipse(m, 2 * r_ * np.sqrt(w[1]), 2 * r_ * np.sqrt(w[0]), angle=ang, fill=False, ec=INK, lw=0.6,
                         ls=(0, (3, 1.5)), zorder=1))
    ax.plot(xx, slope * xx, color=SOFT, lw=0.6, ls=(0, (2, 1)), zorder=1)
    ax.axhline(0, color="#d9dce2", lw=0.4, zorder=0.5)
    ax.axvline(0, color="#d9dce2", lw=0.4, zorder=0.5)
    for l in CTL + PTEN:
        ctl = l in CTL
        ax.plot([0, xs[l]], [0, ys[l]], color=F.C_CTL if ctl else F.color_of(l), lw=0.5 if ctl else 0.9,
                ls=(0, (2, 1)) if l == "m7" else "-", zorder=2 if ctl else 3)
        dot(ax, xs[l], ys[l], l, s=4 if ctl else 7, z=5)
        if not ctl and names:
            ux, uy = xs[l] / (xl[1] - xl[0]), ys[l] / (ylim[1] - ylim[0])
            nn = np.hypot(ux, uy) or 1.0
            ux, uy = ux / nn, uy / nn
            ax.annotate(l, (xs[l], ys[l]), xytext=(4.0 * ux, 4.0 * uy), textcoords="offset points", fontsize=4.3,
                        color=SOFT, ha="left" if ux > 0.35 else ("right" if ux < -0.35 else "center"),
                        va="bottom" if uy > 0.35 else ("top" if uy < -0.35 else "center"), zorder=6)
    if more_right:
        ax.text(xl[1] - 0.08, ylim[1] - 0.03 * (ylim[1] - ylim[0]), labels_more, fontsize=4.6, color=F.C_POS,
                va="top", ha="right")
    else:
        ax.text(xl[0] + 0.08, ylim[1] - 0.03 * (ylim[1] - ylim[0]), labels_more, fontsize=4.6, color=F.C_POS, va="top")
    ax.text(xl[1] - 0.08, ylim[0] + 0.03 * (ylim[1] - ylim[0]), labels_less, fontsize=4.6, color="#3d6f9e",
            ha="right", va="bottom")
    ax.set_xticks([-2, -1, 0, 1])
    ax.set_xticklabels(["\u00d7\u00bc", "\u00d7\u00bd", "\u00d71", "\u00d72"])
    ax.set_xlabel("Sink size vs control")
    ax.set_ylabel(ylabel)


def units_compass(x, y, w, h, names=True):
    ref = np.array([[R.SINK_S[l], R.UN_Y[l]] for l in CTL])
    n_, p_ = ref.shape
    T2c = st.f.ppf(0.95, p_, n_ - p_) * p_ * (n_ - 1.0) / (n_ - p_)
    ax = ax_at(x, y, w, h)
    compass(ax, R.SINK_S, {l: 100 * R.UN_Y[l] for l in LABS},
            (ref.mean(0) * [1, 100], np.cov((ref * [1, 100]).T, ddof=1), float(np.sqrt(T2c * (n_ + 1.0) / n_))),
            100 * R.UN_SLOPE, "Units recruited vs control\n(percentage points)",
            (100 * min(R.UN_Y.values()) - 12, 100 * max(R.UN_Y.values()) + 12), "more cells", "fewer cells",
            more_right=True, names=names)
    return ax


def fast_compass(x, y, w, h, names=True):
    ax = ax_at(x, y, w, h)
    compass(ax, {l: IO["dev"][l]["center"][0] for l in LABS}, {l: IO["dev"][l]["center"][1] for l in LABS},
            (IO["ellipse"]["mean"], IO["ellipse"]["cov"], IO["ellipse"]["radius"]), U.CJ["slope_db_per_doubling"],
            "Fast power vs control (dB)", (-9.5, 7.5), "louder", "quieter", names=names)
    return ax


def flower(x, y, s, legend=True):
    W4 = R.W4
    ax = ax_at(x, y, s, s)
    Dd, Zz, null = W4["dist"], W4["z"], W4["null_95"]
    lim = 5.2
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim, lim)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.patch.set_alpha(0)
    r0, k = 1.0, 0.36
    th = np.linspace(0, 2 * np.pi, 361)
    for rr in (2, 4, 6, 8, 10):
        ax.plot((r0 + rr * k) * np.cos(th), (r0 + rr * k) * np.sin(th), color="#e0e3e8", lw=0.4, zorder=1)
        ax.text(0, r0 + rr * k, "%d" % rr, fontsize=4.3, color=FAINT, ha="center", va="center", zorder=1.5,
                bbox=dict(fc="white", ec="none", pad=0.15))
    ax.plot((r0 + null * k) * np.cos(th), (r0 + null * k) * np.sin(th), color=INK, lw=0.6, ls=(0, (3, 1.5)), zorder=5)
    angs = {l: 72 - i * 144 / 8 for i, l in enumerate(PTEN)}
    angs.update({l: 108 + i * 144 / 6 for i, l in enumerate(CTL)})
    for l in LABS:
        a = np.radians(angs[l])
        u = np.array([np.cos(a), np.sin(a)])
        nrm = np.array([-u[1], u[0]]) * 0.16
        r, tot = r0, Dd[l]
        for key in R.AX:
            seg = Zz[l][key] ** 2 / tot * k
            if seg > 0:
                q = np.array([r * u + nrm, (r + seg) * u + nrm, (r + seg) * u - nrm, r * u - nrm])
                ax.add_patch(Polygon(q, closed=True, fc=R.AX_COL[key], ec="white", lw=0.3, zorder=3,
                                     alpha=1.0 if l in PTEN else 0.55))
            r += seg
        tx, ty = (r + 0.25) * u
        ha = "left" if u[0] > 0.1 else ("right" if u[0] < -0.1 else "center")
        ax.text(tx, ty, l + ("\n%.0f%%" % F.ko(l) if l in PTEN else ""), fontsize=5, ha=ha, va="center",
                color=INK if l in CTL else F.color_of(l), weight="bold", linespacing=0.95)
    ax.text(-1.6, -lim + 0.3, "Control", fontsize=5.5, color=SOFT, ha="right", weight="bold")
    ax.text(1.6, -lim + 0.3, "PTEN, by knockout", fontsize=5.5, color=SOFT, ha="left", weight="bold")
    ga = np.radians(232)
    ax.text((r0 + null * k + 0.15) * np.cos(ga), (r0 + null * k + 0.15) * np.sin(ga), "P = 0.05", fontsize=4.8,
            color=SOFT, ha="right", va="top")
    if legend:
        ax.legend([Rectangle((0, 0), 1, 1, fc=R.AX_COL[q]) for q in R.AX], [AXW[q] for q in R.AX], loc="upper left",
                  bbox_to_anchor=(-0.02, 1.02), handlelength=0.9, handleheight=0.9, borderaxespad=0,
                  labelspacing=0.3)
    return ax


def bars(x, y, w, h):
    Zz = R.W4["z"]
    ax = ax_at(x, y, w, h)
    order = IEDN + IEDP
    for i, l in enumerate(order):
        for j, key in enumerate(R.AX):
            ax.bar(i + (j - 1.5) * 0.2, Zz[l][key], width=0.19, color=R.AX_COL[key], lw=0)
    ax.axhline(0, color=INK, lw=0.5)
    for yv in (-2, 2):
        ax.axhline(yv, color=FAINT, lw=0.4, ls=(0, (3, 1.5)))
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels(["%s\n%.0f%%" % (l, F.ko(l)) for l in order], fontsize=5)
    for t_, l in zip(ax.get_xticklabels(), order):
        t_.set_color(F.color_of(l))
    ax.tick_params(axis="x", length=0)
    ax.set_xlim(-0.6, len(order) - 0.4)
    ax.set_ylabel("Departure from control (s.d.)")
    ax.axvline(len(IEDN) - 0.5, color=FAINT, lw=0.4)
    ax.text((len(IEDN) - 1) / 2, ax.get_ylim()[1], "IED\u2212", ha="center", va="top", fontsize=6, weight="bold",
            color=F.C_NEG)
    ax.text(len(IEDN) + (len(IEDP) - 1) / 2, ax.get_ylim()[1], "IED+", ha="center", va="top", fontsize=6,
            weight="bold", color=F.C_POS)
    return ax


def axis_key(x, y, w, h=6, ncol=4):
    """the four axes' colours, when the flower is drawn without its own legend."""
    ax = ax_at(x, y, w, h)
    ax.axis("off")
    ax.patch.set_alpha(0)
    ax.legend([Rectangle((0, 0), 1, 1, fc=R.AX_COL[q]) for q in R.AX], [AXW[q] for q in R.AX], loc="upper left",
              ncol=ncol, handlelength=0.9, handleheight=0.9, borderaxespad=0, labelspacing=0.3, columnspacing=1.0,
              handletextpad=0.4)
    return ax


def mouse_key(x, y, w, h=8, ncol=2):
    ax = ax_at(x, y, w, h)
    ax.axis("off")
    ax.patch.set_alpha(0)
    hs = [Line2D([], [], ls="", marker="o", ms=3, mfc=F.C_CTL, mec="white", mew=0.3, label="Control"),
          Line2D([], [], ls="", marker="o", ms=3, mfc=F.C_NEG, mec="white", mew=0.3, label="PTEN IED\u2212"),
          Line2D([], [], ls="", marker="o", ms=3, mfc=F.C_POS, mec="white", mew=0.3, label="PTEN IED+"),
          Line2D([], [], ls="", marker="D", ms=2.8, mfc=F.C_NEG, mec="white", mew=0.3, label="m7 (no IEDs, 24% KO)"),
          Line2D([], [], color=INK, lw=0.6, ls=(0, (3, 1.5)), label="P = 0.05, one mouse")]
    ax.legend(handles=hs, loc="upper left", ncol=ncol, handletextpad=0.3, columnspacing=1.0, labelspacing=0.35)
    return ax


def save(name, legend_txt=None):
    os.makedirs(OUT, exist_ok=True)
    fig = CTX["fig"]
    if legend_txt:
        open(os.path.join(OUT, name + "_legend.txt"), "w", encoding="utf-8").write(legend_txt)
    for ext, kw in (("pdf", {}), ("svg", {}), ("png", {"dpi": 450})):
        fig.savefig(os.path.join(OUT, "%s.%s" % (name, ext)), **kw)
    with open(os.path.join(OUT, name + "_stats.tsv"), "w", encoding="utf-8") as f:
        f.write("measure\tcomparison\ttest\tP\tP, exact Mann-Whitney\tP, exact permutation\n")
        for row_ in STATS:
            w, c, t, p = row_[:4]
            mw, pm = (row_[4], row_[5]) if len(row_) > 5 else (None, None)
            f.write("%s\t%s\t%s\t%.4g\t%s\t%s\n" % (w, c, t, p, "" if mw is None else "%.4g" % mw,
                                                    "" if pm is None else "%.4g" % pm))
    plt.close(fig)
    print("wrote", name, flush=True)
