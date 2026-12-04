"""One review image per IED candidate, and contact sheets for sorting them by eye.

  python render.py <data folder with <lab>.npz/.json> <review folder>

Per candidate (img/<lab>_<n>.png): a, CSD down the shank -100 to +100 ms (sinks blue), 1-300 Hz LFP traces over it, bad
contacts filled from their neighbours (contact 43 for its gain fault, 59 dead); b, the measured contact -300 to +300 ms with
its 240-420 Hz power under it; c, 3 s of the measured contact around the event.
"""
import json
import os
import sys

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

SRC, OUT = sys.argv[1], sys.argv[2]
IMG = os.path.join(OUT, "img")
os.makedirs(IMG, exist_ok=True)
plt.rcParams.update({"font.family": "Arial", "font.size": 7, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.linewidth": 0.6})
CMAP = LinearSegmentedColormap.from_list("csd", ["#0B3C7A", "#2F79B9", "#A9CCE6", "#FAFAFA", "#F0B49A", "#CC4B37", "#7A0F1C"])
INK, SOFT = "#1d2433", "#5a6273"
SP_UM = 20.0


def fill_bad(L, bad):
    L = L.astype(np.float64).copy()
    good = [i for i in range(L.shape[0]) if (i + 1) not in bad and np.any(L[i])]
    for b in bad:
        i = b - 1
        if 0 <= i < L.shape[0]:
            lo = max([g for g in good if g < i], default=None)
            hi = min([g for g in good if g > i], default=None)
            if lo is not None and hi is not None:
                L[i] = L[lo] + (L[hi] - L[lo]) * (i - lo) / (hi - lo)
            elif lo is not None or hi is not None:
                L[i] = L[lo if lo is not None else hi]
    return L


def csd(L):
    C = np.zeros_like(L)
    C[1:-1] = -(L[:-2] - 2 * L[1:-1] + L[2:]) / (SP_UM ** 2)
    # three-contact smoothing in depth, as Jarvis's operator does before showing it
    K = np.array([0.25, 0.5, 0.25])
    return np.apply_along_axis(lambda v: np.convolve(v, K, mode="same"), 0, C)


all_cards = []
for f in sorted(os.listdir(SRC)):
    if not f.endswith(".json"):
        continue
    meta = json.load(open(os.path.join(SRC, f)))
    lab = meta["lab"]
    Z = np.load(os.path.join(SRC, lab + ".npz"))
    lfp, hf, ctx = Z["lfp"], Z["hf"], Z["ctx"]
    F2, W = meta["fs_out"], meta["window_s"]
    t = (np.arange(lfp.shape[2]) - lfp.shape[2] // 2) / F2 * 1000.0
    lo = max(1, min(meta["band"]) - 12)
    hi = min(64, max(meta["band"]) + 12)
    for i, p in enumerate(meta["pick"]):
        L = fill_bad(lfp[i], set(meta["bad"]))
        C = csd(L)[lo - 1:hi]
        w = np.abs(t) <= 100
        v = np.nanpercentile(np.abs(C[:, w]), 99) or 1.0
        fig = plt.figure(figsize=(7.2, 3.3), dpi=110)
        ax = fig.add_axes([0.07, 0.12, 0.34, 0.78])
        ax.imshow(C[:, w], aspect="auto", cmap=CMAP, vmin=-v, vmax=v, extent=[-100, 100, hi + 0.5, lo - 0.5], interpolation="bilinear")
        Lw = L[lo - 1:hi][:, w]
        sc = 1.8 / max(1e-9, np.nanpercentile(np.abs(Lw), 99.5))
        for j in range(0, hi - lo + 1, 2):
            ax.plot(t[w], lo + j - Lw[j] * sc, color=INK, lw=0.35, alpha=0.75)
        ax.axhline(meta["loud"], color="#e08a1e", lw=0.6, ls=(0, (2, 2)))
        for b in meta["bad"]:
            if lo <= b <= hi:
                ax.text(101, b, "bad", fontsize=5, color=SOFT, va="center")
        ax.set_xlabel("ms from the peak")
        ax.set_ylabel("contact (1 = top)")
        ax.set_title("CSD and LFP down the shank (orange: measured contact)", fontsize=7, loc="left")
        ax2 = fig.add_axes([0.5, 0.56, 0.47, 0.34])
        y = L[meta["loud"] - 1]
        ax2.plot(t, y, color=INK, lw=0.7)
        ax2.axvline(0, color=SOFT, lw=0.4, ls=(0, (2, 2)))
        ax2.set_xlim(-300, 300)
        ax2.set_ylabel("µV")
        ax2.set_title("contact %d, 1-300 Hz; fast power (240-420 Hz) below" % meta["loud"], fontsize=7, loc="left")
        ax2b = ax2.twinx()
        ax2b.fill_between(t, 0, hf[i], color="#8e44ad", alpha=0.35, lw=0)
        ax2b.set_ylim(0, max(1e-9, hf[i].max()) * 3)
        ax2b.set_yticks([])
        ax2b.spines["right"].set_visible(False)
        ax3 = fig.add_axes([0.5, 0.12, 0.47, 0.3])
        tc = (np.arange(ctx.shape[1]) - ctx.shape[1] // 2) / 1000.0
        ax3.plot(tc, ctx[i], color=INK, lw=0.4)
        ax3.axvspan(-0.3, 0.3, color="#e08a1e", alpha=0.12, lw=0)
        ax3.set_xlim(-1.5, 1.5)
        ax3.set_xlabel("s from the peak (shaded: the window above)")
        ax3.set_ylabel("µV")
        name = "%s_%03d.png" % (lab, i)
        fig.savefig(os.path.join(IMG, name))
        plt.close(fig)
        card = {k: p.get(k) for k in ("t_peak", "source", "origin", "why", "rc_class", "rc_amp", "rc_hf", "rc_hw", "amp", "amp_sd", "hf_db",
                                     "hw", "score", "z_amp", "z_hf_db", "z_spread", "z_after_wave", "near_lock_ms", "sign", "spread",
                                     "after_wave")}
        card.update({"id": "%s_%03d" % (lab, i), "lab": lab, "img": "img/" + name})
        # the CSD numbers the sorting uses: where the deepest sink and the strongest source sit at the peak, and how much of
        # the shank carries a sink there
        k0 = int(np.argmin(np.abs(t)))
        col = csd(L)[:, k0 - 2:k0 + 3].mean(1)
        card["sink_contact"] = int(np.argmin(col[lo - 1:hi]) + lo)
        card["source_contact"] = int(np.argmax(col[lo - 1:hi]) + lo)
        card["sink_spread"] = int(np.sum(col[lo - 1:hi] < 0.3 * col[lo - 1:hi].min()))
        all_cards.append(card)
    print(lab, len(meta["pick"]), "images", flush=True)
json.dump(all_cards, open(os.path.join(OUT, "cards_raw.json"), "w"), indent=0, default=float)
