"""KCNT1 poster, Finalizing v1 (2026-11-29) = v11's build, with the JeremyDraft comments answered:
  - the dentate gyrus figure redrawn after the lab's older drawing (fig_dg.py): the hippocampus as it is at the probe, the
    probe going in and its 64 contacts, both blades' layers along the probe with the lab's cells, and the circuit
  - the old "Where discharges start" card (IED from the hilus, two-step discharge, urethane IED rates) replaced by the three
    dentate spike stories of the Tight-border story menu (fig_stories.py), one full-width row each
  - all the prose back (the JeremyDraft placeholders gone) and refined; every box's text is in TEXT below, in one place
  - the opto card's gold "2024 example" tag, which the user deleted on the JeremyDraft, left out
Everything else as v11: v4's deck as the template, every figure trimmed to its ink and placed at print size (300 px per inch),
every text box as tall as PowerPoint measures its text (tools/measure_text.ps1; tools/build_converged.ps1 loops until the
heights settle), one spacing grid, hairline dividers.
usage: python build_fv1.py V4.pptx ASSETS_DIR OUT.pptx [MEASURE.json]"""
import copy, json, os, re, shutil, sys, zipfile
import numpy as np
from lxml import etree
from PIL import Image

SRC, PNG, OUT = sys.argv[1:4]
MEAS = {}
if len(sys.argv) > 4 and os.path.exists(sys.argv[4]):
    for r_ in json.load(open(sys.argv[4], encoding="utf-8-sig")):
        MEAS[int(r_["id"])] = r_
W = OUT + ".unpacked"
shutil.rmtree(W, ignore_errors=True)
with zipfile.ZipFile(SRC) as z:
    z.extractall(W)
EMU = 914400
NS = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main", "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships", "pr": "http://schemas.openxmlformats.org/package/2006/relationships"}
A, Pn, R = NS["a"], NS["p"], NS["r"]
sp, rp = os.path.join(W, "ppt/slides/slide1.xml"), os.path.join(W, "ppt/slides/_rels/slide1.xml.rels")
t, rels = etree.parse(sp), etree.parse(rp)
TREE = t.find(".//p:cSld/p:spTree", NS)
el = lambda i: t.xpath("//p:cNvPr[@id='%d']/ancestor::*[self::p:sp or self::p:pic][1]" % i, namespaces=NS)[0]   # noqa: E731
E = lambda v: str(int(round(v * EMU)))   # noqa: E731
NEXT_ID = [max(int(c.get("id")) for c in t.iter("{%s}cNvPr" % Pn)) + 1]
GREEN, GOLD, DARK, INK = "154734", "FFD416", "0B2A1F", "1E1E1E"
BODY, HEAD = "Aptos", "Aptos Display"
DPI = 300.0

# ------------------------------------------------------------------ the spacing grid (inches)
TOP, BOTTOM = None, 35.5          # cards start under the header, end at the poster's bottom margin
BAND, BAND_S, BAND_C = 1.1, 0.7, 0.85
PAD_TOP, PAD_BOTTOM = 0.24, 0.26  # heading band to first item; last item to the card's bottom
G_HEAD = 0.14                     # panel heading to its figure
G_CAP = 0.1                       # figure to caption
G_SECTION = 0.36                  # caption to the next panel heading, inside a card
G_CARD = 0.38                     # card to card
G_TEXT = 0.2                      # a block of text to the figure under it
L1, R1 = 0.9, 14.7                # the three columns' content edges
L2, R2 = 15.9, 30.9
L3, R3 = 32.1, 47.1

# ================================================================== TEXT: every prose box on the poster, in one place
# a paragraph is a list of runs (text, flags): b bold, i italic, _ subscript, ^ superscript. NB " " is a no-break space.
NB = " "
TEXT = {
    12: [[("KCNT1", "i"), (" gain-of-function variants in the sodium-activated K", ""), ("Na", "_"),
          ("1.1 (Slack) channel cause severe developmental and epileptic encephalopathies that rarely respond to drugs [1, 2].", "")],
         [("Mice homozygous for a patient variant (", ""), ("Kcnt1", "i"), (" Y777H) have frequent seizures and interictal discharges "
          "(IEDs) [3]. The extra K", ""), ("+", "^"), (" current quiets interneurons: SST-type cells fire less, PV-type cells more in "
          "Het and less in Hom (left) [3, 4].", "")],
         [("How this plays out in the hippocampus is unknown. We recorded the dentate gyrus, where hilar SST interneurons gate "
           "entorhinal input (right) [6].", "")]],
    14: [[("SST", "b"), (" and ", ""), ("PV", "b"), ("-type interneurons under KCNT1 gain of function, each against its own WT (gray), "
          "mean ± SEM, as published. Het: SST and PV interneurons (Shore et al., eLife 2024, Fig. 4C, CC BY 4.0). Hom: non-fast-spiking "
          "and fast-spiking cells (Shore et al., Cell Rep 2020, Fig. 4). Redrawn; traces at each row's scale.", "")]],
    16: [[("The hippocampus where the probe went down (AP" + NB + "−1.9" + NB + "mm), and the layers its 64 contacts span, magnified. Hilar "
           "SST (HIPP) axons inhibit the outer molecular layer, where lateral entorhinal input lands [6].", "")]],
    18: [[("Hypothesis. ", "b"), ("KCNT1 gain of function weakens hilar SST interneurons, the gate on entorhinal input. With the gate "
          "failing, entorhinal drive spreads unchecked, seizures start in the hilus, and learning suffers.", "")]],
    24: [[("Recording. ", "b"), ("Awake, head-fixed ", ""), ("Kcnt1", "i"), (" Y777H WT, Het and Hom mice on a treadmill. A 64-contact "
          "silicon probe spans CA1 and both dentate blades (right: a control recording, with the lab's cells beside its layers); for "
          "optogenetics, an optical fiber sits beside it. Current source density (CSD) shows where current enters cells (sinks, blue) "
          "and leaves them (sources, red).", "")]],
    26: [[("Reading the CSD (", "b"), ("Kcnt1", "bi"), (" m1609, Het). ", "b"), ("A dentate spike (DS) and an IED from one recording, "
          "on one depth axis: the CSD with the voltage over it (one CSD and one voltage scale for both), and spectrograms of six "
          "contacts, each with its own voltage over it. The DS puts brief sinks in both blades with a source between them [5]. The "
          "IED, chosen from all 688 in the recording for prominence, narrowness and power, is sharp (12" + NB + "ms at half height), "
          "more than twice as large, fills both blades and the hilus at once, and carries a burst of power between 100 and "
          "600" + NB + "Hz.", "")]],
    28: [[("Optogenetics. ", "b"), ("SST-Cre × ", ""), ("Kcnt1", "i"), (" Y777H mice received Cre-dependent ChR2 (AAV-PHP.eB "
          "CAG-DIO-ChR2); the fiber delivered light at 5, 7, 10 and 12" + NB + "Hz. Left: SST (green) and NeuN (red) in the "
          "dentate, 20×; arrows, two SST cells.", "")]],
    30: [[("Active place avoidance. ", "b"), ("Mice learn to avoid a shock zone fixed in the room while the floor turns: eight "
          "10-min sessions a day for 2 days; 56 mice, young (7–16 weeks) and old (19–46 weeks).", "")]],
    62: [[("A  Old Hom mice fail to improve overnight in active place avoidance", "b")]],
    64: [[("All 56 mice. Old Hom improved less than old WT from day 1 to day 2 (Yuen's trimmed-mean test P = 0.002; Poisson GEE "
           "rate ratio 2.10, 95% CI 1.05–4.19, P = 0.036); young Hom and Het did not differ from WT. Shocks counted per floor turn "
           "(floor speed varied between cohorts); 4 sessions with shock faults excluded. Exploratory; P" + NB + "values "
           "uncorrected.", "")]],
    # ---------------------------------------------------------- the dentate spike stories (B, C, D)
    33: [[("DENTATE SPIKES BY GENE DOSE (PRELIMINARY)", "b")]],
    34: [[("B  More dentate spike sinks reach the outer molecular layer with gene dose", "b")]],
    36: [[("Every dentate spike (DS) in one baseline recording from each of 9 mice (2 WT, 4 Het, 3 Hom; over 4,500 DS). Depth runs from "
           "each blade's granule layer (0) to the DS's main sink (1, about 130" + NB + "µm). ", ""), ("b: ", "b"),
          ("the share of DS still a sink at depth 1.4, in the outer layer; ", ""), ("c, d: ", "b"), ("where each DS's sink ends. "
           "Dots, mice; circles and bars, genotype mean and comparison interval from a mixed model of every DS with the mouse as a "
           "random effect: bars that do not overlap differ at P" + NB + "<" + NB + "0.05. P" + NB + "values uncorrected.", "")]],
    37: [[("C  The fast activity that follows each dentate spike is lost in Hom mice", "b")]],
    39: [[("Power of the CSD 50–150" + NB + "ms after each DS against 150–50" + NB + "ms before it. ", ""), ("a: ", "b"),
          ("each mouse against itself, then the genotype's median. ", ""), ("b, c: ", "b"), ("every DS, all contacts; MUA, "
           "multi-unit activity (300–3000" + NB + "Hz). Every band from 15 to 250" + NB + "Hz falls with gene dose; 1–12" + NB +
           "Hz do not.", "")]],
    40: [[("D  Dentate spikes get briefer with gene dose, with no change in size or fast power", "b")]],
    42: [[("Three measures of every DS: half-width, amplitude (10–150" + NB + "Hz) and fast power (240–420" + NB + "Hz, against the "
           "same contact 150" + NB + "ms earlier). ", ""), ("a: ", "b"), ("modeled on the log; the circle is the geometric mean. "
           "Half-width is also one of the three measures that tell DS from IEDs, so this result and that sorting are not "
           "independent.", "")]],
    # ---------------------------------------------------------- seizure, optogenetics
    46: [[("E  The seizure starts in the hilus, then recruits both blades and CA1, as a hilar interneuron falls silent", "b")]],
    48: [[("Spontaneous seizure in awake Hom mouse 459 (one of the six old Hom in A), on one clock; the 3" + NB + "s before onset have "
           "their own, narrower clock. ", ""), ("Top: ", "b"), ("each stage on the atlas section the probe went down (Allen CCF, AP "
           "−1.9" + NB + "mm), and the CSD (sinks blue, sources red) with the LFP over it; the cells mark CA1, both blades (a PV basket "
           "cell at each granule layer) and the hilus (an SST cell, its axon in both outer molecular layers). ", ""),
          ("Middle: ", "b"), ("the hilar interneuron (CSC 41) fired at 58 spikes/s in the 3" + NB + "s before onset (4.7× its "
           "12.4" + NB + "Hz baseline) and in bursts to 2.3" + NB + "s, then stopped: no spikes from 2.6 to 3.7" + NB + "s, and "
           "0.4/s after the seizure. ", ""), ("Bottom: ", "b"), ("each zone's |CSD| over its own quiet baseline, which is how each "
           "stage is called; the bold stretches show where each zone takes over. In stage 1 the upper blade carries the largest "
           "currents (the strongest color; at rest its |CSD| is 2.5× the hilus's), but the hilus rises first and most: past 15× at "
           "0.2" + NB + "s against 0.5" + NB + "s, and 59× against 28× at 0.7" + NB + "s. One opportunistic seizure.", "")]],
    54: [[("F  Light drives an SST unit, and its bursts lock to the light, most at 5 Hz", "b")]],
    57: [[("One light-driven SST interneuron (left: it carries ChR2), one column per condition: the light (one blue tick per pulse), "
           "9" + NB + "s of raw LFP, its spectrogram and the unit's spikes, then the unit's spike autocorrelation, scaled to its peak "
           "(blue marks: one light period apart). Right: the unit's firing rate and rhythm strength (its autocorrelation's power at "
           "the light frequency), each marked with a small copy of its row; every run is shown (two runs at 5 and 10" + NB + "Hz). ",
           ""), ("Kcnt1", "i"), (" Y777H mouse with ChR2 in SST cells, H3 probe; redrawn from the numbers in our 2024 poster. Light "
           "order: rest, 10, rest, 10, 5, 7, 12, 5" + NB + "Hz.", "")]],
    # ---------------------------------------------------------- conclusions
    68: [[("1. Learning suffers with age. ", "b"), ("Old Hom mice fail to improve overnight; young Hom and Het learn like WT.", "")],
         [("2. Dentate spikes change with gene dose. ", "b"), ("Their sinks reach further into the outer molecular layer, the fast "
           "activity after them is lost in Hom mice, and they get briefer.", "")],
         [("3. Hilar inhibition gives way first. ", "b"), ("A hilar interneuron fired at nearly 5× its baseline in the 3" + NB + "s "
           "before onset, then fell silent as the seizure spread.", "")],
         [("4. SST interneurons follow light, best at 5" + NB + "Hz. ", "b"), ("Driven at 5–12" + NB + "Hz, their bursts entrain "
           "most at 5" + NB + "Hz.", "")],
         [("Next: ", "b"), ("confirm the dentate spike changes in more mice, and test SST and PV optogenetic rescue.", "")]],
}


# ================================================================== helpers (v11's, with rich() for the text)
def new_id():
    NEXT_ID[0] += 1
    return NEXT_ID[0]


def place(i, x=None, y=None, w=None, h=None):
    x_ = el(i).find(".//a:xfrm", NS)
    o, s = x_.find("a:off", NS), x_.find("a:ext", NS)
    for node, k, v in ((o, "x", x), (o, "y", y), (s, "cx", w), (s, "cy", h)):
        if v is not None:
            node.set(k, E(v))


def th(i, est):
    """a text box's real text height: PowerPoint's own measure of the last build, else an estimate."""
    r_ = MEAS.get(i)
    return float(r_["text_height"]) if r_ else est


def _drop_media(rid):
    rel = rels.xpath("//pr:Relationship[@Id='%s']" % rid, namespaces=NS)[0]
    users = [r for r in rels.xpath("//pr:Relationship", namespaces=NS) if r.get("Target") == rel.get("Target")]
    path = os.path.normpath(os.path.join(W, "ppt", "slides", rel.get("Target")))
    return rel, users, path


TRIM = os.path.join(W, "_trim")
os.makedirs(TRIM, exist_ok=True)


def trimmed(png, pad=5):
    """the figure cropped to its ink (anything not white), a few pixels of margin kept."""
    im = Image.open(png)
    rgba = im.convert("RGBA")
    flat = Image.alpha_composite(Image.new("RGBA", im.size, (255, 255, 255, 255)), rgba).convert("RGB")
    a = np.asarray(flat)
    ys, xs = np.nonzero((a < 247).any(2))
    box = (max(int(xs.min()) - pad, 0), max(int(ys.min()) - pad, 0), min(int(xs.max()) + pad + 1, im.width), min(int(ys.max()) + pad + 1, im.height))
    out = os.path.join(TRIM, os.path.basename(png))
    im.crop(box).save(out, dpi=(DPI, DPI))
    return out


def picture(i, png, x, y, trim=True):
    """place a figure at its own print size (300 px per inch); returns its (width, height) in inches."""
    src = trimmed(png) if trim else png
    pic = el(i)
    blip = pic.find(".//a:blip", NS)
    rel, users, old = _drop_media(blip.get("{%s}embed" % R))
    name = "image_fv1_" + os.path.basename(png)
    shutil.copy2(src, os.path.join(W, "ppt", "media", name))
    rel.set("Target", "../media/" + name)
    if len(users) == 1 and os.path.exists(old):
        os.remove(old)
    for s_ in pic.findall(".//a:srcRect", NS):
        s_.getparent().remove(s_)
    with Image.open(src) as im:
        w, h = im.width / DPI, im.height / DPI
    place(i, x, y, w, h)
    return w, h


def describe(i, text):
    """a picture's alt text (what a screen reader says)."""
    c = el(i).find(".//p:cNvPr", NS)
    c.set("descr", text)


def delete(i):
    e = el(i)
    blip = e.find(".//a:blip", NS)
    if blip is not None:
        rel, users, path = _drop_media(blip.get("{%s}embed" % R))
        rel.getparent().remove(rel)
        if len(users) == 1 and os.path.exists(path):
            os.remove(path)
    e.getparent().remove(e)


def rich(i, paras):
    """shape i's text replaced by `paras` (see TEXT): each run takes the shape's first run's formatting (size, colour,
    typeface) with its own flags on top, each paragraph the first paragraph's spacing."""
    body = el(i).find(".//p:txBody", NS)
    ps = body.findall("a:p", NS)
    ppr = ps[0].find("a:pPr", NS)
    rpr = ps[0].find("a:r/a:rPr", NS)
    end = ps[0].find("a:endParaRPr", NS)
    for p in ps:
        body.remove(p)
    for para in paras:
        p = etree.SubElement(body, "{%s}p" % A)
        if ppr is not None:
            p.append(copy.deepcopy(ppr))
        for text, fl in para:
            r = etree.SubElement(p, "{%s}r" % A)
            rp_ = copy.deepcopy(rpr)
            for k in ("b", "i", "baseline"):
                rp_.attrib.pop(k, None)
            if "b" in fl:
                rp_.set("b", "1")
            if "i" in fl:
                rp_.set("i", "1")
            if "_" in fl:
                rp_.set("baseline", "-25000")
            if "^" in fl:
                rp_.set("baseline", "30000")
            r.append(rp_)
            etree.SubElement(r, "{%s}t" % A).text = text
        if end is not None:
            p.append(copy.deepcopy(end))


def size(i, pt):
    for rp_ in el(i).iter("{%s}rPr" % A, "{%s}endParaRPr" % A):
        rp_.set("sz", str(int(round(pt * 100))))


def space_after(i, pt):
    for p in el(i).iter("{%s}pPr" % A):
        s_ = p.find("a:spcAft", NS)
        if s_ is None:
            s_ = etree.Element("{%s}spcAft" % A)
            p.insert(0, s_)
        for c in list(s_):
            s_.remove(c)
        etree.SubElement(s_, "{%s}spcPts" % A, val=str(int(pt * 100)))


def color(i, hexv):
    for rp_ in el(i).iter("{%s}rPr" % A):
        f = rp_.find("a:solidFill", NS)
        if f is not None:
            f.getparent().remove(f)
        sf = etree.Element("{%s}solidFill" % A)
        etree.SubElement(sf, "{%s}srgbClr" % A, val=hexv)
        rp_.insert(0, sf)


def _rpr(sz, hexv, bold=False, face=BODY, italic=False):
    return ('<a:rPr lang="en-US" sz="%d"%s%s dirty="0"><a:solidFill><a:srgbClr val="%s"/></a:solidFill>'
            '<a:latin typeface="%s"/><a:ea typeface="%s"/><a:cs typeface="%s"/></a:rPr>' %
            (int(sz * 100), ' b="1"' if bold else "", ' i="1"' if italic else "", hexv, face, BODY, BODY))


def add_shape(name, x, y, w, h, fill=None, geom="rect", radius=None, paras=None, anchor="ctr", algn="ctr", z_after=None, ins=0.0):
    """a new shape (a filled box, a text box, or both); paras = [[(text, size, colour, bold, italic[, face]), ...], ...]."""
    i = new_id()
    av = '<a:avLst><a:gd name="adj" fmla="val %d"/></a:avLst>' % radius if radius is not None else "<a:avLst/>"
    fill_x = '<a:solidFill><a:srgbClr val="%s"/></a:solidFill>' % fill if fill else "<a:noFill/>"
    body = ""
    for para in (paras or [[]]):
        runs = "".join("<a:r>%s<a:t>%s</a:t></a:r>" % (_rpr(q[1], q[2], q[3], q[5] if len(q) > 5 else BODY, q[4]),
                                                     (q[0].replace("&", "&amp;").replace("<", "&lt;"))) for q in para)
        body += '<a:p><a:pPr marL="0" indent="0" algn="%s"><a:buNone/></a:pPr>%s</a:p>' % (algn, runs)
    xml = ('<p:sp xmlns:p="%s" xmlns:a="%s" xmlns:r="%s"><p:nvSpPr><p:cNvPr id="%d" name="%s"/><p:cNvSpPr%s/><p:nvPr/></p:nvSpPr>'
           '<p:spPr><a:xfrm><a:off x="%s" y="%s"/><a:ext cx="%s" cy="%s"/></a:xfrm><a:prstGeom prst="%s">%s</a:prstGeom>%s<a:ln><a:noFill/></a:ln></p:spPr>'
           '<p:txBody><a:bodyPr wrap="square" lIns="%s" tIns="0" rIns="%s" bIns="0" rtlCol="0" anchor="%s"/><a:lstStyle/>%s</p:txBody></p:sp>'
           % (Pn, A, R, i, name, ' txBox="1"' if not fill else "", E(x), E(y), E(w), E(h), geom, av, fill_x, E(ins), E(ins), anchor, body))
    node = etree.fromstring(xml)
    if z_after is not None:
        el(z_after).addnext(node)
    else:
        TREE.append(node)
    return i


def add_picture(name, png, x, y, w, z_after=None):
    i = new_id()
    media = "image_fv1_" + os.path.basename(png)
    shutil.copy2(png, os.path.join(W, "ppt", "media", media))
    ids = [int(r.get("Id")[3:]) for r in rels.getroot() if r.get("Id", "").startswith("rId")]
    rid = "rId%d" % (max(ids) + 1)
    etree.SubElement(rels.getroot(), "{%s}Relationship" % NS["pr"], Id=rid,
                     Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image", Target="../media/" + media)
    with Image.open(png) as im:
        h = w * im.height / im.width
    xml = ('<p:pic xmlns:p="%s" xmlns:a="%s" xmlns:r="%s"><p:nvPicPr><p:cNvPr id="%d" name="%s" descr="%s"/><p:cNvPicPr><a:picLocks noChangeAspect="1"/>'
           '</p:cNvPicPr><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="%s"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
           '<p:spPr><a:xfrm><a:off x="%s" y="%s"/><a:ext cx="%s" cy="%s"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'
           % (Pn, A, R, i, name, name, rid, E(x), E(y), E(w), E(h)))
    node = etree.fromstring(xml)
    (el(z_after).addnext(node) if z_after is not None else TREE.append(node))
    return i, h


def subheading(i, x, y, w, sz):
    """the panel letter out of the text and into a UVM-gold badge centred on the heading's capitals; the heading in the
    poster's green. Returns the heading's height (measured)."""
    run = el(i).xpath(".//a:r", namespaces=NS)[0]
    tx = run.find("a:t", NS).text
    m = re.match(r"^([A-Z])\s+(.*)$", tx, re.S)
    letter, rest = m.group(1), m.group(2)
    run.find("a:t", NS).text = rest
    color(i, GREEN)
    size(i, sz)
    bs = 0.5 * sz / 26.0 + 0.02                                    # the badge: a little taller than the capitals
    cap_mid = 0.216 * sz / 26.0                                    # Aptos Bold: capitals' middle this far below the line's top
    add_shape("Panel %s badge" % letter, x, y + cap_mid - bs / 2, bs, bs, fill=GOLD, geom="roundRect", radius=22000,
              paras=[[(letter, sz * 0.9, GREEN, True, False)]], z_after=i)
    h = th(i, 0.43 * sz / 26.0)
    place(i, x + bs + 0.16, y, w - bs - 0.16, h + 0.02)
    return h


def break_after(i, marker):
    """a line break right after `marker` in shape i's text, so a two-line heading breaks where its sense does."""
    for r in el(i).xpath(".//a:r", namespaces=NS):
        t_ = r.find("a:t", NS)
        if t_.text and marker in t_.text:
            a, b = t_.text.split(marker, 1)
            t_.text = a + marker.rstrip()
            r2 = copy.deepcopy(r)
            r2.find("a:t", NS).text = b.lstrip()
            br = etree.Element("{%s}br" % A)
            rp2 = r.find("a:rPr", NS)
            if rp2 is not None:
                br.append(copy.deepcopy(rp2))
            r.addnext(br)
            br.addnext(r2)
            return
    raise KeyError(marker)


def card(ids, y, h):
    """a card (its box, heading band and heading) from y, h tall."""
    box, band, head = ids
    place(box, y=y, h=h)
    place(band, y=y)
    place(head, y=y)


DIV = "D5DBE2"                    # v10: hairline dividers between a card's figures (the user: "guide the eyes ... not noisy")


def divider(x0, y0, x1, y1, over, name="Divider", wpt=1.25):
    """a hairline from (x0, y0) to (x1, y1), horizontal or vertical, just above card box `over` (under everything else)."""
    t_ = wpt / 72.0
    if abs(y1 - y0) < 1e-9:
        return add_shape(name, x0, y0 - t_ / 2, x1 - x0, t_, fill=DIV, z_after=over)
    return add_shape(name, x0 - t_ / 2, y0, t_, y1 - y0, fill=DIV, z_after=over)


P = lambda n: os.path.join(PNG, n)   # noqa: E731
log = []

# every prose box gets its text first (sizes and measures come after)
for i_, paras_ in TEXT.items():
    rich(i_, paras_)
# fv1: names that say what each box now is (the template's were legacy: "C subheading" held D's heading), for the Selection Pane
NAMES = {15: "Dentate gyrus and probe", 16: "Dentate gyrus caption", 31: "Stories card", 32: "Stories heading band",
         33: "Stories heading", 34: "B subheading", 35: "B figure", 36: "B caption", 37: "C subheading", 38: "C figure",
         39: "C caption", 40: "D subheading", 41: "D figure", 42: "D caption", 46: "E subheading", 47: "E figure",
         48: "E caption", 54: "F subheading", 55: "F figure", 57: "F caption", 62: "A subheading", 63: "A figure", 64: "A caption"}
for i_, n_ in NAMES.items():
    el(i_).find(".//p:cNvPr", NS).set("name", n_)

# ================================================================== type: Aptos everywhere, Aptos Display for the big lines
HEADS = {6, 11, 21, 33, 45, 51, 61, 67, 71, 77}
for e_ in t.iter("{%s}latin" % A, "{%s}ea" % A, "{%s}cs" % A):
    if e_.get("typeface") == "Calibri":
        e_.set("typeface", BODY)
        for k in ("pitchFamily", "charset"):
            e_.attrib.pop(k, None)
for i in HEADS:
    for e_ in el(i).iter("{%s}latin" % A):
        e_.set("typeface", HEAD)
th_dir = os.path.join(W, "ppt", "theme")
for f in os.listdir(th_dir):
    p_ = os.path.join(th_dir, f)
    s_ = open(p_, encoding="utf8").read()
    s_ = re.sub(r'(<a:(?:major|minor)Font>\s*<a:latin typeface=")[^"]*(")', lambda m: m.group(1) + (HEAD if "major" in m.group(0) else BODY) + m.group(2), s_)
    open(p_, "w", encoding="utf8").write(s_)

# ================================================================== header (v11's)
HB = 3.32
place(2, 0, 0, 48.0, HB)
LH = 1.78                                          # the left logos' height, side by side
w3, w4 = LH * 3.5 / (3.5 * 2.33 / 5.0), LH * 3.35 / (3.35 * 2.55 / 5.2)
place(3, 0.6, (HB - LH) / 2, w3, LH)
place(4, 0.6 + w3 + 0.35, (HB - LH) / 2, w4, LH)
UW = 6.6
place(5, 48.0 - 0.6 - UW, (HB - UW * 1.54 / 7.9) / 2, UW, UW * 1.54 / 7.9)
size(6, 66); size(7, 26); size(8, 16)
aff = el(8)
ps = aff.findall(".//a:p", NS)
spacer = copy.deepcopy(ps[0].findall("a:r", NS)[1]); spacer.find("a:t", NS).text = "      "
ps[0].append(spacer)
for r_ in ps[1].findall("a:r", NS):
    ps[0].append(r_)
e1 = ps[0].find("a:endParaRPr", NS)
if e1 is not None:
    ps[0].remove(e1); ps[0].append(e1)
ps[1].getparent().remove(ps[1])
if len(ps) > 2:
    sp2 = copy.deepcopy(spacer)
    ps[0].insert(len(ps[0]) - (1 if ps[0].find("a:endParaRPr", NS) is not None else 0), sp2)
    for r_ in ps[2].findall("a:r", NS):
        ps[0].insert(len(ps[0]) - (1 if ps[0].find("a:endParaRPr", NS) is not None else 0), r_)
    ps[2].getparent().remove(ps[2])
XL_T = 0.6 + w3 + 0.35 + w4 + 0.4
XR_T = 48.0 - 0.6 - UW - 0.4
h6, h7, h8 = th(6, 2.2), th(7, 0.45), th(8, 0.3)
block = h6 + 0.04 + h7 + 0.08 + h8
yh = (HB - block) / 2
place(6, XL_T, yh, XR_T - XL_T, h6)
place(7, XL_T, yh + h6 + 0.04, XR_T - XL_T, h7)
place(8, XL_T, yh + h6 + 0.04 + h7 + 0.08, XR_T - XL_T, h8)
log.append(("header: band / text block", (HB, block)))
TOP = HB + 0.42

# ================================================================== column 1: introduction
y = TOP + BAND + PAD_TOP
size(12, 20)
space_after(12, 5)
h12 = th(12, 2.0)
place(12, L1, y, R1 - L1, h12 + 0.02)
y += h12 + G_TEXT
YF = y
wf, hf = picture(13, P("I_fI.png"), L1, YF)
size(14, 15.5)
h14 = th(14, 1.0)
place(14, L1, YF + hf + G_CAP, wf, h14 + 0.02)
left_end = YF + hf + G_CAP + h14
# fv1: the dentate gyrus figure (fig_dg.py) where the circuit was
wc, hc = picture(15, P("I_dg.png"), R1 - 5.86, YF)
XC = R1 - wc
place(15, x=XC)
describe(15, "The dorsal hippocampus at the probe (Allen CCF, AP -1.9 mm) with the probe's 64 contacts through CA1 and both "
             "dentate blades, and the layers along the probe magnified: CA1 pyramidal cells, both blades' granule cells, PV "
             "basket cells, the hilar SST cell and its axon in the outer molecular layer, and the entorhinal inputs.")
size(16, 15.5)
h16 = th(16, 1.3)
place(16, XC, YF + hc + G_CAP, wc, h16 + 0.02)
size(18, 18)
h18 = th(18, 1.5)
HYP_PAD = 0.2
hyp_top = YF + hc + G_CAP + h16 + 0.3
hyp_h = h18 + 2 * HYP_PAD
right_end = hyp_top + hyp_h
end_ = max(left_end, right_end)
hyp_top = end_ - hyp_h
place(17, XC, hyp_top, wc, hyp_h)
place(18, XC + 0.22, hyp_top + HYP_PAD, wc - 0.44, h18 + 0.02)
INTRO_END = end_ + PAD_BOTTOM
card((9, 10, 11), TOP, INTRO_END - TOP)
divider((L1 + wf + XC) / 2, YF, (L1 + wf + XC) / 2, end_, 9, "Divider: f-I | dentate gyrus")
log += [("I_fI", (wf, hf)), ("I_dg", (wc, hc)), ("intro: f-I column ends", left_end), ("intro: dentate column ends", right_end),
        ("intro card ends", INTRO_END)]

# ================================================================== column 1: methods
TOPM = INTRO_END + G_CARD
y = TOPM + BAND + PAD_TOP
w1, h1 = picture(22, P("M_headfixed.png"), L1, y)
w2, h2 = picture(23, P("M_laminar.png"), R1 - 8.6, y)
place(23, x=R1 - w2)
row1_end = y + max(h1, h2)
size(24, 16.5)
h24 = th(24, 0.85)
size(26, 16)
size(28, 16)
size(30, 16)
we, he = picture(25, P("M_events.png"), L1, 0)
wh, hh = picture(27, P("M_histology.png"), L1, 0)
wa, ha = picture(29, P("M_arena.png"), L1, 0)
G_NEAR = 0.16
content = (row1_end - y) + G_NEAR + h24 + he + max(hh, ha)
free = (BOTTOM - PAD_BOTTOM) - (y + content)
gap = max(0.3, free / 2.0)
log.append(("methods: gap between blocks", gap))
yy = row1_end + G_NEAR
place(24, L1, yy, R1 - L1, h24 + 0.02)
yy += h24 + gap
place(25, L1, yy)
XT = L1 + we + 0.3
h26 = th(26, 3.4)
place(26, XT, yy + (he - h26) / 2, R1 - XT, h26 + 0.02)
yy += he + gap
place(27, L1, yy)
X28 = L1 + wh + 0.28
place(29, X28 + 3.72, yy)
X30 = X28 + 3.72 + wa + 0.28
h28, h30 = th(28, 1.6), th(30, 1.6)
place(28, X28, yy + 0.32, 3.72 - 0.28, h28 + 0.02)
place(30, X30, yy + 0.32, R1 - X30, h30 + 0.02)
METH_END = BOTTOM
card((19, 20, 21), TOPM, METH_END - TOPM)
y_r2 = row1_end + G_NEAR + h24 + gap
divider(L1, y_r2 - gap / 2, R1, y_r2 - gap / 2, 19, "Divider: recording | events")
divider(L1, yy - gap / 2, R1, yy - gap / 2, 19, "Divider: events | histology")
divider(X28 + 3.72 - 0.14, yy, X28 + 3.72 - 0.14, yy + max(hh, ha), 19, "Divider: histology | arena")
log += [("M_headfixed", (w1, h1)), ("M_laminar", (w2, h2)), ("M_events", (we, he)), ("methods last row ends", yy + max(hh, ha))]

# ================================================================== column 2: behavior
y = TOP + BAND + PAD_TOP
hA = subheading(62, L2, y, R2 - L2, 26)
y += hA + G_HEAD
wA, hA_ = picture(63, P("A_behavior.png"), L2, y)
y += hA_ + G_CAP
size(64, 15)
h64 = th(64, 0.75)
place(64, L2, y, R2 - L2, h64 + 0.02)
BEH_END = y + h64 + PAD_BOTTOM
card((59, 60, 61), TOP, BEH_END - TOP)

# ================================================================== column 2: the dentate spike stories (fv1; was "where discharges start")
TOPD = BEH_END + G_CARD
y = TOPD + BAND + PAD_TOP
STORY = [(34, 35, 36, "B_story1.png", "Story 1: the dentate spike's current sink by depth and genotype, the share of dentate spikes "
          "reaching the outer molecular layer per mouse, where each sink ends per mouse, and every dentate spike by genotype."),
         (37, 38, 39, "C_story2.png", "Story 2: power around the dentate spike for WT, Het and Hom, band by band power after over "
          "before the dentate spike, and 30-60 Hz per mouse."),
         (40, 41, 42, "D_story3.png", "Story 3: dentate spike half-width per mouse and as distributions, amplitude and fast power "
          "per mouse.")]
ys_div = []
for k_, (hid, pid, cid, png, alt) in enumerate(STORY):
    if k_:
        ys_div.append(y - G_SECTION / 2)
    hS = subheading(hid, L2, y, R2 - L2, 26)
    y += hS + G_HEAD
    wS, hS_ = picture(pid, P(png), L2, y)
    describe(pid, alt)
    y += hS_ + G_CAP
    size(cid, 15)
    hc_ = th(cid, 0.75)
    place(cid, L2, y, R2 - L2, hc_ + 0.02)
    y += hc_ + G_SECTION
    log.append(("story %d: figure, caption" % (k_ + 1), (hS_, hc_)))
DIS_END = y - G_SECTION + PAD_BOTTOM
card((31, 32, 33), TOPD, DIS_END - TOPD)
for k_, yd in enumerate(ys_div):
    divider(L2, yd, R2, yd, 31, "Divider: story %d | story %d" % (k_ + 1, k_ + 2))

# ================================================================== column 2: acknowledgments, references, funding
TOPA = DIS_END + G_CARD
size(72, 18); size(78, 16)
h72, h78 = th(72, 1.1), th(78, 0.9)
FUND_H = 1.5
ACK_H = (BOTTOM - FUND_H - G_CARD) - TOPA
for (cid, bid, hid, x0) in ((69, 70, 71, 15.5), (75, 76, 77, 23.6)):
    place(cid, x0, TOPA, 7.7, ACK_H)
    place(bid, x0, TOPA, 7.7, BAND_S)
    place(hid, x0 + 0.4, TOPA, 6.9, BAND_S)
yt = TOPA + BAND_S + (ACK_H - BAND_S - max(h72, h78)) / 2
place(72, L2, yt, 7.0, h72 + 0.02)
place(78, 24.0, yt, 7.0, h78 + 0.02)
delete(74); delete(73)
FY = BOTTOM - FUND_H
add_shape("Funding strip", 15.5, FY, 15.8, FUND_H, fill=DARK, geom="rect", z_after=78)
add_shape("Funding heading", L2, FY, 3.0, FUND_H, paras=[[("FUNDING", 28, "FFFFFF", True, False, HEAD)]], algn="l", anchor="ctr")
lw_p, lw_n = 3.15, 1.55
with Image.open(P("logo_pten_white.png")) as im_:
    lh_p = lw_p * im_.height / im_.width
with Image.open(P("logo_nih_white.png")) as im_:
    lh_n = lw_n * im_.height / im_.width
add_picture("PTEN Research logo (white)", P("logo_pten_white.png"), 19.15, FY + (FUND_H - lh_p) / 2, lw_p)
add_picture("NIH logo (white)", P("logo_nih_white.png"), 23.2, FY + (FUND_H - lh_n) / 2, lw_n)
add_shape("Grant numbers", 25.2, FY, R2 - 25.2, FUND_H, paras=[[("NIH R21-NS133670-02", 17, "FFFFFF", False, False)],
                                                              [("NIH R01-MH134787-02", 17, "FFFFFF", False, False)]], algn="l", anchor="ctr")
log += [("stories card ends", DIS_END), ("ack/ref cards tall", ACK_H), ("ack/ref text tall", max(h72, h78))]

# ================================================================== column 3: seizure
y = TOP + BAND + PAD_TOP
break_after(46, "and CA1,")
hE = subheading(46, L3, y, R3 - L3, 26)
y += hE + G_HEAD
wE, hE_ = picture(47, P("E_seizure.png"), L3, y)
y += hE_ + G_CAP
size(48, 15)
h48 = th(48, 1.5)
place(48, L3, y, R3 - L3, h48 + 0.02)
SEZ_END = y + h48 + PAD_BOTTOM
card((43, 44, 45), TOP, SEZ_END - TOP)
# ================================================================== column 3: optogenetics
TOPO = SEZ_END + G_CARD
delete(52); delete(53)                                      # the "2024 example" tag: the user deleted it on the JeremyDraft
y = TOPO + BAND + PAD_TOP
hF = subheading(54, L3, y, R3 - L3, 26)
y += hF + G_HEAD
wF, hF_ = picture(55, P("F_opto.png"), L3, y)
delete(83)
delete(56)
delete(58)
y += hF_ + G_CAP
size(57, 15)
h57 = th(57, 0.75)
place(57, L3, y, R3 - L3, h57 + 0.02)
OPTO_END = y + h57 + PAD_BOTTOM
card((49, 50, 51), TOPO, OPTO_END - TOPO)
# ================================================================== column 3: conclusions (the rest of the column)
TOPC = OPTO_END + G_CARD
card((65, 66, 67), TOPC, BOTTOM - TOPC)
place(66, h=BAND_C); place(67, h=BAND_C)
CSZ = float(os.environ.get("CONCL_PT", "21"))
size(68, CSZ)
h68 = th(68, 2.6)
avail = BOTTOM - (TOPC + BAND_C)
place(68, L3, TOPC + BAND_C + (avail - h68) / 2, R3 - L3, h68 + 0.02)
log += [("seizure card ends", SEZ_END), ("opto card ends", OPTO_END), ("conclusions: room / text", (avail, h68))]

# the slide's notes and comments of earlier rounds are not carried (the template has none)
t.write(sp, xml_declaration=True, encoding="UTF-8", standalone=True)
rels.write(rp, xml_declaration=True, encoding="UTF-8", standalone=True)
shutil.rmtree(TRIM)
if os.path.exists(OUT):
    os.remove(OUT)
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(os.path.join(W, "[Content_Types].xml"), "[Content_Types].xml")
    for root, _d, fs in os.walk(W):
        for f in fs:
            a_ = os.path.relpath(os.path.join(root, f), W).replace(os.sep, "/")
            if a_ != "[Content_Types].xml":
                z.write(os.path.join(root, f), a_)
shutil.rmtree(W)
for n, hv in log:
    print("%-34s %s" % (n, ("(%.2f, %.2f)" % hv) if isinstance(hv, tuple) else "%.2f" % hv))
print("measured text from", sys.argv[4] if len(sys.argv) > 4 else "(none: estimates)", "| wrote", OUT)
