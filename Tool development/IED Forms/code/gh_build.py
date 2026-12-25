"""PTEN GREATEST HITS, VOLUME 1 (12-23): the lab's greatest-hits deck as a report on standard pages.

  python gh_build.py -> Menus, etc/IED_State_121826/PTEN_Greatest_Hits_Vol1.pdf  (+ greatest_hits/check/p*.png)

Each slide of 'ECD lab PTEN greatest hits album.pptx' becomes a letter-size multi-panel figure, built from vector crops
of the accepted pages (gh_clips.py), with new panel letters and a legend. Results, methods and the supplement come from
gh_text.py. Slide 3 is split over Figures 2 and 3 so its panels stay legible on one page each; slides 5 and 7 (marked
supplemental in the deck) are Supplementary Figures S1 and S2.
"""
import os
import sys

import fitz

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gh_clips as C  # noqa: E402
import gh_text as T  # noqa: E402

OUTD = os.environ.get("OUTD_OVERRIDE", os.path.join(C.MENUS, "IED_State_121826"))
OUT = os.path.join(OUTD, "PTEN_Greatest_Hits_Vol1.pdf")
CHECK = os.path.join(C.GH, "check")
PW, PH = 612.0, 792.0
ML, MR, MT, MB = 40.0, 40.0, 42.0, 44.0
GAP, LETTER_BAND = 10.0, 11.0
INK, ACCENT = (0.12, 0.16, 0.22), (0.70, 0.14, 0.35)
FOOT = "ECD lab PTEN greatest hits, Volume 1 \u00b7 %s \u00b7 exploratory, P values uncorrected" % T.DATE.lower()

CSS = """
* {font-family: sans-serif;}
body {font-size: 9.4pt; line-height: 1.38; color: #1f2937;}
h1 {font-size: 19pt; color: #111827; margin: 0 0 4pt 0;}
h2 {font-size: 12.5pt; color: #b2245a; margin: 14pt 0 5pt 0;}
h3 {font-size: 10pt; color: #111827; margin: 10pt 0 3pt 0;}
p {margin: 0 0 6pt 0; text-align: justify;}
li {margin: 0 0 4pt 0; text-align: justify;}
.sub {font-size: 11.5pt; color: #374151; margin: 0 0 3pt 0;}
.date {font-size: 9pt; color: #6b7280; margin: 0 0 14pt 0;}
"""
LEG_CSS = """
* {font-family: sans-serif;}
body {font-size: 7.9pt; line-height: 1.32; color: #1f2937;}
p {margin: 0; text-align: justify;}
"""


# ------------------------------------------------------------------------------------------------ text pages
def text_pages(html):
    """Flow HTML over as many letter pages as it needs; returns a fitz Document."""
    tmp = os.path.join(C.GH, "parts", "_text.pdf")
    story = fitz.Story(html=html, user_css=CSS)
    wr = fitz.DocumentWriter(tmp)
    more = 1
    while more:
        dev = wr.begin_page(fitz.Rect(0, 0, PW, PH))
        more, _ = story.place(fitz.Rect(ML + 14, MT + 6, PW - MR - 14, PH - MB - 6))
        story.draw(dev)
        wr.end_page()
    wr.close()
    d = fitz.open(tmp)
    out = fitz.open()
    out.insert_pdf(d)
    d.close()
    return out


# ------------------------------------------------------------------------------------------------ figure pages
def aspect(name):
    _, _, r = C.clip_of(name)
    return r.width / r.height


def cell_width(cell, H):
    """Width of a cell (a panel, or a vertical stack of panels) at row height H."""
    if isinstance(cell, list):
        n = len(cell)
        return max(H - GAP * 0.5 * (n - 1) - LETTER_BAND * sum(1 for _, l in cell if l and _ != cell[0][0]), 1) / \
            sum(1 / aspect(nm) for nm, _ in cell)
    return aspect(cell[0]) * H


def solve_row(row, W):
    cells, maxh = row["cells"], row.get("max_h", 1e9)
    lo, hi = 1.0, 2000.0
    for _ in range(60):
        mid = (lo + hi) / 2
        w = sum(cell_width(c, mid) for c in cells) + GAP * (len(cells) - 1)
        lo, hi = (mid, hi) if w < W else (lo, mid)
    return min(lo, maxh)


# stale words inside a crop (old report page references): covered and rewritten in place
REPLACE = {"roc": [("version 2: 325 against 1,677", "325 against 1,677")]}


def place(page, name, rect, letter):
    d, pno, clip = C.clip_of(name)
    if name in REPLACE:
        # rewrite on a one-page copy of the source: the old words are redacted (removed), the new ones written in
        tmp = fitz.open()
        tmp.insert_pdf(d, from_page=pno, to_page=pno)
        sp = tmp[0]
        todo = []
        for old, new in REPLACE[name]:
            for r in sp.search_for(old, clip=clip):
                sp.add_redact_annot(r)
                todo.append((r, new))
        sp.apply_redactions(images=0, graphics=0, text=0)
        for r, new in todo:
            sp.insert_text((r.x0, r.y1 - r.height * 0.22), new, fontname="helv", fontsize=r.height * 0.86,
                           color=(0.42, 0.45, 0.5))
        d, pno = tmp, 0
    page.show_pdf_page(rect, d, pno, clip=clip)
    if letter:
        page.insert_text((rect.x0 - 1, rect.y0 - 2.5), letter, fontname="hebo", fontsize=10.5, color=INK)


def figure(doc, label, title, rows, legend):
    page = doc.new_page(width=PW, height=PH)
    W = PW - ML - MR
    hdr = fitz.Rect(ML, MT, PW - MR, MT + 40)
    spare, _ = page.insert_htmlbox(hdr, '<p style="font-size:10.5pt;line-height:1.25;color:#111827">'
                                        '<b><span style="color:#b2245a">%s</span> | %s</b></p>' % (label, title),
                                   css=LEG_CSS, scale_low=1)
    y = hdr.y0 + (hdr.height - spare) + 10
    hs = [solve_row(r, W) for r in rows]
    need = sum(hs) + sum(LETTER_BAND for _ in rows) + GAP * (len(rows) - 1)
    room = PH - MB - y - 4
    s = min(1.0, room / need)
    for r, H in zip(rows, hs):
        H *= s
        x = ML
        y += LETTER_BAND
        for cell in r["cells"]:
            w = cell_width(cell, H)
            if isinstance(cell, list):
                yy = y
                for k, (nm, let) in enumerate(cell):
                    h = w / aspect(nm)
                    if k and let:
                        yy += LETTER_BAND
                    place(page, nm, fitz.Rect(x, yy, x + w, yy + h), let)
                    yy += h + GAP * 0.5
            else:
                nm, let = cell
                place(page, nm, fitz.Rect(x, y, x + w, y + H), let)
            x += w + GAP
        y += H + GAP
    # the legend: under the figure when it fits, else on the next page
    leg = '<body>%s</body>' % legend
    box = fitz.Rect(ML, y + 4, PW - MR, PH - MB - 2)
    spare = -1
    if box.height > 60:
        spare, _ = page.insert_htmlbox(box, leg, css=LEG_CSS, scale_low=1)
    if spare < 0:
        p2 = doc.new_page(width=PW, height=PH)
        spare, _ = p2.insert_htmlbox(fitz.Rect(ML, MT, PW - MR, PH - MB), leg, css=LEG_CSS, scale_low=0.8)
        if spare < 0:
            raise SystemExit("legend of %s does not fit a page" % label)
    return page


# ------------------------------------------------------------------------------------------------ the report
def build():
    doc = fitz.open()

    def add_text(html):
        t = text_pages(html)
        doc.insert_pdf(t)

    add_text('<h1>%s</h1><p class="sub">%s</p><p class="date">%s \u00b7 for the ECD lab</p>'
             '<div style="font-size:8.7pt;line-height:1.3">%s%s</div>' % (T.TITLE, T.SUBTITLE, T.DATE, T.SUMMARY, T.TERMS))
    add_text('<h1>Results</h1>' + T.R1)
    figure(doc, "Figure 1", "PTEN knockout reshapes the dentate spike, and together the four axes set every PTEN mouse "
           "apart from controls", [{"cells": [("fig1", None)]}], T.L1)
    add_text(T.R2 + T.R2_MUA_NOTE)
    figure(doc, "Figure 2", "At the same entorhinal current, IED+ dentate gyri produce more fast oscillatory output",
           [{"cells": [[("io_heat", "a"), ("io_call", None)], [("spec", "b"), ("band", "c")]]},
            {"cells": [("circ_up", "d"), ("circ_lo", "e")]},
            {"cells": [("circ_e", "f"), ("j_b", "g")]}], T.L2)
    add_text(T.R3)
    figure(doc, "Figure 3", "Within IED+ mice, IEDs and BTs come on bigger currents and arrive at a dentate that is "
           "already active",
           [{"cells": [("quad", "a"), ("units_tc", "b")]}, {"cells": [("mua_tc", "c")]}], T.L3)
    add_text(T.R4)
    figure(doc, "Figure 4", "The biggest DS2 sinks carry activity into CA1",
           [{"cells": [("ca1_heat", "a")]}, {"cells": [("ca1_typ", "b"), ("ca1_who", "c")]},
            {"cells": [("ca1_band", "d"), ("ca1_ex", "e")]}, {"cells": [("ca1_hyp", "f"), ("ca1_forest", "g")]}], T.L4)
    add_text(T.R5)
    figure(doc, "Figure 5", "Predicting IEDs from the current and the state of the dentate",
           [{"cells": [("roc", "a")], "max_h": 215}, {"cells": [("auc_tab", "b")], "max_h": 180},
            {"cells": [("mua_auc", "c")], "max_h": 175}], T.L5)
    add_text(T.METHODS)
    add_text('<h1>Supplementary information</h1>' + T.RS)
    figure(doc, "Supplementary Figure S1", "Weak-current IEDs are not a different kind of event",
           [{"cells": [("ied_quad", "a")], "max_h": 210}, {"cells": [("small_csd", "b"), ("small_fast", "c")]}],
           T.LS1)
    figure(doc, "Supplementary Figure S2", "Fast oscillations go with dentate firing before every event, and come "
           "apart inside IEDs + BTs",
           [{"cells": [("r_win", "a")]}, {"cells": [("r_drop", "b")]}, {"cells": [("decoup", "c")], "max_h": 215}],
           T.LS2)
    add_text(T.SMETHODS)
    n = doc.page_count
    for i, pg in enumerate(doc):
        if i:
            pg.insert_text((ML, PH - 22), FOOT, fontname="helv", fontsize=6.5, color=(0.6, 0.62, 0.66))
            pg.insert_text((PW - MR - 8, PH - 22), str(i + 1), fontname="helv", fontsize=7, color=(0.6, 0.62, 0.66))
    doc.set_metadata({"title": T.TITLE, "subject": T.SUBTITLE, "creator": "gh_build.py"})
    doc.save(OUT, garbage=3, deflate=True)
    os.makedirs(CHECK, exist_ok=True)
    for f in os.listdir(CHECK):
        os.remove(os.path.join(CHECK, f))
    for i, pg in enumerate(doc):
        pg.get_pixmap(dpi=100).save(os.path.join(CHECK, "p%02d.png" % (i + 1)))
    print("written", OUT, n, "pages")


if __name__ == "__main__":
    build()
