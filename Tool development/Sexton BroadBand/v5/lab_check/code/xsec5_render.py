# -*- coding: utf-8 -*-
"""Draw the v5 cross-sections with Sexton v4's atlas projection (xsec5.py --render; 2026-12-24).

Composes one page from v4's viewer files, read only and never changed: anatomy.html (the "Atlas projection" panel and
its styles), atlas.js (the 25 um volume, the oblique reslice along the probe, its colors) and results/volume.json
(checked against results/anatomy.json, as v4's render.py checks it). xsec5_viewer.js draws each recording into the
panel; Playwright (Chromium) saves the panel as a PNG, and a JPEG copy for the decks (hitdeck.js ... xsec). Needs the
Python that has Playwright and Pillow (miniconda here).
"""
import json
import sys
import time
from pathlib import Path

CODE = Path(__file__).resolve().parent
SB = Path(__file__).resolve().parents[3]
V4 = SB / "v4"
OUT = Path(r"E:\Sexton Data\v5\lab_check\xsec_v5")
PAGE = OUT / "_viewer_page.html"
WIDTH = 780          # CSS px of the panel: the viewer's own type sizes then read at about 9 pt on a 8 in wide picture
SCALE = 3            # device pixels per CSS px

NAMES = ["Cortex", "White matter", "Alveus", "CA1 oriens", "CA1 pyramidale", "CA1 radiatum", "CA1 lacunosum-moleculare",
         "Upper molecular", "Granule layer", "Hilus", "Lower molecular", "CA3", "CA2", "Subiculum", "Thalamus", "Other"]
CLASSES = ["ctx", "wm", "alv", "ca1so", "ca1sp", "ca1sr", "ca1slm", "ml_up", "gcl", "hil", "ml_lo", "ca3", "ca2", "sub",
           "th", "other"]


def page():
    vol = json.loads((V4 / "results" / "volume.json").read_text(encoding="utf-8"))
    anat = json.loads((V4 / "results" / "anatomy.json").read_text(encoding="utf-8"))
    if vol["atlas"] != anat["sha256"]:
        raise RuntimeError("The viewer volume is from a different atlas")
    payload = json.dumps({"atlas": vol}, separators=(",", ":"), allow_nan=False).replace("<", "\\u003c")
    anatomy = (V4 / "anatomy.html").read_text(encoding="utf-8")
    atlas_js = (V4 / "atlas.js").read_text(encoding="utf-8")
    driver = (CODE / "xsec5_viewer.js").read_text(encoding="utf-8")
    head = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Sexton v5 cross-sections, v4 atlas projection'
            '</title><style>*{box-sizing:border-box}body{margin:0;background:#0f2433;color:#f6fbfb;'
            'font:15px/1.5 "Segoe UI",Arial,sans-serif}</style></head><body>')
    # the deck's panel: the two views only (the entry controls are the viewer's own search; the v5 map sets the line)
    extra = ('<style>#anatomy{width:%dpx}#surgery{display:none}#mapgrid{grid-template-columns:1fr 1fr;gap:22px;'
             'margin-top:8px}.mapview canvas{height:338px}#anatomy summary{pointer-events:none}'
             '#v5key{margin-top:9px;display:flex;flex-direction:column;gap:3px;font-size:11.5px;color:#cfe3e6}'
             '#v5key .row{display:flex;flex-wrap:wrap;gap:2px 12px;align-items:center}'
             '#v5key .row>span{display:inline-flex;align-items:center;gap:5px}'
             '#v5key b{font-weight:600;color:#e8f6f6;margin-right:2px}'
             '#v5key i{display:inline-block;width:11px;height:11px;border-radius:2px}</style>') % WIDTH
    glob = ('<script>"use strict";\nconst $=id=>document.getElementById(id), db=JSON.parse($("data").textContent);\n'
            'const names=%s;\nlet row=0,n=64,s={classes:%s,channels:[],depth:[],layers:[],bad:[],review:[]};\n'
            'const name=k=>names[s.classes.indexOf(k)]||"Unlabeled";\nfunction select(i){}\n') % (
        json.dumps(NAMES), json.dumps(CLASSES))
    html = (head + anatomy + extra + '<script id="data" type="application/json">' + payload + '</script>' + glob +
            atlas_js + '\n</script><script>\n' + driver + '\n</script></body></html>')
    OUT.mkdir(parents=True, exist_ok=True)
    PAGE.write_text(html, encoding="utf-8")
    return PAGE


def jpeg(png):
    """The deck's copy: JPEG at quality 90 without chroma subsampling (a third of the PNG's size; the colored marks
    stay sharp). The PNG is kept beside it."""
    from PIL import Image
    tmp = png.with_suffix(".tmp.jpg")
    with Image.open(png) as im:
        im.convert("RGB").save(tmp, quality=90, subsampling=0, optimize=True)
    tmp.replace(png.with_suffix(".jpg"))


def render(keys):
    from playwright.sync_api import sync_playwright
    p = page()
    todo = [k for k in keys if (OUT / (k + ".json")).exists()]
    missing = sorted(set(keys) - set(todo))
    if missing:
        print("no path summary yet (run --paths):", ", ".join(missing), flush=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        tab = b.new_page(viewport=dict(width=WIDTH + 120, height=900), device_scale_factor=SCALE)
        errs = []
        tab.on("pageerror", lambda e: errs.append(str(e)))
        tab.goto(p.as_uri())
        tab.wait_for_function("typeof drawRecording === 'function'")
        for k in todo:
            rec = json.loads((OUT / (k + ".json")).read_text(encoding="utf-8"))
            res = tab.evaluate("rec => drawRecording(rec)", rec)
            if errs:
                raise RuntimeError("%s: %s" % (k, errs))
            tmp = OUT / (k + ".tmp.png")
            tab.locator("#anatomy").screenshot(path=str(tmp))
            tmp.replace(OUT / (k + ".png"))
            jpeg(OUT / (k + ".png"))
            print(time.strftime("%H:%M:%S"), "%-22s zoom %.2f, layers shown: %s" % (
                k, res["zoom"], ", ".join(NAMES[i] for i in sorted(res["seen"]))), flush=True)
        b.close()


if __name__ == "__main__":
    render(sys.argv[1].split(","))
