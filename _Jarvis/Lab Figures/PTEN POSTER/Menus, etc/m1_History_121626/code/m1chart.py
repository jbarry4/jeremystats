"""PTEN m1 s2: who touched it, what each step was built from, and why it is not on the final report's
"All three together" list.  python m1chart.py <out.pdf>"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch

F = r"C:\Windows\Fonts"
for fn in ("calibri.ttf", "calibrib.ttf", "calibrii.ttf"):
    font_manager.fontManager.addfont(os.path.join(F, fn))
plt.rcParams.update({"font.family": "Calibri", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

INK, MUTED, RULE = "#1d2327", "#6b7178", "#d5d8dc"
GRAY, AMBER, GREEN, BLUE, RED = "#8a9099", "#c98a0e", "#2e7d4f", "#2a62a8", "#c2452d"
C_BAL, C_SIZE, C_FAST = "#2a8a80", "#d19a2a", "#6b4fa0"
PINK, PLUM = "#e39ac4", "#a8336f"
OUT = sys.argv[1]
HERE = os.path.dirname(os.path.abspath(__file__))
COMPASS = r"C:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\data\fu_compass.json"
FOOT = "PTEN m1 s2 (2023-10-02) · history check · 2026-12-16"


# ---------------------------------------------------------------- swimlane pages (time runs down, people across)
def lane_page(pdf, kicker, title, sub, lanes, steps, edges, notes, footnote):
    """steps: (row, lane, date, title, lines, color, style) with style '' | 'bad' | 'good' | 'dead'.
    edges: (i, j, kind, label) with kind '' | 'bad' | 'good'."""
    fig = plt.figure(figsize=(8.5, 11))
    fig.text(0.07, 0.958, kicker, fontsize=10, fontweight="bold", color=PLUM)
    fig.text(0.07, 0.94, title, fontsize=17, fontweight="bold", color=INK, va="top", wrap=True)
    t = fig.text(0.07, 0.905, sub, fontsize=10.5, color=MUTED, va="top", wrap=True)
    t._get_wrap_line_width = lambda: 0.86 * 8.5 * 72
    nrow = max(s[0] for s in steps) + 1
    top, bottom = 0.85, 0.26
    ax = fig.add_axes([0.07, bottom, 0.86, top - bottom])
    nl = len(lanes)
    ax.set_xlim(0, nl)
    ax.set_ylim(nrow - 0.5, -0.8)
    ax.axis("off")
    for k, l in enumerate(lanes):
        ax.axvspan(k + 0.02, k + 0.98, color="#f3f4f6" if k % 2 == 0 else "#fafafa", zorder=0)
        ax.text(k + 0.5, -0.62, l, ha="center", va="center", fontsize=11.5, fontweight="bold", color=INK)
    w, h = 0.86, 0.86
    box = {}
    for n, (row, lane, date, ttl, lines, col, style) in enumerate(steps):
        x0 = lanes.index(lane) + (1 - w) / 2
        y0 = row - h / 2
        lw = 2.4 if style in ("bad", "good") else 1.1
        ax.add_patch(FancyBboxPatch((x0, y0), w, h, boxstyle="round,pad=0,rounding_size=0.06", fc="white", ec=col,
                                    lw=lw, ls="--" if style == "dead" else "-", zorder=3, mutation_aspect=1.2))
        ax.text(x0 + 0.04, y0 + 0.15, ttl, fontsize=8.8, fontweight="bold", color=INK, va="center", zorder=4)
        ax.text(x0 + 0.04, y0 + 0.34, date, fontsize=7.9, color=col, va="center", zorder=4)
        if style == "dead":
            ax.text(x0 + w - 0.04, y0 + 0.34, "dead end", fontsize=7.6, fontweight="bold", color=GRAY,
                    ha="right", va="center", zorder=4)
        for j, ln in enumerate(lines):
            ax.text(x0 + 0.04, y0 + 0.52 + j * 0.17, ln, fontsize=7.7, color=MUTED, va="center", zorder=4)
        box[n] = (x0, y0, w, h, lanes.index(lane), row)
    for e in edges:
        i, j, kind, label = e[:4]
        off = e[4] if len(e) > 4 else 0.0
        lpos = e[5] if len(e) > 5 else None
        xa, ya, _, _, la, ra = box[i]
        xb, yb, _, _, lb, rb = box[j]
        col = {"bad": RED, "good": GREEN}.get(kind, "#9aa0a6")
        lw = 2.4 if kind else 1.0
        ms = 13 if kind else 9
        if la == lb:
            between = [b for k, b in box.items() if b[4] == la and min(ra, rb) < b[5] < max(ra, rb)]
            if not between:
                a, b_ = (xa + w / 2, ya + h), (xb + w / 2, yb)
                ax.annotate("", xy=b_, xytext=a, arrowprops=dict(arrowstyle="-|>", color=col, lw=lw, shrinkA=0,
                            shrinkB=0, mutation_scale=ms), zorder=5)
                lx, ly = a[0] + 0.03, (a[1] + b_[1]) / 2
            else:
                gx = la + 0.97
                ax.plot([xa + w, gx, gx], [ra, ra, rb], color=col, lw=lw, zorder=5, solid_joinstyle="round")
                ax.annotate("", xy=(xb + w, rb), xytext=(gx, rb), arrowprops=dict(arrowstyle="-|>", color=col, lw=lw,
                            shrinkA=0, shrinkB=0, mutation_scale=ms), zorder=5)
                lx, ly = gx + 0.01, (ra + rb) / 2
        elif ra == rb:
            a = (xa + w, ra + off) if lb > la else (xa, ra + off)
            b_ = (xb, rb + off) if lb > la else (xb + w, rb + off)
            ax.annotate("", xy=b_, xytext=a, arrowprops=dict(arrowstyle="-|>", color=col, lw=lw, shrinkA=0, shrinkB=0,
                        mutation_scale=ms), zorder=5)
            lx, ly = (a[0] + b_[0]) / 2, ra - 0.06
        else:
            # across lanes: out at the source's row to the gutter beside the target lane, down, then in
            right = lb > la
            gx = (float(lb) if right else float(lb + 1)) + off
            sx = xa + w if right else xa
            ex = xb if right else xb + w
            ax.plot([sx, gx, gx], [ra, ra, rb], color=col, lw=lw, zorder=5, solid_joinstyle="round")
            ax.annotate("", xy=(ex, rb), xytext=(gx, rb), arrowprops=dict(arrowstyle="-|>", color=col, lw=lw,
                        shrinkA=0, shrinkB=0, mutation_scale=ms), zorder=5)
            if label:
                lx, ly, ha = lpos if lpos else ((sx + 0.04, ra - 0.12, "left") if right else (sx - 0.04, ra - 0.12, "right"))
                ax.text(lx, ly, label, fontsize=8.2, fontweight="bold", color=col, va="bottom", ha=ha, zorder=7,
                        bbox=dict(fc="white", ec="none", pad=1.2))
            continue
        if label:
            ax.text(lx, ly, label, fontsize=8.2, fontweight="bold", color=col, va="center", ha="left", zorder=7,
                    bbox=dict(fc="white", ec="none", pad=1.2))
    y = bottom - 0.025
    for head, body in notes:
        fig.text(0.07, y, head, fontsize=10.5, fontweight="bold", color=INK, va="top")
        t = fig.text(0.27, y, body, fontsize=9.6, color=INK, va="top", wrap=True)
        t._get_wrap_line_width = lambda: 0.66 * 8.5 * 72
        y -= 0.0155 * (1 + len(body) // 118) + 0.014
    t = fig.text(0.07, 0.034, footnote, fontsize=8, color=MUTED, va="bottom", wrap=True)
    t._get_wrap_line_width = lambda: 0.86 * 8.5 * 72
    fig.text(0.07, 0.018, FOOT, fontsize=8, color=MUTED)
    pdf.savefig(fig)
    plt.close(fig)


# ---------------------------------------------------------------- page 1: finding its dentate spikes
P1_LANES = ["Shahriar", "Rain", "Avery (AI)", "Isabella"]
P1 = [
    (0, "Shahriar", "2 Sep", "Old DS list imported", ["73 candidates (ETS export)", "sorted by dragging snapshots"], GRAY, ""),
    (1, "Rain", "8 Sep", "First curation", ["70 DS, 3 Garbage"], GRAY, ""),
    (2, "Rain", "14 Sep", "Moved to the true clock", ["the recording has one 24 ms gap", "stamps moved 0 to 24 ms"], GRAY, ""),
    (3, "Shahriar", "21–23 Sep", "Aligned ±100 ms, split", ["64 DS", "DS1/DS2 by PCA"], GRAY, ""),
    (3, "Avery (AI)", "6 and 8 Oct", "AI sweeps, old list", ["2 sweeps on the 73", "Bluebarry"], BLUE, ""),
    (4, "Rain", "6 Oct", "New detector run", ["Incisor, 130 candidates", "the same step every mouse had"], GRAY, ""),
    (5, "Avery (AI)", "6 and 7 Oct", "AI sweeps, new list", ["2 sweeps on the 130", "BarryLab"], BLUE, ""),
    (4, "Isabella", "14 Oct", "Aligned ±200 ms", ["on the old 73 list", "LCOM549913 · 27 DS"], GRAY, "dead"),
    (6, "Rain", "7 Oct", "Full curation, new list", ["83 DS, 47 Garbage"], GRAY, ""),
    (7, "Rain", "16 Oct", "Aligned ±200 ms", ["71 of 130 moved, up to 196 ms", "83 DS: what went forward"], GREEN, "good"),
    (8, "Shahriar", "20 Oct", "Root Canal IED cut", ["50 of 83 called hidden IEDs", "skipped for every mouse"], GRAY, "dead"),
    (8, "Rain", "20 Oct", "IED detector (Doppler)", ["208 candidates"], GRAY, ""),
    (9, "Rain", "20 Oct 17:34", "Junction pool", ["83 DS + 208 IED = 256", "48 DS only, 173 IED only, 35 both"], GRAY, ""),
]
P1_E = [(0, 1, "", ""), (1, 2, "", ""), (2, 3, "", ""), (3, 4, "", "", 0.22), (4, 7, "", ""), (5, 6, "", "", -0.03),
        (6, 8, "", "", 0.03), (8, 9, "", ""), (9, 10, "", ""), (9, 12, "good", "what Junction read"), (11, 12, "", "")]
P1_NOTES = [
    ("Two lists, one set", "The old 73-event list and the new 130-candidate list were kept as versions of the same bank "
     "set, on different machines. Version numbers collided (two each of v3, v4 and v15), and Junction recorded reading "
     "'v16', which does not exist. It read v14: all 83 of its DS stamps match v14 exactly."),
    ("Verdict", "No harm here. The list that went forward is the full, curated, aligned one, built the same way as "
     "every other mouse's. Isabella's alignment and the old list were never used downstream."),
]
P1_FOOT = ("Each box is one saved version, at the date it was saved. People across, time down. Arrows show what each "
           "step was built from. Green: what went forward. Dashed: never used downstream. Source: the bank set "
           "852640a8846a and Doppler set d48c9a85fdc4, merged across every machine's copy.")

# ---------------------------------------------------------------- page 2: from the Confluence to the final report
P2_LANES = ["Rain", "Jarvis (the app)", "Shahriar"]
P2 = [
    (0, "Rain", "20 Oct", "Junction pool", ["256 candidates · BarryLab"], GRAY, ""),
    (1, "Rain", "21 Oct", "Panning", ["every event decided", "191 Spike, 56 Garbage"], GRAY, ""),
    (2, "Rain", "23 Oct 13:28", "Lock", ["87 stamps moved", "-104 to +194 ms"], GRAY, ""),
    (3, "Jarvis (the app)", "23 Oct 13:34", "Banked on leaving Panning", ["6 minutes later, under Rain's name",
                                                                       "wrote Panning's stamps back"], RED, "bad"),
    (4, "Rain", "27 Oct", "Second Junction pool", ["256 candidates, never curated"], GRAY, "dead"),
    (4, "Shahriar", "6–13 Nov", "Root Canal, pools, sets", ["read the undone stamps", "pools v1–v2, Halo and Strict"],
     RED, "bad"),
    (5, "Shahriar", "19 Nov 12:02", "Audit, then repair", ["Lock's moves replayed (v4)", "pool v3, sets rerun"], GREEN,
     "good"),
    (6, "Shahriar", "19 Nov 16:14", "Halo set frozen", ["188 events, all on Lock's stamps", "(checked again today)"],
     GREEN, ""),
    (7, "Shahriar", "12–14 Dec", "DS pipeline, step 3", ["ICA + Kilosort types", "12 DS1, 175 DS2, 1 DS3"], GRAY, ""),
    (8, "Shahriar", "16 Dec", "Final report, DS2s only", ["distance 3.6, P 0.10", "not on the 'all three' list"],
     AMBER, ""),
]
P2_E = [(0, 1, "", ""), (1, 2, "", ""), (2, 3, "bad", "undid Lock", 0.0, (0.96, 2.85, "right")),
        (3, 5, "bad", "read until 19 Nov"),
        (2, 6, "good", "Lock's moves replayed", -0.05, (1.9, 4.75, "right")), (5, 6, "", ""), (6, 7, "", ""),
        (7, 8, "", ""), (8, 9, "", "")]
P2_NOTES = [
    ("What went wrong", "Six minutes after Rain's Lock, Jarvis's own 'bank on leaving Panning' saved Panning's "
     "stamps as the newest version, so Lock was undone for 27 days. Root Canal read those stamps from 6 Nov: 82 of "
     "m1's 188 events sat more than 1 ms off Lock's place, 30 of them by more than 20 ms."),
    ("Who to ask", "Nobody made a curation mistake. The undo was an app behavior that wrote under Rain's name; it was "
     "switched off on 26 Oct, and m1 was found and repaired in the 19 Nov audit."),
    ("Did it reach the report?", "No. The repair came four hours before the Halo set was frozen, and every analysis "
     "since reads that set. Today all 188 m1 events in it, and all 188 in the fast-power source, sit on Lock's stamps."),
]
P2_FOOT = ("Only outputs made between 23 Oct and 19 Nov held m1's undone stamps: pools v1–v2, the 12–13 Nov Halo and "
           "Strict runs, and the 16 Nov battery. Source: bank set bfa98498290b, Root Canal pool 3561fc988afd, "
           "workflows 6fa7fef7b7a3 and a7eee6a6ca9f, data/ds_v6.pkl, bat_events.pkl.")


# ---------------------------------------------------------------- page 3: why it misses the list
def pfmt(p):
    """The report's style: two decimals at 0.1 and above, two significant figures below."""
    if p >= 0.095:
        return "%.2f" % p
    return ("%.1g" if p < 0.01 else "%.2g") % p


def wrapped(fig, x, y, s, width, **kw):
    t = fig.text(x, y, s, va="top", wrap=True, **kw)
    t._get_wrap_line_width = lambda: width * 8.5 * 72
    return t


def why_page(pdf):
    R = json.load(open(COMPASS))["whole"]
    org = json.load(open(os.path.join(HERE, "origin_like.json")))
    fig = plt.figure(figsize=(8.5, 11))
    fig.text(0.07, 0.958, "LIKELY WHY", fontsize=10, fontweight="bold", color=PLUM)
    wrapped(fig, 0.07, 0.94, "m1 is the only IED− mouse off the list because it leaves the controls on one "
            "axis, not because of its history", 0.86, fontsize=17, fontweight="bold", color=INK)
    wrapped(fig, 0.07, 0.876, "Its DS2s are much quieter than the controls' for their sink (fast power -3.5 SD, out "
            "on its own on page 4 of the report), but their balance and size are ordinary. The other three IED− "
            "mice each leave on two axes.", 0.86, fontsize=10.5, color=MUTED)

    # a: the four IED- mice, three axes
    fig.text(0.07, 0.818, "a", fontsize=13, fontweight="bold", color=INK, va="top")
    fig.text(0.10, 0.818, "The four IED− mice, axis by axis (under each: its distance and single-case P)",
             fontsize=10.5, fontweight="bold", color=INK, va="top")
    ax = fig.add_axes([0.13, 0.595, 0.48, 0.195])
    mice = ["m8", "m33", "m1", "m7"]
    for k, (key, col, nm) in enumerate((("balance", C_BAL, "balance (+ lower blade)"),
                                         ("size", C_SIZE, "size (+ bigger)"), ("fast", C_FAST, "fast power (+ louder)"))):
        xs = np.arange(len(mice)) + (k - 1) * 0.26
        ax.bar(xs, [R["z"][m][key] for m in mice], 0.24, color=col, label=nm, zorder=3)
    for s in (-2, 2):
        ax.axhline(s, color=GRAY, ls="--", lw=0.8, zorder=1)
    ax.axhline(0, color=INK, lw=0.8, zorder=2)
    ax.set_xticks(range(len(mice)))
    ax.set_xticklabels(["%s\n%.1f, P %s" % (m, R["dist"][m], pfmt(R["single_p"][m])) for m in mice], fontsize=9.5)
    for t, m in zip(ax.get_xticklabels(), mice):
        if m == "m1":
            t.set_color(RED)
            t.set_fontweight("bold")
    ax.set_ylabel("departure from the controls\n(controls' SD; dashed ±2)", fontsize=9)
    ax.set_ylim(-9.6, 3.6)
    ax.legend(frameon=False, fontsize=8.5, loc="lower left")
    wrapped(fig, 0.65, 0.785, "m8 leaves on balance and fast power, m33 on balance and size, m7 on size and fast "
            "power. m1 leaves on fast power alone: +0.1 and -1.0 on the other two.", 0.28, fontsize=9.5, color=INK)
    wrapped(fig, 0.65, 0.70, "The distance is the root of the sum of squares, so two ordinary axes add almost "
            "nothing, while a test on three axes needs a larger distance than a test on one to clear chance.", 0.28,
            fontsize=9.5, color=INK)

    # b: every mouse's distance against the rings
    fig.text(0.07, 0.535, "b", fontsize=13, fontweight="bold", color=INK, va="top")
    fig.text(0.10, 0.535, "Every mouse's distance: m1 (3.62) sits just past the farthest control (m61, 3.50) and "
             "just inside the P 0.10 line", fontsize=10.5, fontweight="bold", color=INK, va="top")
    fig.text(0.10, 0.516, "Gray: controls. Pink: IED−. Purple: IED+. The lines come from new control mice drawn "
             "from the controls' own spread (the report's dashed ring).", fontsize=9, color=MUTED, va="top")
    bx = fig.add_axes([0.11, 0.405, 0.82, 0.085])
    ctl = ["m26", "m61", "m60", "m59", "m22", "m21", "m2"]
    pten = ["m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]
    for m in ctl:
        bx.scatter(R["dist"][m], 0, s=46, color=GRAY, zorder=3, edgecolor="white", lw=0.6)
    for m in pten:
        col = RED if m == "m1" else (PINK if m in ("m8", "m33", "m7") else PLUM)
        bx.scatter(R["dist"][m], 0, s=64 if m == "m1" else 46, color=col, zorder=4, edgecolor="white", lw=0.6)
    lab_x = {"m34": -0.14, "m5": -0.1}
    lab_y = {"m26": 0.6, "m59": 0.6, "m21": -0.65, "m60": 0.6, "m2": -0.65, "m22": 0.6, "m61": 0.6, "m1": -0.65,
             "m34": 0.6, "m5": -0.65, "m8": 1.05, "m33": -0.65, "m28": 0.6, "m13": 0.6, "m3": -0.65, "m7": 0.6}
    for m, yy in lab_y.items():
        bx.text(R["dist"][m] + lab_x.get(m, 0), yy, m, ha="center", va="center", fontsize=8.5,
                color=RED if m == "m1" else INK, fontweight="bold" if m == "m1" else "normal")
    bx.axvline(R["null_95"], color=INK, ls="--", lw=0.9)
    bx.axvline(R["null_90"], color=GRAY, ls=":", lw=0.9)
    bx.text(R["null_95"] + 0.06, -1.25, "P 0.05 (%.2f)" % R["null_95"], fontsize=8.5, color=INK, va="bottom")
    bx.text(R["null_90"] - 0.06, -1.25, "P 0.10 (%.2f)" % R["null_90"], fontsize=8.5, color=GRAY, va="bottom",
            ha="right")
    bx.set_ylim(-1.3, 1.4)
    bx.set_yticks([])
    bx.spines["left"].set_visible(False)
    bx.set_xlim(0, 9.8)
    bx.set_xlabel("distance from the control pattern (balance, size and fast power together)", fontsize=9)

    # c: the repair reached the analysis
    fig.text(0.07, 0.35, "c", fontsize=13, fontweight="bold", color=INK, va="top")
    fig.text(0.10, 0.35, "The 19 Nov repair reached the report", fontsize=10.5, fontweight="bold", color=INK,
             va="top")
    wrapped(fig, 0.10, 0.331, "Every m1 event the report reads sits on Lock's place. The fast-power source holds "
            "the same 188.", 0.38, fontsize=9, color=MUTED)
    cx = fig.add_axes([0.25, 0.212, 0.23, 0.08])
    vals = [(188, 0, "on Lock's stamps"), (106, 82, "on the undone stamps")]
    for k, (a, b_, nm) in enumerate(vals):
        cx.barh(k, a, color=GREEN if k == 0 else GRAY, height=0.55, zorder=3)
        if b_:
            cx.barh(k, b_, left=a, color=RED, height=0.55, zorder=3)
        cx.text(-5, k, nm, ha="right", va="center", fontsize=9)
    cx.text(94, 0, "188 of 188", ha="center", va="center", fontsize=8.5, color="white", fontweight="bold")
    cx.text(53, 1, "106", ha="center", va="center", fontsize=8.5, color="white", fontweight="bold")
    cx.text(147, 1, "82 off", ha="center", va="center", fontsize=8.5, color="white", fontweight="bold")
    cx.set_yticks([])
    cx.set_ylim(1.6, -0.6)
    cx.set_xlim(0, 192)
    cx.set_xlabel("m1's 188 events, within 1 ms of each", fontsize=9)

    # d: not the detector mix
    fig.text(0.55, 0.35, "d", fontsize=13, fontweight="bold", color=INK, va="top")
    fig.text(0.58, 0.35, "Not the detector mix", fontsize=10.5, fontweight="bold", color=INK, va="top")
    wrapped(fig, 0.58, 0.331, "m1 is quieter in every class, and its 60% IED-detector share is below one "
            "control's (m21, 72%).", 0.35, fontsize=9, color=MUTED)
    dx = fig.add_axes([0.58, 0.212, 0.35, 0.08])
    cls = [("both", "both detectors"), ("incisor", "DS detector only"), ("doppler", "IED detector only")]
    zs = [org["z"][k] for k, _ in cls]
    dx.barh(range(3), zs, color=C_FAST, height=0.55, zorder=3)
    for k, ((key, nm), z) in enumerate(zip(cls, zs)):
        dx.text(0.15, k, "%s (%d%%)" % (nm, round(100 * org["share"][key])), ha="left", va="center", fontsize=8.8)
        dx.text(z - 0.12, k, "%.1f" % z, ha="right", va="center", fontsize=8.5, color=C_FAST, fontweight="bold")
    dx.axvline(0, color=INK, lw=0.8)
    dx.set_yticks([])
    dx.set_ylim(2.6, -0.6)
    dx.set_xlim(-5.2, 4.6)
    dx.set_xlabel("m1's fast power vs the same class in 5 controls (SD)", fontsize=9)

    y = 0.15
    for head, body in [
        ("What it means", "m1's DS2s are quiet for their sink, like m8's and m7's, but keep a control shape and "
         "size, so its combined distance lands at P 0.10. It is the mildest PTEN pattern of the nine, as it was in "
         "the 12-15 follow-up."),
        ("What would not change it", "Re-curating or re-locking m1: no error in its history reaches this report. "
         "Panel d is a check, not a fix: splitting one mouse's events by detector is not a fair comparison against "
         "whole controls."),
    ]:
        fig.text(0.07, y, head, fontsize=10.5, fontweight="bold", color=INK, va="top")
        wrapped(fig, 0.29, y, body, 0.64, fontsize=9.6, color=INK)
        y -= 0.046
    wrapped(fig, 0.07, 0.034 + 0.024, "Distances, z values and P values are the final report's (fu_compass.json, DS2s "
            "only, exploratory, uncorrected). Panel d: m1's DS2s matched to the detector that found them (bank set "
            "bfa98498290b); the controls that keep that record are m61, m60, m59, m22 and m21.", 0.86, fontsize=8,
            color=MUTED)
    fig.text(0.07, 0.018, FOOT, fontsize=8, color=MUTED)
    pdf.savefig(fig)
    plt.close(fig)


with PdfPages(OUT) as pdf:
    lane_page(pdf, "HISTORY CHECK · PART 1 OF 2", "m1 s2: how its dentate spikes were found (2 Sep to 20 Oct)",
              "Of the four IED\u2212 mice, m1 is the one not on the final report's 'All three together' list. "
              "Its DS list had the longest road of the four: 16 versions, 4 people and 4 AI sweeps.",
              P1_LANES, P1, P1_E, P1_NOTES, P1_FOOT)
    lane_page(pdf, "HISTORY CHECK · PART 2 OF 2", "m1 s2: from the Confluence to the final report (20 Oct to 16 Dec)",
              "One real error: Lock was undone six minutes after it ran. It was repaired on 19 Nov, before the "
              "event set behind every later analysis was frozen.",
              P2_LANES, P2, P2_E, P2_NOTES, P2_FOOT)
    why_page(pdf)
print("ok")
