"""KS 8. Quick report: the separation four ways (old, ICA, Kilosort/cells alone, ICA + Kilosort/cells).

  python ks8_report.py   -> out/Separation_Four_Ways.pdf (+ .png of page 2)
"""
import os
import sys
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402
from kscommon import SESS  # noqa: E402
from sinkpanel import INK, csd_all, draw, layer_strip, sinks, top_of, words  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D, OUT = os.path.join(ROOT, "data"), os.path.join(ROOT, "out")
Z = np.load(os.path.join(D, "sig8.npz"))
EM = np.load(os.path.join(D, "ev4_mua_m26+m61_s30.npz"))
EK = np.load(os.path.join(D, "ev4_ks_m26+m61_s30.npz"))
LABS = ["m26", "m61", "m60", "m21", "m59", "m22", "m2"]
VERDICT = {"m26": "confirmed", "m61": "confirmed", "m60": "confirmed", "m21": "confirmed",
           "m59": "rescued", "m22": "not rescued", "m2": "DS2 only"}
NAMES = ("Old types", "ICA", "Kilosort alone", "ICA + Kilosort")
plt.rcParams.update({"font.size": 8, "axes.spines.top": False, "axes.spines.right": False})


def types_of(lab):
    r = C.R[lab]
    sorted_ = lab in SESS
    cells = EK if sorted_ else EM
    return r, sorted_, [np.asarray(C.old_types(r), int), np.asarray(Z["types|raw|%s" % lab], int),
                        np.asarray(cells["tU|" + lab], int), np.asarray(EM["tB|" + lab], int)]


def main():
    rows = []
    with PdfPages(os.path.join(OUT, "Separation_Four_Ways.pdf")) as pdf:
        data = {}
        for lab in LABS:
            r, srt, typs = types_of(lab)
            X = csd_all(r)
            Ps = [sinks(r, t, X) for t in typs]
            data[lab] = (r, srt, Ps)
            rows.append([lab] + ["%s\n%d / %d / %d" % ("n/a" if p["index"] is None else "%.2f" % p["index"],
                                                       p["n"][1], p["n"][2], p["n"][3]) for p in Ps]
                        + [VERDICT[lab], "Kilosort" if srt else "unsorted MUA"])
        # page 1: summary
        fig = plt.figure(figsize=(11, 8.5))
        fig.text(0.04, 0.95, "DS1 vs DS2 separation four ways, PTEN controls", fontsize=16, fontweight="bold")
        fig.text(0.04, 0.905, "\n".join(textwrap.wrap(
            "Separation is the quality check's index on the events' sink profiles (DS3 out; 1 = no overlap, 0 = none). "
            "Old: the battery's types. ICA: each recording's own ICA DS1/DS2 generators. Kilosort alone: events typed by "
            "the cells only (dentate firing beyond what the DS's size predicts; DS1s are quiet). ICA + Kilosort: ICA's "
            "sinks and the cells together (the cells pick the ICA DS1 generator; both weighed in every step). Where a "
            "recording has no Kilosort sort (m59, m60, m61) the cells are unsorted multi-unit activity from the raw "
            "30 kHz recording, which matches Kilosort per DS at r 0.86 to 0.91.", 150)), fontsize=9, va="top")
        ax = fig.add_axes([0.04, 0.12, 0.92, 0.66])
        ax.axis("off")
        tb = ax.table(cellText=rows, colLabels=["Mouse"] + ["%s\nsep. (DS1 / DS2 / DS3)" % n for n in NAMES]
                      + ["Verdict", "Cells from"], loc="upper center", cellLoc="center")
        tb.auto_set_font_size(False)
        tb.set_fontsize(9)
        tb.scale(1, 3.0)
        for (i, j), c in tb.get_celld().items():
            if i == 0:
                c.set_text_props(fontweight="bold")
                c.set_facecolor("#EEF2F7")
            elif j == 4:
                c.set_facecolor("#EAF4EA")
        fig.text(0.04, 0.07, "\n".join(textwrap.wrap(
            "Read across: Kilosort alone is too noisy per event to split DS1 from DS2 by itself, and ICA alone picked the "
            "wrong generator in m59. Together they agree with ICA in m26, m61, m60, m21, rescue m59 (0.28 to 0.93), and "
            "leave m22 unsettled (1 to 2 true DS1s); m2 is DS2 only (its 2 far events are too few and the cells split on them). Raw values; exploratory, no "
            "correction.", 160)), fontsize=9, va="top", color="#333")
        pdf.savefig(fig)
        plt.close(fig)
        # pages 2-3: panels
        for chunk in (LABS[:4], LABS[4:]):
            FH = 2.9 * len(chunk) + 0.9
            fig = plt.figure(figsize=(11, max(FH, 8.5)))
            fig.text(0.01, 1 - 0.3 / fig.get_figheight(), "DS1 and DS2 without DS3, four ways", fontsize=13,
                     fontweight="bold")
            gs = fig.add_gridspec(len(chunk), 5, width_ratios=[0.42, 1, 1, 1, 1], hspace=1.2, wspace=0.5,
                                  left=0.08, right=0.97, top=1 - 1.3 / fig.get_figheight(), bottom=0.04)
            for i, lab in enumerate(chunk):
                r, srt, Ps = data[lab]
                top = max(top_of(p) for p in Ps)
                a0 = fig.add_subplot(gs[i, 0])
                layer_strip(a0, r, Ps[0])
                for k, p in enumerate(Ps):
                    a = fig.add_subplot(gs[i, k + 1], sharey=a0)
                    draw(a, p, top)
                    a.tick_params(labelleft=False)
                    nm = NAMES[k] if srt or k < 2 else NAMES[k].replace("Kilosort", "MUA")
                    a.set_title(nm + "\n" + words(p).split("\nDS1 sink")[0], loc="left", fontsize=7, color=INK)
                pos = a0.get_position()
                fig.text(0.01, pos.y1 + 0.55 / fig.get_figheight(), "%s: %s" % (lab, VERDICT[lab]), fontsize=10,
                         fontweight="bold", color=INK)
            if chunk[0] == "m26":
                fig.savefig(os.path.join(OUT, "Separation_Four_Ways.png"), dpi=110)
            pdf.savefig(fig)
            plt.close(fig)
    for rw in rows:
        print(" | ".join(x.replace("\n", " ") for x in rw))


if __name__ == "__main__":
    main()
