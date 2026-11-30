"""PTEN poster v9 (2026-11-29): the behavior panels Rain asked for on v8, redrawn from the behavioral menu's vector pages
in the poster's look (fig_behavior.py has the method: every point is read off the source page; axes are calibrated from
the source's own tick labels; every r, P and n is the source's, and the fits are recomputed only to draw them).

  B_arrive    J, all together (Rain: "These parts of figure J got cut. Very important to keep these!"; the meeting: "it
              should all be together"): menu page 10 (report Fig 8) a, every directed run into the hidden goal at phase 10
              of one mouse per group, centred on the goal, coloured by speed, the dot 1.2 s after entry (green inside =
              reward, red outside = miss); b, one typical run each with its slowing ratio; c, mean speed around goal entries
              (v6's B_speed, the same reading).
  B_entries   K, the missing graph (Rain: "BM-13 C ... Hi mice enter the zone the same amount as WT, but they receive fewer
              rewards on phase 10"; "Simplify title"): menu page 15 c, goal-zone entries against rewards at hidden phase 10.
  B_cno_vis   L (Rain: "BM-22 A ... CNO has no effect on behavior for visible goals ... Show this is visible")
  B_cno_hid   M (Rain: "BM-22 B ... CNO has an effect on behavior for hidden goals ... Show this is hidden"): menu page 24
              a and b, right-hand plots, the change in goal-zone time with CNO against % KO.

  python fig_behavior9.py [arrive] [entries] [cno]"""
import os
import sys

import numpy as np
from matplotlib.cm import ScalarMappable
from matplotlib.collections import LineCollection
from matplotlib.colors import Normalize
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, Polygon
from scipy import stats as st

import style as S
import vec as V
from fig_behavior import pdf, group_of, COL, FILLC, BLUE, GREEN, RED, NOVEL, OUT, style_ax

REWARD, MISS = "#1A7F37", "#D1242F"            # the source's green (reward) and red (miss) dots


# ================================================================================================= J: page 10 a, b, c
def _segments(ps, x0, x1, width=None):
    out = []
    for p in ps:
        if p["type"] == "s" and p["kinds"] == "l" and x0 <= p["rect"].x0 <= x1 and (width is None or abs(p["width"] - width) < 0.05):
            q = V.polyline(p)
            out.append((q, p["stroke"]))
    return out


def _dots(ps, x0, x1, width):
    return [p for p in ps if p["type"] == "fs" and abs(p["width"] - width) < 0.05 and x0 <= p["rect"].x0 <= x1]


def b_arrive():
    pg = V.page(pdf("10_arriving_at_the_goal.pdf"))
    pa = V.paths(pg, (38, 150, 412, 305))
    pb = V.paths(pg, (38, 335, 412, 382))
    goals_a = [(113.5, 225.3), (219.55, 225.3), (325.6, 225.3)]       # goal-circle centres (pt); radius 6.2 pt = 5.2 cm
    goals_b = [(127.2, 369.3), (233.25, 369.3), (339.25, 369.3)]      # page 10 b: radius 7.6 pt
    cm_a, cm_b = 12.0 / 10, 7.6 / 5.2                                 # pt per cm (a: the 10 cm bar; b: the same goal)
    who = [("WT (M22)", "13 runs · 54% rewarded", S.PT_CTL, "slowing ratio 0.53"),
           ("Lo KO (M10)", "14 runs · 57% rewarded", S.PT_NEG_LINE, "slowing ratio 0.52"),
           ("Hi KO (M34)", "27 runs · 4% rewarded", S.PT_POS, "slowing ratio 0.79")]
    W, H = 7.2, 5.42
    fig = S.figure(W, H)
    pw, gap = 2.12, 0.1
    xs0 = [0.05 + k * (pw + gap) for k in range(3)]
    span = 50.0                                                        # cm shown either side of the goal (x)
    for k, ((gx, gy), (name, runs, col, slow)) in enumerate(zip(goals_a, who)):
        ax = S.ax_at(fig, xs0[k], 0.74, pw, 1.3)
        x0, x1 = ((50, 150), (165, 240), (260, 372))[k]                # each mouse's runs on the page
        segs = _segments(pa, x0, x1, width=0.75)
        lines = [np.column_stack([(q[:, 0] - gx) / cm_a, -(q[:, 1] - gy) / cm_a]) for q, _c in segs]
        ax.add_collection(LineCollection(lines, colors=[c for _q, c in segs], linewidths=0.9, capstyle="round", zorder=2))
        for p in _dots(pa, x0, x1, 0.45):
            r = p["rect"]
            c = REWARD if group_of(p["fill"]) is None and p["fill"][1] > 0.4 else MISS
            ax.scatter([((r.x0 + r.x1) / 2 - gx) / cm_a], [-((r.y0 + r.y1) / 2 - gy) / cm_a], s=13, color=c, edgecolor="white",
                       lw=0.4, zorder=4)
        ax.add_patch(Circle((0, 0), 6.2 / cm_a, fill=False, ec=S.INK, lw=1.3, zorder=5))
        ax.set_xlim(-span, span)
        ax.set_ylim(-span * 1.3 / pw * 0.95, span * 1.3 / pw * 0.95)
        ax.set_aspect("equal", adjustable="datalim")
        S.bare(ax)
        ax.text(0.5, 1.2, name, transform=ax.transAxes, ha="center", va="bottom", fontsize=S.NOTE, fontweight="bold", color=col)
        ax.text(0.5, 1.07, runs, transform=ax.transAxes, ha="center", va="bottom", fontsize=S.SMALL - 0.5, color=S.SOFT)
        if k == 0:
            ax.plot([-46, -36], [-17, -17], c=S.INK, lw=1.6, solid_capstyle="butt")
            ax.text(-41, -19, "10 cm", ha="center", va="top", fontsize=S.SMALL - 1, color=S.SOFT)
        # b: one typical run
        bx = S.ax_at(fig, xs0[k], 2.2, pw, 0.46)
        (gx2, gy2) = goals_b[k]
        x0b, x1b = ((65, 140), (190, 245), (278, 372))[k]
        segs = _segments(pb, x0b, x1b, width=1.5)
        lines = [np.column_stack([(q[:, 0] - gx2) / cm_b, -(q[:, 1] - gy2) / cm_b]) for q, _c in segs]
        bx.add_collection(LineCollection(lines, colors=[c for _q, c in segs], linewidths=1.6, capstyle="round", zorder=2))
        for p in _dots(pb, x0b, x1b, 0.23):
            r = p["rect"]
            bx.scatter([((r.x0 + r.x1) / 2 - gx2) / cm_b], [-((r.y0 + r.y1) / 2 - gy2) / cm_b], s=5, color=p["fill"], lw=0, zorder=3)
        for p in _dots(pb, x0b, x1b, 0.53):
            r = p["rect"]
            c = REWARD if p["fill"][1] > 0.4 else MISS
            bx.scatter([((r.x0 + r.x1) / 2 - gx2) / cm_b], [-((r.y0 + r.y1) / 2 - gy2) / cm_b], s=26, color=c, edgecolor="white",
                       lw=0.5, zorder=5)
        bx.add_patch(Circle((0, 0), 5.2, fill=False, ec=S.INK, lw=1.3, zorder=4))
        bx.set_xlim(-40, 22)
        bx.set_ylim(-8, 8)
        bx.set_aspect("equal", adjustable="datalim")
        S.bare(bx)
        bx.text(0.0, 1.0, slow, transform=bx.transAxes, ha="left", va="bottom", fontsize=S.SMALL - 0.5, color=S.SOFT)
    # speed colour bar and the dot key
    cax = S.ax_at(fig, 6.88, 0.8, 0.11, 1.15)
    cb = fig.colorbar(ScalarMappable(norm=Normalize(0, 35), cmap="viridis"), cax=cax)
    cb.set_ticks([0, 15, 30])
    cb.ax.tick_params(labelsize=S.SMALL - 1.5, length=2.5, pad=1.5)
    cb.outline.set_linewidth(0.6)
    S.text_at(fig, 6.7, 0.55, "cm/s", fontsize=S.SMALL - 1.5, color=S.SOFT)
    hs = [Line2D([], [], ls="", marker="o", ms=5.5, mfc=REWARD, mec="white", label="in the zone 1.2 s after entry (reward)"),
          Line2D([], [], ls="", marker="o", ms=5.5, mfc=MISS, mec="white", label="outside it (miss)")]
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.0, 1.0), ncol=2, fontsize=S.SMALL - 1, handletextpad=0.2,
               columnspacing=1.0, borderaxespad=0.1)
    # c: speed around goal entries (fig_behavior2.b_speed, same reading)
    ya = V.Axis(538.6, 0, 453.9, 25)
    panels = [((48, 160), V.Axis(111.9, 0, 130.3, 1), "Hidden, trained\nlocation (phase 7)", "P 0.176"),
              ((160, 268), V.Axis(219.6, 0, 237.8, 1), "Hidden, last\nrotation (phase 10)", "P < 0.001"),
              ((268, 380), V.Axis(326.9, 0, 345.3, 1), "Cued, last\nrotation (phase 10)", "P 0.176")]
    for k, ((x0, x1), xa, title, pv) in enumerate(panels):
        ps = V.paths(pg, (x0, 440, x1, 545))
        ax = S.ax_at(fig, 0.6 + k * 2.2, 3.22, 1.95, 1.58)
        ax.axvspan(0, 1.2, color=NOVEL, lw=0, zorder=0)
        for g in (GREEN, BLUE, RED):
            for p in ps:
                if p["type"] == "f" and V.near(p["fill"], g, 0.06) and p["rect"].width > 8:
                    q = p["pts"]
                    ax.add_patch(Polygon(np.column_stack([xa(q[:, 0]), ya(q[:, 1])]), closed=True, fc=FILLC[g], ec=COL[g], lw=0.6,
                                         alpha=0.75 if g != BLUE else 0.85, zorder=2 if g != RED else 3))
        ax.set_xlim(-2.1, 2.6)
        ax.set_ylim(0, 27)
        ax.set_xticks([-2, -1, 0, 1, 2])
        ax.set_yticks([0, 10, 20])
        if k:
            ax.set_yticklabels([])
        style_ax(ax)
        ax.set_title(title, fontsize=S.SMALL + 0.5, fontweight="bold", pad=13, linespacing=1.0)
        ax.text(0.6, 27.3, "1.2 s to earn it", ha="center", va="bottom", fontsize=9, color=S.SOFT, clip_on=False)
        ax.text(-2.0, 1.5, "reward window,\nHi vs WT: " + pv, ha="left", va="bottom", fontsize=9.5, linespacing=1.05,
                fontweight="bold" if "<" in pv else "normal")
        if k == 1:
            ax.set_xlabel("Time from goal entry (s)", fontsize=S.NOTE)
    fig.axes[-3].set_ylabel("Speed (cm/s)", fontsize=S.NOTE)
    S.save(fig, os.path.join(OUT, "B_arrive.png"))
    print("B_arrive")


# ================================================================================================= K: page 15 c
def b_entries():
    pg = V.page(pdf("15_what_they_do_instead.pdf"))
    ps = V.paths(pg, (128, 360, 320, 535))
    ox, oy, sx = 169.99, 495.79, 1.2279                         # origin (the reference lines' common start), pt per entry
    sy = sx * 3 * (495.79 - 343.45) / (310.556 - 169.99)        # the "one in three" line fixes the y scale
    pts = []
    for m in V.markers(ps, maxsize=6):
        g = group_of(m["fill"])
        if g is None or abs(m["w"] - 4.81) > 0.2 or m["y"] < 400 and m["x"] < 186:       # the source's legend dots
            continue
        pts.append(((m["x"] - ox) / sx, (oy - m["y"]) / sy, g))
    W, H = 2.33, 2.55
    fig = S.figure(W, H)
    ax = S.ax_at(fig, 0.6, 0.6, 1.64, 1.45)
    xx = np.array([0, 112])
    for k in (3, 6):
        ax.plot(xx, xx / k, c=S.FAINT, lw=0.9, zorder=1)
    ax.text(93, 31.4, "1 in 3", fontsize=9, color=S.SOFT, ha="center", va="bottom", clip_on=False)
    ax.text(111, 15.4, "1 in 6", fontsize=9, color=S.SOFT, ha="right", va="top")
    for x, y, g in sorted(pts, key=lambda t: {BLUE: 0, GREEN: 1, RED: 2}[t[2]]):
        ax.scatter(x, y, s=30, color=FILLC[g], edgecolor="white", lw=0.5, zorder=3)
    ax.set_xlim(0, 112)
    ax.set_ylim(0, 31)
    ax.set_xticks([0, 50, 100])
    ax.set_yticks([0, 10, 20, 30])
    style_ax(ax)
    ax.set_xlabel("Goal-zone entries", fontsize=S.NOTE)
    ax.set_ylabel("Rewards", fontsize=S.NOTE)
    S.text_at(fig, 0.02, 0.02, "Hidden goal, phase 10", fontsize=S.NOTE, fontweight="bold")
    S.text_at(fig, 0.02, 0.27, "as many entries, fewer rewards", fontsize=S.SMALL, color=S.INK)
    S.save(fig, os.path.join(OUT, "B_entries.png"))
    by = {g: np.array([(x, y) for x, y, gg in pts if gg == g]) for g in (BLUE, GREEN, RED)}
    print("B_entries: n", {k: len(v) for k, v in zip(("WT", "Lo", "Hi"), by.values())},
          "means entries/rewards", {k: tuple(np.round(v.mean(0), 1)) for k, v in zip(("WT", "Lo", "Hi"), by.values())},
          "Hi vs WT MW P entries %.2f rewards %.3f" % (st.mannwhitneyu(by[RED][:, 0], by[BLUE][:, 0]).pvalue,
                                                         st.mannwhitneyu(by[RED][:, 1], by[BLUE][:, 1]).pvalue))


# ================================================================================================= L, M: page 24 a, b
def b_cno(which):
    pg = V.page(pdf("24_cno_and_behavior.pdf"))
    clip, y0p, ppu, title, sub, r_txt, out = {
        "vis": ((360, 180, 470, 275), 212.38, 11.0, "Goal visible", "CNO has no effect", "r +0.15, P 0.51, n 22", "B_cno_vis.png"),
        "hid": ((360, 315, 470, 410), 368.38, 9.435, "Goal hidden", "goal time rises more with % KO", "r +0.56, P 0.007, n 22",
                "B_cno_hid.png")}[which]
    ps = V.paths(pg, clip)
    xko = lambda x: (x - 378.31) / 2.572                                         # % KO (labels 0..30 at 378.31..455.46)
    yv = lambda y: (y0p - y) / ppu
    pts = []
    for p in ps:
        if p["type"] != "fs":
            continue
        g = group_of(p["fill"])
        r = p["rect"]
        if g is None or not (2.5 < r.width < 5.0):
            continue
        pts.append((xko((r.x0 + r.x1) / 2), yv((r.y0 + r.y1) / 2), g, "D" if p["kinds"] == "llll" else "o"))
    x = np.array([t[0] for t in pts])
    y = np.array([t[1] for t in pts])
    r_, p_ = st.pearsonr(x, y)
    W, H = 2.33, 2.55
    fig = S.figure(W, H)
    ax = S.ax_at(fig, 0.8, 0.6, 1.46, 1.45)
    b1, b0 = np.polyfit(x, y, 1)
    xx = np.linspace(-1, 30, 60)
    n_ = len(x)
    s_e = np.sqrt(np.sum((y - (b0 + b1 * x)) ** 2) / (n_ - 2))
    se = s_e * np.sqrt(1 / n_ + (xx - x.mean()) ** 2 / np.sum((x - x.mean()) ** 2))
    tq = st.t.ppf(0.975, n_ - 2)
    ax.fill_between(xx, b0 + b1 * xx - tq * se, b0 + b1 * xx + tq * se, color="#9AA3AE", alpha=0.25, lw=0, zorder=1)
    ax.plot(xx, b0 + b1 * xx, c=S.INK, lw=1.4, zorder=2)
    ax.axhline(0, c=S.FAINT, lw=0.8, zorder=0)
    for xi, yi, g, mk in sorted(pts, key=lambda t: {BLUE: 0, GREEN: 1, RED: 2}[t[2]]):
        ax.scatter(xi, yi, s=30 if mk == "o" else 34, marker=mk, color=FILLC[g], edgecolor=S.INK if mk == "D" else "white",
                   lw=0.7 if mk == "D" else 0.5, zorder=3)
    ax.set_xlim(-2, 31)
    ax.set_xticks([0, 10, 20, 30])
    ax.set_ylim(-5.4 if which == "vis" else -3.6, 3.0 if which == "vis" else 5.2)
    style_ax(ax)
    ax.set_xlabel("% KO", fontsize=S.NOTE)
    ax.set_ylabel("Goal time, CNO − base\n(% of session)", fontsize=S.SMALL - 0.5, linespacing=1.0)
    ax.text(0.98, 0.03, r_txt, transform=ax.transAxes, ha="right", va="bottom", fontsize=S.SMALL - 0.5,
            color=S.INK if which == "hid" else S.SOFT, fontweight="bold" if which == "hid" else "normal")
    S.text_at(fig, 0.02, 0.02, title, fontsize=S.NOTE, fontweight="bold")
    S.text_at(fig, 0.02, 0.27, sub, fontsize=S.SMALL, color=S.INK)
    S.save(fig, os.path.join(OUT, out))
    print(out, "n", n_, "r %.2f P %.3g (source %s)" % (r_, p_, r_txt), "groups", {g: sum(1 for t in pts if t[2] == g) for g in (BLUE, GREEN, RED)},
          "diamonds", sum(1 for t in pts if t[3] == "D"))


if __name__ == "__main__":
    want = sys.argv[1:] or ["arrive", "entries", "cno"]
    if "arrive" in want:
        b_arrive()
    if "entries" in want:
        b_entries()
    if "cno" in want:
        b_cno("vis")
        b_cno("hid")
