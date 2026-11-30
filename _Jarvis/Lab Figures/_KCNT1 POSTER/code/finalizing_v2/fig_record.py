"""Figure 2A-C (poster Finalizing v2): the recording, as one chain from the mouse to the traces. The user (2026-11-29): the
head-fixed mouse (methods) and the anatomy-and-probe drawing (introduction) "feel like they can be consolidated ... the probe
and voltage traces into DS and IED feel like methods".
  A  the head-fixed mouse on the treadmill, the micromanipulator holding the probe and the optical fiber (v7's drawing, as it
     was, without its separate probe close-up)
  B  where the probe goes: the dorsal hippocampus at the m459 probe (Jarvis Seahorse, Allen CCFv3, AP -1.90 mm; section.py's
     smoothing), every layer in its own color, the probe as a shank with its 64 contacts
  C  what the contacts record: the layers along the probe (CA1, both dentate blades), the lab's cells beside them, and a
     control recording's 64 traces in their layers' colors (the NBH'25 poster's, read from its PDF; fig_m_laminar.py)
Zoom lines tie A to B (the head window to the section) and B to C (the contacts to the layers).
  python fig_record.py  ->  Finalizing_v2_assets/M_record.png"""
import os

import fitz
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Circle, FancyBboxPatch, Polygon
from scipy.ndimage import binary_fill_holes, gaussian_filter, gaussian_filter1d, label, zoom

import cells as Ce
import icons as I
import style as S

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.environ.get("FV2_ASSETS", os.path.normpath(os.path.join(HERE, "..", "..", "Finalizing_v2_assets")))
RES = r"C:\Users\info\Desktop\JeremyStats\_Jarvis\Lab Figures\_KCNT1 POSTER\Poster Resources"
LIGHT = "#2F86D6"
W, H = 13.8, 5.2
fig = S.figure(W, H)


def fig_line(p, q, **kw):
    fig.add_artist(Line2D([p[0] / W, q[0] / W], [1 - p[1] / H, 1 - q[1] / H], **kw))


def letter(x, y, k):
    S.text_at(fig, x, y, k, fontsize=S.TITLE + 4, fontweight="bold")


# ====================================================================================== A: the head-fixed mouse
NBH = fitz.open(os.path.join(RES, "FinalNBH'25 1.pdf"))


def pix_rgba(doc, xref):
    p = fitz.Pixmap(doc, xref)
    smask = doc.xref_get_key(xref, "SMask")
    if p.colorspace is None or p.colorspace.n != 3:
        p = fitz.Pixmap(fitz.csRGB, p)
    rgb = np.frombuffer(p.samples, np.uint8).reshape(p.height, p.width, p.n)[:, :, :3]
    if smask[0] == "xref":
        m = fitz.Pixmap(doc, int(smask[1].split()[0]))
        a = np.frombuffer(m.samples, np.uint8).reshape(m.height, m.width)
        return np.dstack([rgb, a])
    return np.dstack([rgb, np.full(rgb.shape[:2], 255, np.uint8)])


mouse = pix_rgba(NBH, 1042)
# v7's drawing in its own units (inches of its 5.0 x 4.65 figure), shown here a little smaller
FH0 = 4.65
MW = 3.55
MH = MW * mouse.shape[0] / mouse.shape[1]
MX, MY = 0.0, FH0 - MH - 0.05
U0, U1, V0, V1 = -0.12, 3.6, 0.52, 4.62                  # the part of v7's figure kept (units)
AW = 3.55
AH = AW * (V1 - V0) / (U1 - U0)
AX, AY = 0.0, H - AH - 0.0
ov = S.ax_at(fig, AX, AY, AW, AH)
ov.set_xlim(U0, U1); ov.set_ylim(V1, V0); ov.axis("off"); ov.set_aspect("equal")
ov.imshow(mouse, extent=[MX, MX + MW, MY + MH, MY], interpolation="bilinear", zorder=1)
win = (MX + 0.428 * MW, MY + 0.262 * MH)                  # the head window (units)
DK, MD, LT, HI = "#2F353E", "#4A5361", "#6B7685", "#8D97A5"


def rb(x, y, w, h, fc, r=0.035, z=5):
    ov.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=%g" % r, fc=fc, ec="none", lw=0, zorder=z))


px = win[0] - 0.01
D0 = 0.32
rb(-0.1, D0 + 0.62, px + 0.38, 0.17, MD, 0.05)
rb(-0.1, D0 + 0.62, px + 0.38, 0.045, HI, 0.02, z=5.1)
for xx in (0.2, 0.55, 0.9):
    ov.add_patch(Circle((xx, D0 + 0.705), 0.022, fc=DK, ec="none", zorder=5.2))
rb(px - 0.2, D0 + 0.79, 0.4, 0.66, LT, 0.04)
rb(px - 0.2, D0 + 0.79, 0.07, 0.66, HI, 0.02, z=5.1)
ov.plot([px + 0.1, px + 0.1], [D0 + 0.84, D0 + 1.4], c=DK, lw=1.2, zorder=5.2)
rb(px - 0.09, D0 + 0.36, 0.18, 0.26, MD, 0.03)
for yy in np.linspace(D0 + 0.40, D0 + 0.58, 6):
    ov.plot([px - 0.085, px + 0.085], [yy, yy], c=HI, lw=0.8, zorder=5.2)
rb(px - 0.13, D0 + 0.30, 0.26, 0.07, DK, 0.03)
rb(px - 0.11, D0 + 1.45, 0.22, 0.17, DK, 0.025)
ov.plot([px - 0.015, px - 0.015], [D0 + 1.62, win[1] + 0.02], c=S.INK, lw=1.6, zorder=6, solid_capstyle="butt")
ov.plot([px + 0.035, px + 0.035], [D0 + 1.62, win[1]], c=LIGHT, lw=1.6, zorder=6, solid_capstyle="butt")
ov.text(px + 0.3, D0 + 1.12, "micro-\nmanipulator", fontsize=S.NOTE, color=S.SOFT, va="center", ha="left", linespacing=0.95)
ov.plot([px + 0.27, px + 0.21], [D0 + 1.12, D0 + 1.12], c=S.FAINT, lw=0.8)
ov.text(px + 0.3, D0 + 1.72, "probe", fontsize=S.NOTE, color=S.INK, fontweight="bold", va="center", ha="left")
ov.text(px + 0.3, D0 + 1.98, "fiber", fontsize=S.NOTE, color=LIGHT, fontweight="bold", va="center", ha="left")
ov.plot([px + 0.27, px + 0.05], [D0 + 1.98, D0 + 1.98], c=LIGHT, lw=0.8, alpha=0.7)
ov.text(0.02, MY - 0.02, "head plate", fontsize=S.NOTE, color=S.SOFT, va="center", ha="left")
ov.plot([0.5, MX + 0.29 * MW], [MY + 0.07, MY + 0.25 * MH], c=S.FAINT, lw=0.8, zorder=6)
ov.add_patch(Circle(win, 0.13, fc="none", ec=S.INK, lw=1.0, ls=(0, (2, 1.5)), zorder=7))
letter(AX, 0.0, "A")


def ov_in(p):
    """a point of the mouse drawing (its units) in figure inches."""
    return AX + (p[0] - U0) / (U1 - U0) * AW, AY + (p[1] - V0) / (V1 - V0) * AH


# ====================================================================================== B: the probe in the hippocampus
_Z = np.load(os.path.join(HERE, "data", "atlas_section.npz"))
LAB = _Z["labels"].copy()
UM, DV0, ML0 = int(_Z["um"]), int(_Z["origin_dv_um"]), int(_Z["origin_ml_um"])
PROBE_ML = 7100
LAB[LAB == 28] = 0
# Finalizing v2 (the user, on v1's dentate figure: "Remove IML from this. Just split the difference between OML and MML"): each
# blade's molecular layer in two halves: its outer half (nearer the layer's outer edge than the granule layer) OML, the rest MML
from scipy.ndimage import distance_transform_edt as _edt  # noqa: E402
_d_in, _d_out = _edt(~np.isin(LAB, [4, 6])), _edt(np.isin(LAB, [1, 2, 3, 4, 5, 6, 7, 8, 9]))
_outer = _d_out < _d_in
_up, _lo = np.isin(LAB, [1, 2, 3]), np.isin(LAB, [7, 8, 9])
LAB[_up & _outer], LAB[_up & ~_outer] = 1, 2
LAB[_lo & _outer], LAB[_lo & ~_outer] = 9, 8
GROUP = {"ca1_so": [10], "ca1_sp": [11], "ca1_sr": [12], "ca1_slm": [13], "ca3_f": [14, 16, 17, 18, 20, 21, 22],
         "ca3_sp": [15, 19], "oml1": [1], "mml1": [2], "gcl1": [4], "hil": [5], "gcl2": [6],
         "mml2": [8], "oml2": [9], "wm": [25, 26, 27], "sub": [23, 24]}
OML_C, MML_C, IML_C = "#F7D2BD", "#F6C9CE", "#FBE4E6"
COL = {"ca1_so": "#E3F0D3", "ca1_sp": S.PYR, "ca1_sr": "#D3E8BC", "ca1_slm": "#C2DFA3", "ca3_f": "#E4E8ED", "ca3_sp": "#8592A3",
       "oml1": OML_C, "mml1": MML_C, "iml1": IML_C, "gcl1": S.GC, "hil": S.REGION_FILL["Hilus"], "gcl2": S.GC, "iml2": IML_C,
       "mml2": MML_C, "oml2": OML_C, "wm": "#F1F3F5", "sub": "#E4E8ED"}
CROP = (5700, 9000, 1330, 3230)
SIGMA, UPS = 2.7, 5


def fields(crop):
    ml0, ml1, dv0, dv1 = crop
    j0, j1, k0, k1 = (dv0 - DV0) // UM, (dv1 - DV0) // UM, (ml0 - ML0) // UM, (ml1 - ML0) // UM
    L = LAB[j0:j1, k0:k1]
    masks = {"out": L == 0}
    for n in GROUP:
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
    B = np.stack([zoom(gaussian_filter(masks[k].astype(float), SIGMA * (1.5 if k == "out" else 1.0)), UPS, order=3) for k in keys])
    F = {k: B[i] - np.delete(B, i, axis=0).max(0) for i, k in enumerate(keys)}
    ny, nx = B.shape[1:]
    X = (ml0 + (np.arange(nx) + 0.5) * UM / UPS - PROBE_ML) / 1000.0
    Y = (dv0 + (np.arange(ny) + 0.5) * UM / UPS) / 1000.0
    return F, X, Y


def outline(ax, X, Y, field, color, lw, z, sigma_um=26.0):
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


SW = 3.6
SC = SW / ((CROP[1] - CROP[0]) / 1000.0)                  # inches per mm
SH = SC * (CROP[3] - CROP[2]) / 1000.0
SX, SY = 3.75, 1.78
sx = S.ax_at(fig, SX, SY, SW, SH)
F, X, Y = fields(CROP)
sx.contourf(X, Y, -F["out"], levels=[0, 10], colors=["#F4F5F7"], antialiased=True, zorder=1)
for n in GROUP:
    cs = sx.contourf(X, Y, F[n], levels=[0, 10], colors=[COL[n]], antialiased=True, zorder=1.5)
    cs.set_edgecolor(COL[n]); cs.set_linewidth(0.3)
outline(sx, X, Y, F["out"], "#8E99A6", 0.8, 2)
sx.set_xlim(X[0], X[-1]); sx.set_ylim(Y[-1], Y[0]); sx.set_aspect("equal"); sx.axis("off")
TIP, C_LO = 2.80, 2.67
C_HI = C_LO - 63 * 0.02
hw = 0.036
TOPY = Y[0] - 0.36
sx.add_patch(Polygon([[-hw, TOPY], [hw, TOPY], [hw, TIP - 0.11], [0, TIP], [-hw, TIP - 0.11]], closed=True, fc="#D5DAE0", ec="#4A5260",
                     lw=0.7, zorder=8, joinstyle="miter", clip_on=False))
for k in range(64):
    yy = C_LO - k * 0.02
    sx.plot([-hw * 0.55, hw * 0.55], [yy, yy], c="#2F353E", lw=0.35, zorder=8.5, solid_capstyle="butt")
sx.text(-1.02, 1.62, "CA1", fontsize=S.NOTE + 0.5, color=S.PYR, fontweight="bold", ha="center", va="center", zorder=11)
sx.text(-0.95, 2.93, "DG", fontsize=S.NOTE + 0.5, color=S.GC, fontweight="bold", ha="center", va="center", zorder=11)
sx.text(1.45, 3.17, "CA3", fontsize=S.NOTE + 0.5, color="#5B6778", fontweight="bold", ha="center", va="top", zorder=11, clip_on=False)
sx.text(-0.09, TOPY + 0.03, "64 contacts,\n20 µm apart", fontsize=S.NOTE, color=S.INK, ha="right", va="top", zorder=11, clip_on=False,
        linespacing=1.0)
letter(SX - 0.05, 0.0, "B")


def sec_in(x, y):
    return SX + (x - X[0]) * SC, SY + (y - Y[0]) * SC


# zoom A -> B: the head window's circle to the section's outline (its left end, above and below)
c_in = ov_in(win)
r_in = 0.13 / (U1 - U0) * AW
for (xs_, yy, up_) in ((-1.4, 2.02, True), (-1.05, 2.62, False)):   # nearly level, under the probe's and fiber's names
    fig_line((c_in[0] + r_in * 0.75, c_in[1] - r_in * 0.66 if up_ else c_in[1] + r_in * 0.66), sec_in(xs_, yy), color=S.FAINT, lw=0.9,
             ls=(0, (3, 2)))

# ====================================================================================== C: what the contacts record
L_ = np.load(os.path.join(HERE, "data", "nbh_laminar.npz"), allow_pickle=True)
UV = float(L_["uv_pt"])
SRCPDF = fitz.open(os.path.join(RES, "FinalNBH'25 1.pdf"))[0]
P_ = SRCPDF.rect.width / 2212.0
Rr = fitz.Rect(338 * P_, 514 * P_, 848 * P_, 742 * P_)
paths = [d for d in SRCPDF.get_drawings() if fitz.Rect(d["rect"]).intersects(Rr) and d["type"] == "s"]
xmin = min(fitz.Rect(d["rect"]).x0 for d in paths)
SEC = float(L_["sec_pt"])
SP_, SR_ = 871.4, 920.4
FIS = 966.0
LAY = [("SP", SP_), ("SR", SR_), ("SLM", 953.0), ("ML", 989.0), ("GCL", 1012.0), ("Hilus", 1046.0), ("GCL", 1080.0), ("ML", 1108.0)]
GCL1, GCL2 = 1012.0, 1080.0
YT, YB = 852, 1140
X0 = 7.5                                                   # where C starts
CY, CH = 0.42, H - 0.42 - 0.34
LX = X0 + 0.95                                             # layer names end here
IX, IW = X0 + 1.02, 0.86                                   # the cells' column
TX, TW = X0 + 1.98, W - (X0 + 1.98) - 0.28                 # the traces
ZONES = [(YT, FIS, S.REGION["CA1"]), (FIS, (GCL1 + 1046.0) / 2, S.REGION["Supra blade"]),
         ((GCL1 + 1046.0) / 2, (1046.0 + GCL2) / 2, S.REGION["Hilus"]), ((1046.0 + GCL2) / 2, YB, S.REGION["Infra blade"])]


def zone_col(y):
    for a_, b_, c_ in ZONES:
        if a_ <= y < b_:
            return c_
    return ZONES[-1][2]


tx = S.ax_at(fig, TX, CY, TW, CH)
for d in paths:
    its = [it for it in d["items"] if it[0] == "l"]
    pts = np.array([(it[1].x, it[1].y) for it in its] + [(its[-1][2].x, its[-1][2].y)])
    tx.plot((pts[:, 0] - xmin) / SEC, pts[:, 1], c=zone_col(float(np.median(pts[:, 1]))), lw=0.5, solid_joinstyle="round")
for a_, b_, c_ in ZONES:
    tx.axhspan(a_, b_, color=c_, alpha=0.06, lw=0, zorder=0)
tx.set_xlim(0, 7.15); tx.set_ylim(YB, YT); S.bare(tx)
tx.axhline(FIS, c=S.FAINT, lw=0.8, ls=(0, (3, 3)), zorder=0)
ia = I.icon_axes(fig, IX, CY, IW, CH, (YB, YT))
wd = ia.get_xlim()[1]
xi = 0.5 * wd
v_, c_, bb_, soma_, end_ = Ce._src("pyr")
Ce.group(ia, "pyr", xi, SP_ - 1.0, FIS - 1.0, xscale=min(1.0, 0.96 * wd / ((bb_[2] - bb_[0]) * (FIS - SP_) / abs(end_ - soma_))))
k_ = Ce.blade_k(GCL1, FIS + 2.0)
up = Ce.blade(ia, "gc_up", xi, GCL1, -1, k_)
dn = Ce.blade(ia, "gc_down", xi, GCL2, +1, k_)
hs = wd * 0.8 / 13.4
Ce.sst(ia, Ce.frame((xi - 0.03 * hs, 1046.0), (0, -hs), (hs, 0)), spine_lw=0.4, z=6.5)
Ce.pv_basket(ia, up, xi + 0.25 * wd, z=7)
Ce.pv_basket(ia, dn, xi - 0.25 * wd, z=7, mirror=True)
for txt, y in LAY:
    col = S.SST if txt == "Hilus" else S.SOFT
    S.text_at(fig, LX, CY + CH * (y - YT) / (YB - YT), txt, ha="right", va="center", fontsize=S.NOTE + 0.5, color=col,
              fontweight="bold" if txt == "Hilus" else "normal")
for nm, a0, a1, col in (("CA1", YT + 4, FIS - 3, S.PYR), ("DG", FIS + 3, YB - 2, S.GC)):
    ya, yb = CY + CH * (a0 - YT) / (YB - YT), CY + CH * (a1 - YT) / (YB - YT)
    bx = S.ax_at(fig, X0 + 0.28, ya, 0.06, yb - ya); bx.set_xlim(0, 1); bx.set_ylim(1, 0); bx.axis("off")
    bx.plot([0.5, 0.5], [0, 1], c=col, lw=2.0, solid_capstyle="butt")
    S.text_at(fig, X0 + 0.13, (ya + yb) / 2, nm, rotation=90, ha="center", va="center", fontsize=S.LABEL, fontweight="bold", color=col)
tx.plot([6.15, 7.15], [YB + 6, YB + 6], c=S.INK, lw=1.8, clip_on=False, solid_capstyle="butt")
tx.text(6.65, YB + 9, "1 s", ha="center", va="top", fontsize=S.NOTE, color=S.INK)
tx.plot([7.27, 7.27], [YB - 2, YB - 2 - UV], c=S.INK, lw=1.8, clip_on=False, solid_capstyle="butt")
tx.text(7.34, YB - 2 - UV / 2, "500 µV", rotation=90, ha="left", va="center", fontsize=S.NOTE, color=S.INK)
letter(X0 + 0.02, 0.0, "C")

# zoom B -> C: the contacts' span on the section to the layers (CA1's top, the lower blade's bottom)
for v_sec, v_lam in ((C_HI - 0.01, YT), (C_LO + 0.01, YB)):
    a_ = sec_in(hw, v_sec)
    b_ = (X0 + 0.24, CY + CH * (v_lam - YT) / (YB - YT))
    fig_line(a_, b_, color=S.FAINT, lw=0.9, ls=(0, (3, 2)))

S.save(fig, os.path.join(OUTDIR, "M_record.png"))
print("M_record: %.2f x %.2f in; A %.2f x %.2f, B %.2f x %.2f, C from %.2f" % (W, H, AW, AH, SW, SH, X0))
