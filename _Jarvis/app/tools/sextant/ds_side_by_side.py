"""Side by side, one page a recording: the DS1/DS2 report's final optimized
separation and Sextant's probe on its Seahorse section.

    python tools/sextant/ds_side_by_side.py <shots folder>

Left: the row the DS1/DS2 quality check marked "FINAL OPTIMIZED SEPARATION"
(Lab Figures/Archive/2026-11-23_DS_PTEN_112326/round11/quality_check/<n>_<mouse>_<group>.png;
when rows 1 and 2 tie, row 1 -- they are the same classifier). Right: the
Seahorse slice at Sextant's "layers on each contact" stop, shot by
tools/ui_shots.py into <shots folder>/slice_<mouse>_<gid>@WxH.png.
Written to Lab Figures/Sextant_112826/Sextant_probe_vs_DS1_DS2.pdf (asked
2026-11-28).
"""
import glob
import json
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, APP)

JARVIS = os.path.dirname(APP)
QC = os.path.join(JARVIS, "Lab Figures", "Archive", "2026-11-23_DS_PTEN_112326", "round11", "quality_check")
OUT_DIR = os.path.join(JARVIS, "Lab Figures", "Sextant_112826")
WEB = os.path.join(APP, "web", "seahorse", "sextant")
ROWS = [(650, 1240), (1240, 1830), (1830, 2420)]       # rows 1-3 of a report page (px)
GREEN = ((0, 70), (110, 160), (50, 110))                # the "FINAL OPTIMIZED SEPARATION" label


def font(size, bold=False):
    for name in (("segoeuib.ttf" if bold else "segoeui.ttf"), "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def best_row(img):
    a = np.asarray(img.convert("RGB")).astype(int)
    g = ((a[:, :, 0] >= GREEN[0][0]) & (a[:, :, 0] < GREEN[0][1]) & (a[:, :, 1] >= GREEN[1][0]) &
         (a[:, :, 1] < GREEN[1][1]) & (a[:, :, 2] >= GREEN[2][0]) & (a[:, :, 2] < GREEN[2][1]))
    for i, (y0, y1) in enumerate(ROWS):
        if g[y0:y0 + 60, 1000:].sum() > 400:
            return i, img.crop((0, y0, img.width, y1 - 6)), True
    # no row marked: with DS3 out a type kept under 5 events (m21). Row 3 is
    # the one optimized for the separation index, so the best as classified
    t = np.asarray(img.convert("L"))[ROWS[2][0]:ROWS[2][1], :].mean()
    if t < 250:
        y0, y1 = ROWS[2]
        return 2, img.crop((0, y0, img.width, y1 - 6)), False
    return None, img.crop((0, 0, img.width, 650)), False     # nothing classified: the mean DS (panel a)


def runs(layers):
    out = []
    for k in layers:
        if out and out[-1][0] == k:
            out[-1][1] += 1
        else:
            out.append([k, 1])
    return out


def main(shots):
    from backend.sextant.cohort import COHORT
    os.makedirs(OUT_DIR, exist_ok=True)
    pages = []
    F_T, F_S, F_C = font(34, True), font(22), font(20)
    for n, (mouse, group, gid) in enumerate(COHORT, start=1):
        qc = [p for p in glob.glob(os.path.join(QC, "*_%s_*.png" % mouse))
              if os.path.basename(p).split("_")[1] == mouse]
        shot = glob.glob(os.path.join(shots, "slice_%s_%s@*.png" % (mouse, gid)))
        if not qc or not shot:
            print("skipped", mouse, "(report page or slice shot missing)")
            continue
        rep = Image.open(qc[0]).convert("RGB")
        ri, left, marked = best_row(rep)
        sl = Image.open(shot[0]).convert("RGB")
        W, H = sl.size
        k = W / 1600.0
        right = sl.crop((int(190 * k), int(110 * k), int(1170 * k), int(690 * k)))
        h = left.height
        right = right.resize((int(right.width * h / right.height), h), Image.LANCZOS)
        d = json.load(open(os.path.join(WEB, gid + ".json"), encoding="utf-8"))
        a = d["answer"]
        lm = {l["key"]: l for l in d["landmarks"]}
        pad, top, bottom = 40, 120, 150
        page = Image.new("RGB", (pad + left.width + 30 + right.width + pad, top + h + bottom), "white")
        page.paste(left, (pad, top))
        page.paste(right, (pad + left.width + 30, top))
        g = ImageDraw.Draw(page)
        grp = "control" if group == "CTL" else "PTEN"
        g.text((pad, 28), "%s  %s  %s hemisphere" % (mouse, grp, {"L": "left", "R": "right"}.get(d["side"], "side unknown")), font=F_T, fill=(20, 20, 20))
        g.text((pad, 78), ("DS1/DS2: the final optimized separation (row %d of the quality check)" % (ri + 1)) if ri is not None and marked
               else ("DS1/DS2: row 3, optimized for the separation index (no row marked final: with DS3 out a type keeps under 5 events)"
                     if ri is not None else "DS1/DS2: too few dentate spikes to classify (the mean DS shown)"), font=F_S, fill=(70, 70, 70))
        g.text((pad + left.width + 30, 78), "Sextant: the probe on its section (Seahorse), the atlas layer under each contact",
               font=F_S, fill=(70, 70, 70))
        hil = sum(1 for x in a["layers"] if x == "hil")
        gc = ""
        if "gc_a" in lm:
            gc = ("; the DS current returns in one band (no hilus resolved)" if lm["gc_a"].get("one") else
                  "; DS current returns in two bands %d µm apart (granule layers, hilus between)"
                  % round(20 * (lm["gc_b"]["x"] - lm["gc_a"]["x"])))
        st = a.get("stretch") or {}
        lines = [
            "Entry AP %.2f mm, ML %.2f mm from bregma; contact 1 %.2f mm deep; tilt %.1f° side, %.1f° front-back; size %.2f%s."
            % (a["entry"]["ap"], abs(a["entry"]["ml"]), a["depth_um"]["contact1"] / 1000.0, a["tilt_ml"], a["tilt_ap"], a["scale"],
               ("; dentate ×%.2f (%s)" % (st["k"], "outside the controls' range" if st.get("outside") else "within the controls' range")) if st.get("k") else ""),
            "Hilus under %d contact%s%s. Layers down the shank: %s" % (
                hil, "" if hil == 1 else "s", gc,
                ", ".join("%s %d" % ((k or "outside").upper(), c) for k, c in runs(a["layers"]))),
        ]
        y = top + h + 22
        for ln in lines:
            # wrap at the page width, never cut
            words, cur = ln.split(" "), ""
            for w in words:
                t = (cur + " " + w).strip()
                if g.textlength(t, font=F_C) > page.width - 2 * pad:
                    g.text((pad, y), cur, font=F_C, fill=(40, 40, 40)); y += 28; cur = w
                else:
                    cur = t
            g.text((pad, y), cur, font=F_C, fill=(40, 40, 40)); y += 34
        if y > page.height - 10:
            big = Image.new("RGB", (page.width, y + 20), "white"); big.paste(page, (0, 0)); page = big
        pages.append(page)
        print("page", n, mouse, "row", (ri + 1) if ri is not None else "-")
    # one width for every page
    Wmax = max(p.width for p in pages)
    pages = [p if p.width == Wmax else _widen(p, Wmax) for p in pages]
    out = os.path.join(OUT_DIR, "Sextant_probe_vs_DS1_DS2.pdf")
    pages[0].save(out, "PDF", resolution=150.0, save_all=True, append_images=pages[1:])
    print("wrote", out, os.path.getsize(out), "bytes,", len(pages), "pages")


def _widen(p, W):
    q = Image.new("RGB", (W, p.height), "white")
    q.paste(p, (0, 0))
    return q


if __name__ == "__main__":
    main(sys.argv[1])
