"""One image per WT event from wt_check.py, for judging artifacts: the whole shank, not just the DS band.

  python wt_render.py <review folder>      (writes <review folder>/wt_check/img/<lab>_<nn>.png)

a, CSD over the DS band +-12 contacts -100 to +100 ms (sinks blue) with the LFP over it, as on the review cards; b, all 64
contacts -100 to +100 ms, one trace each, red where the raw samples touched the amplifier's rail within +-100 ms; c, the
measured contact -300 to +300 ms with its 240-420 Hz power (purple); d, 3 s of the measured contact.
"""
import json
import os
import sys

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from shape_extra import csd, fill_bad  # noqa: E402

REV = sys.argv[1]
IMG = os.path.join(REV, "wt_check", "img")
os.makedirs(IMG, exist_ok=True)
plt.rcParams.update({"font.family": "Arial", "font.size": 7, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.linewidth": 0.6})
CMAP = LinearSegmentedColormap.from_list("csd", ["#0B3C7A", "#2F79B9", "#A9CCE6", "#FAFAFA", "#F0B49A", "#CC4B37", "#7A0F1C"])
INK, SOFT, RED = "#1d2433", "#5a6273", "#c0392b"


def card(L, hf, ctx, clipf, meta, path, title):
    L = fill_bad(L, set(meta["bad"]))
    n = L.shape[1]
    t = (np.arange(n) - n // 2) / 2.0
    lo = max(1, min(meta["band"]) - 12)
    hi = min(64, max(meta["band"]) + 12)
    C = csd(L)[lo - 1:hi]
    w = np.abs(t) <= 100
    v = np.nanpercentile(np.abs(C[:, w]), 99) or 1.0
    fig = plt.figure(figsize=(9.6, 3.6), dpi=110)
    fig.suptitle(title, x=0.01, ha="left", fontsize=8, color=INK)
    ax = fig.add_axes([0.05, 0.12, 0.25, 0.74])
    ax.imshow(C[:, w], aspect="auto", cmap=CMAP, vmin=-v, vmax=v, extent=[-100, 100, hi + 0.5, lo - 0.5], interpolation="bilinear")
    Lw = L[lo - 1:hi][:, w]
    sc = 1.8 / max(1e-9, np.nanpercentile(np.abs(Lw), 99.5))
    for j in range(0, hi - lo + 1, 2):
        ax.plot(t[w], lo + j - Lw[j] * sc, color=INK, lw=0.35, alpha=0.75)
    ax.axhline(meta["loud"], color="#e08a1e", lw=0.6, ls=(0, (2, 2)))
    ax.set_xlabel("ms from the peak")
    ax.set_ylabel("contact (1 = top)")
    ax.set_title("a  CSD, DS band +-12 contacts", fontsize=7, loc="left")
    axb = fig.add_axes([0.35, 0.12, 0.2, 0.74])
    base = np.median(L[:, :300], axis=1, keepdims=True)
    D = (L - base)[:, w]
    scb = 1.6 / max(1e-9, np.nanpercentile(np.abs(D), 99.5))
    for c in range(64):
        axb.plot(t[w], c + 1 - D[c] * scb, color=RED if clipf[c] > 0 else INK, lw=0.4 if clipf[c] <= 0 else 0.7)
    axb.axhspan(min(meta["band"]) - 0.5, max(meta["band"]) + 0.5, color="#e08a1e", alpha=0.08, lw=0)
    axb.set_ylim(65, 0)
    axb.set_xlim(-100, 100)
    axb.set_xlabel("ms from the peak")
    axb.set_title("b  all 64 contacts (red: hit the rail; shade: DS band)", fontsize=7, loc="left")
    ax2 = fig.add_axes([0.62, 0.56, 0.36, 0.3])
    y = L[meta["loud"] - 1]
    ax2.plot(t, y, color=INK, lw=0.7)
    ax2.axhline(meta["rail_uv"], color=RED, lw=0.4, ls=(0, (1, 2)))
    ax2.axhline(-meta["rail_uv"], color=RED, lw=0.4, ls=(0, (1, 2)))
    ax2.set_xlim(-300, 300)
    ax2.set_ylabel("µV")
    ax2.set_title("c  contact %d, 1-300 Hz; fast power below (purple); dotted: rail" % meta["loud"], fontsize=7, loc="left")
    ax2b = ax2.twinx()
    ax2b.fill_between(t, 0, hf, color="#8e44ad", alpha=0.35, lw=0)
    ax2b.set_ylim(0, max(1e-9, hf.max()) * 3)
    ax2b.set_yticks([])
    ax2b.spines["right"].set_visible(False)
    ax3 = fig.add_axes([0.62, 0.12, 0.36, 0.3])
    tc = (np.arange(ctx.shape[0]) - ctx.shape[0] // 2) / 1000.0
    ax3.plot(tc, ctx, color=INK, lw=0.4)
    ax3.axvspan(-0.3, 0.3, color="#e08a1e", alpha=0.12, lw=0)
    ax3.set_xlim(-1.5, 1.5)
    ax3.set_xlabel("s from the peak")
    ax3.set_ylabel("µV")
    ax3.set_title("d  3 s of context", fontsize=7, loc="left")
    fig.savefig(path)
    plt.close(fig)


rows = {r["id"]: r for r in json.load(open(os.path.join(HERE, "wt_data", "wt_table.json")))}
for lab in ("m526", "m1619"):
    meta = json.load(open(os.path.join(HERE, "wt_data", lab + ".json")))
    Z0 = np.load(os.path.join(HERE, "wt_data", lab + ".npz"))
    Z = {k: Z0[k] for k in Z0.files}
    for i, p in enumerate(meta["pick"]):
        r = rows["%s_%02d" % (lab, i)]
        title = "%s  %s  t = %.3f s   Root Canal: %.0f µV, %.1f dB, %.1f ms   (%s)" % (
            lab, r["grp"], p["t_peak"], p["rc_amp"], p["rc_hf"], p["rc_hw"], "old: %s, new: %s" % (p["old"], p["new"]))
        card(Z["lfp"][i], Z["hf"][i], Z["ctx"][i], Z["clip_frac"][i], meta, os.path.join(IMG, "%s_%02d.png" % (lab, i)), title)
    print(lab, len(meta["pick"]), "images")
