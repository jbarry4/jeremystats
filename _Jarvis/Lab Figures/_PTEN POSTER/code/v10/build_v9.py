"""PTEN poster v9 (2026-11-29): Rain's v8 (PTEN_poster_v8_RY_edits_with_text_.pptx, her edits and her text kept) with the
11-29 meeting (PTEN NOTES 2.txt) and every comment on v8 answered. Edited at the XML level (python-pptx is not installed
here); v8 itself is never written.

  Introduction   the figures and a small legend Rain asked for: A the mTOR pathway, B the hippocampus with CA1, the probe
                 and the dentate circuit, many granule cells with the knockout cells among them (fig_intro9.py; replaces the
                 abstract circuit she pasted as an example), C the histology (moved up from the methods by Rain)
  Methods        squished (the empty band under the text removed); Jeremy's task diagram stays as A; the legend untouched
                 except its number (Rain: "Do not edit it. I will do so later")
  Column 2       Theta CSD and chemogenetic silencing first, Behavior after it (Rain: "Theta/DREADD section should be before
                 behavior"; the meeting)
  Theta          A rasters, B CSD by layer, C the IED before and after CNO (was D), D the IED rate after CNO (in place of the
                 patch-clamp panel: "Can remove/replace with something"), E the ROC redrawn and explained (0.20 spelled out,
                 the right-hand graph explained: Shahriar's comment)
  Behavior       J whole again (the cut trajectory panels and the speed curves together), K the missing BM-13 C graph left of
                 the old K, L and M (old K and L) redrawn and marked goal visible / goal hidden
  Dentate spikes A-B at the spike level (violins, m7 kept in Hi KO), and L: DS fast power after CNO
  Figure numbers in reading order: Introduction 1, Methods 2, Biomarkers 3, Theta 4, Behavior 5, Dentate spikes 6.
  Notes          the overarching story (the meeting: "the overarching story stuff just as the notes below the slide")

  python build_v9.py RAIN_V8.pptx OUT.pptx"""
import copy
import os
import re
import shutil
import sys
import tempfile
import zipfile
from xml.sax.saxutils import escape

from lxml import etree
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
E = 914400
NS = {"p": "http://schemas.openxmlformats.org/presentationml/2006/main",
      "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
A_, P_, R_ = ("{%s}" % NS[k] for k in ("a", "p", "r"))
RELNS = "http://schemas.openxmlformats.org/package/2006/relationships"
IMG_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/image"
INK = "1E1E1E"
LOG = []


def log(s):
    LOG.append(s)
    print(s)


class Slide:
    def __init__(self, d):
        self.d = d
        self.path = os.path.join(d, "ppt", "slides", "slide1.xml")
        self.rpath = os.path.join(d, "ppt", "slides", "_rels", "slide1.xml.rels")
        self.tree = etree.parse(self.path)
        self.rtree = etree.parse(self.rpath)
        self.tree_root = self.tree.getroot()
        self.sp = self.tree_root.find(".//p:cSld/p:spTree", NS)
        self.nid = 400
        self.nmedia = 0

    # ------------------------------------------------------------------ finding and moving
    def el(self, sid):
        for e in self.sp:
            nv = e.find(".//p:cNvPr", NS)
            if nv is not None and nv.get("id") == str(sid):
                return e
        raise KeyError(sid)

    def box(self, sid):
        x = self.el(sid).find(".//a:xfrm", NS)
        off, ext = x.find("a:off", NS), x.find("a:ext", NS)
        return [int(off.get("x")) / E, int(off.get("y")) / E, int(ext.get("cx")) / E, int(ext.get("cy")) / E]

    def place(self, sid, x=None, y=None, w=None, h=None):
        xf = self.el(sid).find(".//a:xfrm", NS)
        off, ext = xf.find("a:off", NS), xf.find("a:ext", NS)
        if x is not None:
            off.set("x", str(int(round(x * E))))
        if y is not None:
            off.set("y", str(int(round(y * E))))
        if w is not None:
            ext.set("cx", str(int(round(w * E))))
        if h is not None:
            ext.set("cy", str(int(round(h * E))))

    def shift(self, sid, dy=0.0, dx=0.0):
        x, y, w, h = self.box(sid)
        self.place(sid, x=x + dx, y=y + dy)

    def remove(self, sid):
        e = self.el(sid)
        e.getparent().remove(e)

    # ------------------------------------------------------------------ pictures
    def media(self, path):
        self.nmedia += 1
        name = "image_v9_%02d%s" % (self.nmedia, os.path.splitext(path)[1].lower())
        shutil.copy(path, os.path.join(self.d, "ppt", "media", name))
        rid = "rIdV9_%d" % self.nmedia
        etree.SubElement(self.rtree.getroot(), "{%s}Relationship" % RELNS, Id=rid, Type=IMG_REL, Target="../media/" + name)
        return rid

    def add_pic(self, name, path, x, y, w=None, h=None, descr=""):
        im = Image.open(path)
        a = im.size[1] / im.size[0]
        if w is None:
            w = h / a
        h = w * a
        rid = self.media(path)
        self.nid += 1
        xml = ('<p:pic xmlns:p="%s" xmlns:a="%s" xmlns:r="%s"><p:nvPicPr><p:cNvPr id="%d" name="%s" descr="%s"/><p:cNvPicPr>'
               '<a:picLocks noChangeAspect="1"/></p:cNvPicPr><p:nvPr/></p:nvPicPr><p:blipFill><a:blip r:embed="%s"/><a:stretch>'
               '<a:fillRect/></a:stretch></p:blipFill><p:spPr><a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
               '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>'
               % (NS["p"], NS["a"], NS["r"], self.nid, escape(name), escape(descr or name), rid, x * E, y * E, w * E, h * E))
        self.sp.append(etree.fromstring(xml))
        return self.nid, w, h

    def replace_pic(self, sid, path, x, y, w=None, h=None):
        """the picture's image swapped for a new file (its name and place in the tree kept), placed at x, y."""
        im = Image.open(path)
        a = im.size[1] / im.size[0]
        if w is None:
            w = h / a
        h = w * a
        rid = self.media(path)
        e = self.el(sid)
        e.find(".//a:blip", NS).set(R_ + "embed", rid)
        nv = e.find(".//p:cNvPr", NS)
        nv.set("name", os.path.basename(path))
        nv.set("descr", os.path.basename(path))
        self.place(sid, x, y, w, h)
        return w, h

    # ------------------------------------------------------------------ text
    @staticmethod
    def rpr(sz, b=0, color=INK, font="Aptos"):
        return ('<a:rPr lang="en-US" sz="%d" b="%d" i="0" dirty="0"><a:solidFill><a:srgbClr val="%s"/></a:solidFill>'
                '<a:latin typeface="%s"/><a:cs typeface="%s"/></a:rPr>' % (sz * 100, b, color, font, font))

    def runs(self, s, sz, color=INK):
        """'**bold** plain' -> run elements ({s}: a literal star)."""
        out = []
        for k, part in enumerate(re.split(r"\*\*", s)):
            if part:
                out.append(etree.fromstring('<a:r xmlns:a="%s">%s<a:t>%s</a:t></a:r>' % (NS["a"], self.rpr(sz, k % 2, color),
                                                                                       escape(part.replace("{s}", "*")))))
        return out

    def add_text(self, name, x, y, w, h, s, sz=17, color=INK, line=96000):
        self.nid += 1
        xml = ('<p:sp xmlns:p="%s" xmlns:a="%s"><p:nvSpPr><p:cNvPr id="%d" name="%s"/><p:cNvSpPr txBox="1"/><p:nvPr/></p:nvSpPr>'
               '<p:spPr><a:xfrm><a:off x="%d" y="%d"/><a:ext cx="%d" cy="%d"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
               '<a:noFill/></p:spPr><p:txBody><a:bodyPr wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="t"><a:noAutofit/>'
               '</a:bodyPr><a:lstStyle/><a:p><a:pPr algn="l"><a:lnSpc><a:spcPct val="%d"/></a:lnSpc><a:spcAft><a:spcPts val="0"/>'
               '</a:spcAft></a:pPr></a:p></p:txBody></p:sp>' % (NS["p"], NS["a"], self.nid, escape(name), x * E, y * E, w * E, h * E, line))
        e = etree.fromstring(xml)
        p = e.find(".//a:p", NS)
        for r in self.runs(s, sz, color):
            p.append(r)
        self.sp.append(e)
        return self.nid

    def letter(self, ch, x, y):
        """a panel letter, as v8's (Aptos 26 pt bold), its box's corner 0.36 in left of and 0.08 in above the panel's corner."""
        return self.add_text("Panel " + ch, x - 0.36, y - 0.08, 0.5, 0.45, "**%s**" % ch, sz=26)

    def set_letter(self, sid, ch, x=None, y=None):
        e = self.el(sid)
        ts = e.findall(".//a:t", NS)
        ts[0].text = ch
        for t in ts[1:]:
            t.text = ""
        e.find(".//p:cNvPr", NS).set("name", "Panel " + ch)
        if x is not None:
            self.place(sid, x - 0.36, y - 0.08)

    def first_text(self, sid, old, new):
        """replace text inside one run (the first run containing `old`)."""
        for t in self.el(sid).iter(A_ + "t"):
            if t.text and old in t.text:
                t.text = t.text.replace(old, new, 1)
                return
        raise ValueError((sid, old))

    def replace_runs(self, sid, keep, s, sz):
        """keep the paragraph's first `keep` runs, replace the rest with the markup s."""
        p = self.el(sid).find(".//a:p", NS)
        rs = p.findall("a:r", NS)
        for r in rs[keep:]:
            p.remove(r)
        end = p.find("a:endParaRPr", NS)
        for r in self.runs(s, sz):
            if end is not None:
                end.addprevious(r)
            else:
                p.append(r)

    def save(self):
        self.tree.write(self.path, xml_declaration=True, encoding="UTF-8", standalone=True)
        self.rtree.write(self.rpath, xml_declaration=True, encoding="UTF-8", standalone=True)


def pic_wh(path, h=None, w=None):
    im = Image.open(path)
    a = im.size[1] / im.size[0]
    return (h / a, h) if w is None else (w, w * a)


def fig(name):
    return os.path.join(OUT, name)


# ====================================================================================== the text
INTRO_LEGEND = ("**Figure 1: A** PTEN restrains PI3K–AKT–mTOR signaling. **B** The dorsal hippocampus (Allen atlas, AP "
                "−1.9 mm) with the probe through CA1 and both dentate blades; lateral (LEC) and medial (MEC) entorhinal input to the "
                "outer and middle molecular layer, mossy fibers to CA3; PTEN KO granule cells (magenta, larger) among the others. "
                "**C** PTEN KO granule cells (red).")
THETA_LEGEND = (
    "**Figure 4. A** Theta CSD with the LFP traces in representative WT, IED−, and IED+ Pten KO mouse. **B** Theta CSD per layer "
    "at baseline, after CNO and the change (mean ± SE; shaded, the WT hilus, the reference; {s} P < 0.05 against it, {s}{s} also "
    "after Holm): the excess is largest in IED+ mice at GCL2 and MML2. **C** The IED+ mice's average IED (voltage) starts at GCL2 "
    "over MML2, before and after CNO: the waveform is unchanged. **D** IEDs per minute rose after CNO in 3 of 4 IED+ mice (×2.9 to "
    "×8.6, each P < 0.001; m13 ×0.68; m3 has no CNO recording). **E** Left: the lower-blade theta current (MML2 + GCL2) tells the 5 "
    "IED mice from the 16 others: AUC 0.97 at baseline (P < 0.001), 0.78 after CNO (P 0.075), a drop of 0.20 (P 0.026). Right: each "
    "mouse's current, baseline to CNO (black, group means; dashed, the best baseline cutoff). CNO lowers it most in the IED mice "
    "(the drop alone picks them out, AUC 0.89, P 0.008), so after CNO it no longer marks them, while their IEDs go on.")
BEHAVIOR_TAIL = (
    "**J** At the last hidden rotation Hi mice run through the reward window. Top: every run into the goal (phase 10) of one mouse "
    "per group, colored by speed (dot 1.2 s after entry: green inside = reward, red outside = miss); middle: one typical run each; "
    "bottom: mean speed around goal entries. **K** At hidden phase 10 Hi mice enter the goal as often as WT (43 against 49, P 0.77) "
    "but earn a third of the rewards (5.5 against 15.2, P 0.004). **L–M** Change in goal time with CNO against % KO: none with the "
    "goal visible (L); with it hidden (M) the gain grows with % KO.")
DS_HEAD = (
    "**Figure 6:** One dot per mouse; m7 (24% KO, no IEDs) a diamond; brackets {s} P < 0.05, {s}{s} < 0.01, {s}{s}{s} < 0.001 "
    "(exploratory, uncorrected). **A–B** Violins: every DS, each mouse weighted equally; brackets from a mixed model on every spike "
    "(each mouse its own level). **A** DS CSD sink, its synaptic current: no group differs from control (IED− below IED+, P 0.035), "
    "nor does it follow % KO (right: least-squares line over the Pten KO mice, 95% band). **B** Fast (240–420 Hz) power for a "
    "standard sink is higher in IED+ mice (against control P 0.012); by knockout level Hi KO does not differ (P 0.25), as m7 has "
    "the lowest of all. ")
DS_TAIL = ("**L** After CNO the IED+ mice's DS fast power stays above control (baseline P 8e-05, CNO P 0.004; the change "
           "P 0.78).")

NOTES = [
    "Overarching story (v9; from the 11-29 meeting)",
    "1. Theta is the constant signal, IEDs the intermittent one. People should leave the theta section knowing that the persistent "
    "corruption of the lower-blade theta current may be a more important biomarker of synaptic pathway efficacy than intermittent "
    "IEDs. The two are related (at baseline the MML2 + GCL2 theta current picks out the IED mice, AUC 0.97), which is why the next "
    "point is a surprise. For clinicians: theta can be read in any recording, without waiting for IEDs to happen.",
    "2. CNO decouples them. Silencing the KO granule cells lowers the theta current most in the IED mice, and theta loses its hold on "
    "the IED label (AUC 0.97 to 0.78, a drop of 0.20). The IEDs do not follow: the IED waveform is unchanged and the IED rate rose in "
    "3 of 4 IED+ mice (Figure 4 C-D). The dentate spikes' IED-like fast power also stays high after CNO (Figure 6 L). So theta and "
    "IEDs are not a direct cause of each other.",
    "3. Behavior follows theta, not IEDs. Hi KO mice know roughly where the hidden goal is (they enter it as often as WT) but not "
    "exactly (a third of the rewards; they run through the reward window; Figure 5 J-K): a failure to know where they are in space, "
    "a theta function. CNO, which lowers theta, raises hidden-goal time with % KO and does nothing when the goal is visible "
    "(Figure 5 L-M).",
    "4. A clinician watching only IEDs would call CNO ineffective, yet it reduced theta and improved behavior. If you are fixated "
    "on IEDs you miss what has a causal effect on the circuit: IEDs are interesting, but they are not the behavior story.",
    "Open for the next round: (a) the Hi/Lo grouping in Figure 6 A-B. At the spike level (violins, mixed model) the IED grouping "
    "holds (fast power for a standard sink: IED+ above control P 0.012) but Hi KO with m7 does not (P 0.25); pooling the spikes as "
    "if independent would make every contrast significant (P 1e-6 to 1e-135) and is not used. (b) The figure legends of Methods "
    "(Rain) and the Discussion (placeholder) are still to write.",
]


# ====================================================================================== the layout
def build(S):
    # ---------------------------------------------------------------- column 1: Introduction
    TXT_Y = 5.07
    S.place(204, y=TXT_Y, h=3.2)
    fy, fh = TXT_Y + 3.2 + 0.24, 3.35
    wa = S.box(209)[2] / S.box(209)[3] * fh                          # the pathway, as Rain sized it (aspect kept)
    wb, _ = pic_wh(fig("I_dg.png"), h=fh)
    wc = S.box(28)[2] / S.box(28)[3] * fh
    gap = (14.2 - wa - wb - wc) / 2
    xa = 0.9
    S.place(209, x=xa, y=fy, w=wa, h=fh)
    S.letter("A", xa, fy)
    xb = xa + wa + gap
    S.remove(20)                                                     # Rain's pasted example circuit (Picture 19)
    S.add_pic("I_dg.png", fig("I_dg.png"), xb, fy, h=fh, descr="Dorsal hippocampus with the probe and the dentate circuit")
    S.letter("B", xb, fy)
    xc = xb + wb + gap
    S.place(28, x=xc, y=fy, w=wc, h=fh)
    S.letter("C", xc, fy)
    ly = fy + fh + 0.14
    S.add_text("Intro legend", 0.9, ly, 14.2, 0.78, INTRO_LEGEND, sz=17)
    intro_end = ly + 0.78 + 0.16
    S.place(201, h=intro_end - 3.75)
    log("Introduction ends %.2f (figure row %.2f, gaps %.2f)" % (intro_end, fh, gap))

    # ---------------------------------------------------------------- Methods, squished
    m0 = intro_end + 0.45
    dm = m0 - 11.35
    for sid in (206, 207, 208, 210):
        S.shift(sid, dm)
    text_end = S.box(210)[1] + S.box(210)[3]
    # the figure row (Jeremy's diagram, the task, the head-fixed mouse) right under the text, a little smaller
    row_top = text_end + 0.2
    k = 2.83 / 3.13
    old = {sid: S.box(sid) for sid in (30, 213, 211)}
    x0 = 0.9
    xs = {}
    for sid in (30, 213, 211):
        x, y, w, h = old[sid]
        xs[sid] = x0
        S.place(sid, x=x0, y=row_top + (y - 17.93) * k, w=w * k, h=h * k)
        x0 += w * k + 0.55
    # centre the row on the card
    span = x0 - 0.55 - 0.9
    off = (14.2 - span) / 2
    for sid in (30, 213, 211):
        S.shift(sid, dx=off)
    for sid, lid in ((30, 212), (213, 214), (211, 216)):
        x, y, w, h = S.box(sid)
        S.place(lid, x=x - 0.36, y=y - 0.08)
    row_end = max(S.box(s)[1] + S.box(s)[3] for s in (30, 213, 211))
    S.place(217, y=row_end + 0.16)
    S.first_text(217, "Figure 1", "Figure 2")
    meth_end = S.box(217)[1] + S.box(217)[3] + 0.18
    S.place(206, h=meth_end - S.box(206)[1])
    log("Methods ends %.2f (text ends %.2f)" % (meth_end, text_end))

    # ---------------------------------------------------------------- Isolating biomarkers: moved down as a block
    b0 = meth_end + 0.45
    db = b0 - 22.75
    for sid in range(218, 241):
        S.shift(sid, db)
    S.place(218, h=35.5 - b0)
    S.first_text(240, "Figure 2", "Figure 3")
    bio_end = max(S.box(s)[1] + S.box(s)[3] for s in (238, 240))
    log("Biomarkers content ends %.2f (card ends 35.50)" % bio_end)

    # ---------------------------------------------------------------- column 2: Theta CSD and chemogenetic silencing first
    t0 = 3.75
    dt = t0 - 21.2
    for sid in (272, 273, 274):
        S.shift(sid, dt)
    GAP2 = 0.26
    ya = t0 + 1.15 + 0.3
    S.place(275, y=ya)
    S.place(276, y=ya - 0.08)
    yb = ya + S.box(275)[3] + GAP2
    S.place(277, y=yb)
    S.place(278, y=yb - 0.08)
    S.place(279, y=yb)
    S.set_letter(280, "C", x=S.box(279)[0], y=yb)                     # the IED before and after CNO, was D
    S.remove(281)                                                    # the patch-clamp panel (Rain: "Can remove/replace")
    S.remove(282)
    yd = yb + max(S.box(277)[3], S.box(279)[3]) + GAP2
    hd = 3.12
    wd, _ = pic_wh(fig("T_ied_rate.png"), h=hd)
    we, _ = pic_wh(fig("T_roc9.png"), h=hd)
    gde = 0.75
    xd = 16.35 + (14.75 - wd - gde - we) / 2
    S.add_pic("T_ied_rate.png", fig("T_ied_rate.png"), xd, yd, h=hd, descr="IED rate per minute, baseline and after CNO")
    S.letter("D", xd, yd)
    xe = xd + wd + gde
    S.replace_pic(283, fig("T_roc9.png"), xe, yd, h=hd)
    S.set_letter(284, "E", x=xe, y=yd)
    tl = yd + hd + 0.16
    S.place(285, y=tl, h=1.72)
    p = S.el(285).find(".//a:p", NS)
    for r in p.findall("a:r", NS):
        p.remove(r)
    S.replace_runs(285, 0, THETA_LEGEND, 17)
    theta_end = tl + 1.72 + 0.12
    S.place(272, h=theta_end - t0)
    log("Theta ends %.2f" % theta_end)

    # ---------------------------------------------------------------- Behavior, after it
    b_0 = theta_end + 0.45
    dbh = b_0 - 3.75
    for sid in range(241, 261):
        S.shift(sid, dbh)                                            # card, heading, A-B, C-G as one block
    S.shift(261, dbh)
    S.shift(262, dbh)
    S.shift(263, dbh)
    S.shift(264, dbh)
    cg_end = max(S.box(s)[1] + S.box(s)[3] for s in (251, 253, 255, 257, 259))
    y3 = cg_end + 0.24
    hh = 2.62                                                         # H, I (pause at former goals)
    wh_ = S.box(261)[2] / S.box(261)[3] * hh
    S.place(261, x=16.35, y=y3, w=wh_, h=hh)
    S.place(262, x=16.35 - 0.36, y=y3 - 0.08)
    xi = 16.35 + wh_ + 0.22
    S.place(263, x=xi, y=y3, w=wh_, h=hh)
    S.place(264, x=xi - 0.36, y=y3 - 0.08)
    # J: the trajectories, one typical run each, the speed (all together); Rain's cut screenshot and B_speed go
    S.remove(26)
    S.remove(265)
    y4 = y3 + hh + 0.26
    hk = 2.4
    wk, _ = pic_wh(fig("B_entries.png"), h=hk)
    hJ = (y4 + hk) - y3
    wJ, _ = pic_wh(fig("B_arrive.png"), h=hJ)
    xJ = 31.1 - wJ
    S.add_pic("B_arrive.png", fig("B_arrive.png"), xJ, y3, h=hJ, descr="Arriving at the hidden goal: runs, one typical run, speed")
    S.set_letter(266, "J", x=xJ, y=y3)
    # K (the missing graph, BM-13 C), L (goal visible, BM-22 a), M (goal hidden, BM-22 b)
    S.remove(22)
    S.remove(24)
    xk = 16.35
    wl, _ = pic_wh(fig("B_cno_vis.png"), h=hk)
    wm, _ = pic_wh(fig("B_cno_hid.png"), h=hk)
    room = xJ - 0.3 - 16.35
    g4 = (room - wk - wl - wm) / 2
    S.add_pic("B_entries.png", fig("B_entries.png"), xk, y4, h=hk, descr="Hidden phase 10: entries against rewards")
    S.set_letter(268, "K", x=xk, y=y4)
    xl = xk + wk + g4
    S.add_pic("B_cno_vis.png", fig("B_cno_vis.png"), xl, y4, h=hk, descr="Goal visible: change in goal time with CNO against % KO")
    S.set_letter(270, "L", x=xl, y=y4)
    xm = xl + wl + g4
    S.add_pic("B_cno_hid.png", fig("B_cno_hid.png"), xm, y4, h=hk, descr="Goal hidden: change in goal time with CNO against % KO")
    S.letter("M", xm, y4)
    yl = y4 + hk + 0.18
    S.place(271, y=yl, h=35.5 - 0.14 - yl)
    S.first_text(271, "Figure 3", "Figure 5")
    S.replace_runs(271, 26, BEHAVIOR_TAIL, 17)
    S.place(241, h=35.5 - b_0)
    log("Behavior: rows 3-4 at %.2f-%.2f, legend %.2f-%.2f (H/I %.2f wide, J %.2f x %.2f, K-M gap %.2f)"
        % (y3, y4 + hk, yl, 35.36, wh_, wJ, hJ, g4))

    # ---------------------------------------------------------------- column 3: IEDs and dentate spikes
    y_ab = 5.2
    w_ab, h_ab = S.replace_pic(289, fig("DS_ab9.png"), 32.35, y_ab, w=14.75)
    S.place(290, y=y_ab - 0.08)
    S.place(291, y=y_ab + h_ab * (3.0 / 6.42) - 0.08)
    d3 = (y_ab + h_ab + 0.3) - 11.39
    for sid in range(292, 309):
        S.shift(sid, d3)
    jk_end = max(S.box(s)[1] + S.box(s)[3] for s in (305, 307))
    yL = jk_end + 0.28
    wL, hL = pic_wh(fig("DS_cno.png"), h=2.95)
    xL = 47.1 - wL
    S.add_pic("DS_cno.png", fig("DS_cno.png"), xL, yL, h=hL, descr="DS fast power, baseline and after CNO")
    S.letter("L", xL, yL)
    leg_w = xL - 0.35 - 32.35
    p = S.el(309).find(".//a:p", NS)
    rs = p.findall("a:r", NS)
    keep_from = 10                                                   # Rain's C to K kept as they are
    tail = rs[keep_from:]
    for r in rs:
        p.remove(r)
    for r in S.runs(DS_HEAD, 17):
        p.append(r)
    for r in tail:
        rp = r.find("a:rPr", NS)
        rp.set("sz", "1700")
        t = r.find("a:t", NS)
        if t.text == "Fsat":
            t.text = "Fast"                                          # the one typo
        p.append(r)
    for r in S.runs(" " + DS_TAIL, 17):
        p.append(r)
    leg_h = 3.92
    S.place(309, x=32.35, y=yL, w=leg_w, h=leg_h)
    ds_end = max(yL + leg_h, yL + hL) + 0.15
    S.place(286, h=ds_end - 3.75)
    # Discussion and References below it, to the funding strip
    d0 = ds_end + 0.45
    dd = d0 - 27.0
    for sid in (310, 311, 312, 313, 314, 315, 316, 317):
        S.shift(sid, dd)
    hcard = 33.65 - d0
    S.place(310, h=hcard)
    S.place(314, h=hcard)
    S.place(313, h=hcard - 1.15 - 0.4)
    S.place(317, h=hcard - 1.15 - 0.4)
    log("Dentate spikes ends %.2f (legend %.2f wide); Discussion/References %.2f-33.65" % (ds_end, leg_w, d0))
    # every panel letter on top (a letter can sit on the white margin of the picture to its left)
    for e in list(S.sp):
        nv = e.find(".//p:cNvPr", NS)
        if nv is not None and (nv.get("name") or "").startswith("Panel "):
            S.sp.remove(e)
            S.sp.append(e)


def notes(d):
    path = os.path.join(d, "ppt", "notesSlides", "notesSlide1.xml")
    t = etree.parse(path)
    for sp in t.getroot().iter(P_ + "sp"):
        ph = sp.find(".//p:ph", NS)
        if ph is not None and ph.get("type") == "body":
            body = sp.find(".//p:txBody", NS)
            for p in body.findall("a:p", NS):
                body.remove(p)
            for k, para in enumerate(NOTES):
                b = 1 if k == 0 else 0
                body.append(etree.fromstring('<a:p xmlns:a="%s"><a:r><a:rPr lang="en-US" b="%d" dirty="0"/><a:t>%s</a:t></a:r></a:p>'
                                             % (NS["a"], b, escape(para))))
    t.write(path, xml_declaration=True, encoding="UTF-8", standalone=True)


def drop_comments(d, S):
    """Rain's and Shahriar's comments on v8 are answered (NOTES_v9.md lists each one): the comment part and its links go."""
    rr = S.rtree.getroot()
    for rel in list(rr):
        if rel.get("Type", "").endswith("/comments"):
            rr.remove(rel)
    ext = S.tree_root.find("p:extLst", NS)
    if ext is not None:
        for e in list(ext):
            if "commentRel" in etree.tostring(e, encoding="unicode"):
                ext.remove(e)
        if len(ext) == 0:
            S.tree_root.remove(ext)
    cdir = os.path.join(d, "ppt", "comments")
    if os.path.isdir(cdir):
        shutil.rmtree(cdir)
    ct = os.path.join(d, "[Content_Types].xml")
    s = open(ct, encoding="utf-8").read()
    s = re.sub(r'<Override PartName="/ppt/comments/[^"]+"[^>]*/>', "", s)
    open(ct, "w", encoding="utf-8").write(s)


def prune_media(d, S):
    """image relationships no shape uses any more, and their files (Rain's screenshots that were replaced)."""
    used = {b.get(R_ + "embed") for b in S.tree_root.iter(A_ + "blip")}
    rr = S.rtree.getroot()
    gone = []
    for rel in list(rr):
        if rel.get("Type") == IMG_REL and rel.get("Id") not in used:
            gone.append(rel.get("Target"))
            rr.remove(rel)
    # a file goes only if no relationship anywhere in the package still points at it
    targets = set()
    for root_, _dirs, files in os.walk(d):
        for f in files:
            if f.endswith(".rels"):
                txt = open(os.path.join(root_, f), encoding="utf-8").read()
                if os.path.normpath(os.path.join(root_, f)) == os.path.normpath(S.rpath):
                    continue
                targets |= set(re.findall(r'Target="([^"]+)"', txt))
    for rel in rr:
        targets.add(rel.get("Target"))
    for tg in gone:
        name = os.path.basename(tg)
        if not any(os.path.basename(x) == name for x in targets):
            os.remove(os.path.join(d, "ppt", "media", name))
    log("media dropped: " + ", ".join(sorted(os.path.basename(g) for g in gone)))


def main(src, dst):
    if os.path.abspath(src) == os.path.abspath(dst):
        raise SystemExit("refusing to overwrite the source deck")
    d = tempfile.mkdtemp(prefix="pten_v9_")
    with zipfile.ZipFile(src) as z:
        z.extractall(d)
    S = Slide(d)
    build(S)
    drop_comments(d, S)
    prune_media(d, S)
    S.save()
    notes(d)
    if os.path.exists(dst):
        os.remove(dst)
    with zipfile.ZipFile(src) as zin:
        order = [i.filename for i in zin.infolist()]
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        written = set()
        for name in order:                                            # [Content_Types].xml first, as in the source
            fp = os.path.join(d, name)
            if os.path.exists(fp):
                z.write(fp, name)
                written.add(name)
        for root_, _dirs, files in os.walk(d):
            for f in files:
                rel = os.path.relpath(os.path.join(root_, f), d).replace(os.sep, "/")
                if rel not in written:
                    z.write(os.path.join(root_, f), rel)
    shutil.rmtree(d)
    with open(os.path.join(OUT, "build_v9_log.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(LOG) + "\n")
    print("wrote", dst)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
