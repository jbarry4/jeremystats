"""THE STORY, poster panel: in KCNT1 mice the dentate spike's sink reaches into the outer molecular layer, the layer the hilar
SST (HIPP) cells' axons cover. Poster style (v11 style.py and cells.py). Mouse-level and spike-level statistics, with brackets.
Light: reads ev_spill.py's file (every event, made on the VACC).

  python fig_oml.py <spill.npz> <set: v6> <out stem>      -> <stem>.png (300 dpi) and <stem>.pdf
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import storyplot as SP  # noqa: E402
from storyplot import S, ES  # noqa: E402
import cells as Ce  # noqa: E402
import icons as I  # noqa: E402
import spill_stats as SS  # noqa: E402

path, es, stem = sys.argv[1], sys.argv[2], sys.argv[3]
T, V = SS.table(path, es)
LABS = [l for l in SS.ORDER if l in T]
G = SS.GENO
GORD = SP.GORD
OML_LO, OML_HI = 1.3, 2.25
AMBER = S.REGION_FILL["Hilus"]

W, H = 10.9, 9.75
fig = S.figure(W, H)
TOP, HH = 0.62, 3.5
# ---------------------------------------------------------------- a: the cells and the mean profile on one depth axis (v up)
YLO, YHI = -0.62, 2.25
ia = I.icon_axes(fig, 1.1, TOP, 0.95, HH, (YLO, YHI))
wd = ia.get_xlim()[1]
xi = 0.5 * wd
k_ = Ce.blade_k(0.0, 2.2)
up = Ce.blade(ia, "gc_up", xi, -0.1, +1, k_, alpha=0.95, xscale=0.42, clip=True)
hs = wd * 0.85 / 13.4
s0 = (xi - 0.06 * wd, -0.5)
Ce.sst(ia, Ce.frame(s0, (0, hs * 0.95), (hs, 0)), spine_lw=0.45, z=6.5)
Ce.sst_axon(ia, s0[0], s0[1], up, (xi - 0.48 * wd, xi + 0.48 * wd), lw=0.8, seed=3)
ia.axhspan(OML_LO, OML_HI, color=AMBER, alpha=0.38, zorder=0, lw=0)
ia.set_ylim(YLO, YHI)
ax = S.ax_at(fig, 2.18, TOP, 2.4, HH)
ax.axhspan(OML_LO, OML_HI, color=AMBER, alpha=0.38, zorder=0, lw=0)
ax.axvline(0, color=S.FAINT, lw=1.0)
for g in GORD:
    P = np.array([T[l]["mean_profile"] for l in LABS if G[l] == g])
    m = np.nanmean(P, axis=0)
    if len(P) > 1:
        se = np.nanstd(P, axis=0) / np.sqrt(len(P))
        ax.fill_betweenx(V, m - se, m + se, color=S.GENO[g], alpha=0.15, lw=0, zorder=2)
    ax.plot(m, V, color=S.GENO[g], lw=2.6, label="%s (%d)" % (g, len(P)), zorder=3 + GORD.index(g))
ax.set_ylim(YLO, YHI)
ax.set_xlim(-1.15, 0.95)
ax.set_yticks([])
ax.spines["left"].set_visible(False)
ax.set_xticks([-1, -0.5, 0, 0.5])
ax.set_xticklabels(["−1", "−0.5", "0", "0.5"])
ax.set_xlabel("CSD at the DS peak (main sink = −1)", fontsize=S.LABEL)


def y_in(v):
    return TOP + HH * (YHI - v) / (YHI - YLO)


for v_, txt_, col_ in ((1.78, "outer\nmolecular\nlayer", S.SST), (1.0, "middle\nlayer\n(main sink)", S.SOFT), (0.0, "granule\nlayer", S.GC),
                       (-0.5, "hilus", S.REGION["Hilus"])):
    S.text_at(fig, 1.02, y_in(v_), txt_, fontsize=S.NOTE, color=col_, ha="right", va="center",
              fontweight="bold" if col_ == S.SST else "normal")
S.text_at(fig, 2.2, TOP - 0.04, "sink", color="#2171B5", fontsize=S.NOTE, fontweight="bold", va="bottom")
S.text_at(fig, 4.56, TOP - 0.04, "source", color="#CB181D", fontsize=S.NOTE, fontweight="bold", va="bottom", ha="right")
ax.legend(loc="lower left", fontsize=S.NOTE, handlelength=1.1, bbox_to_anchor=(0.0, 0.0), borderaxespad=0.15, title="mice",
          title_fontsize=S.SMALL)
S.text_at(fig, 0.12, 0.05, "a", fontsize=S.TITLE + 3, fontweight="bold")
S.text_at(fig, 0.42, 0.09, "The mean DS, layer by layer", fontsize=S.TITLE, fontweight="bold")
S.text_at(fig, 0.12, TOP + HH + 0.1, "hilar SST (HIPP) cell: its axon\ncovers the outer layer", fontsize=S.SMALL, color=S.SST)

# ---------------------------------------------------------------- b: mouse by mouse, the share of DS whose sink still runs at v 1.4
bx = S.ax_at(fig, 6.35, TOP, 3.0, HH - 0.3)
tb = SP.mouse_dots(bx, {l: T[l]["share_sink_at_1.4"] for l in LABS}, "DS whose sink reaches\nthe outer layer (%)",
                   fmt=lambda v: 100 * v, label_step=4.0)
S.text_at(fig, 5.55, 0.05, "b", fontsize=S.TITLE + 3, fontweight="bold")
S.text_at(fig, 5.85, 0.09, "Mouse by mouse", fontsize=S.TITLE, fontweight="bold")

# ---------------------------------------------------------------- c: every event: where its sink ends (cumulative)
TOP2, HH2 = 5.3, 3.05
cx = S.ax_at(fig, 1.0, TOP2, 3.6, HH2)
cx.axvspan(OML_LO, 2.2, color=AMBER, alpha=0.38, zorder=0, lw=0)
for g in GORD:
    r = np.concatenate([T[l]["reach_all"] for l in LABS if G[l] == g])
    r = np.sort(r[np.isfinite(r)])
    cx.plot(r, np.arange(1, r.size + 1) / r.size * 100, color=S.GENO[g], lw=2.6, label="%s (%s DS)" % (g, "{:,}".format(r.size)))
cx.set_xlim(1.0, 2.0)
cx.set_ylim(0, 100)
cx.set_yticks([0, 25, 50, 75, 100])
cx.set_xlabel("Where each DS's sink ends\n(main sink = 1, granule layer = 0)", fontsize=S.LABEL)
cx.set_ylabel("DS (cumulative %)", fontsize=S.LABEL)
cx.legend(loc="lower right", fontsize=S.NOTE, handlelength=1.1)
cx.text(1.33, 97, "outer layer", fontsize=S.NOTE, color=S.SST, va="top", fontweight="bold")
S.text_at(fig, 0.12, TOP2 - 0.55, "c", fontsize=S.TITLE + 3, fontweight="bold")
S.text_at(fig, 0.42, TOP2 - 0.51, "Every dentate spike", fontsize=S.TITLE, fontweight="bold")

# ---------------------------------------------------------------- d: every event, by genotype, with the spike-level tests
dx = S.ax_at(fig, 6.35, TOP2, 3.0, HH2)
pooled, mixed = SP.event_violins(dx, {l: T[l]["reach_all"] for l in LABS}, "Where the sink ends\n(each DS)", clip=(1.0, 2.0))
dx.axhspan(OML_LO, 2.0, color=AMBER, alpha=0.3, zorder=0, lw=0)
S.text_at(fig, 5.55, TOP2 - 0.55, "d", fontsize=S.TITLE + 3, fontweight="bold")
S.text_at(fig, 5.85, TOP2 - 0.51, "Spike-level tests", fontsize=S.TITLE, fontweight="bold")
os.makedirs(os.path.dirname(stem) or ".", exist_ok=True)
fig.savefig(stem + ".png", dpi=300)
fig.savefig(stem + ".pdf")
print("saved", stem)
print("mouse:", {k: (round(v["p"], 4) if isinstance(v, dict) and "p" in v else v) for k, v in tb.items() if k in ("WT_Het", "WT_Hom", "Het_Hom", "dose")})
print("events pooled:", {k: ES.pf(v) for k, v in pooled.items()}, "| mixed:", {k: (ES.pf(v) if isinstance(v, float) else v) for k, v in mixed.items()})
