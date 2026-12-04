"""Shared drawing for the story figures (poster style): a mouse-level dot plot with its significance brackets (the menu's tests:
for each pair the smallest P of Mann-Whitney exact, Welch t and Student t; gene dose by Spearman over every ordering), and an
event-level plot (every dentate spike) with brackets from the pooled event tests and the mixed-model P values written beside.
Stars: * P < 0.05, ** P < 0.01, *** P < 0.001."""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
POSTER = r"C:\Users\info\Desktop\JeremyStats\_Jarvis\Lab Figures\_KCNT1 POSTER\code\v11"
sys.path.insert(0, POSTER)
sys.path.insert(0, os.path.join(HERE, "..", "menus"))
sys.path.insert(0, os.path.join(HERE, "..", "vacc"))
os.environ.setdefault("KMICE", os.path.join(HERE, "..", "kmice.json"))
import style as S  # noqa: E402
import kstats as K  # noqa: E402
import evstats as ES  # noqa: E402

GORD = ("WT", "Het", "Hom")
XOF = {"WT": 0, "Het": 1, "Hom": 2}
SEX = {"m1619": "F", "m526": "F", "m531": "F", "m1609": "M", "m576": "M", "m1606": "M", "m530": "F", "m1603": "F", "m306": "F",
       "m1604": "M"}


def mouse_tests(values):
    """The menu's tests on one number per mouse (m531 out): {WT_Het, WT_Hom, Het_Hom, dose, ...}."""
    v = {l: float(values[l]) for l in ES.TESTED if l in values and np.isfinite(values[l])}
    return K.run(v, ES.GENO, {l: ES.DOSE[ES.GENO[l]] for l in v}, SEX)


def mouse_dots(ax, values, ylabel, fmt=lambda v: v, label_step=None):
    """One dot per mouse, the median bar, brackets for the pairs with P < 0.05, the dose test written under the axis."""
    t = mouse_tests(values)
    allv = []
    for i, g in enumerate(GORD):
        ls = [l for l in ES.TESTED if ES.GENO[l] == g and l in values and np.isfinite(values[l])]
        v = np.array([fmt(values[l]) for l in ls])
        o = np.argsort(v)
        xs = i + (np.linspace(-0.14, 0.14, len(v)) if len(v) > 1 else np.zeros(1))
        ax.scatter(xs, v[o], s=105, color=S.GENO[g], edgecolor="white", lw=1.2, zorder=4)
        ax.plot([i - 0.24, i + 0.24], [np.median(v)] * 2, color=S.INK, lw=2.2, zorder=3)
        allv += list(v)
        step = label_step if label_step is not None else 0.055 * (np.ptp([fmt(values[l]) for l in values if np.isfinite(values[l])]) or 1)
        ys, last = [], -1e18
        for v_ in v[o]:
            y_ = max(v_, last + step)
            ys.append(y_)
            last = y_
        for y_, j in zip(ys, [ls[k] for k in o]):
            ax.text(i + 0.29, y_, j[1:], fontsize=S.SMALL, color=S.SOFT, va="center")
    lo, hi = min(allv), max(allv)
    rng = (hi - lo) or 1.0
    pairs = [(a, b, (t.get("%s_%s" % (a, b)) or {}).get("p")) for a, b in ES.PAIRS]
    top = ES.brackets(ax, pairs, XOF, hi, 0.12 * rng, S.NOTE)
    ax.set_ylim(lo - 0.08 * rng, max(top, hi + 0.1 * rng))
    ax.set_xticks(range(3))
    ax.set_xticklabels(GORD)
    for tl, g in zip(ax.get_xticklabels(), GORD):
        tl.set_color(S.GENO[g])
        tl.set_fontweight("bold")
    ax.set_xlim(-0.5, 2.7)
    ax.set_ylabel(ylabel, fontsize=S.LABEL)
    d = t.get("dose") or {}
    ax.text(0.0, -0.13, "mice: gene dose ρ %+.2f, P %s" % (d.get("rho", np.nan), ES.pf(d.get("p", np.nan))), transform=ax.transAxes,
            fontsize=S.SMALL, va="top")
    return t


def event_violins(ax, per_mouse, ylabel, clip=None, binary=False):
    """Every event of each genotype: a violin (or, for a yes / no, the pooled share with its 95% interval), brackets from the
    pooled event tests, and the mixed-model (or GEE) P values beside. per_mouse: {lab: event values}."""
    df = ES.frame(per_mouse)
    if binary:
        pooled, mixed = ES.pooled_binary(df), ES.gee_binary(df)
        tops = []
        for i, g in enumerate(GORD):
            x = df.value[df.geno == g].values
            n, k = x.size, x.sum()
            p_ = k / n
            z = 1.96
            den = 1 + z * z / n
            c = (p_ + z * z / (2 * n)) / den
            h = z * np.sqrt(p_ * (1 - p_) / n + z * z / (4 * n * n)) / den
            ax.bar(i, 100 * p_, 0.6, color=S.GENO[g], alpha=0.85, zorder=3)
            ax.errorbar(i, 100 * p_, yerr=[[100 * (p_ - (c - h))], [100 * ((c + h) - p_)]], color=S.INK, lw=1.4, capsize=5, zorder=4)
            ax.text(i, 2, "%s\nof %s" % ("{:,}".format(int(k)), "{:,}".format(n)), ha="center", va="bottom", fontsize=S.SMALL - 1,
                    color="white", zorder=5)
            tops.append(100 * (c + h))
        hi, lo = max(tops), 0.0
    else:
        pooled, mixed = ES.pooled_number(df), ES.mixed_number(df)
        data = [df.value[df.geno == g].values for g in GORD]
        if clip:
            data = [np.clip(d, clip[0], clip[1]) for d in data]
        vp = ax.violinplot(data, positions=range(3), widths=0.75, showextrema=False, showmedians=False)
        for b, g in zip(vp["bodies"], GORD):
            b.set_facecolor(S.GENO[g])
            b.set_edgecolor("none")
            b.set_alpha(0.55)
        for i, d in enumerate(data):
            q1, q2, q3 = np.percentile(d, [25, 50, 75])
            ax.plot([i, i], [q1, q3], color=S.INK, lw=3.0, solid_capstyle="butt", zorder=4)
            ax.scatter([i], [q2], s=36, color="white", edgecolor=S.INK, zorder=5)
        hi = max(np.percentile(d, 99) for d in data)
        lo = min(np.percentile(d, 1) for d in data)
    rng = (hi - lo) or 1.0
    top = ES.brackets(ax, [(a, b, pooled.get("%s_%s" % (a, b)), mixed.get("%s_%s" % (a, b))) for a, b in ES.PAIRS], XOF, hi,
                      0.11 * rng, S.NOTE)
    ax.set_ylim(lo - 0.05 * rng, max(top, hi + 0.08 * rng))
    ax.set_xticks(range(3))
    ns = [int((df.geno == g).sum()) for g in GORD]
    ax.set_xticklabels(["%s\n%s DS" % (g, "{:,}".format(n)) for g, n in zip(GORD, ns)])
    for tl, g in zip(ax.get_xticklabels(), GORD):
        tl.set_color(S.GENO[g])
        tl.set_fontweight("bold")
    ax.set_xlim(-0.55, 2.55)
    ax.set_ylabel(ylabel, fontsize=S.LABEL)
    kind = "GEE, mouse as cluster" if binary else ("mixed model, mouse as random effect" if mixed.get("model") == "mixed" else
                                                    "mixed model / GEE, mouse as cluster")
    ax.text(0.0, -0.2, "stars: all spikes pooled (%s); in brackets: %s\n%s: WT-Het P %s, WT-Hom P %s, Het-Hom P %s,\n"
            "gene dose P %s" % ("Fisher" if binary else "Mann-Whitney", "GEE" if binary else "mixed model", kind,
                                ES.pf(mixed.get("WT_Het")), ES.pf(mixed.get("WT_Hom")), ES.pf(mixed.get("Het_Hom")), ES.pf(mixed.get("dose"))),
            transform=ax.transAxes, fontsize=S.SMALL - 1, va="top")
    return pooled, mixed
