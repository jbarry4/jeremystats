"""Figure 1B (poster Finalizing v2): the dentate gate, drawn on the dentate gyrus as it really is (Jarvis Seahorse's 10 um
laminae, Allen CCFv3 2017, AP -1.90 mm, the section the m459 probe went down), with the lab's cells in their layers:
  granule cells   the lab's own drawing (cells.py), bent along both blades: somata in the granule layer, dendrites out to
                  the edge of the molecular layer, every group the same size
  PV basket cells at the granule layer's hilar edge, their baskets around the granule cells' bodies
  SST (HIPP) cell in the hilus; its axon climbs through both granule layers and spreads in the outer third of the molecular
                  layer, with its terminals on the granule cells' dendrites
  inputs          lateral entorhinal (LEC) fibers in the outer, medial (MEC) in the middle third of both blades
  output          the granule cells' mossy fibers through the hilus to CA3
The user (2026-11-29): the probe and the recordings belong in the methods; the introduction has to talk about SST and PV and
localize them. The probe-and-section drawing moved to Figure 2A (fig_record.py).

Geometry: the granule layer's medial line is the zero set of (distance to the hilus) - (distance to the molecular layer)
inside the granule layer (both blades as one band), smoothed along its length; normals point into the molecular layer; the
molecular layer's thirds are its own atlas laminae (oml, mml, iml).

  python fig_gate.py  ->  Finalizing_v2_assets/I_gate.png"""
import os

import numpy as np
from matplotlib.patches import FancyArrowPatch, Polygon, PathPatch
from matplotlib.path import Path
from scipy.interpolate import CubicSpline
from scipy.ndimage import distance_transform_edt as edt, gaussian_filter, gaussian_filter1d, zoom

import cells as Ce
import style as S

HERE = os.path.dirname(os.path.abspath(__file__))
OUTDIR = os.environ.get("FV2_ASSETS", os.path.normpath(os.path.join(HERE, "..", "..", "Finalizing_v2_assets")))
_Z = np.load(os.path.join(HERE, "data", "atlas_section.npz"))
LAB = _Z["labels"]
UM, DV0, ML0 = int(_Z["um"]), int(_Z["origin_dv_um"]), int(_Z["origin_ml_um"])
PROBE_ML = 7100
CROP = (6000, 8250, 1900, 2930)                       # ML, DV (um): the dentate, the edge of CA1 above it, CA3 coming in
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
                                     ca3=[14, 16, 17, 18, 20, 21, 22], ca3sp=[15, 19], ca1=[10, 11, 12, 13]).items()}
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


if __name__ == "__main__":
    W = 6.0
    sc = W / (XS[-1] - XS[0])                          # inches per mm
    SEC_H = sc * (YS[-1] - YS[0])
    TOPS = 0.3                                         # the strip for the letter
    H = TOPS + SEC_H + 1.42
    fig = S.figure(W, H)
    S.letter(fig, 0.0, 0.0, "B")
    ax = S.ax_at(fig, 0, TOPS, W, SEC_H)
    # the layers: every region a light tint, so the cells drawn on them stand out
    # (the whole molecular layer in the MML colour first, then its outer half over it in the OML colour)
    for key, col in (("ca1", CA1_C), ("ca3", CA3_C), ("ca3sp", CA3SP_C), ("hil", HIL_C), ("ml", MML_C), ("oml", OML_C),
                     ("gcl", GCL_C)):
        ax.contourf(XS, YS, F[key], levels=[0.5, 10], colors=[col], antialiased=True, zorder=1)
    ax.contour(XS, YS, gaussian_filter((DG | M["ca3"] | M["ca3sp"] | M["ca1"]).astype(float), 1.5), levels=[0.5], colors="#A9B2BD",
               linewidths=0.7, zorder=1.5)
    ax.set_xlim(XS[0], XS[-1]); ax.set_ylim(YS[-1], YS[0]); ax.set_aspect("equal"); ax.axis("off")

    # where the crest is (the medial line's leftmost point), and the two blades either side of it
    i_cr = int(np.argmin(GL[:, 0]))
    s_cr = ARC[i_cr]
    upper_first = GL[0, 1] < GL[-1, 1]                 # does the line start on the upper blade?
    DEPTH = 0.235                                       # every group the same size: dendrites this long (mm)
    v_, c_, bb_, soma_, end_ = Ce._src("gc_up")
    GW = DEPTH * (bb_[2] - bb_[0]) / abs(end_ - soma_)   # a group's width along the blade, its own proportions (mm)
    assert upper_first
    UPPER = (0.06, s_cr - 0.12)                         # arc-length stretches of the two blades (the crest left bare)
    LOWER = (s_cr + 0.06, ARC[-1] - 0.04)
    somata = {"upper": [], "lower": []}
    gaps = {"upper": [], "lower": []}                   # the free stretches between groups (where PV cells go)
    for blade, (sa, sb), n_g in (("upper", UPPER, 3), ("lower", LOWER, 2)):
        free = (sb - sa) - n_g * GW
        gap = free / (n_g + 1)
        s0 = sa + gap
        for j in range(n_g):
            somata[blade] += warp_group(ax, "gc_up", s0, s0 + GW, DEPTH, z=4, flipx=j % 2 == 1)
            gaps[blade].append((s0 - gap, s0))
            s0 += GW + gap
        gaps[blade].append((s0 - gap, s0))

    # -------------------------------------------------------------------- PV basket cells: one per blade, at the granule
    # layer's hilar edge between two groups, its dendrites out through the molecular layer, its basket on the nearest bodies
    def pv_cell(s, mirror=False):
        p, n = point(s)
        i = int(np.searchsorted(ARC, s))
        t = np.array([n[1], -n[0]])
        base = p - n * INNER[i]
        pu = (DEPTH + INNER[i]) / (Ce.PV_TOP - Ce.PV_SOMA)
        org = base - n * Ce.PV_SOMA * pu
        Ce.pv(ax, Ce.frame(org, n * pu, (-t if mirror else t) * pu), z=6, slim=0.6)
        return org, n, pu

    PVS = []
    for blade, k_gap in (("upper", 1), ("lower", 1)):
        ga, gb = gaps[blade][k_gap]
        org, n, pu = pv_cell((ga + gb) / 2, mirror=blade == "lower")
        cand = sorted(somata[blade], key=lambda q: np.linalg.norm(q[0] - org))
        chosen = []
        for (c, r, m) in cand:
            if np.linalg.norm(c - org) < 0.012:
                continue
            if all(np.linalg.norm(c - q[0]) > 2.6 * r for q in chosen):
                chosen.append((c, r, m))
            if len(chosen) == 3:
                break
        lows = [Ce.cup(ax, c, 1.45 * r, m, z=6.3, lw=1.0) for (c, r, m) in chosen]
        Ce.garland(ax, lows, org + n * 0.3 * pu, n, lw=0.75, z=6.1)
        PVS.append((blade, org))

    # -------------------------------------------------------------------- the hilar SST cell, its axon in both outer thirds
    OMLC = band_line(M["oml"])
    MMLC = band_line(M["mml"])
    hil_pts = np.argwhere(M["hil"])
    hc = to_xy(np.median(hil_pts, axis=0))
    sst_xy = np.array([hc[0] - 0.05, hc[1] + 0.005])
    hs = 0.0135
    Ce.sst(ax, Ce.frame(sst_xy, (0, -hs), (hs, 0)), z=6.5, spine_lw=0.45)
    PLEX = Ce.SST_C
    for blade, s_hit, s_lo, s_hi in (("upper", 0.62, 0.14, 1.0), ("lower", s_cr + 0.42, s_cr + 0.12, ARC[-1] - 0.1)):
        p, n = point(s_hit)
        i = int(np.searchsorted(ARC, s_hit))
        q_oml = OMLC[i]
        # the axon: from the soma across the hilus, through the granule layer, into the outer third
        pts = [sst_xy, sst_xy + (p - n * INNER[i] - sst_xy) * 0.5 + np.array([0.02, 0]), p, p + n * (DEPTH * 0.55), q_oml - n * 0.012]
        Ce.axon(ax, pts, PLEX, lw=1.05, z=5)
        # its plexus along the outer third: a main strand and two thinner ones either side
        j0, j1 = int(np.searchsorted(ARC, s_lo)), int(np.searchsorted(ARC, s_hi))
        seg = OMLC[j0:j1]
        nn = N[j0:j1]
        ok = np.isfinite(seg[:, 0])
        seg, nn = seg[ok], nn[ok]
        for off, lw_, al in ((-0.012, 1.0, 1.0), (-0.003, 0.65, 0.8), (-0.021, 0.65, 0.8)):
            wig = 0.003 * np.sin(np.linspace(0, 9 * np.pi, len(seg)) + off * 300)
            line = seg + nn * (off + wig)[:, None]
            ax.plot(line[:, 0], line[:, 1], c=PLEX, lw=lw_, alpha=al, zorder=5, solid_capstyle="round")
        for f in np.linspace(0.1, 0.9, 5):                 # its terminals on the granule cells' dendrites, toward their bodies
            k_ = int(f * (len(seg) - 1))
            tbar(ax, seg[k_] - nn[k_] * 0.03, -nn[k_], PLEX, size=0.011, lw=1.1)

    # -------------------------------------------------------------------- CA1's pyramidal cells (fv6): the lab's group bent along
    # the pyramidal layer, basal dendrites up into oriens, apical dendrites down through radiatum to their tufts in
    # lacunosum-moleculare
    GLp, ARCp, Np = SPL
    mid_p = int(len(GLp) // 2)
    DEPTH_P = 0.88 * np.median([reach(GLp[i], Np[i], M["sp"] | M["sr"] | M["slm"]) for i in range(len(GLp) // 4, 3 * len(GLp) // 4)])
    vP, cP, bbP, somaP, endP = Ce._src("pyr")
    GWP = DEPTH_P * (bbP[2] - bbP[0]) / abs(endP - somaP)
    for j, fr in enumerate((0.27, 0.47, 0.67, 0.85)):
        s0 = fr * ARCp[-1] - GWP / 2
        # fv7 (the user: "make sure the CA1 cell's dendrites extend into the point where they are barely touching the granule
        # cells"): each group's tufts reach the fissure at its own place, plus a hair, so they meet the granule cells' tips
        ic = int(np.searchsorted(ARCp, fr * ARCp[-1]))
        d_j = reach(GLp[ic], Np[ic], M["sp"] | M["sr"] | M["slm"]) + 0.012
        warp_group(ax, "pyr", s0, s0 + GWP * d_j / DEPTH_P, d_j, z=4, alpha=0.9, flipx=j % 2 == 1, line=SPL)
    # CA3's pyramidal cells, smaller, along its own pyramidal layer, dendrites toward lucidum and radiatum
    GL3, ARC3, N3 = C3L
    DEPTH_3 = 0.2
    GW3 = DEPTH_3 * (bbP[2] - bbP[0]) / abs(endP - somaP)
    C3S = []
    for j, fr in enumerate((0.3, 0.72)):
        s0 = fr * ARC3[-1] - GW3 / 2
        warp_group(ax, "pyr", s0, s0 + GW3, DEPTH_3, z=4, alpha=0.9, flipx=j % 2 == 1, line=C3L)
        C3S.append(np.array([np.interp(fr * ARC3[-1], ARC3, GL3[:, 0]), np.interp(fr * ARC3[-1], ARC3, GL3[:, 1])]))

    def spline(pts, n=300):
        pts = np.asarray(pts, float)
        d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        tt = np.linspace(0, d[-1], n)
        return np.column_stack([CubicSpline(d, pts[:, 0])(tt), CubicSpline(d, pts[:, 1])(tt)])

    def arrow_line(P, color, lw, z, head=9, alpha=1.0):
        ax.plot(P[:-6, 0], P[:-6, 1], c=color, lw=lw, zorder=z, solid_capstyle="round", alpha=alpha)
        ax.add_patch(FancyArrowPatch(tuple(P[-8]), tuple(P[-1]), arrowstyle="-|>", mutation_scale=head, lw=lw, color=color, zorder=z,
                                     shrinkA=0, shrinkB=0, alpha=alpha))

    def along(line, x_from, x_to):
        """the part of a layer line between two x positions, in the order from x_from to x_to."""
        L = line[0]
        k = np.flatnonzero((L[:, 0] - min(x_from, x_to)) * (L[:, 0] - max(x_from, x_to)) <= 0)
        P = L[k.min():k.max() + 1]
        return P if (P[0, 0] - x_from) ** 2 < (P[-1, 0] - x_from) ** 2 else P[::-1]

    # -------------------------------------------------------------------- the entorhinal inputs (fv6: by layer of origin):
    # layer II, lateral (LEC II) to the outer and medial (MEC II) to the middle molecular layer of both blades; layer III
    # (EC III) to CA1's lacunosum-moleculare
    def label(x, y, words, color):
        ax.text(x, y, words, ha="left", va="center", fontsize=S.NOTE, fontweight="bold", color=color, zorder=9,
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=color, lw=1.0))

    def fiber(C, color, lw, label, y_lab, s_in):
        """an input's fibers along one third of both blades, from where they come in (arc length s_in, near the crest)."""
        ok = np.isfinite(C[:, 0])
        idx = np.flatnonzero(ok)
        up_ = C[idx[(ARC[idx] > 0.12) & (ARC[idx] < s_cr)]]
        lo_ = C[idx[(ARC[idx] > s_cr) & (ARC[idx] < ARC[-1] - 0.05)]]
        entry = C[idx[np.argmin(np.abs(ARC[idx] - s_in))]]
        # fv8 (the user: "remove this gap in the EC II pathways"): one unbroken line round the crest, an arrowhead at each end
        whole = np.vstack([up_, lo_])
        ax.plot(whole[6:-6, 0], whole[6:-6, 1], c=color, lw=lw, zorder=5.5, solid_capstyle="round", solid_joinstyle="round")
        for P_ in (whole[:9][::-1], whole[-9:]):
            ax.add_patch(FancyArrowPatch(tuple(P_[0]), tuple(P_[-1]), arrowstyle="-|>", mutation_scale=9, lw=lw, color=color,
                                         zorder=5.5, shrinkA=0, shrinkB=0))
        src = np.array([XS[0] + 0.03, y_lab])
        ax.plot([src[0] + 0.15, entry[0]], [src[1], entry[1]], c=color, lw=lw, zorder=5.5, solid_capstyle="round")
        ax.text(src[0], src[1], label, ha="left", va="center", fontsize=S.NOTE, fontweight="bold", color=color, zorder=9,
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=color, lw=1.0))

    fiber(OMLC, S.INK, 1.35, "LEC", 2.40, s_cr - 0.1)          # the outer third, coming in above the crest
    fiber(MMLC, "#5D6672", 1.35, "MEC", 2.76, s_cr + 0.1)      # the middle third, below it: the two never cross

    # -------------------------------------------------------------------- the granule cells' mossy fibers to CA3
    s_mf = 0.42
    p, n = point(s_mf)
    i = int(np.searchsorted(ARC, s_mf))
    mf = np.array([p - n * INNER[i], p - n * (INNER[i] + 0.05) + np.array([0.08, 0.0]), (0.42, 2.44), (0.7, 2.52), (1.02, 2.63)])
    tq = np.linspace(0, 1, len(mf)); tt_ = np.linspace(0, 1, 300)
    MF = np.column_stack([CubicSpline(tq, mf[:, 0])(tt_), CubicSpline(tq, mf[:, 1])(tt_)])
    ax.plot(MF[:-20, 0], MF[:-20, 1], c=S.GC, lw=1.4, ls=(0, (3, 2)), zorder=5.2)
    ax.add_patch(FancyArrowPatch(tuple(MF[-21]), tuple(MF[-1]), arrowstyle="-|>", mutation_scale=10, lw=1.4, color=S.GC, zorder=5.2,
                                 shrinkA=0, shrinkB=0))

    # -------------------------------------------------------------------- names
    ax.text(-1.03, 1.98, "CA1", fontsize=S.NOTE + 0.5, fontweight="bold", color=S.PYR, va="center")
    ax.text(0.98, 2.86, "CA3", fontsize=S.NOTE + 0.5, fontweight="bold", color="#5B6778", va="center", ha="center")
    hl = to_xy(np.argwhere(M["hil"]))                      # the hilus's own left part, clear of the cells
    hl = hl[(hl[:, 0] > -0.36) & (hl[:, 0] < -0.2)]
    ax.text(-0.28, float(np.median(hl[:, 1])), "Hilus", fontsize=S.NOTE, fontweight="bold", color=S.REGION["Hilus"], va="center",
            ha="center", zorder=9)
    print("granule somata:", len(somata["upper"]), len(somata["lower"]))

    # -------------------------------------------------------------------- the key: who is who, and what KCNT1 does to each
    ky = TOPS + SEC_H + 0.2
    kx = S.ax_at(fig, 0, ky, W, H - ky)
    KW, KH = W, H - ky
    kx.set_xlim(0, KW); kx.set_ylim(KH, 0); kx.set_aspect("equal"); kx.axis("off")
    Ce.pv(kx, Ce.frame((0.2, 0.5), (0, -0.042), (0.042, 0)), z=6, slim=0.8)
    kx.text(0.45, 0.02, "PV basket cell", fontsize=S.NOTE + 0.5, fontweight="bold", color=S.PV, va="top")
    kx.text(0.45, 0.27, "fires more in Het, less in Hom", fontsize=S.NOTE - 0.5, color=S.PV, va="top")
    Ce.sst(kx, Ce.frame((0.2, 0.98), (0, -0.03), (0.03, 0)), spine_lw=0.4, z=6)
    kx.text(0.45, 0.72, "SST (HIPP) cell", fontsize=S.NOTE + 0.5, fontweight="bold", color=S.SST, va="top")
    kx.text(0.45, 0.97, "fires less in Het and Hom", fontsize=S.NOTE - 0.5, color=S.SST, va="top")
    X2 = 3.45
    rows = [("mossy fibers, to CA3", "mf"), ("entorhinal input", "ec"), ("SST terminal", "tb")]
    for k, (txt, kind) in enumerate(rows):
        yy = 0.12 + k * 0.36
        if kind == "mf":
            kx.plot([X2, X2 + 0.38], [yy, yy], c=S.GC, lw=1.4, ls=(0, (3, 2)))
        elif kind == "ec":
            kx.add_patch(FancyArrowPatch((X2, yy), (X2 + 0.4, yy), arrowstyle="-|>", mutation_scale=9, lw=1.4, color=S.INK, shrinkA=0,
                                         shrinkB=0))
        else:
            kx.plot([X2 + 0.05, X2 + 0.33], [yy, yy], c=Ce.SST_C, lw=1.3)
            kx.plot([X2 + 0.33, X2 + 0.33], [yy - 0.06, yy + 0.06], c=Ce.SST_C, lw=2.4, solid_capstyle="butt")
        kx.text(X2 + 0.52, yy, txt, fontsize=S.NOTE - 0.5, color=S.SOFT, va="center")
    S.save(fig, os.path.join(OUTDIR, "I_gate.png"))
    print("I_gate: %.2f x %.2f in; arc %.2f mm, crest at s=%.2f" % (W, H, ARC[-1], s_cr))
