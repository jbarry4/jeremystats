"""FOLLOW-UP MENU (12-15): the user's answers to the 12-14 battery menu.

  python fu3_pages.py [page ...]   -> Lab Figures/PTEN POSTER/Menus, etc/DS_PTEN_vs_CTL_Followup_121526/pages

Stories 1 + 2 -> one deviation, the sink compass (fu2_compass.py). Story 3 -> the same idea for fast power, against the
sink it rides on. The three axes together. DS3: what the nine are and whether the story holds (fu1_ds3.py). Story 4
kept. The DS1 rule (4 or fewer DS1s = DS2 only).
"""
import json
import os
import sys

import numpy as np
import pandas as pd
from matplotlib.lines import Line2D
from matplotlib.patches import Ellipse, Wedge, Rectangle, Polygon
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bat_fig as F  # noqa: E402
F.KO_ALL_LINE, F.KO_W = True, 0.24

F.FOOTER = "PTEN vs control dentate spikes \u00b7 follow-up menu \u00b7 exploratory, P values uncorrected \u00b7 2026-12-15"
D = os.path.join(os.path.dirname(HERE), "data")
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\DS_PTEN_vs_CTL_Followup_121526"
PAGES = os.path.join(OUT, "pages")
CTL = ["m26", "m61", "m60", "m59", "m22", "m21", "m2"]
PTEN = sorted(["m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"], key=lambda l: F.ko(l))
LABS = CTL + PTEN
TX, TW = 5.95, 2.05
CJ = json.load(open(os.path.join(D, "fu_compass.json")))
CE = pd.read_pickle(os.path.join(D, "fu_compass.pkl"))
DS2_ONLY = CJ["ds2_only"]
PG_BAL, PG_SIZE, PG_BS = "page 2, east-west", "page 2, north-south", "page 2"
C_BAL, C_SIZE, C_FAST = "#2a8c82", "#d19a2e", "#6c4fa3"
C_DS2, C_DS1, C_DS3 = "#2f6db5", "#c2571a", "#1a9e77"
GRAY_FILL = "#e9ebee"


def P(p):
    return F.pstr(p)


def text_column(fig, y0, blocks):
    y = y0
    for h, t in blocks:
        F.put(fig, TX, y, h, TW, size=8.2, weight="bold")
        y += 0.2
        y += F.put(fig, TX, y, t, TW, size=6.9, color="#333333", line=1.32) + 0.2
    return y


def save(fig, name):
    os.makedirs(PAGES, exist_ok=True)
    F.finish(fig)
    for ax in fig.axes:
        for x, y, s in getattr(ax, "_stars", []):
            ax.annotate(s, (x, y), xytext=(0, 4.5), textcoords="offset points", ha="center", va="bottom", fontsize=6.6,
                        color=F.INK, zorder=7)
    fig.savefig(os.path.join(PAGES, name + ".png"), dpi=300)
    fig.savefig(os.path.join(PAGES, name + ".pdf"), dpi=600)
    import matplotlib.pyplot as plt
    plt.close(fig)
    print(name, flush=True)


def ellipse(ax, center, cov, r, **kw):
    w, v = np.linalg.eigh(np.asarray(cov, float))
    ang = np.degrees(np.arctan2(v[1, 1], v[0, 1]))
    e = Ellipse(center, 2 * r * np.sqrt(w[1]), 2 * r * np.sqrt(w[0]), angle=ang, **kw)
    ax.add_patch(e)
    return e


def r_at(r95, p, n=7, k=2):
    """Mahalanobis radius where the Hotelling single-case P equals p (scaled from the 0.05 radius)."""
    t = lambda q: st.f.ppf(1 - q, k, n - k)
    return r95 * np.sqrt(t(p) / t(0.05))


SIG05 = dict(color="#1d2433", lw=0.8, ls=(0, (4, 2)))
SIG10 = dict(color="#8a93a3", lw=0.7, ls=(0, (1, 1.6)))
SIG_LEG = [Line2D([], [], **SIG05, label="P = 0.05"), Line2D([], [], **SIG10, label="P = 0.10")]


SHOW10 = True                 # also draw the P = 0.10 lines


def sig_ellipses(ax, ell):
    if SHOW10:
        ellipse(ax, ell["mean"], ell["cov"], r_at(ell["radius"], 0.10), fill=False, ec=SIG10["color"],
                lw=SIG10["lw"], ls=SIG10["ls"], zorder=0.6)
    ellipse(ax, ell["mean"], ell["cov"], ell["radius"], fill=False, ec=SIG05["color"], lw=SIG05["lw"], ls=SIG05["ls"],
            zorder=0.6)


R50 = float(np.sqrt(st.chi2.ppf(0.5, 2)))                  # Mahalanobis radius holding half of a normal cloud


def petal(ax, lab, cols, scale=(1.0, 1.0), fill=True):
    d = CE[CE.lab == lab][cols].to_numpy() * np.asarray(scale)
    c = np.median(d, axis=0)
    cov = np.cov(d.T)
    if lab in CTL:
        ellipse(ax, c, cov, R50, fill=False, ec=F.C_CTL, lw=0.55, alpha=0.9, zorder=2)
    else:
        col = F.color_of(lab)
        ellipse(ax, c, cov, R50, fc=col, alpha=0.16 if fill else 0, lw=0, zorder=2)
        ellipse(ax, c, cov, R50, fill=False, ec=col, lw=0.8, zorder=3)
    return c


def glyph(ax, x, y, a, b, L=0.30, lw=2.2):
    """two short bars: top = upper-blade sink, bottom = lower; gray = the control's size, ink = this direction's."""
    for k, v in ((0, a), (1, b)):
        yy = y + (0.11 if k == 0 else -0.11)
        ax.plot([x - L / 2, x - L / 2 + L], [yy, yy], color="#d5d8de", lw=lw, solid_capstyle="butt", zorder=5)
        ax.plot([x - L / 2, x - L / 2 + L * 2.0 ** v], [yy, yy], color=F.INK, lw=lw * 0.55, solid_capstyle="butt", zorder=6)


def mouse_labels(ax, pts, labs):
    F.defer_labels(ax, pts, labs, size=5.6)


WORDS8 = ["tips to the\nlower blade", "lower\nbigger", "both\nbigger", "upper\nbigger", "tips to the\nupper blade",
          "lower\nsmaller", "both\nsmaller", "upper\nsmaller"]
AB8 = {0: (-1, 1), 1: (0, 1), 2: (1, 1), 3: (1, 0), 4: (1, -1), 5: (0, -1), 6: (-1, -1), 7: (-1, 0)}
SHORT = {"tips lower": "tips lower", "lower bigger": "lower\nbigger", "both bigger": "both\nbigger",
         "upper bigger": "upper\nbigger", "tips upper": "tips upper", "lower smaller": "lower\nsmaller",
         "both smaller": "both\nsmaller", "upper smaller": "upper\nsmaller"}


def compass_frame(ax, lim, rings=(1, 2, 3), labels=True, glyph_r=None, text_r=None, ring_labels=True, size=5.9):
    ax.set_xlim(-lim, lim); ax.set_ylim(-lim, lim); ax.set_aspect("equal"); ax.axis("off")
    th = np.linspace(0, 2 * np.pi, 361)
    for r in rings:
        ax.plot(r * np.cos(th), r * np.sin(th), color="#d9dce2", lw=0.5, zorder=1)
        if ring_labels:
            ax.text(r * np.cos(np.radians(112.5)), r * np.sin(np.radians(112.5)), "%d" % r, fontsize=5.0, color=F.FAINT,
                    ha="center", va="center", zorder=1.5, bbox=dict(fc="white", ec="none", pad=0.3))
    rmax = max(rings)
    for k in range(8):
        t = np.radians(45 * k)
        ax.plot([0, rmax * np.cos(t)], [0, rmax * np.sin(t)], color="#e4e6ea", lw=0.5,
                ls=(0, (2, 2)) if k % 2 else "-", zorder=0.6)
    if not labels:
        return
    for k in range(8):
        t = np.radians(45 * k)
        gx, gy = glyph_r * np.cos(t), glyph_r * np.sin(t)
        glyph(ax, gx, gy, *AB8[k], L=0.34)
        if k in (0, 4):
            tx, ty = gx, gy + 0.48
        else:
            tx, ty = text_r * np.cos(t), text_r * np.sin(t)
        ax.text(tx, ty, WORDS8[k], fontsize=size, color=F.INK, ha="center", va="center", weight="bold", linespacing=1.05)


def mouse_axis(ax, v, p=None, thr=None, thr_label="", words=None, ylabel="", thr_right=False, thr10=None):
    """one dot per mouse: 7 controls jittered at 0, PTEN by knockout; stars where a PTEN mouse's own P < 0.05."""
    rng = np.random.RandomState(4)
    for x, l in zip((rng.rand(len(CTL)) - 0.5) * 0.36, CTL):
        F.mouse_dot(ax, x, v[l], l)
    for k, l in enumerate(PTEN):
        F.mouse_dot(ax, k + 1.2, v[l], l, s=30 if l != "m7" else 34)
        if p is not None and p[l] < 0.05:
            ax._stars = getattr(ax, "_stars", []) + [(k + 1.2, v[l], F.stars(p[l]))]
        elif p is not None and p[l] < 0.10:
            ax._stars = getattr(ax, "_stars", []) + [(k + 1.2, v[l], "\u2020")]
        if words:
            ax.text(k + 1.2, -0.2, words[l], transform=ax.get_xaxis_transform(), ha="center", va="top", fontsize=5.0,
                    color=F.SOFT, style="italic", linespacing=1.0)
    if thr is not None:
        ax.axhline(thr, zorder=1, **SIG05)
        ax.text(len(PTEN) + 0.7 if thr_right else -0.5, thr, "P = 0.05", fontsize=5.0, color=F.INK, va="bottom",
                ha="right" if thr_right else "left")
    if thr10 is not None and SHOW10:
        ax.axhline(thr10, zorder=1, **SIG10)
        ax.text(len(PTEN) + 0.7 if thr_right else -0.5, thr10, "P = 0.10", fontsize=5.0, color=SIG10["color"],
                va="bottom", ha="right" if thr_right else "left")
    F.note_y(ax, list(v.values()) + [0] + ([thr] if thr is not None else []))
    ax.set_xticks([0] + [k + 1.2 for k in range(len(PTEN))])
    ax.set_xticklabels(["7\ncontrols"] + ["%s\n%.0f%%" % (l, F.ko(l)) for l in PTEN], fontsize=5.8)
    ax.tick_params(axis="x", length=0)
    ax.set_xlim(-0.55, len(PTEN) + 0.75)
    ax.set_ylabel(ylabel)


# ================================================================== page 2: the sink compass, the typical DS
def page_sink():
    S = CJ["sink"]
    dev, ell = S["dev"], S["ellipse"]
    fig, y0 = F.page("Stories 1 and 2 on one compass: three PTEN mice leave the control pattern, each its own way "
                     "(m13 tips to the lower blade, m3 loses its upper sink, m33 both)",
                     "STORIES 1 + 2, FOLLOW-UP · THE SINK COMPASS", 2)
    F.legend_mice(fig, 0.6, y0 + 0.02, extra=SIG_LEG)
    ya = y0 + 0.5
    F.letter(fig, 0.5, ya, "a", "Each mouse's typical DS2 against the control pattern of the two blades' sinks "
             "(center): the needle's direction is how it differs, its length how much", width=5.3)
    S0 = 4.85
    ax = F.axes_in(fig, 0.6, ya + 0.15, S0, S0)
    lim = 4.45
    compass_frame(ax, lim, glyph_r=3.6, text_r=4.05)
    sig_ellipses(ax, ell)
    pts, names = [], []
    for l in CTL + PTEN:
        c = dev[l]["center"]
        ctl = l in CTL
        ax.plot([0, c[0]], [0, c[1]], color=F.C_CTL if ctl else F.color_of(l), lw=0.8 if ctl else 1.5,
                ls="--" if l == "m7" else "-", zorder=3 if ctl else 4, solid_capstyle="round")
        F.mouse_dot(ax, c[0], c[1], l, s=14 if ctl else 30, z=6)
        pts.append(c); names.append(l)
    F.defer_labels(ax, pts, names, size=5.8)
    ax.text(-lim, -lim, "each DS2's upper and lower sink against the controls' typical DS2 (log2), turned "
            "45°; rings: doublings of one blade",
            fontsize=5.1, color=F.SOFT, ha="left", va="bottom")
    # ---- b
    yb = ya + S0 + 0.55
    F.letter(fig, 0.5, yb, "b", "The needle's length, in units of the controls' own spread: m13, m3 and m33 farther "
             "than a new control would be", width=5.3)
    bx = F.axes_in(fig, 0.95, yb + 0.22, 4.85, 1.8)
    words = {l: SHORT[dev[l]["word"]] for l in PTEN}
    mouse_axis(bx, {l: dev[l]["dist"] for l in LABS}, {l: dev[l]["p"] for l in LABS}, ell["radius"],
               "", words, "distance from the\ncontrol pattern", thr10=r_at(ell["radius"], 0.10))
    L = S["lenses"]
    bx.text(1.0, 1.02, "PTEN farther than controls %s; %d of 9 beyond every control" % (
        P(L["farther_p"]), L["n_beyond_all_ctl"]), transform=bx.transAxes, fontsize=5.6, color=F.SOFT, va="bottom", ha="right")
    s2 = CJ["sink_DS2"]["lenses"]
    rc = [dev[l]["dist"] for l in CTL]
    text_column(fig, ya + 0.12, [
        ("The claim", "Stories 1 and 2 are one story: each PTEN mouse changes its two sinks, but each its own way, "
         "bigger or smaller, on one blade or both. On a compass every way is allowed and only the distance from the "
         "control pattern counts. m13, m3 and m33 are far outside it, each in a different direction. The other six "
         "stay within reach of the controls, though all but m33 lean east, toward the lower blade (Story 1)."),
        ("How to read it", "DS2s only (no DS1s, no DS3s). Each DS2 gives two numbers against the controls' typical "
         "DS2: its upper-blade sink and its lower-blade sink, log2 (1 = twice). Turned 45°, "
         "north is both bigger, south both smaller, east the current tipping to the lower blade, west to the upper; "
         "on the diagonals one blade changes alone (the small bars: top the upper blade, bottom the lower, gray the "
         "control's size). Rings: doublings of one blade. The needle ends at the mouse's typical DS2 (the median of "
         "its DS2s). Dashed outlines: where a mouse's own P against the controls is 0.05 (dark) and 0.10 (light); a needle that ends "
         "past them is that far from the controls. * P < 0.05, \u2020 P < 0.10."),
        ("What it shows", "In units of the controls' spread: m13 %.1f (%s), m3 %.1f (%s), m33 %.1f (%s); controls "
         "%.1f to %.1f, each against the other six. PTEN farther than controls %s. m13 points east (lower bigger, "
         "upper smaller), m3 south-east (upper sink lost), m33 south-west (both smaller, the lower most); m5 north-east; "
         "m8 and m34 south-east; m1 and m7 south. (%s with DS2s only, as here)." % (
             dev["m13"]["dist"], P(dev["m13"]["p"]), dev["m3"]["dist"], P(dev["m3"]["p"]), dev["m33"]["dist"],
             P(dev["m33"]["p"]), min(rc), max(rc), P(L["farther_p"]), P(s2["farther_p"]))),
        ("Caveats", "North-south (size) varies a lot among controls, hence the tall outlines: how close the probe "
         "passes to each blade sets absolute size. East-west (balance) compares two sinks from one probe in one moment "
         "and is the steady axis, which is why Story 1's balance test alone stays sharper for the group (high "
         "knockout P 0.008). The compass trades that for one number that sees every direction."),
    ])
    save(fig, "02_sink_compass")


# ================================================================== page 3: the spread
def page_spread():
    S = CJ["sink"]
    Z, ZA = S["zone"], S["zone_all7"]
    fig, y0 = F.page("The spread behind each needle: in m13, m3 and m33 nearly every DS2 leaves the control zone, "
                     "and each mouse's DS2s leave it by one or two directions only", "STORIES 1 + 2, FOLLOW-UP · THE SPREAD", 3)
    F.legend_mice(fig, 0.6, y0 + 0.02)
    ya = y0 + 0.5
    F.letter(fig, 0.5, ya, "a", "Every DS2 of every mouse on the compass (one dot each), the control DS2 zone in gray, "
             "and on the rim the share of the mouse's DS2s that leave it in each direction", width=5.3)
    cell, gap_x, gap_y, top = 1.02, 0.06, 0.34, ya + 0.42
    slots = {l: (k % 5, 0 if k < 5 else 1) for k, l in enumerate(CTL)}
    for k, l in enumerate(PTEN):
        slots[l] = (k % 5, 2 + k // 5)
    lim = 4.5
    for l, (c, r) in slots.items():
        x = 0.55 + c * (cell + gap_x)
        y = top + r * (cell + gap_y) + (0.18 if r >= 2 else 0)
        ax = F.axes_in(fig, x, y, cell, cell)
        compass_frame(ax, lim, rings=(1, 2, 3), labels=False, ring_labels=False)
        ellipse(ax, (0, 0), ZA["cov"], ZA["R95"], fc=GRAY_FILL, ec="none", zorder=0.5)
        d = CE[CE.lab == l][["x", "y"]].to_numpy()
        rr = np.sqrt(np.einsum("ni,ij,nj->n", d, np.linalg.inv(ZA["cov"]), d))
        col = F.C_CTL if l in CTL else F.color_of(l)
        ax.scatter(d[rr <= ZA["R95"], 0], d[rr <= ZA["R95"], 1], s=0.6, color=col, alpha=0.35, lw=0, zorder=2)
        ax.scatter(d[rr > ZA["R95"], 0], d[rr > ZA["R95"], 1], s=0.9, color=col, alpha=0.95, lw=0, zorder=3)
        for kk, sh in enumerate(Z[l]["sectors"]):
            if sh > 0.004:
                ax.add_patch(Wedge((0, 0), 3.45 + 1.35 * sh, 45 * kk - 19, 45 * kk + 19, width=1.35 * sh + 0.06, fc=col,
                                   ec="none", alpha=0.9, zorder=4))
        cc = S["dev"][l]["center"]
        ax.plot([0, cc[0]], [0, cc[1]], color=F.INK, lw=0.7, zorder=5)
        ax.scatter([cc[0]], [cc[1]], s=6, color=F.INK, zorder=6, lw=0)
        ax.text(0.5, 1.0, "%s%s" % (l, (" · %.0f%% KO" % F.ko(l)) if l in PTEN else ""), transform=ax.transAxes,
                ha="center", va="bottom", fontsize=6.0, weight="bold", color=F.INK if l in CTL else col)
        ax.text(0.5, 0.04, "%.0f%% outside" % (100 * Z[l]["outside"]), transform=ax.transAxes, ha="center", va="top",
                fontsize=5.4, color=F.SOFT)
        if l in DS2_ONLY:
            ax.text(0.5, -0.08, "DS2 only", transform=ax.transAxes, ha="center", va="top", fontsize=4.9, color=F.FAINT,
                    style="italic")
    # key in the empty slots of the control rows
    kx = 0.55 + 2 * (cell + gap_x) + 0.1
    ky = top + 1 * (cell + gap_y)
    kax = F.axes_in(fig, kx, ky + 0.05, 0.9, 0.9)
    compass_frame(kax, lim, rings=(1, 2, 3), labels=False, ring_labels=False)
    ellipse(kax, (0, 0), ZA["cov"], ZA["R95"], fc=GRAY_FILL, ec="none", zorder=0.5)
    for k, w in ((0, "lower"), (2, "bigger"), (4, "upper"), (6, "smaller")):
        t = np.radians(45 * k)
        kax.text(3.9 * np.cos(t), 3.9 * np.sin(t), w, fontsize=4.8, ha="center", va="center", color=F.INK)
    kax.add_patch(Wedge((0, 0), 3.45 + 0.5, 45 - 19, 45 + 19, width=0.56, fc=F.SOFT, ec="none", zorder=4))
    F.put(fig, kx + 1.0, ky + 0.02, "Gray: the control DS2 zone, where 95% of control DS2s fall (each control weighted "
          "equally). Faint dots inside it, strong dots outside. A rim wedge: the share of the mouse's DS2s leaving the "
          "zone that way (full length = all of them). Black needle: the typical DS2. Same axes as page 2.", 1.25, size=5.5,
          color=F.SOFT, line=1.25)
    # ---- b
    yb = top + 4 * (cell + gap_y) + 0.32
    F.letter(fig, 0.5, yb, "b", "Share of each mouse's DS2s outside the control DS2 zone (a control measured against "
             "the other six): whole mice move, not a few DS2s", width=5.3)
    bx = F.axes_in(fig, 0.95, yb + 0.22, 4.85, 1.25)
    out = {l: 100 * Z[l]["outside"] for l in LABS}
    mouse_axis(bx, out, None, 5, "5%: what a control should show", None, "DS2s outside the\ncontrol zone (%)",
               thr_right=True)
    L = S["zone_lenses"]
    bx.text(1.0, 1.02, "PTEN more outside than controls %s" % P(L["farther_p"]), transform=bx.transAxes, fontsize=5.6,
            color=F.SOFT, va="bottom", ha="right")
    sec = lambda l: ", ".join(DIR_LONG[k] for k in np.argsort(Z[l]["sectors"])[::-1][:2] if Z[l]["sectors"][k] > 0.03)
    text_column(fig, ya + 0.12, [
        ("The claim", "The needle on page 2 is a typical DS2; this is everything behind it. Where a PTEN mouse is far "
         "out, it is not a handful of odd DS2s: 100% of m13's and m3's DS2s and 87% of m33's sit outside the zone that "
         "holds 95% of control DS2s. And they leave it one way: each mouse's wedges point in one or two directions."),
        ("How to read it", "Each panel is one mouse on page 2's compass, every DS2 a dot (DS1s and DS3s left out). The gray zone is drawn from "
         "the controls' DS2s, so a control mouse should leave it about 5% of the time, a little more if it is the odd "
         "control out (it is measured against the other six). Rim wedges collect the DS2s outside the zone by "
         "direction."),
        ("What it shows", "Outside the zone: m13 %.0f%% (%s), m3 %.0f%% (%s), m33 %.0f%% (%s); m7 %.0f%%, m5 %.0f%%; "
         "the rest of PTEN %.0f to %.0f%%. Controls %.0f to %.0f%%: m61 leans to the lower blade, m22 has small "
         "sinks, the two odd controls of page 2. PTEN more outside than controls %s." % (
             out["m13"], sec("m13"), out["m3"], sec("m3"), out["m33"], sec("m33"), out["m7"], out["m5"],
             min(out[l] for l in ("m8", "m1", "m28", "m34")), max(out[l] for l in ("m8", "m1", "m28", "m34")),
             min(out[l] for l in CTL), max(out[l] for l in CTL), P(L["farther_p"]))),
        ("Caveats", "How tightly a mouse's DS2s cluster (the size of its cloud) does not separate PTEN from controls "
         "here; m3 and m33 scatter more, m13 and m34 less. Story 7's narrower lower-blade sizes in IED+ mice are a "
         "finer measure than this cloud."),
    ])
    save(fig, "03_spread")


DIR_LONG = ["toward the lower blade", "lower bigger", "both bigger", "upper bigger", "toward the upper blade",
            "lower smaller", "both smaller", "upper smaller"]


# ================================================================== page 4: fast power against the sink
def io_word(l):
    s, h = CJ["io"]["dev"][l]["center"]
    g = CJ["io"]["gain"][l]
    a = "small sinks" if s < -0.5 else ("big sinks" if s > 0.5 else "")
    b = "louder" if g > 1.5 else ("quieter" if g < -1.5 else "as predicted")
    return b if not a else a + ",\n" + b


def page_io():
    I = CJ["io"]
    dev, ell, slope = I["dev"], I["ellipse"], CJ["slope_db_per_doubling"]
    fig, y0 = F.page("Story 3 the same way: fast power against the sink it rides on. 8 of 9 PTEN mice leave the "
                     "control pattern, IED+ mice louder than their sinks predict and m8, m1, m7 quieter",
                     "STORY 3, FOLLOW-UP · THE INPUT–OUTPUT COMPASS", 4)
    F.legend_mice(fig, 0.6, y0 + 0.02, extra=SIG_LEG + [
                                             Line2D([], [], color=F.SOFT, lw=0.8, ls=(0, (4, 2)),
                                                    label="how a control DS2 grows")])
    ya = y0 + 0.5
    F.letter(fig, 0.5, ya, "a", "Each mouse's typical DS2: how big its sinks are (input) and how much fast power rides "
             "on them (output), both against the controls' typical DS2", width=5.3)
    ax = F.axes_in(fig, 0.95, ya + 0.2, 4.6, 3.9)
    xl, yl = (-2.6, 1.6), (-9.5, 7.5)
    ax.set_xlim(*xl); ax.set_ylim(*yl)
    xx = np.array(xl)
    ax.fill_between(xx, slope * xx, yl[1], color="#f7eef3", lw=0, zorder=0)
    ax.fill_between(xx, yl[0], slope * xx, color="#eef3f7", lw=0, zorder=0)
    sig_ellipses(ax, ell)
    ax.plot(xx, slope * xx, color=F.SOFT, lw=0.8, ls=(0, (4, 2)), zorder=1)
    ax.axhline(0, color="#d9dce2", lw=0.5, zorder=0.7); ax.axvline(0, color="#d9dce2", lw=0.5, zorder=0.7)
    ax.text(-2.5, 7.1, "louder than its sink predicts", fontsize=6.2, color=F.C_POS, weight="bold", va="top")
    ax.text(1.5, -9.1, "quieter than its sink predicts", fontsize=6.2, color="#3d6f9e", weight="bold", ha="right", va="bottom")
    ax.text(-2.5, slope * -2.5 - 0.9, "along the dashed line: a control's DS2\ngrowing or shrinking", fontsize=5.3,
            color=F.SOFT, ha="left", va="top")
    pts, names = [], []
    for l in CTL + PTEN:
        c = dev[l]["center"]
        ctl = l in CTL
        ax.plot([0, c[0]], [0, c[1]], color=F.C_CTL if ctl else F.color_of(l), lw=0.8 if ctl else 1.5,
                ls="--" if l == "m7" else "-", zorder=3 if ctl else 4)
        F.mouse_dot(ax, c[0], c[1], l, s=14 if ctl else 30, z=6)
        pts.append(c); names.append(l)
    F.defer_labels(ax, pts, names, size=5.8)
    ax.set_xticks([-2, -1, 0, 1]); ax.set_xticklabels(["×¼", "×½", "×1", "×2"])
    ax.set_xlabel("sink size against the control's (both blades, typical DS2)")
    ax.set_ylabel("fast power against the control's (dB)")
    # ---- b
    yb = ya + 4.95
    F.letter(fig, 0.5, yb, "b", "Distance from the control pattern, in units of the controls' spread: 8 of 9 PTEN "
             "mice farther than any control", width=5.3)
    bx = F.axes_in(fig, 0.95, yb + 0.22, 4.85, 1.5)
    mouse_axis(bx, {l: dev[l]["dist"] for l in LABS}, {l: dev[l]["p"] for l in LABS}, ell["radius"],
               "", {l: io_word(l) for l in PTEN}, "distance from the\ncontrol pattern", thr10=r_at(ell["radius"], 0.10))
    L = I["lenses"]
    bx.text(1.0, 1.02, "PTEN farther than controls %s; %d of 9 beyond every control" % (
        P(L["farther_p"]), L["n_beyond_all_ctl"]), transform=bx.transAxes, fontsize=5.6, color=F.SOFT, va="bottom", ha="right")
    g, GL = I["gain"], I["gain_lenses"]
    gc = [g[l] for l in CTL]
    rc = [dev[l]["dist"] for l in CTL]
    text_column(fig, ya + 0.12, [
        ("The claim", "Fast power is not a shape, but it can be read the same way once it is set against what it "
         "rides on. Bigger sinks carry more fast power in every control. Against that, 8 of 9 PTEN mice leave the "
         "control pattern: the IED+ mice are louder than their sinks predict, m8, m1 and m7 quieter. m33 alone stays "
         "inside: its sinks are a third of a control's, and its fast power drops less than that predicts, but no "
         "farther than the controls themselves stray."),
        ("How to read it", "Each DS2: its sink size (the mean of its two blades' log2 sinks, against the controls' "
         "typical DS2) and its fast power (240–420 Hz, dB over its own baseline, minus the controls' "
         "typical DS2). Needles end at each mouse's typical DS2. The dashed line is how fast power grows "
         "with the sink from DS2 to DS2 inside a control (%.1f dB per doubling, pooled within the 7 controls): along it "
         "a DS2 is just bigger or smaller; above it louder, below it quieter, than its sink predicts. Words under b: "
         "louder or quieter by more than 1.5 dB (the controls stay within it); small sinks: under 0.7 of a "
         "control's." % slope),
        ("What it shows", "Distance: controls %.1f to %.1f (each against the other six); PTEN farther %s, %d of 9 "
         "beyond every control (m3 %.1f, m7 %.1f, m28 %.1f). Fast power beyond what the sink predicts: controls "
         "%+.1f to %+.1f dB; IED+ %+.1f to %+.1f dB (IED+ vs control %s); m8 %+.1f, m1 %+.1f, m7 %+.1f; "
         "m33 %+.1f. m3 is the extreme: sinks a quarter of a control's, yet louder than any control." % (
             min(rc), max(rc), P(L["farther_p"]), L["n_beyond_all_ctl"], dev["m3"]["dist"], dev["m7"]["dist"],
             dev["m28"]["dist"], min(gc), max(gc), min(g[l] for l in ("m13", "m28", "m3", "m5", "m34")),
             max(g[l] for l in ("m13", "m28", "m3", "m5", "m34")), P(GL["IEDpos_vs_CTL"]["p"]), g["m8"], g["m1"],
             g["m7"], g["m33"])),
        ("Caveats", "Fast power is a ratio to a moment 150 ms earlier, so a busy or quiet baseline moves it too. "
         "Inside each mouse the DS2s scatter widely (about 4 to 5 dB), so a single DS2 says little; the typical DS2 "
         "and the mouse's distance carry the story."),
    ])
    save(fig, "04_io_compass")


# ================================================================== page 5: the three axes together
def page_whole():
    W = CJ["whole"]
    Dd, Zz, null = W["dist"], W["z"], W["null_95"]
    fig, y0 = F.page("All three together: every PTEN mouse sits farther from the control pattern than any "
                     "control (m1 only just), each by its own mix of balance, size and fast power",
                     "STORIES 1 + 2 + 3 · ONE DEVIATION PER MOUSE", 5)
    ya = y0 + 0.35
    F.letter(fig, 0.5, ya, "a", "Each petal is one mouse; its length is how far its typical DS2 sits from the control "
             "pattern, colored by what carries the distance", width=5.3)
    S0 = 4.3
    ax = F.axes_in(fig, 0.95, ya + 0.3, S0, S0)
    lim = 5.0
    ax.set_xlim(-lim, lim); ax.set_ylim(-lim, lim); ax.set_aspect("equal"); ax.axis("off")
    r0, k = 1.0, 0.39
    th = np.linspace(0, 2 * np.pi, 361)
    ax.add_patch(plt_circle(r0, "white"))
    for rr in (2, 4, 6, 8):
        ax.plot((r0 + rr * k) * np.cos(th), (r0 + rr * k) * np.sin(th), color="#e1e3e8", lw=0.45, zorder=1)
        ax.text(0, r0 + rr * k, "%d" % rr, fontsize=4.8, color=F.FAINT, ha="center", va="center", zorder=1.5,
                bbox=dict(fc="white", ec="none", pad=0.2))
    n10 = W["null_90"]
    if SHOW10:
        ax.plot((r0 + n10 * k) * np.cos(th), (r0 + n10 * k) * np.sin(th), zorder=5, **SIG10)
    ax.plot((r0 + null * k) * np.cos(th), (r0 + null * k) * np.sin(th), zorder=5, **SIG05)
    angs = {}
    for i, l in enumerate(PTEN):
        angs[l] = 72 - i * 144 / 8
    for i, l in enumerate(CTL):
        angs[l] = 108 + i * 144 / 6
    for l in LABS:
        a = angs[l]
        z = Zz[l]
        tot = Dd[l]
        r = r0
        u = np.array([np.cos(np.radians(a)), np.sin(np.radians(a))])
        nrm = np.array([-u[1], u[0]]) * 0.16                       # half the petal's width: constant, so area is honest
        for key, col in (("balance", C_BAL), ("size", C_SIZE), ("fast", C_FAST)):
            seg = z[key] ** 2 / tot * k if tot > 0 else 0
            if seg > 0:
                q = np.array([r * u + nrm, (r + seg) * u + nrm, (r + seg) * u - nrm, r * u - nrm])
                ax.add_patch(Polygon(q, closed=True, fc=col, ec="white", lw=0.35, zorder=3,
                                     alpha=1.0 if l in PTEN else 0.55))
            r += seg
        tx, ty = (r + 0.25) * np.cos(np.radians(a)), (r + 0.25) * np.sin(np.radians(a))
        ha = "left" if np.cos(np.radians(a)) > 0.1 else ("right" if np.cos(np.radians(a)) < -0.1 else "center")
        ax.text(tx, ty, l + ("\n%.0f%%" % F.ko(l) if l in PTEN else ""), fontsize=5.8, ha=ha, va="center",
                color=F.INK if l in CTL else F.color_of(l), weight="bold", linespacing=1.0)
    ax.text(-r0 - 1.4, -lim + 0.4, "7 controls", fontsize=6.5, color=F.SOFT, ha="right", weight="bold")
    ax.text(r0 + 1.4, -lim + 0.4, "9 PTEN mice, by knockout", fontsize=6.5, color=F.SOFT, ha="left", weight="bold")
    ga = np.radians(235)
    ax.text((r0 + null * k + 0.12) * np.cos(ga), (r0 + null * k + 0.12) * np.sin(ga), "dark dashed: P = 0.05\nlight dotted: P = 0.10" if SHOW10 else "dashed: P = 0.05",
            fontsize=5.0, color=F.SOFT, ha="right", va="top")
    hs = [Rectangle((0, 0), 1, 1, fc=C_BAL), Rectangle((0, 0), 1, 1, fc=C_SIZE), Rectangle((0, 0), 1, 1, fc=C_FAST)]
    ax.legend(hs, ["balance (%s)" % PG_BAL, "size (%s)" % PG_SIZE, "fast power (page 4)"],
              loc="upper left", bbox_to_anchor=(-0.13, 1.08), frameon=False, fontsize=5.8, handlelength=1.0)
    # ---- b: which way, axis by axis
    yb = ya + S0 + 0.68
    F.letter(fig, 0.5, yb, "b", "Which way, axis by axis (each in units of the controls' spread; a control against "
             "the other six)", width=5.3)
    bx = F.axes_in(fig, 1.55, yb + 0.2, 4.25, 0.95)
    order = CTL + PTEN
    M = np.array([[Zz[l][kk] for l in order] for kk in ("balance", "size", "fast")])
    vmax = 7.0
    bx.imshow(M, cmap="RdBu_r", vmin=-vmax, vmax=vmax, aspect="auto", interpolation="nearest")
    for i in range(3):
        for j in range(len(order)):
            v = M[i, j]
            bx.text(j, i, "%+.1f" % v if abs(v) < 9.95 else "%+.0f" % v, ha="center", va="center", fontsize=5.0,
                    color="white" if abs(v) > 4.2 else F.INK)
    bx.axvline(len(CTL) - 0.5, color="white", lw=2.5)
    bx.set_yticks(range(3)); bx.set_yticklabels(["balance\n(+ lower blade)", "size\n(+ bigger)", "fast power\n(+ louder)"],
                                                fontsize=5.8)
    bx.set_xticks(range(len(order))); bx.set_xticklabels(order, fontsize=5.8)
    for t_, l in zip(bx.get_xticklabels(), order):
        t_.set_color(F.INK if l in CTL else F.color_of(l))
    bx.tick_params(length=0)
    for s_ in bx.spines.values():
        s_.set_visible(False)
    # ---- c: the three groupings
    yc = yb + 1.72
    F.letter(fig, 0.5, yc, "c", "The distance by group: IED− and IED+ mice, low and high knockout, all farther "
             "than the controls", width=5.3)
    F.three_ways(fig, 0.95, yc + 0.3, 4.85, 1.35, Dd, "distance from the\ncontrol pattern", names_ied=("m1",))
    L = W["lenses"]
    sp = W["single_p"]
    rc = [Dd[l] for l in CTL]
    dom = {l: max(("balance", "size", "fast"), key=lambda kk: Zz[l][kk] ** 2) for l in PTEN}
    by = {kk: [l for l in PTEN if dom[l] == kk] for kk in ("balance", "size", "fast")}
    nm = lambda ls: ", ".join(ls[:-1]) + " and " + ls[-1] if len(ls) > 1 else (ls[0] if ls else "none")
    text_column(fig, ya + 0.12, [
        ("The claim", "Put the two compasses together and every PTEN mouse is farther from the control "
         "pattern than any control is from the other six (m1 only just, 3.6 against m61's 3.5). What carries the distance differs: balance in %s; "
         "fast power in %s. A test of PTEN against control on any one axis averages these away, because they point "
         "different ways; the distance does not." % (nm(by["balance"]), nm(by["fast"] + by["size"]))),
        ("How to read it", "Three numbers per mouse: its typical DS2's balance and size (" + PG_BS + ") and fast power "
         "(page 4), each divided by how much the 7 controls' typical DS2s differ on it (a control against the other "
         "six). The petal's length is the root of the sum of their squares, a distance with no direction; each "
         "color's share of the petal is that axis's share of the squared distance. The grid in b gives the signs."),
        ("What it shows", "Distance: controls %.1f to %.1f; PTEN %.1f to %.1f. PTEN farther than controls %s; %d of 9 "
         "beyond every control (m1 only just). Against a new control drawn from the controls' own spread (dashed "
         "ring: P 0.05 at %.1f): m7 %s, m3 %s, m13 %s, m28 %s, m33 %s, m8 %s; m5 %s and m34 %s on the "
         "line; m1 %s. High knockout vs control %s, IED+ %s, IED− %s." % (
             min(rc), max(rc), min(Dd[l] for l in PTEN), max(Dd[l] for l in PTEN), P(L["farther_p"]),
             L["n_beyond_all_ctl"], null, P(sp["m7"]), P(sp["m3"]), P(sp["m13"]), P(sp["m28"]),
             P(sp["m33"]), P(sp["m8"]), P(sp["m5"]), P(sp["m34"]), P(sp["m1"]), P(L["contrasts"]["highKO_vs_CTL"]["p"]), P(L["contrasts"]["IEDpos_vs_CTL"]["p"]),
             P(L["contrasts"]["IEDneg_vs_CTL"]["p"]))),
        ("Caveats", "Seven controls set every scale, so each distance is only as good as their spread; m61 is the "
         "odd control (its balance). The axes are not independent (bigger sinks carry more fast power); fast power "
         "is set against the controls' typical DS2 here, not against its sink, so a mouse with big sinks and big "
         "fast power counts on both."),
    ])
    save(fig, "05_whole")


# ================================================================== DS3
DJ = json.load(open(os.path.join(D, "fu_ds3.json")))
E4 = np.load(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.npz"))
J4 = json.load(open(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.json")))
Z8 = np.load(os.path.join(D, "pipe_sig8.npz"))
PSD = np.load(os.path.join(D, "bat_psth.npz"))
SEPJ = pd.read_csv(os.path.join(D, "sep_permouse.csv"), index_col=0) if os.path.exists(os.path.join(D, "sep_permouse.csv")) else None
DS1_MICE = [l for l in LABS if l not in DS2_ONLY]
VARS = list(DJ["m26"]["variants"].keys())
VAR_WORD = {"pipeline": "step 3 as run", "no DS1 spread prior": "DS1 scatter prior off",
            "DS1 spread on own geometry": "DS1 scatter prior on the\nmouse's own geometry",
            "no DS1 center prior": "DS1 center prior off", "no priors": "both priors off",
            "attempt-6 weights (10 / 5)": "weaker priors (10 / 5)", "cells from m26 alone": "cells' signature: m26",
            "cells from m61 alone": "cells' signature: m61"}


def ds3_kind(l, e):
    pC, pU = E4["pC|" + l][e], E4["pU|" + l][e]
    if (pC >= 0.5) != (pU >= 0.5):
        return "conflict", pC, pU
    return "blend", pC, pU


def page_ds3_what():
    fig, y0 = F.page("DS3 from above: the in-between DSs sit where four PTEN mice's DS1 and DS2 clouds run "
                     "together; no control's clouds touch", "DS3, DEEPER · WHAT THE NINE ARE", 6)
    hs = [Line2D([], [], ls="", marker="o", ms=3.5, mfc=C_DS2, mec="none", label="DS2"),
          Line2D([], [], ls="", marker="o", ms=3.5, mfc=C_DS1, mec="none", label="DS1"),
          Line2D([], [], ls="", marker="o", ms=5, mfc=C_DS3, mec=F.INK, mew=0.5, label="DS3 (in between)"),
          Line2D([], [], ls="", marker="o", ms=3.5, mfc="white", mec=F.FAINT, label="DS1 set aside (DS2-only mouse)"),
          Line2D([], [], ls="", marker="+", ms=5, mec=F.SOFT, label="where the controls' DS1s sit (1.7×)")]
    W_, H_ = fig.get_size_inches()
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.6 / W_, 1 - (y0 + 0.02) / H_), ncol=5, frameon=False,
               fontsize=6.3, handletextpad=0.3, columnspacing=1.0)
    ya = y0 + 0.5
    F.letter(fig, 0.5, ya, "a", "Bird's-eye view: every DS of every mouse by where its two sinks sit, each recording "
             "on its own ruler (1 = where its own DS2s' sinks sit)", width=5.3)
    cell, gx, gy, top = 0.98, 0.09, 0.42, ya + 0.42
    slots = {l: (k % 5, 0 if k < 5 else 1) for k, l in enumerate(CTL)}
    for k, l in enumerate(PTEN):
        slots[l] = (k % 5, 2 + k // 5)
    for l, (c, r) in slots.items():
        x = 0.62 + c * (cell + gx)
        y = top + r * (cell + gy) + (0.12 if r >= 2 else 0)
        ax = F.axes_in(fig, x, y, cell, cell)
        Pp = Z8["P|raw|" + l]
        m2 = np.asarray(J4[l]["both"]["mu"][1], float)
        q = Pp / m2
        t = E4["tB|" + l]
        ax.set_xlim(0.2, 2.7); ax.set_ylim(0.2, 2.7)
        ax.plot([1.69], [1.68], marker="+", ms=6, color=F.SOFT, zorder=1)
        ax.axhline(1, color="#eceef1", lw=0.5, zorder=0); ax.axvline(1, color="#eceef1", lw=0.5, zorder=0)
        ax.scatter(q[t == 2, 0], q[t == 2, 1], s=1.2, color=C_DS2, alpha=0.45, lw=0, zorder=2)
        if l in DS2_ONLY:
            ax.scatter(q[t == 1, 0], q[t == 1, 1], s=7, facecolor="white", edgecolor=F.FAINT, lw=0.6, zorder=3)
        else:
            ax.scatter(q[t == 1, 0], q[t == 1, 1], s=4, color=C_DS1, alpha=0.9, lw=0, zorder=3)
        ax.scatter(q[t == 3, 0], q[t == 3, 1], s=13, color=C_DS3, edgecolor=F.INK, lw=0.5, zorder=4)
        ax.set_xticks([1, 2]); ax.set_yticks([1, 2])
        ax.tick_params(labelsize=5.0, length=1.5, pad=1)
        if c > 0:
            ax.set_yticklabels([])
        n1, n2, n3 = (t == 1).sum(), (t == 2).sum(), (t == 3).sum()
        col = F.INK if l in CTL else F.color_of(l)
        ax.text(0.0, 1.03, l + ("  %.0f%% KO" % F.ko(l) if l in PTEN else ""), transform=ax.transAxes, fontsize=6.0,
                weight="bold", color=col, va="bottom")
        sub = (("DS2 only (%d DS1 set aside)" % n1) if n1 else "DS2 only (no DS1s)") if l in DS2_ONLY else \
            ("DS1 %d · DS3 %d" % (n1, n3))
        ax.text(1.0, 0.03, sub, transform=ax.transAxes, fontsize=4.9, color=F.SOFT, ha="right", va="bottom")
        if c == 0 and r == 3:
            ax.set_xlabel("upper-blade sink\n(× its DS2's)", fontsize=5.2, labelpad=1)
            ax.set_ylabel("lower-blade sink\n(× its DS2's)", fontsize=5.2, labelpad=1)
    # ---- b: the nine
    yb = top + 4 * (cell + gy) + 0.25
    F.letter(fig, 0.5, yb, "b", "The nine DS3s, each against its own mouse's DS1 and DS2 averages: five blends in m8, "
             "and four where the sinks say one type and the cells the other", width=5.3)
    ev = [(l, e) for l in LABS for e in DJ[l]["ds3_events"]]
    w, gap = 0.5, 0.07
    for i, (l, e) in enumerate(ev):
        ax = F.axes_in(fig, 0.62 + i * (w + gap), yb + 0.42, w, 1.45)
        at0 = PSD["at0|" + l].astype(float)
        u = PSD["u|" + l]
        t = E4["tB|" + l]
        band = (u >= -0.6) & (u <= 1.6)
        sc = -at0[t == 2][:, band].mean(0).min()
        for k_, col in ((2, C_DS2), (1, C_DS1)):
            if (t == k_).sum() >= 1:
                ax.plot(at0[t == k_][:, band].mean(0) / sc, u[band], color=col, lw=0.9, alpha=0.85)
        ax.plot(at0[e, band] / sc, u[band], color=C_DS3, lw=1.3)
        ax.axvline(0, color="#d9dce2", lw=0.5)
        ax.set_ylim(1.6, -0.6); ax.set_xlim(-2.6, 2.0)
        ax.set_xticks([]); ax.set_yticks([0, 1] if i == 0 else [])
        if i == 0:
            ax.set_yticklabels(["upper\nsink", "lower\nsink"], fontsize=5.0)
        for s_ in ("top", "right"):
            ax.spines[s_].set_visible(False)
        kind, pC, pU = ds3_kind(l, e)
        ax.text(0.5, 1.02, l, transform=ax.transAxes, ha="center", va="bottom", fontsize=6.0, weight="bold",
                color=F.color_of(l))
        ax.text(0.5, -0.04, "%s\nsinks %.2f\ncells %.2f\nboth %.2f" % (kind, pC, pU, E4["pB|" + l][e]),
                transform=ax.transAxes, ha="center", va="top", fontsize=4.9, color=F.SOFT, linespacing=1.15)
    F.put(fig, 0.62, yb + 0.42 + 1.45 + 0.52, "Green: the DS3; orange and blue: its mouse's DS1 and DS2 averages, "
          "each panel on its mouse's DS2 scale (depth down, sink left). Numbers: step 3's certainty that it is a DS1 "
          "from the sinks alone, the cells alone, and both together (DS3 = between 0.2 and 0.8).", 5.2, size=5.4,
          color=F.SOFT)
    text_column(fig, ya + 0.12, [
        ("The claim", "Seen from above, every control with DS1s shows two separate clouds, DS1s far out on both blades "
         "and DS2s at 1. In m8 and m3 the clouds run together; in m1 and m13 a lone DS sits between them. That is "
         "where all eight DS3s of mice with DS1s fall. m5's one DS3 is in a mouse with no DS1s at all, and under the "
         "DS1 rule it is set aside."),
        ("How to read it", "Each panel is one recording: every DS placed by how far out its upper- and lower-blade "
         "sinks sit, divided by where that mouse's own DS2s sit (step 3's own input, so no micrometers cross mice). "
         "Colors are step 3's calls. The cross marks where the controls' DS1s sit on this ruler (1.7× on both "
         "blades). b draws each DS3's CSD at the peak over its mouse's DS1 and DS2 averages; the numbers are step 3's "
         "certainty that it is a DS1, from each half and from both."),
        ("What it shows", "Blends: m8's five sit halfway between its two clouds, and both halves are unsure "
         "(sinks 0.18 to 0.48). Conflicts: m1's, m13's and m5's DS3 have DS1 sinks (0.83 to 0.96) with DS2 cells "
         "(0.01 to 0.02); m3's is the reverse, DS2 sinks with DS1 cells. None comes from a missing sink. The mice "
         "are those whose split is weakest: m3 and m8 have the lowest separation of all 16 (0.22, 0.41), and m3, "
         "m8 and m13 the DS1s that least keep their type when refitted (40%, 80%, 83%; every control 100%)."),
        ("Caveats", "The ruler is each mouse's own DS2, so a mouse whose DS2s sit unusually far out compresses its "
         "cloud toward 1. m8's and m13's DS1 groups were started from the controls' 1.7× ratio, because ICA "
         "found no DS1 component in them; page 7 checks what that and step 3's other borrowed choices do."),
    ])
    save(fig, "06_ds3_what")


def page_ds3_hold():
    fig, y0 = F.page("Does the DS3 story hold? In part: m8 makes DS3s under every choice tried and m3 under all but "
                     "one, but “only PTEN mice” leans on step 3's control-made priors",
                     "DS3, DEEPER · DOES IT HOLD UP", 7)
    F.legend_mice(fig, 0.6, y0 + 0.02, extra=[Line2D([], [], color=F.FAINT, lw=0.8, ls=(0, (2, 1.5)),
                                                     label="DS2-only mouse")])
    ya = y0 + 0.5
    F.letter(fig, 0.5, ya, "a", "Demand more certainty: controls with DS1s stay near none", width=2.6)
    ax = F.axes_in(fig, 0.95, ya + 0.3, 1.95, 1.75)
    fences = DJ["fences"]
    xs = np.arange(len(fences))
    for l in LABS:
        y = np.array(DJ[l]["fences_both"], float) / DJ[l]["n"] * 100
        d2 = l in DS2_ONLY
        col = F.C_CTL if l in CTL else F.color_of(l)
        ax.plot(xs, y + 0.004, color=col, lw=0.6 if d2 else 1.1, ls=(0, (2, 1.5)) if d2 else "-", alpha=0.9,
                zorder=2 if l in CTL else 3, marker="o", ms=2 if not d2 else 0)
        if y[-1] > 0.6 and not d2:
            ax.text(xs[-1] + 0.12, y[-1], l, fontsize=5.2, color=col, va="center")
    ax.set_xticks(xs); ax.set_xticklabels(["%g%%" % (100 * (1 - f)) for f in fences], fontsize=5.8)
    ax.set_xlabel("certainty step 3 demands\nbefore it names a type")
    ax.set_ylabel("in-between DSs\n(per 100 DSs)")
    ax.set_xlim(-0.2, len(fences) - 0.4)
    c1 = [l for l in CTL if l not in DS2_ONLY]; p1 = [l for l in PTEN if l not in DS2_ONLY]
    tot = lambda labs, k: sum(DJ[l]["fences_both"][k] for l in labs)
    # ---- b bootstrap
    F.letter(fig, 3.2, ya, "b", "200 refits on resampled DSs: DS3s per refit", width=2.6)
    bx = F.axes_in(fig, 3.65, ya + 0.3, 2.15, 1.75)
    bm = {l: 100 * np.mean(DJ[l]["boot_ds3"]) / DJ[l]["n"] for l in LABS}
    rng = np.random.RandomState(2)
    for gi, labs in enumerate((CTL, PTEN)):
        for l in labs:
            x = gi + (rng.rand() - 0.5) * 0.3
            F.mouse_dot(bx, x, bm[l], l, hollow=l in DS2_ONLY)
            if bm[l] > 0.25:
                F.defer_labels(bx, [(x, bm[l])], [l])
    F.note_y(bx, list(bm.values()))
    bx.set_xticks([0, 1]); bx.set_xticklabels(["Control", "PTEN"]); bx.set_xlim(-0.6, 1.6)
    bx.tick_params(axis="x", length=0)
    bx.set_ylabel("DS3s per refit\n(per 100 DSs)")
    a_ = [bm[l] for l in c1]; b_ = [bm[l] for l in p1]
    p_boot = st.mannwhitneyu(b_, a_, alternative="greater").pvalue
    p_boot_all = st.mannwhitneyu([bm[l] for l in PTEN], [bm[l] for l in CTL], alternative="greater").pvalue
    bx.text(0.0, 1.02, "open: DS2-only mice", transform=bx.transAxes, fontsize=5.2, color=F.SOFT, va="bottom")
    # ---- c variants
    yc = ya + 2.75
    F.letter(fig, 0.5, yc, "c", "Step 3 refitted with its borrowed choices loosened: DS3s per mouse (DS2-only mice "
             "faded)", width=5.3)
    cx = F.axes_in(fig, 1.55, yc + 0.22, 4.25, 2.1)
    order = LABS
    M = np.array([[DJ[l]["variants"][v]["ds3"] for l in order] for v in VARS] +
                 [[DJ[l]["fences_sinks"][0] for l in order]], float)
    rows = [VAR_WORD[v] for v in VARS] + ["sinks alone"]
    cx.imshow(np.sqrt(M), cmap="Greens", vmin=0, vmax=np.sqrt(20), aspect="auto", interpolation="nearest")
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            v = int(M[i, j])
            cx.text(j, i, str(v) if v else "·", ha="center", va="center", fontsize=5.6 if v else 6,
                    color=("white" if v >= 8 else F.INK) if v else "#b8bdc6")
    cx.axvline(len(CTL) - 0.5, color="white", lw=2.5)
    cx.set_yticks(range(len(rows))); cx.set_yticklabels(rows, fontsize=5.6)
    cx.set_xticks(range(len(order))); cx.set_xticklabels(order, fontsize=5.8)
    for t_, l in zip(cx.get_xticklabels(), order):
        t_.set_color(F.INK if l in CTL else F.color_of(l))
    for j, l in enumerate(order):
        if l in DS2_ONLY:
            cx.add_patch(Rectangle((j - 0.5, -0.5), 1, M.shape[0], fc="white", ec="none", alpha=0.55, zorder=2))
            cx.text(j, M.shape[0] - 0.5 + 0.75, "DS2\nonly", ha="center", va="top", fontsize=4.6, color=F.SOFT,
                    style="italic", linespacing=1.0)
    cx.tick_params(length=0)
    for s_ in cx.spines.values():
        s_.set_visible(False)
    steady = {l: sum(DJ[l]["variants"][v]["ds3"] > 0 for v in VARS) for l in LABS}
    # ---- d conflicts
    yd = yc + 2.95
    F.letter(fig, 0.5, yd, "d", "The wider blur: DSs whose sinks and cells confidently name different types (each "
             "≥ 80% sure) — resolved by step 3, so never DS3s", width=5.3)
    dx = F.axes_in(fig, 0.95, yd + 0.25, 4.85, 1.35)
    conf = {l: 100 * DJ[l]["conflict_confident"] for l in LABS}
    mouse_axis(dx, conf, None, None, "", None, "sinks and cells\ndisagree (% of DSs)")
    import bat_stats as S
    T = {r_["contrast"]: r_ for r_ in S.contrasts(conf)}
    pc = st.mannwhitneyu([conf[l] for l in PTEN], [conf[l] for l in CTL], alternative="greater").pvalue
    dx.text(1.0, 1.02, "PTEN more than controls %s; IED− vs control %s" % (P(pc), P(T["IEDneg_vs_CTL"]["p"])),
            transform=dx.transAxes, fontsize=5.6, color=F.SOFT, va="bottom", ha="right")
    ff = lambda labs: ", ".join("%s %d" % (l, steady[l]) for l in labs)
    text_column(fig, ya + 0.12, [
        ("Verdict", "The DS3s are real in-betweens and they belong to four PTEN mice whose split is weak. What does "
         "not hold firmly is “only PTEN mice make them”: it rests on step 3's two priors borrowed from "
         "the controls. Loosen those and m59, a control with 5 DS1s, makes 5 to 9 DS3s too. As a group difference it "
         "is modest; as a mark of m8 and m3 it is solid."),
        ("What holds", "At every certainty step 3 could demand, from 80%% to 99.9%%, the controls with DS1s make "
         "%d in-between DS in all (m60's, at 99.9%%) and the PTEN mice with DS1s %d to %d. Resampled 200 times, "
         "m26, m61 and m60 never make one; PTEN mice with DS1s make more than controls with DS1s (%s; all 16 mice "
         "%s). Variants with any DS3 (of 8): %s." % (
             tot(c1, 4), tot(p1, 0), tot(p1, 4), P(p_boot), P(p_boot_all), ff(["m8", "m3", "m13", "m1"]))),
        ("What weakens it", "m8 holds 5 of the 9. Under the DS1 rule m5's DS3 goes with its DS1s, leaving 4 of 7 PTEN "
         "mice with DS1s against 0 of 4 controls (Fisher P 0.11). m59 makes DS3s in %d of 8 variants (each one that "
         "loosens the DS1 scatter prior) and in 16%% of refits; DS2-only m22 in 45%% of refits. That prior is the "
         "templates' (m26, m61) DS1 scatter in micrometers; set on each mouse's own geometry instead, the controls "
         "still make none." % steady["m59"]),
        ("The wider blur", "The PTEN distortion shows more plainly where sinks and cells disagree outright: m33 "
         "%.0f%%, m3 %.0f%%, m7 %.0f%%, m1 %.0f%% against %.0f to %.0f%% in controls (PTEN more %s). Step 3 settles "
         "these confidently, so they never become DS3s." % (conf["m33"], conf["m3"], conf["m7"], conf["m1"],
                                                            min(conf[l] for l in CTL), max(conf[l] for l in CTL), P(pc))),
    ])
    save(fig, "07_ds3_hold")


# ================================================================== page 1: the menu
CHIP = {"FOLLOWED UP": "#2a8c82", "HOLDS IN PART": "#c2571a", "KEPT": "#6b7280", "DONE": "#3d6f9e"}


def chip(fig, x, y, word):
    W_, H_ = fig.get_size_inches()
    fig.text(x / W_, 1 - y / H_, " %s " % word, fontsize=6.4, weight="bold", color="white", va="top", ha="left",
             bbox=dict(boxstyle="round,pad=0.25", fc=CHIP[word], ec="none"))


def page_menu():
    S, I, W = CJ["sink"], CJ["io"], CJ["whole"]
    fig, y = F.page("Follow-up to the 12-14 battery menu: one deviation per mouse in place of four directions, "
                    "fast power read against its sink, and DS3 checked to the bottom", "FOLLOW-UP MENU · 12-15", 1)
    y += 0.1
    y += F.put(fig, 0.5, y, "Your answers on the 12-14 menu, and what each became. Same data, same rules: the pipeline's "
               "step-3 types, depth only on each recording's own axis, no cell-layer guess, exploratory P values with "
               "no correction. New rule applied throughout: a mouse with 4 or fewer DS1s is DS2 only. The compasses (pages 2–5) use DS2s only.", 7.4, size=7.4,
               color="#333333", line=1.35) + 0.3
    rows = [
        ("FOLLOWED UP", "Stories 1 + 2", "pages 2–3",
         "Asked: one holistic deviation-from-control measure in place of the four balance and size directions, "
         "and a picture of its spread.",
         "The sink compass. Each DS2's two sinks (DS1s and DS3s left out) against the control pattern, turned 45° so every direction is "
         "named (both bigger or smaller, one blade alone, tipping either way); a mouse's deviation is how far its "
         "typical DS sits, in units of the controls' spread. m13 (%.1f), m3 (%.1f) and m33 (%.1f) are beyond any new "
         "control, each a different way; PTEN farther than controls %s. The spread: 100%% of m13's and m3's DS2s and "
         "87%% of m33's leave the zone that holds 95%% of control DSs, each mouse by one or two directions." % (
             S["dev"]["m13"]["dist"], S["dev"]["m3"]["dist"], S["dev"]["m33"]["dist"], P(S["lenses"]["farther_p"]))),
        ("FOLLOWED UP", "Story 3", "page 4",
         "Asked: the same idea for fast power, which is not quite a shape.",
         "The input–output compass: fast power against the sink it rides on, both against the controls' typical "
         "DS. 8 of 9 PTEN mice sit farther from the control pattern than any control (%s). IED+ mice are louder "
         "than their sinks predict (IED+ vs control %s), m8, m1 and m7 quieter; m33's small sinks keep it inside." % (
             P(I["lenses"]["farther_p"]), P(I["gain_lenses"]["IEDpos_vs_CTL"]["p"]))),
        ("FOLLOWED UP", "All three", "page 5",
         "Added: the two compasses as one number per mouse.",
         "Balance, size and fast power together: every PTEN mouse is farther from the control pattern than "
         "any control, m1 only just (PTEN farther %s; high knockout %s, IED− %s), each by its own mix: balance carries m13, m3 "
         "and m33, fast power the other six." % (P(W["lenses"]["farther_p"]),
                                                 P(W["lenses"]["contrasts"]["highKO_vs_CTL"]["p"]),
                                                 P(W["lenses"]["contrasts"]["IEDneg_vs_CTL"]["p"]))),
        ("HOLDS IN PART", "DS3", "pages 6–7",
         "Asked: a deeper dive into DS3, the bird's-eye view of PTEN's distortion; make sure the story holds up.",
         "The nine DS3s are real in-betweens (none from a missing sink) and sit where four PTEN mice's DS1 and DS2 "
         "clouds run together: m8 (5), m1, m13, m3. m8 makes them under all 8 variants of step 3 we tried (its "
         "borrowed choices loosened), m3 under 7. But “only PTEN mice” rests on step 3's control-made DS1 priors: "
         "loosened, the control m59 makes 5 to 9. Group: 4 of 7 PTEN mice with DS1s against 0 of 4 controls (P 0.11); "
         "DS3s per refit P 0.041. The distortion shows more plainly where sinks and cells disagree (m33, m3, m7, m1)."),
        ("KEPT", "Story 4", "12-14 menu, page 6",
         "Asked: keep it and move on.",
         "Unchanged: DS2s recruit 0.74 of the dentate's units in PTEN against 0.43 in controls (P 0.002; high "
         "knockout 0.0004). It uses DS2s only, so the DS1 rule does not touch it."),
        ("DONE", "DS1 rule", "page 8",
         "Asked: a mouse with 4 or fewer DS1s loses them and is called DS2 only; update the final reports.",
         "Step 3 (every menu): m22, m21, m2, m5 and m34 are DS2 only. Final reports (after step 4): m22, m21, m2, m8, "
         "m13, m3, m5 and m34 are DS2 only; their 1 to 3 DS1s are set aside with the removed DSs. Rebuilt: "
         "Final_Report_DS1_DS2 (controls and PTEN), Final_DS1_DS2 (both) and Pipeline_Stages; only m8's final "
         "separation changes (0.43 to n/a)."),
    ]
    for word, what, where, asked, done in rows:
        chip(fig, 0.5, y + 0.02, word)
        F.put(fig, 1.62, y, what, 1.3, size=8.6, weight="bold")
        F.put(fig, 1.62, y + 0.2, where, 1.3, size=6.6, color=F.SOFT)
        h1 = F.put(fig, 2.95, y, asked, 5.0, size=6.9, color=F.SOFT, style="italic", line=1.3)
        h2 = F.put(fig, 2.95, y + h1 + 0.06, done, 5.0, size=7.1, color="#222222", line=1.33)
        y += max(h1 + 0.06 + h2, 0.45) + 0.3
        fig.add_artist(Line2D([0.5 / 8.5, 8.0 / 8.5], [1 - (y - 0.15) / 11] * 2, color="#e4e6ea", lw=0.6))
    F.put(fig, 0.5, y + 0.02, "Exploratory throughout: one number per mouse, generous tests (the smallest P of the "
          "applicable tests), no correction. 7 controls (m26 m61 m60 m59 m22 m21 m2), 9 PTEN (IED−: m8 m33 m1 m7; "
          "IED+: m13 m28 m3 m5 m34); m6 out.", 7.4, size=6.3, color=F.SOFT, line=1.3)
    save(fig, "01_menu")


# ================================================================== page 8: the DS1 rule, methods, files
def page_rule():
    fig, y0 = F.page("The DS1 rule in the final reports, Story 4 kept, and how the follow-up was done",
                     "RULE, METHODS, FILES", 8)
    ya = y0 + 0.2
    F.letter(fig, 0.5, ya, "a", "DS1s per mouse at step 3 and in the final report (after step 4): 4 or fewer = DS2 only",
             width=7.4)
    ax = F.axes_in(fig, 1.35, ya + 0.15, 6.55, 1.25)
    ax.axis("off")
    PPz = np.load(os.path.join(D, "pipe.npz"))
    cols = LABS
    r3 = [int((E4["tB|" + l] == 1).sum()) for l in cols]
    rf = [int((PPz["final|" + l] == 1).sum()) for l in cols]
    cell = lambda n: "DS2 only\n(%d)" % n if n < 5 else "%d" % n
    tb = ax.table(cellText=[[cell(n) for n in r3], [cell(n) for n in rf]], rowLabels=["step 3 (menus)", "final report"],
                  colLabels=cols, loc="upper center", cellLoc="center")
    tb.auto_set_font_size(False); tb.set_fontsize(5.8); tb.scale(1, 2.6)
    for (i, j), c in tb.get_celld().items():
        c.set_edgecolor("#d9dce2"); c.set_linewidth(0.5)
        if i == 0:
            c.set_text_props(weight="bold", color=F.INK if j < 0 or cols[j] in CTL else F.color_of(cols[j]))
            c.set_facecolor("#f3f4f6")
        elif j >= 0 and "only" in c.get_text().get_text():
            c.set_facecolor("#fbeee6")
    y = ya + 1.65
    blocks = [
        ("The DS1 rule (12-15)", "A mouse with 4 or fewer DS1s is reported as DS2 only, and those few DS1s are set "
         "aside. At step 3, the types every menu uses, that is m22, m21 and m2 among the controls and m5 and m34 "
         "among the PTEN mice; no mouse has 3 or 4, so the battery's own minimum of 5 per type already matched it "
         "(only the separation menu gave m2 and m34 a separation index from 2 DS1s each). In the final reports, after "
         "step 4's garbage step, m8 (3 left), m13 (1) and m3 (1) join them. The reports say “DS2 only”, gray "
         "the set-aside DS1s with the removed DSs, and m8's final separation becomes n/a. m28 is the reverse case, 12 "
         "DS1s and no DS2s after step 4, which the rule does not cover."),
        ("Story 4, kept", "DS2s recruit a larger share of the dentate's Kilosort units in PTEN mice (0.74 against "
         "0.43; P 0.002, high knockout P 0.0004, 12-14 menu page 6). It counts DS2s only, so the rule changes "
         "nothing in it."),
        ("The two compasses", "DS2s only: every DS2 of a mouse (DS1s and DS3s left out) is measured against "
         "the control DS2 pattern: the mean over the 7 controls of each control's median log2 sink peak, per "
         "blade, and the same for fast power (240–420 Hz, dB over "
         "the event's own baseline 150 ms earlier). Sink compass: x = (lower − upper)/√2, y = (upper + lower)"
         "/√2 in log2. Input–output: sink size (mean of the two blades, log2) against fast power (dB); the "
         "dashed line is the controls' DS-to-DS slope, pooled within mice (Theil–Sen, %.1f dB per doubling)." %
         CJ["slope_db_per_doubling"]),
        ("Deviation and spread", "A mouse's typical DS is the median of each coordinate. Its deviation is the "
         "Mahalanobis distance from the 7 controls' typical DSs (a control against the other six), with a "
         "single-case P from Hotelling's T² for one case against a small sample (F with 2 and n−2 df); the "
         "gray ellipse is where that P is 0.05. The control DS zone pools every control DS (each mouse weighted "
         "equally); a DS is outside past the controls' own 95th percentile of Mahalanobis radius. The three-axis "
         "distance standardizes each axis by the controls' spread and takes the root of the sum of squares; its "
         "single-case P comes from 20,000 new controls drawn from the controls' own spread."),
        ("DS3 refits", "Step 3 (ev4_cells_pick.py, as pipe1_run.py runs it) was rebuilt from its saved inputs and "
         "reproduced every posterior exactly, then refitted: certainty fences from 80% to 99.9%; 200 bootstrap "
         "refits each applied to every DS; and eight variants of its two control-borrowed priors (the DS1 scatter, "
         "from m26 and m61 in micrometers, weight 30 DSs; the DS1 center at the ICA generator, weight 30) and of the "
         "cells' signature (m26 + m61, or either alone). Sinks-vs-cells disagreement: both halves at least 80% sure "
         "and naming different types."),
        ("Files", "This folder: DS_PTEN_vs_CTL_Followup_121526.pdf; pages/ (PDF and 300 dpi PNG); tables/ "
         "(deviation_per_mouse.csv, ds3_per_mouse.csv, ds3_events.csv); code/ (fu1_ds3.py refits, fu2_compass.py "
         "deviations, fu3_pages.py pages, fu4_package.py; pipe2_figures.py and pipe7_final_report.py with the DS1 "
         "rule). Working copies in Tool development/ICA/DS Signatures/code, data in ../data (fu_ds3.*, fu_compass.*). "
         "Final reports: Tool development/ICA/DS Signatures/out."),
    ]
    for h, t in blocks:
        F.put(fig, 0.5, y, h, 7.4, size=8.0, weight="bold")
        y += 0.2
        y += F.put(fig, 0.5, y, t, 7.4, size=6.9, color="#333333", line=1.33) + 0.17
    save(fig, "08_rule_methods")


def plt_circle(r, color):
    from matplotlib.patches import Circle
    return Circle((0, 0), r, fc=color, ec="none", zorder=0.5)


if __name__ == "__main__":
    want = sys.argv[1:] or ["sink"]
    for w in want:
        globals()["page_" + w]()
