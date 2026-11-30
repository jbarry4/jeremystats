"""PTEN v10 readout: the variants of Figure 6 H offered for v11 (the user: "Do the same graph, own axis and then add the
variation to the supplementary report"). Same data as the poster's H (Jeremy menu follow-up, counts_per_mouse.csv).

  H_var_separate.png   DS per minute as its own bar panel above the BT / IED-class bars (same mouse order)
  H_var_per100.png     BT and IED-class events per 100 DS (normalized to each mouse's DS), DS per minute written under each bar"""
import os

import numpy as np
import pandas as pd
from matplotlib.lines import Line2D

import style as S

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
MEN = r"C:\Users\info\Desktop\JeremyStats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc"
CNT = pd.read_csv(os.path.join(MEN, "Jeremy_Menu_Followup_112526", "tables", "counts_per_mouse.csv"))
Q1 = pd.read_csv(os.path.join(MEN, "Jeremy_Menu_TightLayers_112726", "tables", "q1_q2_per_mouse.csv"))
GROUP = dict(zip(Q1.mouse, Q1.group))
KO = dict(zip(Q1.mouse, Q1.knockout_pct))
ORDER = [m for g in ("CTL", "IED-", "IED+") for m in Q1.mouse if GROUP[m] == g]
C_BT, C_IED, C_DS, C_POS = S.PT_BT, S.PT_IED, S.PT_DS, S.PT_POS
ds = dict(zip(CNT.mouse, CNT.DS_per_min))
bt = dict(zip(CNT.mouse, CNT.BT_per_min))
ied = dict(zip(CNT.mouse, CNT.IED_per_min))
nds, nbt, nied = (dict(zip(CNT.mouse, CNT[c])) for c in ("DS", "BT", "IED_class"))


def xlabels(a):
    a.set_xticks(range(len(ORDER)))
    a.set_xticklabels(["%s\n%s" % (m, "" if GROUP[m] == "CTL" else "%.0f%%" % KO[m]) for m in ORDER], fontsize=S.SMALL)
    for tl, m in zip(a.get_xticklabels(), ORDER):
        tl.set_color(S.INK if GROUP[m] == "CTL" else C_POS if GROUP[m] == "IED+" else "#C0679A")
    a.tick_params(axis="x", length=0)
    a.set_xlim(-0.6, len(ORDER) - 0.4)


def groups_bar(a, y):
    for x0, x1, lab, col in ((0, 6, "Control", S.INK), (7, 10, "PTEN IED\u2212", "#C0679A"), (11, 15, "PTEN IED+", C_POS)):
        a.plot([x0 - 0.3, x1 + 0.3], [y, y], c=col, lw=1.4, clip_on=False)
        a.text((x0 + x1) / 2, y * 1.02, lab, ha="center", va="bottom", fontsize=S.NOTE, color=col, fontweight="bold")


def separate():
    fig = S.figure(9.6, 4.6)
    t = S.ax_at(fig, 0.82, 0.45, 8.6, 1.3)
    t.bar(range(len(ORDER)), [ds[m] for m in ORDER], color=C_DS, width=0.72, edgecolor="white")
    t.set_ylabel("DS per\nminute", fontsize=S.NOTE)
    t.set_ylim(0, 16)
    t.set_xticks([])
    t.set_xlim(-0.6, len(ORDER) - 0.4)
    groups_bar(t, 16.5)
    a = S.ax_at(fig, 0.82, 2.05, 8.6, 1.9)
    for i, m in enumerate(ORDER):
        a.bar(i, bt[m], color=C_BT, width=0.72, edgecolor="white", lw=0.6)
        a.bar(i, ied[m], bottom=bt[m], color=C_IED, width=0.72, edgecolor="white", lw=0.6)
    a.set_ylim(0, 4)
    a.set_ylabel("BT and IED-class\nper minute", fontsize=S.NOTE)
    xlabels(a)
    a.legend(handles=[Line2D([], [], ls="", marker="s", ms=10, mfc=C_BT, mec="none", label="BTs"),
                      Line2D([], [], ls="", marker="s", ms=10, mfc=C_IED, mec="none", label="IED-class events")],
             loc="upper left", fontsize=S.NOTE)
    S.save(fig, os.path.join(OUT, "H_var_separate.png"))


def per100():
    fig = S.figure(9.6, 3.7)
    a = S.ax_at(fig, 0.82, 0.45, 8.6, 2.2)
    for i, m in enumerate(ORDER):
        b, d = 100 * nbt[m] / nds[m], 100 * nied[m] / nds[m]
        a.bar(i, b, color=C_BT, width=0.72, edgecolor="white", lw=0.6)
        a.bar(i, d, bottom=b, color=C_IED, width=0.72, edgecolor="white", lw=0.6)
        a.text(i, -14.5, "%.1f" % ds[m], ha="center", va="top", fontsize=9.5, color=C_DS, clip_on=False)
    a.text(-0.9, -14.5, "DS/min", ha="right", va="top", fontsize=9.5, color=C_DS, clip_on=False)
    a.set_ylim(0, 36)
    a.set_ylabel("Events per 100 DS", fontsize=S.NOTE)
    xlabels(a)
    a.tick_params(axis="x", pad=3)
    groups_bar(a, 37)
    a.legend(handles=[Line2D([], [], ls="", marker="s", ms=10, mfc=C_BT, mec="none", label="BTs"),
                      Line2D([], [], ls="", marker="s", ms=10, mfc=C_IED, mec="none", label="IED-class events")],
             loc="upper left", fontsize=S.NOTE)
    S.save(fig, os.path.join(OUT, "H_var_per100.png"))
    print("per 100 DS:", {m: round(100 * (nbt[m] + nied[m]) / nds[m], 1) for m in ORDER})


if __name__ == "__main__":
    separate()
    per100()
