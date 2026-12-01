"""PTEN poster v9 (2026-11-29): the theta / CNO section's two new panels.

  T_ied_rate   the new D (in place of the patch-clamp panel; the meeting: "the bottom left should be showing that for
               sure IED rate does not meaningfully go down"; the user: "something short and sweet ... that will say IED
               count rose"). IEDs per minute in each IED+ mouse, baseline and after CNO, from the CNO supplement
               (PTEN_CNO_Menu_112926, question A: the Root Canal Halo set; each mouse's own exact rate test).
  T_roc9       E redrawn so that it explains itself (Shahriar: "Explain right hand side graph"; the meeting: "I don't
               know what 0.20 means"): the left plot says the AUC fell by 0.20, from 0.97 to 0.78; the right plot
               labels each mouse's two points (baseline, CNO), names the dashed line and what it catches, and keeps the
               CNO-drop AUC. The values are read from the behavior menu's page 22 a exactly as in v6 (fig_theta2.t_roc).

  python fig_theta9.py [rate] [roc]"""
import json
import os
import sys

import numpy as np
from matplotlib.lines import Line2D

import pstats as PS
import style as S
import vec as V
from digitize_theta import BM
from fig_theta2 import recolor

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
DATA = os.path.join(HERE, "data")


def t_ied_rate():
    q = json.load(open(os.path.join(DATA, "q_rates.json")))
    k = q["sets"]["halo"]["kinds"]["IED"]
    pm = k["per_mouse"]
    mice = ["m5", "m28", "m34", "m13"]
    W, H = 4.2, 3.2
    fig = S.figure(W, H)
    ax = S.ax_at(fig, 0.78, 0.72, 1.75, 2.0)
    for m in mice:
        b, c = pm[m]["rate_base"], pm[m]["rate_cno"]
        up = c > b
        ax.plot([0, 1], [b, c], c=S.PT_POS, lw=1.6 if up else 1.2, alpha=0.95 if up else 0.6, zorder=2)
        ax.scatter([0, 1], [b, c], s=48, marker="D", color=S.PT_POS, edgecolor="white", lw=0.7, zorder=3, alpha=1 if up else 0.75)
        ax.text(1.12, c, "%s  ×%s" % (m, ("%.1f" % pm[m]["rr"]) if pm[m]["rr"] >= 1 else "%.2f" % pm[m]["rr"]), fontsize=S.SMALL + 0.5,
                va="center", ha="left", color=S.INK if up else S.SOFT)
    ax.set_xlim(-0.3, 1.25)
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["Baseline", "CNO"], fontsize=S.NOTE)
    ax.tick_params(axis="x", length=0)
    ax.set_ylim(0, 4.2)
    ax.set_yticks([0, 1, 2, 3, 4])
    ax.tick_params(axis="y", labelsize=S.SMALL + 1)
    ax.set_ylabel("IEDs per minute", fontsize=S.NOTE)
    S.text_at(fig, 0.05, 0.03, "IED rate rose after CNO", fontsize=S.NOTE + 1, fontweight="bold")
    S.text_at(fig, 0.05, 0.3, "in 3 of 4 IED+ mice", fontsize=S.SMALL + 0.5, color=S.SOFT)
    S.save(fig, os.path.join(OUT, "T_ied_rate.png"))
    ev = k["events"]["by_group"]["IED+"]
    print("T_ied_rate:", {m: (round(pm[m]["rate_base"], 2), round(pm[m]["rate_cno"], 2), round(pm[m]["rr"], 2), "%.2g" % pm[m]["p"]) for m in mice},
          "all four: x%.2f (95%% CI %.2f-%.2f), P %.3f" % (ev["rr"], ev["lo"], ev["hi"], ev["p"]))


def t_roc9():
    pg = V.page(os.path.join(BM, "22_theta_csd_marks_the_ied_mice.pdf"))
    ps = V.paths(pg, (134, 151, 470, 283))
    ax_x, ax_y = V.Axis(175.6, 0, 263.8, 1), V.Axis(261.4, 0, 172.8, 1)
    my = V.Axis(262.6, 0, 179.5, 0.08)
    cols = {"WT": (330.0, 348.1), "KO, no IED": (383.3, 401.5), "KO, IED": (436.7, 454.9)}
    W, H = 7.7, 3.3
    fig = S.figure(W, H)
    # ---- left: the ROC at baseline and after CNO
    a = S.ax_at(fig, 0.7, 0.62, 2.2, 2.15)
    a.plot([0, 1], [0, 1], c=S.FAINT, lw=0.9, ls=(0, (3, 2)))
    for p in ps:
        if p["type"] != "s" or p["rect"].x1 > 275:
            continue
        if p["rect"].y0 > 244 and p["rect"].width < 14 and p["rect"].x0 > 180:
            continue                                                       # the source's legend keys
        if V.near(p["stroke"], (0.04, 0.04, 0.04), 0.05) and p["width"] > 1.2:
            col, lw = S.PT_POS, 2.4
        elif V.near(p["stroke"], (0.54, 0.54, 0.51), 0.05) and p["width"] > 1.2:
            col, lw = S.PT_CTL, 2.4
        else:
            continue
        q = V.polyline(p)
        a.plot(ax_x(q[:, 0]), ax_y(q[:, 1]), c=col, lw=lw, solid_capstyle="butt", zorder=3 if col == S.PT_POS else 2)
    a.set_xlim(-0.02, 1.02)
    a.set_ylim(-0.02, 1.03)
    a.set_xticks([0, 0.5, 1])
    a.set_yticks([0, 0.5, 1])
    a.set_xlabel("False positives", fontsize=S.NOTE)
    a.set_ylabel("True positives", fontsize=S.NOTE)
    a.tick_params(labelsize=S.SMALL + 0.5)
    a.legend(handles=[Line2D([], [], c=S.PT_POS, lw=2.4, label="Baseline  0.97"),
                      Line2D([], [], c=S.PT_CTL, lw=2.4, label="After CNO  0.78")],
             loc="lower right", fontsize=S.SMALL, handlelength=1.0, borderaxespad=0.1, title="AUC", title_fontsize=S.SMALL,
             alignment="left", frameon=True, facecolor="white", edgecolor="none", framealpha=1)
    S.text_at(fig, 0.05, 0.02, "Theta current picks out the IED mice", fontsize=S.NOTE, fontweight="bold")
    S.text_at(fig, 0.05, 0.27, "AUC falls by 0.20 with CNO (P 0.026)", fontsize=S.SMALL + 0.5, color=S.INK)
    # ---- right: each mouse, baseline -> CNO
    b = S.ax_at(fig, 3.95, 0.62, 3.6, 2.15)
    for p in ps:
        if p["type"] == "s" and p["rect"].x0 > 300 and p["width"] < 1.0:
            c = recolor(p["stroke"])
            if c:
                q = V.polyline(p)
                b.plot(q[:, 0], my(q[:, 1]), c=c, lw=1.0, alpha=0.9, zorder=2)
        if p["type"] == "s" and p["rect"].x0 > 300 and V.near(p["stroke"], (0.04, 0.04, 0.04), 0.05) and p["width"] > 1.2:
            q = V.polyline(p)
            b.plot(q[:, 0], my(q[:, 1]), c=S.INK, lw=3.0, zorder=4, solid_capstyle="butt")
    for m in V.markers(ps, maxsize=5):
        c = recolor(m["fill"])
        if c and m["x"] > 300:
            b.scatter([m["x"]], [my(m["y"])], s=30, marker="D" if m["shape"] == "D" else "o", color=c, edgecolor="white", lw=0.6, zorder=3)
    cut = float(my(227.2))
    b.axhline(cut, c=S.SOFT, lw=1.0, ls=(0, (4, 2)), zorder=1)
    b.text(cols["WT"][0] - 21, 0.089, "dashed: the best baseline cutoff;\nabove it at baseline: all 5 IED\nmice and 2 of the 16 others",
           fontsize=S.SMALL - 0.5, color=S.SOFT, va="top", ha="left", linespacing=1.08)
    ticks, labels = [], []
    for g, (xb, xc) in cols.items():
        ticks += [xb, xc]
        labels += ["base", "CNO"]
    b.set_xticks(ticks)
    b.set_xticklabels(labels, fontsize=S.SMALL - 0.5)
    b.tick_params(axis="x", length=0, pad=2)
    for (g, (xb, xc)), c in zip(cols.items(), (S.INK, S.PT_NEG_LINE, S.PT_POS)):
        b.text((xb + xc) / 2, -0.15, g, transform=b.get_xaxis_transform(), ha="center", va="top", fontsize=S.SMALL + 1, color=c,
               fontweight="bold")
    b.set_xlim(cols["WT"][0] - 24, cols["KO, IED"][1] + 22)
    b.set_ylim(0, 0.09)
    b.set_yticks([0, 0.04, 0.08])
    b.tick_params(axis="y", labelsize=S.SMALL + 0.5)
    b.set_ylabel("MML2 + GCL2 theta CSD", fontsize=S.NOTE)
    S.text_at(fig, 3.3, 0.02, "Each mouse, baseline → CNO", fontsize=S.NOTE, fontweight="bold")
    S.text_at(fig, 3.3, 0.27, "CNO lowers it most in the IED mice", fontsize=S.SMALL + 0.5)
    S.save(fig, os.path.join(OUT, "T_roc9.png"))
    print("T_roc9")


if __name__ == "__main__":
    want = sys.argv[1:] or ["rate", "roc"]
    if "rate" in want:
        t_ied_rate()
    if "roc" in want:
        t_roc9()
