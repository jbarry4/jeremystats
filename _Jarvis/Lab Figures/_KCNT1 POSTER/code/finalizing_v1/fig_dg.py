"""I_dg (poster Finalizing v1): the dentate gyrus, its gate and the probe, after the lab's older hippocampus drawing (the NBH'25
poster: a section with the probe down through CA1 and the dentate, and the layers beside it), as the user asked on the
JeremyDraft (2026-11-29): "DG shaped, show the circuitry more clearly, show where the probe goes in, and where the cells
are ... add both blades ... show where the probe is recording ... use the new modern cell bundles".

  left    the dorsal hippocampus as it is at the probe: Jarvis Seahorse's 10 um laminae (Allen CCFv3 2017, AP -1.90 mm, the
          section the m459 probe went down; section.py's smoothing), every layer in its own colour: CA1 green, CA3 slate, the
          dentate's granule layers pink, its hilus amber, its molecular layer in thirds (the outer third, where the lateral
          entorhinal input lands and the SST cells' axons spread, peach). The probe as a shank with its 64 contacts, and the
          granule cells' output (the mossy fibres) to CA3.
  right   the same layers along the probe, magnified (the grey lines), both blades: the lab's own cells (cells.py) in their
          layers, the entorhinal inputs into the outer (LEC) and middle (MEC) thirds of both blades, the hilar SST (HIPP) cell
          and its axon in both outer thirds, a PV basket cell at each granule layer, and the probe's contacts at their depths.
Depths at the probe from the atlas (ML 1.40 mm): CA1 oriens 1.39, pyramidale 1.53, radiatum 1.60, lacunosum-moleculare
1.87; upper blade outer / middle / inner molecular layer 2.00 / 2.08 / 2.15, granule layer 2.22; hilus 2.34; lower blade
granule layer 2.48, inner / middle / outer molecular layer 2.57 / 2.63 / 2.70, out at 2.76 mm."""
import json
import os
import sys

import numpy as np
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle
from scipy.ndimage import binary_fill_holes, gaussian_filter, gaussian_filter1d, label, zoom

import cells as Ce
import style as S

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.environ.get("FV1_ASSETS", os.path.normpath(os.path.join(HERE, "..", "..", "Finalizing_v1_assets")))
_Z = np.load(os.path.join(HERE, "data", "atlas_section.npz"))
LAB = _Z["labels"].copy()
UM, DV0, ML0 = int(_Z["um"]), int(_Z["origin_dv_um"]), int(_Z["origin_ml_um"])
PROBE_ML = 7100
LAB[LAB == 28] = 0                                     # the fimbria's tail below CA3 is left out (a clean silhouette)

GROUP = {"ca1_so": [10], "ca1_sp": [11], "ca1_sr": [12], "ca1_slm": [13], "ca3_f": [14, 16, 17, 18, 20, 21, 22],
         "ca3_sp": [15, 19], "oml1": [1], "mml1": [2], "iml1": [3], "gcl1": [4], "hil": [5], "gcl2": [6], "iml2": [7],
         "mml2": [8], "oml2": [9], "wm": [25, 26, 27], "sub": [23, 24]}
NAMES = list(GROUP)

# one colour per layer, the poster's: CA1 in its pyramidal cells' green, the granule layers in theirs, the hilus amber; the
# molecular layer in thirds, the outer third peach (LEC input, SST axons), the middle a little deeper pink than the inner
OML_C, MML_C, IML_C = "#F7D2BD", "#F6C9CE", "#FBE4E6"
COL = {"ca1_so": "#E3F0D3", "ca1_sp": S.PYR, "ca1_sr": "#D3E8BC", "ca1_slm": "#C2DFA3", "ca3_f": "#E4E8ED", "ca3_sp": "#8592A3",
       "oml1": OML_C, "mml1": MML_C, "iml1": IML_C, "gcl1": S.GC, "hil": S.REGION_FILL["Hilus"], "gcl2": S.GC, "iml2": IML_C,
       "mml2": MML_C, "oml2": OML_C, "wm": "#F1F3F5", "sub": "#E4E8ED"}
SIGMA, UP = 2.7, 5


def _fields(crop):
    """section.py's smooth fields, on this figure's own layer groups: > 0 exactly where a group leads (5x the atlas grid)."""
    ml0, ml1, dv0, dv1 = crop
    j0, j1, k0, k1 = (dv0 - DV0) // UM, (dv1 - DV0) // UM, (ml0 - ML0) // UM, (ml1 - ML0) // UM
    L = LAB[j0:j1, k0:k1]
    masks = {"out": L == 0}
    for n in NAMES:
        m = np.isin(L, GROUP[n])
        lab_, nlab = label(m)
        if nlab:
            sizes = np.bincount(lab_.ravel())[1:]
            m = np.isin(lab_, 1 + np.flatnonzero(sizes >= 40))
        holes = binary_fill_holes(m) & ~m
        hl, nh = label(holes)
        if nh:
            hs = np.bincount(hl.ravel())[1:]
            m = m | np.isin(hl, 1 + np.flatnonzero(hs < 12))
        masks[n] = m
    keys = list(masks)
    B = np.stack([zoom(gaussian_filter(masks[k].astype(float), SIGMA * (1.5 if k == "out" else 1.0)), UP, order=3) for k in keys])
    F = {}
    for i, k in enumerate(keys):
        F[k] = B[i] - np.delete(B, i, axis=0).max(0)
    ny, nx = B.shape[1:]
    X = (ml0 + (np.arange(nx) + 0.5) * UM / UP - PROBE_ML) / 1000.0
    Y = (dv0 + (np.arange(ny) + 0.5) * UM / UP) / 1000.0
    return F, X, Y


def _outline(ax, X, Y, field, color, lw, z, sigma_um=26.0):
    gen = ax.contour(X, Y, field, levels=[0], linewidths=0)
    segs = gen.allsegs[0]
    gen.remove()
    step = abs(X[1] - X[0]) * 1000.0
    for s in segs:
        if len(s) < 8:
            continue
        closed = np.allclose(s[0], s[-1])
        sm = np.column_stack([gaussian_filter1d(s[:, i], sigma_um / step, mode="wrap" if closed else "nearest") for i in (0, 1)])
        ax.plot(sm[:, 0], sm[:, 1], c=color, lw=lw, zorder=z, solid_joinstyle="round", solid_capstyle="round")


# ================================================================================================ the figure
W, H = 5.6, 5.45
fig = S.figure(W, H)
S.title(fig, 0.0, 0.0, "The dentate gyrus, its gate and the probe", size=S.LABEL)

# ------------------------------------------------------------------------------------------------ left: the section
CROP = (5700, 9000, 1330, 3230)                       # ML, DV (um)
SX, SY, SW = 0.0, 0.62, 3.3                           # where the section sits (in) and how wide
mm_w = (CROP[1] - CROP[0]) / 1000.0
SC = SW / mm_w                                        # inches per mm
SH = SC * (CROP[3] - CROP[2]) / 1000.0
sx = S.ax_at(fig, SX, SY, SW, SH)
F, X, Y = _fields(CROP)
sx.contourf(X, Y, -F["out"], levels=[0, 10], colors=["#F4F5F7"], antialiased=True, zorder=1)
for n in NAMES:
    cs = sx.contourf(X, Y, F[n], levels=[0, 10], colors=[COL[n]], antialiased=True, zorder=1.5)
    cs.set_edgecolor(COL[n]); cs.set_linewidth(0.3)
_outline(sx, X, Y, F["out"], "#8E99A6", 0.8, 2)
sx.set_xlim(X[0], X[-1]); sx.set_ylim(Y[-1], Y[0]); sx.set_aspect("equal"); sx.axis("off")

# the probe: a shank (about 70 um wide) from above the brain to its tip, its 64 contacts 20 um apart (1.41 to 2.67 mm)
TIP, C_LO = 2.80, 2.67
C_HI = C_LO - 63 * 0.02
hw = 0.036
TOPY = Y[0] - 0.28
body = [[-hw, TOPY], [hw, TOPY], [hw, TIP - 0.11], [0, TIP], [-hw, TIP - 0.11]]
sx.add_patch(Polygon(body, closed=True, fc="#D5DAE0", ec="#4A5260", lw=0.7, zorder=8, joinstyle="miter", clip_on=False))
for k in range(64):
    yy = C_LO - k * 0.02
    sx.plot([-hw * 0.55, hw * 0.55], [yy, yy], c="#2F353E", lw=0.35, zorder=8.5, solid_capstyle="butt")


def sec_in(x, y):
    """a section point (mm) in figure inches."""
    return SX + (x - X[0]) * SC, SY + (y - Y[0]) * SC


# ------------------------------------------------------------------------------------------------ right: the layers at the probe
import icons as I  # noqa: E402

LAYERS = [("SO", 1.39, 1.53), ("SP", 1.53, 1.60), ("SR", 1.60, 1.87), ("SLM", 1.87, 2.00), ("OML", 2.00, 2.08),
          ("MML", 2.08, 2.15), ("IML", 2.15, 2.22), ("GCL", 2.22, 2.34), ("Hilus", 2.34, 2.48), ("GCL", 2.48, 2.57),
          ("IML", 2.57, 2.63), ("MML", 2.63, 2.70), ("OML", 2.70, 2.76)]
LKEY = ["ca1_so", "ca1_sp", "ca1_sr", "ca1_slm", "oml1", "mml1", "iml1", "gcl1", "hil", "gcl2", "iml2", "mml2", "oml2"]
V0, V1 = 1.37, 2.79                                   # the column's depth range (mm)
CX0, CY0, CW, CH = 3.28, 0.5, 1.48, 4.9               # the column (in)
cx = I.icon_axes(fig, CX0, CY0, CW, CH, (V1, V0))
XW = cx.get_xlim()[1]                                 # its width in mm (x and y units equal on paper)
PPM = CH / (V1 - V0)                                  # inches per mm in the column


def tint(h, a):
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02X%02X%02X" % tuple(int(round(255 - (255 - v) * a)) for v in (r, g, b))


BAND = {k: (tint(COL[k], 0.42) if k in ("ca1_sp", "gcl1", "gcl2") else tint(COL[k], 0.75) if k == "hil" else COL[k]) for k in LKEY}
XS_L = 0.05                                           # the bands start here (after the probe), the cells sit right of the names
for (nm, a, b), k in zip(LAYERS, LKEY):
    cx.add_patch(Rectangle((XS_L, a), XW - XS_L, b - a, fc=BAND[k], ec="none", zorder=0.5))
    cx.text(XS_L + 0.012, (a + b) / 2, nm, ha="left", va="center", fontsize=S.SMALL, zorder=9,
            color=S.REGION["Hilus"] if nm == "Hilus" else S.SOFT, fontweight="bold" if nm == "Hilus" else "normal")
cx.plot([XS_L, XW], [2.0, 2.0], c="#8E99A6", lw=0.6, ls=(0, (3, 2)), zorder=1)          # the hippocampal fissure
# the probe at its true depths: the shank and its 64 contacts
pw = 0.03
cx.add_patch(Polygon([[0.004, V0 - 0.01], [0.004 + pw, V0 - 0.01], [0.004 + pw, V1 + 0.01], [0.004, V1 + 0.01]], closed=True,
                     fc="#D5DAE0", ec="#4A5260", lw=0.7, zorder=3, clip_on=False))
for k in range(64):
    yy = C_LO - k * 0.02
    cx.plot([0.004 + 0.2 * pw, 0.004 + 0.8 * pw], [yy, yy], c="#2F353E", lw=0.7, zorder=3.5, solid_capstyle="butt")

# the cells: CA1 pyramidal cells from their layer down to the fissure; both blades' granule cells the same size, each with a
# PV basket cell at its hilar border; the hilar SST cell between them, its axon in both outer thirds
XC = 0.215 + 0.5 * (XW - 0.215)                       # the cells' centre line (mm)
v_, c_, bb_, soma_, end_ = Ce._src("pyr")
Ce.group(cx, "pyr", XC, 1.555, 1.985, xscale=1.0, z=5)
k_ = Ce.blade_k(2.28, 2.015)
up = Ce.blade(cx, "gc_up", XC, 2.28, -1, k_)
dn = Ce.blade(cx, "gc_down", XC, 2.51, +1, k_)
hs = 0.012
Ce.sst(cx, Ce.frame((XC - 0.045, 2.41), (0, -hs), (hs, 0)), spine_lw=0.4, z=6.5)
Ce.pv_basket(cx, up, XC + 0.062, z=7)
Ce.pv_basket(cx, dn, XC + 0.062, z=7, mirror=True)
for b_ in (up, dn):
    oml_y = Ce.sst_axon(cx, XC - 0.045, 2.41, b_, (XC - up["half_w"] - 0.01, XC + up["half_w"] + 0.01), z=4.6, lw=0.8)
    for xt in np.linspace(XC - 0.75 * up["half_w"], XC + 0.75 * up["half_w"], 4):     # its terminals on the granule cells' dendrites
        y_a = oml_y - b_["s"] * 0.004                      # toward the granule layer, along the dendrites
        y_b = y_a - b_["s"] * 0.018
        cx.plot([xt, xt], [y_a, y_b], c=Ce.SST_C, lw=1.1, zorder=4.7)
        cx.plot([xt - 0.009, xt + 0.009], [y_b, y_b], c=Ce.SST_C, lw=2.0, solid_capstyle="butt", zorder=4.7)
cx.text(XW - 0.012, 1.405, "CA1", ha="right", va="top", fontsize=S.NOTE + 0.5, fontweight="bold", color=S.PYR, zorder=9)

# the entorhinal inputs, layer by layer, from the right: layer III to CA1's SLM, lateral (LEC II) to the outer and medial
# (MEC II) to the middle third of both blades' molecular layer
EC = S.INK
for lab_, y_, x_end in (("EC III", 1.935, XC - 0.02), ("LEC II", 2.04, XC - up["half_w"] - 0.005), ("MEC II", 2.115, XC - up["half_w"] - 0.005),
                        ("MEC II", 2.665, XC - up["half_w"] - 0.005), ("LEC II", 2.73, XC - up["half_w"] - 0.005)):
    col = "#5D6672" if "MEC" in lab_ else EC
    cx.add_patch(FancyArrowPatch((XW + 0.07, y_), (x_end, y_), arrowstyle="-|>", mutation_scale=8, lw=1.2, color=col, zorder=8,
                                 shrinkA=0, shrinkB=0, clip_on=False))
    cx.text(XW + 0.08, y_, lab_, ha="left", va="center", fontsize=S.SMALL, fontweight="bold", color=col, clip_on=False)

# ------------------------------------------------------------------------------------------------ the section's labels and paths
sx.text(-1.05, 1.62, "CA1", fontsize=S.NOTE + 0.5, color=S.PYR, fontweight="bold", ha="center", va="center", zorder=11)
sx.text(1.42, 3.17, "CA3", fontsize=S.NOTE + 0.5, color="#5B6778", fontweight="bold", ha="center", va="top", zorder=11, clip_on=False)
sx.text(-0.98, 2.92, "DG", fontsize=S.NOTE + 0.5, color=S.GC, fontweight="bold", ha="center", va="center", zorder=11)
sx.text(0.07, Y[0] - 0.22, "probe, 64 contacts", fontsize=S.SMALL, color=S.SOFT, ha="left", va="center", zorder=11, clip_on=False)
# the granule cells' output: mossy fibres through the hilus to CA3
from scipy.interpolate import CubicSpline  # noqa: E402
mf = np.array([(0.07, 2.38), (0.3, 2.44), (0.6, 2.49), (0.9, 2.55), (1.2, 2.6)])
tq = np.linspace(0, 1, len(mf)); tt_ = np.linspace(0, 1, 200)
MF = np.column_stack([CubicSpline(tq, mf[:, 0])(tt_), CubicSpline(tq, mf[:, 1])(tt_)])
sx.plot(MF[:-12, 0], MF[:-12, 1], c=S.GC, lw=1.3, ls=(0, (3, 2)), zorder=9)
sx.add_patch(FancyArrowPatch(tuple(MF[-13]), tuple(MF[-1]), arrowstyle="-|>", mutation_scale=9, lw=1.3, color=S.GC, zorder=9,
                             shrinkA=0, shrinkB=0))

# zoom: the probe's stretch in the section to the column
from matplotlib.lines import Line2D  # noqa: E402
for v in (V0, V1):
    a_ = sec_in(hw, v)
    b_ = (CX0, CY0 + (v - V0) * PPM)
    fig.add_artist(Line2D([a_[0] / W, b_[0] / W], [1 - a_[1] / H, 1 - b_[1] / H], color="#A7B0BC", lw=0.8, zorder=0))

# ------------------------------------------------------------------------------------------------ the key: who is who, and KCNT1
kx = S.ax_at(fig, 0.0, 2.95, 2.4, 2.45)
kx.set_xlim(0, 2.4); kx.set_ylim(2.45, 0); kx.set_aspect("equal"); kx.axis("off")
TX_ = 0.46
Ce.pv(kx, Ce.frame((0.2, 0.52), (0, -0.042), (0.042, 0)), z=6, slim=0.8)
kx.text(TX_, 0.08, "PV basket cell", fontsize=S.NOTE, fontweight="bold", color=S.PV, va="top")
kx.text(TX_, 0.3, "fires more in Het,\nless in Hom", fontsize=S.SMALL, color=S.PV, va="top", linespacing=1.05)
Ce.sst(kx, Ce.frame((0.2, 1.2), (0, -0.03), (0.03, 0)), spine_lw=0.35, z=6)
kx.text(TX_, 0.94, "SST (HIPP) cell", fontsize=S.NOTE, fontweight="bold", color=S.SST, va="top")
kx.text(TX_, 1.16, "fires less in\nHet and Hom", fontsize=S.SMALL, color=S.SST, va="top", linespacing=1.05)
kx.plot([0.04, 0.36], [1.86, 1.86], c=S.GC, lw=1.3, ls=(0, (3, 2)))
kx.text(TX_, 1.86, "mossy fibers to CA3", fontsize=S.SMALL, color=S.GC, va="center")
ly = 2.22
kx.add_patch(FancyArrowPatch((0.04, ly), (0.36, ly), arrowstyle="-|>", mutation_scale=8, lw=1.2, color=S.INK, shrinkA=0, shrinkB=0))
kx.text(TX_, ly, "excites", va="center", fontsize=S.SMALL, color=S.SOFT)
kx.plot([1.08, 1.36], [ly, ly], c=S.INK, lw=1.2)
kx.plot([1.36, 1.36], [ly - 0.05, ly + 0.05], c=S.INK, lw=2.2, solid_capstyle="butt")
kx.text(1.44, ly, "inhibits", va="center", fontsize=S.SMALL, color=S.SOFT)
S.save(fig, os.path.join(OUTDIR, "I_dg.png"))
print("I_dg: section %.2f in tall, column %.3f mm wide" % (SH, XW))
