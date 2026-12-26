"""Who touched each KCNT1 recording, in time order: one swimlane per person."""
import os
import sys
from datetime import datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch

F = r"C:\Windows\Fonts"
for fn in ("calibri.ttf", "calibrib.ttf", "calibrii.ttf"):
    font_manager.fontManager.addfont(os.path.join(F, fn))
plt.rcParams.update({"font.family": "Calibri", "font.size": 10})

INK, MUTED, RULE = "#1d2327", "#6b7178", "#d5d8dc"
GRAY, AMBER, GREEN, BLUE, RED = "#8a9099", "#c98a0e", "#2e7d4f", "#2a62a8", "#c2452d"
OUT = sys.argv[1]
LANES = ["Shahriar", "Rain", "Prospector (AI)", "Angelina", "Aggie", "Maddie", "Isabella"]


def D(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M")


# step: (lane, when, title, lines, color, problem)
REC = [
    ("m1619 s1 (WT): fails", "Lock holds 168 events; people kept 634 spikes.", [
        ("Rain", "2026-11-04 16:03", "Junction pool", ["1,015 candidates", "BarryLab"], GRAY, False),
        ("Prospector (AI)", "2026-11-04 17:12", "AI calls", ["all 1,015 events", "168 Spike"], AMBER, False),
        ("Angelina", "2026-11-09 11:49", "Curation", ["13 events, mostly flags"], GREEN, False),
        ("Aggie", "2026-11-12 14:17", "Curation", ["54 events"], GREEN, False),
        ("Maddie", "2026-11-18 14:15", "Curation", ["113 events"], GREEN, False),
        ("Isabella", "2026-11-20 12:36", "Curated, saved Panning", ["641 events · BarryLab", "saved 634 spike", "parent: v0"], RED, True),
        ("Rain", "2026-11-24 18:34", "Lock run", ["read Prospector v1", "168 events"], RED, True),
        ("Isabella", "2026-11-24 18:40", "Lock commit", ["note: reading v1"], RED, True),
        ("Shahriar", "2026-11-27 17:03", "Root Canal", ["168 into the pool"], AMBER, False),
    ], "Every event carried Prospector's call before the people started; four people worked the set over 11 days. "
       "Isabella's save on BarryLab finished the set, but the set still said it was built from Junction's v0."),
    ("m531 s1 (WT): fails", "Lock holds 10 events; people kept 458 spikes.", [
        ("Rain", "2026-11-04 16:17", "Junction pool", ["848 candidates", "BarryLab"], GRAY, False),
        ("Prospector (AI)", "2026-11-04 17:12", "AI calls", ["all 848 events", "10 Spike"], AMBER, False),
        ("Isabella", "2026-11-18 12:25", "Curated, saved Panning", ["301 events · LCOM", "saved 458 spike", "parent: v0"], RED, True),
        ("Rain", "2026-11-24 18:31", "Lock run", ["read Prospector v1", "10 events"], RED, True),
        ("Isabella", "2026-11-24 20:25", "Lock commit", ["note: reading v1"], RED, True),
        ("Shahriar", "2026-11-27 23:25", "Root Canal", ["10 into the pool"], AMBER, False),
    ], "Prospector's calls were on every event when Isabella opened it. Sylvia and Maddie opened copies of the set "
       "but recorded no decisions. Only one person curated this recording."),
    ("m1603 s2 (Hom): fails", "Lock holds 146 events; people kept 381 spikes.", [
        ("Rain", "2026-11-03 14:54", "Junction pool", ["445 candidates", "BarryLab"], GRAY, False),
        ("Prospector (AI)", "2026-11-04 17:13", "AI calls", ["186 of 445 events", "(on LCOM549913)"], AMBER, False),
        ("Isabella", "2026-11-13 11:56", "Curated, saved Panning", ["186 events · LCOM", "saved 381 spike", "parent: v0"], RED, True),
        ("Rain", "2026-11-24 18:29", "Lock run", ["read Prospector v1", "146 events"], RED, True),
        ("Isabella", "2026-11-24 20:23", "Lock commit", ["note: reading v1"], RED, True),
        ("Shahriar", "2026-11-27 17:04", "Root Canal", ["146 into the pool"], AMBER, False),
    ], "On Isabella's machine only 186 events carried an AI call, and her 186 decisions are exactly those events. "
       "The other 256 kept their starting labels. Why the AI's calls reached only part of this set is still open."),
    ("m1606 s1 (Het): fails", "Lock holds 145 events; people kept 921 spikes.", [
        ("Shahriar", "2026-10-21 13:20", "Junction pool", ["520 candidates", "Doppler 20 Oct"], GRAY, False),
        ("Rain", "2026-11-03 14:57", "Curation", ["376 events, 3-4 Nov", "LCOM549913"], GREEN, False),
        ("Prospector (AI)", "2026-11-04 17:13", "AI sweep 1", ["BarryLab", "142 Spike"], AMBER, False),
        ("Prospector (AI)", "2026-11-09 12:05", "AI sweep 2", ["banked, LCOM549913", "1,038 events", "(doubled)"], AMBER, True),
        ("Isabella", "2026-11-10 15:55", "Curated, saved Panning", ["101 events · LCOM", "saved 921 spike", "parent: sweep 1"], RED, True),
        ("Rain", "2026-11-24 18:33", "Lock run", ["read sweep 2", "189 events"], RED, True),
        ("Rain", "2026-11-27 13:45", "Lock commit", ["145 events"], RED, True),
        ("Shahriar", "2026-11-27 23:26", "Root Canal", ["145 into the pool"], AMBER, False),
    ], "Rain curated most of this set before the AI ran. A second sweep, banked on LCOM549913 the day before Isabella "
       "finished, took the main line. Who opened m1606 there on 9 Nov is not recorded."),
    ("m530 s1 (Het): works, for comparison", "Lock holds 657 events; people kept 657 spikes.", [
        ("Rain", "2026-11-03 14:53", "Junction pool", ["1,315 candidates", "BarryLab"], GRAY, False),
        ("Prospector (AI)", "2026-11-04 17:12", "AI calls", ["all 1,315 events", "199 Spike"], AMBER, False),
        ("Isabella", "2026-11-23 19:12", "Curated, saved Panning", ["1,116 events", "LCOM + MacBook", "parent: the sweep"], BLUE, False),
        ("Rain", "2026-11-24 18:29", "Lock run", ["read Panning v2", "657 events"], BLUE, False),
        ("Isabella", "2026-11-25 17:14", "Lock commit", ["657 events"], BLUE, False),
        ("Shahriar", "2026-11-27 23:28", "Root Canal", ["657 into the pool"], BLUE, False),
    ], "Same people, same steps. The one difference: this set recorded the sweep as its starting point, "
       "so Panning continued the main line and Lock read it."),
]


FLOW = {'m1619 s1 (WT): fails': ([(0, 1, ''), (1, 2, ''), (2, 3, ''), (3, 4, ''), (4, 5, ''), (1, 6, 'bad'), (6, 7, ''), (7, 8, '')], 5), 'm531 s1 (WT): fails': ([(0, 1, ''), (1, 2, ''), (1, 3, 'bad'), (3, 4, ''), (4, 5, '')], 2), 'm1603 s2 (Hom): fails': ([(0, 1, ''), (1, 2, ''), (1, 3, 'bad'), (3, 4, ''), (4, 5, '')], 2), 'm1606 s1 (Het): fails': ([(0, 1, ''), (0, 2, ''), (2, 3, ''), (1, 4, ''), (3, 4, ''), (3, 5, 'bad'), (5, 6, ''), (6, 7, '')], 4), 'm530 s1 (Het): works, for comparison': ([(0, 1, ''), (1, 2, ''), (2, 3, 'good'), (3, 4, ''), (4, 5, '')], None)}


def page(pdf, title, sub, steps, note):
    fig = plt.figure(figsize=(11, 8.5))
    fig.text(0.05, 0.95, title, fontsize=20, fontweight="bold", color=INK)
    fig.text(0.05, 0.915, sub + "  Rows are people, boxes sit at the date. Arrows show what each step was built from.",
             fontsize=11, color=MUTED)
    lanes = [l for l in LANES if any(s[0] == l for s in steps)]
    ax = fig.add_axes([0.17, 0.17, 0.8, 0.7])
    ts = [D(s[1]) for s in steps]
    t0, t1 = min(ts), max(ts)
    span = (t1 - t0).total_seconds() / 86400
    x = lambda t: (t - t0).total_seconds() / 86400
    w = span * 0.165
    ax.set_xlim(-w * 0.15, span + w * 1.1)
    ax.set_ylim(len(lanes) - 0.4, -0.6)
    ax.axis("off")
    for i, l in enumerate(lanes):
        ax.axhspan(i - 0.45, i + 0.45, color="#f3f4f6" if i % 2 == 0 else "white", zorder=0)
        fig.text(0.05, 0.17 + 0.7 * (1 - (i + 0.6) / (len(lanes) + 0.2)), l, fontsize=11.5,
                 fontweight="bold", color=INK, va="center")
    # pick a slot in the lane so boxes in the same lane do not overlap
    placed, centers = {}, []
    for k, (lane, when, ttl, lines, col, bad) in enumerate(steps):
        xi = x(D(when))
        row = lanes.index(lane)
        slot = 0
        for px in placed.get(lane, []):
            if abs(px - xi) < w * 1.05:
                xi = px + w * 1.08
        placed.setdefault(lane, []).append(xi)
        h = 0.78
        ax.add_patch(FancyBboxPatch((xi, row - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.12",
                                    fc="white", ec=col, lw=2.4 if bad else 1.2, zorder=3, mutation_aspect=0.25))
        ax.text(xi + w * 0.06, row - 0.26, ttl, fontsize=8.6, fontweight="bold", color=INK, va="center", zorder=4)
        ax.text(xi + w * 0.06, row - 0.1, D(when).strftime("%d %b").lstrip("0"), fontsize=8, color=col, va="center", zorder=4)
        for j, ln in enumerate(lines):
            ax.text(xi + w * 0.06, row + 0.06 + j * 0.13, ln, fontsize=7.6, color=MUTED, va="center", zorder=4)
        centers.append((xi, row))
    ax.set_xlim(-w * 0.15, max(c[0] for c in centers) + w * 1.05)
    edges, dead = FLOW[title]
    H = 0.39
    for i, j, kind in edges:
        (xa, ra), (xb, rb) = centers[i], centers[j]
        col = {"bad": RED, "good": BLUE}.get(kind, "#9aa0a6")
        lw = 3 if kind else 1
        if kind and ra != rb and xb >= xa + w:
            xm = xb - w * 0.2
            ax.plot([xa + w, xm, xm], [ra, ra, rb], color=col, lw=lw, zorder=6, solid_joinstyle="round")
            a, b_, cs = (xm, rb), (xb, rb), "arc3"
        elif ra == rb:
            a, b_, cs = (xa + w, ra), (xb, rb), "arc3"
        elif xb >= xa + w * 1.02:
            a = (xa + w * 0.5, ra + (H if rb > ra else -H))
            b_, cs = (xb, rb), "angle,angleA=90,angleB=0,rad=4"
        else:
            a = (xa + w * 0.5, ra + (H if rb > ra else -H))
            b_, cs = (xb + w * 0.5, rb + (-H if rb > ra else H)), "arc3"
        ax.annotate("", xy=b_, xytext=a, arrowprops=dict(arrowstyle="-|>", color=col, lw=lw, shrinkA=0,
                    shrinkB=1, connectionstyle=cs, mutation_scale=14 if kind else 10), zorder=2 if not kind else 6)
        if kind == "bad":
            ax.text(b_[0] - w * 0.05, b_[1] - 0.08, "what Lock actually read", ha="right", va="bottom",
                    fontsize=8.5, fontweight="bold", color=RED, zorder=7,
                    bbox=dict(fc="white", ec="none", pad=1))
    if dead is not None:
        xd, rd = centers[dead]
        ax.text(xd + w * 0.5, rd + H + 0.08, "dead end: Lock never read this", ha="center", va="top",
                fontsize=8.5, fontweight="bold", color=RED, zorder=7)
    fig.text(0.05, 0.11, note, fontsize=10.5, color=INK, wrap=True)
    fig.text(0.05, 0.04, "LCOM = LCOM549913, a shared lab PC. Red outline: the step where the wrong version went forward or could have been caught.\nEvent counts are "
             "decisions recorded in the curation sets (GUI_logs/curation), merged across every machine's copy. "
             "Times are Eastern.", fontsize=8, color=MUTED)
    pdf.savefig(fig)
    plt.close(fig)


with PdfPages(OUT) as pdf:
    for title, sub, steps, note in REC:
        page(pdf, title, sub, steps, note)
print("ok")
