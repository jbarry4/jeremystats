"""Contact sheets of the review images for sorting by eye: 20 per sheet (4 x 5), each stamped with its id and numbers.

  python sheets.py <review folder> <out folder> [lab]
"""
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

REV, OUT = sys.argv[1], sys.argv[2]
only = sys.argv[3] if len(sys.argv) > 3 else None
os.makedirs(OUT, exist_ok=True)
cards = json.load(open(os.path.join(REV, "cards_raw.json")))
try:
    FONT = ImageFont.truetype("arial.ttf", 15)
except OSError:
    FONT = ImageFont.load_default()
TW, TH = 520, 238
for lab in sorted({c["lab"] for c in cards}):
    if only and lab != only:
        continue
    cs = sorted([c for c in cards if c["lab"] == lab], key=lambda c: -c["score"])
    for s in range(0, len(cs), 20):
        part = cs[s:s + 20]
        sheet = Image.new("RGB", (TW * 4, (TH + 22) * 5), "white")
        d = ImageDraw.Draw(sheet)
        for k, c in enumerate(part):
            im = Image.open(os.path.join(REV, c["img"])).convert("RGB").resize((TW, TH))
            x, y = (k % 4) * TW, (k // 4) * (TH + 22)
            sheet.paste(im, (x, y + 22))
            d.text((x + 4, y + 3), "%s  %s%s  amp %.0f  hf %.1f  hw %.1f  sc %.1f" % (
                c["id"], "SCAN " if c["source"] == "scan" else "", (c.get("rc_class") or "")[:3], c["amp"], c["hf_db"], c["hw"], c["score"]),
                fill="black", font=FONT)
        sheet.save(os.path.join(OUT, "%s_%02d.png" % (lab, s // 20)))
    print(lab, len(cs))
