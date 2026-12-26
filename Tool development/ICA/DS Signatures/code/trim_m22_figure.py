"""m22 trim, shown like OldVsNew: every event's CSD at the peak sorted by type + mean profile per type.

  python trim_m22_figure.py  -> out/m22_Trim.pdf (page 1 these panels, page 2 the trim curves page), out/m22_Trim.png
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
import numpy as np  # noqa: E402
import fitz  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402
from sig5_figure import panel_pair  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, OUT = os.path.join(ROOT, "data"), os.path.join(ROOT, "out")
TR = json.load(open(os.path.join(D, "trim_m22.json")))
DX = json.load(open(os.path.join(D, "dsx1.json")))["out"]["m22"]
r = C.R["m22"]
n = r.n
X = C.dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows))
rows = C.dentate_rows(r)
vmax = np.nanpercentile(np.abs(X[:, rows]), 98)
depth = np.zeros(n)          # sort within type: deepest dentate sink first
depth[:] = -X[:, rows].min(axis=1)


def trimmed(nm):
    t = np.full(n, 3)
    t[TR[nm]["ds1_events"]] = 1
    kept2 = np.setdiff1d(np.arange(n), TR[nm]["dropped_events"] + TR[nm]["ds1_events"])
    t[kept2] = 2
    return t


dsx = np.full(n, 2); dsx[DX["dsx_events"]] = 3
final = np.full(n, 2); final[[215, 202]] = 1
PANELS = [
    (np.asarray(C.old_types(r), int), "Old types (battery)"),
    (np.asarray(np.load(os.path.join(D, "sig8.npz"))["types|raw|m22"], int), "ICA"),
    (np.asarray(np.load(os.path.join(D, "ev4_mua_m26+m61_s30.npz"))["tB|m22"], int), "ICA + Kilosort"),
    (dsx, "Templates: green = the 11 DSX"),
    (trimmed("ICA DS1"), "Trimmed to 0.80 from ICA: green = 200 thrown away"),
    (trimmed("cells quiet (z < -1.5)"), "Trimmed to 0.80 from quiet cells: green = 215 thrown away"),
    (final, "Call: 215 and 202 DS1, the rest DS2"),
]
FH = 4.0 * 4 + 1.4
fig = plt.figure(figsize=(17, FH))
fig.suptitle("m22, every event at the peak, seven ways: no typing gives a clean DS1 group without throwing away "
             "nearly all the events", fontsize=13, fontweight="bold", x=0.01, ha="left")
gs = fig.add_gridspec(4, 2, hspace=0.6, wspace=0.12, left=0.07, right=0.985, top=1 - 1.1 / FH, bottom=0.03)
for i, (t, ttl) in enumerate(PANELS):
    g = gs[i // 2, i % 2].subgridspec(1, 2, width_ratios=[2.2, 1], wspace=0.08)
    panel_pair(fig, g, r, t, depth, "m22  " + ttl, vmax, show=True)
fig.savefig(os.path.join(OUT, "m22_Trim.png"), dpi=100)
tmp = os.path.join(OUT, "_m22_panels.pdf")
fig.savefig(tmp)
plt.close(fig)
# page 2: the curves page from m22_Explained (its page 3)
out = fitz.open(tmp)
out.insert_pdf(fitz.open(os.path.join(OUT, "m22_Explained.pdf")), from_page=2, to_page=2)
out.save(os.path.join(OUT, "m22_Trim.pdf"))
out.close()
os.remove(tmp)
print("wrote m22_Trim")
