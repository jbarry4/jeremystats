"""PAPER FIGURE (12-16): PTEN vs control DS2s, Nature format, laid out after _PTEN PAPER/Presentation1.pptx.

  python nat1_figure.py   -> _Jarvis/Lab Figures/_PTEN PAPER/Fig_DS2_PTEN.pdf/.png/.svg + Fig_DS2_PTEN_legend.txt

Nature: 183 mm wide (double column), at most 247 mm tall; Arial, 5-7 pt; panel letters 8 pt bold lowercase; lines
0.5 pt; editable text (Type 42). Left column a-e (shape, units, the combined distance by group), right column f-i
(the two input-output compasses, the four-axis flower, each PTEN mouse's departures).
Stats: groups by two-sided Welch's t-test; % knockout by Spearman over all 16 mice (controls at 0); single mice by
Crawford-Howell / Hotelling single-case tests; exploratory, uncorrected.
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
import fr1_final as R  # noqa: E402  (the final report's numbers: UNITS, W4, SINK_S, UN_Y, UN_SLOPE)
import bp1_ds2_blades as M  # noqa: E402
import bm_common as B  # noqa: E402
from bm_common import F, CTL, PTEN, LABS, UG  # noqa: E402
import fu3_pages as U  # noqa: E402

OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\_PTEN PAPER"
NAME = "Fig_DS2_PTEN"
W_MM, H_MM = 183.0, 218.0
MM = 1 / 25.4
plt.rcParams.update({
    "font.family": "Arial", "font.size": 6, "axes.labelsize": 6, "axes.titlesize": 6, "xtick.labelsize": 5.5,
    "ytick.labelsize": 5.5, "axes.linewidth": 0.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
    "xtick.major.size": 2, "ytick.major.size": 2, "xtick.major.pad": 1.5, "ytick.major.pad": 1.5,
    "axes.labelpad": 1.5, "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 0.8,
    "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none", "legend.fontsize": 5.5,
    "legend.frameon": False})
INK, SOFT, FAINT = "#1d2433", "#5a6273", "#9aa1ad"
IEDN = [l for l in PTEN if F.subgroup(l) == "IED-"]
IEDP = [l for l in PTEN if F.subgroup(l) == "IED+"]
fig = plt.figure(figsize=(W_MM * MM, H_MM * MM))
STATS = []                                 # every test drawn, for the legend file


def ax_at(x, y, w, h):
    """axes at x, y (mm from the figure's top-left), w by h mm."""
    return fig.add_axes([x / W_MM, 1 - (y + h) / H_MM, w / W_MM, h / H_MM])


def letter(x, y, s):
    fig.text(x / W_MM, 1 - y / H_MM, s, fontsize=8, weight="bold", va="top", ha="left")


def head(x, y, s):
    fig.text(x / W_MM, 1 - y / H_MM, s, fontsize=6, va="top", ha="left", color=INK)


def pstr(p):
    return "P = %.2g" % p if p >= 0.001 else "P = %.0e" % p


def dot(ax, x, y, l, s=None, z=4):
    ax.scatter([x], [y], s=s or (7 if l != "m7" else 8), marker=F.marker_of(l), color=F.color_of(l),
               edgecolor="white", linewidth=0.3, zorder=z)


def welch(a, b):
    return float(st.ttest_ind(b, a, equal_var=False).pvalue)


def other_tests(a, b):
    """The two exact tests the 12-16 three-test comparison ran next to Welch's, for the stats file: the figure's
    brackets stay Welch, and every comparison carries all three so either choice is documented."""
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


def groups_panel(ax, v, kind, ylabel=None, names=(), what=""):
    """dots by group (IED or knockout groups), the group's mean as a bar, Welch brackets where P < 0.05."""
    if kind == "ied":
        order = [("Ctrl", CTL), ("IED\u2212", IEDN), ("IED+", IEDP)]
    else:
        order = [("Ctrl", CTL), ("Low\nKO", [l for l in PTEN if F.ko(l) < 15]), ("High\nKO", [l for l in PTEN if F.ko(l) >= 15])]
    rng = np.random.RandomState(3)
    for k, (_, mice) in enumerate(order):
        xs = k + (rng.rand(len(mice)) - 0.5) * 0.32
        for x, l in zip(xs, mice):
            dot(ax, x, v[l], l)
        ax.plot([k - 0.27, k + 0.27], [np.mean([v[l] for l in mice])] * 2, color=INK, lw=0.8, zorder=5,
                solid_capstyle="butt")
    vals = [v[l] for l in LABS]
    lo, hi = min(vals), max(vals)
    span = hi - lo
    pairs = [(0, 1), (0, 2), (1, 2)]
    sig = []
    for i, j in pairs:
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
    ax.set_xticks(range(3)); ax.set_xticklabels([o[0] for o in order])
    ax.tick_params(axis="x", length=0)
    ax.set_xlim(-0.55, 2.55)
    if ylabel:
        ax.set_ylabel(ylabel)


def ko_panel(ax, v, ylim, names=(), what=""):
    """value against % knockout, controls at 0; Theil-Sen over all 16 mice (dashed); Spearman over all mice."""
    for l in LABS:
        dot(ax, F.ko(l), v[l], l)
        if l in names:
            ax.text(F.ko(l) + 1.0, v[l], l, fontsize=4.5, color=SOFT, va="center")
    x = np.array([F.ko(l) for l in LABS]); y = np.array([v[l] for l in LABS])
    sl, ic = st.theilslopes(y, x)[:2]
    xx = np.array([0, 29])
    ax.plot(xx, ic + sl * xx, color=INK, lw=0.7, ls=(0, (3, 1.5)), zorder=2)
    rho, p = st.spearmanr(x, y)
    STATS.append((what, "against % knockout, all mice", "Spearman rho %+.2f" % rho, float(p), None, None))
    ax.text(0.98, 1.0, "\u03c1 = %+.2f\n%s" % (rho, pstr(p)), transform=ax.transAxes, ha="right", va="top",
            fontsize=4.8, color=SOFT)
    ax.set_xlim(-3, 31); ax.set_xticks([0, 10, 20, 30])
    ax.set_ylim(*ylim)
    ax.set_xlabel("PTEN knockout (%)")


def row(y, v, ylabel, names=(), what="", x0=10.0):
    """one row: IED groups | knockout groups | % knockout, sharing a y range."""
    a1 = ax_at(x0, y, 24, 19); a2 = ax_at(x0 + 27, y, 22, 19); a3 = ax_at(x0 + 53, y, 22, 19)
    groups_panel(a1, v, "ied", ylabel, names, what)
    groups_panel(a2, v, "ko", None, (), what)
    lo = min(a1.get_ylim()[0], a2.get_ylim()[0]); hi = max(a1.get_ylim()[1], a2.get_ylim()[1])
    a1.set_ylim(lo, hi); a2.set_ylim(lo, hi)
    ko_panel(a3, v, (lo, hi), names, what)
    return a1, a2, a3


# =========================================================== left column
# a: average DS2 per mouse, by group
letter(0, 2, "a")
head(4, 2.6, "Average DS2 of each mouse (CSD at the DS2 peak; control average sink = \u22121)")
for k, (title, mice) in enumerate([("Control (7)", CTL), ("Low KO, 4\u20135% (3)", [l for l in PTEN if F.ko(l) < 15]),
                                   ("High KO, 19\u201328% (6)", [l for l in PTEN if F.ko(l) >= 15])]):
    ax = ax_at(14 + k * 25, 10, 22, 27)
    for l in mice:
        p = B.uprofile(l, (2,), scale=False) / M.REF2
        ax.plot(p, UG, color=F.C_CTL if l in CTL else F.color_of(l), lw=0.6 if l in CTL else 0.8,
                ls=(0, (2, 1)) if l == "m7" else "-")
    ax.axvline(0, color=FAINT, lw=0.4)
    for yv in (0, 1):
        ax.axhline(yv, color=FAINT, lw=0.4, ls=(0, (1, 1)))
    ax.set_ylim(1.6, -0.6); ax.set_xlim(-2.6, 1.6)
    ax.set_xticks([-2, -1, 0, 1])
    ax.set_title(title, fontsize=5.5, pad=2)
    ax.set_yticks([0, 0.5, 1])
    ax.set_yticklabels(["Upper\nblade", "Mid", "Lower\nblade"] if k == 0 else [])
    if k == 1:
        ax.set_xlabel("CSD (sink left)")

# b: each blade's sink
letter(0, 44, "b")
head(4, 44.6, "DS2 sink on each blade (1 = control average deepest DS2 sink)")
row(51, M.UP, "Upper-blade\nsink", names=("m3",), what="upper-blade sink")
row(79, M.LO, "Lower-blade\nsink", names=("m13",), what="lower-blade sink")
# c: balance
letter(0, 106, "c")
head(4, 106.6, "Balance: each DS2's upper-blade share of its sink, upper / (upper + lower)")
row(113, M.SH, "Upper share", names=("m13", "m3", "m33"), what="upper share")
# d: units
letter(0, 140, "d")
head(4, 140.6, "Units recruited: share of the dentate's Kilosort units each DS2 recruits")
row(147, R.UNITS, "Units recruited\n(share)", names=("m26",), what="units recruited")
# e: the combined distance
letter(0, 174, "e")
head(4, 174.6, "Combined distance from the control pattern (balance, size, fast power, units)")
row(181, R.W4["dist"], "Distance\n(control s.d.)", names=(), what="combined distance")

# =========================================================== right column
X0 = 96.0


def compass(ax, xs, ys, ell, slope, ylabel, ylim, labels_more, labels_less, more_right=False):
    xl = (-2.6, 1.6)
    ax.set_xlim(*xl); ax.set_ylim(*ylim)
    xx = np.array(xl)
    ax.fill_between(xx, slope * xx, ylim[1], color="#f7eef3", lw=0, zorder=0)
    ax.fill_between(xx, ylim[0], slope * xx, color="#eef3f7", lw=0, zorder=0)
    m, cov, r_ = ell
    w, vv = np.linalg.eigh(np.asarray(cov, float))
    ang = np.degrees(np.arctan2(vv[1, 1], vv[0, 1]))
    ax.add_patch(Ellipse(m, 2 * r_ * np.sqrt(w[1]), 2 * r_ * np.sqrt(w[0]), angle=ang, fill=False, ec=INK, lw=0.6,
                         ls=(0, (3, 1.5)), zorder=1))
    ax.plot(xx, slope * xx, color=SOFT, lw=0.6, ls=(0, (2, 1)), zorder=1)
    ax.axhline(0, color="#d9dce2", lw=0.4, zorder=0.5); ax.axvline(0, color="#d9dce2", lw=0.4, zorder=0.5)
    for l in CTL + PTEN:
        ctl = l in CTL
        ax.plot([0, xs[l]], [0, ys[l]], color=F.C_CTL if ctl else F.color_of(l), lw=0.5 if ctl else 0.9,
                ls=(0, (2, 1)) if l == "m7" else "-", zorder=2 if ctl else 3)
        dot(ax, xs[l], ys[l], l, s=4 if ctl else 7, z=5)
        if not ctl:
            ux, uy = xs[l] / (xl[1] - xl[0]), ys[l] / (ylim[1] - ylim[0])
            nn = np.hypot(ux, uy) or 1.0
            ux, uy = ux / nn, uy / nn
            ax.annotate(l, (xs[l], ys[l]), xytext=(4.0 * ux, 4.0 * uy), textcoords="offset points", fontsize=4.3,
                        color=SOFT, ha="left" if ux > 0.35 else ("right" if ux < -0.35 else "center"),
                        va="bottom" if uy > 0.35 else ("top" if uy < -0.35 else "center"), zorder=6)
    if more_right:
        ax.text(xl[1] - 0.08, ylim[1] - 0.03 * (ylim[1] - ylim[0]), labels_more, fontsize=4.6, color=F.C_POS, va="top",
                ha="right")
    else:
        ax.text(xl[0] + 0.08, ylim[1] - 0.03 * (ylim[1] - ylim[0]), labels_more, fontsize=4.6, color=F.C_POS, va="top")
    ax.text(xl[1] - 0.08, ylim[0] + 0.03 * (ylim[1] - ylim[0]), labels_less, fontsize=4.6, color="#3d6f9e",
            ha="right", va="bottom")
    ax.set_xticks([-2, -1, 0, 1]); ax.set_xticklabels(["\u00d7\u00bc", "\u00d7\u00bd", "\u00d71", "\u00d72"])
    ax.set_xlabel("Sink size vs control")
    ax.set_ylabel(ylabel)


# f: units against sink
letter(X0 - 4, 2, "f")
ref = np.array([[R.SINK_S[l], R.UN_Y[l]] for l in CTL])
n_, p_ = ref.shape
T2c = st.f.ppf(0.95, p_, n_ - p_) * p_ * (n_ - 1.0) / (n_ - p_)
ax = ax_at(X0 + 6, 6, 36, 36)
compass(ax, R.SINK_S, {l: 100 * R.UN_Y[l] for l in LABS},
        (ref.mean(0) * [1, 100], np.cov((ref * [1, 100]).T, ddof=1), float(np.sqrt(T2c * (n_ + 1.0) / n_))),
        100 * R.UN_SLOPE, "Units recruited vs control\n(percentage points)",
        (100 * min(R.UN_Y.values()) - 12, 100 * max(R.UN_Y.values()) + 12), "more cells", "fewer cells",
        more_right=True)
# g: fast power against sink
letter(X0 + 44, 2, "g")
IO = U.CJ["io"]
ax = ax_at(X0 + 54, 6, 33, 36)
compass(ax, {l: IO["dev"][l]["center"][0] for l in LABS}, {l: IO["dev"][l]["center"][1] for l in LABS},
        (IO["ellipse"]["mean"], IO["ellipse"]["cov"], IO["ellipse"]["radius"]), U.CJ["slope_db_per_doubling"],
        "Fast power vs control (dB)", (-9.5, 7.5), "louder", "quieter")

# h: the flower
letter(X0 - 4, 54, "h")
head(X0, 54.6, "Distance of each mouse from the control pattern")
W4 = R.W4
ax = ax_at(X0 + 2, 58, 84, 84)
Dd, Zz, null = W4["dist"], W4["z"], W4["null_95"]
lim = 5.2
ax.set_xlim(-lim, lim); ax.set_ylim(-lim, lim); ax.set_aspect("equal"); ax.axis("off")
r0, k = 1.0, 0.36
th = np.linspace(0, 2 * np.pi, 361)
for rr in (2, 4, 6, 8, 10):
    ax.plot((r0 + rr * k) * np.cos(th), (r0 + rr * k) * np.sin(th), color="#e6e8ec", lw=0.4, zorder=1)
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
AXW = {"balance": "Balance", "size": "Size", "fast": "Fast power", "units": "Units recruited"}
ax.legend([Rectangle((0, 0), 1, 1, fc=R.AX_COL[q]) for q in R.AX], [AXW[q] for q in R.AX], loc="upper left",
          bbox_to_anchor=(-0.02, 1.02), handlelength=0.9, handleheight=0.9, borderaxespad=0, labelspacing=0.3)

# i: each PTEN mouse's departures
letter(X0 - 4, 146, "i")
head(X0, 146.6, "Departure of each PTEN mouse on each axis (control s.d.)")
ax = ax_at(X0 + 6, 155, 81, 42)
order = IEDN + IEDP
for i, l in enumerate(order):
    for j, key in enumerate(R.AX):
        ax.bar(i + (j - 1.5) * 0.2, Zz[l][key], width=0.19, color=R.AX_COL[key], lw=0)
ax.axhline(0, color=INK, lw=0.5)
for yv in (-2, 2):
    ax.axhline(yv, color=FAINT, lw=0.4, ls=(0, (3, 1.5)))
ax.set_xticks(range(len(order)))
ax.set_xticklabels(["%s\n%.0f%%" % (l, F.ko(l)) for l in order])
for t_, l in zip(ax.get_xticklabels(), order):
    t_.set_color(F.color_of(l))
ax.tick_params(axis="x", length=0)
ax.set_xlim(-0.6, len(order) - 0.4)
ax.set_ylabel("Departure from control (s.d.)")
ax.axvline(len(IEDN) - 0.5, color=FAINT, lw=0.4)
ax.text((len(IEDN) - 1) / 2, ax.get_ylim()[1], "IED\u2212", ha="center", va="top", fontsize=6, weight="bold",
        color=F.C_NEG)
ax.text(len(IEDN) + (len(IEDP) - 1) / 2, ax.get_ylim()[1], "IED+", ha="center", va="top", fontsize=6, weight="bold",
        color=F.C_POS)

# mouse key, bottom right
kx = ax_at(X0 + 2, 203, 84, 8)
kx.axis("off")
hs = [Line2D([], [], ls="", marker="o", ms=3, mfc=F.C_CTL, mec="white", mew=0.3, label="Control"),
      Line2D([], [], ls="", marker="o", ms=3, mfc=F.C_NEG, mec="white", mew=0.3, label="PTEN IED\u2212"),
      Line2D([], [], ls="", marker="o", ms=3, mfc=F.C_POS, mec="white", mew=0.3, label="PTEN IED+"),
      Line2D([], [], ls="", marker="D", ms=2.8, mfc=F.C_NEG, mec="white", mew=0.3, label="m7 (no IEDs, 24% KO)"),
      Line2D([], [], color=INK, lw=0.6, ls=(0, (3, 1.5)), label="P = 0.05 (one mouse vs controls)")]
kx.legend(handles=hs, loc="upper left", ncol=2, handletextpad=0.3, columnspacing=1.0, labelspacing=0.35)

os.makedirs(OUT, exist_ok=True)
for ext, kw in (("pdf", {}), ("svg", {}), ("png", {"dpi": 600})):
    fig.savefig(os.path.join(OUT, "%s.%s" % (NAME, ext)), **kw)
with open(os.path.join(OUT, NAME + "_stats.tsv"), "w", encoding="utf-8") as f:
    f.write("measure\tcomparison\ttest\tP\tP, exact Mann-Whitney\tP, exact permutation\n")
    for row_ in STATS:
        w, c, t, p = row_[:4]
        mw, pm = (row_[4], row_[5]) if len(row_) > 5 else (None, None)
        f.write("%s\t%s\t%s\t%.4g\t%s\t%s\n" % (w, c, t, p, "" if mw is None else "%.4g" % mw,
                                                "" if pm is None else "%.4g" % pm))
print("written", OUT)
