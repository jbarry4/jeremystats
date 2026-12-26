"""SIG 10. The deep quality check's sink panel ("DS1, DS2 without DS3"), three ways in every control:
  1  before: the battery's old types (its winner; m21 its best classifier), raw profiles
  2  after ICA: sig8's types (each recording's own ICA DS1 / DS2 generators seed the split of sink positions), raw profiles
  3  after ICA with the depth de-blur: sig8's de-blurred types, and every event's CSD tapered in depth around its own
     deepest sink on each blade, w = exp(-(d / 100 um)^4), before averaging

  python sig10_deblur_sinks.py      -> out/Deblur_Sinks.png/.pdf, data/sig10.json

The panel, as in the quality check (deep_qc11 draw_sinks): each type's mean sink (max(0, -mean CSD at the peak, +-3 ms))
+- s.e.m., one scale across the three panels of a mouse; dotted: each mean's noise floor (99th percentile of the mean's
|CSD| more than 30 ms from the DS, in the analyzed band); dashed: the analyzed band; ticks at the right: each type's sink
centroid on each blade (above its floor). Depth in um at the H3 pitch (20 um; the battery's code says 50).

Separation: the quality check's index formula (1 - between-type overlap / mean within-type overlap, DS3 out) on the
Bhattacharyya overlap of every pair of events' sink profiles over the dentate contacts, computed here from the very
profiles each panel averages, so the three panels compare. The battery's own index (from Jarvis's bite-line sinks) is
printed for reference.
"""
import json
import os
import sys
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402
from sinkpanel import (COLS, INK, TAPER, csd_all, draw, index_of, layer_strip, sinks,  # noqa: E402
                       taper_weights, top_of, words)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "out")
Z = np.load(os.path.join(D, "sig8.npz"))
R = C.R
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False})


# ------------------------------------------------------------------------------------------------ compute
LABS = C.TEMPL + ["m60", "m59", "m22", "m21", "m2"]
res, panels = {}, {}
for lab in LABS:
    r = R[lab]
    Wt = taper_weights(r)
    Xraw, Xdb = csd_all(r), csd_all(r, Wt)
    old = C.old_types(r)
    new = np.asarray(Z["types|raw|%s" % lab], int)
    newdb = np.asarray(Z["types|deblur100|%s" % lab], int)
    P = [sinks(r, old, Xraw), sinks(r, new, Xraw), sinks(r, newdb, Xdb)]
    # the mechanical part of the de-blur: the same ICA split on tapered profiles, and the old split on tapered profiles
    tm = np.abs(np.asarray(r.t_ms, float)) <= 3.0
    at_db = Xdb[:, :, tm].mean(axis=2)
    rows = C.dentate_rows(r)
    extra = dict(ica_split_tapered=index_of(at_db, new, rows), old_split_tapered=index_of(at_db, old, rows),
                 battery_index_old=r._si_without(old), battery_index_new=r._si_without(new),
                 moved_by_deblur=int((new != newdb).sum()))
    panels[lab] = P
    res[lab] = dict(panels=[dict(n=p["n"], index=p["index"], out=p["out"], cen={str(k): v for k, v in p["cen"].items()})
                            for p in P], **extra)
    print(lab, "| index old %s  ICA %s  ICA+deblur %s" % tuple(None if p["index"] is None else round(p["index"], 2) for p in P),
          "| ICA split tapered", None if extra["ica_split_tapered"] is None else round(extra["ica_split_tapered"], 2),
          "old split tapered", None if extra["old_split_tapered"] is None else round(extra["old_split_tapered"], 2),
          "| battery old", None if extra["battery_index_old"] is None else round(extra["battery_index_old"], 2),
          "new", None if extra["battery_index_new"] is None else round(extra["battery_index_new"], 2),
          "| moved", extra["moved_by_deblur"],
          "| outward", [[None if v is None else round(v) for v in p["out"]] for p in P])
json.dump(res, open(os.path.join(D, "sig10.json"), "w"), indent=1, default=float)

if "--numbers" in sys.argv:
    sys.exit(0)

# ------------------------------------------------------------------------------------------------ the page
HEAD = json.load(open(os.path.join(D, "sig10_heads.json"))) if os.path.exists(os.path.join(D, "sig10_heads.json")) else {}
RH = 3.3
fig = plt.figure(figsize=(11, RH * len(LABS) + 1.9))
FH = RH * len(LABS) + 1.9
fig.suptitle("DS1 and DS2 without DS3: before, after ICA, and after ICA with the depth de-blur", fontsize=14,
             fontweight="bold", x=0.01, ha="left", y=1 - 0.25 / FH)
fig.text(0.01, 1 - 0.62 / FH, "\n".join(textwrap.wrap(
    "The quality check's sink panel, three ways. Before: the battery's old types. After ICA: each recording's own ICA "
    "DS1 and DS2 generators seed the split of the events' sink positions. After ICA with de-blur: the same, with every "
    "event's CSD damped in depth away from its own deepest sink on each blade, w = exp(-(d / 100 um)^4), before the "
    "split and before averaging. Lines: mean sink at the peak (+-3 ms) +- s.e.m., one scale across a mouse's three panels; "
    "dotted: each mean's noise floor; dashed: the analyzed band; ticks at the right: each type's sink centroid on each "
    "blade (DS1 the outer column). Separation: the quality check's index (DS3 out) on the overlap of every pair of events' "
    "sink profiles, computed from the profiles each panel averages. H3, 20 um contacts; layers are Sextant's.", 175)),
    fontsize=8, va="top", color="#333")
gs = fig.add_gridspec(len(LABS), 4, width_ratios=[0.42, 1, 1, 1], hspace=1.15, wspace=0.55, left=0.1, right=0.93,
                      top=1 - 2.6 / FH, bottom=0.03)
TITLES = ("Before: old types", "After ICA", "After ICA + de-blur")
for i, lab in enumerate(LABS):
    r = R[lab]
    P = panels[lab]
    top = max(top_of(p) for p in P)
    ax0 = fig.add_subplot(gs[i, 0])
    layer_strip(ax0, r, P[0])
    for k, p in enumerate(P):
        a = fig.add_subplot(gs[i, k + 1], sharey=ax0)
        draw(a, p, top)
        a.tick_params(labelleft=False)
        a.set_title(TITLES[k] + "\n" + words(p), loc="left", fontsize=7, color=INK)
    pos = ax0.get_position()
    head = HEAD.get(lab, lab)
    fig.text(0.01, pos.y1 + 1.0 / FH, "\n".join(textwrap.wrap(head, 140)), fontsize=9.5, fontweight="bold",
             ha="left", va="bottom", color=INK)
fig.savefig(os.path.join(OUT, "Deblur_Sinks.png"), dpi=120)
fig.savefig(os.path.join(OUT, "Deblur_Sinks.pdf"))
plt.close(fig)
print("wrote Deblur_Sinks")
