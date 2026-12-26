"""PAPER FIGURE 2 (12-17): CNO changes none of it. The companion to Fig_DS2_PTEN, in the same Nature format.

  python nat2_cno_figure.py   -> _Jarvis/Lab Figures/_PTEN PAPER/Fig_DS2_CNO.pdf/.png/.svg
                                 + Fig_DS2_CNO_legend.txt, Fig_DS2_CNO_stats.tsv

The first figure says a PTEN mouse's DS2 is its own shape at rest. This one says silencing with CNO does not move it:
the same five measures and the same combined distance, each mouse at baseline and after CNO, and - the panel the
figure is really for - how big an effect this many mice could have caught.

Nature: 183 mm wide, Arial 5-7 pt, panel letters 8 pt bold, 0.5 pt lines, editable text (Type 42). Numbers from
cn5_facts.py (data/cno_facts.json, the refit typing); nothing is computed here.
"""
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bat_fig as F  # noqa: E402
import cn0_common as N  # noqa: E402

OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\_PTEN PAPER"
NAME = "Fig_DS2_CNO"
D = os.path.join(os.path.dirname(HERE), "data")
FACTS = json.load(open(os.path.join(D, "cno_facts.json")))
M = FACTS["mice"]
CTL, PTEN, LABS = N.CTL, N.PTEN, N.LABS
IEDN = [l for l in PTEN if N.SUB[l] == "IED-"]
IEDP = [l for l in PTEN if N.SUB[l] == "IED+"]
W_MM, H_MM = 183.0, 104.0
MM = 1 / 25.4
plt.rcParams.update({
    "font.family": "Arial", "font.size": 6, "axes.labelsize": 6, "axes.titlesize": 6, "xtick.labelsize": 5.5,
    "ytick.labelsize": 5.5, "axes.linewidth": 0.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
    "xtick.major.size": 2, "ytick.major.size": 2, "xtick.major.pad": 1.5, "ytick.major.pad": 1.5,
    "axes.labelpad": 1.5, "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 0.8,
    "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none", "legend.fontsize": 5.5, "legend.frameon": False})
INK, SOFT, FAINT = "#1d2433", "#5a6273", "#9aa1ad"
fig = plt.figure(figsize=(W_MM * MM, H_MM * MM))
STATS = []


def ax_at(x, y, w, h):
    return fig.add_axes([x / W_MM, 1 - (y + h) / H_MM, w / W_MM, h / H_MM])


def letter(x, y, s):
    fig.text(x / W_MM, 1 - y / H_MM, s, fontsize=8, weight="bold", va="top", ha="left")


def head(x, y, s, size=6, color=None, weight="normal"):
    fig.text(x / W_MM, 1 - y / H_MM, s, fontsize=size, va="top", ha="left", color=color or INK, weight=weight)


def pstr(p):
    if not np.isfinite(p):
        return "no test"
    return "P = %.2f" % p if p >= 0.01 else ("P = %.3f" % p if p >= 0.001 else "P = %.0e" % p)


def dot(ax, x, y, l, s=6.5, z=4):
    ax.scatter([x], [y], s=s, marker=F.marker_of(l), color=F.color_of(l), edgecolor="white", linewidth=0.25, zorder=z)


def val(sess, key):
    return {l: float(M[l][sess][key]) for l in LABS}


def change(key):
    return {l: float(M[l]["cno"][key]) - float(M[l]["base"][key]) for l in LABS}


MEAS = [("up", "Upper-blade sink", "sink (control DS2 = 1)"), ("lo", "Lower-blade sink", "sink (control DS2 = 1)"),
        ("share", "Balance", "upper share of the sink"), ("gain", "Fast power beyond its sink", "dB"),
        ("units", "Units recruited", "share of dentate units"), ("dist4", "All four together", "distance (s.d.)")]
MNAME = {k: n for k, n, _ in MEAS}


def paired(ax, key, ylabel, legend=False):
    """every mouse twice - baseline and after CNO - controls against PTEN, with each group's paired test."""
    b, c = val("base", key), val("cno", key)
    W = FACTS["within"][key]
    for k, (name, mice, col) in enumerate((("Control", CTL, F.C_CTL), ("PTEN", PTEN, F.C_POS))):
        x0, x1 = 1.55 * k, 1.55 * k + 0.72
        for l in mice:
            ax.plot([x0, x1], [b[l], c[l]], color=F.color_of(l), lw=0.5, alpha=0.8, zorder=2)
            dot(ax, x0, b[l], l)
            dot(ax, x1, c[l], l)
        for x, v in ((x0, b), (x1, c)):
            m_ = np.mean([v[l] for l in mice])
            ax.plot([x - 0.22, x + 0.22], [m_] * 2, color=INK, lw=0.9, zorder=5, solid_capstyle="butt")
        w = W[name]
        STATS.append((MNAME[key], "%s, baseline vs CNO" % name, "exact paired sign-flip", w["p"]))
        ax._tops = getattr(ax, "_tops", []) + [((x0 + x1) / 2, name, w)]
    ax.set_xticks([0, 0.72, 1.55, 2.27])
    ax.set_xticklabels(["base", "CNO", "base", "CNO"], fontsize=5)
    ax.tick_params(axis="x", length=0)
    ax.set_xlim(-0.42, 2.69)
    ax.set_ylabel(ylabel)
    vals = [q for l in LABS for q in (b[l], c[l])]
    lo, hi = min(vals), max(vals)
    pad = 0.08 * (hi - lo)
    ax.set_ylim(lo - pad, hi + pad + 0.30 * (hi - lo))
    for x, name, w in ax._tops:
        ax.text(x, hi + pad + 0.03 * (hi - lo), "%s\n%s" % (name, pstr(w["p"])), ha="center", va="bottom",
                fontsize=4.8, color=SOFT, linespacing=1.1)
    return ax


# =========================================================== row 1: the five measures
letter(0, 2, "a")
head(4.5, 2.6, "Every mouse before and after CNO: none of the five measures moves", weight="bold")
X0, WID, GAP, YTOP, HT = 9.0, 26.0, 7.4, 11.0, 29.0
for k, (key, name, ylab) in enumerate(MEAS[:5]):
    ax = ax_at(X0 + k * (WID + GAP), YTOP, WID, HT)
    paired(ax, key, ylab)
    ax.set_title(name, fontsize=5.8, pad=7.5, color=INK)

# =========================================================== row 2
Y2, H2 = 56.0, 30.0
# f: the four axes together
letter(0, 47.5, "b")
head(4.5, 48.1, "All four as one distance", weight="bold")
axf = ax_at(X0, Y2, 26.0, H2)
paired(axf, "dist4", "distance (s.d.)")

# g: the change, against what this many mice could have caught
letter(46, 47.5, "c")
head(50.5, 48.1, "The effect against what this study could catch", weight="bold")
axg = ax_at(53.0, Y2, 60.0, H2)
DET = FACTS["detectable"]
keys = [k for k, _, _ in MEAS]
floor = float(np.mean([DET[k]["detectable_80"] / DET[k]["control_change_sd"] for k in keys if DET[k]["detectable_80"]]))
for k, key in enumerate(keys):
    d = DET[key]
    h = abs(d["pten_change"]) / d["control_change_sd"]
    axg.bar(k, h, 0.52, color=F.C_POS, alpha=0.85, lw=0, zorder=3)
    lab_ = "%+.2f" % d["pten_change"] if abs(d["pten_change"]) >= 0.005 else "%+.3f" % d["pten_change"]
    axg.text(k, h + 0.04, lab_, ha="center", va="bottom", fontsize=4.6, color=SOFT)
    STATS.append((MNAME[key], "PTEN change vs control change", "exact permutation",
                  FACTS["between"][key]["PTEN vs Control, change"]["perm"]))
axg.axhline(floor, color=INK, lw=0.7, ls=(0, (3, 1.5)), zorder=4)
axg.text(len(keys) - 0.45, floor + 0.03, "smallest effect this study could detect (80% power)", ha="right",
         va="bottom", fontsize=4.9, color=INK)
# the same floor for a larger study: it falls as the square root of the group size
_base = 1.0 / len(CTL) + 1.0 / len(PTEN)
for n_, lab_ in ((25, "25 per group"), (50, "50 per group")):
    yv = floor * np.sqrt((2.0 / n_) / _base)
    axg.axhline(yv, color=FAINT, lw=0.55, ls=(0, (1, 1.4)), zorder=1)
    axg.text(-0.5, yv + 0.015, lab_, ha="left", va="bottom", fontsize=4.4, color=FAINT)
axg.set_xticks(range(len(keys)))
axg.set_xticklabels([n.replace(" beyond its sink", "\nbeyond sink").replace("-blade sink", "\nblade sink")
                     .replace("All four together", "All four\ntogether").replace("Units recruited", "Units\nrecruited")
                     for _, n, _ in MEAS], fontsize=5)
axg.tick_params(axis="x", length=0)
axg.set_xlim(-0.6, len(keys) - 0.4)
axg.set_ylim(0, floor * 1.3)
axg.set_ylabel("change after CNO\n(s.d. of the controls' own change)")

# h: why the floor is high - the DS2 cloud moves between recordings
letter(124, 47.5, "d")
head(128.5, 48.1, "Why the floor is high", weight="bold")
axh = ax_at(132.0, Y2, 44.0, H2)
SP = FACTS["sink_position_um"]
mv = FACTS["move_vs_gap"]
rng = np.random.RandomState(3)
for k, (name, sel) in enumerate((("same day", [l for l in LABS if N.GAP[l] == 0]),
                                 ("days apart", [l for l in LABS if N.GAP[l] > 0]))):
    xs = k + (rng.rand(len(sel)) - 0.5) * 0.34
    for x, l in zip(xs, sel):
        dot(axh, x, SP[l]["move"], l, s=7.5)
    axh.plot([k - 0.25, k + 0.25], [np.mean([SP[l]["move"] for l in sel])] * 2, color=INK, lw=0.9, zorder=5,
             solid_capstyle="butt")
axh.set_xticks([0, 1])
axh.set_xticklabels(["probe left in\n(9 mice)", "probe pulled\n(4 mice)"], fontsize=5)
axh.tick_params(axis="x", length=0)
axh.set_xlim(-0.55, 1.55)
axh.set_ylabel("how far the typical DS2 moved (\u00b5m)")
_mx = max(SP[l]["move"] for l in LABS)
axh.set_ylim(0, _mx * 1.32)
axh.text(0.5, 0.99, "\u03c1 = %+.2f, %s" % (mv["rho"], pstr(mv["p"])), transform=axh.transAxes, ha="center", va="top",
         fontsize=5, color=SOFT)
STATS.append(("DS2 sink position", "movement between recordings vs probe pulled", "Spearman rho %+.2f" % mv["rho"],
              mv["p"]))

# mouse key
kx = ax_at(X0, 90.0, 60.0, 8)
kx.axis("off")
hs = [Line2D([], [], ls="", marker="o", ms=2.6, mfc=F.C_CTL, mec="white", mew=0.25, label="Control (7)"),
      Line2D([], [], ls="", marker="o", ms=2.6, mfc=F.C_NEG, mec="white", mew=0.25, label="PTEN, no IEDs (2)"),
      Line2D([], [], ls="", marker="o", ms=2.6, mfc=F.C_POS, mec="white", mew=0.25, label="PTEN with IEDs (4)"),
      Line2D([], [], color=INK, lw=0.9, label="group mean")]
kx.legend(handles=hs, loc="upper left", ncol=4, handletextpad=0.3, columnspacing=1.1, labelspacing=0.3)
head(X0, 97.5, "DS2s only; both recordings of each mouse are measured against the baseline controls. In these 13 mice "
               "the high-knockout and the IED+ group are the same four animals, so neither is drawn apart.",
     size=5, color=SOFT)

os.makedirs(OUT, exist_ok=True)
for ext, kw in (("pdf", {}), ("svg", {}), ("png", {"dpi": 600})):
    fig.savefig(os.path.join(OUT, "%s.%s" % (NAME, ext)), **kw)
with open(os.path.join(OUT, NAME + "_stats.tsv"), "w", encoding="utf-8") as f:
    f.write("measure\tcomparison\ttest\tP\n")
    for r_ in STATS:
        f.write("%s\t%s\t%s\t%.4g\n" % r_)
DET_N = {k: DET[k]["n_per_group_80"] for k in keys}
LEG = """Figure | Silencing with CNO does not move the PTEN dentate spike, and this many mice could not have shown that it did.

The same 13 mice as Figure 1 that have a Locked CNO recording: control (n = 7; gray), PTEN without interictal discharges (IED-, n = 2; light pink) and with them (IED+, n = 4; magenta). m1, m3 and m7 have no CNO recording, so here the high-knockout group and the IED+ group are the same four animals and are not drawn apart. Each mouse's baseline recording is the one Figure 1 uses; DS2s only (%d-%d per recording), typed by the same pipeline refitted on the CNO recording, and both recordings measured against the BASELINE controls, so baseline and CNO are points on one axis.
a, Each mouse before and after CNO on the five measures of Figure 1: the peak DS2 sink on each blade (1, the baseline controls' average deepest DS2 sink), the balance (upper / (upper + lower), averaged per DS2), the 240-420 Hz power the DS2 carries beyond what its sink predicts, and the share of the dentate's Kilosort units it recruits. Bars, group means; P, exact paired sign-flip permutation test of that group's changes (every one of its 2^n sign patterns).
b, The four measures as one distance from the baseline control pattern (each axis in baseline-control s.d.), as in Figure 1h.
c, Each measure's PTEN change (bar) in units of how much the control mice's own two recordings differ; the number above each bar is that same change in the measure's own units (sink on the Figure 1 scale, dB, share, s.d.). Dashed line, the smallest PTEN-specific effect this study (7 and 6 mice) would detect four times in five under the exact permutation test, simulated at that spread; dotted lines, the same floor for 25 and 50 mice per group. Taking the differences seen here at face value, 80%% power would need about %s mice per group for the upper-blade sink and for units, %s for the lower-blade sink, and more than 200 for the balance, the fast power and the distance.
d, How far each mouse's typical DS2 sits from where it sat at baseline (microns outward from that recording's own granule-layer source, both blades), against whether the probe stayed in the brain between the two recordings. Spearman over all 13 mice.
Exploratory analyses; P values are not corrected for multiple comparisons. Every test is listed in %s_stats.tsv. The full round, including the two typings, the recordings whose geometry walks during the session, and the same-day-only repeat of every test, is in Menus, etc/DS2_CNO_Menu_121726.
""" % (min(M[l]["cno"]["n"] for l in LABS), max(M[l]["cno"]["n"] for l in LABS),
       DET_N["up"] or ">200", DET_N["lo"] or ">200", NAME)
open(os.path.join(OUT, NAME + "_legend.txt"), "w", encoding="utf-8").write(LEG)
print("written", OUT)
