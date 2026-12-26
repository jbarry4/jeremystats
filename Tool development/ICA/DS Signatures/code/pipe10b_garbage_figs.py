"""PIPE 10b. How "garbage" is decided, and what its thresholds do (12-14, after the user's comments).

  python pipe10b_garbage_figs.py   -> figs garbage_sinks.png, garbage_cells.png, data/garbage_sweep.json

Runs stage 4's own code (pipe1b_remove.py, up to where it writes) and then:
  - draws the DS1 / DS2 templates, a kept and a thrown-away DS, and the controls' own match scores with the 5% floor;
  - draws the cells' measure for the template controls' DS1s and DS2s with the 99% / 1% lines;
  - sweeps both thresholds: the sinks' floor at the 1st-30th percentile, the cells' at 0.5-5%, and reports per mouse how
    many DSs go, how many DS1s stay, and the separation.
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sigcommon as C  # noqa: E402
from sinkpanel import index_of  # noqa: E402

FIG = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "deckbuild", "figs")
src = open(os.path.join(HERE, "pipe1b_remove.py"), encoding="utf-8").read().split("save, js = {}, dict(")[0]
G = {"__file__": os.path.join(HERE, "pipe1b_remove.py"), "__name__": "p1b"}
exec(compile(src, "pipe1b_remove.py", "exec"), G)
PR, TY, TPL, own, zs, cos, LABS, REF, OUTW = (G[k] for k in ("PR", "TY", "TPL", "own", "zs", "cos", "LABS", "REF", "OUTW"))
FLOOR, ZHI1, ZLO2 = G["FLOOR"], G["ZHI1"], G["ZLO2"]
BLUE, ORANGE, GREY, INK, PURPLE = "#1F6FEB", "#E07B00", "#9AA3A0", "#12241B", "#7B3294"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})
D = os.path.join(os.path.dirname(HERE), "data")


def save(fig, name):
    fig.savefig(os.path.join(FIG, name), dpi=200, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)


def at0(lab):
    r = C.R[lab]
    tm = np.asarray(r.t_ms, float)
    X = np.moveaxis(C.dsdata.fill_bad(np.moveaxis(np.asarray(r.csd, float), 1, -1), list(r.bad_rows)), -1, 1)
    return X[:, :, np.abs(tm) <= 3.0].mean(axis=2)


AT0 = {lab: at0(lab) for lab in LABS}


def sep(lab, t):
    t = np.where(t == 0, 3, t)
    return index_of(AT0[lab], t, C.dentate_rows(C.R[lab]))


def final_types(lab, floor, zhi, zlo):
    P, z = PR[lab]
    c1, c2 = cos(P, TPL[lab][1]), cos(P, TPL[lab][2])
    t3 = TY[lab]
    far_s = ((t3 == 1) & (c1 < floor[1])) | ((t3 == 2) & (c2 < floor[2]))
    far_c = ((t3 == 1) & (z > zhi)) | ((t3 == 2) & (z < zlo))
    dsx = (t3 != 3) & (far_s | far_c)
    return np.where((t3 == 3) | dsx, 0, t3), far_s, far_c, c1, c2


# ---------------------------------------------------------------- the sinks
n = OUTW.size
T_all = G["templates"](REF)
fig, axs = plt.subplots(1, 4, figsize=(15, 5.0), gridspec_kw=dict(width_ratios=[1, 1, 1.25, 1.25], wspace=0.38))


KEEP = OUTW >= 0


def blade_plot(ax, v, **kw):
    ax.plot(v[:n][::-1][KEEP], -OUTW[KEEP], **kw)          # upper blade: outward = up
    kw.pop("label", None)
    ax.plot(v[n:][KEEP], OUTW[KEEP], **kw)                 # lower blade: outward = down


for ax, (k, col, nm) in zip(axs[:2], ((1, BLUE, "DS1"), (2, ORANGE, "DS2"))):
    blade_plot(ax, T_all[k], color=col, lw=2.6, label="%s template" % nm)
    ax.axhline(0, color="#BBB", lw=0.8, ls=(0, (2, 2)))
    ax.axvline(0, color="#CCC", lw=0.6)
    ax.set_ylim(OUTW[-1], -OUTW[-1])
    ax.set_xticks([])
    ax.set_title("%s template\n(m26, m61, m60)" % nm, loc="left", fontsize=10, fontweight="bold")
    ax.set_ylabel("µm outward from each blade's granule layer\n(upper blade up, lower blade down; hilus left out)")
    ax.set_xlabel("shape (each DS scaled to size 1), sink left")
lab = "m59"
P, z = PR[lab]
ft, far_s, far_c, c1, c2 = final_types(lab, FLOOR, ZHI1, ZLO2)
t3 = TY[lab]
kept = np.where((t3 == 2) & (ft == 2))[0]
gone = np.where((t3 == 2) & far_s)[0]
ek, eg = kept[np.argmax(c2[kept])], gone[np.argmin(c2[gone])]
ax = axs[2]
nrm = lambda v: v / np.linalg.norm(np.nan_to_num(v))
blade_plot(ax, T_all[2], color=ORANGE, lw=2.6, alpha=0.5, label="DS2 template")
blade_plot(ax, nrm(P[ek]), color=INK, lw=1.8, label="m59 DS2 kept (match %.2f)" % c2[ek])
blade_plot(ax, nrm(P[eg]), color=PURPLE, lw=1.8, label="m59 DS2 thrown away (match %.2f)" % c2[eg])
ax.axhline(0, color="#BBB", lw=0.8, ls=(0, (2, 2))); ax.axvline(0, color="#CCC", lw=0.6)
ax.set_ylim(OUTW[-1], -OUTW[-1]); ax.set_xticks([])
ax.legend(frameon=False, fontsize=7.5, loc="upper left", bbox_to_anchor=(0, -0.04))
ax.set_title("One kept, one thrown away\n(m59)", loc="left", fontsize=10, fontweight="bold")
ax = axs[3]
bins = np.linspace(-0.6, 1.0, 41)
for k, col, nm in ((1, BLUE, "DS1s"), (2, ORANGE, "DS2s")):
    v = np.concatenate(own[k])
    ax.hist(v, bins=bins, histtype="stepfilled", color=col, alpha=0.3, density=True,
            label="the template controls' own %s" % nm)
    ax.axvline(FLOOR[k], color=col, ls="--", lw=1.6)
    ax.text(FLOOR[k], ax.get_ylim()[1] if False else 0, "", fontsize=1)
oth = np.concatenate([cos(PR[l][0][TY[l] == 2], TPL[l][2]) for l in LABS if l not in REF])
ax.hist(oth, bins=bins, histtype="step", color=INK, lw=1.2, density=True, label="every other control's DS2s")
yl = ax.get_ylim()
for k, col in ((1, BLUE), (2, ORANGE)):
    ax.text(FLOOR[k] - 0.02, yl[1] * (0.55 if k == 1 else 0.45), "%s floor %.2f" % ("DS1" if k == 1 else "DS2", FLOOR[k]),
            color=col, ha="right", fontsize=8.5, fontweight="bold")
ax.set_xlabel("match to its own type's template\n(cosine: 1 = the same shape)")
ax.set_ylabel("share of DSs (density)")
ax.legend(frameon=False, fontsize=7.5, loc="upper left")
ax.set_title("The floor: worse than 95% of the\ntemplate controls' own DSs", loc="left", fontsize=10, fontweight="bold")
save(fig, "garbage_sinks.png")

# ---------------------------------------------------------------- the cells
fig, (ax, bx) = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw=dict(width_ratios=[1.4, 1], wspace=0.3))
bins = np.linspace(-8, 5, 53)
z1, z2 = np.concatenate(zs[1]), np.concatenate(zs[2])
ax.hist(z2, bins=bins, color=ORANGE, alpha=0.4, density=True, label="template controls' DS2s (%d)" % z2.size)
ax.hist(z1, bins=bins, color=BLUE, alpha=0.5, density=True, label="template controls' DS1s (%d)" % z1.size)
ax.axvline(ZHI1, color=BLUE, ls="--", lw=1.6)
ax.axvline(ZLO2, color=ORANGE, ls="--", lw=1.6)
yl = ax.get_ylim()
ax.axvspan(ZHI1, bins[-1], color=BLUE, alpha=0.06)
ax.axvspan(bins[0], ZLO2, color=ORANGE, alpha=0.06)
ax.text(ZHI1 + 0.1, yl[1] * 0.9, "a DS1 this busy:\ngarbage (busier than\n99% of their DS1s)", color=BLUE, fontsize=8)
ax.text(ZLO2 - 0.1, yl[1] * 0.9, "a DS2 this quiet:\ngarbage (quieter than\n99% of their DS2s)", color=ORANGE, fontsize=8, ha="right")
ax.set_xlabel("cells' firing beyond what the DS's size predicts (z; negative = quiet)")
ax.set_ylabel("share of DSs (density)")
ax.legend(frameon=False, fontsize=8, loc="upper left", bbox_to_anchor=(0.18, 0.72))
ax.set_title("Cells: one-sided, only toward the other type", loc="left", fontsize=10, fontweight="bold")
cnt = {}
for l in LABS:
    ft, fs_, fc_, _, _ = final_types(l, FLOOR, ZHI1, ZLO2)
    cnt[l] = (int((fs_ & ~fc_ & (TY[l] != 3)).sum()), int((fc_ & ~fs_ & (TY[l] != 3)).sum()), int((fs_ & fc_ & (TY[l] != 3)).sum()))
y = np.arange(len(LABS))[::-1]
a_ = np.array([cnt[l][0] for l in LABS]); b_ = np.array([cnt[l][1] for l in LABS]); c_ = np.array([cnt[l][2] for l in LABS])
bx.barh(y, a_, color=PURPLE, alpha=0.85, label="sinks only")
bx.barh(y, c_, left=a_, color="#B07CC6", label="both")
bx.barh(y, b_, left=a_ + c_, color="#555", label="cells only")
for yy, l, tot in zip(y, LABS, a_ + b_ + c_):
    bx.text(tot + 1, yy, str(tot), va="center", fontsize=8.5)
bx.set_yticks(y); bx.set_yticklabels(LABS)
bx.set_xlabel("DSs thrown away as garbage")
bx.legend(frameon=False, fontsize=8, loc="lower right")
bx.set_title("Why each garbage DS went", loc="left", fontsize=10, fontweight="bold")
save(fig, "garbage_cells.png")

# ---------------------------------------------------------------- the sweep
own1, own2 = np.concatenate(own[1]), np.concatenate(own[2])
sweep = {"sinks": {}, "cells": {}}
for pc in (1, 2.5, 5, 10, 20, 30):
    fl = {1: float(np.percentile(own1, pc)), 2: float(np.percentile(own2, pc))}
    row = {}
    for l in LABS:
        ft = final_types(l, fl, ZHI1, ZLO2)[0]
        row[l] = dict(removed=int((ft == 0).sum()), ds1=int((ft == 1).sum()), ds2=int((ft == 2).sum()), sep=sep(l, ft))
    sweep["sinks"][str(pc)] = dict(floor=fl, mice=row)
for pc in (0.5, 1, 2.5, 5):
    zh, zl = float(np.percentile(z1, 100 - pc)), float(np.percentile(z2, pc))
    row = {}
    for l in LABS:
        ft = final_types(l, FLOOR, zh, zl)[0]
        row[l] = dict(removed=int((ft == 0).sum()), ds1=int((ft == 1).sum()), ds2=int((ft == 2).sum()), sep=sep(l, ft))
    sweep["cells"][str(pc)] = dict(zhi=zh, zlo=zl, mice=row)
sweep["examples"] = dict(kept=dict(event=int(ek), match=float(c2[ek])), gone=dict(event=int(eg), match=float(c2[eg])))
sweep["counts"] = cnt
json.dump(sweep, open(os.path.join(D, "garbage_sweep.json"), "w"), indent=1, default=float)
for kind in ("sinks", "cells"):
    for pc, o in sweep[kind].items():
        print(kind, pc, " ".join("%s:%d/%d/%s" % (l, v["removed"], v["ds1"], "-" if v["sep"] is None else "%.2f" % v["sep"])
                                for l, v in o["mice"].items()))
