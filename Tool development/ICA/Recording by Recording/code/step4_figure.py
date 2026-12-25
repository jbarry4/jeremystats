"""STEP 4. One page per recording: the probe and the DS1/DS2 separation at the top (the Sextant page, as made 2026-11-28),
then the ICA.   python step4_figure.py m28 m1604
"""
import json
import os
import sys

import fitz
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.gridspec import GridSpec  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "out")
os.makedirs(OUT, exist_ok=True)
SX = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\Sextant_112826"
PAGES = {"m28": ("Sextant_PTEN_112826.pdf", 22, "PTEN m28 s2 2024-06-18 (IED+, 20% KO)"),
         "m1604": ("Sextant_KCNT1_112826.pdf", 12, "KCNT1 m1604 s2 2026-06-29 (Hom)")}
CC = {"base": "#9A9A9A", "DS1": "#1F6FEB", "DS2": "#E07B00", "DS3": "#1A9E77", "BT": "#8E44AD", "IED": "#D62728"}
ROLE_C = {"DS": "#1F6FEB", "IED-extra": "#D62728", "other": "#555555", "unstable": "#BBBBBB"}
LAYER_C = {"oml": "#F7D2BD", "mml": "#F6C9CE", "iml": "#FBE4E6", "gcl": "#D8E8C8", "hil": "#FFF1B8", "slm": "#E6E0F2"}


def shade_layers(ax, layers):
    for i, l in enumerate(layers):
        key = next((k for k in LAYER_C if k in l), None)
        if key:
            ax.axhspan(i + 0.5, i + 1.5, color=LAYER_C[key], lw=0, zorder=0)


def layer_ticks(ax, layers):
    runs, s = [], 0
    for i in range(1, 65):
        if i == 64 or layers[i] != layers[s]:
            runs.append((s, i - 1, layers[s])); s = i
    ax.set_yticks([(a + b) / 2 + 1 for a, b, _ in runs])
    ax.set_yticklabels([l.upper() for *_, l in runs], fontsize=5.5)


for lab in sys.argv[1:]:
    S = json.load(open(os.path.join(D, lab + "_ica.json")))
    Z = np.load(os.path.join(D, lab + "_ica.npz"), allow_pickle=True)
    pdf, pg, title = PAGES[lab]
    pix = fitz.open(os.path.join(SX, pdf))[pg].get_pixmap(dpi=170)
    img = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.width, pix.n)[..., :3]
    img = img[: int(img.shape[0] * 0.80)]
    A, Ac, Sm, tt = Z["A"], Z["Acsd"], Z["S_mean"], Z["tt"]
    classes = list(Z["classes"])
    layers = list(Z["layers"])
    share, ev_lab, peak = Z["share"], Z["ev_lab"], Z["peak"]
    comps = S["components"]
    K = len(comps)
    keep = [c["k"] for c in comps if c["role"] != "unstable"]
    # the component IEDs use most
    ied_k = max(keep, key=lambda k: comps[k]["share"]["IED"])

    fig = plt.figure(figsize=(17, 22))
    gs = GridSpec(5, 1, figure=fig, height_ratios=[1.25, 1.0, 1.0, 1.0, 1.0], hspace=0.32, left=0.06, right=0.98,
                  top=0.945, bottom=0.03)
    fig.suptitle("Spatial ICA, recording by recording: %s" % title, fontsize=17, fontweight="bold", x=0.04, ha="left")

    # ---- A: probe and separation (Sextant page)
    ax = fig.add_subplot(gs[0]); ax.imshow(img); ax.axis("off")
    ax.set_title("A   Probe location and DS1/DS2 separation (Sextant, 2026-11-28; the battery's winner: %s, separation "
                 "index without DS3 %.2f)" % (S["winner"], S["winner_si"]), loc="left", fontsize=11.5, fontweight="bold")

    # ---- B: reproduction + counts
    g = gs[1].subgridspec(1, 4, wspace=0.35, width_ratios=[1, 1, 1, 1.25])
    yy = np.arange(1, 65)
    for j, (M, name) in enumerate([(Z["bat_csd"], "battery (5-100 Hz)"), (Z["my_ds_csd"][:, np.isin(tt, np.round(Z["bat_tms"]).astype(int))], "this read (1-250 Hz)")]):
        a = fig.add_subplot(g[j])
        v = np.nanpercentile(np.abs(M), 98)
        a.imshow(M, aspect="auto", cmap="RdBu", vmin=-v, vmax=v, extent=[-50, 50, 64.5, 0.5])
        layer_ticks(a, layers); a.set_xlabel("ms")
        a.set_title(("B   " if j == 0 else "") + "Mean DS CSD, %s" % name, loc="left", fontsize=10, fontweight="bold" if j == 0 else None)
    a = fig.add_subplot(g[2])
    P = Z["prof"]
    shade_layers(a, layers)
    for i, (nm, c) in enumerate(zip(Z["prof_names"], ["k", CC["DS1"], CC["DS2"], CC["BT"], CC["IED"]])):
        p = P[i] / np.nanmax(np.abs(P[i]))
        a.plot(p, yy, color=c, lw=1.6 if nm in ("DS", "IED") else 1.1, label=nm)
    a.axvline(0, color="k", lw=0.5); a.set_ylim(64.5, 0.5); layer_ticks(a, layers)
    a.set_xlabel("CSD at peak (each scaled to its max; sink < 0)"); a.legend(fontsize=7, frameon=False, loc="lower left")
    a.set_title("CSD at the peak by class", loc="left", fontsize=10)
    a = fig.add_subplot(g[3]); a.axis("off")
    cnt = S["counts"]
    txt = ("Events (this read; %d drawn border\nIEDs left out of tests)\n" % S["n_drawn_left_out"] +
           "  DS1 %d   DS2 %d   DS3 %d\n  BT %d   IED %d   baseline %d\n\n" % (cnt["DS1"], cnt["DS2"], cnt["DS3"], cnt["BT"], cnt["IED"], cnt["base"]) +
           "Reproduction of the battery's mean DS CSD\n  r = %.2f over +-50 ms, r = %.2f at the peak\n\n" % (S["repro_r_whole"], S["repro_r_peak"]) +
           "Bad contacts filled: %s\n\nICA: %d components (99%% of variance),\n%d stable " % (", ".join(map(str, S["bad"])), K, sum(c["stab"] >= 0.8 for c in comps)) +
           "(map back in >= 80% of 40\nbootstrap refits, |r| >= 0.9)")
    a.text(0, 1, txt, va="top", fontsize=10, family="DejaVu Sans")

    # ---- C: component maps
    g = gs[2].subgridspec(1, K, wspace=0.12)
    for k in range(K):
        a = fig.add_subplot(g[k]); shade_layers(a, layers)
        c = comps[k]
        col = ROLE_C[c["role"]]
        m = A[:, k] / np.max(np.abs(A[:, k])); cs = Ac[:, k] / np.nanmax(np.abs(Ac[1:-1, k]))
        a.plot(m, yy, color="#888", lw=1.0, label="LFP map")
        a.fill_betweenx(yy, 0, np.minimum(cs, 0), color="#2166AC", alpha=0.7, lw=0)
        a.fill_betweenx(yy, 0, np.maximum(cs, 0), color="#B2182B", alpha=0.7, lw=0)
        a.axvline(0, color="k", lw=0.4); a.set_ylim(64.5, 0.5); a.set_xlim(-1.1, 1.1); a.set_xticks([])
        if k == 0:
            layer_ticks(a, layers)
        else:
            a.set_yticks([])
        a.set_title("%sIC%d  %s\nstability %.2f\nCSD r: DS1 %.2f, DS2 %.2f, IED %.2f" % ("C   " if k == 0 else "", k + 1,
                    c["role"] + (" (IEDs use most)" if k == ied_k else ""), c["stab"], c["r_csd_DS1"], c["r_csd_DS2"],
                    c["r_csd_IED"]), fontsize=8, loc="left", color=col, fontweight="bold" if k == ied_k else None)
    # ---- D: share heatmap + time courses
    g = gs[3].subgridspec(1, 3, wspace=0.3, width_ratios=[1.1, 1, 1])
    a = fig.add_subplot(g[0])
    H = np.array([[comps[k]["share"][c] for c in classes] for k in range(K)])
    im = a.imshow(H, cmap="magma_r", vmin=0, vmax=1, aspect="auto")
    for i in range(K):
        for j in range(len(classes)):
            a.text(j, i, "%.2f" % H[i, j], ha="center", va="center", fontsize=8, color="w" if H[i, j] > 0.5 else "k")
    a.set_xticks(range(len(classes))); a.set_xticklabels([c if c != "base" else "baseline" for c in classes])
    a.set_yticks(range(K)); a.set_yticklabels(["IC%d" % (k + 1) for k in range(K)])
    a.set_title("D   Each component's share of the event's energy (+-10 ms), mean per class", loc="left", fontsize=10, fontweight="bold")
    for j, k in enumerate([max(keep, key=lambda k: comps[k]["share"]["DS1"]), ied_k]):
        a = fig.add_subplot(g[1 + j])
        for ci, c in enumerate(classes):
            a.plot(tt, Sm[ci, k], color=CC[c], lw=1.6 if c in ("IED", "BT") else 1.1, label=c if c != "base" else "baseline")
        a.axvline(0, color="k", lw=0.4); a.set_xlim(-100, 150); a.set_xlabel("ms from the event peak")
        a.set_title("IC%d's mean activation per class (%s)" % (k + 1, "DS1's main component" if j == 0 else "the component IEDs use most"),
                    loc="left", fontsize=10)
        if j == 0:
            a.legend(fontsize=7, frameon=False)
    # ---- E: ladder + IED rebuilt from one component
    g = gs[4].subgridspec(1, 4, wspace=0.3, width_ratios=[1.2, 1, 1, 1])
    a = fig.add_subplot(g[0])
    order = ["DS1", "DS2", "DS3", "BT", "IED"]
    test = ~Z["ev_drawn"]
    vals = [peak[(ev_lab == c) & test, ied_k] for c in order]
    for j, (c, v) in enumerate(zip(order, vals)):
        x = j + np.random.default_rng(j).uniform(-0.18, 0.18, v.size)
        a.scatter(x, v, s=6, color=CC[c], alpha=0.5, lw=0)
        if v.size:
            a.plot([j - 0.3, j + 0.3], [np.median(v)] * 2, color="k", lw=2)
    a.set_xticks(range(len(order))); a.set_xticklabels(order); a.set_ylabel("IC%d at the peak (uV, map units)" % (ied_k + 1))
    a.set_title("E   The IED component's size, event by event\nladder DS < BT < IED: rho %.2f, P %.2g (raw)" %
                (comps[ied_k]["ladder_rho"], comps[ied_k]["ladder_p"]), loc="left", fontsize=10, fontweight="bold")
    Wi, Si = Z["W_ied"], Z["S_ied"]
    csd = lambda V: np.r_[[(-(V[:-2] - 2 * V[1:-1] + V[2:]))[0]], -(V[:-2] - 2 * V[1:-1] + V[2:]), [(-(V[:-2] - 2 * V[1:-1] + V[2:]))[-1]]]
    panels = [(csd(Z["W_ds_mean"]), "Mean DS (all types)"), (csd(Wi.mean(axis=0)), "Mean IED, as recorded"),
              (csd(np.mean([np.outer(A[:, ied_k], Si[i, ied_k]) for i in range(len(Si))], axis=0)), "Mean IED, IC%d alone" % (ied_k + 1))]
    for j, (M, nm) in enumerate(panels):
        a = fig.add_subplot(g[1 + j])
        v = np.nanpercentile(np.abs(M), 98)
        a.imshow(M, aspect="auto", cmap="RdBu", vmin=-v, vmax=v, extent=[tt[0], tt[-1], 64.5, 0.5])
        a.set_xlim(-60, 100); layer_ticks(a, layers); a.set_xlabel("ms")
        a.set_title(nm + "  (own scale)", loc="left", fontsize=10)
    fig.savefig(os.path.join(OUT, "ICA_%s.png" % lab), dpi=110)
    fig.savefig(os.path.join(OUT, "ICA_%s.pdf" % lab))
    plt.close(fig)
    print("wrote", lab)
