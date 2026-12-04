"""KCNT1 prelude: the PTEN quality-check page (deep_qc11.py, round 11) for each KCNT1 recording, showing which DS1 / DS2
classifier won. Three rows that read the same way (the classifier used, the conventional boundary on the PCA plane,
the boundary optimized for the separation index), each with the PCA plane, every event, the DS1 and DS2 means and the
sink amplitudes; the winner (FINAL OPTIMIZED SEPARATION) by the rule of dsdata.Rec._set_winner. Changed from PTEN:
genotype in place of knockout, 20 um per contact (the PTEN page drew 50), KCNT1 notes.

  KV=3 KSET=v6 KQC_OUT=<folder> python kqc.py        (run where the deep-round pickles are, or set KDEEP)
"""
import os
import pickle
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np  # noqa: E402
import kqc_figs as G  # noqa: E402
from kqc_figs import D2, plt, recs, full, W, INK, MUTE, HAIR, C_DS1, C_DS2, C_DS3, CSD_CMAP, FS, FS_S, SP  # noqa: E402
HS = SP / 2.0
COLS = {1: C_DS1, 2: C_DS2, 3: C_DS3}
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

OUT = os.environ.get("KQC_OUT", os.path.join(HERE, "kqc_out"))
sys.path.insert(0, os.environ.get("KBAT", "/gpfs2/scratch/sakhava1/kcnt1_n10/battery"))
import dsdata  # noqa: E402
import normcurves as NC  # noqa: E402
KSET = os.environ.get("KSET", "v6")
RECS = {r_.lab: r_ for r_ in dsdata.load(KSET)}
G.GENO.update({r_.lab: r_.group for r_ in RECS.values()})
GROUPS = {g_: [r_ for r_ in RECS.values() if r_.ok and r_.group == g_] for g_ in ("WT", "Het", "Hom")}
os.makedirs(OUT, exist_ok=True)
NOTES = [
    "Names.  DS1 is the type whose sink sits farther from the cell layer, checked in both blades (Jarvis's own rule can name them the other way "
    "round when both types share the upper sink contact).",
    "Each row is one way of classifying the same events, drawn the same way. Colors: DS1 blue, DS2 orange, named in every row by where the sink "
    "sits (as in row 1 where that cannot be decided).",
    "Depth.  Dashed lines: the limits of the analyzed band (the contacts the classifiers saw). The range is widened 5 contacts past each limit, "
    "and further while a sink is still above its noise floor there; gray: a bad contact outside the band.",
    "PCA plane.  Row 1: the boundary used, in red, when it lies on this plane.  Row 2: dashed, k-means cut on PC1; solid, two-Gaussian mixture "
    "with a straight boundary; dotted, mixture with a curved boundary; thick, the one drawn in this row.  Row 3: boundaries chosen to maximize "
    "the separation index with each type 5% of events or more; thin solid, line; thick dotted, curve (drawn in this row). Held out: fitted on a "
    "random half of the events, scored on the other half (mean of 5).",
    "Sink amplitude.  Mean sink of each type on one scale. Dashed: the noise floor of each mean (99th percentile of the mean's |CSD| more than "
    "30 ms from the DS peak, in the band). Ticks at the right: sink centroid above the floor, over the widened range (DS2 inner column, DS1 "
    "outer). A faint tick: that sink is under its noise floor; the tick marks its peak.",
    "DS3.  An event whose relative sink, (outer − middle) / (outer + middle), is within ±0.5 (Tarcsay et al. 2025); the outer and middle layer "
    "contacts are where DS1's and DS2's mean sinks peak in this row's classification, looked for past the analyzed band too (5 contacts), on "
    "the cell layer's far side. Sink panels: DS1 and DS2 as classified; DS3 alone; DS1 and DS2 with the DS3 events taken out. One scale across "
    "the three.",
    "Green label and bar, FINAL OPTIMIZED SEPARATION: the row whose DS1 and DS2 have the highest separation index once DS3 is taken out (each "
    "type keeping 5 events or more). Where DS3 is not measurable the row keeps its index as classified.",
]
NOTE_FS, NOTE_TOP, NOTE_STEP = FS_S - 0.6, 343.0, 2.9


def _note_lines():
    """Wrap every note to the page width at one size, measured in the font this machine draws with (DejaVu Sans on the VACC is wider than
    Arial), so no line is shrunk on its own; a note's later lines are indented."""
    import textwrap
    f = plt.figure(figsize=(W / 25.4, 2.0))
    rend = f.canvas.get_renderer()
    avail = (W - 4.0 - 5.0) / 25.4 * f.dpi
    out = []
    for p_ in NOTES:
        t = f.text(0, 0.5, p_, fontsize=NOTE_FS)
        wpx = t.get_window_extent(rend).width
        cpl = max(60, int(len(p_) * avail / max(1.0, wpx) * 0.95))
        tw = lambda c: textwrap.TextWrapper(width=c, subsequent_indent="    ").wrap(p_)
        n_, best = len(tw(cpl)), cpl
        for c in range(cpl - 1, int(cpl * 0.6), -1):     # the narrowest width that keeps the line count: even lines, no widow
            if len(tw(c)) != n_:
                break
            best = c
        out += tw(best)
        t.remove()
    plt.close(f)
    return out


NOTE_LINES = _note_lines()
H = max(380.0, NOTE_TOP + NOTE_STEP * len(NOTE_LINES) + 3.0)
RED, PURPLE = "#B5361F", "#6A3D9A"
NAMES = {"bite": "Bite line", "pca": "PCA, k-means", "pca_gap": "PCA + gap", "delta": "Delta", "delta_mid": "Delta middle",
         "pca_gmm_line": "PCA, mixture (line)", "pca_gmm_curve": "PCA, mixture (curve)",
         "opt_line": "PCA, index-optimized (line)", "opt_curve": "PCA, index-optimized (curve)"}
ROWS = {"": "both sinks", "_top": "upper sink", "_bottom": "lower sink"}
ON_PLANE = ("pca", "pca_gmm_line", "pca_gmm_curve")
PCA2 = pickle.load(open(os.path.join(G.DEEP, "deep_pca2_v%s.pkl" % os.environ.get("KV", "1")), "rb"))
OPT = pickle.load(open(os.path.join(G.DEEP, "deep_opt_v%s.pkl" % os.environ.get("KV", "1")), "rb"))
OPT2 = pickle.load(open(os.path.join(G.DEEP, "deep_opt2_v%s.pkl" % os.environ.get("KV", "1")), "rb"))
DS3 = pickle.load(open(os.path.join(G.DEEP, "deep_ds3_v%s.pkl" % os.environ.get("KV", "1")), "rb"))
DS3_CUT = 0.5


def si_sub(d, t3):
    """The whole-band separation index of DS1 against DS2 among the events
    that are still DS1 or DS2 in `t3`."""
    Wd = (OPT2.get(d["gid"]) or {}).get("W") or {}
    if "both" not in Wd:
        return None
    keep = np.where((t3 == 1) | (t3 == 2))[0]
    W0 = Wd["both"][np.ix_(keep, keep)].astype(float).copy()
    np.fill_diagonal(W0, 0.0)
    m = t3[keep] == 1
    na, nb = int(m.sum()), int((~m).sum())
    if na < 2 or nb < 2:
        return None
    Wm = W0 @ m
    saa, sab = float(m @ Wm), float((~m) @ Wm)
    sbb = float(W0.sum()) - saa - 2.0 * sab
    return 1.0 - (sab / (na * nb)) / ((saa / (na * (na - 1)) + sbb / (nb * (nb - 1))) / 2.0)


def ds3_info(d, key, ty, si0):
    """DS3 under one classification: which events score within +-0.5 on
    the relative sink (Tarcsay et al. 2025), and how well DS1 and DS2
    separate without them. `final` is None when a type is left with under
    5 events."""
    src = RECS[d["lab"]].ds3w.get(key)
    n = ty.size
    if src is None or src.get("why") or "score" not in src:
        return {"ok": False, "mask": np.zeros(n, bool), "t3": ty.copy(), "final": si0, "n1": int((ty == 1).sum()), "n2": int((ty == 2).sum())}
    sc = np.asarray(src["score"], float)
    mask = np.isfinite(sc) & (np.abs(sc) <= DS3_CUT)
    t3 = np.where(mask, 3, ty)
    n1, n2 = int((t3 == 1).sum()), int((t3 == 2).sum())
    return {"ok": True, "mask": mask, "t3": t3, "unsc": int((~np.isfinite(sc)).sum()), "gap": src["gap_um"],
            "n1": n1, "n2": n2, "final": si_sub(d, t3) if min(n1, n2) >= dsdata.MIN_N else None}


def blade_si(d, ty):
    """The separation index of classification `ty` in each blade (that
    blade's own sink overlap): (upper, lower), or None."""
    Wd = (OPT2.get(d["gid"]) or {}).get("W") or {}
    if "top" not in Wd or "bottom" not in Wd:
        return None
    out = []
    for k in ("top", "bottom"):
        W0 = Wd[k].astype(float).copy()
        np.fill_diagonal(W0, 0.0)
        m = ty == 1
        na, nb = int(m.sum()), int((~m).sum())
        if na < 2 or nb < 2:
            return None
        Wm = W0 @ m
        saa, sab = float(m @ Wm), float((~m) @ Wm)
        sbb = float(W0.sum()) - saa - 2.0 * sab
        out.append(1.0 - (sab / (na * nb)) / ((saa / (na * (na - 1)) + sbb / (nb * (nb - 1))) / 2.0))
    return out
for d_ in recs:
    for k_, v_ in (PCA2.get(d_["gid"], {}).get("fits") or {}).items():
        if "err" not in v_ and v_.get("si") is not None:
            d_["splits"][k_] = dict(v_, x=PCA2[d_["gid"]]["X"][:, 0], why="not scored for DS3")


def word(si):
    return ""


def full_name(m):
    base = m.replace("_top", "").replace("_bottom", "")
    return NAMES[base] + ("" if base.startswith("pca_gmm") or base.startswith("opt_") else ", " + ROWS[m[len(base):]])


def eligible(e, n):
    return min(e["n1"], e["n2"]) >= max(5, 0.05 * n)


MARGIN, MARGIN_MOST = 5, 12


def extent(d, ty):
    """The whole-shank rows to draw: the analyzed band and 5 contacts a
    side, widened (to 12) while either type's mean sink is still above its
    noise floor at that end. Bad contacts are skipped over, never an end."""
    F = full[d["gid"]]
    na = F["nums_all"]
    a, b = na.index(d["ns"][0]), na.index(d["ns"][-1])
    tt = F["tt"]
    at0 = F["csd_ev"][:, :, np.abs(tt) <= 3.0].mean(axis=2).astype(float)
    base = np.abs(tt) > 30
    sink, floor = {}, {}
    for c in (1, 2):
        sink[c] = np.maximum(-at0[ty == c].mean(axis=0), 0.0)
        floor[c] = float(np.percentile(np.abs(F["csd_ev"][ty == c][:, a:b + 1, :].astype(float).mean(axis=0)[:, base]), 99))
    n_r = at0.shape[1]
    lo, hi = max(0, a - MARGIN), min(n_r - 1, b + MARGIN)
    while lo > max(0, a - MARGIN_MOST) and any(sink[c][lo] > floor[c] for c in (1, 2)):
        lo -= 1
    while hi < min(n_r - 1, b + MARGIN_MOST) and any(sink[c][hi] > floor[c] for c in (1, 2)):
        hi += 1
    return lo, hi


def sinks_of(d, ty, ext, classes=(1, 2)):
    """DS1 and DS2 under any classification `ty`, over the rows `ext`
    (extent): the mean CSD and sink (max(0, -CSD) of the mean) with s.e.m.
    by depth, each mean's noise floor (99th percentile of the mean's |CSD|
    more than 30 ms from the DS, in the analyzed band), and per blade DS1's
    peak sink over its floor, each type's sink centroid above its floor
    and the offset (DS1 distal to DS2) where both clear their floors."""
    F = full[d["gid"]]
    na = F["nums_all"]
    a, b = na.index(d["ns"][0]), na.index(d["ns"][-1])
    lo, hi = ext
    rows = np.arange(lo, hi + 1)
    bad = np.array([na[r] in F["bad"] and not (a <= r <= b) for r in rows])
    ev = F["csd_ev"][:, lo:hi + 1, :].astype(float)
    tt = F["tt"]
    at0 = ev[:, :, np.abs(tt) <= 3.0].mean(axis=2)
    at0[:, bad] = np.nan
    base = np.abs(tt) > 30
    mid = (a + b) / 2.0
    cut = a + d["hump_cut"] - lo
    out = {"dep": (rows - mid) * SP, "band": ((a - mid) * SP - HS, (b - mid) * SP + HS), "at0": at0, "inband": (rows >= a) & (rows <= b),
           "sink": {}, "se": {}, "floor": {}, "cen": {}, "peak": {}, "mu": {}, "mse": {}}
    classes = tuple(c for c in classes if (ty == c).any())
    out["classes"] = classes
    for c in classes:
        k = max(int((ty == c).sum()), 1)
        mu = at0[ty == c].mean(axis=0)
        out["mu"][c], out["mse"][c] = mu, at0[ty == c].std(axis=0) / np.sqrt(k)
        out["sink"][c], out["se"][c] = np.maximum(-mu, 0.0), out["mse"][c]
        out["floor"][c] = float(np.percentile(np.abs(ev[ty == c][:, a - lo:b - lo + 1, :].mean(axis=0)[:, base]), 99))
        cs, pk, pd_ = [], [], []
        for l_, h_ in ((0, cut), (cut, rows.size)):
            sk = np.nan_to_num(out["sink"][c][l_:h_])
            pk.append(float(sk.max()))
            pd_.append(float(out["dep"][l_:h_][int(np.argmax(sk))]))
            w = np.maximum(sk - out["floor"][c], 0.0)
            cs.append(float((w * out["dep"][l_:h_]).sum() / w.sum()) if w.sum() > 0 else None)
        out["cen"][c], out["peak"][c] = cs, pk
        out.setdefault("pkdep", {})[c] = pd_
    if 1 in classes and 2 in classes:
        out["clear"] = [out["peak"][1][b_] / max(out["floor"][1], 1e-12) for b_ in (0, 1)]
        out["out"] = [None if out["cen"][1][b_] is None or out["cen"][2][b_] is None
                      else round((out["cen"][2][b_] - out["cen"][1][b_]) * (1 if b_ == 0 else -1)) for b_ in (0, 1)]
    return out


def top_of(I):
    return max([float(np.nanmax(I["sink"][c] + I["se"][c])) for c in I["classes"]] or [0.0])


def draw_sinks(ax, I, top=None):
    top = top or top_of(I) or 1.0
    for c in sorted(I["classes"], reverse=True):
        col = COLS[c]
        sk, se = I["sink"][c] / top, I["se"][c] / top
        ax.fill_betweenx(I["dep"], np.maximum(sk - se, 0), sk + se, color=col, alpha=0.25, lw=0)
        ax.plot(sk, I["dep"], color=col, lw=0.9)
        ax.axvline(I["floor"][c] / top, color=col, lw=0.6, ls=(0, (2, 2)))
        x0 = 1.16 if c == 1 else 1.0
        for b_, y in enumerate(I["cen"][c]):
            if y is not None:
                ax.plot([x0, x0 + 0.12], [y, y], color=col, lw=1.4, solid_capstyle="butt", clip_on=False)
            else:
                ax.plot([x0, x0 + 0.12], [I["pkdep"][c][b_]] * 2, color=col, lw=1.4, alpha=0.3, solid_capstyle="butt", clip_on=False)
    ax.set_xlim(0, 1.05)
    ax.set_xticks([0])
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)


def band_lines(ax, I, word=False):
    for y in I["band"]:
        ax.axhline(y, color=INK, lw=0.5, ls=(0, (4, 2)), alpha=0.7)
    if word:
        ax.text(1.0, I["band"][0], "band ", transform=ax.get_yaxis_transform(), fontsize=FS_S - 0.5, ha="right", va="bottom", color=INK)


def sink_words(I):
    bits = []
    for b, nm in ((0, "upper blade"), (1, "lower blade")):
        if I["cen"][2][b] is None:
            bits.append("%s: DS2 sink under its noise floor" % nm)
        elif I["out"][b] is None:
            bits.append("%s: DS1 sink %.1f× its noise floor, under it" % (nm, I["clear"][b]))
        else:
            bits.append("%s: DS1 sink %.1f× its noise floor, centroid %d µm %s to DS2's" % (
                nm, I["clear"][b], abs(I["out"][b]), "distal" if I["out"][b] >= 0 else "proximal"))
    return "Sinks.  " + ";   ".join(bits) + "."


def ev(n, word="event"):
    """1 event, 2 events."""
    return "%d %s%s" % (n, word, "" if n == 1 else "s")


def row(fig, y0, d, num, title, sub, colr, ty, order_x, plane, heads, ext, badge=None, D3=None, extra=None):
    """One classification, in six columns. y0: the top of the row (mm)."""
    ax_mm = lambda x, y, w, h: G.ax_mm(fig, H, x, y, w, h)
    fig.add_artist(Rectangle((4 / W, 1 - (y0 + 5.4) / H), 1.2 / W, 5.4 / H, color=colr, lw=0, transform=fig.transFigure))
    fig.text(7 / W, 1 - (y0 + 1.6) / H, "%d   %s" % (num, title), fontsize=7.5, fontweight="bold", ha="left", va="center", color=colr)
    if badge:
        fig.text(179 / W, 1 - (y0 + 1.6) / H, badge, fontsize=6.5, fontweight="bold", ha="right", va="center", color="white",
                 bbox=dict(boxstyle="round,pad=0.35", fc="#1B7F4B", ec="none"))
        fig.add_artist(Rectangle((2.2 / W, 1 - (y0 + 66.0) / H), 0.8 / W, 66.0 / H, color="#1B7F4B", lw=0, transform=fig.transFigure))
    bs = blade_si(d, ty)
    if bs is not None:
        sub = sub.replace(".   DS1 ", " (upper blade %.2f, lower blade %.2f, mean %.2f).   DS1 " % (bs[0], bs[1], (bs[0] + bs[1]) / 2.0), 1)
    fig.text(7 / W, 1 - (y0 + 4.6) / H, sub, fontsize=FS_S, ha="left", va="center", color=INK)
    I = sinks_of(d, ty, ext)
    fig.text(7 / W, 1 - (y0 + 7.4) / H, sink_words(I), fontsize=FS_S, ha="left", va="center", color=MUTE)
    n = ty.size
    if not D3["ok"]:
        w3 = ("DS3.  Cannot be scored under this classification: DS1's and DS2's mean sinks peak at the same contact, so outer and middle "
              "cannot be told apart. That is not 'no DS3': the events are one type here.")
    else:
        k3 = int(D3["mask"].sum())
        w3 = "DS3.  %s (%.0f%%) %s within ±0.5 (layer contacts %d µm apart); %s %s their type.   Without DS3: %s; DS1 %d, DS2 %d." % (
            ev(k3), 100.0 * k3 / n, "scores" if k3 == 1 else "score", D3["gap"], ev(D3["unsc"], "unscorable event"), "keeps" if D3["unsc"] == 1 else "keep",
            "a type is left with under 5 events, no index" if D3["final"] is None else "separation index %.2f" % D3["final"], D3["n1"], D3["n2"])
    fig.text(7 / W, 1 - (y0 + 10.2) / H, w3, fontsize=FS_S, ha="left", va="center", color=C_DS3)
    if extra:
        fig.text(7 / W, 1 - (y0 + 13.0) / H, extra, fontsize=FS_S, ha="left", va="center", color=colr)
    top, hh = y0 + 23.5, 34.0
    X = PCA2[d["gid"]]["X"]
    t3 = D3["t3"]
    # 1 the PCA plane
    ax = ax_mm(10, top, 28, hh)
    ax.scatter(X[:, 0], X[:, 1], s=2.0, c=np.where(ty == 1, C_DS1, C_DS2), linewidth=0, alpha=0.8, rasterized=True)
    ax.set_xlim(X[:, 0].min(), X[:, 0].max())
    ax.set_ylim(X[:, 1].min(), X[:, 1].max())
    plane(ax, X)
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_xlabel("PC1", fontsize=FS)
    ax.set_ylabel("PC2", fontsize=FS)
    # 2 every event: DS1, DS3, DS2
    rank = np.where(t3 == 1, 0, np.where(t3 == 3, 1, 2))
    o = np.lexsort((np.where(np.isfinite(order_x), order_x, np.nanmax(order_x)), rank))
    P = I["at0"][o]
    v = np.percentile(np.abs(I["at0"][:, I["inband"]]), 99)
    dep = I["dep"]
    ax = ax_mm(51, top, 38, hh)
    ax.set_facecolor("#DADADA")
    ax.imshow(np.ma.masked_invalid(P.T), aspect="auto", cmap=CSD_CMAP, vmin=-v, vmax=v, interpolation="nearest", extent=[0, P.shape[0], dep[-1] + HS, dep[0] - HS])
    n1, n3 = int((t3 == 1).sum()), int((t3 == 3).sum())
    for x_ in (n1, n1 + n3):
        if 0 < x_ < n:
            ax.axvline(x_, color=INK, lw=0.6)
    band_lines(ax, I, True)
    span = dep[-1] - dep[0] + SP
    for a, b, c in ((0, n1, C_DS1), (n1, n1 + n3, C_DS3), (n1 + n3, n, C_DS2)):
        if b > a:
            ax.add_patch(Rectangle((a, dep[0] - HS - 0.045 * span), b - a, 0.03 * span, color=c, clip_on=False, lw=0))
    ax.set_xticks([0, n])
    ax.set_ylabel("Depth from band center (µm)", fontsize=FS)
    ax.set_xlabel("Events: DS1, DS3, DS2", fontsize=FS_S)
    # 3 the means
    ax = ax_mm(93, top, 17, hh)
    for c in (2, 1):
        ax.fill_betweenx(dep, I["mu"][c] - I["mse"][c], I["mu"][c] + I["mse"][c], color=COLS[c], alpha=0.25, lw=0)
        ax.plot(I["mu"][c], dep, color=COLS[c], lw=0.9)
    ax.axvline(0, color=HAIR, lw=0.5, zorder=0)
    band_lines(ax, I)
    ax.set_ylim(dep[-1] + HS, dep[0] - HS)
    ax.set_yticks([])
    ax.spines["left"].set_visible(False)
    ax.set_xticks([0])
    ax.set_xlabel("sink − 0 + source", fontsize=FS_S - 0.5)
    # 4-6 the sinks: as classified, DS3 alone, DS1 and DS2 without DS3
    I3 = sinks_of(d, t3, ext, (3,)) if D3["mask"].any() else None
    In = sinks_of(d, t3, ext, (1, 2)) if D3["mask"].any() else None
    tp = max([top_of(I)] + [top_of(k) for k in (I3, In) if k is not None]) or 1.0
    for x_, Ik, lab, none in ((114, I, "DS1 and DS2", None), (137, I3, "DS3", "no event scores as DS3" if D3["ok"] else "DS3 cannot be scored"),
                              (160, In, "DS1, DS2 without DS3", "same as the first" if D3["ok"] else "DS3 cannot be scored")):
        ax = ax_mm(x_, top, 15, hh)
        if Ik is None:
            ax.text(0.5, 0.5, chr(10).join(none.rsplit(" ", 2)[0:1] + [" ".join(none.rsplit(" ", 2)[1:])]), transform=ax.transAxes, ha="center", va="center", fontsize=FS_S, color=MUTE)
            ax.set_xticks([])
            ax.set_yticks([])
            ax.spines["left"].set_visible(False)
        else:
            draw_sinks(ax, Ik, tp)
            band_lines(ax, I)
        ax.set_ylim(dep[-1] + HS, dep[0] - HS)
        ax.set_xlabel(lab, fontsize=FS_S - 0.5, color=C_DS3 if lab == "DS3" else INK)
    if heads:
        for x, s_ in ((10, "PCA plane"), (51, "CSD at the DS peak, every event"), (93, "Mean CSD"), (114, "Mean sink ± s.e.m., one scale across the three")):
            fig.text(x / W, 1 - (top - 5.8) / H, s_, fontsize=FS, ha="left", va="center", color=INK)
        for x, s_, c in ((93, "DS1", C_DS1), (99.5, "DS2", C_DS2), (106, "DS3", C_DS3)):
            fig.text(x / W, 1 - (top - 2.3) / H, s_, fontsize=FS_S, fontweight="bold", color=c, ha="left", va="center")
    return I


def contour(ax, ft, key, col, lw, ls):
    if ft and key in ft:
        ax.contour(ft["gx"], ft["gy"], ft[key], levels=[0.5 if key == "P" else 0.0], colors=[col], linewidths=lw, linestyles=[ls])


def named(lab, key, to, ty):
    """A row's types named by the anatomy where the check decides it
    (DS1 = sink farther from the cell layer), else as in row 1; and which
    events are grouped differently from row 1 (whatever the names)."""
    to = np.asarray(to, int)
    a_, diff = align(to, ty)
    R0 = RECS[lab]
    if R0.naming.get(key, {}).get("verdict") in ("ok", "swapped") and R0.has(key) and R0.types(key).size == to.size:
        t_ = R0.types(key)
        if np.mean((t_ == to) | (t_ == 3 - to)) > 0.999:
            return t_, diff
    return a_, diff


def align(to, ty):
    """`to` with the names of `ty` (so the colors compare), and which
    events still differ."""
    if np.mean(to != ty) > 0.5:
        to = 3 - to
    return to, to != ty


def page(d):
    fig = plt.figure(figsize=(W / 25.4, H / 25.4))
    ax_mm = lambda x, y, w, h: G.ax_mm(fig, H, x, y, w, h)
    R_h = RECS.get(d["lab"])
    head = "%s    KCNT1 %s (gene dose %d)    %d events    %.0f min" % (d["lab"], R_h.group if R_h else "", int(R_h.ko) if R_h else 0, d["n"], d["dur"] / 60.0)
    fig.text(4 / W, 1 - 5 / H, head, fontsize=9, fontweight="bold", ha="left", va="center", color=INK)
    fig.add_artist(Rectangle((4 / W, 1 - 9.2 / H), 175 / W, 0.9 / H, color=G.col_of(d), lw=0, transform=fig.transFigure))
    # a  the mean DS
    G.letter(fig, H, 2, 12, "a")
    ax = ax_mm(17, 19, 32, 48)
    G.draw_ds(ax, d, half=18, t_lim=40.0, lw=0.3, every=1)
    ax.set_xlabel("Time from DS peak (ms)", fontsize=FS)
    ax.set_ylabel("Depth from midpoint between" + chr(10) + "blade sinks (µm)", fontsize=FS)
    ax.set_title("Mean DS: CSD and LFP", fontsize=FS, loc="left", pad=3)
    if d["n"] < 20:
        fig.text(60 / W, 1 - 30 / H, "Too few events to classify (%d; a type needs 5 events and 5%% of events)." % d["n"], fontsize=FS, ha="left", va="center", color=MUTE)
        return fig
    if D2.best_si(d)[0] is None:
        fig.text(60 / W, 1 - 30 / H, "No classifier leaves 5 events and 5% of events in each type.", fontsize=FS, ha="left", va="center", color=MUTE)
        return fig
    m, e = D2.best_si(d)
    ty = np.asarray(e["types"], int)
    R_ = RECS[d["lab"]]
    renamed = ""
    if R_.naming.get(m, {}).get("verdict") == "swapped":
        ty = 3 - ty
        renamed = "   Names swapped from Jarvis's (sanity check)."
    e = dict(e, n1=int((ty == 1).sum()), n2=int((ty == 2).sum()))
    Q, O = PCA2[d["gid"]], (OPT.get(d["gid"], {}).get("fits") or {})
    ext = extent(d, ty)
    # each row's classification, its DS3, and DS1 against DS2 without DS3
    cand_ = [(k, d["splits"][k]) for k in ON_PLANE if k in d["splits"] and "err" not in d["splits"][k] and d["splits"][k].get("si") is not None]
    ok_ = [c for c in cand_ if eligible(c[1], d["n"])]
    k2_, e2_ = max(ok_ or cand_, key=lambda c: c[1]["si"])
    oc_ = O.get("opt_curve") or {}
    D3s = {1: ds3_info(d, m, ty, e["si"]), 2: ds3_info(d, k2_, named(d["lab"], k2_, e2_["types"], ty)[0], e2_["si"] if eligible(e2_, d["n"]) else None)}
    if "types" in oc_:
        D3s[3] = ds3_info(d, "opt_curve", named(d["lab"], "opt_curve", oc_["types"], ty)[0], oc_["si"])
    before = {1: e["si"], 2: e2_["si"] if eligible(e2_, d["n"]) else None, 3: oc_.get("si")}
    fin = {k: v["final"] for k, v in D3s.items()}
    # the usual floor first (5 events per type without DS3); only when no row passes it, the lower floor (KMIN_N)
    full_ = {k: v for k, v in fin.items() if v is not None and min(D3s[k]["n1"], D3s[k]["n2"]) >= 5}
    if full_:
        fin = {k: (v if k in full_ else None) for k, v in fin.items()}
    under_floor = bool(fin) and not full_ and any(v is not None for v in fin.values())
    live = [v for v in fin.values() if v is not None]
    win = [k for k, v in fin.items() if v is not None and v >= max(live) - 0.005] if live else []
    badge = lambda k: None if k not in win else (("UNDER THE 5-EVENT FLOOR: " if under_floor else "") + "FINAL OPTIMIZED SEPARATION" if len(win) == 1 else "FINAL OPTIMIZED SEPARATION (TIE: ROWS %s)" % (", ".join(str(x) for x in win[:-1]) + " AND %d" % win[-1]))
    f2 = lambda v: "none" if v is None else "%.2f" % v
    bits = ["row %d: %s to %s" % (k, f2(before[k]), f2(fin.get(k))) for k in (1, 2, 3)]
    fig.text(61 / W, 1 - 12.6 / H, "Separation index, as classified, then without DS3:   " + "   ".join(bits).replace(" to ", ", then "), fontsize=FS_S, ha="left", va="center", color=INK)
    # b  every classifier's index
    G.letter(fig, H, 56, 12, "b")
    ax = ax_mm(98, 19, 52, 48)
    ax.axvspan(0, 1, color="#F3F3F3", lw=0, zorder=0)
    bases = list(NAMES)
    for i, b in enumerate(bases):
        for k, (suf, mk) in enumerate((("", "o"), ("_top", "^"), ("_bottom", "v"))):
            if suf and (b.startswith("pca_gmm") or b.startswith("opt_")):
                continue
            ee = d["splits"].get(b + suf, {}) if not b.startswith("opt_") else O.get(b, {"err": 1})
            if "err" in ee or ee.get("si") is None:
                continue
            opt = b.startswith("opt_")
            best = (b + suf) == m
            ax.scatter([ee["si"]], [i + (k - 1) * 0.24], s=30 if opt else (22 if best else 12), marker="*" if opt else mk,
                       color=PURPLE if opt else (INK if eligible(ee, d["n"]) else "white"),
                       edgecolor=PURPLE if opt else (RED if best else INK), linewidth=0.3 if opt else (1.0 if best else 0.5), zorder=3)
    ax.set_yticks(range(len(bases)))
    ax.set_yticklabels([NAMES[b] for b in bases], fontsize=FS_S)
    ax.set_ylim(len(bases) - 0.5, -0.5)
    ax.set_xlim(-0.02, 1)
    ax.tick_params(axis="y", length=0)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("DS1–DS2 separation index", fontsize=FS)
    ax.set_title("Every classifier tried", fontsize=FS, loc="left", pad=3)
    for i, t in enumerate(("●  both sinks", "▲  upper sink", "▼  lower sink", "", "red ring: used (row 1)",
                           "open: a type under", "5% of events,", "not eligible", "", "purple star: optimized", "for the index (row 3)")):
        fig.text(154 / W, 1 - (22 + 3.3 * i) / H, t, fontsize=FS_S, ha="left", va="center", color=PURPLE if "purple" in t or "row 3" in t else MUTE)
    # row 1  the classifier used
    def plane1(ax, X):
        if m in ON_PLANE:
            if m == "pca":
                ax.axvline(Q["km_cut"], color=RED, lw=1.3)
            else:
                contour(ax, Q["fits"].get(m), "P", RED, 1.3, "-")
        else:
            ax.text(0.03, 0.97, "boundary not on this plane", transform=ax.transAxes, fontsize=FS_S, color=MUTE, ha="left", va="top")
    y = 76.0
    row(fig, y, d, 1, "Classifier used: %s" % full_name(m),
        "Separation index %.2f.   DS1 %d events (%.0f%%), DS2 %d.%s" % (e["si"], e["n1"], 100.0 * e["n1"] / d["n"], e["n2"], renamed),
        RED, ty, np.asarray(e["x"], float), plane1, True, ext, badge(1), D3s[1])
    # row 2  conventional, on the PCA plane
    cand = [(k, d["splits"][k]) for k in ON_PLANE if k in d["splits"] and "err" not in d["splits"][k] and d["splits"][k].get("si") is not None]
    ok = [c for c in cand if eligible(c[1], d["n"])]
    k2, e2 = max(ok or cand, key=lambda c: c[1]["si"])
    t2, diff2 = named(d["lab"], k2, e2["types"], ty)

    def plane2(ax, X):
        ax.axvline(Q["km_cut"], color=INK, lw=1.3 if k2 == "pca" else 0.6, ls=(0, (3, 2)))
        for key, ls in (("pca_gmm_line", "-"), ("pca_gmm_curve", (0, (1, 1.2)))):
            contour(ax, Q["fits"].get(key), "P", INK, 1.3 if k2 == key else 0.6, ls)
    st = (Q["fits"].get(k2) or {}).get("stable")
    y += 68.0
    row(fig, y, d, 2, "Conventional, on the PCA plane: %s%s" % (NAMES[k2], "  (this is the classifier used)" if k2 == m else ""),
        "Separation index %.2f.   DS1 %d (%.0f%%), DS2 %d.%s%s   %s (%.0f%%) differ from row 1." % (
            e2["si"], int((t2 == 1).sum()), 100.0 * (t2 == 1).mean(), int((t2 == 2).sum()),
            "" if eligible(e2, d["n"]) else "   Not eligible: a type under 5%.",
            "" if st is None else "   %.0f%% of events keep their type on bootstrap refits." % (100 * st), ev(int(diff2.sum())), 100.0 * diff2.mean()),
        INK, t2, Q["X"][:, 0], plane2, False, ext, badge(2), D3s[2])
    # row 3  optimized for the index
    oc = O.get("opt_curve") or {}
    y += 68.0
    if "types" in oc:
        t3, diff3 = named(d["lab"], "opt_curve", oc["types"], ty)

        def plane3(ax, X):
            ax.scatter(X[diff3, 0], X[diff3, 1], s=8, facecolor="none", edgecolor=INK, linewidth=0.35, rasterized=True)
            contour(ax, O.get("opt_line"), "F", PURPLE, 0.7, "-")
            contour(ax, oc, "F", PURPLE, 1.3, (0, (1, 1.2)))
        extra4 = None
        f4 = (OPT2.get(d["gid"]) or {}).get("fit")
        if f4 is not None:
            same4 = max(np.mean(f4["types"] == oc["types"]), np.mean(f4["types"] != oc["types"]))
            extra4 = "Maximizing the mean of the upper-blade and lower-blade indices instead gives %s (mean %.2f, %.2f held out)." % (
                "the same boundary" if same4 > 0.999 else "nearly the same boundary, %.0f%% of events keeping their type" % (100 * same4), f4["mean"],
                f4["heldout"] if f4["heldout"] is not None else float("nan"))
        row(fig, y, d, 3, "Optimized for the separation index, on the PCA plane: curve",
            "Separation index %.2f (%s on held-out events).   DS1 %d (%.0f%%), DS2 %d.   %s (%.0f%%) differ from row 1 (ringed)." % (
                oc["si"], "%.2f" % oc["heldout"] if oc.get("heldout") is not None else "not measured",
                int((t3 == 1).sum()), 100.0 * (t3 == 1).mean(), int((t3 == 2).sum()), ev(int(diff3.sum())), 100.0 * diff3.mean()),
            PURPLE, t3, Q["X"][:, 0], plane3, False, ext, badge(3), D3s[3], extra4)
    else:
        fig.text(7 / W, 1 - (y + 4) / H, "3   Optimized for the separation index: no boundary leaves 5% of events in each type.", fontsize=7.5,
                 fontweight="bold", color=PURPLE, ha="left", va="center")
    row4(fig, 76.0 + 3 * 68.0, d)
    for i_, t_ in enumerate(NOTE_LINES):
        fig.text(4 / W, 1 - (NOTE_TOP + NOTE_STEP * i_) / H, t_, fontsize=NOTE_FS, ha="left", va="center", color=MUTE)
    return fig


def row4(fig, y0, d):
    """DS1 and DS2 without DS3, depth normalized, against the group (one figure)."""
    r = RECS[d["lab"]]
    ax_mm = lambda x, y, w, h: G.ax_mm(fig, H, x, y, w, h)
    k = r.landmarks
    grp = GROUPS[r.group]
    fig.add_artist(Rectangle((4 / W, 1 - (y0 + 5.4) / H), 1.2 / W, 5.4 / H, color=G.col_of(d), lw=0, transform=fig.transFigure))
    fig.text(7 / W, 1 - (y0 + 1.6) / H, "4   DS1 and DS2 without DS3, depth normalized, against the other %s mice" % r.group,
             fontsize=7.5, fontweight="bold", ha="left", va="center", color=INK)
    me = NC.typed_u(r)
    top, hh = y0 + 9.0, 39.0
    ax = ax_mm(27, top, 38, hh)
    for c_, col in ((2, C_DS2), (1, C_DS1)):
        Y = np.array([NC.typed_u(x)[c_] for x in grp if x.lab != r.lab and NC.typed_u(x)[c_] is not None])
        if Y.size:
            mu = np.nanmean(Y, axis=0)
            kk = np.isfinite(Y).sum(axis=0)
            mu[kk < max(2, 0.6 * Y.shape[0])] = np.nan
            ax.plot(mu, NC.GRID_U, color=col, lw=0.8, ls=(0, (3, 2)), alpha=0.85)
        if me[c_] is not None:
            ax.plot(me[c_], NC.GRID_U, color=col, lw=1.4)
    ax.axvline(0, color=HAIR, lw=0.5, zorder=0)
    for yv in (0, 1):
        ax.axhline(yv, color=HAIR, lw=0.5, zorder=0)
    for su in me["src_u"]:
        ax.plot([1.0], [su], marker="<", color=RED, ms=3.2, transform=ax.get_yaxis_transform(), clip_on=False)
    ax.set_ylim(NC.GRID_U[-1], NC.GRID_U[0])
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["upper blade's sink", "lower blade's sink"], fontsize=FS_S)
    ax.set_xlabel("CSD at the DS peak (left = sink)" + chr(10) + "1 = this recording's average sink", fontsize=FS_S)
    ax.set_title("Solid: this recording.  Dashed: mean of the others in its group", fontsize=FS_S, loc="left", pad=3)
    lines = ["How it is normalized.  Depth: 0 is where this recording's average dentate spike (all %d events) has its deepest sink in the upper blade, 1 the same in" % r.n,
             "the lower blade (%.0f µm apart here). Every recording is stretched to that ruler, so the two blades line up whatever the probe's track." % k["blade_um"],
             "Size: CSD divided by the depth of that average sink (mean of the two blades), the same number for DS1 and DS2, so their sizes still compare.",
             "Red ticks: the source on the cell-layer side of each blade.",
             "",
             "DS1 and DS2 from row 1's classifier, the DS3 events taken out: DS1 %d events, DS2 %d.%s" % (
                 me["n"][1], me["n"][2], "" if (me[1] is not None and me[2] is not None) else "  A type with fewer than 5 events is not drawn.")]
    import textwrap as _tw
    yy_ = top + 3
    for t_ in _tw.wrap(" ".join(x for x in lines[:4]), 104) + [""] + _tw.wrap(lines[5], 104):
        fig.text(76 / W, 1 - yy_ / H, t_, fontsize=FS_S, ha="left", va="center", color=INK)
        yy_ += 3.5


GORD = {"WT": 0, "Het": 1, "Hom": 2}
LORD = [r_.lab for r_ in RECS.values()]
def fit_texts(fig, margin_mm=3.0):
    """Never cut a line at the page edge (the VACC draws in DejaVu Sans, wider than the desk's Arial): shrink any figure
    text that would run past the right margin until it fits."""
    fig.canvas.draw()
    rend = fig.canvas.get_renderer()
    wpx = fig.get_size_inches()[0] * fig.dpi
    lim = wpx - margin_mm / 25.4 * fig.dpi
    for t in fig.texts:
        if not t.get_text():
            continue
        for _ in range(6):
            bb = t.get_window_extent(rend)
            if bb.x1 <= lim or bb.width <= 0:
                break
            room = lim - bb.x0 if t.get_ha() == "left" else lim - (bb.x1 - bb.width)
            t.set_fontsize(t.get_fontsize() * max(0.5, min(0.99, room / bb.width)))
            fig.canvas.draw()


order = sorted([d for d in recs if d["lab"] in RECS], key=lambda d: (GORD.get(RECS[d["lab"]].group, 9), LORD.index(d["lab"])))
only = [a for a in sys.argv[1:]]
with PdfPages(os.path.join(OUT, "DS1_DS2_classification_%s.pdf" % ("Halo" if KSET == "v6" else "Strict") if not only else "_test.pdf")) as pdf:
    for i, d in enumerate(order):
        if only and d["lab"] not in only:
            continue
        if d["lab"] in dsdata.EXCLUDED:
            continue
        fig = page(d)
        fit_texts(fig)
        pdf.savefig(fig)
        fig.savefig(os.path.join(OUT, "%s_%02d_%s_%s.png" % ("Halo" if KSET == "v6" else "Strict", i + 1, d["lab"], RECS[d["lab"]].group)), dpi=220)
        plt.close(fig)
        print(d["lab"], flush=True)
print("saved to", OUT)
