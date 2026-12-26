"""PIPE 2. Pages of the final pipeline (pipe1_run.py) and the figures for the deck.

  python pipe2_figures.py
    -> out/Pipeline_Stages.pdf     summary table + one page per control: drift, then the five stages
    -> out/Final_DS1_DS2.pdf/.png  the final figure: DS1 (blue) and DS2 (orange), mean CSD at the peak, per control
    -> %LOCALAPPDATA%/Jarvis/deckbuild/figs/*.png   panels for the deck
"""
import json
import os
import sys
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sigcommon as C  # noqa: E402
from drift1_estimate import correct  # noqa: E402
from sig5_figure import PLAIN  # noqa: E402
from sinkpanel import index_of, split_row  # noqa: E402

ROOT = os.path.dirname(HERE)
D, OUT = os.path.join(ROOT, "data"), os.path.join(ROOT, "out")
FIG = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "deckbuild", "figs")
os.makedirs(FIG, exist_ok=True)
CTL = ["m26", "m61", "m60", "m21", "m59", "m22", "m2"]          # 12-14 evening: m6 out (an injected WT, missed)
PTEN = ["m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]          # ascending knockout %
KO = {"m7": 24.12, "m8": 3.89, "m1": 5.18, "m33": 4.41, "m34": 28.43, "m13": 18.87, "m3": 24.57, "m5": 27.64, "m28": 20.19}
GROUP = os.environ.get("DS_GROUP", "CTL")                 # DS_GROUP=PTEN for the knockouts
LABS = PTEN if GROUP == "PTEN" else CTL
SUF = "_PTEN" if GROUP == "PTEN" else ""
PP = np.load(os.path.join(D, "pipe.npz"))
PJ = json.load(open(os.path.join(D, "pipe.json")))
# 12-15, the user's rule: a mouse left with 4 or fewer DS1s is reported as DS2 only; those few DS1s are set aside
# (shown grey with the removed DSs). DS1_RULE[lab] = how many were set aside (0 when it had none to begin with).
MIN_DS1 = 5
DS1_RULE = {}
for _lab, _o in PJ["mice"].items():
    if "final|" + _lab in PP.files:
        _n1 = int((np.asarray(PP["final|" + _lab]) == 1).sum())
        if _n1 < MIN_DS1:
            DS1_RULE[_lab] = _n1
            _o["final"] = [0, _o["final"][1]]


def rule_note(lab):
    """'' or the words for a DS2-only mouse."""
    if lab not in DS1_RULE:
        return ""
    n = DS1_RULE[lab]
    return ("DS2 only: its %s set aside (fewer than %d)" % ("one DS1 is" if n == 1 else "%d DS1s are" % n, MIN_DS1)
            if n else "DS2 only: no DS1s")
DR = np.load(os.path.join(D, "drift1.npz"))
DJ = json.load(open(os.path.join(D, "drift1.json")))
S8 = np.load(os.path.join(D, "pipe_sig8.npz"))
E4J = json.load(open(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.json")))
MU = np.load(os.path.join(D, "mua2.npz"))
BLUE, ORANGE, GREEN, GREY, INK = "#1F6FEB", "#E07B00", "#1A9E77", "#9AA3A0", "#12241B"
TC = {1: BLUE, 2: ORANGE, 3: GREEN, 0: GREY}
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False, "font.family": "DejaVu Sans"})
STAGES = ["Old types", "Drift-corrected", "ICA", "ICA + Kilosort", "DS3 and DSX removed"]


def data(lab):
    r = C.R[lab]
    d = DR["d|" + lab]
    raw = C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows))
    cor = correct(raw, d)
    tm = np.asarray(r.t_ms, float)
    X = np.moveaxis(C.dsdata.fill_bad(np.moveaxis(np.asarray(r.csd, float), 1, -1), list(r.bad_rows)), -1, 1)
    a_raw = X[:, :, np.abs(tm) <= 3.0].mean(axis=2)
    a_cor = correct(a_raw, d)
    typs = [PP["old|" + lab], PP["old|" + lab], PP["ica|" + lab], PP["both|" + lab], PP["final|" + lab]]
    typs = [np.asarray(t, int).copy() for t in typs]
    if lab in DS1_RULE:
        typs[4][typs[4] == 1] = 0                         # the DS1 rule: set aside with the removed DSs
    return r, raw, cor, a_raw, a_cor, typs


def sep(at0, t, rows):
    t = np.where(t == 0, 3, t)
    return index_of(at0, t, rows)


def layer_ticks(ax, r, rows, show=True):
    L = C.layers_of(r)
    runs, s = [], rows[0]
    for i in list(rows[1:]) + [None]:
        if i is None or L[i] != L[s]:
            e = (i - 1) if i is not None else rows[-1]
            runs.append((s, e, L[s])); s = i
    ax.set_yticks([(a + b) / 2 for a, b, _ in runs])
    ax.set_yticklabels([PLAIN.get(l, l) for *_, l in runs] if show else [], fontsize=6)
    ax.set_ylim(rows[-1] + 0.5, rows[0] - 0.5)


def heat(ax, r, X, t, score, vmax, rows, show, final=False):
    order_types = (1, 2, 0) if final else (1, 2, 3)
    idx = np.concatenate([np.where(t == k)[0][np.argsort(-score[t == k])] for k in order_types])
    ax.imshow(X[idx][:, rows].T, aspect="auto", cmap="RdBu_r", vmin=-vmax, vmax=vmax, interpolation="nearest",
              extent=[0, len(idx), rows[-1] + 0.5, rows[0] - 0.5])
    x0 = 0
    for k in order_types:
        n = int((t == k).sum())
        if n:
            ax.axvspan(x0, x0 + n, ymin=1.0, ymax=1.05, color=TC[k], clip_on=False)
            x0 += n
    layer_ticks(ax, r, rows, show)
    ax.set_xlabel("events (sorted by type)", fontsize=7)


def counts(t, final=False):
    if final:
        return "DS1 %d  DS2 %d  removed %d" % ((t == 1).sum(), (t == 2).sum(), (t == 0).sum())
    return "DS1 %d  DS2 %d  DS3 %d" % ((t == 1).sum(), (t == 2).sum(), (t == 3).sum())


def profile(ax, r, X, t, rows, lim):
    for k in (3, 2, 1):
        m = t == k
        if m.sum() >= 1:
            mu = X[m][:, rows].mean(0)
            ax.plot(mu, rows, color=TC[k], lw=1.5 if k != 3 else 1.0, alpha=1 if k != 3 else 0.8)
    ax.axvline(0, color="#888", lw=0.5)
    ax.set_xlim(-lim, lim * 0.6)
    layer_ticks(ax, r, rows, False)
    ax.set_xticks([0])
    ax.set_xlabel("mean CSD (sink left)", fontsize=7)


def stage_page(lab, pdf=None, png=None):
    r, raw, cor, a_raw, a_cor, typs = data(lab)
    rows = C.dentate_rows(r)
    vmax = np.nanpercentile(np.abs(raw[:, rows]), 98)
    score = PP["c1|" + lab] - PP["c2|" + lab]
    seps = [sep(a_raw if i == 0 else a_cor, t, rows) for i, t in enumerate(typs)]
    lim = max(np.abs(np.r_[[(cor if i else raw)[t == k][:, rows].mean(0) for i, t in enumerate(typs) for k in (1, 2)
                            if (t == k).sum()]]).max(), 1e-6)
    fig = plt.figure(figsize=(18, 7.2))
    o = PJ["mice"][lab]
    fig.text(0.01, 0.965, heading(lab), fontsize=12, fontweight="bold", color=INK)
    # drift strip
    ax = fig.add_axes([0.06, 0.72, 0.4, 0.17])
    bt, bs = DR["block_t|" + lab] / 60, DR["block_shift|" + lab]
    ax.plot(r.times_s / 60, DR["csd_check|" + lab], color=GREY, lw=0.8, label="CSD's own shift (running median; not drift: "
            "it moves with the DS's shape)")
    ax.step(bt, bs - np.median(bs), where="mid", color=INK, lw=1.6, label="probe drift from the spikes (%s)" % DJ[lab]["src"])
    ax.plot(r.times_s / 60, np.full(r.n, -38), "|", color=BLUE, ms=4, alpha=0.5)
    ax.set_ylim(-45, 45); ax.set_xlim(0, r.dur_s / 60)
    ax.set_ylabel("shift (um)"); ax.set_xlabel("minutes into the session (ticks: DSs)", fontsize=7)
    ax.legend(frameon=False, fontsize=6.5, loc="upper left", ncol=1)
    ax.set_title(("Stage 1, drift: the probe moved %.1f um at most (Kilosort's units)" % DJ[lab]["max_abs_um"])
                 if DJ[lab]["src"] == "Kilosort" else "Stage 1, drift: none the raw crossings can see (they miss shifts "
                 "under about 20 um); the DS2s' own profile moves less", loc="left", fontsize=8.5)
    # summary text
    lines = ["Stage 2, ICA: %s" % counts(typs[2]), "Stage 3, ICA + Kilosort: %s (kept generator: %s)" % (
        counts(typs[3]), E4J[lab]["kept"]),
        "Stage 4, removed: %d DS3 + %d DSX (%d by sinks, %d by cells)%s" % (
            o["ds3"], o["dsx"], o["dsx_by_sinks"], o["dsx_by_cells"], ("; " + rule_note(lab)) if lab in DS1_RULE else ""),
        "Separation: %s" % "  ->  ".join("n/a" if s is None else "%.2f" % s for s in seps)]
    fig.text(0.5, 0.88, "\n".join(lines), fontsize=8.5, va="top", color=INK, linespacing=1.6)
    gs = fig.add_gridspec(1, 10, left=0.06, right=0.99, top=0.58, bottom=0.08, wspace=0.25,
                          width_ratios=[2, 1] * 5)
    for i, t in enumerate(typs):
        X = raw if i == 0 else cor
        a = fig.add_subplot(gs[0, 2 * i])
        heat(a, r, X, t, score, vmax, rows, show=(i == 0), final=(i == 4))
        a.set_title("%d. %s\n%s\nseparation %s" % (i, STAGES[i], counts(t, i == 4),
                                                  "n/a" if seps[i] is None else "%.2f" % seps[i]),
                    loc="left", fontsize=7.5, pad=16)
        b = fig.add_subplot(gs[0, 2 * i + 1])
        profile(b, r, X, t if i < 4 else t, rows, lim)
    fig.text(0.06, 0.015, "Colors: blue DS1, orange DS2, green DS3, grey removed (DS3 + DSX). Heat maps: every DS's CSD at "
             "the peak, blue = sink, one scale per mouse. Stage 0 is the battery's raw CSD; stages 1-4 the drift-corrected "
             "CSD.", fontsize=7, color="#444")
    if pdf is not None:
        pdf.savefig(fig)
    if png:
        fig.savefig(png, dpi=150)
    plt.close(fig)
    return seps


HEAD = {}


def heading(lab):
    o = PJ["mice"][lab]
    if DS1_RULE.get(lab):                                 # DS2 only by the rule, with DS1s to set aside
        return "%s: DS2 only, %d DS2s; %s" % (lab, o["final"][1], rule_note(lab).split(": ", 1)[1])
    return HEAD.get(lab) or "%s: final DS1 %d, DS2 %d" % (lab, *o["final"])


def summary(pdf, allseps):
    fig = plt.figure(figsize=(18, 7.2))
    fig.text(0.02, 0.93, "The final pipeline, every PTEN control: drift correction, ICA, ICA + Kilosort, then DS3s and "
             "DSXs removed", fontsize=15, fontweight="bold", color=INK)
    txt = ("Stage 1, drift: Kilosort-style rigid registration of the spikes in 60 s blocks (the sorts were run with "
           "Kilosort's drift correction off). Stage 2, ICA: each recording's own DS1 / DS2 generators seed the split of "
           "the events' sink positions. Stage 3, ICA + Kilosort: the cells (DS1s leave the dentate cells quiet) pick the "
           "ICA DS1 generator and are weighed with the sinks in every step. Stage 4: DS3s (in-between events) and DSXs "
           "(DSs whose CSD at the peak matches the other controls' DSs of its own type worse than 95% of theirs do, or "
           "whose cells point to the other type beyond 99% of theirs) are removed. A mouse left with 4 or fewer DS1s is "
           "DS2 only: those few DS1s are set aside too (12-15). Separation: the quality check's index (1 = no overlap), "
           "on the CSD the stage uses.")
    fig.text(0.02, 0.885, "\n".join(textwrap.wrap(txt, 200)), fontsize=9, va="top", color="#333")
    rows_t = []
    for lab in LABS:
        o, s = PJ["mice"][lab], allseps[lab]
        f = lambda v: "n/a" if v is None else "%.2f" % v
        rows_t.append([lab, ("%.1f um (Kilosort)" % DJ[lab]["max_abs_um"]) if DJ[lab]["src"] == "Kilosort" else
                       "none seen (crossings)",
                       f(s[0]), f(s[1]), "%s  (%d / %d / %d)" % (f(s[2]), *o["ica"]),
                       "%s  (%d / %d / %d)" % (f(s[3]), *o["both"]),
                       "%d + %d" % (o["ds3"], o["dsx"]) + (" + %d DS1" % DS1_RULE[lab] if DS1_RULE.get(lab) else ""),
                       ("DS2 only  (%d)" % o["final"][1]) if lab in DS1_RULE else "%s  (%d / %d)" % (f(s[4]), *o["final"])])
    ax = fig.add_axes([0.02, 0.08, 0.96, 0.62]); ax.axis("off")
    tb = ax.table(cellText=rows_t, colLabels=["Mouse", "Drift (max)", "0. Old", "1. Drift-corrected",
                                              "2. ICA (DS1/DS2/DS3)", "3. ICA + Kilosort", "4. Removed: DS3 + DSX",
                                              "Final (DS1 / DS2)"], loc="upper center", cellLoc="center")
    tb.auto_set_font_size(False); tb.set_fontsize(10); tb.scale(1, 2.6)
    for (i, j), c in tb.get_celld().items():
        if i == 0:
            c.set_text_props(fontweight="bold"); c.set_facecolor("#EEF2F7")
        elif j == 7:
            c.set_facecolor("#EAF4EA")
    pdf.savefig(fig); plt.close(fig)


# The battery's CSD was taken by the Extraction Room at a 50 um contact spacing (dspca results: spacing_um 50, h_power 1,
# i.e. sigma x second difference / h, in A/m^2 = uA/mm^2). The H3's contacts are 20 um apart, so the true values are
# 50 / 20 = 2.5 times the battery's. Only the numbers on the axis change; every shape and every split is the same.
CSD_UNIT = 50.0 / 20.0


def final_figure():
    from matplotlib.ticker import MaxNLocator
    n = len(LABS)
    lines, lo, hi = {}, 0.0, 0.0
    for lab in LABS:
        r, raw, cor, a_raw, a_cor, typs = data(lab)
        t = typs[4]
        rows = C.dentate_rows(r)
        sp = split_row(r)
        lines[lab] = dict(r=r, t=t, sp=sp, dep=(rows - sp) * C.PITCH, k={})
        for k in (2, 1):
            m = t == k
            if not m.any():
                continue
            X = cor[m][:, rows] * CSD_UNIT
            mu = X.mean(0)
            se = X.std(0) / np.sqrt(m.sum()) if m.sum() > 1 else np.zeros(rows.size)
            lines[lab]["k"][k] = (mu, se)
            lo, hi = min(lo, (mu - se).min()), max(hi, (mu + se).max())
    pad = 0.05 * (hi - lo)
    xlim = (lo - pad, hi + pad)
    fig, axs = plt.subplots(2, (n + 1) // 2, figsize=(11, 8.5), gridspec_kw=dict(wspace=0.45, hspace=0.42))
    axs = axs.ravel()
    for ax, lab in zip(axs, LABS):
        L = lines[lab]
        r, t, sp, dep = L["r"], L["t"], L["sp"], L["dep"]
        for k, col in ((2, ORANGE), (1, BLUE)):
            if k not in L["k"]:
                continue
            mu, se = L["k"][k]
            ax.fill_betweenx(dep, mu - se, mu + se, color=col, alpha=0.18, lw=0)
            ax.plot(mu, dep, color=col, lw=2.0)
        ax.axvline(0, color="#BBB", lw=0.6)
        for g in ("GU", "GL"):
            ax.axhline((r.landmarks[g] - sp) * C.PITCH, color="#BBB", lw=0.6, ls=(0, (2, 2)))
        ax.set_ylim(dep[-1], dep[0])
        ax.set_xlim(*xlim)
        ax.xaxis.set_major_locator(MaxNLocator(4))
        ax.tick_params(axis="x", labelsize=7.5)
        ax.set_xlabel("CSD (µA/mm²)\n← sink    source →", fontsize=8, color=INK)
        ax.set_title(lab + ("  KO %.0f%%" % KO[lab] if lab in KO else ""), fontsize=13, fontweight="bold", loc="left", color=INK, pad=18)
        ax.text(0, 1.015, ("DS2 only   DS2 %d" % (t == 2).sum()) if lab in DS1_RULE else
                "DS1 %d   DS2 %d" % ((t == 1).sum(), (t == 2).sum()), transform=ax.transAxes, fontsize=8.5,
                color="#555", va="bottom")
        if ax is axs[0] or ax is axs[(n + 1) // 2]:
            ax.set_ylabel("depth (µm), 0 = midway\nbetween the granule layers", fontsize=8)
    for ax in axs[len(LABS):]:
        ax.axis("off")
    fig.legend(handles=[plt.Line2D([], [], color=BLUE, lw=2.5, label="DS1"),
                        plt.Line2D([], [], color=ORANGE, lw=2.5, label="DS2")], loc="upper right", ncol=2,
               frameon=False, fontsize=11)
    fig.text(0.01, 0.008, "Mean CSD at the DS peak after drift correction, ICA + Kilosort, and removal of DS3s and garbage "
             "(± s.e.m.; one CSD scale shared by every mouse; dotted: granule layers).\nDS2 only: a mouse left with 4 "
             "or fewer DS1s; those DS1s are set aside.", fontsize=8, color="#444", va="bottom")
    fig.subplots_adjust(left=0.08, right=0.98, top=0.9, bottom=0.13)
    for p in [os.path.join(OUT, "Final_DS1_DS2%s.png" % SUF)] + ([os.path.join(FIG, "final.png")] if not SUF else []):
        fig.savefig(p, dpi=200)
    fig.savefig(os.path.join(OUT, "Final_DS1_DS2%s.pdf" % SUF))
    plt.close(fig)


# ---------- deck panels
def deck_ica():
    lab = "m26"
    r = C.R[lab]
    rows = C.dentate_rows(r)
    sp = split_row(r)
    dep = (rows - sp) * C.PITCH
    fig, (a, b) = plt.subplots(1, 2, figsize=(8, 4.2), gridspec_kw=dict(width_ratios=[1, 1.4], wspace=0.35))
    for key, col, nm in (("map2|", ORANGE, "DS2 component"), ("map1|", BLUE, "DS1 component")):
        v = S8[key + lab][rows]
        a.plot(v / np.abs(v).max(), dep, color=col, lw=2, label=nm)
    a.axvline(0, color="#BBB", lw=0.6)
    for g in ("GU", "GL"):
        a.axhline((r.landmarks[g] - sp) * C.PITCH, color="#BBB", lw=0.6, ls=(0, (2, 2)))
    a.set_ylim(dep[-1], dep[0]); a.set_xticks([]); a.set_ylabel("depth (um)")
    a.set_title("ICA's two generators (m26)", loc="left", fontsize=10)
    a.legend(frameon=False, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.04), ncol=1)
    P = S8["P|raw|" + lab]; t = PP["both|" + lab]
    for k in (2, 1):
        m = t == k
        b.scatter(P[m, 0], P[m, 1], s=10 if k == 2 else 22, color=TC[k], alpha=0.6 if k == 2 else 0.9,
                  label="DS%d" % k, edgecolor="none")
    b.set_xlabel("upper-blade sink (um from its granule layer)"); b.set_ylabel("lower-blade sink (um)")
    b.set_title("Every DS's sink position on the two blades", loc="left", fontsize=10)
    b.legend(frameon=False, fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "ica.png"), dpi=200, bbox_inches="tight", pad_inches=0.15); plt.close(fig)


def deck_cells():
    fig, axs = plt.subplots(1, 2, figsize=(8, 3.6), gridspec_kw=dict(wspace=0.3))
    tt = MU["psth_t"] * 1000
    for ax, lab in zip(axs, ("m61", "m26")):
        t = PP["both|" + lab]; ps = MU["psth|" + lab]
        base = ps[:, (tt >= -100) & (tt <= -60)].mean()
        for k in (2, 1):
            m = t == k
            y = np.convolve(ps[m].mean(0) / base, np.ones(3) / 3, mode="same")
            ax.plot(tt, y, color=TC[k], lw=2, label="DS%d (%d)" % (k, m.sum()))
        ax.axvline(0, color="#BBB", lw=0.6)
        ax.set_xlim(-60, 120); ax.set_xlabel("ms from the DS peak")
        ax.set_title(lab, loc="left", fontsize=11, fontweight="bold")
        ax.legend(frameon=False, fontsize=8)
    axs[0].set_ylabel("dentate firing (x baseline)")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "cells.png"), dpi=200); plt.close(fig)


def deck_m59():
    lab = "m59"
    P = S8["P|raw|" + lab]
    z = MU["res|" + lab]; z = (z - np.median(z)) / (1.4826 * np.median(np.abs(z - np.median(z))))
    t = PP["both|" + lab]
    fig, ax = plt.subplots(figsize=(5.6, 4.4))
    sc = ax.scatter(P[:, 0], P[:, 1], c=np.clip(z, -3, 3), cmap="PRGn_r", s=12, vmin=-3, vmax=3, edgecolor="none")
    m = t == 1
    ax.scatter(P[m, 0], P[m, 1], s=90, facecolor="none", edgecolor=BLUE, lw=1.6, label="final DS1s (5)")
    for c in E4J[lab]["candidates"]:
        ax.plot(*c["um"], marker="X", ms=11, color=INK)
        ax.annotate(c["name"].replace(" (sig8's pick)", "\n(ICA's first pick)"), c["um"], textcoords="offset points",
                    xytext=(-8, -18) if c["um"][0] > np.nanpercentile(P[:, 0], 90) else (8, -14),
                    ha="right" if c["um"][0] > np.nanpercentile(P[:, 0], 90) else "left", fontsize=7.5)
    cb = fig.colorbar(sc, ax=ax, shrink=0.8); cb.set_label("cells: purple quiet, green busy (z)")
    ax.set_xlabel("upper-blade sink (um)"); ax.set_ylabel("lower-blade sink (um)")
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "m59.png"), dpi=200); plt.close(fig)


def deck_drift():
    fig, axs = plt.subplots(1, len(LABS), figsize=(12, 2.6), sharey=True, gridspec_kw=dict(wspace=0.12))
    for ax, lab in zip(axs, LABS):
        r = C.R[lab]
        bt, bs = DR["block_t|" + lab] / 60, DR["block_shift|" + lab]
        ax.plot(r.times_s / 60, DR["csd_check|" + lab], color=GREY, lw=0.8)
        ax.step(bt, bs - np.median(bs), where="mid", color=INK, lw=1.8)
        ax.axhspan(-10, 10, color="#EEF2F7", lw=0, zorder=0)
        ax.set_ylim(-45, 45); ax.set_xlim(0, r.dur_s / 60)
        ax.set_title("%s%s" % (lab, "" if DJ[lab]["src"] == "Kilosort" else "*"), loc="left", fontsize=10,
                     fontweight="bold")
    axs[0].set_ylabel("shift (µm)")
    fig.subplots_adjust(left=0.06, right=0.99, top=0.86, bottom=0.24)
    fig.supxlabel("minutes into the session", fontsize=9, y=0.01)
    fig.savefig(os.path.join(FIG, "drift.png"), dpi=200, bbox_inches="tight", pad_inches=0.08); plt.close(fig)


def deck_trim():
    TR = json.load(open(os.path.join(D, "trim_m22.json")))
    cols = {"DSX (template miss)": "#7b3294", "ICA DS1": BLUE, "old DS1": GREY, "cells quiet (z < -1.5)": GREEN}
    fig, ax = plt.subplots(figsize=(6, 3.8))
    for nm, o in TR.items():
        p = np.array(o["path"])
        ax.plot(p[:, 0], p[:, 1], color=cols[nm], lw=2, label="start: %s" % nm)
    ax.axhline(0.8, color=INK, lw=0.7, ls=":"); ax.text(3, 0.82, "0.80, as clean as m26", fontsize=8)
    ax.set_xlim(0, 230); ax.set_ylim(-0.05, 0.9)
    ax.set_xlabel("m22 events thrown away (of 226)"); ax.set_ylabel("separation")
    ax.legend(frameon=False, fontsize=7.5, loc="lower right")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "m22_trim.png"), dpi=200); plt.close(fig)


if __name__ == "__main__":
    if os.path.exists(os.path.join(D, "pipe_heads.json")):
        HEAD.update(json.load(open(os.path.join(D, "pipe_heads.json"))))
    allseps = {}
    tmp = {}
    for lab in LABS:
        r, raw, cor, a_raw, a_cor, typs = data(lab)
        rows = C.dentate_rows(r)
        allseps[lab] = [sep(a_raw if i == 0 else a_cor, t, rows) for i, t in enumerate(typs)]
    only_final = "final" in sys.argv[1:]          # 12-15: the final reports only (not the deck's stage/ICA panels)
    if not (only_final and SUF):                  # Pipeline_Stages.pdf has no group suffix: controls only here
        with PdfPages(os.path.join(OUT, "Pipeline_Stages.pdf")) as pdf:
            summary(pdf, allseps)
            for lab in LABS:
                stage_page(lab, pdf, None if only_final else os.path.join(FIG, "stages_%s.png" % lab))
    final_figure()
    if not only_final:
        deck_ica(); deck_cells(); deck_m59(); deck_drift(); deck_trim()
    json.dump(allseps, open(os.path.join(D, "pipe_seps%s.json" % SUF), "w"), indent=1)
    for lab in LABS:
        print(lab, ["n/a" if s is None else round(s, 2) for s in allseps[lab]], PJ["mice"][lab]["final"])
