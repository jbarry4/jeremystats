"""PIPE 8. Deck figures for the final-report workflow (12-14).

  python pipe8_deck_figs.py
    -> %LOCALAPPDATA%/Jarvis/deckbuild/figs/report_m59.png   m59's page of out/Final_Report_DS1_DS2.pdf
    -> %LOCALAPPDATA%/Jarvis/deckbuild/figs/conc.png         final types as they are vs. sinks concentrated (m26, m6)
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pipe2_figures as F  # noqa: E402
import sigcommon as C  # noqa: E402
from pipe6_conc_pages import sharpen  # noqa: E402

import fitz  # noqa: E402
doc = fitz.open(os.path.join(F.OUT, "Final_Report_DS1_DS2.pdf"))
doc[1 + F.LABS.index("m59")].get_pixmap(dpi=160).save(os.path.join(F.FIG, "report_m59.png"))

fig, axs = plt.subplots(1, 8, figsize=(14, 4.8), gridspec_kw=dict(width_ratios=[2, 1] * 4, wspace=0.55))
for j, lab in enumerate(("m26", "m6")):
    r, raw, cor, a_raw, a_cor, typs = F.data(lab)
    rows = C.dentate_rows(r)
    t = typs[4]
    vmax = np.nanpercentile(np.abs(raw[:, rows]), 98)
    score = F.PP["c1|" + lab] - F.PP["c2|" + lab]
    pos = -np.nansum(F.S8["P|raw|" + lab], axis=1)
    lim = max(np.abs(cor[t == k][:, rows].mean(0)).max() for k in (1, 2) if (t == k).any())
    for k, (X, sc, nm) in enumerate(((cor, score, "as it is"), (sharpen(cor), pos, "concentrated"))):
        a, b = axs[4 * j + 2 * k], axs[4 * j + 2 * k + 1]
        F.heat(a, r, X, t, sc, vmax, rows, show=(k == 0), final=True)
        F.profile(b, r, X, t, rows, lim)
        a.set_title("%s, %s" % (lab, nm), loc="left", fontsize=10, fontweight="bold", pad=20)
fig.savefig(os.path.join(F.FIG, "conc.png"), dpi=200, bbox_inches="tight", pad_inches=0.35)
print("ok")
