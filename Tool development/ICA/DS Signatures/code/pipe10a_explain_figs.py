"""PIPE 10a. Figures that explain the method, for the deck's second version (12-14, after the user's comments).

  python pipe10a_explain_figs.py    -> %LOCALAPPDATA%/Jarvis/deckbuild/figs/
     drift_unpack.png     m26: the cells stay put while the dentate's DS pattern slides (+ the source-anchored check)
     ica_a_profile.png    a DS is a depth profile (m26: one DS2, one DS1, every DS in time order)
     ica_b_generators.png the generators ICA finds in m26
     ica_c_decomp.png     three DSs taken apart into generators
     ica_d_scatter.png    how much of the DS1 and DS2 generators each DS carries
     ica_e_plane.png      from generators to the split: the sink-position plane
     ica_outcomes.png     ICA alone in m60, m59, m22
     outward.png          what "outward" means (m59)
     cellspick.png        how the cells pick the generator (m59)
     m59_vs.png           ICA's pick against the cells' pick in m59
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from scipy.ndimage import gaussian_filter1d, median_filter  # noqa: E402
from scipy.stats import mannwhitneyu, skew  # noqa: E402
from sklearn.decomposition import PCA, FastICA  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pipe2_figures as F  # noqa: E402
import sigcommon as C  # noqa: E402
from drift1_estimate import correct  # noqa: E402
from kscommon import Sort  # noqa: E402
from pipe9_source_drift import source_rows  # noqa: E402
from sinkpanel import split_row  # noqa: E402

FIG, D = F.FIG, F.D
BLUE, ORANGE, GREY, INK, GREEN = F.BLUE, F.ORANGE, F.GREY, F.INK, F.GREEN
S8J = json.load(open(os.path.join(D, "pipe_sig8.json")))
plt.rcParams.update({"font.size": 9})


def save(fig, name):
    fig.savefig(os.path.join(FIG, name), dpi=200, bbox_inches="tight", pad_inches=0.15)
    plt.close(fig)


def corrected_peak(lab):
    r = C.R[lab]
    return correct(C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows)), F.DR["d|" + lab])


def running(x, t, w=31):
    o = np.argsort(t)
    y = np.full(x.size, np.nan)
    y[o] = median_filter(np.where(np.isfinite(x[o]), x[o], np.nanmedian(x)), w, mode="nearest")
    return y


# ------------------------------------------------------------------ drift, unpacked (m26)
def drift_unpack(pipes_sep=None):
    lab = "m26"
    r = C.R[lab]
    L = r.landmarks
    t = F.PP["final|" + lab]
    tm = np.asarray(r.times_s) / 60
    P = F.S8["P|raw|" + lab]
    up = (L["GU"] - P[:, 0] / C.PITCH) * C.PITCH
    lo = (L["GL"] + P[:, 1] / C.PITCH) * C.PITCH
    src = source_rows(r) * C.PITCH
    s = Sort(lab, clock="nlx")
    good = [u for u in s.units if u in s.good and (s.clu == u).sum() > 500]
    fig, (a, b) = plt.subplots(1, 2, figsize=(13, 5.6), gridspec_kw=dict(width_ratios=[1.5, 1], wspace=0.28))
    ed = np.arange(0, s.dur + 120, 120)
    for u in good:
        m = s.clu == u
        tt, yy = s.t[m], s.row[m] * C.PITCH
        md = [np.median(yy[(tt >= ed[i]) & (tt < ed[i + 1])]) if ((tt >= ed[i]) & (tt < ed[i + 1])).sum() > 10 else np.nan
              for i in range(ed.size - 1)]
        a.plot((ed[:-1] + 60) / 60, md, color="#7A6A9A", lw=1.0, alpha=0.8)
    for nm, y, col in (("upper-blade sink", up, ORANGE), ("granule-layer source", src, "#C0392B"), ("lower-blade sink", lo, ORANGE)):
        for k, c2 in ((2, col), (1, BLUE)):
            m = t == k
            a.scatter(tm[m], y[m], s=6 if k == 2 else 16, color=c2 if col != "#C0392B" else col, alpha=0.35 if k == 2 else 0.9,
                      lw=0, marker="o" if k == 2 else "D")
        m = t == 2
        a.plot(np.sort(tm[m]), running(y[m], tm[m])[np.argsort(tm[m])], color=col, lw=2.4)
    a.set_ylim(1260, 0)
    a.set_xlim(0, r.dur_s / 60)
    a.set_xlabel("minutes into the session")
    a.set_ylabel("depth along the probe (\u00b5m from the top contact)")
    a.set_title("m26: the cells stay put; the DS pattern slides", loc="left", fontsize=11, fontweight="bold")
    a.text(r.dur_s / 60 * 0.5, 45, "purple lines: Kilosort's units (2-min medians), above, inside and below the dentate",
           fontsize=8, color="#5A4A7A", va="center", ha="center")
    a.text(r.dur_s / 60 * 0.62, 640, "upper-blade sink", color=ORANGE, fontsize=8.5)
    a.text(r.dur_s / 60 * 0.62, 790, "granule-layer source", color="#C0392B", fontsize=8.5)
    a.text(r.dur_s / 60 * 0.62, 1040, "lower-blade sink", color=ORANGE, fontsize=8.5)
    a.text(0.4, 1235, "dots: DS2s (orange), DS1s (blue diamonds); lines: running median of the DS2s", fontsize=7.5, color="#555")
    # how far each thing moved, first fifth to last fifth
    o = np.argsort(r.times_s)
    m2 = t == 2

    def slide(y):
        idx = [i for i in o if m2[i]]
        ch = np.array_split(np.array(idx), 5)
        return float(np.nanmedian(y[ch[-1]]) - np.nanmedian(y[ch[0]]))
    ud = []
    for u in good:
        m = s.clu == u
        tt, yy = s.t[m], s.row[m] * C.PITCH
        q = s.dur / 5
        f0, f4 = yy[tt < q], yy[tt >= 4 * q]
        if f0.size > 20 and f4.size > 20:
            ud.append(np.median(f4) - np.median(f0))
    d1u = float(np.nanmedian(P[t == 1, 0]) - np.nanmedian(P[t == 2, 0]))
    d1l = float(np.nanmedian(P[t == 1, 1]) - np.nanmedian(P[t == 2, 1]))
    bars = [("probe drift\n(spike registration)", F.DJ[lab]["max_abs_um"], "#555"),
            ("units' depth\n(median unit)", abs(float(np.median(ud))), "#7A6A9A"),
            ("granule-layer\nsource", abs(slide(src)), "#C0392B"),
            ("DS2 sink,\nupper blade", abs(slide(up)), ORANGE),
            ("DS2 sink,\nlower blade", abs(slide(lo)), ORANGE),
            ("DS1 vs DS2 sink,\nupper blade", abs(d1u), BLUE),
            ("DS1 vs DS2 sink,\nlower blade", abs(d1l), BLUE)]
    y = np.arange(len(bars))[::-1]
    b.barh(y, [v for _, v, _ in bars], color=[c for *_, c in bars], height=0.62)
    for yy, (_, v, _) in zip(y, bars):
        b.text(v + 1.5, yy, ("%.1f \u00b5m" if v < 10 else "%.0f \u00b5m") % v, va="center", fontsize=9)
    b.set_yticks(y); b.set_yticklabels([n for n, *_ in bars], fontsize=8.5)
    b.axhline(1.5, color="#BBB", lw=0.8, ls=":")
    b.set_xlabel("\u00b5m\n(top five: first fifth of the session to the last;\nbottom two: the DS1-DS2 gap the split relies on)")
    b.set_title("How big is the slide?", loc="left", fontsize=11, fontweight="bold")
    b.set_xlim(0, max(v for _, v, _ in bars) * 1.25)
    save(fig, "drift_unpack.png")
    return {n.replace("\n", " "): round(v, 1) for n, v, _ in bars}


# ------------------------------------------------------------------ ICA, step by step (m26)
def ica_m26():
    lab = "m26"
    r = C.R[lab]
    rows = C.dentate_rows(r)
    X = gaussian_filter1d(corrected_peak(lab), 0.8, axis=1, mode="nearest")
    Xr = X[:, rows]
    p = PCA().fit(Xr - Xr.mean(axis=0))
    k = int(np.clip(np.searchsorted(np.cumsum(p.explained_variance_ratio_), 0.95) + 1, 2, 8))
    ica = FastICA(n_components=k, whiten="unit-variance", max_iter=5000, tol=1e-6, random_state=0).fit(Xr)
    S0 = ica.transform(Xr)
    sg = np.array([np.sign(skew(S0[:, j])) or 1.0 for j in range(k)])
    # absolute strengths (the unmixing applied to the DS itself, mean included), as sig7 / sig8 use them
    S = (Xr @ ica.components_.T) * sg
    A = ica.mixing_ * sg
    recon_err = float(np.median(np.linalg.norm(S @ A.T - Xr, axis=1) / np.linalg.norm(Xr, axis=1)))
    o8 = S8J["mice"][lab]
    j1, j2 = o8["j1"], o8["j2"]
    # check it is sig8's decomposition
    m1 = F.S8["map1|" + lab][rows]
    cc = abs(np.corrcoef(m1, A[:, j1])[0, 1])
    t = F.PP["final|" + lab]
    sp = split_row(r)
    dep = (rows - sp) * C.PITCH
    score = F.PP["c1|" + lab] - F.PP["c2|" + lab]
    e2 = int(np.where(t == 2)[0][np.argmin(score[t == 2])])
    e1 = int(np.where(t == 1)[0][np.argmax(score[t == 1])])
    sh = np.maximum(S[:, j1], 0) / (np.maximum(S[:, j1], 0) + np.maximum(S[:, j2], 0) + 1e-9)
    em = int(np.argmin(np.abs(sh - 0.5) + (t == 0) * 9))

    def glines(ax):
        for g in ("GU", "GL"):
            ax.axhline((r.landmarks[g] - sp) * C.PITCH, color="#BBB", lw=0.7, ls=(0, (2, 2)))
        ax.axvline(0, color="#CCC", lw=0.6)
        ax.set_ylim(dep[-1], dep[0])

    # a) a DS is a depth profile
    fig, axs = plt.subplots(1, 3, figsize=(12, 4.8), gridspec_kw=dict(width_ratios=[1, 1, 2.4], wspace=0.35))
    for ax, e, nm, col in ((axs[0], e2, "one DS2", ORANGE), (axs[1], e1, "one DS1", BLUE)):
        ax.plot(Xr[e] * F.CSD_UNIT, dep, color=col, lw=2.2)
        ax.fill_betweenx(dep, 0, np.minimum(Xr[e] * F.CSD_UNIT, 0), color=col, alpha=0.18)
        glines(ax)
        ax.set_title(nm, loc="left", fontsize=11, fontweight="bold")
        ax.set_xlabel("CSD (\u00b5A/mm\u00b2)\n\u2190 sink    source \u2192", fontsize=8)
    axs[0].set_ylabel("depth (\u00b5m), 0 = midway between the granule layers")
    o = np.argsort(r.times_s)
    vmax = np.nanpercentile(np.abs(Xr), 98)
    axs[2].imshow(Xr[o].T, aspect="auto", cmap="RdBu_r", vmin=-vmax, vmax=vmax, extent=[0, r.n, dep[-1], dep[0]])
    axs[2].set_title("every DS in the order it happened: one column each", loc="left", fontsize=11, fontweight="bold")
    axs[2].set_xlabel("DSs (time order)")
    axs[2].set_ylim(dep[-1], dep[0])
    save(fig, "ica_a_profile.png")

    # b) the generators
    fig, axs = plt.subplots(1, k, figsize=(1.75 * k, 4.6), sharey=True)
    for j in range(k):
        ax = axs[j]
        col = BLUE if j == j1 else ORANGE if j == j2 else GREY
        ax.plot(A[:, j], dep, color=col, lw=2.4 if col != GREY else 1.6)
        glines(ax)
        ax.set_xticks([])
        nm = "DS1 generator" if j == j1 else "DS2 generator" if j == j2 else "other"
        ax.set_title("%d: %s" % (j + 1, nm), loc="left", fontsize=9, fontweight="bold" if col != GREY else "normal", color=col if col != GREY else "#555")
    axs[0].set_ylabel("depth (\u00b5m)")
    fig.text(0.5, -0.02, "each generator's depth profile (sink to the left; dotted: granule layers)", ha="center", fontsize=9)
    save(fig, "ica_b_generators.png")

    # c) what the DS1 generator does, and three DSs taken apart (centered: the average DS + a dose of each generator)
    S0 = S0 * sg
    avg = ica.mean_
    fig, axs = plt.subplots(1, 5, figsize=(12.5, 4.8), gridspec_kw=dict(width_ratios=[1.3, 1.2, 0.9, 1.2, 0.9], wspace=0.55))
    ax = axs[0]
    dose = float(np.median(S0[t == 1, j1]))
    ax.plot(avg, dep, color="#777", lw=2, label="the average DS")
    ax.plot(avg + dose * A[:, j1], dep, color=BLUE, lw=2, label="average + gen %d" % (j1 + 1))
    ax.plot(avg - dose * A[:, j1], dep, color=ORANGE, lw=2, label="average − gen %d" % (j1 + 1))
    glines(ax); ax.set_xticks([])
    ax.set_title("Generator %d" % (j1 + 1), loc="left", fontsize=11, fontweight="bold")
    ax.legend(frameon=False, fontsize=7.5, loc="upper left", bbox_to_anchor=(0, -0.04))
    ax.set_ylabel("depth (µm)")
    slots = [(axs[1], axs[2]), (axs[3], axs[4])]
    lim = np.abs(S0[[e1, e2]]).max() * 1.1
    for (ax, bx), (e, nm) in zip(slots, ((e2, "a DS2"), (e1, "a DS1"))):
        ax.plot(avg, dep, color="#999", lw=1.4, label="the average DS")
        ax.plot(Xr[e], dep, color="k", lw=2.2, label="this DS")
        glines(ax); ax.set_xticks([])
        ax.set_title(nm, loc="left", fontsize=11, fontweight="bold")
        cols = [BLUE if j == j1 else ORANGE if j == j2 else GREY for j in range(k)]
        bx.barh(np.arange(k)[::-1], S0[e], color=cols)
        bx.set_yticks(np.arange(k)[::-1]); bx.set_yticklabels(["gen %d" % (j + 1) for j in range(k)], fontsize=8)
        bx.axvline(0, color="#999", lw=0.6)
        bx.set_xlabel("dose of each\ngenerator", fontsize=8)
        bx.set_xlim(-lim, lim)
    axs[1].legend(frameon=False, fontsize=7.5, loc="upper left", bbox_to_anchor=(0, -0.04))
    save(fig, "ica_c_decomp.png")

    # d) DS1 vs DS2 generator per DS
    fig, ax = plt.subplots(figsize=(5.6, 4.8))
    for kk, col, nm in ((2, ORANGE, "final DS2"), (0, GREY, "removed"), (1, BLUE, "final DS1")):
        m = t == kk
        ax.scatter(S[m, j2], S[m, j1], s=12 if kk != 1 else 26, color=col, alpha=0.7, lw=0, label="%s (%d)" % (nm, m.sum()))
    ax.set_xlabel("how much of the DS2 generator the DS carries")
    ax.set_ylabel("how much of the DS1 generator the DS carries")
    ax.axhline(0, color="#DDD", lw=0.6); ax.axvline(0, color="#DDD", lw=0.6)
    ax.legend(frameon=False, fontsize=8)
    ax.set_title("m26: the DS1s are the DSs that switch the DS1 generator on", loc="left", fontsize=10, fontweight="bold")
    save(fig, "ica_d_scatter.png")

    # e) the plane
    fig, ax = plt.subplots(figsize=(6.2, 5.0))
    Pp = F.S8["P|raw|" + lab]
    ti = F.PP["ica|" + lab]
    for kk, col in ((2, ORANGE), (3, GREEN), (1, BLUE)):
        m = ti == kk
        ax.scatter(Pp[m, 0], Pp[m, 1], s=10 if kk == 2 else 24, color=col, alpha=0.6, lw=0, label="ICA's DS%d (%d)" % (kk, m.sum()))
    for j, nm, col in ((j1, "DS1 generator's sinks", BLUE), (j2, "DS2 generator's sinks", ORANGE)):
        um = o8["comps"][j]["um"]
        ax.plot(*um, marker="X", ms=14, color=col, mec=INK, mew=1.2)
        ax.annotate(nm, um, textcoords="offset points", xytext=(8, 6), fontsize=8.5, color=INK)
    ax.set_xlabel("upper-blade sink: \u00b5m outward from its granule layer")
    ax.set_ylabel("lower-blade sink: \u00b5m outward from its granule layer")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    ax.set_title("Each DS as one dot: where its two sinks sit", loc="left", fontsize=10, fontweight="bold")
    save(fig, "ica_e_plane.png")
    return dict(k=k, map_check=round(float(cc), 3), e_mixed=em, recon_err=round(recon_err, 3))


# ------------------------------------------------------------------ ICA alone: three outcomes
def ica_outcomes():
    labs = ["m60", "m59", "m22"]
    fig, axs = plt.subplots(2, 3, figsize=(13, 8.4), gridspec_kw=dict(height_ratios=[1.15, 1], hspace=0.42, wspace=0.3))
    for i, lab in enumerate(labs):
        r, raw, cor, a_raw, a_cor, typs = F.data(lab)
        ti = typs[2]
        P = F.S8["P|raw|" + lab]
        o8 = S8J["mice"][lab]
        ax = axs[0, i]
        for kk, col in ((2, ORANGE), (3, GREEN), (1, BLUE)):
            m = ti == kk
            ax.scatter(P[m, 0], P[m, 1], s=8 if kk == 2 else 22, color=col, alpha=0.55, lw=0, label="DS%d (%d)" % (kk, m.sum()))
        for j, c in enumerate(o8["comps"]):
            if c["um"][0] is None or c["um"][1] is None:
                continue
            col = BLUE if j == o8["j1"] else ORANGE if j == o8["j2"] else "#777"
            ax.plot(*c["um"], marker="X", ms=12 if col != "#777" else 9, color=col, mec=INK, mew=1.0)
            if j == o8["j1"]:
                ax.annotate("ICA's DS1\ngenerator", c["um"], textcoords="offset points", xytext=(-14, -30), fontsize=8,
                            ha="right", bbox=dict(fc="white", ec="none", alpha=0.8, pad=1))
        sp = F.SEPS[lab] if hasattr(F, "SEPS") else json.load(open(os.path.join(D, "pipe_seps.json")))[lab]
        f = lambda s: "n/a" if s is None else "%.2f" % s
        ttl = {"m60": "m60: ICA rescues it", "m59": "m59: ICA picks the nearer of two generators",
               "m22": "m22: nothing to unmix"}[lab]
        ax.set_title("%s\nseparation %s (old) \u2192 %s (ICA)" % (ttl, f(sp[0]), f(sp[2])), loc="left", fontsize=10, fontweight="bold")
        ax.set_xlabel("upper-blade sink (\u00b5m outward)"); ax.set_ylabel("lower-blade sink (\u00b5m outward)")
        ax.legend(frameon=False, fontsize=7.5, loc="lower right")
        bx = axs[1, i]
        rows = C.dentate_rows(r)
        spr = split_row(r)
        dep = (rows - spr) * C.PITCH
        for kk, col in ((2, ORANGE), (1, BLUE)):
            m = ti == kk
            if m.any():
                bx.plot(a_cor[m][:, rows].mean(0) * F.CSD_UNIT, dep, color=col, lw=2.2, label="ICA's DS%d" % kk)
        for g in ("GU", "GL"):
            bx.axhline((r.landmarks[g] - spr) * C.PITCH, color="#BBB", lw=0.7, ls=(0, (2, 2)))
        bx.axvline(0, color="#CCC", lw=0.6)
        bx.set_ylim(dep[-1], dep[0])
        bx.set_xlabel("mean CSD (\u00b5A/mm\u00b2), sink left")
        bx.set_ylabel("depth (\u00b5m)")
        bx.legend(frameon=False, fontsize=8)
    save(fig, "ica_outcomes.png")


# ------------------------------------------------------------------ the cells' side (ev4's functions)
def ev4_namespace():
    src = open(os.path.join(HERE, "ev4_cells_pick.py"), encoding="utf-8").read()
    src = src.replace('"data", "sig8.npz"', '"data", "pipe_sig8.npz"').replace('"data", "sig8.json"', '"data", "pipe_sig8.json"')
    src = src.split('out, save = {"unit_signature"')[0]
    G = {"__file__": os.path.join(HERE, "ev4_cells_pick.py"), "__name__": "ev4ns"}
    argv = sys.argv
    sys.argv = ["ev4", "ks", "m26,m61", "30"]
    exec(compile(src, "ev4_cells_pick.py", "exec"), G)
    sys.argv = argv
    return G


def outward_and_pick(G):
    lab = "m59"
    r = C.R[lab]
    P = G["Z"]["P|raw|" + lab]
    ok = np.isfinite(P).all(axis=1)
    Pk = P[ok]
    z, _ = G["unit_z"](lab)
    zk = z[ok]
    o8 = G["S8"]["mice"][lab]
    m2 = np.array(o8["comps"][o8["j2"]]["um"])
    mid = np.median(Pk, axis=0)
    # --- outward
    fig, (a, b) = plt.subplots(1, 2, figsize=(12.5, 5.2), gridspec_kw=dict(width_ratios=[1, 1.5], wspace=0.3))
    rr, raw, cor, a_raw, a_cor, typs = F.data(lab)
    rows = C.dentate_rows(r)
    spr = split_row(r)
    dep = (rows - spr) * C.PITCH
    mu = a_cor[:, rows].mean(0) * F.CSD_UNIT
    a.plot(mu, dep, color=INK, lw=2)
    gu, gl = (r.landmarks["GU"] - spr) * C.PITCH, (r.landmarks["GL"] - spr) * C.PITCH
    for g in (gu, gl):
        a.axhline(g, color="#BBB", lw=0.8, ls=(0, (2, 2)))
    a.axvline(0, color="#CCC", lw=0.6)
    xa = mu.min() * 0.85
    a.annotate("", xy=(xa, gu - 200), xytext=(xa, gu - 15), arrowprops=dict(arrowstyle="->", color=BLUE, lw=2))
    a.annotate("", xy=(xa, gl + 200), xytext=(xa, gl + 15), arrowprops=dict(arrowstyle="->", color=BLUE, lw=2))
    a.text(xa * 0.95, gu - 110, "outward\n(upper blade)", color=BLUE, fontsize=9, ha="left",
           bbox=dict(fc="white", ec="none", alpha=0.85, pad=1))
    a.text(xa * 0.95, gl + 110, "outward\n(lower blade)", color=BLUE, fontsize=9, ha="left", va="top",
           bbox=dict(fc="white", ec="none", alpha=0.85, pad=1))
    a.text(mu.max() * 0.1, (gu + gl) / 2, "granule\nlayers", fontsize=8.5, color="#777", va="center")
    a.set_ylim(dep[-1], dep[0])
    a.set_xlabel("m59's mean CSD (\u00b5A/mm\u00b2), sink left"); a.set_ylabel("depth (\u00b5m)")
    a.set_title("Outward = away from the granule layer,\ninto the molecular layer, on each blade", loc="left", fontsize=10, fontweight="bold")
    b.scatter(Pk[:, 0], Pk[:, 1], s=8, color="#BBB", lw=0, label="every DS")
    b.plot(*mid, marker="o", ms=10, color=INK)
    b.annotate("the typical DS\n(median of all)", mid, textcoords="offset points", xytext=(-95, 55), fontsize=8.5,
               arrowprops=dict(arrowstyle="-", color=INK, lw=0.8))
    th = G["OUTWARD"] * mid
    xl = (np.nanmin(Pk[:, 0]) - 10, np.nanmax(Pk[:, 0]) + 30); yl = (np.nanmin(Pk[:, 1]) - 10, np.nanmax(Pk[:, 1]) + 30)
    b.axvline(th[0], color=BLUE, ls="--", lw=1.2); b.axhline(th[1], color=BLUE, ls="--", lw=1.2)
    b.fill_between([th[0], xl[1]], th[1], yl[1], color=BLUE, alpha=0.07)
    b.text(th[0] + 3, yl[1] - 6, "1.25 \u00d7 the typical DS on BOTH blades:\ncandidate DS1 generators", color=BLUE, fontsize=8.5, va="top")
    for j, c in enumerate(o8["comps"]):
        if c["um"][0] is None or c["um"][1] is None:
            continue
        um = np.array(c["um"], float)
        cand = (um >= th).all() and j != o8["j2"]
        b.plot(*um, marker="X", ms=12, color=BLUE if cand else ORANGE if j == o8["j2"] else "#777", mec=INK, mew=1)
        b.annotate("gen %d" % (j + 1) + (" (DS2 generator)" if j == o8["j2"] else ""), um, textcoords="offset points",
                   xytext=(7, -14) if j != o8["j2"] else (-12, 12), ha="left" if j != o8["j2"] else "right", fontsize=8,
                   bbox=dict(fc="white", ec="none", alpha=0.8, pad=1))
    b.set_xlim(*xl); b.set_ylim(*yl)
    b.set_xlabel("upper-blade sink (\u00b5m outward from its granule layer)")
    b.set_ylabel("lower-blade sink (\u00b5m outward)")
    b.set_title("m59: which generators count as outward", loc="left", fontsize=10, fontweight="bold")
    save(fig, "outward.png")

    # --- the cells pick (m59)
    cands = []
    for k, c in enumerate(o8["comps"]):
        um = c["um"]
        if k == o8["j2"] or um[0] is None or um[1] is None:
            continue
        um = np.array(um, float)
        if (um >= G["OUTWARD"] * mid).all():
            pC, tC, _, parC = G["run"](Pk, None, um, m2, None, True, boot=False)
            cands.append(dict(k=k, um=um, t=tC, llr=float(G["unit_llr"](zk[tC == 1]).sum()), ica=(k == o8["j1"])))
    tB = np.asarray(F.PP["both|" + lab])[ok]
    n = len(cands)
    fig, axs = plt.subplots(2, n + 1, figsize=(4.4 * (n + 1), 8.6), gridspec_kw=dict(height_ratios=[1.1, 1], hspace=0.45, wspace=0.32))
    best = max(cands, key=lambda c: c["llr"])
    for i, c in enumerate(cands + [dict(final=True)]):
        ax, bx = axs[0, i], axs[1, i]
        tt = tB if c.get("final") else c["t"]
        for kk, col in ((2, ORANGE), (3, GREEN), (1, BLUE)):
            m = tt == kk
            ax.scatter(Pk[m, 0], Pk[m, 1], s=8 if kk == 2 else 24, color=col, alpha=0.55, lw=0, label="DS%d (%d)" % (kk, m.sum()))
        if not c.get("final"):
            ax.plot(*c["um"], marker="X", ms=13, color=BLUE, mec=INK, mew=1)
            ttl = "Candidate: gen %d%s\nsinks alone split the DSs" % (c["k"] + 1, " (ICA's own pick)" if c["ica"] else "")
        else:
            ttl = "Kept: gen %d, then sinks AND\ncells weigh in on every DS" % (best["k"] + 1)
        ax.set_title(ttl, loc="left", fontsize=10, fontweight="bold")
        ax.set_xlabel("upper-blade sink (\u00b5m outward)"); ax.set_ylabel("lower-blade sink (\u00b5m outward)")
        ax.legend(frameon=False, fontsize=8, loc="lower right")
        z1, z2 = zk[tt == 1], zk[tt == 2]
        parts = bx.violinplot([z2, z1] if z1.size > 1 else [z2], positions=[0, 1][: 2 if z1.size > 1 else 1], showmedians=True, widths=0.7)
        for pc, col in zip(parts["bodies"], [ORANGE, BLUE]):
            pc.set_facecolor(col); pc.set_alpha(0.35)
        bx.scatter(np.ones(z1.size) + np.random.default_rng(0).uniform(-0.08, 0.08, z1.size), z1, s=14, color=BLUE, zorder=3)
        bx.set_xticks([0, 1]); bx.set_xticklabels(["its DS2s", "its DS1s"])
        bx.set_ylabel("cells' firing beyond what the DS's size predicts (z)")
        bx.axhline(0, color="#DDD", lw=0.6)
        u = mannwhitneyu(z1, z2, alternative="less") if z1.size > 1 else None
        if not c.get("final"):
            txt = "DS1s' cells: median z %.2f\nP (quieter than DS2s) %s\ncells' score %+.1f%s" % (
                np.median(z1), "n/a" if u is None else "%.2g" % u.pvalue, c["llr"], "  \u2190 best" if c is best else "")
        else:
            txt = "DS1s' cells: median z %.2f\nP (quieter than DS2s) %s" % (np.median(z1), "n/a" if u is None else "%.2g" % u.pvalue)
        bx.text(0.02, 0.98, txt, transform=bx.transAxes, va="top", fontsize=8.5,
                bbox=dict(fc="white", ec="#DDD", boxstyle="round,pad=0.3"))
        bx.set_ylim(min(-6, float(np.nanmin(zk)) - 0.6), max(6, float(np.nanmax(zk)) + 0.6))
    save(fig, "cellspick.png")
    return [dict(k=c["k"] + 1, um=c["um"].round(0).tolist(), llr=round(c["llr"], 1), ica=c["ica"],
                 n1=int((c["t"] == 1).sum())) for c in cands]


def m59_vs(G):
    lab = "m59"
    r, raw, cor, a_raw, a_cor, typs = F.data(lab)
    rows = C.dentate_rows(r)
    spr = split_row(r)
    dep = (rows - spr) * C.PITCH
    z, _ = G["unit_z"](lab)
    tt = F.MU["psth_t"] * 1000
    ps = F.MU["psth|" + lab]
    base = ps[:, (tt >= -100) & (tt <= -60)].mean()
    P = F.S8["P|raw|" + lab]
    c1 = F.PP["c1|" + lab]
    ref = {}
    for l in ("m26", "m61", "m60"):
        tf = F.PP["final|" + l]
        ref[l] = np.nanmedian(F.S8["P|raw|" + l][tf == 1], axis=0)
    fig, axs = plt.subplots(2, 3, figsize=(14.5, 8.6), gridspec_kw=dict(width_ratios=[1, 1, 1.35], hspace=0.45, wspace=0.35))
    stats = {}
    for i, (nm, t) in enumerate((("ICA alone", typs[2]), ("ICA + the cells (final)", typs[4]))):
        ax, bx = axs[0, i], axs[1, i]
        for kk, col in ((2, ORANGE), (1, BLUE)):
            m = t == kk
            ax.plot(a_cor[m][:, rows].mean(0) * F.CSD_UNIT, dep, color=col, lw=2.2, label="DS%d (%d)" % (kk, m.sum()))
            y = np.convolve(ps[m].mean(0) / base, np.ones(3) / 3, mode="same")
            bx.plot(tt, y, color=col, lw=2, label="DS%d" % kk)
        for g in ("GU", "GL"):
            ax.axhline((r.landmarks[g] - spr) * C.PITCH, color="#BBB", lw=0.7, ls=(0, (2, 2)))
        ax.axvline(0, color="#CCC", lw=0.6)
        ax.set_ylim(dep[-1], dep[0])
        ax.set_title("m59, %s:\nmean CSD per group" % nm, loc="left", fontsize=10, fontweight="bold")
        ax.set_xlabel("CSD (\u00b5A/mm\u00b2), sink left"); ax.set_ylabel("depth (\u00b5m)")
        ax.legend(frameon=False, fontsize=8)
        bx.axvline(0, color="#CCC", lw=0.6)
        bx.set_xlim(-60, 120); bx.set_xlabel("ms from the DS peak"); bx.set_ylabel("dentate firing (\u00d7 baseline)")
        bx.set_title("its cells", loc="left", fontsize=10, fontweight="bold")
        bx.legend(frameon=False, fontsize=8)
        m1 = t == 1
        u = mannwhitneyu(z[m1], z[t == 2], alternative="less")
        stats[nm] = dict(n1=int(m1.sum()), z1=float(np.median(z[m1])), p=float(u.pvalue), cos1=float(np.mean(c1[m1])),
                         sink=np.nanmedian(P[m1], axis=0).round(0).tolist())
    # the third column: the scorecard
    cx = axs[0, 2]
    cx.axis("off")
    a, b = stats["ICA alone"], stats["ICA + the cells (final)"]
    refu = "%d-%d" % (min(v[0] for v in ref.values()), max(v[0] for v in ref.values()))
    refl = "%d-%d" % (min(v[1] for v in ref.values()), max(v[1] for v in ref.values()))
    rows_t = [["", "ICA\nalone", "ICA +\ncells"],
              ["DS1s", "%d" % a["n1"], "%d" % b["n1"]],
              ["DS1s' cells (median z)", "%.2f" % a["z1"], "%.2f" % b["z1"]],
              ["P, DS1 cells quieter", "%.2g" % a["p"], "%.2g" % b["p"]],
              ["DS1 sink, upper blade (\u00b5m out)\nother controls' DS1s: " + refu, "%d" % a["sink"][0], "%d" % b["sink"][0]],
              ["DS1 sink, lower blade (\u00b5m out)\nother controls' DS1s: " + refl, "%d" % a["sink"][1], "%d" % b["sink"][1]],
              ["match to other controls'\nDS1 shape (cosine)", "%.2f" % a["cos1"], "%.2f" % b["cos1"]]]
    tb = cx.table(cellText=rows_t, loc="upper left", cellLoc="center", colWidths=[0.62, 0.19, 0.19])
    tb.auto_set_font_size(False); tb.set_fontsize(8.5); tb.scale(1, 2.6)
    for (ii, jj), c in tb.get_celld().items():
        if ii == 0:
            c.set_text_props(fontweight="bold"); c.set_facecolor("#EEF2F7")
        if jj == 2 and ii > 0:
            c.set_facecolor("#EAF4EA")
    cx.set_title("Scorecard", loc="left", fontsize=10, fontweight="bold")
    axs[1, 2].axis("off")
    save(fig, "m59_vs.png")
    return stats, ref


if __name__ == "__main__":
    out = {}
    pj = os.path.join(D, "pipes.json")
    out["drift"] = drift_unpack()
    out["ica"] = ica_m26()
    ica_outcomes()
    G = ev4_namespace()
    out["cands"] = outward_and_pick(G)
    st, ref = m59_vs(G)
    out["m59_vs"] = st
    out["ref_ds1_sinks"] = {k: v.round(0).tolist() for k, v in ref.items()}
    json.dump(out, open(os.path.join(D, "deck2_facts_a.json"), "w"), indent=1, default=float)
    print(json.dumps(out, indent=1, default=float))
