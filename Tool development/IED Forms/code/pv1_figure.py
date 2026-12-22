"""IED PROVENANCE 1 (12-18, rewritten). The pooled Root Canal event space, drawn once per DETECTOR.

  python pv1_figure.py   -> <fig folder>/IED_provenance_by_detector.pdf / .png

TWO ORIGINS, NOT THREE. A merged event (the Confluence) is one both detectors found, so it is not a third kind of
event -- it belongs on Incisor's list AND on Doppler's. So the space is drawn twice:

  a  INCISOR ORIGIN   every event Incisor found: its own, plus its half of each merged pair
  b  DOPPLER ORIGIN   every event Doppler (method Storm) found: its own, plus its half of each merged pair

and within each, a dot is an event that detector found ALONE and a cross is one the other detector found too. The
crosses in a and the crosses in b are therefore the same events, seen from each side.

  c  the question itself -- which of the IEDs we have could Incisor see, mouse by mouse
  d  and what the ones it missed look like

Views: fast power against largest amplitude (log x) and against half-width -- the same two flat views as panels a4
and a6 of the DS story menu (Menus, etc/DS_Story_Menu_112326/code/pages_b.py), same axes, limits, ticks, class
colors and border outlines, so the pages lay side by side.

Reads data/pv_origins.csv (pv0_origins.py), data/borders.json (ie0_events.py) and the stats pv2_counts.py wrote.
No Jarvis import.
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib import patches  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
MENU = (r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc"
        r"\DS_Story_Menu_112326\code")
FIG = (r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc"
       r"\IED_Provenance_121726")
sys.path.insert(0, MENU)
import figlib as F  # noqa: E402

os.makedirs(FIG, exist_ok=True)
KINDS = ["DS", "BT", "IED", "far"]
LIMS = {"amp": (2.0, 3.7), "hw": (2.0, 30.0), "hf": (-12.0, 50.0)}
VIEWS = [("amp", "hf", 0, 2, "Largest amplitude (\u00b5V)", "Fast power (dB)"),
         ("hw", "hf", 1, 2, "Half-width (ms)", "Fast power (dB)")]
#: dot = this detector alone, cross = the other one found it too
STYLE = {"DS": (1.6, 0.26, 3), "far": (3.2, 0.60, 4), "BT": (5.2, 0.85, 5), "IED": (6.0, 0.95, 6)}
C_INC, C_BOTH, C_DOP = "#7fb3d5", "#1f4e79", "#d98032"


def hull(name):
    """The applied Root Canal border (grace 5%) as triangles in (log10 amplitude, half-width, fast power)."""
    b = json.load(open(os.path.join(DATA, "borders.json"), encoding="utf-8"))["halo"]["borders"][name]["border"]
    sh = [lv for lv in b["levels"] if abs(lv["grace"] - 0.05) < 1e-9][0]["shape"]
    V = np.asarray(sh["vertices"], float)          # amp, hf, hw
    P = np.column_stack([np.log10(V[:, 0]), V[:, 2], V[:, 1]])
    return [P[list(f)] for f in sh["faces"]]


def hull_xy(name, i, j):
    """The border's outline in one flat view (0 = log10 amplitude, 1 = half-width, 2 = fast power)."""
    from scipy.spatial import ConvexHull
    P = np.unique(np.vstack(hull(name)), axis=0)[:, [i, j]]
    return P[ConvexHull(P).vertices]


HULLS = {(name, i, j): hull_xy(name, i, j) for name in ("ds", "pspike") for i, j in [(0, 2), (1, 2)]}


def cols_of(e):
    return {"amp": np.log10(e.amp.to_numpy(float)), "hw": e.hw.to_numpy(float), "hf": e.hf.to_numpy(float)}


def panel(fig, x, y, w, h, sub, back, alone, xa, ya, i, j, xl, yl, show_x=True):
    """One flat view: the border outlines, then in faint gray what this detector did NOT find (the other
    detector's own events), then its own -- dots for the ones it found alone, crosses for the ones the other
    detector found too."""
    a = F.axes_in(fig, x, y, w, h)
    for name, col, al in (("ds", F.C_DS, 0.10), ("pspike", F.C_IED, 0.14)):
        p = HULLS[(name, i, j)]
        a.fill(p[:, 0], p[:, 1], color=col, alpha=al, lw=0, zorder=0)
        a.plot(np.r_[p[:, 0], p[:1, 0]], np.r_[p[:, 1], p[:1, 1]], color=col, lw=0.55, alpha=0.75, zorder=1)
    if back is not None and len(back):
        bc = cols_of(back)
        a.scatter(bc[xa], bc[ya], s=1.4, color="#c2c6cf", alpha=0.75, lw=0, zorder=2, rasterized=True)
    c = cols_of(sub)
    cross = (~sub[alone].to_numpy()) if alone else np.zeros(len(sub), bool)
    for kind in ("DS", "far", "BT", "IED"):
        s_, al, z = STYLE[kind]
        k = (sub.kind == kind).to_numpy()
        one = k & ~cross
        if one.any():
            a.scatter(c[xa][one], c[ya][one], s=s_, color=F.KIND_COLOR[kind], alpha=al, lw=0, zorder=z,
                      rasterized=True)
        two = k & cross
        if two.any():
            a.scatter(c[xa][two], c[ya][two], s=s_ * 2.4, marker="x", color=F.KIND_COLOR[kind],
                      alpha=min(1.0, al + 0.12), linewidths=0.42, zorder=z + 0.5, rasterized=True)
    a.set_xlim(*LIMS[xa])
    a.set_ylim(*LIMS[ya])
    a.set_yticks([-10, 0, 10, 20, 30, 40, 50])
    if xa == "amp":
        a.set_xticks([2, 2.5, 3, 3.5])
        a.set_xticklabels(["100", "316", "1000", "3162"])
    else:
        a.set_xticks([5, 10, 15, 20, 25, 30])
    if show_x:
        a.set_xlabel(xl, fontsize=6.2)
    a.set_ylabel(yl, fontsize=6.2)
    a.tick_params(labelsize=5.6)
    return a


def head_line(sub, back, alone, who, other):
    n = len(sub)
    cr = int((~sub[alone]).sum())
    return ("{:,} events \u00b7 {:,} found by {} alone (dots) \u00b7 {:,} found by {} too (crosses)  \u2014  "
            "{:,} DS \u00b7 {:,} BT \u00b7 {:,} IED \u00b7 {:,} outside both  \u00b7  and {:,} events {} "
            "missed, in gray").format(
        n, n - cr, who, cr, other, *[int((sub.kind == k).sum()) for k in KINDS], len(back), who)


def mouse_panel(fig, x, y, w, h, s):
    """c -- every mouse's IEDs, split by which detector found them."""
    a = F.axes_in(fig, x, y, w, h)
    rows = list(s["ied_detectability"]["per_mouse"])
    rows.sort(key=lambda r: r["n_ied"])
    yy = np.arange(len(rows))
    inc = np.array([r["incisor_alone"] for r in rows], float)
    both = np.array([r["both"] for r in rows], float)
    dop = np.array([r["doppler_alone"] for r in rows], float)
    a.barh(yy, inc, color=C_INC, height=0.62, lw=0)
    a.barh(yy, both, left=inc, color=C_BOTH, height=0.62, lw=0)
    a.barh(yy, dop, left=inc + both, color=C_DOP, height=0.62, lw=0)
    for k, r in enumerate(rows):
        a.text(r["n_ied"] + 1.2, k, "%d%%" % round(r["pct"]), fontsize=5.6,
               color=F.INK if r["pct"] >= 75 else F.C_POS, va="center", ha="left", weight="bold")
    a.set_yticks(yy)
    a.set_yticklabels([r["lab"] for r in rows], fontsize=5.8)
    a.set_xlim(0, max(r["n_ied"] for r in rows) * 1.18)
    a.set_ylim(-0.7, len(rows) - 0.3)
    a.set_xlabel("IED-class events in this recording", fontsize=6.2)
    a.tick_params(labelsize=5.6)
    a.text(0.0, 1.03, "% found by Incisor at the right of each bar", transform=a.transAxes,
           fontsize=5.4, color=F.FAINT, va="bottom", ha="left")
    return a


def missed_panel(fig, x, y, w, h, ied, s):
    """d -- the IEDs Incisor missed against the ones it found, on the measure that separates them."""
    a = F.axes_in(fig, x, y, w, h)
    groups = [("Found by\nIncisor", ied[ied.inc], F.C_DS), ("Missed\n(Doppler only)", ied[~ied.inc], C_DOP)]
    rng = np.random.default_rng(0)
    for k, (name, q, col) in enumerate(groups):
        v = np.log10(q.amp.to_numpy(float))
        v = v[np.isfinite(v)]
        jit = rng.normal(0, 0.075, len(v))
        a.scatter(k + jit, v, s=5.0, color=col, alpha=0.6, lw=0, zorder=3)
        a.plot([k - 0.28, k + 0.28], [np.median(v)] * 2, color=F.INK, lw=1.1, zorder=4)
        a.text(k, 2.345, "n = %d" % len(v), fontsize=5.4, color=F.SOFT, ha="center", va="bottom")
    a.set_xticks([0, 1])
    a.set_xticklabels([g[0] for g in groups], fontsize=5.8)
    a.set_xlim(-0.6, 1.6)
    a.set_ylim(2.3, 3.75)
    a.set_yticks([2.5, 3.0, 3.5])
    a.set_yticklabels(["316", "1000", "3162"])
    a.set_ylabel("Largest amplitude (\u00b5V)", fontsize=6.2)
    a.tick_params(labelsize=5.6)
    p = s["missed_ieds"]["amp"]["p"]
    a.text(0.5, 0.965, "Mann-Whitney %s" % F.pstr(p), transform=a.transAxes, fontsize=5.6, color=F.SOFT,
           ha="center", va="top")
    return a


def main():
    df = pd.read_csv(os.path.join(DATA, "pv_origins.csv"))
    df["kind"] = df["kind"].fillna("none")
    df["inc"] = df.origin.isin(["incisor", "both"])
    df["dop"] = df.origin.isin(["doppler", "both"])
    e = df[df.kind.isin(KINDS)].copy()
    s = json.load(open(os.path.join(FIG, "IED_provenance_stats.json")))
    det = s["ied_detectability"]
    ied = e[e.kind == "IED"].copy()

    rows = [("a", "INCISOR ORIGIN  \u2014  every event Incisor found", e[e.inc].copy(), "inc",
             "Incisor", "Doppler"),
            ("b", "DOPPLER / STORM ORIGIN  \u2014  every event Doppler found", e[e.dop].copy(), "dop",
             "Doppler", "Incisor")]
    for _l, _t, sub, flag, _w, _o in rows:
        sub["alone"] = (sub.origin == ("incisor" if flag == "inc" else "doppler"))

    W, H = 8.5, 11.0
    fig = plt.figure(figsize=(W, H))
    F.put(fig, 0.5, 0.42, "IED PROVENANCE \u00b7 WHICH IEDs COULD INCISOR SEE?", 7.5, size=7,
          color=F.C_POS, weight="bold")
    th = F.put(fig, 0.5, 0.62,
               "Incisor found %d of the %d IEDs (%.0f%%). The %d it missed are smaller, and %d of them are one "
               "mouse's." % (det["found_by_incisor"], det["n_ied"], det["pct"], det["doppler_alone"],
                             max(r["doppler_alone"] for r in det["per_mouse"])),
               7.5, size=13, weight="bold")
    fig.text(0.5 / W, 1 - 10.72 / H,
             "PTEN baseline Halo run 6fa7fef7b7a3 v5, all 5,100 events \u00b7 origins rebuilt from each pool's "
             "own inputs \u00b7 exploratory, P values uncorrected \u00b7 2026-12-18",
             fontsize=6.5, color=F.FAINT, ha="left", va="bottom")
    fig.text(1 - 0.5 / W, 1 - 10.72 / H, "IED_Provenance_121726", fontsize=6.5, color=F.FAINT, ha="right",
             va="bottom")

    y = 0.62 + th + 0.12
    ah, aw = 1.62, 3.30
    xs = [0.86, 4.52]
    for r, (letter, title, sub, flag, who, other) in enumerate(rows):
        # What this detector did NOT find: the other one's own events, so the gray is the miss itself.
        back = e[~e.inc] if flag == "inc" else e[~e.dop]
        F.letter(fig, 0.4, y + 0.02, letter, title)
        fig.text(0.5 / W, 1 - (y + 0.21) / H, head_line(sub, back, "alone", who, other), fontsize=5.9,
                 color=F.SOFT, va="top", ha="left")
        for k, (xa, ya, i, j, xl, yl) in enumerate(VIEWS):
            panel(fig, xs[k], y + 0.40, aw, ah, sub, back, "alone", xa, ya, i, j, xl, yl,
                  show_x=(r == 1))
        y += 0.40 + ah + (0.34 if r == 0 else 0.0)

    # the key
    y += 0.40
    hs = [Line2D([], [], ls="", marker="o", ms=4, mfc=F.KIND_COLOR[k], mec="none", label=F.KIND_WORD[k])
          for k in ("DS", "BT", "IED", "far")]
    hs += [Line2D([], [], ls="", marker="o", ms=3.4, mfc=F.INK, mec="none", label="this detector alone"),
           Line2D([], [], ls="", marker="x", ms=4.4, mfc="none", mec=F.INK, mew=0.9,
                  label="the other found it too"),
           Line2D([], [], ls="", marker="o", ms=3, mfc="#c2c6cf", mec="none",
                  label="this detector missed it"),
           patches.Patch(facecolor=F.C_DS, alpha=0.25, label="DS border"),
           patches.Patch(facecolor=F.C_IED, alpha=0.3, label="IED border")]
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.55 / W, 1 - y / H), ncol=5, frameon=False,
               fontsize=6.2, handletextpad=0.3, columnspacing=1.0)

    # ---- c and d
    y += 0.44
    F.letter(fig, 0.4, y, "c", "Mouse by mouse: the IEDs each detector found")
    F.letter(fig, 4.5, y, "d", "What Incisor missed", width=3.4)
    hs2 = [patches.Patch(facecolor=C_INC, label="Incisor only"),
           patches.Patch(facecolor=C_BOTH, label="both detectors"),
           patches.Patch(facecolor=C_DOP, label="Doppler only")]
    fig.legend(handles=hs2, loc="upper right", bbox_to_anchor=(3.99 / W, 1 - (y + 0.015) / H), ncol=3,
               frameon=False, fontsize=6.0, handletextpad=0.35, columnspacing=0.9)
    mouse_panel(fig, 0.92, y + 0.36, 3.05, 1.26, s)
    missed_panel(fig, 5.10, y + 0.36, 1.62, 1.26, ied, s)

    # ---- the written notes, three columns
    def rate(name):
        return s["ied_rate"][name]

    blocks = [
        ("How to read it",
         "One dot per event, in the two flat views the DS story menu drew (a4 and a6 of story 5): fast power "
         "(240\u2013420 Hz over its own baseline) against largest amplitude (10\u2013150 Hz, log scale) and against "
         "half-width. Axes, limits, ticks, class colors and the two shaded border outlines (as applied) "
         "are the story menu's, unchanged (5%% grace). a is every event INCISOR found, b every event DOPPLER "
         "(method Storm) "
         "found; an event both detectors found is in both panels, drawn as a cross, so the crosses in a and the "
         "crosses in b are the same %s events seen from each side. The faint gray behind each panel is what that "
         "detector did NOT find — the other one's own events — so the gray is the miss itself. Classes "
         "are the run's own: DS, borderline transients (BTs), IEDs, and events outside both borders."
         % "{:,}".format(int((e.origin == "both").sum()))),
        ("What it shows",
         "Incisor saw %d of the %d IED-class events \u2014 %.0f%% [%.0f, %.0f] \u2014 %d on its own and %d that "
         "Doppler found too; of the %d IEDs Doppler found, Incisor also had %.0f%%. So most of this paper's IEDs "
         "are not Doppler's alone, and the IED class is not an artifact of one detector. What Incisor misses is "
         "real but small and lopsided: %d events, %d of them m28's, and they are smaller than the ones both found "
         "(median %s vs %s \u00b5V, Mann-Whitney %s) at the same half-width (%s) and nearly the same fast power "
         "(%s). The two detectors also sample different parts of the space: an event both found is the biggest "
         "and strongest (median %d \u00b5V, %.1f dB) and is called an IED %.1f%% of the time, against %.2f%% for "
         "Incisor-only and %.1f%% for Doppler-only (chi-square on IED against the rest, 2 df, %s)."
         % (det["found_by_incisor"], det["n_ied"], det["pct"], det["ci95"][0], det["ci95"][1],
            det["incisor_alone"], det["both"], det["found_by_doppler"],
            det["incisor_recall_of_doppler_ieds"]["pct"], det["doppler_alone"],
            max(r["doppler_alone"] for r in det["per_mouse"]),
            "{:,}".format(round(s["missed_ieds"]["amp"]["both"]["median"])),
            "{:,}".format(round(s["missed_ieds"]["amp"]["doppler_only"]["median"])),
            F.pstr(s["missed_ieds"]["amp"]["p"]), F.pstr(s["missed_ieds"]["hw"]["p"]),
            F.pstr(s["missed_ieds"]["hf"]["p"]),
            round(s["amp"]["by_origin"]["both"]["median"]), s["hf"]["by_origin"]["both"]["median"],
            rate("both")["pct"], rate("incisor_only")["pct"], rate("doppler_only")["pct"],
            F.pstr(s["ied_vs_rest"]["p"]))),
        ("Where the origins come from",
         "Every one of the 5,100 events has an origin, and the three columns sum to the whole in all 18 "
         "recordings. The run artifact carries no origin column, and sixteen of the eighteen pooled entries had "
         "lost the one their events used to carry \u2014 a version's snapshot holds a time and a label, so Lock's "
         "alignment, which reads from a version, wrote its new events without it. Nothing here is inferred from "
         "a neighbouring pooling or from the shape of an event: each pool records exactly what it was made of "
         "(both detector entries, both versions, the 20 ms window, whose stamp a merged event keeps), so the "
         "Confluence was simply run again from those two sets. All 18 rebuilds reproduce the counts the pool "
         "itself recorded when it was made, to the event. Jarvis now does this itself, so the app's counts and "
         "this page cannot drift apart."),
    ]
    yb = y + 2.00
    cw, gap = 2.36, 0.21
    for k, (hd, body) in enumerate(blocks):
        x = 0.5 + k * (cw + gap)
        fig.text(x / W, 1 - yb / H, hd, fontsize=6.6, weight="bold", color=F.INK, va="top", ha="left")
        F.put(fig, x, yb + 0.16, body, cw, size=5.7, color=F.SOFT, line=1.3)

    out = os.path.join(FIG, "IED_provenance_by_detector")
    F.finish(fig)
    fig.savefig(out + ".png", dpi=400)
    fig.savefig(out + ".pdf", dpi=600)
    plt.close(fig)
    print("wrote", out + ".pdf")
    print("wrote", out + ".png")

    for name, sub in [("Incisor origin", e[e.inc]), ("Doppler origin", e[e.dop])]:
        n_out = int(((np.log10(sub.amp) < LIMS["amp"][0]) | (np.log10(sub.amp) > LIMS["amp"][1])
                     | (sub.hw > LIMS["hw"][1]) | (sub.hw < LIMS["hw"][0])
                     | (sub.hf > LIMS["hf"][1]) | (sub.hf < LIMS["hf"][0])).sum())
        print("%-16s n=%5d  outside the drawn limits: %d" % (name, len(sub), n_out))


if __name__ == "__main__":
    main()
