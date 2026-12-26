"""WHAT SETS UP AN IED, version 2 (12-21): the Final Answer, revised after review.

  python ki6_v2_report.py -> Menus, etc/IED_State_121826/IED_State_Final_Answer_v2.pdf, png/v2_p*.png

Version 1 (ki4_reports.py) stays as it was. Numbers new to version 2 come from ki6_v2_compute.py (ki_v2.json,
v2_curves.npz); the rest from ki3_compute.py and ki5*.
"""
import json
import os
import sys
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Wedge  # noqa: E402
from scipy.optimize import linear_sum_assignment  # noqa: E402

warnings.filterwarnings("ignore")
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F_  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\IED_State_121826"
PNG = os.path.join(OUT, "png")
os.makedirs(PNG, exist_ok=True)
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
R = json.load(open(os.path.join(DATA, "ki_final.json")))
V2 = json.load(open(os.path.join(DATA, "ki_v2.json")))
CV = np.load(os.path.join(TRD, "v2_curves.npz"))
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
P = pd.read_csv(os.path.join(DATA, "ki_pairs_final.csv"))
L2 = json.load(open(os.path.join(DATA, "ki_low2.json")))
L3 = json.load(open(os.path.join(DATA, "ki_low3.json")))
RP = json.load(open(os.path.join(DATA, "ki_ramp.json")))
plt.rcParams.update({"font.family": "Arial", "axes.linewidth": 0.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
                     "xtick.major.size": 2.0, "ytick.major.size": 2.0, "axes.spines.top": False,
                     "axes.spines.right": False, "pdf.fonttype": 42})
INK, SOFT, FAINT = F_.INK, F_.SOFT, "#b9bec7"
WT_C, DS_C, BT_C, IED_C, DIS_C = "#8a8f98", "#2f6db5", "#8e44ad", "#d62728", "#b2245a"
MCOL = {"m13": "#1f6f8b", "m28": "#c47a2c", "m5": "#2a9d8f", "m34": "#7a4fa3", "m3": "#c2185b"}
WTS = {l: c for l, c in zip(CTL, ["#c9ccd1", "#b9bdc4", "#a9aeb6", "#999fa8", "#89909a", "#79808c", "#69717e"])}
COLM = {**WTS, **MCOL}
CM_OUT = LinearSegmentedColormap.from_list("out", ["#0c0b1d", "#261a4b", "#4f2a6f", "#86336f", "#bd4a5f", "#e5764f",
                                                   "#f6aa5f", "#fde3b4"])
CM_IN = LinearSegmentedColormap.from_list("in", ["#081a3a", "#1d4e89", "#6f9fd0", "#e9eef3", "#f7f4ef", "#f0b8a0",
                                                 "#c4473a", "#6b0f14"])
SW = R["state_words"]
N = R["n"]
GAIN = R["gain_log10"]
GLO = V2["gain_lo"]["gain_log10"]
PM = R["per_mouse"]
PT = R["pair_tests"]
G3 = np.array(R["grid_p_dis"])
UW = V2["units_windows"]
QD = V2["quadrants"]
SA = V2["sinks_auc"]
FA = V2["fitted_auc"]
SMC = V2["small"]
FPR = CV["fpr"]
LASTW = len(UW["names"]) - 1


def clean(ax, size=5.4, left=True):
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    for s_ in ("left", "bottom"):
        ax.spines[s_].set_color("#6b7280")
    if not left:
        ax.spines["left"].set_visible(False)
    ax.tick_params(labelsize=size, color="#6b7280", labelcolor="#4b5563")


def put(fig, x, y, txt, w, size=6.0, color=INK, weight="normal"):
    return F_.put(fig, x, y, txt, w, size=size, color=color, weight=weight)


def tile(fig, x, y, w, h, num, head, body, col):
    W_, H_ = fig.get_size_inches()
    fig.add_artist(FancyBboxPatch(((x) / W_, 1 - (y + h) / H_), w / W_, h / H_, boxstyle="round,pad=0.004,rounding_size=0.012",
                                  transform=fig.transFigure, fc="#f7f8fa", ec="#e5e7eb", lw=0.6))
    fig.text((x + 0.14) / W_, 1 - (y + 0.42) / H_, num, fontsize=26, weight="bold", color=col, va="baseline")
    hh = put(fig, x + 0.62, y + 0.14, head, w - 0.75, size=7.4, weight="bold")
    put(fig, x + 0.62, y + 0.2 + hh, body, w - 0.75, size=6.0, color="#374151")


def save(pdf, fig, name):
    pdf.savefig(fig, dpi=300)
    fig.savefig(os.path.join(PNG, name + ".png"), dpi=170)
    plt.close(fig)


def gx(v):
    return "\u00d7%.1f" % (10 ** v)


def pct(d):
    """a log2 difference as a percent change"""
    return "%+.0f%%" % (100 * (2 ** d - 1))


def spread(vals, gap):
    """Label positions: the values themselves, pushed apart to at least `gap`, order kept, centered on the values."""
    v = np.asarray(vals, float)
    o = np.argsort(v)
    p = v[o].copy()
    for i in range(1, len(p)):
        p[i] = max(p[i], p[i - 1] + gap)
    p += np.mean(v[o]) - np.mean(p) if len(p) > 1 else 0.0
    for i in range(1, len(p)):
        p[i] = max(p[i], p[i - 1] + gap)
    out = np.empty_like(p)
    out[o] = p
    return out


def mice_key(fig, x, y, size=5.2, step=0.38):
    for k, lab in enumerate(IEDP):
        put(fig, x + k * step, y, "\u25cf " + lab, 0.4, size=size, color=MCOL[lab], weight="bold")


def dotrows(fig, x, y, w, rh, rows, res, xlim, xlabel, stat_w=0.62, labels=True, lab_w=1.25, bold_last=True,
            shade_rows=()):
    """A horizontal dot plot: one row per measure, one dot per IED+ mouse, a bar at the mean of the mice; the mice
    up and the P on the right. Returns the axes."""
    ax = F_.axes_in(fig, x, y, w, rh * len(rows))
    ax.set_ylim(len(rows) - 0.5, -0.5)
    ax.set_xlim(*xlim)
    ax.axvline(0, color=SOFT, lw=0.6)
    for i in shade_rows:
        ax.axhspan(i - 0.5, i + 0.5, color="#f3e8ee", lw=0, zorder=0)
    for i, (wd, tt_) in enumerate(zip(rows, res)):
        pmv = np.array(tt_["per_mouse"])
        for lab, v in zip(IEDP, pmv):
            vc = max(xlim[0] * 0.97, min(xlim[1] * 0.97, v))
            ax.scatter(vc, i, s=13, color=MCOL[lab], edgecolor="white", lw=0.3, zorder=3,
                       marker=("o" if xlim[0] <= v <= xlim[1] else (">" if v > 0 else "<")))
        ax.plot([tt_["mean_diff"]] * 2, [i - 0.32, i + 0.32], color=INK, lw=1.2, zorder=4)
        if labels:
            put(fig, x - lab_w - 0.05, y + (i + 0.5) * rh - 0.06, wd, lab_w, size=5.4,
                weight=("bold" if (bold_last and i == len(rows) - 1) else "normal"))
        sig = tt_["p"] < 0.05
        put(fig, x + w + 0.05, y + (i + 0.5) * rh - 0.06, "%d/5 \u00b7 P %s" % (tt_["mice_up"], F_.pnum(tt_["p"])), stat_w,
            size=5.2, color=(DIS_C if sig else "#6b7280"), weight=("bold" if sig else "normal"))
    ax.set_yticks([])
    ax.set_xlabel(xlabel, fontsize=5.4, color="#4b5563")
    clean(ax, 5.0, left=False)
    return ax


g_ied = [GAIN[l] for l in IEDP]
g_wt = [GAIN[l] for l in CTL]
gl_ied = [GLO[l] for l in IEDP]
gl_wt = [GLO[l] for l in CTL]
low = R["low_input"]
pct_low = 100.0 * low["n_dis_low"] / low["n_dis"]
FO = V2["fire_odds"]
SI = V2["sinks_interaction"]
F_.FOOTER = ("What sets up an IED \u00b7 version 2 \u00b7 7 WT and 5 IED+ recordings, %d events, %d discharges \u00b7 "
             "spike level \u00b7 exploratory, P values uncorrected \u00b7 2026-12-21" % (N["events"], N["bt"] + N["ied"]))
fit_ci = FA["current (both sinks, with interaction)"]
fit_ca = FA["current (both sinks, added)"]
fit_cs = FA["current + state"]
fit_cis = FA["current (with interaction) + state"]
mean_auc = {k: float(np.mean(list(v.values()))) for k, v in SA["unfitted"].items()}
# lower-sink odds per doubling at three sizes of the upper sink (the interaction model)
lo_or = {u: float(SI["or_lower"] * np.exp(SI["coef"] * u)) for u in (-1, 0, 1)}
Ew =E[E.grp == "ctl"].copy()
Ew["low"] = Ew.input < Ew.lab.map(Ew.groupby("lab").input.median())
n_wt_low = int(Ew.low.sum())
n_wt_fast_top = 0
for l in CTL:
    q = Ew[(Ew.lab == l) & Ew.low]
    tt = pd.qcut(q.S3.rank(method="first"), 3, labels=False)
    n_wt_fast_top += int((tt == 2).sum())

pdf = PdfPages(os.path.join(OUT, "IED_State_Final_Answer_v2.pdf"))
# =================================================================================================== p1: Q and A
fig, y = F_.page("Version 2: the questions from the review, answered", "THE FINAL ANSWER \u00b7 VERSION 2", 1)
y += 0.1
put(fig, 0.5, y, "Each question in short, its answer, and the page that shows it. New analyses: the lower blade's gain, "
    "the dentate's firing window by window, both sinks together as one predictor, the small currents mouse by mouse, "
    "and the ROC curves.", 7.5, size=6.4, color="#374151")
y += 0.45
uw_d, uw_w = UW["vs_ds2"], UW["vs_wt"]
qa = [
    ("1b \u00b7 What is the y-axis?",
     "Each mouse's fast power (250\u2013475 Hz) at one fixed sink, the WT median upper sink, as a multiple of the median "
     "WT mouse's. \u00d71 is a typical WT mouse; \u00d74 is four times its fast power at the same current. Relabeled.",
     "page 3"),
    ("1c\u2013d \u00b7 The same for the lower DS2 sink: is the result different?",
     "No. At the lower sink every IED+ mouse is again above every WT mouse (\u00d7%.1f\u2013\u00d7%.1f against "
     "\u00d7%.1f\u2013\u00d7%.1f; exact Mann-Whitney P %.4f, complete separation), and the mice rank the same way at the "
     "two blades (r = %.2f across the 12 mice). The gap is narrower at the lower blade: m34 \u00d7%.1f against WT m2 "
     "\u00d7%.1f." % (10 ** min(gl_ied), 10 ** max(gl_ied), 10 ** min(gl_wt), 10 ** max(gl_wt), V2["gain_lo"]["mw_p"],
                      V2["gain_r_up_lo"], 10 ** GLO["m34"], 10 ** GLO["m2"]),
     "page 3"),
    ("2a \u00b7 What is compared? What are 0 and the dashed line?",
     "Each discharge against the dentate spike of the same mouse with the closest pair of sinks (same current). A dot "
     "is one mouse's mean difference, in that measure's within-mouse spread (z); the black bar is the mean of the five "
     "mice; 0, the dashed line, is no difference.",
     "page 4"),
    ("2b \u00b7 Is \u201cdischarge\u201d the IEDs of the IED+ group?",
     "Discharges are all the BTs and IEDs of the IED+ mice (%d: %d BTs, %d IEDs). WT mice have none. Relabeled." % (
         N["bt"] + N["ied"], N["bt"], N["ied"]),
     "page 4"),
    ("2c \u00b7 Is the main difference in the last second?",
     "Yes. Against its own-mouse partner, a discharge's dentate fires more from 1 s to 0.2 s before: the last second "
     "%s (%d/5 mice, P %s); 0.5\u20130.2 s %s (%d/5, P %s). 2\u20131 s leans the same way (%d/5, P %s); 3\u20132 s and "
     "the last 200 ms do not differ. Against its WT partner the last second is %s (%d/5, P %s). Each doubling of that "
     "firing multiplies the odds of a discharge by %.2f (%.2f\u2013%.2f; P %s), both sinks in the model. In WT no level "
     "of firing gives a discharge." % (
         pct(uw_d[LASTW]["mean_diff"]), uw_d[LASTW]["mice_up"], F_.pnum(uw_d[LASTW]["p"]), pct(uw_d[3]["mean_diff"]),
         uw_d[3]["mice_up"], F_.pnum(uw_d[3]["p"]), uw_d[1]["mice_up"], F_.pnum(uw_d[1]["p"]),
         pct(uw_w[LASTW]["mean_diff"]), uw_w[LASTW]["mice_up"], F_.pnum(uw_w[LASTW]["p"]), FO["or_per_doubling"],
         FO["ci"][0], FO["ci"][1], F_.pnum(FO["p"])),
     "page 4"),
    ("3 \u00b7 Both sinks big, in combination, as the predictor",
     "Discharges do gather where both sinks are big: %d of %d (%.0f%%) sit there, where %.0f%% of events are a "
     "discharge against %.0f\u2013%.0f%% in the other three quadrants (highest in %d/5 mice). The two sinks interact "
     "(P %s): the lower sink raises the odds only when the upper sink is big. As a single number, though, \u201cboth "
     "big\u201d (the smaller of the two sinks) does not beat the upper sink alone (AUC %.2f against %.2f), because on most "
     "events the two sinks rise together. Fitted with their interaction, the two sinks reach AUC %.2f, against %.2f "
     "for the two added." % (
         QD["n_dis"]["both_big"], N["bt"] + N["ied"], 100 * QD["n_dis"]["both_big"] / (N["bt"] + N["ied"]),
         100 * QD["mean_p"]["both_big"], 100 * min(QD["mean_p"][k] for k in ("both_small", "upper_only", "lower_only")),
         100 * max(QD["mean_p"][k] for k in ("both_small", "upper_only", "lower_only")), QD["both_big_highest"],
         F_.pnum(SI["p"]), mean_auc["both_min"], mean_auc["upper"], fit_ci["mean_within"], fit_ca["mean_within"]),
     "pages 5, 9"),
    ("4a \u00b7 Is the color code right? Sinks are blue.",
     "It was reversed in version 1. Sinks are now blue and sources red.", "page 6"),
    ("4b \u00b7 What does \u201cwake up\u201d mean?",
     "That the upper blade's 100\u2013220 Hz activity rises above its own baseline, from about 130 ms before the peak. "
     "Relabeled.", "page 6"),
    ("4 \u00b7 Show the interpretation more clearly",
     "A new page shows it mouse by mouse. The timing part holds in every mouse (weakly in m3 and m34): the small "
     "discharges land on an upper blade already firing fast, and WT small-current dentate spikes pass through equally "
     "fast moments without one. The "
     "seconds-long part is weaker than version 1 said: inside the small currents alone the slower measures lean the same "
     "way in 3\u20134 of 5 mice but are not clear. The conclusion now says so.", "page 7"),
    ("Flower \u00b7 Clearer definitions; m2",
     "Redrawn, with every petal defined at the bottom of the page. m2 stays in; the lab notes it may have had health "
     "issues, and the page no longer singles it out as proof.", "page 8"),
    ("Prediction \u00b7 The AUC for current + state; does the two-sink combination help? The ROC curves",
     "Current + state: %s (mean %.2f). With the two sinks' interaction: mean %.2f. The combination helps the current "
     "alone (%.2f \u2192 %.2f), almost all of it in m3 (%.2f \u2192 %.2f), and adds little once the state is in. ROC "
     "curves are plotted per mouse." % (
         ", ".join("%s %.2f" % (l, fit_cs["within"][l]) for l in IEDP), fit_cs["mean_within"], fit_cis["mean_within"],
         fit_ca["mean_within"], fit_ci["mean_within"], fit_ca["within"]["m3"], fit_ci["within"]["m3"]),
     "page 9"),
]
for q_, a_, pg in qa:
    h = put(fig, 0.5, y, q_, 7.5, size=6.8, weight="bold", color=DIS_C)
    h2 = put(fig, 0.7, y + h + 0.04, a_ + "  (" + pg + ")", 7.2, size=6.2, color="#374151")
    y += h + h2 + 0.2
save(pdf, fig, "v2_p1")

# =================================================================================================== p2: the summary
fig, y = F_.page("The same entorhinal current becomes an IED when three things meet: a circuit that amplifies, a "
                 "dentate that is already active, and enough current", "THE FINAL ANSWER \u00b7 WHAT SETS UP AN IED", 2)
y += 0.1
put(fig, 0.5, y, "The question. In the IED+ mice the same pair of entorhinal (DS2) sinks sometimes gives a dentate "
    "spike and sometimes a borderline transient (BT) or an IED, even when the current is small; in WT it never gives "
    "an IED. What is different at the moments it does? We looked at every event (%d) and at what the dentate was "
    "doing before each one, after Klorig et al.'s pre-stimulus battery." % N["events"], 7.5, size=6.4, color="#374151")
y += 0.62
tw = 2.42
tile(fig, 0.5, y, tw, 1.3, "1", "A circuit that amplifies",
     "At the same sink, every IED+ mouse's dentate spikes carry %s\u2013%s the fast power of the median WT mouse at the "
     "upper blade, %s\u2013%s at the lower. No WT mouse passes %s and %s. All 5 IED+, none of 7 WT, at both blades." % (
         gx(min(g_ied)), gx(max(g_ied)), gx(min(gl_ied)), gx(max(gl_ied)), gx(max(g_wt)), gx(max(gl_wt))), DS_C)
tile(fig, 0.5 + tw + 0.12, y, tw, 1.3, "2", "A dentate already active",
     "Before a discharge, against a dentate spike of the same current in the same mouse: more interneuron firing, "
     "bursting and firing over the 2 s before (most of it in the last second), and more upper-blade 100\u2013220 Hz in "
     "the 130\u201330 ms before. Together: all 5 IED+ mice (P %s); each alone in 4\u20135 of 5." % F_.pnum(PT["state"]["p"]),
     DIS_C)
tile(fig, 0.5 + 2 * (tw + 0.12), y, tw, 1.3, "3", "Enough current",
     "A bigger current raises the odds, most when both sinks are big (%.0f%% of discharges). But %.0f%% (%d of %d) "
     "come on a current smaller than the mouse's typical dentate spike. Current sets the odds; it is not the cause. "
     "What tips the small ones: pages 6\u20137." % (100 * QD["n_dis"]["both_big"] / low["n_dis"], pct_low,
                                                  low["n_dis_low"], low["n_dis"]), BT_C)
y += 1.6
F_.letter(fig, 0.5, y, "a", "Current and state set the odds together \u2014 but only where the circuit amplifies.",
          width=7.4)
y += 0.2
for k, (lab_, Gm, col) in enumerate((("IED+ mice (5): share of events that are a BT or an IED", G3, DIS_C),
                                       ("WT mice (7): the same, with the same split", np.zeros((3, 3)), WT_C))):
    ax = F_.axes_in(fig, 0.95 + k * 3.7, y + 0.18, 2.6, 2.4)
    ax.imshow(Gm, cmap=CM_OUT, vmin=0, vmax=0.4, origin="lower", aspect="auto")
    for a in range(3):
        for b in range(3):
            ax.text(b, a, "%.0f%%" % (100 * Gm[a, b]), ha="center", va="center", fontsize=9, weight="bold",
                    color=("white" if Gm[a, b] < 0.25 else INK))
    ax.set_xticks([0, 1, 2])
    ax.set_xticklabels(["quiet", "middle", "active"], fontsize=6)
    ax.set_yticks([0, 1, 2])
    ax.set_yticklabels(["small", "middle", "large"], fontsize=6)
    ax.set_xlabel("dentate state before the event (thirds, within mouse)", fontsize=6, color="#4b5563")
    ax.set_ylabel("entorhinal current, both sinks (thirds)", fontsize=6, color="#4b5563")
    for s_ in ax.spines.values():
        s_.set_visible(False)
    ax.tick_params(length=0)
    fig.text((0.95 + k * 3.7) / 8.5, 1 - (y + 0.1) / 11, lab_, fontsize=6.6, weight="bold", color=col)
y += 3.05
put(fig, 0.5, y, "Read the left grid bottom-left to top-right: a small current arriving on a quiet dentate becomes a "
    "discharge %.0f%% of the time; a large current on an active dentate, %.0f%%. Each step in either direction raises "
    "the odds, and an active state triples them even at small currents (%.0f%% \u2192 %.0f%%). In WT the same "
    "currents and the same range of states never make one (right grid). The state shifts the odds; the amplifying "
    "circuit is what lets it matter. (Current: the mean of the two sinks; state: the state index, page 8.)" % (
        100 * G3[0, 0], 100 * G3[2, 2], 100 * G3[0, 0], 100 * G3[0, 2]), 7.5, size=6.4)
y += 0.92
put(fig, 0.5, y, "What it means", 7.5, size=7.4, weight="bold")
put(fig, 0.5, y + 0.2, "No single hidden switch decides it. The KO circuit is the permissive ground (it amplifies every "
    "entorhinal volley); within it, a discharge comes when the volley lands on a dentate that is already firing and "
    "bursting \u2014 more synchronous population activity, the substrate for a population burst \u2014 and the bigger "
    "the volley, the likelier. This fits the KO granule cells' known burst firing and lost fast "
    "afterhyperpolarization (Abdulkareem et al., 2026): the moments of high activity are when bursting cells are "
    "closest to recruiting each other.", 7.5, size=6.2, color="#374151")
_rp = RP["windows"]["up_-130_-30"]
put(fig, 0.5, y + 1.05, "The small currents", 7.5, size=7.4, weight="bold")
put(fig, 0.5, y + 1.25, "The discharges that ride a small current (%d) are not a different kind of event: the same two "
    "entorhinal sinks, of the same size as their matched dentate spikes, with no consistent extra current elsewhere "
    "and no other starting depth. What sets them apart is the moment they arrive: from about 130 ms before, the upper "
    "blade is already firing fast (100\u2013220 Hz higher in all 5 mice, P %s). WT small-current dentate spikes pass "
    "through equally fast moments and none becomes a discharge. The slower, seconds-long activity leans the same way "
    "but is not clear inside the small currents alone (pages 6\u20137)." % (L3["n_pairs"], F_.pnum(_rp["p"])),
    7.5, size=6.2, color="#374151")
save(pdf, fig, "v2_p2")

# =================================================================================================== p3: the circuit
fig, y = F_.page("1 \u00b7 The circuit: at the same sink every IED+ mouse makes more fast power than any WT mouse "
                 "\u2014 %s\u2013%s at the upper blade, %s\u2013%s at the lower" % (
                     gx(min(g_ied)), gx(max(g_ied)), gx(min(gl_ied)), gx(max(gl_ied))),
                 "THE FINAL ANSWER \u00b7 THE CIRCUIT", 3)


def gain_pair(fig, y, letters, site, G, fits, xref, xlabel, ylabel_a, title_a, title_b):
    F_.letter(fig, 0.5, y, letters[0], title_a, width=4.2)
    F_.letter(fig, 5.1, y, letters[1], title_b, width=2.9)
    y += 0.15
    ax = F_.axes_in(fig, 0.95, y, 3.6, 2.3)
    for lab in CTL + IEDP:
        b = fits[lab]["b"]
        gx_ = np.exp(np.linspace(np.log(max(fits[lab]["x5"], 0.6)), np.log(fits[lab]["x95"]), 40))
        ax.plot(gx_, np.polyval(b, gx_), color=COLM[lab], lw=(2.0 if lab in IEDP else 1.4), alpha=0.95)
        ax.text(gx_[-1] * 1.03, np.polyval(b, gx_[-1]), lab, fontsize=5.0, color=COLM[lab], va="center")
    ax.axvline(xref, color=INK, lw=0.6, ls=(0, (3, 2)))
    ax.set_xscale("log")
    ax.set_xticks([2, 5, 10, 20])
    ax.set_xticklabels(["2", "5", "10", "20"])
    ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_xlabel(xlabel, fontsize=6, color="#4b5563")
    ax.set_ylabel(ylabel_a, fontsize=6, color="#4b5563")
    clean(ax)
    ax = F_.axes_in(fig, 5.45, y, 2.4, 2.3)
    gi_ = [G[l] for l in IEDP]
    gw_ = [G[l] for l in CTL]
    for gi, (labs_, nm) in enumerate(((CTL, "WT (7)"), (IEDP, "IED+ (5)"))):
        xs = gi + np.linspace(-0.15, 0.15, len(labs_))
        ly = spread([G[l] / np.log10(2) for l in labs_], 0.13)
        for x_, l, yl_ in zip(xs, labs_, ly):
            ax.scatter(x_, 10 ** G[l], s=44, color=COLM[l], edgecolor="white", lw=0.6, zorder=3)
            ax.plot([x_ + 0.04, gi + 0.25], [10 ** G[l], 2 ** yl_], color=COLM[l], lw=0.4, alpha=0.7)
            ax.text(gi + 0.27, 2 ** yl_, l, fontsize=4.8, color=COLM[l], va="center")
    ax.axhspan(10 ** max(gw_), 10 ** min(gi_), color="#f3e8ee", lw=0, zorder=0)
    ax.text(0.5, np.sqrt(10 ** max(gw_) * 10 ** min(gi_)), "gap", ha="center", va="center", fontsize=6, color=DIS_C)
    ax.axhline(1, color=FAINT, lw=0.5, ls=(0, (2, 2)))
    ax.set_yscale("log", base=2)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda t_, _p: "\u00d7%g" % t_))
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["WT (7)", "IED+ (5)"], fontsize=6)
    ax.set_xlim(-0.5, 1.6)
    ax.set_ylabel("fast power at the dashed sink in %s,\nas a multiple of the median WT mouse (\u00d71)" % (
        "a" if site == "up" else "c"), fontsize=5.8, color="#4b5563")
    clean(ax)
    return y + 2.75


y += 0.35
y = gain_pair(fig, y, "ab", "up", GAIN, V2["gain_up"]["fits"], V2["gain_up"]["xref"],
              "upper DS2 sink (\u00d7 the recording's own noise)", "fast power 250\u2013475 Hz at the upper sink\n(log10 vs baseline)",
              "Upper blade (version 1). Each mouse's dentate spikes: fast power against the upper sink (its own "
              "least-squares line); the dashed line is the WT median upper sink.",
              "Each mouse's line read at the dashed line: its fast power there, \u00d7 the median WT mouse's.")
y += 0.4
y = gain_pair(fig, y, "cd", "lo", GLO, V2["gain_lo"]["fits"], V2["gain_lo"]["xref"],
              "lower DS2 sink (\u00d7 the recording's own noise)", "fast power 250\u2013475 Hz at the lower sink\n(log10 vs baseline)",
              "Lower blade (new). The same, with the lower sink and the fast power at the lower sink; the dashed line "
              "is the WT median lower sink.",
              "Each mouse's lower-blade line read at its dashed line.")
y += 0.25
put(fig, 0.5, y, "How to read b and d. Each mouse's line (a, c) is read at one fixed current, the WT median sink (the "
    "dashed line), where most dentate spikes of both groups fall. The dot is the fast power a dentate spike of that "
    "mouse carries there, as a multiple of the median WT mouse: \u00d71 is a typical WT mouse, \u00d74 four times its "
    "fast power for the same current.", 5.0, size=6.0, color="#374151")
put(fig, 0.5, y + 0.62, "Is the lower blade different? No. Upper blade: the five IED+ mice give %s; the seven WT %s to %s. "
    "Lower blade: IED+ %s; WT %s to %s. Exact Mann-Whitney, 7 against 5: P %.4f at both blades, the smallest it can "
    "reach (complete separation). The mice rank the same way at the two blades (e: r = %.2f), and the slopes do not "
    "differ by group at the lower blade either (P %.2f), so the IED+ lines are lifted rather than steepened. The gap "
    "is narrower at the lower blade (m34 %s against WT m2 %s)." % (
        ", ".join(gx(GAIN[l]) for l in IEDP), gx(min(g_wt)), gx(max(g_wt)), ", ".join(gx(GLO[l]) for l in IEDP),
        gx(min(gl_wt)), gx(max(gl_wt)), V2["gain_lo"]["mw_p"], V2["gain_r_up_lo"], V2["gain_lo"]["slope_mw_p"],
        gx(GLO["m34"]), gx(GLO["m2"])), 5.0, size=6.0)
F_.letter(fig, 5.75, y - 0.02, "e", "Upper against lower.", width=2.0)
ax = F_.axes_in(fig, 6.1, y + 0.12, 1.65, 1.45)
for l in CTL + IEDP:
    ax.scatter(10 ** GAIN[l], 10 ** GLO[l], s=26, color=COLM[l], edgecolor="white", lw=0.5, zorder=3)
_lab = IEDP + ["m2"]
for l, yl_ in zip(_lab, spread([GLO[l] / np.log10(2) for l in _lab], 0.2)):
    ax.text(10 ** GAIN[l] * 1.09, 2 ** yl_, l, fontsize=4.6, color=COLM[l], va="center")
ax.set_xscale("log", base=2)
ax.set_yscale("log", base=2)
for a_ in (ax.xaxis, ax.yaxis):
    a_.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda t_, _p: "\u00d7%g" % t_))
ax.set_xlabel("upper blade (b)", fontsize=5.4, color="#4b5563")
ax.set_ylabel("lower blade (d)", fontsize=5.4, color="#4b5563")
clean(ax, 5.0)
save(pdf, fig, "v2_p3")

# =================================================================================================== p4: the moment
TR = {lab: np.load(os.path.join(TRD, "%s_traces.npz" % lab)) for lab in CTL + IEDP}
pos = E.groupby("lab").cumcount().to_numpy()
W = E[E.grp == "ctl"]
cases = E.loc[P.case]
r_, c_ = linear_sum_assignment(((cases[["up_in", "lo_in"]].to_numpy()[:, None] -
                                 W[["up_in", "lo_in"]].to_numpy()[None]) ** 2).sum(-1))
wt_partner = W.index[c_]
fig, y = F_.page("2 \u00b7 The moment: before a discharge the dentate is already firing, bursting and fast \u2014 in "
                 "all five IED+ mice, against a dentate spike of the same current; the firing differs mostly in the "
                 "last second", "THE FINAL ANSWER \u00b7 THE MOMENT", 4)
y += 0.35
F_.letter(fig, 0.5, y, "a", "Each discharge (a BT or an IED) minus the dentate spike of its own mouse with the closest "
          "pair of sinks (so the same current). One dot per mouse: its mean difference.", width=7.4)
y += 0.15
keys = ["S1", "S2", "S3", "S4", "state"]
words = [SW["S1"], SW["S2"], "upper-blade 100\u2013220 Hz, 130\u201330 ms before", SW["S4"],
         "the state index (the four together)"]
for k, (key, wd) in enumerate(zip(keys, words)):
    ax = F_.axes_in(fig, 0.95 + k * 1.42, y + 0.32, 1.12, 1.5)
    for lab in IEDP:
        d = PM[lab][key]["pair_mean_diff"]
        ax.scatter(0, d, s=34, color=MCOL[lab], edgecolor="white", lw=0.5, zorder=3)
    ax.axhline(0, color=SOFT, lw=0.7, ls=(0, (2, 2)))
    mu = np.mean([PM[l][key]["pair_mean_diff"] for l in IEDP])
    ax.plot([-0.25, 0.25], [mu, mu], color=INK, lw=1.6)
    ax.set_xlim(-0.6, 0.6)
    ax.set_xticks([])
    lo_ = min(-0.2, min(PM[l][key]["pair_mean_diff"] for l in IEDP) - 0.1)
    ax.set_ylim(lo_, max(0.9, max(PM[l][key]["pair_mean_diff"] for l in IEDP) + 0.15))
    clean(ax, 5.0)
    if k == 0:
        ax.set_ylabel("discharge minus its matched\ndentate spike (within-mouse z)", fontsize=5.6, color="#4b5563")
    put(fig, 0.95 + k * 1.42 - 0.05, y - 0.02, wd, 1.3, size=5.8, weight="bold",
        color=(DIS_C if key == "state" else INK))
    pt = PT[key]
    fig.text((0.95 + k * 1.42 + 0.56) / 8.5, 1 - (y + 1.96) / 11, "%d/5 up \u00b7 P %s" % (pt["mice_up"], F_.pnum(pt["p"])),
             ha="center", fontsize=5.6, color=(DIS_C if pt["p"] < 0.05 else SOFT), weight="bold")
hs = [Line2D([], [], ls="", marker="o", ms=4.5, mfc=MCOL[l], mec="white", label=l) for l in IEDP]
hs += [Line2D([], [], color=INK, lw=1.6, label="mean of the five mice"),
       Line2D([], [], color=SOFT, lw=0.7, ls=(0, (2, 2)), label="0: no difference")]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.95 / 8.5, 1 - (y + 2.08) / 11), ncol=7, frameon=False,
           fontsize=5.6, handletextpad=0.3, columnspacing=1.0)
put(fig, 0.95, y + 2.32, "z: the pair difference in units of the measure's spread over the mouse's own events (median and "
    "MAD), so the five mice share one scale. %d matched pairs; within-mouse sign-flip permutation, each mouse weighted "
    "the same." % N["pairs"], 6.9, size=5.5, color=SOFT)
y += 2.85
F_.letter(fig, 0.5, y, "b", "The dentate's units over the 3 s before: IED+ discharges, their partners in the same mouse "
          "and their WT partners (all at the same current).", width=7.4)
y += 0.15
t = TR["m13"]["t"]
ax = F_.axes_in(fig, 0.95, y, 4.3, 1.95)
curves = {"discharge": [], "ds2": []}
for lab in IEDP:
    pp = P[P.lab == lab]
    tr = TR[lab]["cells_dg"].astype(float)
    curves["discharge"].append(np.nanmean(np.log2(tr[pos[pp.case]] + 0.25), axis=0))
    curves["ds2"].append(np.nanmean(np.log2(tr[pos[pp.ds2]] + 0.25), axis=0))
wtc = [np.log2(TR[E.lab[idx]]["cells_dg"][pos[idx]].astype(float) + 0.25) for idx in wt_partner]
LBL = {"discharge": "IED+ discharges (BTs and IEDs)", "ds2": "IED+ dentate spikes (DS2), same mouse, same current",
       "wt": "WT dentate spikes (DS2), same current"}
cols3 = {"discharge": DIS_C, "ds2": DS_C, "wt": WT_C}
k25 = np.ones(8) / 8
ax.axvspan(-1.0, -0.04, color="#f3e8ee", lw=0, zorder=0)
for nm in ("wt", "ds2", "discharge"):
    if nm == "wt":
        m = np.nanmean(wtc, axis=0)
        se = np.nanstd(wtc, axis=0) / np.sqrt(len(wtc))
    else:
        A = np.array(curves[nm])
        m, se = A.mean(axis=0), A.std(axis=0, ddof=1) / np.sqrt(len(A))
    ms = np.convolve(m, k25, mode="same")
    ax.fill_between(t, ms - se, ms + se, color=cols3[nm], alpha=0.15, lw=0)
    ax.plot(t, ms, color=cols3[nm], lw=1.8, label=LBL[nm])
ax.set_xlim(-3, -0.05)
ax.set_ylim(-0.5, 1.1)
ax.axhline(0, color=FAINT, lw=0.5, ls=(0, (2, 2)))
ax.text(-0.52, 1.05, "the last second", fontsize=5.0, color=DIS_C, ha="center", va="top")
ax.set_xlabel("s before the event's peak", fontsize=6, color="#4b5563")
ax.set_ylabel("dentate units, log2 rate\nvs the session (0 = session rate)", fontsize=5.8, color="#4b5563")
h_, l_ = ax.get_legend_handles_labels()
ax.legend(h_[::-1], l_[::-1], fontsize=5.4, frameon=False, loc="upper left")
clean(ax)
put(fig, 5.55, y + 0.05, "All dentate units (both blades and the hilus), 25 ms bins smoothed over 200 ms, mice "
    "averaged (the WT line: each discharge's WT partner). The rise in the last ~0.1 s belongs to the event itself and "
    "is shared by all three. Before it, the discharge's line runs above both partners' through the last second (pink); "
    "further out the three are close. c tests this window by window.", 2.35, size=5.9, color="#374151")
y += 2.42
F_.letter(fig, 0.5, y, "c", "The units, window by window: each discharge minus its partner (log2 rate; dots: mice).",
          width=5.0)
F_.letter(fig, 5.85, y, "d", "Share of events that are a discharge, by the last second's firing.", width=2.2)
y += 0.32
rows_w = UW["names"]
rh = 0.2
put(fig, 1.95, y - 0.17, "minus its own-mouse DS2 partner", 1.5, size=5.6, weight="bold", color=DS_C)
dotrows(fig, 1.95, y, 1.25, rh, rows_w, UW["vs_ds2"], (-0.6, 0.9), "difference, log2 (0.2 = +15%)", lab_w=1.4,
        shade_rows=(LASTW,))
put(fig, 4.0, y - 0.17, "minus its WT partner", 1.5, size=5.6, weight="bold", color=WT_C)
dotrows(fig, 4.0, y, 1.25, rh, rows_w, UW["vs_wt"], (-0.6, 0.9), "difference, log2", labels=False,
        shade_rows=(LASTW,))
mice_key(fig, 0.5, y + rh * len(rows_w) + 0.32, size=5.0, step=0.36)
ax = F_.axes_in(fig, 6.25, y - 0.05, 1.55, 1.25)
pf = V2["p_by_fire"]
xs = [0, 1, 2]
for lab in IEDP:
    ax.plot(xs, [100 * v for v in pf["per_mouse"][lab]], color=MCOL[lab], lw=0.7, alpha=0.6)
ax.plot(xs, [100 * v for v in pf["ied_mean"]], "-o", color=DIS_C, lw=1.8, ms=3.8, mec="white", label="IED+")
ax.plot(xs, [100 * v for v in pf["wt_mean"]], "-o", color=WT_C, lw=1.8, ms=3.8, mec="white", label="WT")
ax.set_xticks(xs)
ax.set_xticklabels(["low", "mid", "high"], fontsize=5.2)
ax.set_xlabel("dentate firing, last second\n(thirds, within mouse)", fontsize=5.2, color="#4b5563")
ax.set_ylabel("% discharges", fontsize=5.4, color="#4b5563")
ax.set_ylim(-1.5, 32)
ax.legend(fontsize=5.0, frameon=False, loc="upper left")
clean(ax, 5.0)
y += rh * len(rows_w) + 0.6
put(fig, 0.5, y, "The difference sits in the last second before the event: against its own-mouse partner, %s over "
    "1 s\u201340 ms (%d/5 mice, P %s) and %s at 0.5\u20130.2 s (%d/5, P %s); 2\u20131 s leans the same way (P %s); "
    "3\u20132 s and the final 200\u201340 ms do not differ. Against WT partners the IED+ dentate fires more from 2 s "
    "on, in 5/5 mice. With both sinks in a logistic model (a constant per mouse), each doubling of the last second's "
    "firing multiplies the odds of a discharge by %.2f (95%% CI %.2f\u2013%.2f, P %s; per mouse %s). The rise is real "
    "but modest on its own (d: %.0f%% \u2192 %.0f%%, rising in %d/5 mice): it is one part of the state, and in WT no "
    "level of firing gives a discharge." % (
        pct(uw_d[LASTW]["mean_diff"]), uw_d[LASTW]["mice_up"], F_.pnum(uw_d[LASTW]["p"]), pct(uw_d[3]["mean_diff"]),
        uw_d[3]["mice_up"], F_.pnum(uw_d[3]["p"]), F_.pnum(uw_d[1]["p"]), FO["or_per_doubling"], FO["ci"][0],
        FO["ci"][1], F_.pnum(FO["p"]), ", ".join("%s %.2f" % (l, FO["per_mouse"][l]) for l in IEDP),
        100 * pf["ied_mean"][0], 100 * pf["ied_mean"][2], pf["ied_rising"]), 7.5, size=6.0, color="#374151")
save(pdf, fig, "v2_p4")

# =================================================================================================== p5: the current
fig, y = F_.page("3 \u00b7 The current sets the odds, most when both sinks are big \u2014 but %.0f%% of discharges ride "
                 "a current smaller than the mouse's typical dentate spike" % pct_low,
                 "THE FINAL ANSWER \u00b7 THE CURRENT", 5)
y += 0.35
F_.letter(fig, 0.5, y, "a", "Every IED+ event's two sinks (each against its mouse's median dentate spike).", width=3.6)
F_.letter(fig, 4.4, y, "b", "Share of events that are a discharge, by both sinks together, mouse by mouse.", width=3.6)
y += 0.15
I = E[E.grp == "ied"].copy()
med_ds = I[I.dis == 0].groupby("lab")[["up_in", "lo_in"]].median()
I["up_r"] = I.up_in / I.lab.map(med_ds.up_in)
I["lo_r"] = I.lo_in / I.lab.map(med_ds.lo_in)
ax = F_.axes_in(fig, 0.95, y, 3.0, 2.8)
d0 = I[I.dis == 0]
ax.scatter(d0.up_r.clip(0.1, 8), d0.lo_r.clip(0.1, 8), s=2.5, color="#c9d6e6", lw=0, rasterized=True, label="DS2")
for k, c in (("BT", BT_C), ("IED", IED_C)):
    d1 = I[I.kind == k]
    ax.scatter(d1.up_r.clip(0.1, 8), d1.lo_r.clip(0.1, 8), s=9, color=c, edgecolor="white", lw=0.3, label=k, zorder=3)
ax.axvline(1, color=INK, lw=0.6, ls=(0, (3, 2)))
ax.axhline(1, color=INK, lw=0.6, ls=(0, (3, 2)))
ax.fill_between([1, 8], 1, 8, color="#fbeee0", alpha=0.7, lw=0, zorder=0)
QW = {"both_big": "both big", "upper_only": "upper only", "lower_only": "lower only", "both_small": "both small"}
for qk, (xx, yy, ha, va) in {"both_big": (7.6, 7.6, "right", "top"), "upper_only": (7.6, 0.11, "right", "bottom"),
                             "lower_only": (0.11, 7.6, "left", "top"), "both_small": (0.11, 0.11, "left", "bottom")}.items():
    ax.text(xx, yy, "%s: %.0f%% are discharges\n%d of all %d discharges" % (
        QW[qk], 100 * QD["mean_p"][qk], QD["n_dis"][qk], low["n_dis"]), fontsize=4.8, ha=ha, va=va,
        color=(DIS_C if qk == "both_big" else "#4b5563"), weight=("bold" if qk == "both_big" else "normal"), zorder=5)
ax.set_xscale("log")
ax.set_yscale("log")
ax.set_xlim(0.1, 8)
ax.set_ylim(0.1, 8)
for a_ in (ax.xaxis, ax.yaxis):
    a_.set_major_locator(matplotlib.ticker.FixedLocator([0.1, 0.2, 0.5, 1, 2, 5]))
    a_.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda t_, _p: "\u00d7%g" % t_))
    a_.set_minor_formatter(matplotlib.ticker.NullFormatter())
ax.set_xlabel("upper sink, \u00d7 the mouse's median DS2", fontsize=6, color="#4b5563")
ax.set_ylabel("lower sink, \u00d7 the mouse's median DS2", fontsize=6, color="#4b5563")
ax.legend(fontsize=5.4, frameon=False, loc="upper left", bbox_to_anchor=(0.0, 0.86), markerscale=1.5)
clean(ax)
ax = F_.axes_in(fig, 4.75, y, 3.0, 2.8)
I["in_r"] = (I.up_r.clip(lower=0.05) * I.lo_r.clip(lower=0.05)) ** 0.5
for lab in IEDP:
    q = I[I.lab == lab]
    bins = pd.qcut(q.in_r.rank(method="first"), 5, labels=False)
    xs_ = [q.in_r[bins == b].median() for b in range(5)]
    ys_ = [q.dis[bins == b].mean() for b in range(5)]
    ax.plot(xs_, np.array(ys_) * 100, "-o", color=MCOL[lab], lw=1.5, ms=3.5, mec="white", mew=0.4, label=lab)
ax.set_xscale("log")
ax.xaxis.set_major_locator(matplotlib.ticker.FixedLocator([0.25, 0.5, 1, 2, 4]))
ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda t_, _p: "\u00d7%g" % t_))
ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
ax.axvline(1, color=INK, lw=0.6, ls=(0, (3, 2)))
ax.set_xlabel("both sinks together (their geometric mean), \u00d7 the mouse's median DS2 (fifths)", fontsize=5.6,
              color="#4b5563")
ax.set_ylabel("% of events that are a BT or an IED", fontsize=6, color="#4b5563")
ax.legend(fontsize=5.6, frameon=False, loc="upper left")
clean(ax)
y += 3.6
F_.letter(fig, 0.5, y, "c", "By quadrant: share that are a discharge (bar: mean of mice; dots: mice).", width=3.6)
F_.letter(fig, 4.4, y, "d", "As a predictor: ROC curves within mouse (mean of the five), nothing fitted.", width=3.6)
y += 0.15
ax = F_.axes_in(fig, 0.95, y, 3.0, 2.2)
qn = ["both_small", "upper_only", "lower_only", "both_big"]
for i, qk in enumerate(qn):
    ax.bar(i, 100 * QD["mean_p"][qk], 0.6, color=("#e9a25b" if qk == "both_big" else "#d5d9e0"), lw=0)
    for j, lab in enumerate(IEDP):
        ax.scatter(i - 0.18 + j * 0.09, 100 * QD["per_mouse"][lab][qk]["p"], s=10, color=MCOL[lab], edgecolor="white",
                   lw=0.3, zorder=3)
    ax.text(i, -6.5, "%d of %d\ndischarges" % (QD["n_dis"][qk], low["n_dis"]), ha="center", va="top", fontsize=4.8,
            color=(DIS_C if qk == "both_big" else SOFT), weight=("bold" if qk == "both_big" else "normal"))
ax.set_xticks(range(4))
ax.set_xticklabels([QW[q] for q in qn], fontsize=5.6)
ax.set_ylim(0, 40)
ax.set_ylabel("% of events that are a BT or an IED", fontsize=5.8, color="#4b5563")
clean(ax)
mice_key(fig, 0.95, y + 2.75, size=5.0, step=0.36)
ax = F_.axes_in(fig, 4.85, y, 2.2, 2.2)
ROCS = [("sinks_upper", "upper sink alone", "#8e44ad", "-"), ("sinks_lower", "lower sink alone", "#c39bd3", "-"),
        ("sinks_both_sum", "both together (sum)", INK, "-"), ("sinks_both_min", "both big (the smaller sink)", "#e9a25b", "-")]
SAK = {"sinks_upper": "upper", "sinks_lower": "lower", "sinks_both_sum": "both_sum", "sinks_both_min": "both_min"}
ax.plot([0, 1], [0, 1], color=FAINT, lw=0.6, ls=(0, (2, 2)))
for key_, wd, col, ls in ROCS:
    ax.plot(FPR, CV[key_].mean(0), color=col, lw=1.5, ls=ls, label="%s \u00b7 AUC %.2f" % (wd, mean_auc[SAK[key_]]))
ax.set_xlim(0, 1)
ax.set_ylim(0, 1)
ax.set_aspect("equal")
ax.set_xlabel("dentate spikes called a discharge (false positive rate)", fontsize=5.2, color="#4b5563")
ax.set_ylabel("discharges found (true positive rate)", fontsize=5.4, color="#4b5563")
ax.legend(fontsize=4.8, frameon=False, loc="lower right")
clean(ax, 5.0)
y += 3.0
cp = SA["compare"]
put(fig, 0.5, y, "Discharges gather where both sinks are big: %d of the %d sit in that quadrant (a, c), where %.0f%% of "
    "events are a discharge, against %.0f%% (upper only), %.0f%% (lower only) and %.0f%% (both small); it is the "
    "highest quadrant in %d/5 mice. The two sinks interact (logistic, a constant per mouse; interaction P %s): each "
    "doubling of the lower sink multiplies the odds by %.2f when the upper sink is half its typical size, %.2f at its "
    "typical size and %.2f at twice it. So the lower sink counts when the upper sink is big too." % (
        QD["n_dis"]["both_big"], low["n_dis"], 100 * QD["mean_p"]["both_big"], 100 * QD["mean_p"]["upper_only"],
        100 * QD["mean_p"]["lower_only"], 100 * QD["mean_p"]["both_small"], QD["both_big_highest"], F_.pnum(SI["p"]),
        lo_or[-1], lo_or[0], lo_or[1]), 7.5, size=6.0, color="#374151")
put(fig, 0.5, y + 0.62, "As a single predictor, \u201cboth big\u201d (the smaller of the two sinks, each against its "
    "median) does not beat the upper sink alone: AUC %.2f against %.2f (bootstrap P %s; %d/5 mice higher), and the "
    "sum of the two (%.2f) does not either (P %s). Most events lie along the diagonal of a, where the two sinks rise "
    "together, so the upper sink already carries most of what the pair says. Fitted with their interaction "
    "(cross-validated, page 9), the two sinks reach AUC %.2f against %.2f for the two simply added \u2014 almost all "
    "of the gain in m3 (%.2f \u2192 %.2f). The current alone never comes close to deciding: %.0f%% of discharges ride "
    "a current (the two sinks' mean) below the mouse's own median dentate spike, and %d have both sinks below it." % (
        mean_auc["both_min"], mean_auc["upper"], F_.pnum(cp["both_min_minus_upper"]["p"]),
        cp["both_min_minus_upper"]["mice_up"], mean_auc["both_sum"], F_.pnum(cp["both_sum_minus_upper"]["p"]),
        fit_ci["mean_within"], fit_ca["mean_within"], fit_ca["within"]["m3"], fit_ci["within"]["m3"], pct_low,
        QD["n_dis"]["both_small"]), 7.5, size=6.0, color="#374151")
save(pdf, fig, "v2_p5")

# =================================================================================================== p6: small currents
_lm = np.load(os.path.join(TRD, "low_maps.npz"))
_rs = np.load(os.path.join(TRD, "ramp_summary.npz"))
nl = L3["n_pairs"]
w_s3 = RP["windows"]["up_-130_-30"]
fig, y = F_.page("4 \u00b7 The small-current discharges: the same entorhinal sinks, in the same place \u2014 they land "
                 "on an upper blade already firing fast", "THE FINAL ANSWER \u00b7 THE SMALL CURRENTS", 6)
y += 0.3
put(fig, 0.5, y, "A quarter of the discharges (%d of %d: %d BTs, %d IEDs) come on two sinks smaller than the mouse's "
    "typical dentate spike. Each was paired with a dentate spike of the same mouse with the closest two sinks (also "
    "below the median), so the current is held fixed. Are they a different kind of event, made by current from "
    "somewhere else? Or the same entorhinal volley arriving at a different moment?" % (
        nl, low["n_dis"], L3["n_by_kind"].get("BT", 0), L3["n_by_kind"].get("IED", 0)), 7.5, size=6.3,
    color="#374151")
y += 0.62
F_.letter(fig, 0.5, y, "a", "The same current, in the same place: CSD (sinks blue), the median of the five mice.",
          width=3.8)
F_.letter(fig, 4.4, y, "b", "The upper blade's 100\u2013220 Hz activity rises from ~130 ms before.", width=3.7)
y += 0.2
ugl, tl = _lm["ug"], _lm["t"]
tm = (tl >= -60) & (tl <= 20)
um = (ugl >= -0.4) & (ugl <= 1.4)
MED = {k_: -np.nanmedian(_lm[k_ + "_mice"], axis=0) for k_ in ("csd_dis", "csd_ds2")}   # sink negative: blue
vlim = float(np.nanpercentile(np.abs(np.concatenate([MED["csd_dis"][um][:, tm].ravel(),
                                                      MED["csd_ds2"][um][:, tm].ravel()])), 99))
for j, (key_, wd) in enumerate((("csd_dis", "small-current discharges"), ("csd_ds2", "their matched dentate spikes"))):
    ax = F_.axes_in(fig, 0.95 + j * 1.5, y + 0.15, 1.35, 2.0)
    im = ax.imshow(MED[key_][um][:, tm], aspect="auto", cmap=CM_IN, vmin=-vlim, vmax=vlim, interpolation="bilinear",
                   extent=[tl[tm][0], tl[tm][-1], ugl[um][-1], ugl[um][0]])
    for uu in (0, 1):
        ax.axhline(uu, color=INK, lw=0.4, ls=(0, (2, 2)))
    ax.axvline(0, color=INK, lw=0.4)
    ax.set_yticks([0, 0.5, 1] if j == 0 else [])
    if j == 0:
        ax.set_yticklabels(["upper sink", "midway", "lower sink"])
    ax.set_xticks([-50, -25, 0])
    ax.set_xlabel("ms from the peak", fontsize=5.6, color="#4b5563")
    ax.set_title(wd, fontsize=6.0, pad=3, color=(DIS_C if j == 0 else DS_C), weight="bold")
    clean(ax, 5.0)
cax = F_.axes_in(fig, 0.95 + 2 * 1.5 - 0.05, y + 0.15, 0.07, 2.0)
cb = fig.colorbar(im, cax=cax)
cb.outline.set_visible(False)
cax.tick_params(labelsize=4.6, length=0)
cax.set_ylabel("CSD, noise units: sink \u2212 (blue), source + (red)", fontsize=4.8, color="#4b5563", labelpad=1)
ax = F_.axes_in(fig, 4.85, y + 0.15, 2.95, 2.0)
tr = _rs["t"] * 1000
tmr = (tr >= -600) & (tr <= 45)
for key_, col, wd in (("up_wt_mice", WT_C, "WT: small-current dentate spikes"),
                      ("up_ds2_mice", DS_C, "IED+: their matched dentate spikes"),
                      ("up_dis_mice", DIS_C, "IED+: small-current discharges (BTs and IEDs)")):
    M = _rs[key_][:, tmr]
    mu, se = M.mean(0), M.std(0, ddof=1) / np.sqrt(M.shape[0])
    ax.fill_between(tr[tmr], mu - se, mu + se, color=col, alpha=0.18, lw=0)
    ax.plot(tr[tmr], mu, color=col, lw=1.6 if key_ == "up_dis_mice" else 1.2, label=wd)
ax.axvspan(-130, -30, color="#f3e8ee", lw=0, zorder=0)
ax.axvspan(-30, 45, color="#eceef1", lw=0, zorder=0)
ax.axvline(0, color=INK, lw=0.4)
yl = ax.get_ylim()
ax.set_ylim(yl[0], yl[1] + 0.25 * (yl[1] - yl[0]))
ax.text(-80, ax.get_ylim()[1], "before\n%d/5 mice\nP %s" % (w_s3["mice_up"], F_.pnum(w_s3["p"])), fontsize=5.0,
        ha="center", va="top", color=DIS_C)
ax.text(22, ax.get_ylim()[1], "the\nevent", fontsize=5.0, ha="center", va="top", color=SOFT,
        bbox=dict(fc="#eceef1", ec="none", pad=0.5))
ax.set_xlabel("ms from the peak", fontsize=5.8, color="#4b5563")
ax.set_ylabel("upper blade 100\u2013220 Hz power, log10, vs the\nmouse's own 1.0\u20130.6 s before; mice averaged",
              fontsize=5.4, color="#4b5563")
ax.legend(fontsize=4.8, frameon=False, loc="upper left", bbox_to_anchor=(0.0, 0.83))
clean(ax, 5.2)
y += 2.65
rpm = dict(zip(IEDP, L3["profile_r_per_mouse"]))
put(fig, 0.5, y, "The sinks sit where their partners' sit (profile at the peak, mice averaged: r = %.2f; m13, m28, m34 "
    "%.2f\u2013%.2f). m3 (%.2f) and m5 (%.2f) differ more: m5's discharges add a strong source just above the lower "
    "sink as they peak, which is why the median is shown. The current off the two sinks is not larger (c)." % (
        L3["profile_r_dis_ds2"], min(rpm["m13"], rpm["m28"], rpm["m34"]), max(rpm["m13"], rpm["m28"], rpm["m34"]),
        rpm["m3"], rpm["m5"]), 3.6, size=5.8, color="#374151")
put(fig, 4.4, y, "Nothing differs 1 s to 130 ms before. From about 130 ms to 30 ms before (pink), the upper blade's "
    "100\u2013220 Hz power runs higher before the discharge in every mouse; the grey band is the event's own rise. The "
    "lower blade: %d/5 mice, P %s (each mouse on page 7)." % (
        RP["windows"]["lo_-130_-30"]["mice_up"], F_.pnum(RP["windows"]["lo_-130_-30"]["p"])), 3.6, size=5.8,
    color="#374151")
y += 0.78
F_.letter(fig, 0.5, y, "c", "Discharge minus its matched dentate spike, every IED+ mouse (one dot each).", width=3.9)
F_.letter(fig, 4.75, y, "d", "Share that are a discharge, by the state index (thirds, within mouse).", width=3.3)
y += 0.22
ROWS = [("S3", "upper-blade 100\u2013220 Hz, 130\u201330 ms"), ("state", "state index (the four, unfitted)"),
        ("S1", "interneurons, 2 s"), ("S4", "dentate firing, 2 s"), ("S2", "bursts, 2 s"), (None, None),
        ("up_in", "upper sink (held fixed)"), ("lo_in", "lower sink (held fixed)"),
        ("off_share", "share of current off the two sinks"), ("max_sink_u", "depth of the deepest sink"),
        ("mid_sink", "sink between the blades"), ("mid_leads_ms", "between-blade sink starts first"),
        ("hfa_first_u", "depth where fast activity starts"), ("since_any", "time since the last event")]
rh = 0.175
ax = F_.axes_in(fig, 2.55, y, 1.55, rh * len(ROWS))
ax.set_ylim(len(ROWS) - 0.5, -0.5)
ax.set_xlim(-3.2, 3.2)
ax.axvline(0, color=SOFT, lw=0.6)
ax.axhspan(5.5, len(ROWS) - 0.5, color="#f7f8fa", lw=0, zorder=0)
for i, (k_, wd) in enumerate(ROWS):
    if k_ is None:
        continue
    tt_ = L3[k_]
    pmv = np.array(tt_["per_mouse"])
    for lab, v in zip(IEDP, pmv):
        vc = max(-3.0, min(3.0, v))
        ax.scatter(vc, i, s=13, color=MCOL[lab], edgecolor="white", lw=0.3, zorder=3,
                   marker=("o" if abs(v) <= 3 else (">" if v > 0 else "<")))
    ax.plot([tt_["mean_diff"]] * 2 if abs(tt_["mean_diff"]) <= 3 else [np.sign(tt_["mean_diff"]) * 3] * 2,
            [i - 0.32, i + 0.32], color=INK, lw=1.2, zorder=4)
    put(fig, 0.5, y + (i + 0.5) * rh - 0.06, wd, 2.0, size=5.4, color=(INK if i < 5 else "#4b5563"),
        weight=("bold" if i == 0 else "normal"))
    put(fig, 4.15, y + (i + 0.5) * rh - 0.06, "%d/5 \u00b7 P %s" % (tt_["mice_up"], F_.pnum(tt_["p"])), 0.6, size=5.2,
        color=(DIS_C if i < 5 and tt_["p"] < 0.05 else "#6b7280"))
put(fig, 0.5, y + 5.5 * rh - 0.06, "not different", 2.0, size=5.4, color=SOFT, weight="bold")
ax.set_yticks([])
ax.set_xticks([-3, -2, -1, 0, 1, 2, 3])
ax.set_xlabel("difference, \u00d7 the measure's spread in the mouse", fontsize=5.4, color="#4b5563")
clean(ax, 5.0, left=False)
mice_key(fig, 0.5, y + rh * len(ROWS) + 0.12)
ax = F_.axes_in(fig, 5.2, y, 2.6, rh * len(ROWS) - 0.15)
xs = [0, 1, 2]
for nm, col, wd in (("high", "#e08aa8", "IED+, large current"), ("low", DIS_C, "IED+, small current")):
    for lab in IEDP:
        ax.plot(xs, [100 * v for v in L2["per_mouse"][lab][nm]["p_by_state"]], color=col, lw=0.5, alpha=0.3)
    ax.plot(xs, [100 * v for v in L2[nm + "_p_by_state_mean"]], "-o", color=col, lw=2, ms=4.5, mec="white", label=wd)
ax.plot(xs, [0, 0, 0], "-o", color=WT_C, lw=2, ms=4.5, mec="white", label="WT, either")
ax.set_xticks(xs)
ax.set_xticklabels(["quiet", "middle", "active"], fontsize=5.6)
ax.set_ylabel("% of events that are a BT or an IED", fontsize=5.6, color="#4b5563")
ax.set_ylim(-1.5, 45)
ax.legend(fontsize=5.0, frameon=False, loc="upper left")
clean(ax, 5.2)
y += rh * len(ROWS) + 0.42
put(fig, 0.5, y, "Small currents: \u00d7%.1f from the quietest to the most active third (%.0f%% \u2192 %.0f%%), rising "
    "in %d/5 mice; large currents: \u00d7%.1f. Inside the small-current events alone, the unfitted state index tells a "
    "discharge from a dentate spike in every mouse (AUC %.2f on average, %d/5 above chance; within-mouse permutation "
    "P %s). In matched pairs, though, only the fast activity is clear (c, top row); the three 2 s measures lean up in "
    "3\u20134 of 5 mice without reaching significance." % (
        L2["low_ratio_active_quiet"], 100 * L2["low_p_by_state_mean"][0], 100 * L2["low_p_by_state_mean"][2],
        L2["low_mice_rising"], L2["high_ratio_active_quiet"], L2["low_auc_mean"], L2["low_auc_above"],
        F_.pnum(L2["low_auc_perm_p"])), 7.5, size=5.9, color="#374151")
y += 0.5
put(fig, 0.5, y, "The answer for the small currents. They are ordinary entorhinal volleys: the same two sinks, the same "
    "size as their partners, no consistent extra current off the two sinks, no other starting depth, no shorter "
    "interval since the last event. What they have is timing \u2014 they arrive while the upper blade is already "
    "firing fast (100\u2013220 Hz, from ~130 ms before; every mouse). Page 7 shows it mouse by mouse, and what holds "
    "of the longer, seconds-long activity.", 7.5, size=6.2, color=DIS_C, weight="bold")
save(pdf, fig, "v2_p6")

# =================================================================================================== p7: timing shown
fig, y = F_.page("4 (continued) \u00b7 The timing, mouse by mouse: every IED+ mouse's small discharges land on an "
                 "upper blade already firing fast; WT passes through the same moments without one",
                 "THE FINAL ANSWER \u00b7 THE SMALL CURRENTS, SHOWN", 7)
y += 0.35
F_.letter(fig, 0.5, y, "e", "Upper blade, window by window: each small-current discharge minus its matched dentate "
          "spike, 100\u2013220 Hz (log10 power; dots: mice).", width=3.75)
F_.letter(fig, 4.55, y, "f", "Lower blade, the same windows.", width=3.3)
y += 0.3
RWIN = [("-1000_-500", "1 s\u2013500 ms"), ("-500_-200", "500\u2013200 ms"), ("-200_-130", "200\u2013130 ms"),
        ("-130_-80", "130\u201380 ms"), ("-80_-30", "80\u201330 ms"), ("-130_-30", "130\u201330 ms, together"),
        ("-30_0", "30\u20130 ms (the event)")]


def rwin(site):
    out = []
    for k_, _w in RWIN:
        w_ = RP["windows"]["%s_%s" % (site, k_)]
        out.append({"mean_diff": w_["diff"], "p": w_["p"], "mice_up": w_["mice_up"], "per_mouse": w_["per_mouse"]})
    return out


rh7 = 0.22
dotrows(fig, 1.75, y, 1.55, rh7, [w for _k, w in RWIN], rwin("up"), (-0.6, 0.7), "difference, log10 power",
        lab_w=1.2, bold_last=False, shade_rows=(5,))
dotrows(fig, 5.45, y, 1.55, rh7, [w for _k, w in RWIN], rwin("lo"), (-0.6, 0.7), "difference, log10 power",
        labels=False, shade_rows=(5,))
mice_key(fig, 0.5, y + rh7 * len(RWIN) + 0.35, size=5.0, step=0.36)
y += rh7 * len(RWIN) + 0.62
upm = dict(zip(IEDP, RP["windows"]["up_-130_-30"]["per_mouse"]))
put(fig, 0.5, y, "At the upper blade the difference opens 130 ms before the peak and is above zero in every mouse over "
    "130\u201330 ms (5/5, P %s) \u2014 clearly in m13, m28 and m5 (%+.2f, %+.2f, %+.2f), slightly in m3 and m34 (%+.2f, "
    "%+.2f). From 1 s to 130 ms before, no window differs (1\u20133 of 5 mice up). At the lower blade it shows in m28 "
    "and m5 only (130\u201330 ms: %d/5 above zero, P %s), and 200\u2013130 ms before it runs, if anything, lower (P %s). "
    "The last 30 ms belong to the event itself. The early fast activity is an upper-blade event." % (
        F_.pnum(RP["windows"]["up_-130_-30"]["p"]), upm["m13"], upm["m28"], upm["m5"], upm["m3"], upm["m34"],
        RP["windows"]["lo_-130_-30"]["mice_up"], F_.pnum(RP["windows"]["lo_-130_-30"]["p"]),
        F_.pnum(RP["windows"]["lo_-200_-130"]["p"])), 7.5, size=5.9, color="#374151")
y += 0.75
F_.letter(fig, 0.5, y, "g", "Small currents only: share that are a discharge, by the upper blade's fast activity in the "
          "130\u201330 ms before (thirds within mouse).", width=3.7)
F_.letter(fig, 4.4, y, "h", "The same, by the fast activity, the slower 2 s measures, and the two together (the state "
          "index).", width=3.6)
y += 0.15
ax = F_.axes_in(fig, 0.95, y, 3.0, 2.1)
fs = SMC["fast"]
for lab in IEDP:
    ax.plot(xs, [100 * v for v in fs["per_mouse"][lab]], "-o", color=MCOL[lab], lw=0.9, ms=2.8, mec="white", alpha=0.85,
            label=lab)
ax.plot(xs, [100 * v for v in fs["ied_mean"]], "-o", color=DIS_C, lw=2.2, ms=4.5, mec="white", label="IED+, mean")
ax.plot(xs, [0, 0, 0], "-o", color=WT_C, lw=2.2, ms=4.5, mec="white", label="WT, every mouse")
ax.set_xticks(xs)
ax.set_xticklabels(["slowest third", "middle", "fastest third"], fontsize=5.4)
ax.set_ylabel("% of small-current events that are a BT or an IED", fontsize=5.4, color="#4b5563")
ax.set_ylim(-1.5, 30)
ax.legend(fontsize=4.8, frameon=False, loc="upper left", ncol=2)
ax.text(2, 1.5, "WT: 0 of %d" % n_wt_fast_top, fontsize=5.0, color=WT_C, ha="center", va="bottom", weight="bold")
clean(ax, 5.2)
ax = F_.axes_in(fig, 4.85, y, 2.95, 2.1)
for nm, col, wd in (("fast", DIS_C, "fast activity, 130\u201330 ms"), ("slow", "#2a9d8f", "slower: interneurons, bursts, "
                                                                                          "firing (2 s)"),
                    ("state", INK, "the state index (all four)")):
    ax.plot(xs, [100 * v for v in SMC[nm]["ied_mean"]], "-o", color=col, lw=2.0, ms=4.2, mec="white",
            label="%s \u00b7 rising %d/5" % (wd, SMC[nm]["ied_rising"]))
ax.plot(xs, [0, 0, 0], "-o", color=WT_C, lw=2.0, ms=4.2, mec="white", label="WT, any of them")
ax.set_xticks(xs)
ax.set_xticklabels(["lowest third", "middle", "highest third"], fontsize=5.4)
ax.set_ylabel("% of small-current events that are a discharge", fontsize=5.4, color="#4b5563")
ax.set_ylim(-1.5, 20)
ax.legend(fontsize=4.8, frameon=False, loc="upper left")
clean(ax, 5.2)
y += 2.55
sw = SMC["units_windows"]
put(fig, 0.5, y, "g. Among small-current events, a discharge is about twice as likely in the fastest third (%.0f%% "
    "\u2192 %.0f%%, rising in %d/5 mice; m34, with 4 small-current discharges, does not). WT small-current dentate "
    "spikes reach equally fast moments \u2014 their fastest third sits %.1f spreads above their own median, the IED+ "
    "fastest third %.1f \u2014 and none of the %d becomes a discharge." % (
        100 * fs["ied_mean"][0], 100 * fs["ied_mean"][2], fs["ied_rising"], fs["level_wt"][2], fs["level_ied"][2],
        n_wt_fast_top), 7.5, size=5.9, color="#374151")
put(fig, 0.5, y + 0.45, "h. The slower measures alone add less at small currents (%.0f%% \u2192 %.0f%%, rising in %d/5), "
    "and in the small-current pairs the dentate's units differ in no window from 3 s to 40 ms (best: 3\u20132 s, "
    "%d/5 up, P %s; the last second %d/5, P %s). The state index, which carries the fast activity, rises in %d/5 "
    "(%.0f%% \u2192 %.0f%%)." % (
        100 * SMC["slow"]["ied_mean"][0], 100 * SMC["slow"]["ied_mean"][2], SMC["slow"]["ied_rising"], sw[0]["mice_up"],
        F_.pnum(sw[0]["p"]), sw[LASTW]["mice_up"], F_.pnum(sw[LASTW]["p"]), SMC["state"]["ied_rising"],
        100 * SMC["state"]["ied_mean"][0], 100 * SMC["state"]["ied_mean"][2]), 7.5, size=5.9, color="#374151")
y += 0.95
put(fig, 0.5, y, "What holds, mouse by mouse. The small-current discharges are ordinary entorhinal volleys that "
    "arrive while the upper blade is already firing fast (100\u2013220 Hz, from ~130 ms before; every IED+ mouse). In "
    "an amplifying circuit that is enough for a small volley to tip over; WT small-current dentate spikes pass "
    "through equally fast moments and none becomes a discharge. The longer, seconds-long activity matters across all "
    "discharges (page 4) but, inside the small currents alone, it is not clear: the timing that tips a small volley "
    "is the last ~130 ms at the upper blade.", 7.5, size=6.2, color=DIS_C, weight="bold")
save(pdf, fig, "v2_p7")

# =================================================================================================== p8: the flower
fig, y = F_.page("Together, event by event: a discharge needs the whole flower; WT never grows the circuit petal, "
                 "even when its dentate is active", "THE FINAL ANSWER \u00b7 THE FLOWER", 8)
y += 0.3
put(fig, 0.5, y, "How to read it. One flower per mouse, six petals, one per measure (numbered as in the definitions at "
    "the bottom). The dashed circle is the WT median. A petal reaching past the circle is above the WT median, one "
    "inside it below; every half radius of the circle is one WT spread. IED+ mice: their discharges (filled) over "
    "their own dentate spikes (black outline). WT mice: their dentate spikes (filled, pale).", 7.5, size=6.1,
    color="#374151")
y += 0.62
PETS = ["gain", "input", "S1", "S2", "S3", "S4"]
PW = {"gain": "1 circuit", "input": "2 current", "S1": "3 interneurons", "S2": "4 bursts", "S3": "5 fast activity",
      "S4": "6 firing"}
PC = {"gain": DS_C, "input": BT_C, "S1": "#2a9d8f", "S2": "#c47a2c", "S3": "#d62728", "S4": "#7d8f22"}


def flower(ax, vals, fill, edge, alpha=0.85, lw=0.0):
    r0 = 1.0
    for i, p in enumerate(PETS):
        v = max(-0.9, min(4.5, vals[p]))
        ang = 90 - i * 60
        ax.add_patch(Wedge((0, 0), r0 + 0.5 * v, ang - 22, ang + 22, width=None, fc=(PC[p] if fill else "none"),
                           ec=(edge or PC[p]), lw=lw, alpha=alpha))


def flower_ax(x, y, s, lab):
    ax = F_.axes_in(fig, x, y, s, s)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_xlim(-3.4, 3.4)
    ax.set_ylim(-3.4, 3.4)
    ax.add_patch(plt.Circle((0, 0), 1.0, fc="none", ec=SOFT, lw=0.6, ls=(0, (2, 2))))
    fl = R["flower"][lab]
    if "discharge" in fl:
        flower(ax, fl["discharge"], True, None, alpha=0.9)
        flower(ax, fl["DS2"], False, INK, alpha=1.0, lw=0.7)
    else:
        flower(ax, fl["DS2"], True, None, alpha=0.55)
    ax.set_title(lab, fontsize=7, weight="bold", color=(MCOL.get(lab) or "#6b6b6b"), pad=1)


put(fig, 0.5, y, "IED+ mice: discharges (filled) over their dentate spikes (outline)", 7.4, size=6.4, weight="bold",
    color=DIS_C)
for k, lab in enumerate(IEDP):
    flower_ax(0.55 + k * 1.5, y + 0.38, 1.4, lab)
y += 1.95
put(fig, 0.5, y, "WT mice: dentate spikes", 7.4, size=6.4, weight="bold", color=WT_C)
for k, lab in enumerate(CTL):
    flower_ax(0.5 + k * 1.07, y + 0.36, 1.0, lab)
y += 1.55
axl = F_.axes_in(fig, 0.55, y, 1.9, 1.9)
axl.set_aspect("equal")
axl.axis("off")
axl.set_xlim(-3.8, 3.8)
axl.set_ylim(-3.8, 3.8)
axl.add_patch(plt.Circle((0, 0), 1.0, fc="none", ec=SOFT, lw=0.6, ls=(0, (2, 2))))
flower(axl, {p: 2.5 for p in PETS}, True, None, alpha=0.35)
for i, p in enumerate(PETS):
    ang = np.radians(90 - i * 60)
    axl.text(3.05 * np.cos(ang), 3.05 * np.sin(ang), PW[p], fontsize=5.2, ha="center", va="center", color=PC[p],
             weight="bold")
axl.text(0, -1.25, "WT median", fontsize=4.6, ha="center", va="top", color=SOFT)
F_.letter(fig, 2.75, y + 0.05, "b", "The state matters only where the circuit amplifies.", width=4.9)
ax = F_.axes_in(fig, 3.1, y + 0.2, 1.9, 1.55)
ob = R["output_by_state"]
ax.plot(xs, [100 * ob["IED+"][str(t_)]["p_dis"] for t_ in xs], "-o", color=DIS_C, lw=2, ms=4.5, mec="white",
        label="IED+")
ax.plot(xs, [100 * ob["WT"][str(t_)]["p_dis"] for t_ in xs], "-o", color=WT_C, lw=2, ms=4.5, mec="white", label="WT")
ax.set_xticks(xs)
ax.set_xticklabels(["quiet", "middle", "active"], fontsize=5.4)
ax.set_xlabel("state index before the event (thirds)", fontsize=5.4, color="#4b5563")
ax.set_ylabel("% discharges", fontsize=5.6, color="#4b5563")
ax.set_ylim(-1, 30)
ax.legend(fontsize=5.2, frameon=False, loc="upper left")
clean(ax, 5.2)
put(fig, 5.25, y + 0.25, "In the IED+ mice the share of discharges climbs from %.0f%% to %.0f%% from the quietest to the "
    "most active third of moments; in WT it is 0%% in every third.\n\nm2 (WT) has interneuron, burst and firing petals "
    "as large as an IED+ mouse's, a circuit petal inside the WT range, and no IEDs. The lab notes m2 may have had "
    "health issues; it stays in." % (100 * ob["IED+"]["0"]["p_dis"], 100 * ob["IED+"]["2"]["p_dis"]), 2.55, size=5.9,
    color="#374151")
y += 2.2
put(fig, 0.5, y, "The six petals", 7.5, size=7.2, weight="bold")
DEF = [
    ("gain", "Circuit (the gain). The mouse's dentate-spike fast power (250\u2013475 Hz, log10 against the event's own "
             "baseline) at the WT median upper sink, read off its own line (page 3 a\u2013b), against the median WT "
             "mouse. One value per mouse, the same for its discharges and its dentate spikes."),
    ("input", "Current. The size of the two DS2 sinks at the event's peak: their mean, in units of the recording's own "
              "noise (log2)."),
    ("S1", "Interneurons. Putative interneurons (units between the two sinks firing \u2265 8 Hz over the session): "
           "their summed rate over the 2 s before (2.03 to 0.03 s), log2 against their session rate."),
    ("S2", "Bursts. Of the dentate units' spikes in the same 2 s, the share that come < 6 ms after the same unit's "
           "previous spike."),
    ("S3", "Fast activity. Upper-blade 100\u2013220 Hz power over the 130\u201330 ms before, log10, against the mouse's "
           "own median."),
    ("S4", "Firing. All dentate units (both blades and the hilus), summed rate over the same 2 s, log2 against the "
           "session rate."),
]
yy = y + 0.24
for p, txt in DEF:
    fig.add_artist(plt.Rectangle((0.55 / 8.5, 1 - (yy + 0.1) / 11), 0.1 / 8.5, 0.1 / 11, transform=fig.transFigure,
                                 fc=PC[p], ec="none", alpha=0.8))
    h = put(fig, 0.75, yy, "%s. %s" % (PW[p].split(" ")[0], txt), 7.2, size=5.9, color="#374151")
    yy += h + 0.06
put(fig, 0.5, yy + 0.06, "Petals 2\u20136: the median over that group of events (a mouse's discharges, or its dentate "
    "spikes), minus the median of all WT dentate spikes, divided by their spread (1.4826 \u00d7 MAD). Petal 1: the "
    "mouse's gain divided by the spread of the seven WT gains. The state index (pages 2, 4, 6, 7) is the plain mean of "
    "petals 3\u20136 measured within each mouse (each a robust z over that mouse's events), fixed before it was tested.",
    7.5, size=5.9, color=SOFT)
save(pdf, fig, "v2_p8")

# =================================================================================================== p9: prediction
fig, y = F_.page("How far it goes: current and state each carry their own share; the two sinks together help a little, "
                 "mostly in m3", "THE FINAL ANSWER \u00b7 PREDICTION AND NEXT STEPS", 9)
y += 0.35
F_.letter(fig, 0.5, y, "a", "ROC curves, discharge against dentate spike inside each IED+ mouse (fitted models: 5-fold "
          "cross-validation \u00d7 10, curves averaged).", width=7.4)
y += 0.2
RC = [("sinks_upper", "upper sink alone (nothing fitted)", "#c39bd3", (0, (3, 1.5)), SA["unfitted"]["upper"]),
      ("fit_current (both sinks, with interaction)", "current: both sinks + their interaction", BT_C, "-",
       fit_ci["within"]),
      ("state_index", "state index (nothing fitted)", DIS_C, "-", FA["state index (unfitted)"]["within"]),
      ("fit_current (with interaction) + state", "current (both sinks + interaction) + state", INK, "-",
       fit_cis["within"])]
hs = [Line2D([], [], color=c, lw=1.6, ls=ls, label=wd) for _k, wd, c, ls, _a in RC]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.95 / 8.5, 1 - (y - 0.05) / 11), ncol=4, frameon=False,
           fontsize=5.4, handlelength=2.2, columnspacing=1.2)
y += 0.55
for k, lab in enumerate(IEDP):
    ax = F_.axes_in(fig, 0.95 + k * 1.43, y, 1.2, 1.2)
    ax.plot([0, 1], [0, 1], color=FAINT, lw=0.5, ls=(0, (2, 2)))
    i = IEDP.index(lab)
    for j, (key_, wd, col, ls, aw) in enumerate(RC):
        ax.plot(FPR, CV[key_][i], color=col, lw=1.3, ls=ls)
        ax.text(0.97, 0.05 + j * 0.1, "%.2f" % aw[lab], fontsize=5.0, color=col, ha="right", va="bottom",
                transform=ax.transAxes, weight="bold")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_aspect("equal")
    ax.set_title("%s\n%d discharges" % (lab, PM[lab]["n_dis"]), fontsize=5.8, color=MCOL[lab], weight="bold", pad=2,
                 linespacing=1.1)
    ax.set_xticks([0, 0.5, 1])
    ax.set_yticks([0, 0.5, 1])
    if k == 0:
        ax.set_ylabel("discharges found", fontsize=5.4, color="#4b5563")
    else:
        ax.set_yticklabels([])
    ax.set_xlabel("dentate spikes\ncalled a discharge", fontsize=5.0, color="#4b5563")
    clean(ax, 4.8)
y += 1.75
F_.letter(fig, 0.5, y, "b", "Area under the ROC curve, every model, every mouse.", width=7.4)
y += 0.15
TBL = [("upper sink alone", "unfitted", SA["unfitted"]["upper"], None),
       ("lower sink alone", "unfitted", SA["unfitted"]["lower"], None),
       ("both big (the smaller sink)", "unfitted", SA["unfitted"]["both_min"], None),
       ("current: both sinks added (version 1's \u201ccurrent alone\u201d)", "fitted", fit_ca["within"], fit_ca["lomo"]),
       ("current: both sinks + their interaction", "fitted", fit_ci["within"], fit_ci["lomo"]),
       ("state index (the four, unfitted)", "unfitted", FA["state index (unfitted)"]["within"], None),
       ("state: the four measures fitted", "fitted", FA["state, four measures fitted"]["within"],
        FA["state, four measures fitted"]["lomo"]),
       ("current + state (version 1)", "fitted", fit_cs["within"], fit_cs["lomo"]),
       ("current (both sinks + interaction) + state", "fitted", fit_cis["within"], fit_cis["lomo"])]
cx = [0.5, 3.55, 4.15, 4.65, 5.15, 5.65, 6.15, 6.75, 7.4]
heads = ["model", "", "m13", "m28", "m3", "m5", "m34", "mean", "other 4 \u2192 this"]
rh = 0.19
for c_, h_ in zip(cx, heads):
    put(fig, c_, y, h_, 1.0, size=5.6, weight="bold", color=(MCOL.get(h_) or INK))
y += 0.22
for i, (nm, how, w, lo_) in enumerate(TBL):
    yy = y + i * rh
    if i in (4, 8):
        fig.add_artist(plt.Rectangle((0.45 / 8.5, 1 - (yy + rh - 0.03) / 11), 7.6 / 8.5, rh / 11,
                                     transform=fig.transFigure, fc="#f3e8ee", ec="none"))
    put(fig, cx[0], yy, nm, 3.0, size=5.6, weight=("bold" if i in (4, 8) else "normal"))
    put(fig, cx[1], yy, how, 0.6, size=5.2, color=SOFT)
    for j, lab in enumerate(IEDP):
        put(fig, cx[2 + j], yy, "%.2f" % w[lab], 0.5, size=5.6)
    put(fig, cx[7], yy, "%.2f" % np.mean([w[l] for l in IEDP]), 0.5, size=5.6, weight="bold")
    put(fig, cx[8], yy, ("%.2f" % np.mean([lo_[l] for l in IEDP])) if lo_ else "\u2014", 0.6, size=5.6, color=SOFT)
y += len(TBL) * rh + 0.12
put(fig, 0.5, y, "Fitted: logistic regression, 5-fold cross-validation repeated 10 times inside each mouse (AUC: the "
    "mean of the 10). Unfitted: the measure itself as the score. Last column: trained on the other four IED+ mice, "
    "tested on this one (mean of the five).", 7.5, size=5.5, color=SOFT)
y += 0.42
put(fig, 0.5, y, "Current + state gives AUC %s (mean %.2f). Adding the two sinks' interaction lifts the current alone "
    "from %.2f to %.2f (m3: %.2f \u2192 %.2f; the others move by 0.01\u20130.02) and current + state from %.2f to %.2f. "
    "Unfitted, the upper sink alone (%.2f) is as good as any combination of the two sinks; m3's dip below 0.5 for "
    "the added model is most likely the downward bias cross-validation shows when a signal is weak (29 discharges; "
    "unfitted, m3's upper sink gives %.2f). Current + state beats the current alone in %d/5 mice and the state alone in %d/5. Neither is close "
    "to a perfect predictor: what tips an amplified dentate into a discharge is spread across current and state, with "
    "much left unmeasured (one shank, no behavior, no sleep scoring)." % (
        ", ".join("%s %.2f" % (l, fit_cs["within"][l]) for l in IEDP), fit_cs["mean_within"], fit_ca["mean_within"],
        fit_ci["mean_within"], fit_ca["within"]["m3"], fit_ci["within"]["m3"], fit_cs["mean_within"],
        fit_cis["mean_within"], mean_auc["upper"], SA["unfitted"]["upper"]["m3"], V2["cs_beats"]["current"],
        V2["cs_beats"]["state"]), 7.5, size=6.1)
y += 1.0
put(fig, 0.5, y, "What would test it", 7.5, size=7.4, weight="bold")
nxt = ["Sleep and behavior. Klorig et al. found the evoked discharge threshold lowest in REM and highest in wake. Our "
       "recordings carry no sleep scoring; the state index may be partly a sleep-stage index. Scoring the sessions "
       "(or using the wheel) would say which.",
       "Close the loop. If the active-dentate moments are the window, stimulating the perforant path (or waiting for "
       "a dentate spike) during them \u2014 above all when the upper blade is already firing fast \u2014 should give "
       "IEDs in IED+ mice and still nothing in WT.",
       "The cells. Separate KO granule cells from interneurons and mossy cells (waveform, bursting, opto-tagging) "
       "and ask which population's pre-event activity carries the state, and whether the upper blade's early fast "
       "activity is granule cells or interneurons.",
       "More IED+ mice. Five mice put a floor of 0.0625 on any mouse-level sign test; the event-level tests here are "
       "within-mouse permutations, valid for these mice."]
yy = y + 0.25
for i, s_ in enumerate(nxt):
    h = put(fig, 0.7, yy, "%d. %s" % (i + 1, s_), 7.2, size=6.0, color="#374151")
    yy += h + 0.06
save(pdf, fig, "v2_p9")
pdf.close()
print("version 2 written")
