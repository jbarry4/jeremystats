"""PTEN poster v9 (2026-11-29), Introduction figure B: the hippocampus at the probe, with the dentate circuit and the mosaic
knockout. Rain on v8: "We just need to have the circuit and relatively accurate anatomy here"; "the other diagram ... did not
have CA1 or where the probe was"; "Jeremy's updated cell diagram to show it is many cells and not one is useful". The user
(11-29): "Both, redrawn for PTEN": the KCNT1 poster's dentate figure (Finalizing v2, fig_gate.py: the dentate gyrus as it
really is, Jarvis Seahorse's 10 um laminae, Allen CCFv3 2017, AP -1.90 mm) and its probe (fig_record.py, Figure 2B).

  CA1           its layers (oriens, pyramidal, radiatum, lacunosum-moleculare) over the dentate
  granule cells the lab's own drawing (cells.py), groups bent along both blades, eight cells a group: many cells, not one
  PTEN KO       a mosaic of knockout granule cells (larger somata, in the knockout magenta), more in the lower blade
  inputs        lateral entorhinal (LEC) fibers in the outer, medial (MEC) in the middle half of the molecular layer
  output        the granule cells' mossy fibers through the hilus to CA3
  probe         the 64-contact shank (20 um apart) down through CA1 and both blades
No interneurons (the KCNT1 figure's SST and PV cells are its own story).

  python fig_intro9.py  ->  out/I_dg.png"""
import os

import numpy as np
from matplotlib.patches import FancyArrowPatch, Polygon, PathPatch
from matplotlib.path import Path
from scipy.interpolate import CubicSpline
from scipy.ndimage import distance_transform_edt as edt, gaussian_filter, gaussian_filter1d, zoom

import cells as Ce
import style as S

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.path.join(HERE, "out")
_Z = np.load(os.path.join(HERE, "data", "atlas_section.npz"))
LAB = _Z["labels"]
UM, DV0, ML0 = int(_Z["um"]), int(_Z["origin_dv_um"]), int(_Z["origin_ml_um"])
PROBE_ML = 7100
CROP = (5950, 8450, 1380, 3010)                       # ML, DV (um): CA1 above, the dentate, CA3 coming in
UP = 4
PX = UM / UP / 1000.0                                 # mm per (upsampled) pixel

OML_C, MML_C, IML_C = "#F7D2BD", "#F6C9CE", "#FBE4E6"
GCL_C = "#F2B7BB"                                     # the granule layer under the cells: a tint, so the pink cells show
HIL_C = "#F8DE9C"
CA3_C, CA3SP_C = "#E8EBEF", "#BCC4CF"
CA1_C = "#E6F1DA"


def _crop(codes, sig=1.6):
    j0, j1 = (CROP[2] - DV0) // UM, (CROP[3] - DV0) // UM
    k0, k1 = (CROP[0] - ML0) // UM, (CROP[1] - ML0) // UM
    m = np.isin(LAB[j0:j1, k0:k1], codes).astype(float)
    return zoom(gaussian_filter(m, sig), UP, order=1)


F = {k: _crop(v) for k, v in dict(gcl=[4, 6], hil=[5], ml=[1, 2, 3, 7, 8, 9],
                                     ca3=[14, 16, 17, 18, 20, 21, 22], ca3sp=[15, 19], ca1=[10, 11, 12, 13], ca1sp=[11]).items()}
M = {k: v > 0.5 for k, v in F.items()}
NY, NX = M["gcl"].shape
XS = (CROP[0] + (np.arange(NX) + 0.5) * UM / UP - PROBE_ML) / 1000.0
YS = (CROP[2] + (np.arange(NY) + 0.5) * UM / UP) / 1000.0
DG = M["gcl"] | M["hil"] | M["ml"]
# The molecular layer in two halves, not the atlas's thirds (the user, on Finalizing v1: "Remove IML from this. Just split the
# difference between OML and MML"): a point of the molecular layer is in the outer half (OML) when it is nearer the layer's
# outer edge (the fissure above, the brain's edge below) than the granule layer, else in the middle (MML).
_d_in = edt(~M["gcl"])
_d_out = edt(DG)                                         # distance to the nearest point outside the dentate gyrus
M["oml"] = M["ml"] & (_d_out < _d_in)
M["mml"] = M["ml"] & ~M["oml"]
F["oml"] = gaussian_filter(M["oml"].astype(float), 1.2)


def to_xy(rc):
    """(row, col) in pixels -> (x, y) in mm."""
    r, c = rc[..., 0], rc[..., 1]
    return np.stack([np.interp(c, np.arange(NX), XS), np.interp(r, np.arange(NY), YS)], axis=-1)


def at(mask, p):
    """mask value at point p (mm)."""
    c = int(round((p[0] - XS[0]) / PX))
    r = int(round((p[1] - YS[0]) / PX))
    return 0 <= r < NY and 0 <= c < NX and bool(mask[r, c])


def longest_contour(field, level=0.0):
    import matplotlib.pyplot as plt
    fig_, ax_ = plt.subplots()
    cs = ax_.contour(XS, YS, field, levels=[level])
    segs = cs.allsegs[0]
    plt.close(fig_)
    seg = max(segs, key=len)
    return seg


def smooth_resample(P, sig_mm=0.03, step=0.004):
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    s = np.arange(0, d[-1], step)
    Q = np.column_stack([np.interp(s, d, P[:, 0]), np.interp(s, d, P[:, 1])])
    Q = np.column_stack([gaussian_filter1d(Q[:, i], sig_mm / step, mode="nearest") for i in (0, 1)])
    return Q


# the granule layer's medial line (both blades as one band), and its normals into the molecular layer
d_hil = edt(~M["hil"]) * PX
d_ml = edt(~M["ml"]) * PX
mid = np.where(M["gcl"], d_hil - d_ml, np.nan)
GL = smooth_resample(longest_contour(mid))
T = np.gradient(GL, axis=0)
T /= np.linalg.norm(T, axis=1, keepdims=True)
N = np.column_stack([-T[:, 1], T[:, 0]])
for i in range(len(GL)):                                # point each normal into the molecular layer (away from the hilus)
    if not at(M["ml"], GL[i] + N[i] * 0.09) and at(M["ml"], GL[i] - N[i] * 0.09):
        N[i] = -N[i]
N = np.column_stack([gaussian_filter1d(N[:, i], 6, mode="nearest") for i in (0, 1)])
N /= np.linalg.norm(N, axis=1, keepdims=True)
ARC = np.r_[0, np.cumsum(np.linalg.norm(np.diff(GL, axis=0), axis=1))]


def reach(p, n, mask, step=0.002, maxd=0.5):
    """how far from p along n before leaving mask (mm)."""
    t = 0.0
    while t < maxd and at(mask, p + n * t):
        t += step
    return t


ML_ANY = M["ml"] | M["gcl"]
THICK = np.array([reach(GL[i], N[i], ML_ANY) for i in range(len(GL))])
INNER = np.array([reach(GL[i], -N[i], M["gcl"]) for i in range(len(GL))])     # medial line to the granule layer's hilar edge


def warp_group(ax, kind, s0, s1, depth, z=5, alpha=0.95, flipx=False, color=None):
    """the lab's granule-cell group bent along the medial line from arc length s0 to s1: somata on the line, dendrites
    `depth` mm out along the local normals. Returns the somata (x, y, r, normal)."""
    v, c, bb, soma, end = Ce._src(kind)
    u = (v[:, 0] - bb[0]) / (bb[2] - bb[0])
    if flipx:
        u = 1 - u
    s = s0 + u * (s1 - s0)
    f = (v[:, 1] - soma) / (end - soma)                    # 0 on the soma line, 1 at the tips
    P0 = np.column_stack([np.interp(s, ARC, GL[:, 0]), np.interp(s, ARC, GL[:, 1])])
    Nn = np.column_stack([np.interp(s, ARC, N[:, 0]), np.interp(s, ARC, N[:, 1])])
    Pw = P0 + Nn * (f * depth)[:, None]
    ax.add_patch(PathPatch(Path(Pw, c), fc=color or Ce.PINK, ec="none", lw=0, zorder=z, alpha=alpha))
    out = []
    for bx, by, br in Ce.bulbs(kind):
        uu = (bx - bb[0]) / (bb[2] - bb[0])
        uu = 1 - uu if flipx else uu
        ss = s0 + uu * (s1 - s0)
        ff = (by - soma) / (end - soma)
        p = np.array([np.interp(ss, ARC, GL[:, 0]), np.interp(ss, ARC, GL[:, 1])])
        nn = np.array([np.interp(ss, ARC, N[:, 0]), np.interp(ss, ARC, N[:, 1])])
        out.append((p + nn * ff * depth, br * depth / abs(Ce.GC_TIP), nn))
    return out


def point(s):
    return np.array([np.interp(s, ARC, GL[:, 0]), np.interp(s, ARC, GL[:, 1])]), \
        np.array([np.interp(s, ARC, N[:, 0]), np.interp(s, ARC, N[:, 1])])


def band_line(mask, sig=8):
    """a curve through the middle of one third of the molecular layer, at each point of the medial line (nan where the
    normal does not cross it), smoothed."""
    P = np.full(GL.shape, np.nan)
    for i in range(len(GL)):
        a = None
        t = 0.0
        while t < 0.6:
            q = GL[i] + N[i] * t
            if at(mask, q) and a is None:
                a = t
            if a is not None and not at(mask, q):
                P[i] = GL[i] + N[i] * (a + t) / 2.0
                break
            t += 0.002
    ok = np.isfinite(P[:, 0])
    for k in (0, 1):
        P[ok, k] = gaussian_filter1d(P[ok, k], sig, mode="nearest")
    return P


def tbar(ax, p, d, color, size=0.012, lw=1.2, z=7):
    """an inhibitory terminal at p, its stem along -d and its bar across d (mm)."""
    d = np.asarray(d, float) / np.linalg.norm(d)
    e = np.array([-d[1], d[0]])
    a = p - d * size * 1.6
    ax.plot([a[0], p[0]], [a[1], p[1]], c=color, lw=lw, zorder=z, solid_capstyle="butt")
    ax.plot([p[0] - e[0] * size, p[0] + e[0] * size], [p[1] - e[1] * size, p[1] + e[1] * size], c=color, lw=lw * 1.9, zorder=z,
            solid_capstyle="butt")




KO_C = S.PT_POS                                       # PTEN knockout granule cells: the poster's knockout magenta
CA1SP_C = "#C3DFA6"                                   # CA1's pyramidal layer, a step darker than its other layers


if __name__ == "__main__":
    from matplotlib.patches import Circle
    W = 5.0
    sc = W / (XS[-1] - XS[0])                          # inches per mm
    SEC_H = sc * (YS[-1] - YS[0])
    TOPS, KEY_H = 0.06, 0.0
    H = TOPS + SEC_H + KEY_H
    fig = S.figure(W, H)
    ax = S.ax_at(fig, 0, TOPS, W, SEC_H)
    for key, col in (("ca1", CA1_C), ("ca1sp", CA1SP_C), ("ca3", CA3_C), ("ca3sp", CA3SP_C), ("hil", HIL_C), ("ml", MML_C),
                     ("oml", OML_C), ("gcl", GCL_C)):
        ax.contourf(XS, YS, F[key], levels=[0.5, 10], colors=[col], antialiased=True, zorder=1)
    ax.contour(XS, YS, gaussian_filter((DG | M["ca3"] | M["ca3sp"] | M["ca1"]).astype(float), 1.5), levels=[0.5], colors="#A9B2BD",
               linewidths=0.7, zorder=1.5)
    ax.contour(XS, YS, F["gcl"] + 0 * F["hil"], levels=[0.5], colors="#E79AA0", linewidths=0.4, zorder=1.6)
    ax.set_xlim(XS[0], XS[-1]); ax.set_ylim(YS[-1], YS[0]); ax.set_aspect("equal"); ax.axis("off")

    # ---------------------------------------------------------------- granule cells: groups of eight along both blades
    i_cr = int(np.argmin(GL[:, 0]))
    s_cr = ARC[i_cr]
    assert GL[0, 1] < GL[-1, 1]
    DEPTH = 0.235
    v_, c_, bb_, soma_, end_ = Ce._src("gc_up")
    GW = DEPTH * (bb_[2] - bb_[0]) / abs(end_ - soma_)
    UPPER = (0.06, s_cr - 0.12)
    LOWER = (s_cr + 0.06, ARC[-1] - 0.04)
    somata = {"upper": [], "lower": []}
    for blade, (sa, sb), n_g in (("upper", UPPER, 4), ("lower", LOWER, 3)):
        free = (sb - sa) - n_g * GW
        gap = max(free / (n_g + 1), 0.005)
        s0 = sa + gap
        for j in range(n_g):
            somata[blade] += warp_group(ax, "gc_up", s0, s0 + GW, DEPTH, z=4, flipx=j % 2 == 1)
            s0 += GW + gap
    # the mosaic: knockout cells among them (larger somata), more in the lower blade
    rng = np.random.RandomState(11)
    n_ko = {}
    ko_cells = []
    for blade, frac in (("upper", 0.22), ("lower", 0.4)):
        cells_ = somata[blade]
        pick = rng.choice(len(cells_), int(round(frac * len(cells_))), replace=False)
        n_ko[blade] = (len(pick), len(cells_))
        for k in pick:
            c, r, m = cells_[k]
            ax.add_patch(Circle(tuple(c + m * r * 0.5), r * 2.3, fc=KO_C, ec="white", lw=0.5, zorder=6.2))
            ko_cells.append(c + m * r * 0.5)

    # ---------------------------------------------------------------- entorhinal inputs, as in the KCNT1 figure
    OMLC = band_line(M["oml"])
    MMLC = band_line(M["mml"])

    def fiber(C, color, lw, label, y_lab, s_in):
        ok = np.isfinite(C[:, 0])
        idx = np.flatnonzero(ok)
        up_ = C[idx[(ARC[idx] > 0.12) & (ARC[idx] < s_cr)]]
        lo_ = C[idx[(ARC[idx] > s_cr) & (ARC[idx] < ARC[-1] - 0.05)]]
        entry = C[idx[np.argmin(np.abs(ARC[idx] - s_in))]]
        for part in (up_[::-1], lo_):
            ax.plot(part[:-6, 0], part[:-6, 1], c=color, lw=lw, zorder=5.5, solid_capstyle="round")
            ax.add_patch(FancyArrowPatch(tuple(part[-8]), tuple(part[-1]), arrowstyle="-|>", mutation_scale=9, lw=lw, color=color,
                                         zorder=5.5, shrinkA=0, shrinkB=0))
        src = np.array([XS[0] + 0.03, y_lab])
        ax.plot([src[0] + 0.15, entry[0]], [src[1], entry[1]], c=color, lw=lw, zorder=5.5, solid_capstyle="round")
        ax.text(src[0], src[1], label, ha="left", va="center", fontsize=S.NOTE, fontweight="bold", color=color, zorder=9,
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=color, lw=1.0))

    fiber(OMLC, S.INK, 1.35, "LEC", 2.40, s_cr - 0.1)
    fiber(MMLC, "#5D6672", 1.35, "MEC", 2.76, s_cr + 0.1)

    # ---------------------------------------------------------------- mossy fibers to CA3
    s_mf = 0.42
    p, n = point(s_mf)
    i = int(np.searchsorted(ARC, s_mf))
    mf = np.array([p - n * INNER[i], p - n * (INNER[i] + 0.05) + np.array([0.08, 0.0]), (0.42, 2.44), (0.7, 2.52), (1.02, 2.63)])
    tq = np.linspace(0, 1, len(mf)); tt_ = np.linspace(0, 1, 300)
    MF = np.column_stack([CubicSpline(tq, mf[:, 0])(tt_), CubicSpline(tq, mf[:, 1])(tt_)])
    ax.plot(MF[:-20, 0], MF[:-20, 1], c=S.GC, lw=1.4, ls=(0, (3, 2)), zorder=5.2)
    ax.add_patch(FancyArrowPatch(tuple(MF[-21]), tuple(MF[-1]), arrowstyle="-|>", mutation_scale=10, lw=1.4, color=S.GC, zorder=5.2,
                                 shrinkA=0, shrinkB=0))

    # ---------------------------------------------------------------- the probe: 64 contacts, 20 um apart, through CA1 and both blades
    TIP, C_LO = 2.80, 2.67
    hw = 0.03
    TOPY = YS[0] - 0.02
    ax.add_patch(Polygon([[-hw, TOPY], [hw, TOPY], [hw, TIP - 0.1], [0, TIP], [-hw, TIP - 0.1]], closed=True, fc="#D5DAE0",
                         ec="#4A5260", lw=0.7, zorder=8, joinstyle="miter", clip_on=False))
    for k in range(64):
        yy = C_LO - k * 0.02
        ax.plot([-hw * 0.55, hw * 0.55], [yy, yy], c="#2F353E", lw=0.35, zorder=8.5, solid_capstyle="butt")
    ax.text(0.06, YS[0] + 0.03, "probe: 64 contacts, 20 µm apart", fontsize=S.NOTE - 0.5, color=S.INK, ha="left", va="top",
            zorder=11, bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.85))

    # ---------------------------------------------------------------- names
    ax.text(-1.02, 1.62, "CA1", fontsize=S.NOTE + 0.5, fontweight="bold", color=S.PYR, va="center")
    ax.text(1.13, 2.93, "CA3", fontsize=S.NOTE + 0.5, fontweight="bold", color="#5B6778", va="center", ha="center")
    hl = to_xy(np.argwhere(M["hil"]))
    hl = hl[(hl[:, 0] > -0.36) & (hl[:, 0] < -0.2)]
    ax.text(-0.28, float(np.median(hl[:, 1])), "Hilus", fontsize=S.NOTE, fontweight="bold", color=S.REGION["Hilus"], va="center",
            ha="center", zorder=9)
    ax.text(-1.02, 2.62, "DG", fontsize=S.NOTE + 0.5, fontweight="bold", color=S.GC, va="center", ha="center")

    # ---------------------------------------------------------------- direct labels (no key): the knockout cells, the mossy fibers
    ko_lo = [c for c in ko_cells if c[1] > 2.45]
    tgt = min(ko_lo, key=lambda c: abs(c[0] - 0.42))
    ax.annotate("PTEN KO granule cells", xy=tuple(tgt), xytext=(-0.42, 2.965), fontsize=S.NOTE - 0.5, color=KO_C, fontweight="bold",
                ha="left", va="center", zorder=12, arrowprops=dict(arrowstyle="-", color=KO_C, lw=0.9, shrinkA=1, shrinkB=3))
    ax.text(1.03, 2.585, "mossy fibers", fontsize=S.NOTE - 1, color=S.GC, fontweight="bold", ha="center", va="bottom", rotation=-19,
            zorder=12)
    ax.text(-0.86, 2.15, "granule cells", fontsize=S.NOTE - 1, color=S.GC, fontweight="bold", ha="left", va="center", zorder=12,
            rotation=28)
    S.save(fig, os.path.join(OUTDIR, "I_dg.png"))
    print("I_dg: %.2f x %.2f in; granule somata %s; knockout %s" % (W, H, {k: len(v) for k, v in somata.items()}, n_ko))
