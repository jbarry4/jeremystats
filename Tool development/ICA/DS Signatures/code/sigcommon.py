"""Shared pieces for the DS signature work: the battery, old types, CSD, the depth axes (Sextant layers and the battery's
DS-sink landmarks), and a cleaned-up per-recording spatial ICA."""
import json
import os
import sys
import warnings

warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
from scipy.ndimage import gaussian_filter1d  # noqa: E402
from sklearn.decomposition import PCA, FastICA  # noqa: E402

BAT = r"C:\Users\Z390\Desktop\DS_PTEN_figures_2026-11-16\battery"
sys.path.insert(0, BAT)
import dsdata  # noqa: E402

SX = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\app\web\seahorse\sextant"
PITCH = 20.0
TEMPL = ["m26", "m61"]
TARGETS = ["m2", "m21", "m22", "m59", "m60"]
R = dsdata.by_lab(dsdata.load("v6"))


def old_clf(r):
    if r.winner is not None:
        return "winner"
    ks = [k for k in dsdata.CLASSIFIERS if r.has(k) and r.si(k) is not None]
    return max(ks, key=r.si)


def old_types(r):
    c = old_clf(r)
    t = np.asarray(r.types(c), int)
    s = (r.ds3w.get(c) or {}).get("score")
    if s is not None:
        s = np.asarray(s, float)
        t = np.where(np.isfinite(s) & (np.abs(s) <= 0.5), 3, t)
    return t


def csd_rows(V, axis=0):
    V = np.moveaxis(np.asarray(V, float), axis, 0)
    C = np.full_like(V, np.nan)
    C[1:-1] = -(V[:-2] - 2.0 * V[1:-1] + V[2:])
    C[0], C[-1] = C[1], C[-2]
    return np.moveaxis(C, 0, axis)


SX_LOCAL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "sextant")


def layers_of(r):
    """Sextant's layers for the recording: Seahorse's placement, else one made here (m6: sext_m6.py)."""
    p = os.path.join(SX, str(r.gid) + ".json")
    if not os.path.exists(p):
        p = os.path.join(SX_LOCAL, str(r.gid) + ".json")
    return json.load(open(p))["answer"]["layers"]


def sextant_x(r):
    """Per side (upper / lower, split at the granule cell layer), each contact's position outward from the granule layer
    in Sextant's layers: granule layer -1..0, inner molecular 0-1, middle 1-2, outer 2-3, then up to one layer beyond."""
    L = layers_of(r)
    n = len(L)
    runs, s = [], 0
    for i in range(1, n + 1):
        if i == n or L[i] != L[s]:
            runs.append([s, i - 1, L[s]]); s = i
    g = [k for k, (a, b, l) in enumerate(runs) if l.startswith("gcl")]
    gu, gl = g[0], g[-1]
    xs = {"upper": np.full(n, np.nan), "lower": np.full(n, np.nan)}
    order = {"iml": 0, "mml": 1, "oml": 2}
    for side, gk, step in (("upper", gu, -1), ("lower", gl, 1)):
        a, b, _ = runs[gk]
        for i in range(a, b + 1):
            f = (i - a + 0.5) / (b - a + 1)
            xs[side][i] = -(1 - f) if side == "upper" else -f
        k = gk + step
        last, scale = 0.0, []
        while 0 <= k < len(runs):
            a, b, l = runs[k]
            key = l[:3]
            if key not in order:
                break
            base = order[key]
            for i in range(a, b + 1):
                j = (b - i) if side == "upper" else (i - a)
                xs[side][i] = base + (j + 0.5) / (b - a + 1)
            scale.append(b - a + 1)
            last = base + 1
            k += step
            if key == "oml":
                break
        per = np.mean(scale) if scale else 3.0
        fin = [i for i in range(n) if np.isfinite(xs[side][i])]
        edge = min(fin) if side == "upper" else max(fin)
        for j in range(1, int(round(per)) + 1):
            i = edge - j if side == "upper" else edge + j
            if 0 <= i < n and not np.isfinite(xs["upper"][i]) and not np.isfinite(xs["lower"][i]):
                xs[side][i] = last + j / per
    return xs


def sinks_x(r):
    """The battery's landmark axis (dsdata r.v): 0 at the granule-layer source, 1 at the blade's main DS sink."""
    n = len(r.contacts)
    rows = np.arange(n)
    k = r.landmarks
    vu, vl = r.v(rows, "upper"), r.v(rows, "lower")
    xs = {"upper": np.where((rows <= k["GU"] + 1) & (vu >= -0.5) & (vu <= 2.6), vu, np.nan),
          "lower": np.where((rows >= k["GL"] - 1) & (vl >= -0.5) & (vl <= 2.6), vl, np.nan)}
    return xs


ALIGN = {"sextant": sextant_x, "sinks": sinks_x}
GRID = {"sextant": np.round(np.arange(-1.0, 4.001, 0.05), 3), "sinks": np.round(np.arange(-0.5, 2.6001, 0.025), 3)}


def to_grid(prof, xs, grid):
    out = []
    for side in ("upper", "lower"):
        m = np.isfinite(xs[side]) & np.isfinite(prof)
        x, y = xs[side][m], prof[m]
        o = np.argsort(x)
        out.append(np.interp(grid, x[o], y[o], left=np.nan, right=np.nan) if m.sum() >= 3 else np.full(grid.size, np.nan))
    return np.r_[out[0], out[1]]


def dentate_rows(r, pad=6):
    xs = sextant_x(r)
    fin = np.where(np.isfinite(xs["upper"]) | np.isfinite(xs["lower"]))[0]
    lo, hi = max(1, fin.min() - pad), min(62, fin.max() + pad)
    return np.arange(lo, hi + 1)


def spiky(m, rows):
    """A component whose CSD map puts more than half its energy on 2 neighbouring contacts is a contact artifact."""
    e = m[rows] ** 2
    if e.sum() <= 0:
        return True
    two = np.convolve(e, [1, 1], mode="valid").max()
    return two / e.sum() > 0.5


def ica_rec(r, half_ms=20.0, smooth=0.8, seed=0, events=None, kmax=10):
    """Spatial ICA of one recording's DS windows: LFP (battery, 5-100 Hz), bad contacts filled, a light Gaussian smoothing
    across contacts (sigma 0.8 contact) that kills single-contact noise, dentate rows +-6 contacts, +-20 ms.
    Returns maps (64 x K, LFP), CSD maps, per-event activation at the peak (+-3 ms), and flags."""
    bad = list(r.bad_rows)
    lfp = dsdata.fill_bad(np.asarray(r.lfp, float), bad)
    if smooth:
        lfp = gaussian_filter1d(lfp, smooth, axis=1, mode="nearest")
    rows = dentate_rows(r)
    tm = np.asarray(r.t_ms, float)
    tw = np.abs(tm) <= half_ms
    pk = np.abs(tm) <= 3
    sel = np.arange(r.n) if events is None else np.asarray(events)
    Z = np.concatenate([lfp[i][rows][:, tw] for i in sel], axis=1).T
    p = PCA().fit(Z - Z.mean(axis=0))
    k = int(np.clip(np.searchsorted(np.cumsum(p.explained_variance_ratio_), 0.99) + 1, 3, kmax))
    ica = FastICA(n_components=k, whiten="unit-variance", max_iter=5000, tol=1e-6, random_state=seed).fit(Z)
    A = np.zeros((64, k))
    A[rows] = ica.mixing_
    act_all = np.stack([ica.transform(lfp[i][rows][:, tw].T).T for i in range(r.n)])     # n x K x T
    act = act_all[:, :, pk[tw]].mean(axis=2)
    sgn = np.sign(act.mean(axis=0)); sgn[sgn == 0] = 1
    act, A, act_all = act * sgn, A * sgn, act_all * sgn[None, :, None]
    C = csd_rows(A)
    C[:rows[0] + 1] = 0; C[rows[-1]:] = 0
    spk = np.array([spiky(C[:, j], rows[1:-1]) for j in range(k)])
    # each component's size in CSD units on the dentate rows (so activations compare across components)
    size = np.sqrt((C[rows[1:-1]] ** 2).sum(axis=0))
    return dict(K=k, A=A, C=C, act=act, act_all=act_all, spiky=spk, size=size, rows=rows, ica=ica, tw=tw)
