"""PREDICTING IEDs: A BETTER MEASURE OF EACH EVENT'S FIRING (12-22): the report for ki17_units_compute.py.

  python ki18_units_report.py -> Menus, etc/IED_State_121826/IED_Firing_Units.pdf, png/units_p*.png
"""
import json
import os
import sys
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

warnings.filterwarnings("ignore")
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F_  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\IED_State_121826"
PNG = os.path.join(OUT, "png")
J = json.load(open(os.path.join(DATA, "ki_units.json")))
C = np.load(os.path.join(TRD, "units_curves.npz"))
FPR = C["fpr"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
MCOL = {"m13": "#1f6f8b", "m28": "#c47a2c", "m5": "#2a9d8f", "m34": "#7a4fa3", "m3": "#c2185b"}
plt.rcParams.update({"font.family": "Arial", "axes.linewidth": 0.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
                     "xtick.major.size": 2.0, "ytick.major.size": 2.0, "pdf.fonttype": 42})
F_.FOOTER = ("Predicting IEDs: each event's firing from single units \u00b7 5 IED+ recordings \u00b7 spike level \u00b7 "
             "exploratory, P values uncorrected \u00b7 2026-12-22")
INK, SOFT, FAINT = F_.INK, F_.SOFT, "#b9bec7"
RED, LUMP = "#d62728", "#b2245a"
V2, V1 = J["v2"], J["v1"]
MEAS = [("all", "all units (the pooled count)"), ("sparse", "sparse units (< 2 spikes/s)"),
        ("fast", "fast-firing units (\u2265 5 spikes/s)"), ("recruit", "recruitment of sparse units"),
        ("sync", "synchrony beyond the rate")]
MOD = [("all units (the pooled count)", "#9ca3af", "-"), ("sparse units", "#2a9d8f", "-"),
       ("fast-firing units", "#1f6f8b", (0, (3, 1.5))), ("recruitment", LUMP, "-"),
       ("synchrony", "#c47a2c", (0, (1, 1))), ("all five measures", "#7a4fa3", "-"),
       ("current + fast", "#a0522d", "-"), ("current + fast + all five measures", INK, "-")]


def put(fig, x, y, txt, w, size=6.0, color=INK, weight="normal"):
    return F_.put(fig, x, y, txt, w, size=size, color=color, weight=weight)


def P(p):
    return F_.pnum(p)


def clean(ax, size=5.0):
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    for s_ in ("left", "bottom"):
        ax.spines[s_].set_color("#6b7280")
    ax.tick_params(labelsize=size, color="#6b7280", labelcolor="#4b5563")


def save(pdf, fig, name):
    pdf.savefig(fig, dpi=300)
    fig.savefig(os.path.join(PNG, name + ".png"), dpi=170)
    plt.close(fig)


pdf = PdfPages(os.path.join(OUT, "IED_Firing_Units.pdf"))
U = J["units"]
rl = V2["d"]["recruit_late"]
# ================================================================================================================ p1
fig, y = F_.page("Measuring each event's firing from single units does not make it predictive: the rise before IEDs "
                 "and BTs is a small, even lift of every kind of unit", "PREDICTING IEDs \u00b7 EACH EVENT'S FIRING "
                 "FROM SINGLE UNITS", 1)
y += 0.15
put(fig, 0.5, y, "Why. In IED_Firing_ROC the pooled count of all dentate units, one event at a time, separated IEDs + BTs "
    "from IED+ DSs only at AUC 0.55 (effect size d = 0.22). Route 2: measure each event's firing better, from the "
    "Kilosort units themselves (%s dentate units in the five IED+ mice; %s). Windows as before: middle 2\u20130.8 s and "
    "late 0.8\u20130.3 s before the peak, so nothing from the last 0.3 s." % (
        sum(v["n_units"] for v in U.values()), ", ".join("%s %d" % (l, U[l]["n_units"]) for l in IEDP)), 7.5,
    size=6.1, color="#374151")
y += 0.62
put(fig, 0.5, y, "The measures", 7.5, size=6.8, weight="bold")
y += 0.2
terms = [("all units", "the window's spikes from every dentate unit against the session's rate (log2): the pooled "
                       "count of the earlier reports, as the reference."),
         ("sparse units", "the same, only units firing under 2 spikes/s over the session (%d units)." % sum(
             v["n_sparse"] for v in U.values())),
         ("fast-firing units", "the same, only units at 5 spikes/s or more (%d units). No cell types are claimed." % sum(
             v["n_fast"] for v in U.values())),
         ("recruitment", "how many sparse units fire at least once in the window, against how many would at their "
                         "session rates (a z score): does the event recruit more of the quiet cells?"),
         ("synchrony", "5 ms bins in which two or more units fire, against what the units' own rates in that window "
                       "would give if they fired independently (log2): co-firing beyond the rate."),
         ("each unit", "every unit's spikes in both windows as its own predictor; a penalized model learns which units "
                       "matter, inside each mouse (units belong to one mouse).")]
for a, b in terms:
    put(fig, 0.5, y, a, 1.4, size=5.8, weight="bold")
    h = put(fig, 1.95, y, b, 6.05, size=5.8, color="#374151")
    y += max(h, 0.12) + 0.06
y += 0.12
put(fig, 0.5, y, "IEDs + BTs against IED+ DSs (325 against 1,677), late window", 7.5, size=6.8, weight="bold")
y += 0.22
cx = [0.5, 2.6, 3.35, 4.2, 5.05, 5.9, 6.75]
for c_, h_ in zip(cx, ["measure", "difference\n(log2 or z)", "effect size d", "d within\nmouse", "AUC pooled",
                       "AUC within\nmouse (mice)"]):
    put(fig, c_, y, h_, 0.85 if c_ > 1 else 1.5, size=5.3, weight="bold")
y += 0.3
for m, wd in MEAS:
    v = V2["d"]["%s_late" % m]
    put(fig, cx[0], y, wd, 2.0, size=5.5)
    put(fig, cx[1], y, "%+.3f" % v["diff"], 0.7, size=5.5)
    put(fig, cx[2], y, "%+.2f (P %s)" % (v["d"], P(v["p_welch"])), 0.85, size=5.5,
        weight=("bold" if m == "recruit" else "normal"))
    put(fig, cx[3], y, "%+.2f" % v["d_within"], 0.7, size=5.5)
    put(fig, cx[4], y, "%.2f" % v["auc_pooled"], 0.7, size=5.5)
    put(fig, cx[5], y, "%.2f (%d/5)" % (v["auc_within_mean"], v["mice_above_half"]), 0.85, size=5.5)
    y += 0.17
y += 0.1
eu2, eu1 = V2["each_unit_mean"], V1["each_unit_mean"]
ap, aw = V2["add_pooled"], V2["add_within"]
rows = [
    ("1  Does a better measure separate the events?",
     "No. Every rate measure shows the same small lift before IEDs + BTs in the late window, d = %.2f to %.2f, and "
     "the same AUC, %.2f to %.2f pooled and about %.2f inside each mouse. The best is recruitment: before an IED or BT "
     "a few more of the quiet units fire at least once (d = %.2f, P %s; AUC above 0.5 in all five mice, mean %.2f). "
     "Sparse and fast-firing units rise by the same amount (d %.2f and %.2f): the lift is shared by every kind of "
     "unit, not carried by a few." % (
         min(V2["d"]["%s_late" % m]["d"] for m in ("all", "sparse", "fast", "recruit")),
         max(V2["d"]["%s_late" % m]["d"] for m in ("all", "sparse", "fast", "recruit")),
         min(V2["d"]["%s_late" % m]["auc_pooled"] for m in ("all", "sparse", "fast", "recruit")),
         max(V2["d"]["%s_late" % m]["auc_pooled"] for m in ("all", "sparse", "fast", "recruit")),
         np.mean([V2["d"]["%s_late" % m]["auc_within_mean"] for m in ("all", "sparse", "fast", "recruit")]),
         rl["d"], P(rl["p_welch"]), rl["auc_within_mean"], V2["d"]["sparse_late"]["d"], V2["d"]["fast_late"]["d"])),
    ("2  Do the units fire together more before an IED or BT?",
     "No. Co-firing beyond the rate does not differ (late window d = %+.2f, P %s; middle %+.2f, P %s)." % (
         V2["d"]["sync_late"]["d"], P(V2["d"]["sync_late"]["p_welch"]), V2["d"]["sync_mid"]["d"],
         P(V2["d"]["sync_mid"]["p_welch"]))),
    ("3  Can a model find the units that matter?",
     "No. Letting a penalized model weigh every unit, inside each mouse, gives AUC %.2f (%s): no subset of units "
     "carries a signal the pooled count misses. IEDs alone: %.2f." % (
         eu2, ", ".join("%s %.2f" % (l, V2["each_unit"][l]["auc"]) for l in IEDP), eu1)),
    ("4  Do the new measures add to current + fast?",
     "Pooled, a little: AUC %.3f \u2192 %.3f (likelihood-ratio P %s). Within mouse, no: %.3f \u2192 %.3f (P %s). IEDs "
     "alone: %.3f \u2192 %.3f pooled (P %s)." % (
         V2["pooled"]["current + fast"]["auc"], V2["pooled"]["current + fast + all five measures"]["auc"], P(ap["p"]),
         V2["within"]["current + fast"]["mean"], V2["within"]["current + fast + all five measures"]["mean"], P(aw["p"]),
         V1["pooled"]["current + fast"]["auc"], V1["pooled"]["current + fast + all five measures"]["auc"],
         P(V1["add_pooled"]["p"]))),
]
for head, body in rows:
    h = put(fig, 0.5, y, head, 7.5, size=6.6, weight="bold")
    h2 = put(fig, 0.5, y + h + 0.05, body, 7.5, size=6.0, color="#374151")
    y += h + h2 + 0.17
put(fig, 0.5, y + 0.05, "So the measure was not the problem. Before an IED or BT the whole dentate fires a little more, "
    "every kind of unit alike, and quiet cells are slightly more often recruited; it is a shift of about a fifth of "
    "an SD, which is clear in the average of hundreds of events and cannot call one event. What tips a single event "
    "into an IED is still the current and the upper blade's fast activity.", 7.5, size=6.3, color=LUMP, weight="bold")
save(pdf, fig, "units_p1")

# ================================================================================================================ p2
fig, y = F_.page("The measures side by side: effect sizes, ROC curves, and the units model inside each mouse",
                 "PREDICTING IEDs \u00b7 EACH EVENT'S FIRING FROM SINGLE UNITS", 2)
y += 0.15
F_.letter(fig, 0.5, y, "a", "Effect size of each measure (IED or IED + BT minus IED+ DS, in pooled SDs), middle and late "
          "windows. 0.2 is a small effect.", width=7.4)
y += 0.3
hs = [Line2D([], [], marker="o", ls="none", ms=4.5, color=LUMP, label="IEDs + BTs vs IED+ DSs"),
      Line2D([], [], marker="o", ls="none", ms=4.5, mfc="white", color=RED, label="IEDs vs IED+ DSs"),
      Line2D([], [], color=FAINT, lw=0.8, ls=(0, (2, 2)), label="no difference")]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(2.4 / 8.5, 1 - y / 11), ncol=3, frameon=False, fontsize=5.4)
y += 0.25
for k, (w, wd) in enumerate((("mid", "middle, 2\u20130.8 s before"), ("late", "late, 0.8\u20130.3 s before"))):
    x0 = 2.4 + k * 2.85
    ax = F_.axes_in(fig, x0, y + 0.18, 2.3, 1.5)
    put(fig, x0, y, wd, 2.3, size=5.8, weight="bold")
    for i, (m, nm) in enumerate(MEAS):
        ax.plot(V2["d"]["%s_%s" % (m, w)]["d"], i - 0.12, "o", ms=4.5, color=LUMP)
        ax.plot(V1["d"]["%s_%s" % (m, w)]["d"], i + 0.12, "o", ms=4.5, mfc="white", color=RED)
        if k == 0:
            put(fig, 0.5, y + 0.18 + (i + 0.5) * 1.5 / len(MEAS) - 0.06, nm, 1.85, size=5.4)
    ax.axvline(0, color=FAINT, lw=0.8, ls=(0, (2, 2)))
    ax.set_ylim(len(MEAS) - 0.5, -0.5)
    ax.set_yticks([])
    ax.set_xlim(-0.3, 0.4)
    ax.set_xlabel("effect size d (higher before IEDs / BTs \u2192)", fontsize=5.2, color="#4b5563")
    clean(ax)
    ax.spines["left"].set_visible(False)
y += 0.18 + 1.5 + 0.5
F_.letter(fig, 0.5, y, "b", "Pooled ROC curves, IEDs + BTs against IED+ DSs (every event one sample; 5-fold "
          "cross-validation \u00d7 10). AUC (95% interval) in the legend.", width=7.4)
y += 0.3
ax = F_.axes_in(fig, 0.95, y, 2.6, 2.6)
ax.plot([0, 1], [0, 1], color=FAINT, lw=0.8, ls=(0, (2, 2)))
hs = []
for nm, col, ls in MOD:
    ax.plot(FPR, C["v2|pooled|%s" % nm], color=col, lw=1.3, ls=ls)
    v = V2["pooled"][nm]
    hs.append(Line2D([], [], color=col, lw=1.6, ls=ls, label="%s  %.2f (%.2f\u2013%.2f)" % (nm, v["auc"], v["lo"],
                                                                                           v["hi"])))
hs.append(Line2D([], [], color=FAINT, lw=0.8, ls=(0, (2, 2)), label="chance (AUC 0.5)"))
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.set_aspect("equal")
ax.set_xlabel("false-positive rate (DSs called IEDs + BTs)", fontsize=5.3, color="#4b5563")
ax.set_ylabel("true-positive rate (IEDs + BTs found)", fontsize=5.3, color="#4b5563")
clean(ax)
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(3.85 / 8.5, 1 - (y + 0.1) / 11), ncol=1, frameon=False,
           fontsize=5.4, handlelength=2.2, labelspacing=0.9)
y += 2.6 + 0.45
F_.letter(fig, 0.5, y, "c", "Each unit as its own predictor, a penalized model inside each mouse (5-fold \u00d7 10): "
          "ROC curve and AUC per mouse, IEDs + BTs against IED+ DSs.", width=7.4)
y += 0.3
for k, l in enumerate(IEDP):
    ax = F_.axes_in(fig, 0.95 + k * 1.45, y + 0.32, 1.15, 1.15)
    ax.plot([0, 1], [0, 1], color=FAINT, lw=0.6, ls=(0, (2, 2)))
    ax.plot(FPR, C["v2|each_unit|%s" % l], color=MCOL[l], lw=1.3)
    ax.text(0.95, 0.06, "AUC %.2f" % V2["each_unit"][l]["auc"], fontsize=5.0, color=MCOL[l], ha="right",
            transform=ax.transAxes, weight="bold")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_aspect("equal")
    ax.set_xticks([0, 0.5, 1])
    ax.set_yticks([0, 0.5, 1])
    ax.set_title("%s: %d units\n%d IEDs + BTs, %d DSs" % (l, U[l]["n_units"], V2["n_pos"][l], V2["n_ds"][l]),
                 fontsize=5.1, color=MCOL[l], weight="bold", pad=3, linespacing=1.35)
    ax.set_xlabel("false-positive rate", fontsize=4.8, color="#4b5563")
    if k == 0:
        ax.set_ylabel("true-positive rate", fontsize=5.0, color="#4b5563")
    clean(ax, 4.6)
save(pdf, fig, "units_p2")
pdf.close()
print("written")
