"""KS 7. The pages of the Kilosort round.

  python ks7_figure.py      -> out/Cells_Signature.png/.pdf, out/Sinks_And_Cells.png/.pdf

Cells_Signature: the cells' DS1 signature in every control. Per control: dentate firing around the DS by ICA type
  (unsorted multi-unit activity from the raw 30 kHz recording; Kilosort's units where there is a sort), firing against
  the DS's size, and the residual (firing beyond what the size predicts) by type.
Sinks_And_Cells: the quality check's sink panel ("DS1, DS2 without DS3") before, after ICA, and after ICA with the
  cells (ev4, attempt 6), with each control's sink-position plane colored by its cells.
Headings per control: data/ks7_heads.json (written after reading the numbers).
"""
import json
import os
import sys
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.stats import mannwhitneyu, theilslopes  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402
from kscommon import SESS  # noqa: E402
from sinkpanel import COLS, INK, MUTE, csd_all, draw, layer_strip, sinks, top_of, words  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, OUT = os.path.join(ROOT, "data"), os.path.join(ROOT, "out")
Z = np.load(os.path.join(D, "sig8.npz"))
M = np.load(os.path.join(D, "mua2.npz"))
F = np.load(os.path.join(D, "ks3.npz"))
K6 = np.load(os.path.join(D, "ks6.npz"))
TAG = sys.argv[1] if len(sys.argv) > 1 else "mua_m26+m61"
E4 = np.load(os.path.join(D, "ev4_%s.npz" % TAG))
J4 = json.load(open(os.path.join(D, "ev4_%s.json" % TAG)))
HEAD = json.load(open(os.path.join(D, "ks7_heads.json"))) if os.path.exists(os.path.join(D, "ks7_heads.json")) else {}
LABS = ["m26", "m61", "m60", "m21", "m59", "m22", "m2"]
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False})
TT = M["psth_t"] * 1000


def zs(res, ref):
    med = np.median(res[ref]); sd = 1.4826 * np.median(np.abs(res[ref] - med))
    return (res - med) / sd


def smooth(y, k=3):
    return np.convolve(y, np.ones(k) / k, "same")


def ks_psth(lab):
    """Kilosort dentate units around each DS, 2 ms bins, x baseline (ks3's per-event counts are window totals only)."""
    if lab not in SESS:
        return None
    from kscommon import Sort, peri
    s = Sort(lab, clock="nlx")
    r = C.R[lab]
    sel = np.isin(s.clu, F["units|" + lab][F["dent|" + lab].astype(bool)])     # the dentate contacts' units (ks3)
    X, cen = peri(s, np.asarray(r.times_s, float), -0.1, 0.15, 0.002, sel=sel)
    return X, cen * 1000


def headline(lab, fallback):
    return HEAD.get(lab, fallback)


# ================================================================================================ page 1
def page_cells():
    labs = LABS
    RH = 2.5
    FH = RH * len(labs) + 1.6
    fig = plt.figure(figsize=(11, FH))
    fig.suptitle("The cells' signature: DS1s leave the dentate cells quiet, DS2s make them fire", fontsize=14,
                 fontweight="bold", x=0.01, ha="left", y=1 - 0.25 / FH)
    fig.text(0.01, 1 - 0.6 / FH, "\n".join(textwrap.wrap(
        "Firing of the dentate contacts' cells around each DS, by its ICA type (each recording's own ICA DS1 / DS2 "
        "generators, as on the sink pages). Unsorted multi-unit activity from the raw 30 kHz recording in every control "
        "(threshold crossings, -4.5 sigma, 300-5000 Hz, common median reference); Kilosort's units where there is a "
        "sort (dashed). Left: firing around the DS peak, x the same contacts' firing 100-500 ms before. Middle: firing "
        "in -10..+15 ms (log2, over baseline) against the DS's size (deepest sink at the peak); line: Theil-Sen over all "
        "of the recording's DSs. Right: the residual, firing beyond what the size predicts, in units of the DS2s' spread "
        "(median / MAD); AUC = chance a DS1 fires less than a DS2 of its size; raw P (Mann-Whitney, two-sided).", 180)),
        fontsize=8, va="top", color="#333")
    gs = fig.add_gridspec(len(labs), 3, width_ratios=[1.3, 1, 1], hspace=0.95, wspace=0.35, left=0.07, right=0.98,
                          top=1 - 2.05 / FH, bottom=0.035)
    nums = {}
    for i, lab in enumerate(labs):
        r = C.R[lab]
        t = np.asarray(Z["types|raw|%s" % lab], int)
        ps = M["psth|" + lab]
        base = ps[:, TT < -50].mean()
        a = fig.add_subplot(gs[i, 0])
        for q in (2, 1):
            if (t == q).sum():
                a.plot(TT, smooth(ps[t == q].mean(0) / base), color=COLS[q], lw=1.3,
                       label="%s (%d)" % ("DS1" if q == 1 else "DS2", (t == q).sum()))
        kp = ks_psth(lab)
        if kp is not None:
            X, cen = kp
            kb = X[:, cen < -50].mean()
            for q in (2, 1):
                if (t == q).sum():
                    a.plot(cen, smooth(X[t == q].mean(0) / max(kb, 1e-9)), color=COLS[q], lw=0.9, ls=(0, (3, 2)))
        a.axhline(1, color=MUTE, lw=0.5); a.axvline(0, color=MUTE, lw=0.5)
        a.set_xlim(-100, 150)
        a.set_ylabel("x baseline")
        a.legend(fontsize=7, frameon=False, loc="upper right")
        if i == len(labs) - 1:
            a.set_xlabel("ms from the DS peak")
        # middle: recruitment vs size
        b = fig.add_subplot(gs[i, 1])
        rec, size = M["rec|" + lab], M["size|" + lab]
        ls = np.log2(size)
        sl, ic, _, _ = theilslopes(rec, ls)
        b.scatter(ls[t == 2], rec[t == 2], s=5, color=COLS[2], alpha=0.45, lw=0)
        b.scatter(ls[t == 1], rec[t == 1], s=14, color=COLS[1], lw=0)
        xx = np.array([ls.min(), ls.max()])
        b.plot(xx, ic + sl * xx, color=INK, lw=0.8)
        b.set_ylabel("firing, log2 over baseline")
        if i == len(labs) - 1:
            b.set_xlabel("DS size, log2 (deepest sink)")
        # right: residual by type
        c = fig.add_subplot(gs[i, 2])
        z = zs(M["res|" + lab], t == 2)
        rng = np.random.default_rng(1)
        for q, x0 in ((2, 0), (1, 1)):
            v = z[t == q]
            if v.size:
                c.scatter(x0 + rng.uniform(-0.18, 0.18, v.size), v, s=6 if q == 2 else 14, color=COLS[q],
                          alpha=0.45 if q == 2 else 1, lw=0)
                c.plot([x0 - 0.28, x0 + 0.28], [np.median(v)] * 2, color=INK, lw=1.4)
        c.axhline(0, color=MUTE, lw=0.5)
        c.set_xticks([0, 1]); c.set_xticklabels(["DS2", "DS1"])
        c.set_xlim(-0.6, 1.6)
        c.set_ylabel("residual (z of DS2s)")
        a1, a2 = z[t == 1], z[t == 2]
        txt = "no ICA DS1s"
        if a1.size >= 2:
            u = mannwhitneyu(a1, a2, alternative="two-sided")
            auc = 1 - u.statistic / (a1.size * a2.size)
            txt = "MUA: AUC %.2f, P %.1g" % (auc, u.pvalue)
            nums[lab] = dict(auc=float(auc), p=float(u.pvalue), med1=float(np.median(a1)))
            if "res|" + lab in K6.files:
                zk = zs(K6["res|" + lab], t == 2)
                uk = mannwhitneyu(zk[t == 1], zk[t == 2], alternative="two-sided")
                txt += "\nKilosort: AUC %.2f, P %.1g" % (1 - uk.statistic / (a1.size * a2.size), uk.pvalue)
        elif a1.size == 1:
            txt = "one DS1: z %.1f (lowest %d of %d)" % (a1[0], int((z < a1[0]).sum()) + 1, z.size)
        c.set_title(txt, fontsize=7, loc="left", color=INK)
        pos = a.get_position()
        fig.text(0.01, pos.y1 + 0.42 / FH, "\n".join(textwrap.wrap(headline("cells|" + lab, lab), 150)), fontsize=9.5,
                 fontweight="bold", ha="left", va="bottom", color=INK)
    fig.savefig(os.path.join(OUT, "Cells_Signature.png"), dpi=120)
    fig.savefig(os.path.join(OUT, "Cells_Signature.pdf"))
    plt.close(fig)
    return nums


# ================================================================================================ page 2
def plane(ax, lab, color_by):
    P = Z["P|raw|%s" % lab]
    if color_by == "cells":
        z = E4["z|" + lab]
        o = np.argsort(-z)
        sc = ax.scatter(P[o, 0], P[o, 1], c=np.clip(z[o], -3, 2), cmap="PRGn", vmin=-3, vmax=3, s=9, lw=0)
        tB = E4["tB|" + lab]
        ax.scatter(P[tB == 1, 0], P[tB == 1, 1], s=34, facecolors="none", edgecolors=INK, lw=0.7)
        return sc
    return None


def gen_words(o):
    """In words; "component N" kept on one line (a no-break space, which textwrap does not split at)."""
    return _gen_words(o).replace("component ", "component ")


def _gen_words(o):
    k = o["kept"]
    if "sig8's pick" in k:
        return "ICA's own pick (%s)" % k.replace(" (sig8's pick)", "").replace("ICA ", "")
    if k.startswith("templates'"):
        return "none in the ICA; the templates' DS1 / DS2 ratio x its DS2 generator"
    ica = next((c["name"] for c in o["candidates"] if "sig8's pick" in c["name"]), None)
    return "%s, chosen by the cells%s" % (k.replace("ICA ", ""), "" if ica is None else " (ICA picked %s)" % ica.replace(
        " (sig8's pick)", "").replace("ICA component ", "component "))


def page_sinks():
    labs = LABS
    RH = 3.3
    FH = RH * len(labs) + 1.9
    fig = plt.figure(figsize=(13, FH))
    fig.suptitle("DS1 and DS2 without DS3: before, after ICA, and after ICA with the cells", fontsize=14,
                 fontweight="bold", x=0.01, ha="left", y=1 - 0.25 / FH)
    fig.text(0.01, 1 - 0.62 / FH, "\n".join(textwrap.wrap(
        "The quality check's sink panel, three ways. Before: the battery's old types. After ICA: each recording's own "
        "ICA DS1 and DS2 generators seed the split of the events' sink positions. After ICA with the cells: the DS1 group "
        "is held at the ICA DS1 generator's sinks with the templates' spread (the weight of 30 events), and each event's "
        "dentate firing (beyond what its size predicts) is weighed in every step against the templates' signature (m26 "
        "and m61: DS1s fire less than DS2s); where a recording has more than one ICA component outward of its sinks on "
        "both blades, the one whose events are quiet is the DS1 generator. Lines: mean sink at the "
        "peak (+-3 ms) +- s.e.m., one scale across a mouse's three panels; dotted: noise floor; dashed: analyzed band; "
        "ticks at the right: each type's sink centroid per blade (DS1 the outer column). Right: every event's sink "
        "position on the two blades, colored by its cells (purple: quieter than its size predicts); circled: DS1 after ICA "
        "with the cells. H3, 20 um contacts; layers are Sextant's.", 205)),
        fontsize=8, va="top", color="#333")
    gs = fig.add_gridspec(len(labs), 5, width_ratios=[0.42, 1, 1, 1, 1.25], hspace=1.15, wspace=0.55, left=0.08,
                          right=0.885, top=1 - 2.6 / FH, bottom=0.03)
    TITLES = ("Before: old types", "After ICA", "After ICA + cells")
    sc = None
    for i, lab in enumerate(labs):
        r = C.R[lab]
        X = csd_all(r)
        typs = [np.asarray(C.old_types(r), int), np.asarray(Z["types|raw|%s" % lab], int), np.asarray(E4["tB|" + lab], int)]
        Ps = [sinks(r, t, X) for t in typs]
        top = max(top_of(p) for p in Ps)
        ax0 = fig.add_subplot(gs[i, 0])
        layer_strip(ax0, r, Ps[0])
        for k, p in enumerate(Ps):
            a = fig.add_subplot(gs[i, k + 1], sharey=ax0)
            draw(a, p, top)
            a.tick_params(labelleft=False)
            a.set_title(TITLES[k] + "\n" + words(p), loc="left", fontsize=7, color=INK)
        a = fig.add_subplot(gs[i, 4])
        sc = plane(a, lab, "cells") or sc
        a.set_xlabel("upper-blade sink (um from its granule layer)", fontsize=7)
        a.set_ylabel("lower-blade sink (um)", fontsize=7)
        o = J4[lab]
        b = o["both"]
        t1 = textwrap.wrap("DS1 generator: %s" % gen_words(o), 40)
        t2 = textwrap.wrap("same type in 95%% of 200 refits: %.0f%% of events, %s of DS1s" % (
            100 * b["stable"], "n/a" if b["ds1_stable"] is None else "%.0f%%" % (100 * b["ds1_stable"])), 40)
        a.set_title("\n".join(t1 + t2), loc="left", fontsize=7)
        pos = ax0.get_position()
        fig.text(0.01, pos.y1 + 1.0 / FH, "\n".join(textwrap.wrap(headline("sinks|" + lab, lab), 165)), fontsize=9.5,
                 fontweight="bold", ha="left", va="bottom", color=INK)
    if sc is not None:
        cax = fig.add_axes([0.94, 0.3, 0.008, 0.35])
        cb = fig.colorbar(sc, cax=cax)
        cb.ax.tick_params(labelsize=7)
        cb.set_label("cells: firing beyond what the size predicts (z)\npurple = quiet, green = busy", fontsize=7,
                     labelpad=8)
    fig.savefig(os.path.join(OUT, "Sinks_And_Cells.png"), dpi=120)
    fig.savefig(os.path.join(OUT, "Sinks_And_Cells.pdf"))
    plt.close(fig)


if __name__ == "__main__":
    n = page_cells()
    print(json.dumps(n, indent=1))
    page_sinks()
    print("wrote Cells_Signature, Sinks_And_Cells")
