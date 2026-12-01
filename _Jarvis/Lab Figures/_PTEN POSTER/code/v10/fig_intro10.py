"""PTEN poster v10 (2026-11-30): v9's figure with Jeremy's edits (see the end of this file). v9's notes:

PTEN poster v9 (2026-11-29), Introduction figure B: the hippocampus at the probe, with the dentate circuit and the mosaic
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
                                     ca3=[14, 16, 17, 18, 20, 21, 22], ca3sp=[15, 19], ca1=[10, 11, 12, 13], ca1sp=[11], ca1so=[10],
                                     ca1sr=[12], ca1slm=[13], c3sp=[19], c3slu=[20], c3sr=[21], c3so=[18]).items()}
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




# ======================================================================================================== v10
# Jeremy on v9 (PowerPoint comments, 11-30):
#   - "Adjust mossy fibers to be more clearly associated with DG granule cells": each mossy fiber now leaves a granule
#     cell's soma, crosses the hilus and joins the bundle that runs in CA3's stratum lucidum
#   - "Add pyramidal cells": CA1's along its pyramidal layer, CA3's along its own (the lab's pyramidal drawing)
#   - "Add CA3 projection to CA1 SR" (Schaffer collaterals) and "Add EC layer 3 projection to CA1 SLM" (ECIII)
#   - "signify LEC & MEC projections to DG granule cells are from EC layer 2": LECII, MECII
#   - "better looking PTEN KO granule cells. The circle on top is lame ... enlarge the soma, and increase dendritic
#     arborization and dendrite size ... more concentrated to the bottom blade, similar to how they show up in figure C"
KO_C = S.PT_POS
CA1SO_C, CA1SP_C, CA1SR_C, CA1SLM_C = "#E9F3DF", "#BBDB9B", "#DCEDC9", "#CCE4B0"
PYR_C = "#3E9B2F"                                        # the lab's pyramidal green, a shade darker for thin dendrites
CA3PYR_C = "#4F7F3A"
SC_C = "#2F7A2A"                                         # Schaffer collaterals
EC3_C = "#7A5195"                                        # ECIII (temporoammonic), its own colour


def band_curve(mask, x0, x1, toward, sig=10, step=0.004):
    """a curve along a thin band (the column-wise mean depth of the mask between x0 and x1 mm), smoothed and resampled,
    and its unit normals pointing into the mask `toward`."""
    cols = np.flatnonzero((XS >= x0) & (XS <= x1))
    P = []
    for c in cols:
        r = np.flatnonzero(mask[:, c])
        if r.size:
            P.append((XS[c], np.interp(r.mean(), np.arange(NY), YS)))
    P = np.array(P)
    P = smooth_resample(P, sig_mm=0.04, step=step)
    T_ = np.gradient(P, axis=0)
    T_ /= np.linalg.norm(T_, axis=1, keepdims=True)
    Nn = np.column_stack([-T_[:, 1], T_[:, 0]])
    k = len(P) // 2
    if reach(P[k], Nn[k], toward, maxd=0.25) > reach(P[k], -Nn[k], toward, maxd=0.25) or \
            not any(at(toward, P[k] + Nn[k] * t) for t in np.linspace(0.01, 0.25, 40)):
        Nn = -Nn
    if not any(at(toward, P[k] + Nn[k] * t) for t in np.linspace(0.01, 0.3, 60)):
        Nn = -Nn
    A_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    return P, Nn, A_


def warp_on(ax, kind, C, Nn, A_, s0, s1, depth, color, z=5, alpha=0.9, flipx=False):
    """the lab's drawing of a group of cells bent along curve C (arc length s0..s1): somata on the curve, dendrites `depth` mm
    along the normals (the drawing's own other side, e.g. a pyramidal cell's basal dendrites, the other way)."""
    v, c, bb, soma, end = Ce._src(kind)
    u = (v[:, 0] - bb[0]) / (bb[2] - bb[0])
    if flipx:
        u = 1 - u
    s = s0 + u * (s1 - s0)
    f = (v[:, 1] - soma) / (end - soma)
    P0 = np.column_stack([np.interp(s, A_, C[:, 0]), np.interp(s, A_, C[:, 1])])
    N0 = np.column_stack([np.interp(s, A_, Nn[:, 0]), np.interp(s, A_, Nn[:, 1])])
    ax.add_patch(PathPatch(Path(P0 + N0 * (f * depth)[:, None], c), fc=color, ec="none", lw=0, zorder=z, alpha=alpha))


def granule_cell(ax, p, n, length, color, seed, soma_r, levels=4, lw0=1.5, z=6.4, spread=0.42):
    """one granule cell, drawn: an oval soma at p, its dendritic tree fanning out along n into the molecular layer (a cone,
    like the lab's drawing), branching `levels` times; a knockout cell gets a bigger soma, more branches, longer dendrites."""
    rng = np.random.RandomState(seed)
    t = np.array([n[1], -n[0]])
    th0 = np.arctan2(n[1], n[0])

    def branch(q, th, L, lev, w):
        pts = [q]
        k = 6
        for i in range(k):
            th_i = th + rng.normal(0, 0.06)
            pts.append(pts[-1] + L / k * np.array([np.cos(th_i), np.sin(th_i)]))
        pts = np.array(pts)
        ax.plot(pts[:, 0], pts[:, 1], c=color, lw=w, zorder=z, solid_capstyle="round", solid_joinstyle="round")
        if lev > 0:
            nb = 2 if lev < levels else 3
            for j in range(nb):
                d = (j - (nb - 1) / 2) * spread / max(nb - 1, 1) * 1.6 + rng.normal(0, 0.08)
                nt = th + d
                # keep the tree inside its cone about the normal
                nt = th0 + np.clip(nt - th0, -0.62, 0.62)
                branch(pts[-1], nt, L * rng.uniform(0.68, 0.86), lev - 1, max(w * 0.72, 0.35))

    base = p + n * soma_r * 0.9
    L0 = length * 0.26
    for j in (-1, 1):
        branch(base, th0 + j * 0.16 + rng.normal(0, 0.05), L0, levels - 1, lw0)
    from matplotlib.patches import Ellipse
    ax.add_patch(Ellipse(tuple(p), soma_r * 2.0, soma_r * 2.7, angle=np.degrees(th0) - 90, fc=color, ec="white", lw=0.5,
                         zorder=z + 0.1))
    # the axon (mossy fiber) leaves the soma's base, into the hilus
    return p - n * soma_r * 1.2


if __name__ == "__main__":
    from matplotlib.patches import Circle
    W = 5.6
    sc = W / (XS[-1] - XS[0])
    SEC_H = sc * (YS[-1] - YS[0])
    TOPS = 0.06
    H = TOPS + SEC_H
    fig = S.figure(W, H)
    ax = S.ax_at(fig, 0, TOPS, W, SEC_H)
    for key, col in (("ca1so", CA1SO_C), ("ca1sp", CA1SP_C), ("ca1sr", CA1SR_C), ("ca1slm", CA1SLM_C), ("ca3", CA3_C),
                     ("ca3sp", CA3SP_C), ("hil", HIL_C), ("ml", MML_C), ("oml", OML_C), ("gcl", GCL_C)):
        ax.contourf(XS, YS, F[key], levels=[0.5, 10], colors=[col], antialiased=True, zorder=1)
    ax.contour(XS, YS, gaussian_filter((DG | M["ca3"] | M["ca3sp"] | M["ca1"]).astype(float), 1.5), levels=[0.5], colors="#A9B2BD",
               linewidths=0.7, zorder=1.5)
    ax.set_xlim(XS[0], XS[-1]); ax.set_ylim(YS[-1], YS[0]); ax.set_aspect("equal"); ax.axis("off")

    # ---------------------------------------------------------------- CA1 pyramidal cells along their layer, dendrites to SLM
    C1, N1, A1 = band_curve(M["ca1sp"], -0.78, 1.28, M["ca1sr"])
    v_, c_, bb_, soma_, end_ = Ce._src("pyr")
    D1 = 0.27
    GW1 = D1 * (bb_[2] - bb_[0]) / abs(end_ - soma_)
    s = 0.04
    j = 0
    n_all = int((A1[-1] - 0.02 - 0.04 + 0.05) // (GW1 + 0.05))
    while s + GW1 < A1[-1] - 0.02 and j < n_all - 2:          # v11: the last two groups (over the Schaffer path) left out
        # v11 (Shahriar): apical dendrites through SLM to the fissure, meeting ECIII and the granule cells' dendrites
        sm = s + GW1 / 2
        pc = np.array([np.interp(sm, A1, C1[:, 0]), np.interp(sm, A1, C1[:, 1])])
        nc = np.array([np.interp(sm, A1, N1[:, 0]), np.interp(sm, A1, N1[:, 1])])
        d_here = reach(pc, nc / np.linalg.norm(nc), M["ca1"], maxd=0.8) + 0.03
        warp_on(ax, "pyr", C1, N1, A1, s, s + GW1, d_here, PYR_C, z=3, alpha=0.8, flipx=j % 2 == 1)
        s += GW1 + 0.05
        j += 1
    n_pyr1 = j * 8

    # ---------------------------------------------------------------- CA3 pyramidal cells
    C3, N3, A3 = band_curve(M["c3sp"], 0.62, 1.33, M["c3sr"])
    D3 = 0.16
    GW3 = D3 * (bb_[2] - bb_[0]) / abs(end_ - soma_)
    s, j = 0.02, 0
    ca3_somata = []
    while s + GW3 < A3[-1] - 0.01:
        warp_on(ax, "pyr", C3, N3, A3, s, s + GW3, D3, CA3PYR_C, z=3, alpha=0.85, flipx=j % 2 == 1)
        ca3_somata.append(np.array([np.interp(s + GW3 / 2, A3, C3[:, 0]), np.interp(s + GW3 / 2, A3, C3[:, 1])]))
        s += GW3 + 0.04
        j += 1

    # ---------------------------------------------------------------- granule cells: groups of eight along both blades
    i_cr = int(np.argmin(GL[:, 0]))
    s_cr = ARC[i_cr]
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

    # ---------------------------------------------------------------- PTEN KO granule cells: drawn whole, bigger, more branched,
    # most of them in the lower blade (as in the histology)
    ko_s = [0.30, 0.78, 1.18] + [s_cr + f * (LOWER[1] - s_cr) for f in (0.13, 0.27, 0.40, 0.55, 0.69, 0.84)]
    ko_axon = []
    for k_, s_ in enumerate(ko_s):
        p, n = point(s_)
        i = int(np.searchsorted(ARC, s_))
        ko_axon.append((granule_cell(ax, p - n * INNER[i] * 0.2, n, THICK[i] * 0.9, KO_C, seed=10 + k_, soma_r=0.0125,
                                     levels=4, lw0=1.35), n))

    # ---------------------------------------------------------------- mossy fibers: from granule cells' somata, across the hilus,
    # into the bundle that runs along CA3's stratum lucidum to the CA3 pyramidal cells
    CS, NS_, AS = band_curve(M["c3slu"], 0.42, 1.33, M["c3sp"])
    hil_xy = to_xy(np.argwhere(M["hil"]))
    hub = np.array([0.38, float(np.median(hil_xy[np.abs(hil_xy[:, 0] - 0.38) < 0.03][:, 1]))])  # the hilus's CA3 end
    starts = []
    for blade, picks in (("upper", (3, 11, 19, 27)), ("lower", (2, 9, 16, 22))):
        for kk in picks:
            if kk < len(somata[blade]):
                c, r, m = somata[blade][kk]
                starts.append((c - m * r * 1.5, -m))
    starts += [(q, -n) for q, n in ko_axon[::2]]
    for q, d in starts:
        P = np.array([q, q + d * 0.05, (q + d * 0.05 + hub) / 2 + np.array([0.0, 0.02]), hub])
        tq = np.linspace(0, 1, len(P)); tt_ = np.linspace(0, 1, 60)
        Q = np.column_stack([CubicSpline(tq, P[:, 0])(tt_), CubicSpline(tq, P[:, 1])(tt_)])
        ax.plot(Q[:, 0], Q[:, 1], c=S.GC, lw=0.75, alpha=0.85, zorder=4.6, solid_capstyle="round")
    bundle = np.vstack([hub, CS[CS[:, 0] > hub[0] + 0.04]])
    ax.plot(bundle[:-12, 0], bundle[:-12, 1], c=S.GC, lw=2.0, zorder=4.7, solid_capstyle="round")
    ax.add_patch(FancyArrowPatch(tuple(bundle[-14]), tuple(bundle[-1]), arrowstyle="-|>", mutation_scale=11, lw=2.0, color=S.GC,
                                 zorder=4.7, shrinkA=0, shrinkB=0))
    for kk in np.linspace(len(bundle) * 0.35, len(bundle) - 18, 4).astype(int):    # boutons on the way
        ax.add_patch(Circle(tuple(bundle[kk]), 0.009, fc=S.GC, ec="white", lw=0.4, zorder=4.8))

    # ---------------------------------------------------------------- Schaffer collaterals: CA3 pyramidal cells -> CA1 stratum radiatum
    SRC, SRN, SRA = band_curve(M["ca1sr"], -0.7, 1.15, M["ca1sp"])
    src = ca3_somata[0]
    sr_pts = SRC[(SRC[:, 0] > -0.45) & (SRC[:, 0] < 0.86)][::-1]                    # from the CA3 side leftward
    ctl = np.array([src[0] + 0.24, sr_pts[0][1] + 0.12])
    tt_ = np.linspace(0, 1, 80)[:, None]
    Q = np.vstack([(1 - tt_) ** 2 * src + 2 * (1 - tt_) * tt_ * ctl + tt_ ** 2 * sr_pts[0], sr_pts])
    ax.plot(Q[:-10, 0], Q[:-10, 1], c=SC_C, lw=1.6, zorder=5.2, solid_capstyle="round")
    ax.add_patch(FancyArrowPatch(tuple(Q[-12]), tuple(Q[-1]), arrowstyle="-|>", mutation_scale=10, lw=1.6, color=SC_C, zorder=5.2,
                                 shrinkA=0, shrinkB=0))

    # ---------------------------------------------------------------- entorhinal inputs: ECII to the dentate (LECII outer, MECII
    # middle molecular layer), ECIII to CA1's stratum lacunosum-moleculare
    OMLC = band_line(M["oml"])
    MMLC = band_line(M["mml"])

    def fiber(Cc, color, lw, label, y_lab, s_in):
        ok = np.isfinite(Cc[:, 0])
        idx = np.flatnonzero(ok)
        up_ = Cc[idx[(ARC[idx] > 0.12) & (ARC[idx] < s_cr)]]
        lo_ = Cc[idx[(ARC[idx] > s_cr) & (ARC[idx] < ARC[-1] - 0.05)]]
        entry = Cc[idx[np.argmin(np.abs(ARC[idx] - s_in))]]
        for part in (up_[::-1], lo_):
            ax.plot(part[:-6, 0], part[:-6, 1], c=color, lw=lw, zorder=5.5, solid_capstyle="round")
            ax.add_patch(FancyArrowPatch(tuple(part[-8]), tuple(part[-1]), arrowstyle="-|>", mutation_scale=9, lw=lw, color=color,
                                         zorder=5.5, shrinkA=0, shrinkB=0))
        srcp = np.array([XS[0] + 0.03, y_lab])
        ax.plot([srcp[0] + 0.15, entry[0]], [srcp[1], entry[1]], c=color, lw=lw, zorder=5.5, solid_capstyle="round")
        ax.text(srcp[0], srcp[1], label, ha="left", va="center", fontsize=S.NOTE - 0.5, fontweight="bold", color=color, zorder=9,
                bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=color, lw=1.0))

    fiber(OMLC, S.INK, 1.35, "LECII", 2.40, s_cr - 0.1)
    fiber(MMLC, "#5D6672", 1.35, "MECII", 2.76, s_cr + 0.1)
    SLMC, _n, _a = band_curve(M["ca1slm"], -0.72, 0.7, M["ca1sr"])
    entry3 = SLMC[0]
    src3 = np.array([XS[0] + 0.03, 2.1])
    ax.plot([src3[0] + 0.17, entry3[0]], [src3[1], entry3[1]], c=EC3_C, lw=1.35, zorder=5.5, solid_capstyle="round")
    ax.plot(SLMC[:-8, 0], SLMC[:-8, 1], c=EC3_C, lw=1.35, zorder=5.5, solid_capstyle="round")
    ax.add_patch(FancyArrowPatch(tuple(SLMC[-10]), tuple(SLMC[-1]), arrowstyle="-|>", mutation_scale=9, lw=1.35, color=EC3_C, zorder=5.5,
                                 shrinkA=0, shrinkB=0))
    ax.text(src3[0], src3[1], "ECIII", ha="left", va="center", fontsize=S.NOTE - 0.5, fontweight="bold", color=EC3_C, zorder=9,
            bbox=dict(boxstyle="round,pad=0.18", fc="white", ec=EC3_C, lw=1.0))

    # ---------------------------------------------------------------- the probe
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
    ax.text(-1.0, 1.6, "CA1", fontsize=S.NOTE + 0.5, fontweight="bold", color=S.PYR, va="center")
    ax.text(1.13, 2.95, "CA3", fontsize=S.NOTE + 0.5, fontweight="bold", color="#5B6778", va="center", ha="center")
    hl = to_xy(np.argwhere(M["hil"]))
    hl = hl[(hl[:, 0] > -0.36) & (hl[:, 0] < -0.2)]
    ax.text(-0.27, float(np.median(hl[:, 1])) + 0.01, "Hilus", fontsize=S.NOTE, fontweight="bold", color=S.REGION["Hilus"], va="center",
            ha="center", zorder=13, bbox=dict(boxstyle="round,pad=0.12", fc="white", ec=S.REGION["Hilus"], lw=0.8, alpha=0.95))
    ax.text(-1.02, 2.6, "DG", fontsize=S.NOTE + 0.5, fontweight="bold", color=S.GC, va="center", ha="center")
    ax.text(1.02, 2.42, "Schaffer\ncollaterals", fontsize=9.5, color=SC_C, fontweight="bold", ha="left", va="center",
            zorder=12, linespacing=1.0)
    ax.text(SLMC[-1][0] - 0.02, SLMC[-1][1] + 0.035, "to SLM", fontsize=9.5, color=EC3_C, fontweight="bold", ha="left", va="top",
            zorder=12)
    ax.text(0.66, 2.7, "mossy fibers", fontsize=S.NOTE - 1, color=S.GC, fontweight="bold", ha="center", va="top", rotation=-17,
            zorder=12)
    tgt = min((q for q, n_ in ko_axon if q[1] > 2.45), key=lambda q: abs(q[0] - 0.3))
    ax.annotate("PTEN KO granule cells", xy=tuple(tgt), xytext=(0.1, 2.965), fontsize=S.NOTE - 0.5, color=KO_C,
                fontweight="bold", ha="left", va="center", zorder=12,
                arrowprops=dict(arrowstyle="-", color=KO_C, lw=0.9, shrinkA=1, shrinkB=2))
    ax.text(-0.62, 2.945, "granule cells", fontsize=S.NOTE - 1, color=S.GC, fontweight="bold", ha="left", va="center", zorder=12)
    S.save(fig, os.path.join(OUTDIR, "I_dg10.png"))
    print("I_dg10: %.2f x %.2f in; CA1 pyramidal cells %d; KO cells %d (%d lower blade)" % (
        W, H, n_pyr1, len(ko_s), sum(1 for s_ in ko_s if s_ > s_cr)))
