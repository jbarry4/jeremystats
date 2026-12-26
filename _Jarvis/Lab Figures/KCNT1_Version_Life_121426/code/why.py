"""Why Lock read Prospector's sweep: the version trees, drawn."""
import os
import sys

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

# Each tree: nodes (key, column, row, label, sub, color), edges (parent, child),
# the node Lock picked, and the people's node. Row 0 is the trunk.
TREES = {
    "m530 s1 (Het): works": dict(
        nodes=[("j", 0, 0, "Junction pool", "v0 · 1,315 candidates", "Rain · 3 Nov · BarryLab", GRAY),
               ("p", 1, 0, "Prospector sweep", "v1 · 199 Spike", "AI run on BarryLab · 4 Nov", AMBER),
               ("h", 2, 0, "Panning", "v2 · 657 spike", "Isabella · 23 Nov · MacBook", GREEN),
               ("L", 3, 0, "Lock", "657 events", "run: Rain · commit: Isabella", BLUE)],
        edges=[("j", "p"), ("p", "h"), ("h", "L")], pick="h", people="h",
        names={"j": "0", "p": "2", "h": "3"}),
    "m1619 s1 (WT): fails": dict(
        nodes=[("j", 0, 0, "Junction pool", "v0 · 1,015 candidates", "Rain · 4 Nov · BarryLab", GRAY),
               ("p", 1, 0, "Prospector sweep", "v1 · 168 Spike", "AI run on BarryLab · 4 Nov", AMBER),
               ("h", 1, 1, "Panning", "v2 · 634 spike", "Isabella · 20 Nov · BarryLab", GREEN),
               ("L", 3, 0, "Lock", "168 events", "run: Rain · commit: Isabella", RED)],
        edges=[("j", "p"), ("j", "h"), ("p", "L")], pick="p", people="h",
        names={"j": "0", "p": "2", "h": "0.1"}),
    "m1606 s1 (Het): fails": dict(
        nodes=[("j", 0, 0, "Junction pool", "v0 · 520 candidates", "Shahriar · 21 Oct", GRAY),
               ("p1", 1, 0, "Prospector sweep 1", "v1 · 142 Spike", "AI run on BarryLab · 4 Nov", AMBER),
               ("p2", 2, 0, "Prospector sweep 2", "v2 · 189 Spike", "AI · banked on LCOM549913, 9 Nov", AMBER),
               ("h", 2, 1, "Panning", "v3 · 921 spike", "Isabella · 10 Nov · LCOM549913", GREEN),
               ("L", 3, 0, "Lock", "145 events", "run: Rain · commit: Rain", RED)],
        edges=[("j", "p1"), ("p1", "p2"), ("p1", "h"), ("p2", "L")], pick="p2", people="h",
        names={"j": "0", "p1": "2", "p2": "3", "h": "2.1"}),
}

TREES2 = {
    "m531 s1 (WT): fails": dict(
        nodes=[("j", 0, 0, "Junction pool", "v0 · 848 candidates", "Rain · 4 Nov · BarryLab", GRAY),
               ("p", 1, 0, "Prospector sweep", "v1 · 10 Spike", "AI run on BarryLab · 4 Nov", AMBER),
               ("h", 1, 1, "Panning", "v2 · 458 spike", "Isabella · 18 Nov · LCOM549913", GREEN),
               ("L", 3, 0, "Lock", "10 events", "run: Rain · commit: Isabella", RED)],
        edges=[("j", "p"), ("j", "h"), ("p", "L")], pick="p", people="h",
        names={"j": "0", "p": "2", "h": "0.1"}),
    "m1603 s2 (Hom): fails": dict(
        nodes=[("j", 0, 0, "Junction pool", "v0 · 445 candidates", "Rain · 3 Nov · BarryLab", GRAY),
               ("p", 1, 0, "Prospector sweep", "v1 · 146 Spike", "AI run on BarryLab · 4 Nov", AMBER),
               ("h", 1, 1, "Panning", "v2 · 381 spike", "Isabella · 13 Nov · LCOM549913", GREEN),
               ("L", 3, 0, "Lock", "146 events", "run: Rain · commit: Isabella", RED)],
        edges=[("j", "p"), ("j", "h"), ("p", "L")], pick="p", people="h",
        names={"j": "0", "p": "2", "h": "0.1"}),
}


def draw_tree(ax, title, t):
    ax.set_xlim(-0.6, 4.1)
    ax.set_ylim(-1.75, 0.95)
    ax.axis("off")
    ok = t["pick"] == t["people"]
    ax.text(-0.6, 0.85, title, fontsize=13, fontweight="bold", color=INK, va="top")
    ax.axhspan(-0.42, 0.42, xmin=0.02, xmax=0.98, color="#f3f4f6", zorder=0)
    ax.text(4.05, 0.0, "main line", rotation=90, va="center", ha="center", fontsize=8, color=MUTED)
    pos = {k: (c, -r * 1.05) for k, c, r, *_ in t["nodes"]}
    for a, b in t["edges"]:
        (x0, y0), (x1, y1) = pos[a], pos[b]
        if y0 == y1:
            ax.annotate("", xy=(x1 - 0.42, y1), xytext=(x0 + 0.42, y0),
                        arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1.2))
        else:
            ax.annotate("", xy=(x1 - 0.42, y1), xytext=(x0, y0 - 0.3),
                        arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1.2,
                                        connectionstyle="angle,angleA=-90,angleB=180,rad=6"))
    for k, c, r, lab, sub, by, col in t["nodes"]:
        x, y = pos[k]
        picked = k == t["pick"]
        if k == "L":
            pass
        ax.add_patch(FancyBboxPatch((x - 0.42, y - 0.27), 0.84, 0.54, boxstyle="round,pad=0.02,rounding_size=0.06",
                                    fc="white", ec=(RED if picked and not ok else BLUE if picked else col),
                                    lw=2.6 if picked else 1.3, zorder=3))
        ax.add_patch(FancyBboxPatch((x - 0.42, y - 0.27), 0.07, 0.54, boxstyle="square,pad=0", fc=col, ec="none", zorder=4))
        ax.text(x - 0.3, y - 0.2, by, fontsize=7.6, color=INK, style="italic", va="center", zorder=5)
        ax.text(x - 0.3, y + 0.12, lab, fontsize=9.2, fontweight="bold", color=INK, va="center", zorder=5)
        ax.text(x - 0.3, y - 0.04, sub, fontsize=8.2, color=MUTED, va="center", zorder=5)
        ax.text(x + 0.38, y + 0.2, ("name " + t["names"][k]) if k in t["names"] else "", fontsize=7.5, color=MUTED, ha="right", va="center", zorder=5)
        if picked:
            ax.text(x, y + 0.36, "Lock's default", ha="center", fontsize=8.5, fontweight="bold",
                    color=RED if not ok else BLUE)
    verdict = ("Panning continues the main line, so it is the newest. Lock reads the people's calls."
               if ok else "Panning sits on a side branch. Lock takes the main line's tip: Prospector's sweep.")
    ax.text(-0.6, -1.55 if any(n[2] for n in t["nodes"]) else -0.62, verdict, fontsize=9.5, color=BLUE if ok else RED, va="center")


with PdfPages(OUT) as pdf:
    # ---- page 1: the mechanism ----
    fig = plt.figure(figsize=(11, 8.5))
    fig.text(0.05, 0.95, "Why Lock read Prospector's sweep on four KCNT1 recordings, and who touched each step", fontsize=18, fontweight="bold", color=INK)
    fig.text(0.05, 0.915, "Lock's batch mode starts every row on the newest version of the MAIN LINE, by number. "
             "A side branch is never the default, however recent it is.", fontsize=11.5, color=MUTED)
    fig.text(0.05, 0.89, "Every version records what it was built from. Where Panning was recorded as built from an older "
             "version, it became a side branch", fontsize=11.5, color=MUTED)
    fig.text(0.05, 0.865, "and Prospector's sweep stayed the tip of the main line.", fontsize=11.5, color=MUTED)
    for i, (title, t) in enumerate(TREES.items()):
        ax = fig.add_axes([0.03, 0.6 - i * 0.27, 0.94, 0.25])
        draw_tree(ax, title, t)
    fig.text(0.05, 0.035, "Names are the lineage names the app gives on Rainberry, where the batch was submitted. Re-imports of "
             "the same pool are left out. Code: web/js/braces.js newestOf, backend/versions.py label_rows and newest.",
             fontsize=8, color=MUTED)
    pdf.savefig(fig)
    plt.close(fig)

    # ---- page 1b: the other two failures ----
    fig = plt.figure(figsize=(11, 8.5))
    fig.text(0.05, 0.95, "The other two failures: m531 and m1603", fontsize=18, fontweight="bold", color=INK)
    fig.text(0.05, 0.915, "Same pattern as m1619: Panning was recorded as built from Junction's pool, so it became side branch 0.1 "
             "and Lock read Prospector's sweep.", fontsize=11.5, color=MUTED)
    for i, (title, t) in enumerate(TREES2.items()):
        ax = fig.add_axes([0.03, 0.6 - i * 0.3, 0.94, 0.25])
        draw_tree(ax, title, t)
    fig.text(0.05, 0.035, "Names are the lineage names the app gives on Rainberry, where the batch was submitted. Re-imports of "
             "the same pool are left out.", fontsize=8, color=MUTED)
    pdf.savefig(fig)
    plt.close(fig)

    # ---- page 2: all ten checked ----
    fig = plt.figure(figsize=(11, 8.5))
    fig.text(0.05, 0.94, "The rule predicts all ten", fontsize=20, fontweight="bold", color=INK)
    fig.text(0.05, 0.905, "Run on Rainberry's copy of the bank, the same rule picks exactly the version the 24 November "
             "batch read, for every recording.", fontsize=11.5, color=MUTED)
    rows = [
        ("m1619 s1", "WT", "Junction v0", "side 0.1", "Prospector v1", "168 / 634", "Isabella, BarryLab", "Isabella", True),
        ("m531 s1", "WT", "Junction v0", "side 0.1", "Prospector v1", "10 / 458", "Isabella, LCOM549913", "Isabella", True),
        ("m1606 s1", "Het", "Prospector sweep 1", "side 2.1", "Prospector v2", "145 / 921", "Isabella, LCOM549913", "Rain", True),
        ("m1603 s2", "Hom", "Junction v0", "side 0.1", "Prospector v1", "146 / 381", "Isabella, LCOM549913", "Isabella", True),
        ("m526 s1", "WT", "Prospector sweep", "main line", "Panning v2", "802", "Rain, DESKTOP-AH45FAE", "Isabella", False),
        ("m1609 s1", "Het", "Prospector sweep", "main line", "Panning v2", "811", "Isabella, LCOM549913", "Isabella", False),
        ("m576 s1", "Het", "Prospector sweep", "main line", "Panning v2", "538", "Rain, DESKTOP-AH45FAE", "Isabella", False),
        ("m530 s1", "Het", "Prospector sweep", "main line", "Panning v2", "657", "Isabella, MacBook", "Isabella", False),
        ("m306 s1", "Hom", "Prospector sweep", "main line", "Panning v2", "538", "Isabella, MacBook", "Isabella", False),
        ("m1604 s2", "Hom", "Prospector sweep", "main line", "Panning v2", "900", "Maddie, BarryLab", "Rain", False),
    ]
    hdr = ["Recording", "Geno", "Panning built from", "Panning on", "Lock read", "Lock / kept", "Panning saved by", "Lock committed by"]
    xs = [0.05, 0.135, 0.18, 0.32, 0.41, 0.52, 0.62, 0.82]
    y = 0.83
    for x, h in zip(xs, hdr):
        fig.text(x, y, h.upper(), fontsize=8, fontweight="bold", color=MUTED)
    fig.add_artist(plt.Line2D([0.05, 0.95], [y - 0.012, y - 0.012], color=INK, lw=0.8))
    for r in rows:
        y -= 0.052
        bad = r[-1]
        if bad:
            fig.add_artist(FancyBboxPatch((0.045, y - 0.016), 0.91, 0.044, boxstyle="square,pad=0",
                                          fc="#fbeeea", ec="none", transform=fig.transFigure, zorder=0))
        for i, (x, v) in enumerate(zip(xs, r[:-1])):
            col = INK
            if i == 3:
                col = RED if bad else BLUE
            if i == 4:
                col = AMBER if bad else GREEN
            fig.text(x, y, v, fontsize=10, color=col, fontweight="bold" if i in (0, 4) else "normal")
        fig.add_artist(plt.Line2D([0.05, 0.95], [y - 0.018, y - 0.018], color=RULE, lw=0.5))
    fig.text(0.05, y - 0.045, "All ten Lock runs were submitted by Rain on Rainberry, 24 Nov 18:29-18:34 ET, as one VACC batch (array 6700734). "
             "Lock / kept = events in the Lock / spikes people kept in Panning.", fontsize=9, color=MUTED)
    y -= 0.11
    notes = [
        "Not a sync delay: every Panning version had reached Rainberry before the batch (its shard dates them 10 to 23 Nov).",
        "Not a deliberate choice, as far as the records show: the version read matches the default in every row, the six good ones included.",
        "Open question: why three Panning saves point at Junction's v0. Those curation sets were opened on 3-4 Nov, before the "
        "sweep at 17:12 on 4 Nov,",
        "     which fits the set still pointing at v0 when Isabella saved, but the sets do not keep their parent history.",
        "Fixes: default Lock, Braces and Eye to the newest Panning version and refuse a Prospector start when one exists; "
        "make Panning save with the newest",
        "     version as its parent; re-Lock the four recordings and re-run the 10-mice pipeline.",
    ]
    for n in notes:
        fig.text(0.05, y, n, fontsize=10, color=INK)
        y -= 0.035
    pdf.savefig(fig)
    plt.close(fig)

    # ---- page 3: who touched each step ----
    fig = plt.figure(figsize=(11, 8.5))
    fig.text(0.05, 0.94, "Who did each step, and where it could have been caught", fontsize=20, fontweight="bold", color=INK)
    fig.text(0.05, 0.905, "For the investigation, not a verdict. The root cause is the app's default; the people below are where "
             "a question should go or where a check was possible.", fontsize=11, color=MUTED)
    stages = [
        ("1  Detection + Junction pool", "Rain (9 recordings), Shahriar (m1606 pool + Doppler, 20-21 Oct)", "Not implicated",
         "Pools are the same input for good and bad recordings.", GRAY),
        ("2  Prospector sweep", "Prospector (AI), run pr20261104-071200 on BarryLab, 4 Nov 17:11", "Not implicated",
         "Banked as a record of the AI's calls, as designed.", GRAY),
        ("2b m1606's second sweep", "Banked on LCOM549913, 9 Nov 12:05; 1,038 events, about twice the 518 of sweep 1", "Ask",
         "Who opened m1606 on LCOM549913 on 9 Nov? A doubled count suggests the sweep was imported twice. It took the main line.", AMBER),
        ("3  Panning save", "Isabella saved all four side-branch versions (m1606 10 Nov, m1603 13 Nov, m531 18 Nov on LCOM549913; m1619 20 Nov on BarryLab)",
         "Investigate first", "Why did these saves record Junction v0 / sweep 1 as their parent? Her m1609 save on the same machine, "
         "one hour later on 13 Nov, recorded the sweep. Was an older version picked in Panning, or was the machine's copy stale?", RED),
        ("4  Lock batch", "Rain, Rainberry, 24 Nov 18:29-18:34, all ten rows", "Check was possible",
         "Each row's starting version was left on the default. The row shows the version; it did not warn that a newer Panning version existed.", RED),
        ("5  Lock commit", "Isabella 8 (incl. m1619, m531, m1603), 24-25 Nov, Central time; Rain 2 (m1606, m1604), 27 Nov", "Check was possible",
         "Each note said \"reading v1\" or \"reading v2\", and counts fell from 634 to 168 (m1619) and 458 to 10 (m531).", RED),
        ("6  Root Canal read + poster", "Shahriar (Homebarry), 27 Nov", "Check was possible",
         "Read the Locks as committed; m531 entered the 10-mice pool with 10 spikes.", AMBER),
        ("0  The app", "Lock's default (braces.js newestOf) + Panning's parent rule", "Root cause",
         "A side-branch Panning version is never the default, and no warning is shown. Applies to every user.", RED),
    ]
    y = 0.85
    for name, who, tag, what, col in stages:
        fig.add_artist(FancyBboxPatch((0.05, y - 0.068), 0.006, 0.078, boxstyle="square,pad=0", fc=col, ec="none",
                                      transform=fig.transFigure))
        fig.text(0.07, y, name, fontsize=12, fontweight="bold", color=INK)
        fig.text(0.95, y, tag.upper(), fontsize=9, fontweight="bold", color=col, ha="right")
        fig.text(0.07, y - 0.027, who, fontsize=9.5, color=INK, style="italic")
        import textwrap
        for j, ln in enumerate(textwrap.wrap(what, 165)):
            fig.text(0.07, y - 0.052 - j * 0.022, ln, fontsize=9.5, color=MUTED)
        y -= 0.1 + 0.02 * (len(textwrap.wrap(what, 165)) - 1)
    pdf.savefig(fig)
    plt.close(fig)
print("ok")
