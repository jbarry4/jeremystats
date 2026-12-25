# -*- coding: utf-8 -*-
"""Build the graphical abstract (one 16:9 PowerPoint slide, every part editable).

    python build_ga.py            -> ../KCNT1_M2_Graphical_Abstract.pptx
    python build_ga.py --out X    another name

The look is the seizure film's loop map ("The circuit, as anatomy books draw it",
_Jarvis/app/tools/seahorse/film/film.js): dark ground, rounded nodes with a bar in
the KCNT1 poster's region colours, a dashed hippocampus, chapter tags. The 3D brain
is assets/brain3d.png (render_brain.py); its labels and probes are PowerPoint's own,
pinned to the anchors in assets/brain3d.json.

Colour rule: M2 is ember, the hippocampus rose; an arrow, a trace or a curve takes the
colour of the region that fires first. Traces and latency curves are schematic.
"""
import argparse
import json
import math
import os

import numpy as np
from PIL import Image, ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt
from lxml import etree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
ASSETS = os.path.join(ROOT, 'assets')
BUILD = os.path.join(ROOT, 'build')

# ---------------------------------------------------------------- palette (film.js C, the poster's plate on the dark)
BG = '#070a0e'
CARD, CARD_LN = '#0c1218', '#1b252f'
NODE, NODE_LN = '#111921', '#2b3743'
TEXT, TEXT2, TEXT3 = '#f3f6f8', '#b9c5cd', '#7f8d97'
ARROW = '#6f7d88'
M2 = '#ffad5a'          # ember: M2, and whatever M2 starts
HIP = '#ff7b8a'         # rose: the hippocampus, and whatever it starts
EC = '#86a8ea'
DG, CA3, CA1, SUB, HIL = '#e9807f', '#45b0a8', '#9fd062', '#d2b06c', '#f2c45a'
TEAL = '#62d2c4'
PROBE, CONTACT = '#dfe6ec', '#f2c14e'

F_REG, F_SEMI = 'Segoe UI', 'Segoe UI Semibold'
FONT_FILES = {F_REG: 'C:/Windows/Fonts/segoeui.ttf', F_SEMI: 'C:/Windows/Fonts/seguisb.ttf'}

SW, SH = 13.333, 7.5
E = lambda v: int(round(v * 914400))          # inches -> EMU


def rgb(h):
    h = h.lstrip('#')
    return RGBColor(int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# ---------------------------------------------------------------- text fit (PIL, the same fonts PowerPoint uses here)
_fonts = {}
FIT = []


def tw(s, font, size):
    """width of s in inches at size pt"""
    k = (font, size)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(FONT_FILES[font], int(size * 20))
    return _fonts[k].getlength(s) / 20 / 72.0


def wrap_lines(text, font, size, width, spc=0):
    lines = 0
    for para in text.split('\n'):
        cur = ''
        n = 1
        for w in para.split(' '):
            t = (cur + ' ' + w) if cur else w
            if tw(t, font, size) + len(t) * spc / 7200.0 > width and cur:
                n += 1
                cur = w
            else:
                cur = t
        lines += n
    return lines


# ---------------------------------------------------------------- shapes
def nostyle(shape):
    st = shape._element.find(qn('p:style'))
    if st is not None:
        shape._element.remove(st)


def set_fill(shape, col, alpha=None):
    if col is None:
        shape.fill.background()
        return
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(col)
    if alpha is not None:
        clr = shape._element.spPr.find(qn('a:solidFill')).find(qn('a:srgbClr'))
        a = etree.SubElement(clr, qn('a:alpha'))
        a.set('val', str(int(alpha * 100000)))


def set_line(shape, col, w=0.75, dash=None, alpha=None, head=None, tail=None, cap_round=True):
    if col is None:
        shape.line.fill.background()
        return
    shape.line.color.rgb = rgb(col)
    shape.line.width = Pt(w)
    if dash:
        shape.line.dash_style = dash
    ln = shape._element.spPr.find(qn('a:ln'))
    if cap_round:
        ln.set('cap', 'rnd')
    if alpha is not None:
        clr = ln.find(qn('a:solidFill')).find(qn('a:srgbClr'))
        etree.SubElement(clr, qn('a:alpha')).set('val', str(int(alpha * 100000)))
    etree.SubElement(ln, qn('a:round'))
    for tag, kind in (('a:headEnd', head), ('a:tailEnd', tail)):
        if kind:
            el = etree.SubElement(ln, qn(tag))
            el.set('type', kind)
            el.set('w', 'med')
            el.set('len', 'med')


def glow(shape, col, rad_pt=6, alpha=0.45):
    sp = shape._element.spPr
    eff = sp.find(qn('a:effectLst'))
    if eff is None:
        eff = etree.SubElement(sp, qn('a:effectLst'))
    g = etree.SubElement(eff, qn('a:glow'))
    g.set('rad', str(int(rad_pt * 12700)))
    c = etree.SubElement(g, qn('a:srgbClr'))
    c.set('val', col.lstrip('#').upper())
    etree.SubElement(c, qn('a:alpha')).set('val', str(int(alpha * 100000)))


def name(shape, s):
    shape.name = s
    return shape


class GA:
    def __init__(self):
        self.prs = Presentation()
        self.prs.slide_width, self.prs.slide_height = E(SW), E(SH)
        self.s = self.prs.slides.add_slide(self.prs.slide_layouts[6])
        self.s.background.fill.solid()
        self.s.background.fill.fore_color.rgb = rgb(BG)
        self.sh = self.s.shapes

    # a rounded rectangle; r in inches
    def rect(self, x, y, w, h, fill=None, line=None, lw=0.75, r=0.08, dash=None, nm=None, fill_a=None, line_a=None):
        shp = self.sh.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if r else MSO_SHAPE.RECTANGLE, E(x), E(y), E(w), E(h))
        nostyle(shp)
        if r:
            shp.adjustments[0] = min(0.5, r / min(w, h))
        set_fill(shp, fill, fill_a)
        set_line(shp, line, lw, dash, line_a, cap_round=False)
        if nm:
            shp.name = nm
        return shp

    def oval(self, cx, cy, r, fill, nm=None, fill_a=None):
        shp = self.sh.add_shape(MSO_SHAPE.OVAL, E(cx - r), E(cy - r), E(2 * r), E(2 * r))
        nostyle(shp)
        set_fill(shp, fill, fill_a)
        set_line(shp, None)
        if nm:
            shp.name = nm
        return shp

    # text: runs = [(text, {font, size, color, spc, italic})] or a str; paragraphs split on '\n' inside runs
    def text(self, x, y, w, h, runs, size=11, color=TEXT, font=F_REG, align='l', anchor='t', spc=0, nm=None,
             line=1.0, space_after=0, check=True):
        if isinstance(runs, str):
            runs = [(runs, {})]
        tb = self.sh.add_textbox(E(x), E(y), E(w), E(h))
        tf = tb.text_frame
        tf.word_wrap = True
        tf.auto_size = MSO_AUTO_SIZE.NONE
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = {'t': MSO_ANCHOR.TOP, 'm': MSO_ANCHOR.MIDDLE, 'b': MSO_ANCHOR.BOTTOM}[anchor]
        p = tf.paragraphs[0]
        paras = [p]

        def fmt(par):
            par.alignment = {'l': PP_ALIGN.LEFT, 'c': PP_ALIGN.CENTER, 'r': PP_ALIGN.RIGHT}[align]
            par.line_spacing = line
            par.space_after = Pt(space_after)
        fmt(p)
        plain = ''
        for t, o in runs:
            parts = t.split('\n')
            for i, part in enumerate(parts):
                if i:
                    p = tf.add_paragraph()
                    fmt(p)
                    paras.append(p)
                    plain += '\n'
                if not part:
                    continue
                r = p.add_run()
                r.text = part
                plain += part
                f = r.font
                f.name = o.get('font', font)
                f.size = Pt(o.get('size', size))
                f.color.rgb = rgb(o.get('color', color))
                f.italic = o.get('italic', False)
                f.bold = False
                sp = o.get('spc', spc)
                if sp:
                    r._r.get_or_add_rPr().set('spc', str(int(sp)))
        if nm:
            tb.name = nm
        if check:
            # the widest font/size of the box decides; good enough for one-style boxes
            fo = runs[0][1].get('font', font)
            sz = max(o.get('size', size) for _, o in runs)
            n = wrap_lines(plain, fo, sz, w, spc)
            need = n * sz * 1.2 * line / 72.0 + space_after / 72.0 * (plain.count('\n'))
            FIT.append((nm or plain[:40], n, need, h))
        return tb

    def path(self, pts, col, w=1.0, tail=None, head=None, dash=None, alpha=None, fill=None, fill_a=None, closed=False, nm=None):
        fb = self.sh.build_freeform(E(pts[0][0]), E(pts[0][1]), scale=1.0)
        fb.add_line_segments([(E(px), E(py)) for px, py in pts[1:]], close=closed)
        shp = fb.convert_to_shape()
        nostyle(shp)
        set_fill(shp, fill, fill_a)
        set_line(shp, col, w, dash, alpha, head=head, tail=tail)
        if nm:
            shp.name = nm
        return shp

    def save(self, out):
        self.prs.save(out)


def quad(p0, p1, p2, n=36):
    out = []
    for i in range(n + 1):
        u = i / n
        v = 1 - u
        out.append((v * v * p0[0] + 2 * v * u * p1[0] + u * u * p2[0], v * v * p0[1] + 2 * v * u * p1[1] + u * u * p2[1]))
    return out


def smooth(a, s):
    k = np.exp(-0.5 * (np.arange(-3 * s, 3 * s + 1) / s) ** 2)
    k /= k.sum()
    return np.convolve(np.pad(a, 3 * s, mode='edge'), k, mode='same')[3 * s:-3 * s]


# ---------------------------------------------------------------- the slide
def build(out):
    g = GA()
    T = g.text

    # ---- header
    T(0.5, 0.34, 9.2, 0.24, [('KCNT1 GAIN-OF-FUNCTION', {'color': M2}),
                             ('   ·   EPILEPSY OF INFANCY WITH MIGRATING FOCAL SEIZURES', {'color': TEXT2})],
      size=10.5, font=F_SEMI, spc=150, nm='Kicker')
    pill_t = 'Urethane  ·  simultaneous laminar recordings'
    pw = tw(pill_t, F_SEMI, 10) + 0.62
    head = 'Do hippocampal IEDs reach M2, and which region fires first?'
    hs = 25.0
    while tw(head, F_SEMI, hs) > 12.83 - pw - 0.5 - 0.3:      # one line, clear of the pill
        hs -= 0.5
    T(0.5, 0.6, 12.83 - pw - 0.6, 0.5, head, size=hs, font=F_SEMI, nm='Headline')
    T(0.5, 1.15, 12.33, 0.26, 'Temporal Relationship Between Hippocampal and Secondary Motor Cortex Interictal Epileptiform '
      'Discharges in a KCNT1 Gain-of-Function Mouse Model', size=10.5, color=TEXT3, nm='Title')
    g.rect(12.83 - pw, 0.33, pw, 0.36, fill=CARD, line='#2b3743', r=0.18, nm='Pill')
    g.oval(12.83 - pw + 0.2, 0.51, 0.055, TEAL, nm='Pill dot')
    T(12.83 - pw + 0.35, 0.33, pw - 0.4, 0.36, pill_t, size=10, font=F_SEMI, color=TEXT, anchor='m', nm='Pill text')

    def tag(x, y, num, label, w=5.0):
        T(x, y, w, 0.24, [(num + '  ', {'color': M2}), (label, {'color': TEXT})], size=10.5, font=F_SEMI, spc=150,
          nm='Tag ' + num)

    # ---- panel 1: the 3D brain
    A = (0.5, 1.62, 4.05, 3.0)
    g.rect(*A, fill=CARD, line=CARD_LN, r=0.14, nm='Card 1')
    tag(A[0] + 0.18, A[1] + 0.13, '1', 'RECORDED TOGETHER', 3.7)
    meta = json.load(open(os.path.join(ASSETS, 'brain3d.json')))
    big = Image.open(os.path.join(ASSETS, 'brain3d.png'))
    small = os.path.join(BUILD, 'brain3d_2000.png')
    os.makedirs(BUILD, exist_ok=True)
    big.resize((2000, int(round(2000 * big.height / big.width))), Image.LANCZOS).save(small, optimize=True)
    ih = 2.14
    iw = ih * meta['aspect']
    ix, iy = A[0] + (A[2] - iw) / 2 + 0.06, A[1] + 0.42
    name(g.sh.add_picture(small, E(ix), E(iy), E(iw), E(ih)), 'Brain 3D (Allen CCFv3, Seahorse)')
    an = {k: (ix + v[0] * iw, iy + v[1] * ih) for k, v in meta['anchors'].items()}
    # the probes: a shank from above the brain, the contacts in gold where they record
    for key, lab in (('h', 'Hippocampal probe'), ('m2', 'M2 probe')):
        top = an[key + '_top']
        tip = an[key + '_tip']
        top = (top[0] + (tip[0] - top[0]) * max(0.0, (iy + 0.02 - top[1]) / (tip[1] - top[1])), max(top[1], iy + 0.02))
        c0 = an[key + '_c0']
        g.path([top, tip], PROBE, 1.6, nm=lab + ' shank')
        g.path([c0, tip], CONTACT, 3.2, nm=lab + ' contacts')
    # the labels
    m2 = an['m2']
    m2 = (m2[0] + 0.05, m2[1] - 0.04)
    T(m2[0] - 0.55, m2[1] + 0.02, 1.1, 0.24, 'M2', size=14, font=F_SEMI, color=TEXT, align='c', nm='Label M2')
    T(m2[0] - 0.5, m2[1] + 0.25, 1.0, 0.32, 'secondary\nmotor cortex', size=8.5, color='#f4d3ad', align='c', nm='Label M2 sub')

    def pin(pt, lx, ly, label, col, align='l', w=1.3):
        # a thin bent line from the point to the label (film.js pin3)
        ex = lx - 0.05 if align == 'l' else lx + 0.05
        g.path([pt, ((pt[0] + ex) / 2 + (0.0), ly + 0.1), (ex, ly + 0.1)], '#e6ecf2', 0.75, alpha=0.6, nm='Pin ' + label)
        g.oval(pt[0], pt[1], 0.035, col, nm='Pin dot ' + label)
        T(lx if align == 'l' else lx - w, ly, w, 0.22, label, size=10.5, font=F_SEMI, color=col, align=align, nm='Label ' + label)
    hp = an['ca1']
    pin((hp[0] + 0.12, hp[1] + 0.1), ix + 0.6 * iw, iy + 0.86 * ih, 'Hippocampus', HIP)
    # the entorhinal cortex: labelled off the brain's back end, clear of the hippocampus
    ept = (ix + 0.2 * iw, iy + 0.62 * ih)
    lx, ly = A[0] + 0.14, iy + 0.47 * ih
    g.path([ept, (lx + 0.86, ly + 0.18)], '#e6ecf2', 0.75, alpha=0.6, nm='Pin Entorhinal cortex')
    g.oval(ept[0], ept[1], 0.035, EC, nm='Pin dot Entorhinal cortex')
    T(lx, ly, 0.82, 0.36, 'Entorhinal\ncortex', size=10.5, font=F_SEMI, color=EC, nm='Label Entorhinal cortex')
    T(A[0] + 0.18, A[1] + A[3] - 0.46, A[2] - 0.36, 0.36,
      'Laminar probes in dorsal hippocampus and M2, at once. KCNT1 gain-of-function mice and littermate controls.',
      size=9, color=TEXT2, nm='Caption 1', line=1.0)

    # ---- panel 2: the loop (film.js NODE / ARC, laid out again for the slide)
    B = (4.75, 1.62, 8.08, 3.0)
    g.rect(*B, fill=CARD, line=CARD_LN, r=0.14, nm='Card 2')
    tag(B[0] + 0.18, B[1] + 0.13, '2', 'WIRED THROUGH THE ENTORHINAL CORTEX', 4.5)
    T(B[0] + B[2] - 3.58, B[1] + 0.15, 3.4, 0.22, 'Dentate spikes co-occur with M2 activity (Farrell et al., 2024)',
      size=8.5, color=TEXT3, align='r', nm='Note 2')

    def node(x, y, w, h, nm, col, sub=None, lit=None, size=11.5):
        box = g.rect(x, y, w, h, fill=NODE, line=lit or NODE_LN, lw=1.0 if lit else 0.75, r=0.07, nm='Node ' + nm)
        if lit:
            glow(box, lit, 7, 0.35)
        g.rect(x + 0.07, y + 0.07, 0.045, h - 0.14, fill=col, r=0.02, nm='Bar ' + nm)
        if sub:
            T(x + 0.19, y + 0.06, w - 0.25, 0.22, nm, size=size, font=F_SEMI, nm='Name ' + nm)
            T(x + 0.19, y + 0.06 + size / 72 * 1.25, w - 0.25, h - 0.3, sub, size=8.5, color=TEXT2, nm='Sub ' + nm)
        else:
            T(x + 0.19, y, w - 0.25, h, nm, size=size, font=F_SEMI, anchor='m', nm='Name ' + nm)
        return box

    # the cortex side
    nM2 = (5.2, 2.16, 1.85, 0.5)
    node(*nM2, 'M2 · neocortex', M2, sub='a known KCNT1 IED site', lit=M2, size=12)
    T(5.2, 3.04, 1.7, 0.22, 'Entorhinal cortex', size=11.5, font=F_SEMI, color=EC, nm='Label EC')
    nECu = (5.2, 3.28, 1.85, 0.48)
    nECd = (5.2, 3.82, 1.85, 0.48)
    node(*nECu, 'upper layers (II, III)', EC, sub='send input in', lit=EC, size=10.5)
    node(*nECd, 'deep layers (V)', EC, sub='send output back', lit=EC, size=10.5)
    # the hippocampus
    g.rect(7.52, 2.04, 5.13, 2.42, fill=None, line='#3a4652', lw=1.0, r=0.14, dash=MSO_LINE_DASH_STYLE.DASH, nm='Hippocampus box')
    T(10.9, 4.16, 1.6, 0.22, 'The hippocampus', size=10, font=F_SEMI, color=TEXT2, align='r', nm='Label hippocampus box')
    nDG = (7.8, 2.55, 1.55, 0.38)
    nCA3 = (10.12, 2.55, 1.05, 0.38)
    nCA1 = (11.36, 3.3, 1.05, 0.38)
    nSUB = (9.3, 3.9, 1.3, 0.38)
    nHIL = (7.95, 3.22, 1.36, 0.28)
    node(*nDG, 'Dentate gyrus', DG, lit=HIP)
    node(*nCA3, 'CA3', CA3)
    node(*nCA1, 'CA1', CA1)
    node(*nSUB, 'Subiculum', SUB)
    hb = g.rect(*nHIL, fill=NODE, line=NODE_LN, r=0.06, nm='Node hilus')
    g.rect(nHIL[0] + 0.06, nHIL[1] + 0.06, 0.04, nHIL[3] - 0.12, fill=HIL, r=0.02, nm='Bar hilus')
    T(nHIL[0] + 0.16, nHIL[1], nHIL[2] - 0.18, nHIL[3], 'hilus: SST/PV brakes', size=9, font=F_SEMI, color=HIL, anchor='m', nm='Name hilus')
    # the hilus brakes the dentate (a T-bar)
    bx = nDG[0] + 0.55
    g.path([(bx, nHIL[1]), (bx, nDG[1] + nDG[3] + 0.02)], HIL, 1.2, alpha=0.8, nm='Brake')
    g.path([(bx - 0.08, nDG[1] + nDG[3] + 0.03), (bx + 0.08, nDG[1] + nDG[3] + 0.03)], HIL, 2.0, nm='Brake bar')

    def arrow(p0, c, p1, col=ARROW, w=1.0, nm='', lit=False):
        shp = g.path(quad(p0, c, p1), col, w, tail='triangle', nm='Arrow ' + nm)
        if lit:
            glow(shp, col, 5, 0.35)
        return shp

    def label(x, y, s, w=1.2, align='c', col=TEXT3, size=9):
        T(x - (w / 2 if align == 'c' else 0), y, w, 0.2, s, size=size, color=col, align=align, nm='Arc label ' + s)

    mid = lambda n: (n[0] + n[2] / 2, n[1] + n[3] / 2)
    # trisynaptic, grey
    arrow((nDG[0] + nDG[2], mid(nDG)[1]), (9.66, mid(nDG)[1]), (nCA3[0], mid(nCA3)[1]), nm='mossy fibers')
    label(9.74, 2.36, 'mossy fibers', 1.0)
    arrow((10.5, nCA3[1]), (10.645, 2.2), (10.79, nCA3[1]), nm='CA3 recurrent')
    arrow((nCA3[0] + nCA3[2], mid(nCA3)[1]), (11.88, mid(nCA3)[1] + 0.02), (11.88, nCA1[1]), nm='Schaffer collaterals')
    T(12.0, 2.92, 0.62, 0.36, 'Schaffer\ncollaterals', size=8.5, color=TEXT3, nm='Arc label Schaffer')
    # the way out (hippocampus first): CA1 -> subiculum -> deep EC -> M2, rose
    arrow((nCA1[0], mid(nCA1)[1] + 0.08), (10.9, 4.08), (nSUB[0] + nSUB[2], mid(nSUB)[1]), HIP, 1.8, 'CA1 to subiculum', True)
    arrow((nSUB[0], mid(nSUB)[1] + 0.02), (8.1, 4.32), (nECd[0] + nECd[2], mid(nECd)[1] + 0.06), HIP, 1.8, 'subiculum to deep EC', True)
    arrow((nECd[0], mid(nECd)[1]), (4.9, 3.2), (nM2[0], mid(nM2)[1]), HIP, 1.8, 'deep EC to M2', True)
    arrow((nECd[0] + nECd[2] - 0.04, nECd[1] + 0.1), (nECd[0] + nECd[2] + 0.2, nECd[1] - 0.03), (nECu[0] + nECu[2] - 0.04, nECu[1] + nECu[3] - 0.1), nm='deep to upper EC')
    # the way in (M2 first): M2 -> upper EC -> perforant path -> dentate, ember
    xa = nM2[0] + nM2[2] - 0.3
    arrow((xa, nM2[1] + nM2[3]), (xa + 0.14, (nM2[1] + nM2[3] + nECu[1]) / 2), (xa, nECu[1]), M2, 1.8, 'M2 to upper EC', True)
    arrow((nECu[0] + nECu[2], mid(nECu)[1] - 0.04), (7.45, 2.78), (nDG[0], mid(nDG)[1]), M2, 1.8, 'perforant path', True)
    label(7.62, 2.31, 'perforant path', 0.95, align='l', size=8.5)
    # which way? (pills on each route)
    def pill(x, y, s, col, w):
        g.rect(x, y, w, 0.25, fill=col, line=col, lw=0.75, r=0.125, fill_a=0.12, line_a=0.7, nm='Route ' + s)
        T(x, y, w, 0.25, s, size=9, font=F_SEMI, color=col, align='c', anchor='m', nm='Route text ' + s)
    pill(5.28, 2.73, 'M2 first?  Δt < 0', M2, 1.3)
    pill(9.55, 3.33, 'Hippocampus first?  Δt > 0', HIP, 1.72)
    # the probes on the map, and the hippocampal IEDs
    def mini_probe(x, y0, y1, nm):
        g.path([(x, y0), (x, y1)], PROBE, 1.4, nm='Map probe ' + nm)
        g.path([(x, y0 + (y1 - y0) * 0.45), (x, y1)], CONTACT, 2.6, nm='Map probe contacts ' + nm)
    mini_probe(nDG[0] + nDG[2] - 0.17, nDG[1] - 0.2, nDG[1] + 0.2, 'DG')
    mini_probe(nM2[0] + nM2[2] - 0.17, nM2[1] - 0.13, nM2[1] + 0.22, 'M2')
    spark = g.oval(nDG[0] + nDG[2] - 0.17, nDG[1] + 0.22, 0.045, HIP, nm='IED spark')
    glow(spark, HIP, 6, 0.6)
    T(nDG[0] + nDG[2] + 0.02, nDG[1] + nDG[3] + 0.01, 0.6, 0.2, 'IEDs', size=9, font=F_SEMI, color=HIP, nm='IED label')

    # ---- panel 3: aligned traces (schematic)
    C = (0.5, 4.82, 6.0, 2.0)
    g.rect(*C, fill=CARD, line=CARD_LN, r=0.14, nm='Card 3')
    tag(C[0] + 0.18, C[1] + 0.13, '3', 'ALIGNED TO EVERY CURATED HIPPOCAMPAL IED', 5.5)
    X0, X1, Xz = 1.78, 4.28, 3.0           # trace span; t = 0 at Xz
    YH, YM = 5.6, 6.2                      # baselines
    win = (2.45, 3.55)
    g.rect(win[0], 5.2, win[1] - win[0], 1.3, fill='#ffffff', line=None, r=0.05, fill_a=0.05, nm='Window')
    T(win[0] + 0.06, 5.23, 0.6, 0.3, 'fixed\nwindow', size=8, color=TEXT3, nm='Window label')
    g.path([(Xz, 5.2), (Xz, 6.5)], TEXT3, 0.9, dash=MSO_LINE_DASH_STYLE.DASH, nm='t = 0')
    rs = np.random.RandomState(7)
    n = 420
    t = np.linspace(-1, 1, n)

    def trace(amp, lag, width, noise, seed, slow):
        r = np.random.RandomState(seed)
        y = smooth(r.randn(n), 5) * noise + 0.25 * noise * np.sin(t * 9 + seed)
        y += amp * np.exp(-0.5 * ((t - lag) / width) ** 2) - 0.32 * amp * np.exp(-0.5 * ((t - lag - 0.075) / 0.045) ** 2)
        y += slow * np.exp(-0.5 * ((t - lag - 0.2) / 0.09) ** 2)
        return y
    dt = 0.17
    yh = trace(1.0, 0.0, 0.011, 0.11, 3, -0.08)
    ym = trace(0.55, dt, 0.02, 0.1, 11, -0.06)
    sx = (X1 - X0) / 2.0
    g.path([(X0 + (ti + 1) * sx, YH - 0.36 * v) for ti, v in zip(t, yh)], HIP, 1.25, nm='Trace hippocampus')
    g.path([(X0 + (ti + 1) * sx, YM - 0.36 * v) for ti, v in zip(t, ym)], M2, 1.25, nm='Trace M2')
    T(0.68, YH - 0.2, 1.05, 0.22, 'Hippocampus', size=10.5, font=F_SEMI, color=HIP, nm='Trace label hippocampus')
    T(0.68, YH + 0.02, 1.05, 0.2, 'curated IED', size=8.5, color=TEXT3, nm='Trace sub hippocampus')
    T(0.68, YM - 0.2, 1.05, 0.22, 'M2', size=10.5, font=F_SEMI, color=M2, nm='Trace label M2')
    T(0.68, YM + 0.02, 1.05, 0.2, 'event in window?', size=8.5, color=TEXT3, nm='Trace sub M2')
    # Δt, from the hippocampal IED to the M2 event
    xm = Xz + dt * sx
    yb = 6.43
    g.path([(Xz, yb), (xm, yb)], M2, 1.0, head='triangle', tail='triangle', nm='Delta t bracket')
    T(xm + 0.04, yb - 0.1, 0.4, 0.2, 'Δt', size=9.5, font=F_SEMI, color=M2, nm='Delta t label')
    T(X0, 6.56, X1 - X0, 0.2, 'Δt = t(M2) − t(hippocampus); either sign', size=8.5, color=TEXT2, align='c', nm='Delta t definition')
    # what is measured
    RX = 4.55
    T(RX, 5.2, 1.85, 0.2, 'MEASURED', size=8.5, font=F_SEMI, color=TEXT3, spc=150, nm='Measured head')
    items = ['Share of hippocampal IEDs with an M2 event', 'Latency Δt between the two regions',
             'Sign and consistency of Δt, within and across mice', 'Event rates in each region']
    y = 5.44
    for i, s in enumerate(items):
        nl = wrap_lines(s, F_REG, 9, 1.68)
        g.oval(RX + 0.04, y + 0.075, 0.03, TEXT2, nm='Bullet %d' % (i + 1))
        T(RX + 0.14, y, 1.71, nl * 0.155 + 0.02, s, size=9, color=TEXT, nm='Measure %d' % (i + 1))
        y += nl * 0.155 + 0.08

    # ---- panel 4: the possible answers (schematic distributions)
    Dp = (6.7, 4.82, 6.13, 2.0)
    g.rect(*Dp, fill=CARD, line=CARD_LN, r=0.14, nm='Card 4')
    tag(Dp[0] + 0.18, Dp[1] + 0.13, '4', 'WHO FIRES FIRST? THREE POSSIBLE ANSWERS', 4.6)
    T(Dp[0] + Dp[2] - 1.48, Dp[1] + 0.15, 1.3, 0.2, 'schematic, not data', size=8.5, color=TEXT3, align='r',
      nm='Schematic note')
    cw, gap = 1.79, 0.2
    cols = [('Hippocampus leads', HIP, [(+0.42, 1.0, HIP)], 'Δt > 0',
             'Points to the dentate gate: its SST/PV brakes fail first'),
            ('M2 leads', M2, [(-0.42, 1.0, M2)], 'Δt < 0',
             'Points to the cortex, as the frontal-lobe picture of KCNT1 predicts'),
            ('Mixed or variable', TEXT, [(-0.45, 0.62, M2), (+0.45, 0.62, HIP)], 'either',
             'Either region can start it: a network fault, as migrating seizures suggest')]
    for i, (ttl, col, lobes, sign, imp) in enumerate(cols):
        x = Dp[0] + 0.18 + i * (cw + gap)
        ax_y, top = 5.86, 5.26
        cx = x + cw / 2
        g.path([(x, ax_y), (x + cw, ax_y)], TEXT3, 0.75, nm='Axis %d' % i)
        g.path([(cx, top - 0.02), (cx, ax_y + 0.04)], TEXT3, 0.75, dash=MSO_LINE_DASH_STYLE.DASH, nm='Zero %d' % i)
        for (mu, hgt, lc) in lobes:
            u = np.linspace(-1, 1, 90)
            d = hgt * np.exp(-0.5 * ((u - mu) / 0.2) ** 2)
            pts = [(cx + uu * cw / 2, ax_y - dd * (ax_y - top - 0.04)) for uu, dd in zip(u, d)]
            g.path(pts + [(x + cw, ax_y), (x, ax_y)], None, fill=lc, fill_a=0.22, closed=True, nm='Density fill %d' % i)
            g.path(pts, lc, 1.5, nm='Density %d' % i)
        T(cx - 0.15, ax_y + 0.02, 0.3, 0.16, '0', size=8, color=TEXT3, align='c', nm='Zero label %d' % i)
        for (mu, hgt, lc) in lobes:
            T(cx + mu * cw / 2 - 0.3, ax_y + 0.02, 0.6, 0.16, 'Δt > 0' if mu > 0 else 'Δt < 0', size=8, color=lc, align='c', nm='Sign %d' % i)
        T(x, 6.08, cw, 0.22, ttl, size=10.5, font=F_SEMI, color=col, nm='Answer %d' % i)
        T(x, 6.3, cw, 0.48, imp, size=8.5, color=TEXT2, nm='Meaning %d' % i, line=1.0)

    # ---- footer: why it matters
    T(0.5, 6.97, 12.33, 0.3, [('Why it matters   ', {'font': F_SEMI, 'color': M2}),
                              ('Knowing which region starts it tells us where to aim early treatment: the cortex or the hippocampus.',
                               {'color': TEXT})], size=12, nm='Why it matters')

    g.s.notes_slide.notes_text_frame.text = (
        'Graphical abstract: temporal relationship between hippocampal and M2 IEDs in KCNT1 gain-of-function mice.\n'
        'Panel 1: 3D brain from the Allen Mouse Brain Atlas (CCFv3) through Seahorse; M2 (MOs) and the entorhinal cortex '
        'outlined from the atlas labels. Probe sites are illustrative: hippocampus at the lab\'s site (CCF AP 7200, ML 7100 um), '
        'M2 near AP +1.7, ML 0.7 mm from bregma.\n'
        'Panel 2: the hippocampal loop as anatomy books draw it (the seizure film\'s map). Rose = the hippocampus fires first '
        '(out through subiculum and deep EC); ember = M2 fires first (in through upper EC and the perforant path).\n'
        'Panels 3 and 4: schematic traces and latency distributions, not data. Results are reported as the distribution of '
        'latencies (hippocampus-leading, M2-leading, or mixed), not as a single directional claim.')
    g.save(out)
    bad = [(nm, n, round(need, 2), round(h, 2)) for nm, n, need, h in FIT if need > h + 0.02]
    for b in bad:
        print('TEXT MAY OVERFLOW:', b)
    print('wrote', out, '(%d text boxes checked, %d tight)' % (len(FIT), len(bad)))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(ROOT, 'KCNT1_M2_Graphical_Abstract.pptx'))
    a = ap.parse_args()
    build(a.out)
