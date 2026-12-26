"""DSX 2. A short PDF explaining m22: out/m22_Explained.pdf (+ .png of page 2)."""
import contextlib
import io
import os
import sys
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.argv = ["x", "m22"]
G = {"__file__": os.path.join(HERE, "dsx1_test.py")}
with contextlib.redirect_stdout(io.StringIO()):
    exec(open(os.path.join(HERE, "dsx1_test.py")).read().split("out = {}")[0], G)
C, prof, cos, T, FLOOR, index_of, split_row = (G[k] for k in ("C", "prof", "cos", "T", "FLOOR", "index_of", "split_row"))
OUTW, EM = G["OUTW"], G["EM"]
OUT = os.path.join(os.path.dirname(HERE), "out")
Z8 = np.load(os.path.join(os.path.dirname(HERE), "data", "sig8.npz"))
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False})
BLUE, ORANGE, PURPLE, GREY = "#1f6fb4", "#d95f02", "#7b3294", "#999999"

r = C.R["m22"]
P, z, at0, rows = prof("m22")
c1, c2 = cos(P, T[1]), cos(P, T[2])
dsx = np.maximum(c1, c2) < FLOOR
typ = np.where(dsx, 3, 2)
old = np.asarray(C.old_types(r), int)
ica = np.asarray(Z8["types|raw|m22"], int)
kept = np.asarray(EM["tB|m22"], int)
sp = split_row(r)
dep = (rows - sp) * C.PITCH


def txt(fig, x, y, s, w=150, **k):
    fig.text(x, y, "\n".join(textwrap.wrap(s, w)), va="top", **k)


with PdfPages(os.path.join(OUT, "m22_Explained.pdf")) as pdf:
    # page 1: the story
    fig = plt.figure(figsize=(8.5, 11))
    fig.text(0.07, 0.95, "m22: nearly all DS2; at most 2 DS1s (events 215, 202)", fontsize=16, fontweight="bold")
    y = 0.91
    for head, body in [
        ("What we asked",
         "m22 is the one control the ICA could not rescue. We matched each of its 226 events to DS1 and DS2 templates "
         "built from the controls whose DS1s are settled (m26, m61, m60), on both the sinks and the dentate cells, and "
         "called an event DSX when it was too far from both."),
        ("How",
         "Sinks: the CSD at the DS peak (+-3 ms), each blade measured outward from its own granule layer (m22's blades "
         "sit about 700 um apart, the template mice's 0 to 450, so a shared depth axis would misplace every sink). "
         "Match = cosine similarity to each template. Too far = below the 5th percentile of real DS1s and DS2s from "
         "the other mice (%.2f). Cells: firing in -10..+15 ms beyond what the DS's size predicts (unsorted multi-unit "
         "activity, which matches Kilosort per DS at r 0.86 to 0.91); too far = outside the other mice's 1st..99th "
         "percentile. Check: with a mouse left out of the templates, the method finds m61's 16 DS1s exactly and 15 "
         "of m60's 17." % FLOOR),
        ("Finding 1: no m22 event looks like a DS1",
         "Only one event (215) sits closer to the DS1 template than to DS2, and it is too far from both to count (DS1 "
         "cosine 0.48 vs DS2 0.27). 215 events match the DS2 template as well as real DS2s do (median cosine 0.88)."),
        ("Finding 2: 11 events are DSX, and their cells are quiet",
         "Events 15, 68, 75, 88, 90, 116, 135, 146, 183, 194 and 215 match neither template. Their cells are quiet like "
         "DS1s (median z -2.05 vs 0.04 for the DS2s; AUC 0.84, P 8e-05), but their sinks sit closer to the granule "
         "layer than DS2's (upper blade 40 to 60 um, lower about 20 um), the opposite of a DS1, whose sink sits "
         "further out."),
        ("Finding 3: the earlier DS1 calls were not DS1s",
         "The battery's 38 old DS1s made the cells fire more than its DS2s (AUC 0.23). ICA's 21 DS1s had sinks between "
         "DS2 and DS1, mostly busy cells and a late burst 25 to 60 ms after the peak. Only 1 of the 11 DSX events was in "
         "either set."),
        ("What it means",
         "Page 3 settles it: forcing a good separation costs about 200 of 226 events, and DSX does not hold together. Call m22 DS2, with events 215 and 202 as its only DS1s. Treating DSX as DS1 separates poorly from DS2 (separation 0.27), so "
         "DSX should not enter DS1 comparisons. Whether DSX is a different input or a product of m22's wide blade "
         "geometry is open; Sextant's placement of m22's probe would help decide. Raw P values; exploratory, no "
         "correction."),
    ]:
        fig.text(0.07, y, head, fontsize=11, fontweight="bold")
        n = len(textwrap.wrap(body, 105))
        txt(fig, 0.07, y - 0.022, body, 105, fontsize=9.5, color="#222")
        y -= 0.04 + n * 0.0165
    rows_t = [["Old (battery)", "38 / 11 / 177", "0.50", "DS1s fire more (AUC 0.23)"],
              ["ICA", "21 / 204 / 1", "0.17", "DS1s lean quiet (AUC 0.64)"],
              ["ICA + Kilosort", "2 / 223 / 1", "0.32", "2 quiet events"],
              ["Templates, DSX out", "0 / 215 / 11 DSX", "n/a", "DSX quiet (P 8e-05)"]]
    ax = fig.add_axes([0.07, 0.04, 0.86, max(0.05, y - 0.07)])
    ax.axis("off")
    tb = ax.table(cellText=rows_t, colLabels=["Typing", "DS1 / DS2 / other", "Separation", "Cells"], loc="upper center",
                  cellLoc="center")
    tb.auto_set_font_size(False); tb.set_fontsize(9); tb.scale(1, 1.8)
    for (i, j), c in tb.get_celld().items():
        if i == 0:
            c.set_text_props(fontweight="bold"); c.set_facecolor("#EEF2F7")
    pdf.savefig(fig); plt.close(fig)

    # page 2: the evidence
    fig = plt.figure(figsize=(11, 8.5))
    fig.text(0.03, 0.96, "m22: the 11 DSX events leave the cells quiet, but their sinks sit inward of DS2's",
             fontsize=13, fontweight="bold")
    gs = fig.add_gridspec(2, 3, left=0.08, right=0.97, top=0.88, bottom=0.08, hspace=0.45, wspace=0.4)
    # a: events sorted DSX then DS2
    a = fig.add_subplot(gs[:, 0])
    order = np.r_[np.where(dsx)[0], np.where(~dsx)[0][np.argsort(-c2[~dsx])]]
    M = at0[order][:, rows].T
    v = np.percentile(np.abs(M), 98)
    a.imshow(M, aspect="auto", cmap="RdBu_r", vmin=-v, vmax=v, extent=[0, len(order), dep[-1] + 10, dep[0] - 10])
    a.axvline(dsx.sum(), color="k", lw=1)
    a.set_title("every event at the peak, sorted\nDSX (%d) | DS2 (%d, best match first)" % (dsx.sum(), (~dsx).sum()),
                loc="left")
    a.set_xlabel("events"); a.set_ylabel("depth (um), 0 = midway between the granule layers; blue = sink")
    for g in ("GU", "GL"):
        a.axhline((r.landmarks[g] - sp) * C.PITCH, color="k", lw=0.5, ls=":")
    # b: mean sink profile DSX vs DS2
    b = fig.add_subplot(gs[0, 1])
    for m, col, nm in ((dsx, PURPLE, "DSX"), (~dsx, ORANGE, "DS2")):
        mu = -at0[m][:, rows].mean(0); se = at0[m][:, rows].std(0) / np.sqrt(m.sum())
        b.fill_betweenx(dep, mu - se, mu + se, color=col, alpha=0.25, lw=0)
        b.plot(mu, dep, color=col, lw=1.4, label="%s (n %d)" % (nm, m.sum()))
    b.axvline(0, color=GREY, lw=0.5)
    for g in ("GU", "GL"):
        b.axhline((r.landmarks[g] - sp) * C.PITCH, color="k", lw=0.5, ls=":")
    b.set_ylim(dep[-1] + 10, dep[0] - 10)
    b.set_xlabel("mean sink (positive = sink)"); b.set_ylabel("depth (um)")
    b.set_title("m22's mean sinks; dotted: granule layers", loc="left"); b.legend(frameon=False, fontsize=7)
    # c: templates, outward from each blade's granule layer
    c = fig.add_subplot(gs[0, 2])
    n = OUTW.size
    for half, sg, ls in ((slice(0, n), "upper", "-"), (slice(n, None), "lower", "--")):
        w = OUTW[::-1] if half.start == 0 else OUTW
        for prof_, col, nm in ((T[1][half], BLUE, "DS1 template"), (T[2][half], ORANGE, "DS2 template")):
            c.plot(-prof_ / np.nanmax(-prof_), w, color=col, ls=ls, lw=1.2, label="%s, %s blade" % (nm, sg))
        Q = P[dsx][:, half]
        q = np.nanmean(Q / np.linalg.norm(np.nan_to_num(P[dsx]), axis=1, keepdims=True), 0)
        c.plot(-q / np.nanmax(-q), w, color=PURPLE, ls=ls, lw=1.4, label="m22 DSX, %s blade" % sg)
    c.set_ylim(OUTW[-1], OUTW[0]); c.axvline(0, color=GREY, lw=0.5)
    c.set_ylabel("um outward from the blade's granule layer"); c.set_xlabel("sink, scaled to its peak")
    c.set_title("DSX against the other mice's templates\n(solid: upper blade, dashed: lower)", loc="left")
    c.legend(handles=[plt.Line2D([], [], color=k, label=l) for k, l in ((BLUE, "DS1 template"), (ORANGE, "DS2 template"), (PURPLE, "m22 DSX"))], frameon=False, fontsize=7, loc="lower right")
    # d: cosine plane
    d = fig.add_subplot(gs[1, 1])
    d.scatter(c2[~dsx], c1[~dsx], s=8, color=ORANGE, label="DS2")
    d.scatter(c2[dsx], c1[dsx], s=14, color=PURPLE, label="DSX")
    d.plot([-1, 1], [-1, 1], color=GREY, lw=0.6)
    d.axvline(FLOOR, color="k", lw=0.6, ls=":"); d.axhline(FLOOR, color="k", lw=0.6, ls=":")
    d.set_xlabel("match to DS2 template (cosine)"); d.set_ylabel("match to DS1 template (cosine)")
    d.set_title("dotted: the 'too far' floor; above the grey\nline = closer to DS1", loc="left")
    d.legend(frameon=False, fontsize=7)
    # e: cells
    e = fig.add_subplot(gs[1, 2])
    rng = np.random.default_rng(0)
    for i, (m, col, nm) in enumerate(((~dsx, ORANGE, "DS2"), (dsx, PURPLE, "DSX"), (old == 1, GREY, "old DS1"),
                                      (ica == 1, BLUE, "ICA DS1"))):
        e.scatter(i + rng.uniform(-0.2, 0.2, m.sum()), z[m], s=6, color=col, alpha=0.7)
        e.plot([i - 0.3, i + 0.3], [np.median(z[m])] * 2, color="k", lw=1.5)
    e.set_xticks(range(4)); e.set_xticklabels(["DS2", "DSX", "old DS1", "ICA DS1"])
    e.axhline(0, color=GREY, lw=0.5)
    e.set_ylabel("cells: firing beyond what the size predicts (z)")
    e.set_title("DSX: quiet (AUC 0.84, P 8e-05)", loc="left")
    fig.savefig(os.path.join(OUT, "m22_Explained.png"), dpi=110)
    pdf.savefig(fig); plt.close(fig)

    # page 3: what it costs to force a separation (trim_m22.py)
    import json
    TR = json.load(open(os.path.join(os.path.dirname(HERE), "data", "trim_m22.json")))
    fig = plt.figure(figsize=(11, 8.5))
    fig.text(0.03, 0.96, "m22: a good separation costs about 200 of 226 events and leaves 3 DS1s", fontsize=13,
             fontweight="bold")
    txt(fig, 0.03, 0.925, "Start from a DS1/DS2 split, then repeatedly throw away the one event whose removal raises "
        "the separation index most (keeping at least 3 DS1s), until separation reaches 0.80, the level of m26 "
        "(0.81). Four starting DS1 groups. The old DS3s count as DS2 here.", 160, fontsize=9, color="#222")
    a = fig.add_axes([0.07, 0.36, 0.5, 0.48])
    cols = {"DSX (template miss)": PURPLE, "ICA DS1": BLUE, "old DS1": GREY, "cells quiet (z < -1.5)": "#1b9e77"}
    for nm, o in TR.items():
        p = np.array(o["path"])
        a.plot(p[:, 0], p[:, 1], color=cols[nm], lw=1.5, label="start: %s (%d DS1s)" % (nm, o["ds1_start"]))
    for y, l in ((0.80, "0.80 (m26 0.81)"), (0.5, "0.50")):
        a.axhline(y, color="k", lw=0.6, ls=":"); a.text(2, y + 0.01, l, fontsize=7)
    a.axvline(226, color=GREY, lw=0.6)
    a.set_xlim(0, 230); a.set_ylim(-0.1, 0.9)
    a.set_xlabel("events thrown away (of 226)"); a.set_ylabel("separation index (DS1 vs DS2)")
    a.set_title("separation as events are thrown away", loc="left")
    a.legend(frameon=False, fontsize=7, loc="lower right")
    rows_t = []
    for nm, o in TR.items():
        p = o["path"]
        at = [next((str(n) for n, s in p if s >= k), "never") for k in (0.5, 0.7, 0.8)]
        rows_t.append([nm, "%.2f" % o["start_sep"], " / ".join(at), "%d / %d" % (o["ds1_kept"], o["ds2_kept"]),
                       ", ".join(map(str, o["ds1_events"])), "P %.2g" % o["cells_p"]])
    ax = fig.add_axes([0.03, 0.05, 0.94, 0.22]); ax.axis("off")
    tb = ax.table(cellText=rows_t, colLabels=["Starting DS1 group", "Start", "Thrown away to reach\n0.5 / 0.7 / 0.8",
                                              "Left: DS1 / DS2", "DS1s kept", "Kept DS1s quiet?"],
                  loc="upper center", cellLoc="center")
    tb.auto_set_font_size(False); tb.set_fontsize(8.5); tb.scale(1, 2.0)
    for (i, j), cc in tb.get_celld().items():
        if i == 0:
            cc.set_text_props(fontweight="bold"); cc.set_facecolor("#EEF2F7")
    y = 0.84
    for head, body in [
        ("Nearly everything goes",
         "From every start, 0.80 needs 200 to 215 events thrown away (88 to 95%), leaving 3 DS1s and 8 to 23 DS2s. "
         "Even 0.50 costs 65 to 152 events."),
        ("DSX does not hold together", "Only 3 of the 11 DSX events survive (15, 88, 116), and they are not quiet "
         "(P 0.65): DSX was a set of poor template matches, not a group."),
        ("Two events keep surviving", "Events 215 and 202 are among the 3 kept DS1s in three of the four starts, "
         "and both leave the cells quiet (z -2.1 and -1.5). 215 has been a DS1 every way we have typed m22."),
        ("Call", "m22: events 215 and 202 are DS1s, everything else DS2. A good separation here would be made by "
         "throwing away data, so keep m22 out of DS1/DS2 comparisons that rely on separation. Raw P values; "
         "exploratory, no correction."),
    ]:
        fig.text(0.62, y, head, fontsize=10, fontweight="bold")
        n = len(textwrap.wrap(body, 62))
        txt(fig, 0.62, y - 0.02, body, 62, fontsize=8.5, color="#222")
        y -= 0.04 + n * 0.019
    pdf.savefig(fig); fig.savefig(os.path.join(OUT, "m22_Trim.png"), dpi=110); plt.close(fig)
print("wrote m22_Explained")
