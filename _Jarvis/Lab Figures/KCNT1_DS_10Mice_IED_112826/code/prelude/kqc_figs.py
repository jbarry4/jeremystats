"""What the KCNT1 classification pages (kqc.py) need from the PTEN deep-round figure module (deep_figs.py), without
its PTEN files: the deep-round pickles of one room version (KV), the house style, and the mean-DS drawing, at the H3's
20 um per contact (deep_figs.py drew 50 um).

Run from the folder that holds deep_v<KV>.pkl, deep_full_v<KV>.pkl and the other deep-round pickles.
"""
import os
import pickle
import sys
import warnings

warnings.filterwarnings("ignore")
APP = os.environ.get("JAPP", "/gpfs2/scratch/sakhava1/kcnt1_n10/app")
sys.path.insert(0, APP)
HERE = os.path.dirname(os.path.abspath(__file__))
DEEP = os.environ.get("KDEEP", HERE)
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
from backend import joefigs as JG  # noqa: E402
import deep_stats2 as D2  # noqa: E402

plt = JG._plt()
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

KV = os.environ.get("KV", "1")
recs = pickle.load(open(os.path.join(DEEP, "deep_v%s.pkl" % KV), "rb"))
full = pickle.load(open(os.path.join(DEEP, "deep_full_v%s.pkl" % KV), "rb"))
SP = 20.0                      # um per contact, Cambridge H3
W = 183.0
INK, MUTE, HAIR = "#1A1A1A", "#6B6B6B", "#C9C9C9"
C_DS1, C_DS2, C_DS3 = "#0072B2", "#D55E00", "#009E73"
GENO_COL = {"WT": "#8A8A8A", "Het": "#E08A1E", "Hom": "#6A3D9A"}   # the KCNT1 poster's genotype colors
CSD_CMAP = LinearSegmentedColormap.from_list("csd", ["#0B3C7A", "#2F79B9", "#A9CCE6", "#FAFAFA", "#F0B49A", "#CC4B37", "#7A0F1C"])
FS, FS_S, FS_L = 6.5, 5.5, 8.0
GENO = {}


def col_of(d):
    return GENO_COL.get(GENO.get(d["lab"]), INK)


def ax_mm(fig, H, x, y, w, h, **kw):
    return JG._ax(fig, x, y, w, h, H, W, **kw)


def letter(fig, H, x, y, s):
    JG._letter(fig, x, y, s, H, W)


def bare(ax):
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks([])
    ax.set_yticks([])


def window(d, half=18):
    """The recording's mean DS (CSD, LFP) on rows centred between its two blade sinks: (csd, lfp, s1, s2) with rows
    -half..half about the middle."""
    F = full[d["gid"]]
    g = D2.geometry(d, F)
    if g is None:
        na = F["nums_all"]
        a, b = na.index(d["ns"][0]), na.index(d["ns"][-1])
        s1 = s2 = (a + b) // 2
    else:
        s1, s2, _ = g
    mid = int(round((s1 + s2) / 2.0))
    rows = np.arange(mid - half, mid + half + 1)
    n_r = F["csd_mean"].shape[0]
    ok = (rows >= 0) & (rows < n_r)
    csd = np.full((rows.size, F["csd_mean"].shape[1]), np.nan)
    csd[ok] = F["csd_mean"][rows[ok]]
    nl = F["nums_lfp"]
    lfp = np.full_like(csd, np.nan)
    for i, r in enumerate(rows):
        if 0 <= r < n_r and F["nums_all"][r] in nl:
            lfp[i] = F["lfp_mean"][nl.index(F["nums_all"][r])]
    return csd, lfp, s1 - mid, s2 - mid


def draw_ds(ax, d, half=18, t_lim=25.0, traces=True, lw=0.3, every=2):
    csd, lfp, a, b = window(d, half)
    tt = full[d["gid"]]["tt"]
    v = np.nanpercentile(np.abs(csd[:, np.abs(tt) <= t_lim]), 99.7)
    ax.set_facecolor("#EDEDED")
    ax.imshow(csd, aspect="auto", cmap=CSD_CMAP, vmin=-v, vmax=v, interpolation="bicubic",
              extent=[tt[0], tt[-1], (half + 0.5) * SP, -(half + 0.5) * SP])
    if traces and np.isfinite(lfp).any():
        sc = 2.2 * SP / np.nanmax(np.abs(lfp))
        for i in range(0, lfp.shape[0], every):
            if np.isfinite(lfp[i]).all():
                ax.plot(tt, (i - half) * SP - lfp[i] * sc, color=INK, lw=lw, alpha=0.75, solid_capstyle="round")
    ax.set_xlim(-t_lim, t_lim)
    ax.set_ylim((half + 0.5) * SP, -(half + 0.5) * SP)
    return a * SP, b * SP
