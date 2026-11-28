"""Figure helpers for the KCNT1 10-mouse menu: the page frame, one-dot-per-mouse genotype plots with brackets laid
out after the limits (figlib), and the words for a test. The poster's genotype colors: WT gray, Het orange, Hom purple."""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import figlib as F  # noqa: E402

GCOL = {"WT": "#8a8a8a", "Het": "#e08a1e", "Hom": "#6a3d9a"}
GORD = ("WT", "Het", "Hom")
KCOL = {"DS": "#2f6db5", "BT": "#8e44ad", "TZ": "#8e44ad", "IED": "#d62728", "outside": "#b0b0b0", "far": "#b0b0b0"}
DATE = "2026-11-28"
FOOT = "KCNT1 dentate spike menu · 10 mice (3 WT, 4 Het, 3 Hom) · exploratory, P values uncorrected · %s" % DATE
_PAGE = [0]


def page(kicker, title=None, asked=None, results=None):
    fig = F.plt.figure(figsize=(8.5, 11))
    _PAGE[0] += 1
    F.put(fig, 0.5, 0.42, kicker, 7.5, size=7, color=GCOL["Hom"], weight="bold")
    y = 0.62
    if asked:
        y += F.put(fig, 0.5, y, asked, 7.5, size=8.4, color=F.SOFT, style="italic") + 0.06
    if title:
        y += F.put(fig, 0.5, y, title, 7.5, size=12.5, weight="bold") + 0.04
    if results:
        y += F.put(fig, 0.5, y, "Results show: " + results, 7.5, size=10.5, weight="bold")
    fig.text(1 - 0.5 / 8.5, 1 - 10.72 / 11, "%d" % _PAGE[0], fontsize=6.5, color=F.FAINT, ha="right", va="bottom")
    fig.text(0.5 / 8.5, 1 - 10.72 / 11, FOOT, fontsize=6.5, color=F.FAINT, ha="left", va="bottom")
    return fig, y + 0.16


def blocks(fig, y, items, x=0.5, w=7.5, size=6.5, head_size=7.1, color=None):
    for head, body in items:
        if head:
            y += F.put(fig, x, y, head, w, size=head_size, weight="bold") + 0.03
        y += F.put(fig, x, y, body, w, size=size, color=color or F.INK) + 0.1
    return y


def pw(p):
    return F.pnum(p)


def test_words(t, which="best"):
    """A short phrase for the strongest contrast of a kstats result."""
    names = {"dose": "gene dose", "WT_Het": "WT vs Het", "WT_Hom": "WT vs Hom", "Het_Hom": "Het vs Hom", "WT_mutant": "WT vs mutant",
             "three": "three groups"}
    cands = [(k, t[k]["p"]) for k in names if k in t]
    if not cands:
        return "no test"
    k, p = min(cands, key=lambda c: c[1])
    if k == "dose":
        return "%s ρ %+.2f, P %s" % (names[k], t[k]["rho"], pw(p))
    if k in ("three",):
        return "%s P %s (%s)" % (names[k], pw(p), t[k]["test"])
    return "%s g %+.1f, P %s" % (names[k], t[k]["g"], pw(p))


def geno_dots(ax, values, t=None, ylabel="", hollow=(), names=True, log=False, show_ns=False, ref=None):
    """One dot per mouse at its genotype, the median of each genotype as a bar, brackets for the pair tests with P < 0.05
    (figlib lays them out once the limits are final). values: {lab: v}; t: kstats result; hollow: drawn open, out of the
    medians and the tests' text (m531)."""
    import kmice
    rng = np.random.RandomState(4)
    if log:
        ax.set_yscale("log")
    allv = []
    for k, g in enumerate(GORD):
        labs = [l for l in kmice.LABS if kmice.GENO[l] == g and np.isfinite(values.get(l, np.nan))]
        vs = np.array([values[l] for l in labs if l not in hollow])
        if vs.size:
            ax.plot([k - 0.27, k + 0.27], [np.median(vs)] * 2, color=F.INK, lw=1.2, zorder=3, solid_capstyle="butt")
        xs = k + (rng.rand(len(labs)) - 0.5) * 0.3
        for x, l in zip(xs, labs):
            if l in hollow:
                ax.scatter([x], [values[l]], s=22, facecolor="white", edgecolor=GCOL[g], lw=0.9, zorder=4)
            else:
                ax.scatter([x], [values[l]], s=24, color=GCOL[g], edgecolor="white", lw=0.5, zorder=4)
            allv.append(values[l])
            if names:
                F.defer_labels(ax, [(x, values[l])], [l[1:]], size=4.8)
    if ref is not None:
        ax.axhline(ref, color=F.FAINT, lw=0.5, zorder=0)
    F.note_y(ax, allv)
    ax.set_xticks(range(3))
    ax.set_xticklabels(GORD)
    for tl, g in zip(ax.get_xticklabels(), GORD):
        tl.set_color(GCOL[g])
    ax.set_xlim(-0.6, 2.6)
    ax.set_ylabel(ylabel)
    ax.tick_params(axis="x", length=0)
    if t:
        pairs = []
        for key, (a, b) in (("WT_Het", (0, 1)), ("WT_Hom", (0, 2)), ("Het_Hom", (1, 2))):
            if key in t:
                pairs.append((a, b, t[key]["p"]))
        F.defer_brackets(ax, pairs, show_ns=show_ns)


def dose_line(ax, t, x=0.0, y=-0.12, size=5.4):
    """The gene-dose test, under the axis (the brackets need the top)."""
    if t and "dose" in t:
        ax.text(x, y, "gene dose ρ %+.2f, P %s" % (t["dose"]["rho"], pw(t["dose"]["p"])), transform=ax.transAxes, fontsize=size,
                color=F.INK, va="top", ha="left")


def scatter_xy(ax, x, y, labs, xlabel="", ylabel="", fit=True, names=True):
    import kmice
    xs, ys = [], []
    for l in labs:
        if np.isfinite(x.get(l, np.nan)) and np.isfinite(y.get(l, np.nan)):
            ax.scatter([x[l]], [y[l]], s=26, color=GCOL[kmice.GENO[l]], edgecolor="white", lw=0.5, zorder=4)
            xs.append(x[l])
            ys.append(y[l])
            if names:
                F.defer_labels(ax, [(x[l], y[l])], [l], size=5.0)
    F.note_y(ax, ys)
    if fit and len(xs) >= 3 and np.ptp(xs) > 0:
        b = np.polyfit(xs, ys, 1)
        xx = np.linspace(min(xs), max(xs), 20)
        ax.plot(xx, np.polyval(b, xx), color=F.SOFT, lw=0.8, ls=(0, (3, 2)), zorder=2)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    return xs, ys
