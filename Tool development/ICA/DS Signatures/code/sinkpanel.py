"""The quality check's sink panel ("DS1, DS2 without DS3"), shared by sig10 and ks7: per-type mean sink at the peak,
noise floors, per-blade centroids, the separation index on the events' sink-profile overlap, the Sextant layer strip."""
import numpy as np
from scipy.ndimage import gaussian_filter1d

import sigcommon as C
from sig5_figure import LAYER_C, PLAIN

TAPER = 100.0
INK, MUTE, HAIR = "#1A1A1A", "#6B6B6B", "#C9C9C9"
COLS = {1: "#0072B2", 2: "#D55E00", 3: "#009E73"}      # the quality check's colors


def mol_rows(r, side):
    """sig8: the molecular-layer contacts of one blade, where each event's sink is looked for."""
    lm = r.landmarks
    rows = np.arange(64)
    v = r.v(rows, side)
    sel = ((rows <= lm["GU"]) if side == "upper" else (rows >= lm["GL"])) & (v > 0.15) & (v < 2.8)
    return rows[sel & np.isin(rows, C.dentate_rows(r)[1:-1])]


def split_row(r):
    return (r.landmarks["GU"] + r.landmarks["GL"]) / 2.0


def taper_weights(r):
    """Per event and contact: exp(-(d / TAPER)^4), d = distance from that event's deepest sink on the contact's blade."""
    X0 = gaussian_filter1d(C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows)), 0.8, axis=1, mode="nearest")
    rows = np.arange(64)
    sp = split_row(r)
    W = np.ones((r.n, 64))
    for side in ("upper", "lower"):
        mol = mol_rows(r, side)
        half = rows <= sp if side == "upper" else rows > sp
        for e in range(r.n):
            pk = mol[int(np.argmax(-X0[e, mol]))]
            W[e, half] = np.exp(-((np.abs(rows[half] - pk) * C.PITCH) / TAPER) ** 4)
    return W


def csd_all(r, W=None):
    X = np.moveaxis(C.dsdata.fill_bad(np.moveaxis(np.asarray(r.csd, float), 1, -1), list(r.bad_rows)), -1, 1)
    if W is not None:
        X = X * W[:, :, None]
    return X


def index_of(at0, typ, rows):
    """The quality check's separation index (DS3 out) on the Bhattacharyya overlap of the events' sink profiles."""
    keep = np.where((typ == 1) | (typ == 2))[0]
    m = typ[keep] == 1
    na, nb = int(m.sum()), int((~m).sum())
    if na < 2 or nb < 2:
        return None
    S = np.maximum(-at0[keep][:, rows], 0.0)
    S = S / np.maximum(S.sum(axis=1, keepdims=True), 1e-12)
    q = np.sqrt(S)
    W0 = np.clip(q @ q.T, 0, 1)
    np.fill_diagonal(W0, 0.0)
    Wm = W0 @ m
    saa, sab = float(m @ Wm), float((~m) @ Wm)
    sbb = float(W0.sum()) - saa - 2.0 * sab
    return 1.0 - (sab / (na * nb)) / ((saa / (na * (na - 1)) + sbb / (nb * (nb - 1))) / 2.0)


def sinks(r, typ, X):
    """Mean sink +- s.e.m. per type (DS3 out), noise floors, per-blade centroids above the floor."""
    rows = C.dentate_rows(r)
    tm = np.asarray(r.t_ms, float)
    at0 = X[:, :, np.abs(tm) <= 3.0].mean(axis=2)
    base = np.abs(tm) > 30
    b0, b1 = r.band
    sp = split_row(r)
    dep = (rows - sp) * C.PITCH
    o = dict(dep=dep, band=((b0 - 0.5 - sp) * C.PITCH, (b1 + 0.5 - sp) * C.PITCH), sink={}, se={}, floor={}, cen={},
             n={q: int((typ == q).sum()) for q in (1, 2, 3)}, index=index_of(at0, typ, rows))
    for c in (1, 2):
        k = int((typ == c).sum())
        if k == 0:
            continue
        mu = at0[typ == c][:, rows].mean(axis=0)
        o["sink"][c] = np.maximum(-mu, 0.0)
        o["se"][c] = at0[typ == c][:, rows].std(axis=0) / np.sqrt(k) if k > 1 else np.zeros(rows.size)
        o["floor"][c] = float(np.percentile(np.abs(X[typ == c][:, b0:b1 + 1, :].mean(axis=0)[:, base]), 99))
        cs = []
        for blade in (rows <= sp, rows > sp):
            w = np.maximum(o["sink"][c][blade] - o["floor"][c], 0.0)
            cs.append(float((w * dep[blade]).sum() / w.sum()) if w.sum() > 0 else None)
        o["cen"][c] = cs
    o["out"] = [None, None]
    if 1 in o["cen"] and 2 in o["cen"]:
        for b, sg in ((0, -1), (1, 1)):     # outward = up on the upper blade, down on the lower
            a1, a2 = o["cen"][1][b], o["cen"][2][b]
            o["out"][b] = None if a1 is None or a2 is None else sg * (a1 - a2)
    return o


def top_of(I):
    return max([float(np.nanmax(I["sink"][c] + I["se"][c])) for c in I["sink"]] or [1.0])


def draw(ax, I, top):
    for c in sorted(I["sink"], reverse=True):
        col = COLS[c]
        sk, se = I["sink"][c] / top, I["se"][c] / top
        ax.fill_betweenx(I["dep"], np.maximum(sk - se, 0), sk + se, color=col, alpha=0.25, lw=0)
        ax.plot(sk, I["dep"], color=col, lw=1.3)
        ax.axvline(I["floor"][c] / top, color=col, lw=0.7, ls=(0, (2, 2)))
        x0 = 1.16 if c == 1 else 1.02
        for y in I["cen"][c]:
            if y is not None:
                ax.plot([x0, x0 + 0.12], [y, y], color=col, lw=2.0, solid_capstyle="butt", clip_on=False)
    for y in I["band"]:
        ax.axhline(y, color=INK, lw=0.6, ls=(0, (4, 2)), alpha=0.7)
    ax.set_xlim(0, 1.05)
    ax.set_ylim(I["dep"][-1] + 10, I["dep"][0] - 10)
    ax.set_xticks([0])
    ax.set_xlabel("DS1, DS2 without DS3", fontsize=7.5)


def layer_strip(ax, r, I):
    L = C.layers_of(r)
    rows = C.dentate_rows(r)
    sp = split_row(r)
    runs, s = [], rows[0]
    for i in list(rows[1:]) + [None]:
        if i is None or L[i] != L[s]:
            e = (i - 1) if i is not None else rows[-1]
            runs.append((s, e, L[s])); s = i
    for a, b, l in runs:
        key = next((k for k in LAYER_C if k in l), None)
        y0, y1 = (a - 0.5 - sp) * C.PITCH, (b + 0.5 - sp) * C.PITCH
        ax.axhspan(y0, y1, color=LAYER_C.get(key, "#F2F2F2"), lw=0)
        if b - a >= 1:
            ax.text(0.5, (y0 + y1) / 2, PLAIN.get(l, l), ha="center", va="center", fontsize=6, color=INK)
    ax.set_xlim(0, 1)
    ax.set_ylim(I["dep"][-1] + 10, I["dep"][0] - 10)
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.set_ylabel("depth (um), 0 = midway between\nthe granule-layer sources", fontsize=7)


def words(I):
    f = lambda v: "n/a" if v is None else "%.2f" % v
    s = "DS1 %d, DS2 %d (DS3 %d out)\nseparation %s" % (I["n"][1], I["n"][2], I["n"][3], f(I["index"]))
    if any(v is not None for v in I["out"]):
        s += "\nDS1 sink outward of DS2:\n" + ", ".join(
            "%s %s" % (nm, "n/a" if v is None else "%+.0f um" % v) for nm, v in zip(("upper", "lower"), I["out"]))
    return s
