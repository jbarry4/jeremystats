"""PTEN CNO supplement: the pages merged into one PDF (vector), in order. Needs PyMuPDF.

  python c10_package.py
"""
import glob
import os

import fitz

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pages = sorted(glob.glob(os.path.join(ROOT, "pages", "0*.pdf")))
out = fitz.open()
for p in pages:
    with fitz.open(p) as d:
        out.insert_pdf(d)
dst = os.path.join(ROOT, "PTEN_CNO_Menu_112926.pdf")
out.save(dst, garbage=3, deflate=True)
print("merged", len(pages), "pages ->", dst)
