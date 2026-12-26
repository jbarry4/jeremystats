"""Figures for the deck that explains panel c of DS2_Blade_by_Blade_121626 (the upper-blade share), 12-16.

  python bp2_share_deck_figs.py   -> Menus, etc/DS2_Blade_by_Blade_121626/deck_figs/*.png
"""
import os

import matplotlib.pyplot as plt
import numpy as np

import bp1_ds2_blades as M
import bat_stats as S
from bm_common import F, CTL, PTEN, LABS, UG
import bm_common as B

OUT = os.path.join(M.OUT, "deck_figs")
os.makedirs(OUT, exist_ok=True)
plt.rcParams.update({"font.family": "Arial", "font.size": 16, "xtick.labelsize": 15, "ytick.labelsize": 15, "axes.titlesize": 16, "axes.spines.top": False, "axes.spines.right": False})
IEDP = [l for l in PTEN if F.subgroup(l) == "IED+"]
IEDN = [l for l in PTEN if F.subgroup(l) == "IED-"]


def P(d, c):
    r = {x["contrast"]: x for x in S.contrasts(d)}
    return r[c]["p"]


def dots(ax, v, groups, names=(), ref=None, ylabel="", mean=True):
    rng = np.random.RandomState(2)
    for k, (lab, mice) in enumerate(groups):
        xs = k + (rng.rand(len(mice)) - 0.5) * 0.3
        for x, l in zip(xs, mice):
            ax.scatter(x, v[l], s=90 if l != "m7" else 100, color=F.color_of(l), marker=F.marker_of(l), edgecolor="white",
                       lw=0.8, zorder=3)
            if l in names:
                ax.text(x + 0.12, v[l], l, fontsize=15, va="center", color=F.INK)
        if mean:
            ax.plot([k - 0.3, k + 0.3], [np.mean([v[l] for l in mice])] * 2, color=F.INK, lw=2.2, zorder=4)
    if ref is not None:
        ax.axhline(ref, color=F.FAINT, ls=":", lw=1.2, zorder=0)
    ax.set_xticks(range(len(groups)))
    ax.set_xticklabels([g[0] for g in groups])
    ax.set_xlim(-0.6, len(groups) - 0.4)
    ax.set_ylabel(ylabel)
    ax.tick_params(axis="x", length=0)


def save(fig, name):
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, name + ".png"), dpi=200)
    plt.close(fig)
    print(name)


G3 = [("Control", CTL), ("PTEN IED−", IEDN), ("PTEN IED+", IEDP)]

# 1. one DS2 has two sinks: a control's average DS2 profile, the two sinks marked
fig, ax = plt.subplots(figsize=(4.2, 5.2))
p = B.uprofile("m26", (2,), scale=False) / M.REF2
ax.plot(p, UG, color=F.C_CTL, lw=2.5)
ax.axvline(0, color=F.FAINT, lw=0.8)
i0, i1 = np.nanargmin(np.abs(UG - 0)), np.nanargmin(np.abs(UG - 1))
for i, w, c in ((i0, "upper-blade sink", "#2f6db5"), (i1, "lower-blade sink", "#c2571a")):
    ax.annotate(w, (p[i], UG[i]), xytext=(p[i] - 0.2, UG[i] - 0.25), fontsize=15, color=c, weight="bold", ha="right",
                arrowprops=dict(arrowstyle="->", color=c))
    ax.scatter(p[i], UG[i], s=70, color=c, zorder=4)
ax.set_ylim(1.6, -0.6)
ax.set_xlim(-2.4, 1.4)
ax.set_yticks([0, 1])
ax.set_yticklabels(["upper\nblade", "lower\nblade"])
ax.set_xlabel("current at the DS2 peak\n(sink to the left)")
ax.set_title("One control mouse's average DS2", fontsize=15)
save(fig, "01_two_sinks")

# 2. raw upper-blade sink: the controls alone spread ~4x
fig, ax = plt.subplots(figsize=(5.6, 4.4))
dots(ax, M.UP, [("Control", CTL)], names=CTL, ylabel="upper-blade DS2 sink\n(1 = control average deepest)", mean=False)
ax.set_xlim(-0.8, 1.2)
ax.set_ylim(0, 2)
lo, hi = min(M.UP[l] for l in CTL), max(M.UP[l] for l in CTL)
ax.annotate("", (0.55, lo), (0.55, hi), arrowprops=dict(arrowstyle="<->", color=F.C_POS, lw=1.8))
ax.text(0.62, (lo + hi) / 2, "%.1f× apart,\nall healthy" % (hi / lo), color=F.C_POS, fontsize=16, va="center", weight="bold")
save(fig, "02_controls_spread")

# 3. averages cancel: lower blade, IED+ has m13 up and m3 down
fig, ax = plt.subplots(figsize=(6.2, 4.4))
cm = np.mean([M.LO[l] for l in CTL])
dots(ax, M.LO, G3, names=("m13", "m3"), ref=cm, ylabel="lower-blade DS2 sink\n(common scale)")
ax.set_title("Lower blade: IED+ average %.2f vs control %.2f (P %.2f)" % (np.mean([M.LO[l] for l in IEDP]), cm,
                                                                         P(M.LO, "IEDpos_vs_CTL")), fontsize=15)
save(fig, "03_average_cancels")

# 4. distance either way on the raw sink: the controls are far too
fig, ax = plt.subplots(figsize=(6.2, 4.4))
dots(ax, M.DUP, [("Control", CTL), ("PTEN", PTEN)], names=("m2", "m22", "m3"),
     ylabel="upper-blade sink: distance\nfrom the control average")
ax.set_title("Distance either way: controls look as far as PTEN (P %.2f)" % P(M.DUP, "PTEN_vs_CTL"), fontsize=15)
save(fig, "04_distance_raw")

# 5. the same probe sees both blades: upper vs lower per DS2-average, controls on a line through 0
fig, ax = plt.subplots(figsize=(5.4, 5.0))
for l in LABS:
    ax.scatter(M.LO[l], M.UP[l], s=90, color=F.color_of(l), marker=F.marker_of(l), edgecolor="white", zorder=3)
    if l in CTL + ["m13", "m3", "m33"]:
        ax.text(M.LO[l] + 0.04, M.UP[l], l, fontsize=14, va="center", color=F.INK if l in CTL else F.color_of(l))
xx = np.linspace(0, 2.5, 10)
ax.plot(xx, xx, color=F.FAINT, ls="--", lw=1.2)
ax.text(2.0, 2.08, "even:\nupper = lower", color=F.SOFT, fontsize=14)
ax.set_xlim(0, 2.6)
ax.set_ylim(0, 2.0)
ax.set_xlabel("lower-blade sink")
ax.set_ylabel("upper-blade sink")
ax.set_title("Big controls are big on both blades", fontsize=15)
save(fig, "05_both_blades_move_together")

# 6. the share: controls tighten
fig, axs = plt.subplots(1, 2, figsize=(8.4, 4.2))
cu = [M.UP[l] for l in CTL]
cs = [M.SH[l] for l in CTL]
for ax, v, lab, t in ((axs[0], M.UP, "upper-blade sink", "Raw upper sink"), (axs[1], M.SH, "upper share\nupper / (upper + lower)", "Upper share")):
    c = [v[l] for l in CTL]
    dots(ax, v, [("Control", CTL)], mean=False, ylabel=lab)
    ax.set_xlim(-0.8, 0.8)
    ax.set_title("%s: controls %.2f to %.2f\n(spread %.0f%% of their average)" % (t, min(c), max(c), 100 * np.std(c) / np.mean(c)),
                 fontsize=15)
axs[0].set_ylim(0, 2)
axs[1].set_ylim(0, 1)
axs[1].axhline(0.5, color=F.SOFT, ls="--", lw=1)
save(fig, "06_share_tightens")

# 7. c left: average share
fig, ax = plt.subplots(figsize=(6.2, 4.6))
cm = np.mean(cs)
dots(ax, M.SH, G3, names=("m13", "m3", "m33"), ref=0.5, ylabel="upper share")
ax.set_ylim(0, 0.85)
ax.set_title("Average share: IED+ vs control P %.3f" % P(M.SH, "IEDpos_vs_CTL"), fontsize=15)
save(fig, "07_c_left")

# 8. c right: distance either way on the share
fig, ax = plt.subplots(figsize=(6.2, 4.6))
dots(ax, M.DSH, G3, names=("m13", "m3", "m33"), ylabel="share: distance from\nthe control average")
ax.set_title("Distance either way: IED+ P %.3f, PTEN P %.3f" % (P(M.DSH, "IEDpos_vs_CTL"), P(M.DSH, "PTEN_vs_CTL")),
             fontsize=15)
save(fig, "08_c_right")

import json  # noqa: E402
json.dump(dict(
    ctl_up=[min(cu), max(cu)], ctl_sh=[min(cs), max(cs)], ctl_sh_mean=float(cm),
    up_cv=float(np.std(cu) / np.mean(cu)), sh_cv=float(np.std(cs) / np.mean(cs)),
    sh={l: M.SH[l] for l in LABS},
    p=dict(lo_iedpos=P(M.LO, "IEDpos_vs_CTL"), dup_pten=P(M.DUP, "PTEN_vs_CTL"), sh_iedpos=P(M.SH, "IEDpos_vs_CTL"),
           sh_high=P(M.SH, "highKO_vs_CTL"), sh_pten=P(M.SH, "PTEN_vs_CTL"), dsh_iedpos=P(M.DSH, "IEDpos_vs_CTL"),
           dsh_pten=P(M.DSH, "PTEN_vs_CTL"), dsh_high=P(M.DSH, "highKO_vs_CTL"), sh_dose=P(M.SH, "KO_dose_all"))),
    open(os.path.join(OUT, "numbers.json"), "w"), indent=1)
