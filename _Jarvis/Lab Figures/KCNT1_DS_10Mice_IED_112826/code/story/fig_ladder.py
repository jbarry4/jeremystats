"""Third story, poster panel: KCNT1 dentate events leave the WT envelope with gene dose. (a) Round 3 (PTEN's borders, the 87
hand-sorted IEDs out of the pool): the share of each mouse's events outside the WT DS envelope (Strict border, 10% grace).
(b) Variant B (a KCNT1 IED border from the hand-sorted IEDs the WT mice alone chose): each mouse's borderline (BT) and IED-class
share. (c) Variant B at every border size: WT < Het < Hom whichever hand-sorted IEDs draw the border. Poster style. Light.

  python fig_ladder.py <round 3 prelude.pkl> <sweep.json> <out stem> [variant B prelude.pkl]
"""
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

POSTER = r"C:\Users\info\Desktop\JeremyStats\_Jarvis\Lab Figures\_KCNT1 POSTER\code\v11"
sys.path.insert(0, POSTER)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import style as S  # noqa: E402
import perm  # noqa: E402

P3 = pickle.load(open(sys.argv[1], "rb"))
SW = json.load(open(sys.argv[2]))
stem = sys.argv[3]
PB = pickle.load(open(sys.argv[4], "rb")) if len(sys.argv) > 4 else None
LABS = ["m1619", "m526", "m1609", "m576", "m1606", "m530", "m1603", "m306", "m1604"]
GENO = {"m1619": "WT", "m526": "WT", "m1609": "Het", "m576": "Het", "m1606": "Het", "m530": "Het", "m1603": "Hom", "m306": "Hom",
        "m1604": "Hom"}
DOSE = np.array([{"WT": 0, "Het": 1, "Hom": 2}[GENO[l]] for l in LABS], float)
GORD = ("WT", "Het", "Hom")


def shares(D, wf, classes):
    rc = pd.DataFrame(D["rc"])
    q = rc[rc.wf == wf]
    return np.array([100.0 * q[(q.lab == l)].cls.isin(classes).mean() for l in LABS])


out3 = shares(P3, "strict", ["neither"])
if PB is not None:
    btB = shares(PB, "halo", ["both", "halo_amb", "pspike", "halo_pspike"])
    srcB = "variant B's own run"
else:
    row = next(r for r in SW["rows"] if r["k"] == SW["chosen_k"])
    btB = np.array([100.0 * (row["per_mouse"][l]["bt"] + row["per_mouse"][l]["ied"]) / row["per_mouse"][l]["n"] for l in LABS])
    srcB = "the border sweep"


def dots(ax, v, ylabel, step):
    for i, g in enumerate(GORD):
        ls = [j for j, l in enumerate(LABS) if GENO[l] == g]
        x = v[ls]
        o = np.argsort(x)
        xs = i + (np.linspace(-0.14, 0.14, len(x)) if len(x) > 1 else np.zeros(1))
        ax.scatter(xs, x[o], s=110, color=S.GENO[g], edgecolor="white", lw=1.2, zorder=4)
        ax.plot([i - 0.24, i + 0.24], [np.median(x)] * 2, color=S.INK, lw=2.2, zorder=3)
        ys, last = [], -1e9
        for x_ in x[o]:
            y_ = max(x_, last + step)
            ys.append(y_)
            last = y_
        for y_, j in zip(ys, [ls[k] for k in o]):
            ax.text(i + 0.29, y_, LABS[j][1:], fontsize=S.SMALL, color=S.SOFT, va="center")
    ax.set_xticks(range(3))
    ax.set_xticklabels(GORD)
    for tl, g in zip(ax.get_xticklabels(), GORD):
        tl.set_color(S.GENO[g])
        tl.set_fontweight("bold")
    ax.set_xlim(-0.5, 2.7)
    ax.set_ylabel(ylabel, fontsize=S.LABEL)
    r, p = perm.dose_rho(DOSE, v)
    ax.text(0.03, 0.97, "gene dose ρ %+.2f\nP %s (exact)" % (r, perm.pf(p)), transform=ax.transAxes, fontsize=S.SMALL, va="top")
    return r, p


W, H = 13.0, 4.75
fig = S.figure(W, H)
TOP, HH = 0.62, 3.25
ax = S.ax_at(fig, 1.0, TOP, 2.8, HH)
r3, p3 = dots(ax, out3, "Events outside the WT\nDS envelope (%)", 0.06 * max(out3) * 1.15)
ax.set_ylim(0, max(out3) * 1.15)
S.text_at(fig, 0.12, 0.05, "a", fontsize=S.TITLE + 3, fontweight="bold")
S.text_at(fig, 0.42, 0.09, "Outside the WT envelope", fontsize=S.TITLE, fontweight="bold")

bx = S.ax_at(fig, 5.25, TOP, 2.8, HH)
rB, pB = dots(bx, btB, "Borderline + IED-class\nevents (%)", 0.06 * max(btB) * 1.15)
bx.set_ylim(0, max(btB) * 1.15)
S.text_at(fig, 4.42, 0.05, "b", fontsize=S.TITLE + 3, fontweight="bold")
S.text_at(fig, 4.72, 0.09, "Your IEDs as the border", fontsize=S.TITLE, fontweight="bold")

cx = S.ax_at(fig, 9.45, TOP, 3.25, HH)
rows = sorted(SW["rows"], key=lambda r: -r["k"])
ks = [r["k"] for r in rows]
for g in GORD:
    cx.plot(ks, [100 * r["geno"][g]["bt_share"] for r in rows], "-o", color=S.GENO[g], lw=2.4, ms=5, label=g)
cx.axvline(SW["chosen_k"], color=S.SOFT, lw=1.0, ls=(0, (3, 3)))
cx.text(SW["chosen_k"] + 1, 30, "chosen by\nthe WT rule", fontsize=S.SMALL, color=S.SOFT, va="top")
cx.set_yscale("log")
cx.set_yticks([0.3, 1, 3, 10, 30])
cx.set_yticklabels(["0.3", "1", "3", "10", "30"])
cx.invert_xaxis()
cx.set_xlabel("Hand-sorted IEDs drawing the border\n(the most WT-distant kept)", fontsize=S.LABEL)
cx.set_ylabel("BT share (%)", fontsize=S.LABEL)
cx.legend(loc="lower left", fontsize=S.NOTE)
S.text_at(fig, 8.7, 0.05, "c", fontsize=S.TITLE + 3, fontweight="bold")
S.text_at(fig, 9.0, 0.09, "Whichever IEDs draw it", fontsize=S.TITLE, fontweight="bold")
fig.savefig(stem + ".png", dpi=300)
fig.savefig(stem + ".pdf")
print("saved", stem, "| outside %:", dict(zip(LABS, np.round(out3, 1))), "rho %.2f P %s" % (r3, perm.pf(p3)),
      "| B BT+IED % (" + srcB + "):", dict(zip(LABS, np.round(btB, 1))), "rho %.2f P %s" % (rB, perm.pf(pB)))
