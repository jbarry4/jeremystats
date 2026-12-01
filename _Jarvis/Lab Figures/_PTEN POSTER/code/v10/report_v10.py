"""PTEN poster v10 readout (2026-11-30), for writing the figure legends. Rain (speaker notes on v9): "an output explaining
each graph that has been added or altered since version 7 ... show each figure at each stage, and what changed. When they
got added. Also add a branching for the IED and DS BIG PICTURE showing ... spike level vs mouse level." The user: "PDF menu
style. Start with the variations to choose from for v11 ... And below it the general history ... Indicate in a lil
schematic where it was on the poster in each iteration ... keep the slots the same, and if something stay the same ... put
it back with a faint gray overlay".

Reads the four decks themselves (v7, v8: Rain's; v9 with her comments; v10), their pictures by shape id, and the stats
files of code/v10/data. Writes PTEN_v10_figure_readout.pdf next to the poster.

  python report_v10.py"""
import io
import json
import os
import textwrap
import zipfile

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch, Rectangle
from PIL import Image

import style as S
from deckshapes import shapes

HERE = os.path.dirname(os.path.abspath(__file__))
POSTER = os.path.normpath(os.path.join(HERE, "..", ".."))
DECKS = {"v7": "PTEN_poster_v7_RY_edits_with_text_.pptx", "v8": "PTEN_poster_v8_RY_edits_with_text_.pptx",
         "v9": "PTEN_poster_v9_Rain_comments.pptx", "v10": "PTEN_poster_v10.pptx"}
WHEN = {"v7": "Rain, 11-29", "v8": "Rain, 11-29", "v9": "11-29 (this work)", "v10": "11-30 (this work)"}
VERS = list(DECKS)
SH = {v: shapes(os.path.join(POSTER, f)) for v, f in DECKS.items()}
ZIP = {v: zipfile.ZipFile(os.path.join(POSTER, f)) for v, f in DECKS.items()}
DATA = os.path.join(HERE, "data")
OUT = os.path.join(HERE, "out")
MAG, INK, SOFT, FAINT = "#A8326E", S.INK, S.SOFT, "#C9CED6"
CARD = {201: "Intro", 206: "Methods", 218: "Biomarkers", 241: "Behavior", 272: "Theta / CNO", 286: "IEDs & DS", 310: "Discussion",
        314: "Refs"}
FIGNO = {"v7": {206: 1, 218: 2, 241: 3, 286: 4, 272: 5}, "v8": {206: 1, 218: 2, 241: 3, 286: 4, 272: 5},
         "v9": {201: 1, 206: 2, 218: 3, 272: 4, 241: 5, 286: 6}, "v10": {201: 1, 206: 2, 218: 3, 272: 4, 241: 5, 286: 6}}
S.apply()
plt.rcParams.update({"font.size": 9.5})


# ------------------------------------------------------------------------------------------------ deck helpers
def image(v, sid):
    s = SH[v].get(sid)
    if not s or not s["img"]:
        return None
    return Image.open(io.BytesIO(ZIP[v].read(s["target"]))).convert("RGBA")


def card_of(v, sid):
    b = SH[v][sid]["box"]
    cx, cy = b[0] + b[2] / 2, b[1] + b[3] / 2
    for cid in CARD:
        c = SH[v].get(str(cid))
        if c and c["box"]:
            x, y, w, h = c["box"]
            if x <= cx <= x + w and y <= cy <= y + h:
                return cid
    return None


def letter_of(v, sid):
    b = SH[v][sid]["box"]
    best, dmin = None, 0.75
    for k, s in SH[v].items():
        if (s["name"] or "").startswith("Panel ") and s["box"]:
            d = np.hypot(s["box"][0] + 0.36 - b[0], s["box"][1] + 0.08 - b[1])
            if d < dmin:
                best, dmin = s["txt"].strip(), d
    return best


def label(v, ids):
    ids = [i for i in ids if i in SH[v] and SH[v][i]["img"]]
    if not ids:
        return "not on the poster"
    c = card_of(v, ids[0])
    n = FIGNO[v].get(c)
    let = letter_of(v, ids[0])
    sec = CARD.get(c, "?")
    if n is None:
        return "%s, no figure number" % sec
    return "Figure %d%s (%s)" % (n, let or "", sec)


# ------------------------------------------------------------------------------------------------ page helpers
def page(kicker, title, sub=None):
    fig = plt.figure(figsize=(8.5, 11))
    fig.text(0.6 / 8.5, 1 - 0.45 / 11, kicker.upper(), fontsize=9, color=MAG, fontweight="bold", va="top")
    fig.text(0.6 / 8.5, 1 - 0.68 / 11, title, fontsize=15, fontweight="bold", va="top", color=INK)
    if sub:
        wrap(fig, 0.6, 1.08, 7.3, sub, 10, color=SOFT, italic=True)
    return fig


def wrap(fig, x, y, w, text, size=9.5, color=INK, bold=False, italic=False, lh=1.32, cpi=None):
    """text wrapped to w inches at (x, y) inches from the top left; returns the y below it."""
    cpi = cpi or 72.0 / (size * 0.50)
    lines = []
    for para in text.split("\n"):
        lines += textwrap.wrap(para, max(int(w * cpi), 10)) or [""]
    for ln in lines:
        fig.text(x / 8.5, 1 - y / 11, ln, fontsize=size, color=color, fontweight="bold" if bold else "normal",
                 fontstyle="italic" if italic else "normal", va="top")
        y += size * lh / 72.0
    return y


def section(fig, x, y, w, head, body, size=8.9):
    y = wrap(fig, x, y, w, head, size + 0.6, bold=True)
    return wrap(fig, x, y + 0.02, w, body, size) + 0.12


def ax_in(fig, x, y, w, h):
    return fig.add_axes([x / 8.5, 1 - (y + h) / 11, w / 8.5, h / 11])


def show(ax, ims, state="new"):
    """one slot: the picture(s) fitted in; 'same' greys it out, 'none' leaves the slot empty."""
    ax.set_xlim(0, 1)
    ax.set_ylim(1, 0)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_color(FAINT)
        s.set_linewidth(0.8)
    if state == "none" or not ims:
        for s in ax.spines.values():
            s.set_linestyle((0, (3, 3)))
        ax.text(0.5, 0.5, "not on the poster", ha="center", va="center", fontsize=8.5, color=SOFT)
        return
    bw, bh = ax.get_position().width * 8.5, ax.get_position().height * 11
    n = len(ims)
    for k, im in enumerate(ims):
        y0, y1 = k / n, (k + 1) / n
        a = im.size[1] / im.size[0]
        cell_a = (y1 - y0) * bh / bw
        if a > cell_a:                                  # tall: fit height
            hh = (y1 - y0) * 0.96
            ww = hh * bh / (a * bw)
        else:
            ww = 0.96
            hh = ww * a * bw / bh
        x0 = 0.5 - ww / 2
        yy = (y0 + y1) / 2 - hh / 2
        ax.imshow(np.asarray(im), extent=(x0, x0 + ww, yy + hh, yy), interpolation="lanczos", zorder=1)
    if state == "same":
        ax.add_patch(Rectangle((0, 0), 1, 1, fc="#B9BEC6", alpha=0.62, zorder=5, transform=ax.transAxes))
        ax.text(0.5, 0.5, "unchanged", ha="center", va="center", fontsize=9, color=INK, fontweight="bold", zorder=6,
                transform=ax.transAxes)


def schematic(ax, v, ids):
    """the poster as boxes: sections, and where this graph sits (magenta)."""
    ax.set_xlim(0, 48)
    ax.set_ylim(36, 0)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.add_patch(Rectangle((0, 0), 48, 36, fc="#F3F5F2", ec=FAINT, lw=0.6))
    hb = SH[v]["2"]["box"]
    ax.add_patch(Rectangle((0, 0), 48, hb[3], fc="#154734", ec="none"))
    for cid, nm in CARD.items():
        c = SH[v].get(str(cid))
        if c and c["box"]:
            x, y, w, h = c["box"]
            ax.add_patch(Rectangle((x, y), w, h, fc="white", ec="#AEB6C0", lw=0.4))
            ax.text(x + 0.6, y + 0.4, nm, fontsize=4.2, color=SOFT, va="top")
    for i in ids:
        s = SH[v].get(i)
        if s and s["img"]:
            x, y, w, h = s["box"]
            ax.add_patch(Rectangle((x, y), w, h, fc=MAG, ec=MAG, alpha=0.85, lw=0.6))


def history_page(pdf, g):
    fig = page("Part 2 · history · %s" % g["now"], g["title"])
    x0, w = 0.6, 7.3
    sw = (w - 3 * 0.15) / 4
    states = {}
    prev = None
    for v in VERS:
        ids = g["ids"].get(v, [])
        hs = tuple(SH[v][i]["img"] for i in ids if i in SH[v] and SH[v][i]["img"])
        states[v] = "none" if not hs else "same" if (prev is not None and hs == prev) else "new"
        prev = hs if hs else None
    for k, v in enumerate(VERS):
        x = x0 + k * (sw + 0.15)
        fig.text(x / 8.5, 1 - 1.12 / 11, "%s  ·  %s" % (v, WHEN[v]), fontsize=9, fontweight="bold", va="top")
        fig.text(x / 8.5, 1 - 1.31 / 11, label(v, g["ids"].get(v, [])), fontsize=8.2, color=SOFT, va="top")
        schematic(ax_in(fig, x, 1.52, sw, sw * 36 / 48), v, g["ids"].get(v, []))
        ims = [image(v, i) for i in g["ids"].get(v, [])]
        ims = [im for im in ims if im is not None]
        show(ax_in(fig, x, 1.52 + sw * 0.75 + 0.12, sw, g.get("slot_h", 1.75)), ims, states[v])
    y = 1.52 + sw * 0.75 + 0.12 + g.get("slot_h", 1.75) + 0.3
    big = g.get("big")
    if not big:                                         # the v10 picture itself, larger
        cur = [image("v10", i) for i in g["ids"].get("v10", [])]
        cur = [c for c in cur if c is not None]
        if cur:
            big = io.BytesIO()
            cur[0].save(big, format="PNG")
            big.seek(0)
    if big:
        im = Image.open(big)
        bh = min(w * im.size[1] / im.size[0], g.get("big_h", 2.2))
        bw = bh * im.size[0] / im.size[1]
        a = ax_in(fig, x0 + (w - bw) / 2, y, bw, bh)
        a.imshow(np.asarray(im.convert("RGB")))
        a.axis("off")
        fig.text((x0 + w) / 8.5, 1 - (y - 0.05) / 11, "v10, larger", fontsize=7.5, color=SOFT, ha="right", va="bottom")
        y += bh + 0.25
    cw = (w - 0.3) / 2
    yl = section(fig, x0, y, cw, "What it shows", g["shows"])
    if g.get("numbers"):
        yl = section(fig, x0, yl, cw, "Numbers", g["numbers"])
    yr = section(fig, x0 + cw + 0.3, y, cw, "What changed, and when", g["changes"])
    if g.get("legend"):
        yr = section(fig, x0 + cw + 0.3, yr, cw, "For the legend", g["legend"])
    if g.get("source"):
        section(fig, x0 + cw + 0.3, yr, cw, "Source", g["source"], size=8.5)
    footer(fig)
    pdf.savefig(fig)
    plt.close(fig)


PAGE = [0]


def footer(fig):
    PAGE[0] += 1
    fig.text(0.6 / 8.5, 0.35 / 11, "PTEN poster v10 · figure readout for the legends · 2026-11-30", fontsize=7.5, color=SOFT)
    fig.text(7.9 / 8.5, 0.35 / 11, str(PAGE[0]), fontsize=7.5, color=SOFT, ha="right")


def pfmt(p):
    if p is None or not np.isfinite(p):
        return "n/a"
    if p < 0.001:
        return "%.0e" % p
    return "%.3f" % p if p < 0.01 else "%.2f" % p


# ------------------------------------------------------------------------------------------------ the graphs
AB = json.load(open(os.path.join(DATA, "ds_ab_stats_v10.json")))
CN = json.load(open(os.path.join(DATA, "ds_cno_stats_v10.json")))


def ab_numbers(col, unit):
    pa, sl = AB[col]["per animal"], AB[col]["spike level"]
    def row(grp, key, name):
        return "%s: per animal P %s; spike level P %s" % (name, pfmt(pa[grp][key]["p"]), pfmt(sl[grp][key]["p"]))
    return "\n".join([row("IED status", "0-1", "IED− vs control"), row("IED status", "0-2", "IED+ vs control"),
                      row("IED status", "1-2", "IED+ vs IED−"), row("KO level", "0-1", "Lo KO vs control"),
                      row("KO level", "0-2", "Hi KO vs control"), row("KO level", "1-2", "Hi vs Lo KO")])


GRAPHS = [
    dict(now="Figure 1B", title="The hippocampus, the probe and the circuit", ids={"v7": ["20"], "v8": ["20"], "v9": ["402"], "v10": ["402"]},
         big=os.path.join(OUT, "I_dg10.png"), big_h=1.95,
         shows="The dorsal hippocampus at AP −1.9 mm (Allen CCFv3 laminae; the KCNT1 poster's section) with the 64-contact probe "
               "(20 µm apart) down through CA1 and both dentate blades. LECII fibers run in the outer and MECII fibers in the middle "
               "molecular layer of both blades. Granule cells (the lab's drawing, groups of eight, 56 cells) with PTEN knockout granule "
               "cells among them (magenta: bigger somata, more and longer dendrites; 7 of 9 in the lower blade, as in the histology, "
               "Figure 1C). Mossy fibers leave granule cells' somata, cross the hilus and run in CA3's stratum lucidum to the CA3 "
               "pyramidal cells; CA3 Schaffer collaterals reach CA1 stratum radiatum; ECIII fibers reach CA1 stratum "
               "lacunosum-moleculare. CA1 pyramidal cells along their layer.",
         numbers="None: a schematic. The number and place of the knockout cells is illustrative.",
         changes="v7: an abstract circuit sat in the Methods. v8: Rain moved it to the Introduction as an example (\"We do not need "
                 "to use this specific circuit image\"). v9: replaced by this anatomical drawing with CA1, the probe and many granule "
                 "cells. v10 (Jeremy): mossy fibers tied to the granule cells; CA1 and CA3 pyramidal cells; Schaffer collaterals to "
                 "SR; ECIII to SLM; LECII / MECII; the knockout cells drawn as whole, bigger cells.",
         legend="The v9 legend still says \"lateral (LEC) and medial (MEC)\" and does not mention CA1/CA3 cells, Schaffer collaterals "
                "or ECIII.",
         source="code/v10/fig_intro10.py (atlas: Jarvis Seahorse fine10; cells: the lab's drawings)"),
    dict(now="Figure 2A", title="Jeremy's task diagram", ids={"v8": ["30"], "v9": ["30"], "v10": ["30"]},
         shows="The task across probe phases P7–P10: each phase moves the goal; visible goals V1–V4 and hidden goals H1–H4, "
               "with the remembered (x, y) of earlier goals.",
         changes="Added by Rain in v8 (\"Add this diagram Jeremy sent us here instead!\"). v9: 10% smaller to squish the Methods. "
                 "v10: back to full size (the thinner header and bands gave the room).",
         legend="The Figure 2 legend still describes A as the head-fixed recording (Rain's to rewrite).",
         source="Jeremy (pasted by Rain)"),
    dict(now="Figure 4A", title="Theta CSD with the LFP, three mice", ids={v: ["275"] for v in VERS},
         shows="Theta-band current source density (sinks blue, sources red) with each contact's LFP over it, in a representative WT, "
               "Pten KO IED− and Pten KO IED+ mouse, CA1 SP to the lower blade's OML; the lab's cells beside the layers; 1 s bar.",
         numbers="None: representative recordings.",
         changes="v7, v8: Figure 5A, at the bottom of column 2. v9: Figure 4A, at the top of column 2 (Theta before Behavior). "
                 "v10: a border round each CSD (Jeremy); no background (it would change every colour bar).",
         source="code/v10/fig_theta.py (the opening figure, panel D, read back through its colour bar)"),
    dict(now="Figure 4C", title="The IED+ mice's average IED, baseline and after CNO", ids={v: ["279"] for v in VERS},
         shows="Voltage by layer (µV) around the IED peak, average of the IED+ mice, at baseline and after CNO. IP initiation "
               "phase, PP propagation phase. The IED starts at GCL2 over MML2 and its waveform is the same after CNO.",
         changes="Unchanged picture. v7, v8: Figure 5D. v9, v10: Figure 4C (the meeting: \"the baseline after CNO should be C\").",
         source="behavior menu page 25 a, b (code/v6/fig_theta.py)"),
    dict(now="Figure 4D", title="IED rate after CNO (the slot of the patch-clamp panel)",
         ids={"v7": ["281"], "v8": ["281"], "v9": ["406"], "v10": ["406"]},
         shows="IEDs per minute in each IED+ mouse that has both recordings, at baseline and after CNO, with each mouse's rate ratio.",
         numbers="m5 0.44 → 3.76 per min (×8.6, P 1e-32); m28 1.15 → 3.37 (×2.9, P 4e-12); m34 0.51 → 1.62 (×3.2, "
                 "P 2e-04); m13 1.76 → 1.19 (×0.68, P 0.02). Each mouse: exact rate test. All four: ×2.7 (95% CI 0.88–8.5), "
                 "P 0.06 (Poisson, each mouse its own baseline, overdispersion). m3 has no CNO recording.",
         changes="v7, v8: this slot held the patch clamp (Figure 5C: CNO cuts the firing of hM4D-expressing KO granule neurons, "
                 "−4.3 spikes/sweep, P 0.037). v9: removed (Rain: \"Can remove/replace\"; the meeting: the bottom left should show "
                 "that the IED rate does not go down) and replaced by this panel. v10: drawn larger.",
         source="PTEN CNO supplement (11-29), question A: Root Canal Halo set"),
    dict(now="Figure 4E", title="Theta current as a marker of the IED mice", ids={v: ["283"] for v in VERS},
         shows="Left: ROC for calling the 5 IED mice against the 16 others from the lower-blade theta current (MML2 + GCL2), at "
               "baseline and after CNO. Right: each mouse's current at baseline and after CNO by group (black: group means); the "
               "dashed line is the baseline cutoff that separates them best.",
         numbers="AUC 0.97 at baseline (P < 0.001), 0.78 after CNO (P 0.075): a drop of 0.20 (P 0.026, paired bootstrap). Above "
                 "the cutoff at baseline: all 5 IED mice and 2 of 16 others. The CNO drop itself picks out the IED mice: AUC 0.89 "
                 "(P 0.008). 21 mice: 8 WT, 8 KO without IEDs, 5 IED.",
         changes="v7, v8: Figure 5E, titled \"Loss of AUC with CNO 0.20, P 0.026\" and \"CNO drop as predictor\". v9: redrawn so it "
                 "explains itself (Shahriar: \"Explain right hand side graph\"; the meeting: \"I don't know what 0.20 means\"): "
                 "\"AUC falls by 0.20\", base/CNO under each pair, the cutoff named. v10: drawn larger.",
         source="behavior menu page 22 a (code/v9/fig_theta9.py)"),
    dict(now="Figure 5E", title="Cue against place: visible phase 8", ids={v: ["255"] for v in VERS},
         shows="Visible (cued) goal, phase 8 only, the first 10 directed runs: the old-place share (filled: % of the runs to the old "
               "place or to the cue that went to the old place) and the same share for a never-used zone (open), by group.",
         numbers="Old place: WT 36%, Lo 28%, Hi 18% (Hi against WT P 0.010; Lo against WT P 0.24). Never-used zone: 22, 20, 25%.",
         changes="Unchanged picture v7 to v9 (Figure 3E, then 5E). v10: a title says which phase and which condition (Jeremy: "
                 "\"Is this phase 1-10, or 8-10? ... hidden and visible or only one?\"); y axis \"% of the 10 runs\".",
         source="behavior menu page 6 a (code/v10/fig_behavior2.py)"),
    dict(now="Figure 5J", title="Arriving at the hidden goal: runs, one run, speed",
         ids={"v7": ["265", "26"], "v8": ["265", "26"], "v9": ["408"], "v10": ["408"]}, slot_h=1.9, big_h=2.0,
         shows="Top: every directed run into the hidden goal at phase 10 of one mouse per group, centred on the goal and coloured by "
               "speed; the dot is where the mouse was 1.2 s after entering (green inside = reward, red outside = miss). Middle: one "
               "typical run each, with its slowing ratio. Bottom: mean speed around goal entries (± SE) at the trained location, "
               "the last hidden rotation and the last cued rotation.",
         numbers="M22 (WT) 13 runs, 54% rewarded; M10 (Lo) 14 runs, 57%; M34 (Hi) 27 runs, 4%. Slowing ratios 0.53, 0.52, 0.79. "
                 "Speed in the reward window, Hi against WT: last hidden rotation 16.4 against 11.5 cm/s (P < 0.001); trained "
                 "location and cued last rotation P 0.18.",
         changes="v7, v8: only the speed curves were drawn; Rain pasted a screenshot of the report's Fig 8 above them (\"These parts "
                 "of figure J got cut. Very important to keep these!\"). v9: all three parts redrawn as one panel from the "
                 "behavior menu's vector page. v10: unchanged.",
         source="behavior menu page 10 a, b, c (code/v9/fig_behavior9.py)"),
    dict(now="Figure 5K", title="Hidden phase 10: entries against rewards", ids={"v9": ["409"], "v10": ["409"]},
         shows="Each mouse's goal-zone entries against its rewards at hidden phase 10, with the lines of 1 reward per 3 and per 6 "
               "entries.",
         numbers="Hi against WT: entries 43 against 49 (P 0.77), rewards 5.5 against 15.2 (P 0.004). Lo: 32 entries, 9.6 rewards. "
                 "19 WT, 5 Lo, 6 Hi.",
         changes="Added in v9: Rain's \"missing graph\" (BM-13 C), with a simpler title.",
         source="behavior menu page 15 c (code/v9/fig_behavior9.py)"),
    dict(now="Figure 5L", title="CNO and the visible goal", ids={"v7": ["22"], "v8": ["22"], "v9": ["410"], "v10": ["410"]},
         shows="The change in goal-zone time with CNO (CNO minus baseline, % of the session) against % KO, goal visible; WT at 0%; "
               "least-squares line with its 95% band; diamonds IED+.",
         numbers="r +0.15, P 0.51, n 22 (11 WT, 5 Lo, 6 Hi). No group × drug effect with the cue (P ≥ 0.62).",
         changes="v7, v8: a screenshot of the behavior menu (BM-22 a, right), lettered K. v9: redrawn and titled \"Goal visible\" "
                 "(Rain: \"Show this is visible\"), now L. v10: unchanged.",
         source="behavior menu page 24 a"),
    dict(now="Figure 5M", title="CNO and the hidden goal", ids={"v7": ["24"], "v8": ["24"], "v9": ["411"], "v10": ["411"]},
         shows="As L, goal hidden.",
         numbers="r +0.56, P 0.007, n 22. Hidden-goal time WT 2.62 → 2.03%, all KO 2.22 → 3.03% (Hi 2.39 → 3.67%); group × "
                 "drug P 0.022.",
         changes="v7, v8: a screenshot (BM-22 b, right), lettered L. v9: redrawn and titled \"Goal hidden\", now M. v10: unchanged.",
         source="behavior menu page 24 b"),
    dict(now="Figure 6A–B", title="DS sink and fast power for a standard sink", ids={v: ["289"] for v in VERS}, slot_h=1.3,
         big=os.path.join(OUT, "DS_ab10.png"), big_h=2.8,
         shows="A: the DS's CSD sink (control average = 1); B: its fast power (240–420 Hz) for a standard sink. Left: by IED "
               "status; middle: by knockout level (m7, 24% KO without IEDs, in Hi KO, a diamond); right: against % KO. Violins: every "
               "DS, each mouse weighted equally; dots: each mouse; bars: group medians.",
         numbers="Every P value, per animal and at the spike level: Part 1, B (page 3). On the poster (per animal): A, "
                 "IED− below control P 0.03; B, IED+ above control P 0.002 and above IED− P 0.014; no Lo/Hi KO contrast "
                 "below 0.05. ρ with % KO: A PTEN +0.27 (P 0.49), all −0.13 (P 0.60); B PTEN +0.63 (P 0.08), all +0.54 (P 0.03).",
         changes="v7, v8: one dot per mouse, per-animal brackets. v9: violins of every DS added (the meeting); brackets from the "
                 "spike-level mixed model. v10: brackets per animal again (\"focus on the stats per animal\"); dots never overlap; "
                 "the spike-level results moved to this readout (Part 1, B).",
         legend="The v9 legend still says the brackets come from the mixed model: in v10 they are per animal.",
         source="Jeremy menu (tight layers) battery; code/v10/fig_ds10.py"),
    dict(now="Figure 6F", title="Added fast power by frequency, four layers", ids={v: ["298"] for v in VERS}, slot_h=1.3,
         shows="The power added at the DS (dB over before) from 100 to 500 Hz in each layer, by group.",
         numbers="As the menu; unchanged.",
         changes="v10: \"Upper/Lower\" → \"Supra/Infra\" (Rain), nothing else.", source="Jeremy menu p.5 a"),
    dict(now="Figure 6G", title="LFP fast gain at the DS, four layers", ids={v: ["300"] for v in VERS}, slot_h=1.3,
         shows="LFP fast gain (250–500 Hz, dB over the moment before) of the DS in each layer, one dot per mouse.",
         numbers="Per animal, control / IED− / IED+: Supra MML P 0.001 (Ctl–IED−), 0.002 (Ctl–IED+), 5e-04 (IED−–IED+); "
                 "Supra OML 0.026, 0.001, 6e-04; Infra MML 2e-05, 4e-05, <1e-05; Infra OML 0.003, 6e-04, 4e-04.",
         changes="v10: \"Upper/Lower\" → \"Supra/Infra\", nothing else.", source="Jeremy menu Q4 d (code/v10/fig_ds.py)"),
    dict(now="Figure 6H–I", title="BT and IED-class rates, DS per minute, calling the IED+ mice", ids={v: ["302"] for v in VERS},
         slot_h=1.3, big=os.path.join(OUT, "DS_rates.png"), big_h=2.2,
         shows="H: borderline transients and IED-class events per minute in every mouse (stacked bars), and, since v10, dentate "
               "spikes per minute on the right-hand axis. I: ROC for calling the IED+ mice among the 9 PTEN mice.",
         numbers="BT + IED-class per min: m13 3.65, m28 2.06, m3 0.88, m5 1.18, m34 1.06; highest control 0.08. DS per minute: "
                 "2.3 to 14.0 in every mouse (controls 2.3–14.0, IED− 5.3–12.1, IED+ 4.6–13.7). AUC: % KO 0.90, DS fast "
                 "power 1.00, held-out models 0.90.",
         changes="v10: DS per minute added on its own axis (Jeremy: show activity in every animal). Two other ways are offered in "
                 "Part 1, A.", source="Jeremy menu follow-up counts (code/v10/fig_ds.py)"),
    dict(now="Figure 6J", title="IED+ DS, BTs and IEDs against control DS", ids={v: ["305"] for v in VERS}, slot_h=1.4,
         shows="Fast power, supra MML sink and infra MML sink of control DS and of the IED+ mice's DS, BTs and IED-class events.",
         numbers="As the menu (stars as printed there); IED+ DS against control DS fast power P 1.9e-05.",
         changes="v10: the two MML current panels on one y scale (Jeremy), and \"Upper/Lower\" → \"Supra/Infra\".",
         source="Jeremy menu p.8b b (code/v10/fig_dsx.py)"),
    dict(now="Figure 6K", title="The continuum by layer", ids={v: ["307"] for v in VERS}, slot_h=1.4,
         shows="CSD fast gain (250–500 Hz) of control DS and of the IED+ mice's DS, BTs and IED-class events in each layer.",
         numbers="Control DS against IED+ DS: supra MML P 0.43, supra OML 0.27, infra MML 0.02, infra OML 0.12; control against "
                 "IED-class: 8e-04, 0.02, 7e-05, 0.005.",
         changes="v10: \"Upper/Lower\" → \"Supra/Infra\", nothing else.", source="Jeremy menu Q7 d (code/v10/fig_ds.py)"),
    dict(now="Figure 6L", title="DS fast power after CNO", ids={"v9": ["413"], "v10": ["413"]}, big=os.path.join(OUT, "DS_cno10.png"),
         big_h=2.4,
         shows="Root Canal fast power (240–420 Hz) of every DS at baseline and after CNO by group: violins (each mouse weighted "
               "equally) and each mouse's median, joined baseline to CNO.",
         numbers="Per animal, IED+ against control: baseline P %s, after CNO P %s, the change P %s. Spike level (mixed model, "
                 "each mouse its own level): baseline P %s, after CNO P %s." % (
                     pfmt(CN["per animal"]["base IED+ vs CTL"]), pfmt(CN["per animal"]["cno IED+ vs CTL"]),
                     pfmt(CN["per animal"]["change IED+ vs CTL"]), pfmt(CN["spike level"]["base"]["0-2"]["p"]),
                     pfmt(CN["spike level"]["cno"]["0-2"]["p"])),
         changes="Added in v9 (the user: \"One panel in Fig 4\"), paired dots. v10: violins (Jeremy), drawn larger.",
         legend="CNO does not change the DS's fast power: more evidence that this fast power, like the IEDs, is not what CNO "
                "improves behavior through.",
         source="PTEN CNO supplement (11-29), question B (code/v10/fig_ds10.py)"),
]


# ------------------------------------------------------------------------------------------------ part 1 pages
def cover(pdf):
    fig = page("PTEN poster v10 · figure readout", "Every graph added or changed since v7, for the legends",
               "Part 1 offers the choices for v11. Part 2 gives each graph's history v7 → v8 → v9 → v10, what it "
               "shows, its numbers and what the legend should say.")
    y = 1.85
    y = section(fig, 0.6, y, 7.3, "How to read Part 2",
                "Each page is one graph. The four columns are the four versions, always in the same slots: v7 and v8 (Rain, "
                "11-29), v9 (11-29), v10 (11-30). Above each picture, a small schematic of the whole poster shows where the graph sat "
                "(magenta). A picture under a grey veil marked \"unchanged\" is the same as in the version before it; an empty, "
                "dashed slot means the graph was not on the poster. The panel letter and figure number are read from each deck.")
    y = section(fig, 0.6, y, 7.3, "Figure numbers moved in v9",
                "v7, v8: Methods 1, Biomarkers 2, Behavior 3, IEDs & DS 4, Theta/CNO 5 (no Introduction figure). "
                "v9, v10: Introduction 1, Methods 2, Biomarkers 3, Theta/CNO 4, Behavior 5, IEDs & DS 6 (reading order).")
    contents = ["Part 1 · choices for v11", "  A  Figure 6H: three ways to show DS per minute",
                "  B  Spike level or mouse level: the branching, every P value", "  C  Figure 6L: paired dots or violins",
                "Part 2 · history, one graph per page"] + ["  %s  %s" % (g["now"], g["title"]) for g in GRAPHS] + \
               ["Last page · moved but not changed; the comments and notes on v9 and what v10 did; legend points"]
    y = section(fig, 0.6, y, 7.3, "Contents", "\n".join(contents))
    footer(fig)
    pdf.savefig(fig)
    plt.close(fig)


def option_h(pdf):
    fig = page("Part 1 · choice A · Figure 6H", "Dentate spikes per minute next to the BT and IED-class rates",
               "Jeremy: show DS per minute so it is clear every animal has activity. DS (2–14 per min) dwarf BT and IED-class "
               "events (0–4 per min), so they cannot share one axis.")
    y = 1.7
    for k, (path, head, body) in enumerate((
            (os.path.join(OUT, "DS_rates.png"), "1 · on the poster in v10: the same graph, DS on their own axis",
             "Blue dots on the right-hand axis. Compact; the reader must notice the second axis."),
            (os.path.join(OUT, "H_var_separate.png"), "2 · a DS-per-minute panel above",
             "Two aligned panels, one per measure. Clearest; costs about 1.3 in of poster height."),
            (os.path.join(OUT, "H_var_per100.png"), "3 · normalized: BT and IED-class events per 100 DS",
             "The IED+ mice's share of abnormal events (9–32 per 100 DS against ≤ 1.6 in every other mouse) independent of "
             "how many DS a mouse makes; DS per minute written under each bar."))):
        y = wrap(fig, 0.6, y, 7.3, head, 10.2, bold=True)
        y = wrap(fig, 0.6, y, 7.3, body, 9.2, color=SOFT) + 0.05
        im = Image.open(path)
        h = min(7.3 * im.size[1] / im.size[0], 2.35)
        w = h * im.size[0] / im.size[1]
        a = ax_in(fig, 0.6, y, w, h)
        a.imshow(np.asarray(im.convert("RGB")))
        a.axis("off")
        y += h + 0.28
    footer(fig)
    pdf.savefig(fig)
    plt.close(fig)


def branch_box(ax, x, y, w, h, text, fc, ec, size=8.8, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=1.0))
    lines = []
    for para in text.split("\n"):
        lines += textwrap.wrap(para, int(w * 72 / (size * 0.5))) or [""]
    ax.text(x + 0.1, y + 0.1, "\n".join(lines), fontsize=size, va="top", ha="left", fontweight="bold" if bold else "normal",
            linespacing=1.25)


def option_stats(pdf):
    fig = page("Part 1 · choice B · Figure 6 A, B and L", "Spike level or mouse level: what is one observation?",
               "Rain: \"add a branching ... showing ... the stats at a spike level vs mouse level\". v10's poster uses the mouse "
               "level; this page has every number for both, and what pooling the spikes would do.")
    ax = ax_in(fig, 0.6, 1.65, 7.3, 3.9)
    ax.set_xlim(0, 7.3)
    ax.set_ylim(3.9, 0)
    ax.axis("off")
    branch_box(ax, 2.15, 0.05, 3.0, 0.62, "The question: does the group (IED status, knockout level) change the DS?", "#F3F5F2",
               "#8E99A6", bold=True)
    tops = [(0.05, "#F7E3EE", MAG, "Mouse level (per animal)\nOne number per mouse (its median, or the menu's fit). Tests: the "
                                  "menus' generous set (smallest P of Mann-Whitney, Welch, Student), n = mice (7, 4, 5)."
                                  "\nON THE POSTER IN v10 (and v7, v8)"),
            (2.5, "#E8EEF6", S.PT_DS, "Spike level, mice kept apart\nEvery DS (about 4,500), a mixed model with each mouse its own "
                                      "level (random intercept); t tests on 13 df, so the mice still set the evidence."
                                      "\nON THE POSTER IN v9"),
            (4.95, "#F4F4F4", "#9AA3AE", "Spike level, pooled (not valid)\nEvery DS as if independent (Mann-Whitney on all spikes). "
                                         "Spikes of one mouse are not independent: P 1e-6 to 1e-135 for every contrast, even "
                                         "where the mice disagree.\nNEVER USED")]
    for x, fc, ec, txt in tops:
        ax.annotate("", xy=(x + 1.15, 1.05), xytext=(3.65, 0.68), arrowprops=dict(arrowstyle="-|>", color=ec, lw=1.2))
        branch_box(ax, x, 1.05, 2.3, 1.55, txt, fc, ec, size=8.3)
    res = [(0.05, MAG, "A: IED− below control (P 0.03)\nB: IED+ above control (P 0.002) and IED− (P 0.014)\nL: IED+ "
                       "above control at baseline (8e-05) and after CNO (0.004)"),
           (2.5, S.PT_DS, "A: IED+ above IED− (P 0.035) only\nB: IED+ above control (P 0.012) and IED− (P 0.001)\nL: IED+ "
                          "above control at baseline (7e-05) and after CNO (0.005)"),
           (4.95, "#9AA3AE", "Every group differs from every other\n(sink IED− vs control 3e-135, fast power IED+ vs control "
                             "3e-70; Hi KO vs control 1e-44)")]
    for x, ec, txt in res:
        ax.annotate("", xy=(x + 1.15, 2.85), xytext=(x + 1.15, 2.62), arrowprops=dict(arrowstyle="-|>", color=ec, lw=1.2))
        branch_box(ax, x, 2.85, 2.3, 1.0, txt, "white", ec, size=8.0)
    # the full table
    y = 5.75
    rows = [("Contrast", "Per animal", "Spike level (mixed)")]
    for col, nm in (("ls", "A sink"), ("fp", "B fast power")):
        for grp, key, cname in (("IED status", "0-1", "IED− vs control"), ("IED status", "0-2", "IED+ vs control"),
                                ("IED status", "1-2", "IED+ vs IED−"), ("KO level", "0-1", "Lo KO vs control"),
                                ("KO level", "0-2", "Hi KO vs control"), ("KO level", "1-2", "Hi vs Lo KO")):
            rows.append(("%s · %s" % (nm, cname), pfmt(AB[col]["per animal"][grp][key]["p"]),
                         pfmt(AB[col]["spike level"][grp][key]["p"])))
    rows += [("L baseline · IED+ vs control", pfmt(CN["per animal"]["base IED+ vs CTL"]), pfmt(CN["spike level"]["base"]["0-2"]["p"])),
             ("L after CNO · IED+ vs control", pfmt(CN["per animal"]["cno IED+ vs CTL"]), pfmt(CN["spike level"]["cno"]["0-2"]["p"])),
             ("L the change · IED+ vs control", pfmt(CN["per animal"]["change IED+ vs CTL"]),
              pfmt(CN["spike level change (CNO supplement mixed model)"]["vs_control"]["cno:g_pos"]["p"]))]
    for k, (a, b, c) in enumerate(rows):
        bold = k == 0
        col = INK
        fig.text(0.6 / 8.5, 1 - y / 11, a, fontsize=8.6, fontweight="bold" if bold else "normal", va="top", color=col)
        for xx, t in ((4.2, b), (5.7, c)):
            star = (not bold) and t not in ("n/a",) and float(t) < 0.05
            fig.text(xx / 8.5, 1 - y / 11, t, fontsize=8.6, va="top", fontweight="bold" if (bold or star) else "normal",
                     color=MAG if star and xx == 4.2 else S.PT_DS if star else INK)
        y += 0.165
    y = wrap(fig, 0.6, y + 0.1, 7.3, "Bold: P < 0.05. Knockout level: m7 (24% KO, no IEDs) in Hi KO; by IED status the groups are "
                                    "control 7, IED− 4, IED+ 5 mice; L: control 7, IED− 2, IED+ 4 mice (the CNO recordings). "
                                    "Either way the IED grouping holds and Hi/Lo with m7 in Hi does not.", 8.6, color=SOFT)
    footer(fig)
    pdf.savefig(fig)
    plt.close(fig)
    # the two A-B versions side by side
    fig = page("Part 1 · choice B, the pictures", "Figure 6 A–B with per-animal brackets (v10) or spike-level brackets (v9)")
    y = 1.4
    for path, head in ((os.path.join(OUT, "DS_ab10.png"), "v10: per-animal brackets, dots that never overlap"),
                       (os.path.join(HERE, "..", "v9", "out", "DS_ab9.png"), "v9: spike-level (mixed model) brackets")):
        y = wrap(fig, 0.6, y, 7.3, head, 10.2, bold=True) + 0.05
        im = Image.open(path)
        h = 7.3 * im.size[1] / im.size[0]
        a = ax_in(fig, 0.6, y, 7.3, h)
        a.imshow(np.asarray(im.convert("RGB")))
        a.axis("off")
        y += h + 0.35
    footer(fig)
    pdf.savefig(fig)
    plt.close(fig)


def option_l(pdf):
    fig = page("Part 1 · choice C · Figure 6L", "DS fast power after CNO: paired dots (v9) or violins (v10)",
               "Jeremy: \"Can we get violin plots for this as well?\" Both show the same per-animal numbers; the violins add every DS.")
    y = 1.6
    for path, head in ((os.path.join(HERE, "..", "v9", "out", "DS_cno.png"), "v9: each mouse, baseline to CNO"),
                       (os.path.join(OUT, "DS_cno10.png"), "v10: violins of every DS (each mouse weighted equally) with each mouse")):
        y = wrap(fig, 0.6, y, 7.3, head, 10.2, bold=True) + 0.05
        im = Image.open(path)
        h = 3.6
        w = h * im.size[0] / im.size[1]
        a = ax_in(fig, 0.6, y, w, h)
        a.imshow(np.asarray(im.convert("RGB")))
        a.axis("off")
        y += h + 0.35
    footer(fig)
    pdf.savefig(fig)
    plt.close(fig)


def last_page(pdf):
    fig = page("Last page", "Moved but not changed · the v9 comments and notes · legend points")
    y = 1.4
    y = section(fig, 0.6, y, 7.3, "Moved or resized only (no new picture)",
                "Figure 1A, the PTEN/mTOR pathway: Methods (v7) → Introduction (v8, Rain) → Figure 1A (v9). Figure 1C, the "
                "histology: Methods (v7) → Introduction (v8, Rain) → Figure 1C (v9). Figure 2B, the task, and 2C, the head-fixed "
                "mouse: placed by Rain in v8. Every Theta, Behavior and Figure 6 panel not in Part 2: moved with its section (Theta "
                "above Behavior since v9; thinner bands in v10). Biomarkers (Figure 3): unchanged pictures.")
    rows = [
        ("Jeremy, Figure 1B", "mossy fibers from the granule cells; pyramidal cells; CA3 → CA1 SR; ECIII → CA1 SLM; EC layer II",
         "All done in Figure 1B (LECII, MECII labels)."),
        ("Jeremy, Figure 4A", "better PTEN KO granule cells (enlarge soma, more dendrites, mostly lower blade); border round each "
                              "CSD; maybe a background", "KO cells redrawn in Figure 1B; borders added; no background (would "
                                                         "change every colour bar)."),
        ("Jeremy, Figure 6L", "violins; stats for violins and per animal", "Violins; both stats on Part 1, B."),
        ("Jeremy, Figure 5E", "what is the y axis, which phases, hidden or visible?", "Title: visible goal (cued), phase 8 only, "
                                                                                      "first 10 directed runs."),
        ("Jeremy, Figure 6A–B", "stats per animal and per violin, per animal first; keep IED−/IED+; dots distinct",
         "Per-animal brackets; spike level in Part 1, B; dots never overlap."),
        ("Jeremy, Figure 6H", "show DS per minute", "On its own axis; two other ways in Part 1, A."),
        ("Jeremy, Figure 6J", "same y scale for the two MML current graphs", "Both 0–4."),
        ("Shahriar, header", "thinner section headers and main header, as the KCNT1 poster", "Header 2.8 in, bands 0.78 in, "
                                                                                             "38 pt (KCNT1 Finalizing v5)."),
        ("Rain's notes", "IED−/IED+ story; legends hers; this readout; the branching; Upper/Lower → Supra/Infra",
         "Kept; legends untouched; this PDF; Part 1, B; renamed in Figure 6 F, G, J, K.")]
    y = wrap(fig, 0.6, y, 7.3, "The comments and notes on v9, and what v10 did (the comments are removed from the deck)", 10.2,
             bold=True) + 0.05
    for who, asked, did in rows:
        y0 = y
        wrap(fig, 0.6, y, 1.45, who, 8.6, bold=True)
        y1 = wrap(fig, 2.1, y, 2.9, asked, 8.6)
        y2 = wrap(fig, 5.15, y, 2.75, did, 8.6, color=MAG)
        y = max(y1, y2, y0 + 0.2) + 0.06
    y = section(fig, 0.6, y + 0.1, 7.3, "Legend points to update (the legends are unchanged since v9, as Rain asked)",
                "Figure 1: B now also shows CA1 and CA3 pyramidal cells, Schaffer collaterals (CA3 → CA1 SR), ECIII → CA1 SLM, "
                "and LECII / MECII. Figure 2: A is Jeremy's task diagram, C the head-fixed mouse. Figure 4A: borders only. Figure 5E: "
                "visible phase 8, first 10 directed runs. Figure 6: brackets are per animal (not the mixed model, as the v9 text says); "
                "H also shows DS per minute (right axis); F, G, J, K say Supra/Infra; J's two current panels share one scale; L shows "
                "violins of every DS.")
    footer(fig)
    pdf.savefig(fig)
    plt.close(fig)


def main():
    dst = os.path.join(POSTER, "PTEN_v10_figure_readout.pdf")
    with PdfPages(dst) as pdf:
        cover(pdf)
        option_h(pdf)
        option_stats(pdf)
        option_l(pdf)
        for g in GRAPHS:
            history_page(pdf, g)
        last_page(pdf)
    print("wrote", dst, PAGE[0], "pages")


if __name__ == "__main__":
    main()
