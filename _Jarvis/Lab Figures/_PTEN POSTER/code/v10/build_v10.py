"""PTEN poster v10 (2026-11-30): Rain's PTEN_poster_v9_Rain_comments.pptx (her and Jeremy's comments, her speaker notes)
with the 11-30 meeting (PTEN NOTES 3.txt) and every comment answered. Edited at the XML level, as v9 (build_v9.Slide).

  Header and section bands thinner, as on the KCNT1 poster (Finalizing v5: header 2.8 in, bands 0.78 in, 38 pt)
  Introduction B redrawn (fig_intro10.py); Theta A with a border round each CSD; Behavior E says which phase and condition
  Figure 6: A-B per-animal brackets and dots that never overlap; H with DS per minute; J one y scale; F, G, J, K 'Supra' /
  'Infra' for 'Upper' / 'Lower'; L as violins (fig_ds10.py)
  Legends: untouched (Rain is rewriting them). Speaker notes: Rain's kept, a short v10 list added below them.
  The freed height goes to the panels that grew: Introduction B, Methods figures, Theta D-E, Behavior H-M, Figure 6 L.

  python build_v10.py RAIN_V9_WITH_COMMENTS.pptx OUT.pptx"""
import os
import shutil
import sys
import tempfile
import zipfile
from xml.sax.saxutils import escape

from lxml import etree

import build_v9 as B9
from build_v9 import NS, Slide, pic_wh, log, LOG

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
B9.OUT = OUT
BAND_OLD, BAND = 1.15, 0.78
HEAD_SZ = 38


TRIM = {"T_rasters.png", "X_spectra.png", "DS_gain.png", "DS_rates.png", "X_vs_wt.png", "DS_cont.png"}   # v6 placed these trimmed


def fig(n):
    """the figure file; the ones v6 placed cropped to their ink are cropped the same way (pad 6 px), so they keep their size."""
    p = os.path.join(OUT, n)
    if n not in TRIM:
        return p
    import numpy as np
    from PIL import Image
    im = Image.open(p)
    a = np.asarray(im.convert("RGB"))
    ys, xs = np.where((a < 246).any(axis=2))
    pad = 6
    box = (max(xs.min() - pad, 0), max(ys.min() - pad, 0), min(xs.max() + pad + 1, a.shape[1]), min(ys.max() + pad + 1, a.shape[0]))
    d = os.path.join(OUT, "trimmed")
    os.makedirs(d, exist_ok=True)
    q = os.path.join(d, n)
    im.crop(box).save(q, dpi=(300, 300))
    return q


# card id -> (band id, heading id)
CARDS = {201: (202, 203), 206: (207, 208), 218: (219, 220), 272: (273, 274), 241: (242, 243), 286: (287, 288),
         310: (311, 312), 314: (315, 316)}


def members(S, cid, boxes):
    """the shapes that sit inside a card (by their v9 boxes), not the card's own band and heading."""
    cx, cy, cw, ch = boxes[cid]
    out = []
    for sid, b in boxes.items():
        if sid == cid or sid in CARDS[cid] or b is None:
            continue
        x, y, w, h = b
        mx, my = x + w / 2, y + h / 2
        if cx - 0.05 <= mx <= cx + cw + 0.05 and cy + 0.5 < my <= cy + ch + 0.05 and not (sid in CARDS):
            out.append(sid)
    return out


def move_card(S, cid, new_top, boxes, extra=0.0):
    """card, band and heading to new_top (band thinner); every member up by the same amount plus the band saving.
    Returns the shift applied to the members."""
    x, y, w, h = boxes[cid]
    band, head = CARDS[cid]
    d = new_top - y
    S.place(cid, y=new_top, h=h - (BAND_OLD - BAND) + extra)
    S.place(band, y=new_top, h=BAND)
    S.place(head, y=new_top, h=BAND)
    for r in S.el(head).iter("{%s}rPr" % NS["a"]):
        r.set("sz", str(HEAD_SZ * 100))
    dm = d - (BAND_OLD - BAND)
    for sid in members(S, cid, boxes):
        S.shift(sid, dm)
    return dm


def header(S):
    S.place(2, h=2.8)
    S.place(6, y=0.12, h=1.6)
    S.place(7, y=1.74, h=0.42)
    S.place(8, y=2.22, h=0.36)
    for sid, y, h in ((3, 0.16, 1.12), (4, 1.38, 1.22)):
        x, y0, w, h0 = S.box(sid)
        S.place(sid, y=y, w=w * h / h0, h=h)
    x, y0, w, h0 = S.box(5)
    S.place(5, y=(2.8 - h0) / 2)


def scale_pic(S, sid, h, x=None, y=None):
    x0, y0, w0, h0 = S.box(sid)
    S.place(sid, x=x if x is not None else x0, y=y if y is not None else y0, w=w0 * h / h0, h=h)


def build(S):
    boxes = {int(k): None for k in []}
    for e in S.sp:
        nv = e.find(".//p:cNvPr", NS)
        if nv is not None and e.find(".//a:xfrm", NS) is not None:
            try:
                boxes[int(nv.get("id"))] = S.box(nv.get("id"))
            except Exception:  # noqa: BLE001
                pass
    header(S)
    TOP = 3.14

    # ------------------------------------------------------------------ column 1: Introduction, Methods, Isolating biomarkers
    move_card(S, 201, TOP, boxes)
    # the figure row a little taller for the redrawn B (it gained CA1's and CA3's cells and three projections)
    fy = S.box(209)[1]
    fh = 3.62
    for sid in (209, 28):
        scale_pic(S, sid, fh)
    wb, _ = pic_wh(fig("I_dg10.png"), h=fh)
    wa, wc = S.box(209)[2], S.box(28)[2]
    gap = (14.2 - wa - wb - wc) / 2
    S.place(209, x=0.9, y=fy)
    S.replace_pic(402, fig("I_dg10.png"), 0.9 + wa + gap, fy, h=fh)
    S.place(28, x=0.9 + wa + gap + wb + gap, y=fy)
    grow = fh - boxes[209][3]
    letters_intro = [sid for sid in members(S, 201, boxes) if (S.el(sid).find(".//p:cNvPr", NS).get("name") or "").startswith("Panel ")]
    for sid, pic in zip(sorted(letters_intro, key=lambda i: boxes[i][0]), (209, 402, 28)):
        S.place(sid, x=S.box(pic)[0] - 0.36, y=fy - 0.08)
    for sid in members(S, 201, boxes):
        if boxes[sid][1] > boxes[209][1] + boxes[209][3]:            # the legend under the row
            S.shift(sid, grow)
    S.place(201, h=S.box(201)[3] + grow)
    intro_end = S.box(201)[1] + S.box(201)[3]

    m_top = intro_end + 0.45
    move_card(S, 206, m_top, boxes)
    # Methods figures back to full size (v9 had shrunk them by 0.904 to fit)
    k = 1 / 0.904
    row = (30, 213, 211)
    rt = min(S.box(s)[1] for s in row)
    x0 = 0.9
    widths = [S.box(s)[2] * k for s in row]
    off = (14.2 - sum(widths) - 2 * 0.5) / 2
    xx = 0.9 + off
    for sid, lid in zip(row, (212, 214, 216)):
        x, y, w, h = S.box(sid)
        S.place(sid, x=xx, y=rt + (y - rt) * k, w=w * k, h=h * k)
        S.place(lid, x=xx - 0.36, y=rt + (y - rt) * k - 0.08)
        xx += w * k + 0.5
    rgrow = max(S.box(s)[1] + S.box(s)[3] for s in row) - (rt + max(boxes[s][3] + boxes[s][1] - boxes[30][1] for s in row))
    S.shift(217, rgrow)
    S.place(206, h=S.box(206)[3] + rgrow)
    meth_end = S.box(206)[1] + S.box(206)[3]

    b_top = meth_end + 0.45
    dm = move_card(S, 218, b_top, boxes)
    # the biomarkers card runs to the bottom; its rows spread a little into the room left
    content_end = max(S.box(s)[1] + S.box(s)[3] for s in (238, 240))
    room = 35.5 - 0.2 - content_end
    rows = [(221,), (222, 223, 224, 225, 226, 227, 228, 229, 230, 231, 232, 233), (234, 235, 236, 237), (238, 239, 240)]
    step = max(min(room / len(rows), 0.3), 0)
    for k_, ids in enumerate(rows):
        for sid in ids:
            S.shift(sid, step * (k_ + 1))
    S.place(218, h=35.5 - b_top)
    log("Column 1: Introduction to %.2f, Methods to %.2f, Biomarkers %.2f-35.50 (rows spread %.2f)" % (intro_end, meth_end, b_top, step))

    # ------------------------------------------------------------------ column 2: Theta, then Behavior
    move_card(S, 272, TOP, boxes)
    S.replace_pic(275, fig("T_rasters.png"), S.box(275)[0], S.box(275)[1], w=S.box(275)[2])
    # D and E taller
    yd = S.box(411)[1] if False else None
    de = [sid for sid in members(S, 272, boxes) if boxes[sid][1] > boxes[283][1] - 0.2 and boxes[sid][1] < boxes[283][1] + 0.3]
    old_h = boxes[283][3]
    new_h = 3.75
    ytop = S.box(283)[1]
    pics = [sid for sid in de if S.el(sid).find(".//a:blip", NS) is not None]
    letters = [sid for sid in de if sid not in pics]
    total_w = sum(S.box(s)[2] * new_h / S.box(s)[3] for s in pics) + 0.75
    xx = 16.35 + (14.75 - total_w) / 2
    for sid in sorted(pics, key=lambda i: boxes[i][0]):
        w = S.box(sid)[2] * new_h / S.box(sid)[3]
        S.place(sid, x=xx, y=ytop, w=w, h=new_h)
        lt = min(letters, key=lambda l: abs(boxes[l][0] + 0.36 - boxes[sid][0]))
        S.place(lt, x=xx - 0.36, y=ytop - 0.08)
        xx += w + 0.75
    S.shift(285, new_h - old_h)
    S.place(272, h=S.box(272)[3] + (new_h - old_h))
    theta_end = S.box(272)[1] + S.box(272)[3]

    bh_top = theta_end + 0.45
    move_card(S, 241, bh_top, boxes)
    S.replace_pic(255, fig("B_oldplace.png"), S.box(255)[0], S.box(255)[1], h=S.box(255)[3])
    # rows 3-4 (H, I, K, L, M on the left; J on the right) grow into the room left
    leg_end = S.box(271)[1] + S.box(271)[3]
    room = 35.5 - 0.14 - leg_end
    g = max(room, 0) * 0.92
    rows34 = [261, 262, 263, 264]                                      # H, I and letters
    klm = [sid for sid in members(S, 241, boxes) if boxes[sid][1] > boxes[261][1] + boxes[261][3] and sid != 271]
    jj = [sid for sid in members(S, 241, boxes) if boxes[sid][0] > 23 and boxes[sid][1] >= boxes[261][1] - 0.15 and sid not in klm + rows34
          and sid != 271]
    y3 = S.box(261)[1]
    h_hi = S.box(261)[3]
    f = 1.0                                                           # J is as wide as it can be: rows 3-4 keep their size
    # H, I
    xh = 16.35
    for pic, lt in ((261, 262), (263, 264)):
        x, y, w, h = S.box(pic)
        S.place(pic, x=xh, y=y3, w=w * f, h=h * f)
        S.place(lt, x=xh - 0.36, y=y3 - 0.08)
        xh += w * f + 0.22
    y4 = y3 + h_hi * f + 0.26
    klm_pics = sorted([s for s in klm if S.el(s).find(".//a:blip", NS) is not None], key=lambda i: boxes[i][0])
    klm_lets = [s for s in klm if s not in klm_pics]
    hk = S.box(klm_pics[0])[3] * f
    J = [s for s in jj if S.el(s).find(".//a:blip", NS) is not None][0]
    Jl = [s for s in jj if s != J][0]
    hJ = y4 + hk - y3
    wJ = S.box(J)[2] * hJ / S.box(J)[3]
    xJ = 31.1 - wJ
    S.place(J, x=xJ, y=y3, w=wJ, h=hJ)
    S.place(Jl, x=xJ - 0.36, y=y3 - 0.08)
    room_x = xJ - 0.3 - 16.35
    ws = [S.box(s)[2] * hk / S.box(s)[3] for s in klm_pics]
    gk = (room_x - sum(ws)) / 2
    xk = 16.35
    for sid, w in zip(klm_pics, ws):
        S.place(sid, x=xk, y=y4, w=w, h=hk)
        lt = min(klm_lets, key=lambda l: abs(boxes[l][0] + 0.36 - boxes[sid][0]))
        S.place(lt, x=xk - 0.36, y=y4 - 0.08)
        xk += w + gk
    S.place(271, y=y4 + hk + 0.18)
    # the room left goes into the gaps: above C-G, above rows 3-4, above the legend
    leg_end = S.box(271)[1] + S.box(271)[3]
    sp = max(35.5 - 0.16 - leg_end, 0) / 3
    cg = [sid for sid in members(S, 241, boxes) if boxes[sid][1] > boxes[245][1] + boxes[245][3] - 0.2 and boxes[sid][1] < boxes[261][1] - 0.2]
    for sid in cg:
        S.shift(sid, sp)
    for sid in rows34 + klm + jj:
        S.shift(sid, 2 * sp)
    S.shift(271, 3 * sp)
    S.place(241, h=35.5 - bh_top)
    log("Column 2: Theta to %.2f, Behavior %.2f-35.50; rows 3-4 scaled x%.2f (J %.2f x %.2f), legend from %.2f"
        % (theta_end, bh_top, f, wJ, hJ, y4 + hk + 0.18))

    # ------------------------------------------------------------------ column 3: Figure 6, Discussion, References
    dm6 = move_card(S, 286, TOP, boxes)
    for sid, name in ((289, "DS_ab10.png"), (302, "DS_rates.png"), (305, "X_vs_wt.png"), (298, "X_spectra.png"), (300, "DS_gain.png"),
                      (307, "DS_cont.png")):
        x, y, w, h = S.box(sid)
        S.replace_pic(sid, fig(name), x, y, w=w)
    # L as violins: bigger, beside the legend
    lid = [s for s in members(S, 286, boxes) if (S.el(s).find(".//p:cNvPr", NS).get("name") or "") in ("DS_cno.png",)][0]
    llet = min([s for s in members(S, 286, boxes) if (S.el(s).find(".//p:cNvPr", NS).get("name") or "") == "Panel L"],
               key=lambda l: abs(boxes[l][1] - boxes[lid][1]))
    yL = S.box(lid)[1]
    wL, hL = pic_wh(fig("DS_cno10.png"), h=3.75)
    xL = 47.1 - wL
    S.replace_pic(lid, fig("DS_cno10.png"), xL, yL, h=3.75)
    S.place(llet, x=xL - 0.36, y=yL - 0.08)
    leg_w = xL - 0.35 - 32.35
    leg_h = 4.8
    S.place(309, x=32.35, y=yL, w=leg_w, h=leg_h)
    ds_end = max(yL + leg_h, yL + hL) + 0.15
    S.place(286, h=ds_end - TOP)
    d_top = ds_end + 0.45
    for cid in (310, 314):
        move_card(S, cid, d_top, boxes)
        S.place(cid, h=33.65 - d_top)
    for sid in (313, 317):
        S.place(sid, h=33.65 - S.box(sid)[1] - 0.25)
    log("Column 3: Figure 6 to %.2f (L %.2f x %.2f, legend %.2f wide), Discussion/References %.2f-33.65" % (ds_end, wL, hL, leg_w, d_top))
    # panel letters on top
    for e in list(S.sp):
        nv = e.find(".//p:cNvPr", NS)
        if nv is not None and (nv.get("name") or "").startswith("Panel "):
            S.sp.remove(e)
            S.sp.append(e)


V10_NOTES = [
    "v10 (built 11-30 from these notes, the meeting and the comments; the comments are answered in "
    "PTEN_v10_figure_readout.pdf and removed):",
    "- IED-/IED+ story kept everywhere; Figure 6 A-B brackets are per animal, the spike-level results are in the readout.",
    "- Legends not touched.",
    "- 'Upper/Lower' MML/OML renamed 'Supra/Infra' in Figure 6 F, G, J, K (labels only).",
    "- The readout PDF (figure history v7 to v10, options for v11, spike vs mouse branching) is next to the poster.",
]


def notes_append(d):
    path = os.path.join(d, "ppt", "notesSlides", "notesSlide1.xml")
    t = etree.parse(path)
    for sp in t.getroot().iter("{%s}sp" % NS["p"]):
        ph = sp.find(".//p:ph", NS)
        if ph is not None and ph.get("type") == "body":
            body = sp.find(".//p:txBody", NS)
            body.append(etree.fromstring('<a:p xmlns:a="%s"><a:endParaRPr lang="en-US"/></a:p>' % NS["a"]))
            for k, para in enumerate(V10_NOTES):
                body.append(etree.fromstring('<a:p xmlns:a="%s"><a:r><a:rPr lang="en-US" b="%d" dirty="0"/><a:t>%s</a:t></a:r></a:p>'
                                             % (NS["a"], 1 if k == 0 else 0, escape(para))))
    t.write(path, xml_declaration=True, encoding="UTF-8", standalone=True)


def main(src, dst):
    if os.path.abspath(src) == os.path.abspath(dst):
        raise SystemExit("refusing to overwrite the source deck")
    d = tempfile.mkdtemp(prefix="pten_v10_")
    with zipfile.ZipFile(src) as z:
        z.extractall(d)
    S = Slide(d)
    S.nmedia = 100                                     # v10's media names after v9's
    build(S)
    B9.drop_comments(d, S)
    B9.prune_media(d, S)
    S.save()
    notes_append(d)
    if os.path.exists(dst):
        os.remove(dst)
    with zipfile.ZipFile(src) as zin:
        order = [i.filename for i in zin.infolist()]
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        written = set()
        for name in order:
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
    with open(os.path.join(OUT, "build_v10_log.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(LOG) + "\n")
    print("wrote", dst)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
