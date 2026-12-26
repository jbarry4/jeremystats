"""WHAT SETS UP AN IED, version 6 (12-22): version 5 with page 4a retitled and amended (what we know now), the
closing line of 4d amended, and a new page 4f (why the cells add nothing; ki22 + ki24_why_page.py).
Generated from ki11_v5_report.py by a one-off transform. Version 5 notes follow.
 version 4 unchanged, plus pages 4c-4d: section 2 without partners, IEDs
against DSs in one model (current, fast activity, cell activity), from ki10_v5_compute.py (ki_v5.json, v5_curves.npz).

  python ki11_v5_report.py -> Menus, etc/IED_State_121826/IED_State_Final_Answer_v6.pdf, png/v5_p*.png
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
from ki24_why_page import draw_why  # noqa: E402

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
V3 = json.load(open(os.path.join(DATA, "ki_v3.json")))
V4 = json.load(open(os.path.join(DATA, "ki_v4.json")))
QC = V3["counts"]["quadrants"]
TOT = V3["counts"]["totals"]
WT_RC = V3["wt_rootcanal"]
_rc = V3["rootcanal"]
IEDP_RC_SHARE = (sum(_rc[l]["BT"] + _rc[l]["IED"] for l in ["m13", "m28", "m3", "m5", "m34"]) /
                 sum(_rc[l]["BT"] + _rc[l]["IED"] + _rc[l]["DS"] for l in ["m13", "m28", "m3", "m5", "m34"]))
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
F_.FOOTER = ("What sets up an IED \u00b7 version 6 \u00b7 7 WT and 5 IED+ recordings, %s events: %d IEDs, %d BTs, "
             "%s DSs \u00b7 spike level \u00b7 exploratory \u00b7 2026-12-22" % (
                 "{:,}".format(N["events"]), N["ied"], N["bt"], "{:,}".format(N["events"] - N["ied"] - N["bt"])))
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

pdf = PdfPages(os.path.join(OUT, "IED_State_Final_Answer_v6.pdf"))
# =================================================================================================== p1: version 3, Q and A
fig, y = F_.page("Version 4: section 2 with IEDs alone; version 3: IEDs on their own and the both-big quadrant",
                 "THE FINAL ANSWER · VERSION 4", 1)
y += 0.1
put(fig, 0.5, y, "The terms, the same on every page", 7.5, size=7.2, weight="bold")
y += 0.24
TERMS = [("IED", IED_C, "Interictal discharge. Root Canal's Halo run (the one the DS story menu used) calls an event an "
                        "IED when it falls inside the IED border or its halo."),
         ("BT", BT_C, "Borderline transient: inside both borders at once (the DS border and the IED border), or in the "
                      "halo's ambiguous zone between them."),
         ("DS", DS_C, "Dentate spike: inside the DS border only. Here always a DS2 (DS1s were taken out)."),
         ("IEDs + BTs", DIS_C, "The two together. Versions 1–2 called these “discharges”; the word is gone. "
                               "Pages 2–9 still analyze IEDs + BTs and now say so; pages 4b and 10–12 take IEDs alone.")]
for nm, col, txt in TERMS:
    put(fig, 0.6, y, nm, 0.9, size=6.4, weight="bold", color=col)
    h = put(fig, 1.5, y, txt, 6.5, size=6.2, color="#374151")
    y += h + 0.07
h = put(fig, 0.6, y + 0.02, "IED+ mice: %d IEDs, %d BTs and %s DSs. WT mice: the battery took only their DSs (%s); Root "
        "Canal finds %d BTs and %d IED in all seven WT recordings, against %s DSs." % (
            TOT["IED"], TOT["BT"], "{:,}".format(TOT["DS"]), "{:,}".format(int((E.grp == "ctl").sum())), WT_RC["BT"],
            WT_RC["IED"], "{:,}".format(WT_RC["DS"])), 7.4, size=6.2, color=SOFT)
y += h + 0.3
uw_d, uw_w = UW["vs_ds2"], UW["vs_wt"]


def bp(p):
    """a bootstrap P (2,000 resamples)"""
    return "< 0.001" if p < 0.001 else F_.pnum(p)



LP = V3["lumping"]
QB, QS = V3["quadrants"]["both_big"], V3["quadrants"]["both_small"]
TT = V3["two_types"]
LI, LB, LT = LP["ied"]["fitted"], LP["ied_bt"]["fitted"], LP["bt"]["fitted"]
K_CS, K_CIS, K_CI = "current + state", "current (with interaction) + state", "current (both sinks, with interaction)"
no_m3 = lambda d: float(np.mean([d[l] for l in IEDP if l != "m3"]))  # noqa: E731
P4I_, P4B_ = V4["pairs"]["ied"], V4["pairs"]["bt"]
_pmin = min([v["p"] for v in V4["ied_minus_bt"]["keys"].values()] + [v["p"] for v in V4["ied_minus_bt"]["win_ds2"]])
_LW = len(V4["windows"]["names"]) - 1
V4_QA = ("2 \u00b7 With IEDs alone, are b and c clearer? (new in version 4)",
         "Not clearer, but sharper in time. Without the BTs, the upper blade's fast activity in the 130\u201330 ms "
         "before is larger (%.2f spreads above the IEDs' DS partners, %d/5 mice, P %s; BTs %.2f), and the dentate "
         "fires more 0.5\u20130.2 s before (%s, %d/5, P %s). But the seconds-long rise in firing fades (the last second "
         "%s, P %s; interneurons and firing over 2 s up in only %d/5 and %d/5 mice), and the share of IEDs hardly "
         "rises with the last second's firing (odds \u00d7%.2f per doubling, P %s). The BTs carried more of that. IEDs "
         "and BTs differ significantly on no measure and in no window (smallest P %s), so the BTs did not muddy the "
         "picture; they added events whose slower firing leans up at least as much." % (
             P4I_["keys"]["S3"]["mean_diff"], P4I_["keys"]["S3"]["mice_up"], F_.pnum(P4I_["keys"]["S3"]["p"]),
             P4B_["keys"]["S3"]["mean_diff"], pct(P4I_["win_ds2"][3]["mean_diff"]), P4I_["win_ds2"][3]["mice_up"],
             F_.pnum(P4I_["win_ds2"][3]["p"]), pct(P4I_["win_ds2"][_LW]["mean_diff"]), F_.pnum(P4I_["win_ds2"][_LW]["p"]),
             P4I_["keys"]["S1"]["mice_up"], P4I_["keys"]["S4"]["mice_up"], V4["d"]["ied"]["or"],
             F_.pnum(V4["d"]["ied"]["p"]), F_.pnum(_pmin)),
         "page 4b")
qa = [
    V4_QA,
    ("3a · What are the “discharges” and the percentages?",
     "Each quadrant now states how many events it holds, how many of the %d IEDs and of the %d BTs fall in it, and what "
     "share of its own events are IEDs and BTs (mean of the mice). Most IEDs sit where both sinks are big: %d of %d "
     "(%.0f%%). %d (%.0f%%) sit where both are small, and %d where only one is big. The BTs fall the same way (%d of %d "
     "where both are big, %.0f%%)." % (
         TOT["IED"], TOT["BT"], QC["both_big"]["pooled"]["IED"], TOT["IED"], 100 * QC["both_big"]["of_all_IED"],
         QC["both_small"]["pooled"]["IED"], 100 * QC["both_small"]["of_all_IED"],
         QC["upper_only"]["pooled"]["IED"] + QC["lower_only"]["pooled"]["IED"], QC["both_big"]["pooled"]["BT"], TOT["BT"],
         100 * QC["both_big"]["of_all_BT"]),
     "page 5"),
    ("Is lumping BTs with IEDs playing into the AUC?",
     "A little. Against DSs, IEDs alone are predicted better than IEDs + BTs: current + state %.2f against %.2f (%.2f "
     "against %.2f with the sinks' interaction); the current alone %.2f against %.2f. BTs alone are the hardest (%.2f). "
     "Most of the gain is m3, which has only 7 IEDs (%.2f → %.2f); in the other four mice it is %.2f against %.2f. "
     "Trained on four mice and tested on the fifth: %.2f against %.2f." % (
         LI[K_CS]["mean_within"], LB[K_CS]["mean_within"], LI[K_CIS]["mean_within"], LB[K_CIS]["mean_within"],
         LI[K_CI]["mean_within"], LB[K_CI]["mean_within"], LT[K_CIS]["mean_within"], LB[K_CIS]["within"]["m3"],
         LI[K_CIS]["within"]["m3"], no_m3(LI[K_CIS]["within"]), no_m3(LB[K_CIS]["within"]), LI[K_CIS]["mean_lomo"],
         LB[K_CIS]["mean_lomo"]),
     "page 10"),
    ("Where both sinks are big: what predicts an IED rather than a DS?",
     "Inside that quadrant (%d IEDs, %d DSs), four measures each separate them in every mouse or nearly: the upper "
     "blade's 100–220 Hz in the 130–30 ms before (AUC %.2f, %d/5 mice, P %s), the state index (%.2f, %d/5), "
     "bursting over the 2 s before (%.2f, %d/5), and the sinks themselves, which are still bigger before an IED (upper "
     "%.2f, lower %.2f; 4/5). Interneurons and firing lean the same way (3/5). Fitted on four mice and tested on the "
     "fifth: the sinks %.2f, the dentate's activity %.2f, everything together %.2f (mean of the mice), none clearly "
     "ahead of the others. A screen of %d pre-event measures finds nothing stronger than the upper blade's fast "
     "activity." % (
         QC["both_big"]["pooled"]["IED"], QC["both_big"]["pooled"]["DS"], QB["ied"]["short"]["S3"]["mean_mice"],
         QB["ied"]["short"]["S3"]["mice_up"], F_.pnum(QB["ied"]["short"]["S3"]["p_mice"]),
         QB["ied"]["short"]["state"]["mean_mice"], QB["ied"]["short"]["state"]["mice_up"],
         QB["ied"]["short"]["S2"]["mean_mice"], QB["ied"]["short"]["S2"]["mice_up"],
         QB["ied"]["short"]["lu"]["mean_mice"], QB["ied"]["short"]["ll"]["mean_mice"],
         QB["ied"]["fitted"]["sinks"]["mean_mice"], QB["ied"]["fitted"]["dentate"]["mean_mice"],
         QB["ied"]["fitted"]["short"]["mean_mice"], len(V3["screen_keys"])),
     "page 11"),
    ("The same for IEDs + BTs against DSs?",
     "Easier to call, and more by the sinks: the sinks %.2f, everything together %.2f, the dentate's activity %.2f "
     "(everything together beats the dentate's activity alone, bootstrap P %s). The same single measures carry it: the fast "
     "activity %.2f (5/5), the state index %.2f (5/5)." % (
         QB["ied_bt"]["fitted"]["sinks"]["mean_mice"], QB["ied_bt"]["fitted"]["short"]["mean_mice"],
         QB["ied_bt"]["fitted"]["dentate"]["mean_mice"], bp(QB["ied_bt"]["compare"]["short_minus_dentate"]["p"]),
         QB["ied_bt"]["short"]["S3"]["mean_mice"], QB["ied_bt"]["short"]["state"]["mean_mice"]),
     "page 11"),
    ("Two types: weak inputs on a more active dentate, and strong inputs?",
     "The data do not separate two types. Where both sinks are small (%d IEDs, most in m13 and m28), the same upper-blade "
     "fast activity predicts an IED (AUC %.2f, P %s), and each dentate measure raises the odds as much there as where "
     "both are big (state index ×%.2f per spread against ×%.2f; fast activity ×%.2f against ×%.2f; "
     "every measure × quadrant P ≥ %.2f). The sinks predict nothing inside the small quadrant. So weak-input "
     "IEDs do not lean more on an active dentate than strong-input IEDs do; they are rarer (%.0f%% of that quadrant's "
     "events against %.0f%%), because the current sets the odds. With %d IEDs, a moderate difference cannot be ruled "
     "out." % (
         QC["both_small"]["pooled"]["IED"], QS["ied"]["short"]["S3"]["pooled"], F_.pnum(QS["ied"]["short"]["S3"]["p_pooled"]),
         TT["ied"]["state"]["or_small"], TT["ied"]["state"]["or_big"], TT["ied"]["S3"]["or_small"],
         TT["ied"]["S3"]["or_big"], min(v["p_interaction"] for v in TT["ied"].values()),
         100 * QC["both_small"]["share_IED_mean"], 100 * QC["both_big"]["share_IED_mean"],
         QC["both_small"]["pooled"]["IED"]),
     "page 12"),
    ("WT: “none becomes a discharge”",
     "That held only because the battery took nothing but WT DSs. Root Canal finds %d IEDs + BTs among %s WT events "
     "(%.1f%%), against %.0f%% in the IED+ recordings. The pages now say so, and the WT lines drawn at 0%% are gone." % (
         WT_RC["IED"] + WT_RC["BT"], "{:,}".format(WT_RC["IED"] + WT_RC["BT"] + WT_RC["DS"]),
         100 * (WT_RC["BT"] + WT_RC["IED"]) / (WT_RC["BT"] + WT_RC["IED"] + WT_RC["DS"]), 100 * IEDP_RC_SHARE),
     "pages 2, 4, 6–8"),
]
for q_, a_, pg in qa:
    h = put(fig, 0.5, y, q_, 7.5, size=6.8, weight="bold", color=IED_C)
    h2 = put(fig, 0.7, y + h + 0.04, a_ + "  (" + pg + ")", 7.2, size=6.2, color="#374151")
    y += h + h2 + 0.2
put(fig, 0.5, y + 0.05, "Version 2's answers to the first review are on page 1 of IED_State_Final_Answer_v2.pdf. Its pages "
    "2–9 are repeated here with the terms fixed; their numbers are unchanged. Version 4 adds page 4b; every other "
    "page is version 3's.", 7.5, size=5.9, color=SOFT)
save(pdf, fig, "v6_p1")

# =================================================================================================== p2: the summary
fig, y = F_.page("The same entorhinal current becomes an IED when three things meet: a circuit that amplifies, a "
                 "dentate that is already active, and enough current", "THE FINAL ANSWER \u00b7 WHAT SETS UP AN IED", 2)
y += 0.1
put(fig, 0.5, y, "The question. In the IED+ mice the same pair of entorhinal (DS2) sinks sometimes gives a dentate "
    "spike (DS) and sometimes a borderline transient (BT) or an interictal discharge (IED), even when the current is "
    "small; the WT recordings give almost only DSs (%d IEDs + BTs among %s events). What is different at the moments "
    "an IED or BT comes? We looked at every event (%s: %d IEDs, %d BTs, %s DSs) and at what the dentate was doing "
    "before each one, after Klorig et al.'s pre-stimulus battery. Pages 2\u20139 take IEDs and BTs together "
    "(\u201cIEDs + BTs\u201d); pages 4b and 10\u201312 take IEDs on their own." % (
        WT_RC["IED"] + WT_RC["BT"], "{:,}".format(WT_RC["IED"] + WT_RC["BT"] + WT_RC["DS"]), "{:,}".format(N["events"]),
        N["ied"], N["bt"], "{:,}".format(N["events"] - N["ied"] - N["bt"])), 7.5, size=6.4, color="#374151")
y += 0.75
tw = 2.42
tile(fig, 0.5, y, tw, 1.3, "1", "A circuit that amplifies",
     "At the same sink, every IED+ mouse's dentate spikes carry %s\u2013%s the fast power of the median WT mouse at the "
     "upper blade, %s\u2013%s at the lower. No WT mouse passes %s and %s. All 5 IED+, none of 7 WT, at both blades." % (
         gx(min(g_ied)), gx(max(g_ied)), gx(min(gl_ied)), gx(max(gl_ied)), gx(max(g_wt)), gx(max(gl_wt))), DS_C)
tile(fig, 0.5 + tw + 0.12, y, tw, 1.3, "2", "A dentate already active",
     "Before an IED or BT, against a DS of the same current in the same mouse: more interneuron firing, "
     "bursting and firing over the 2 s before (most of it in the last second), and more upper-blade 100\u2013220 Hz in "
     "the 130\u201330 ms before. Together: all 5 IED+ mice (P %s); each alone in 4\u20135 of 5." % F_.pnum(PT["state"]["p"]),
     DIS_C)
tile(fig, 0.5 + 2 * (tw + 0.12), y, tw, 1.3, "3", "Enough current",
     "A bigger current raises the odds, most when both sinks are big (%.0f%% of IEDs + BTs, %.0f%% of IEDs). But "
     "%.0f%% (%d of %d) come on a current smaller than the mouse's typical DS. Current sets the odds; it is not the "
     "cause. The small ones: pages 6, 7 and 12." % (
         100 * QD["n_dis"]["both_big"] / low["n_dis"], 100 * QC["both_big"]["of_all_IED"], pct_low, low["n_dis_low"],
         low["n_dis"]), BT_C)
y += 1.6
F_.letter(fig, 0.5, y, "a", "In the IED+ mice, current and state set the odds together.",
          width=7.4)
y += 0.2
for k, (lab_, Gm, col) in enumerate((("IED+ mice (5): share of events that are an IED or a BT", G3, DIS_C),)):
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
fig.text(4.65 / 8.5, 1 - (y + 0.1) / 11, "WT mice (7)", fontsize=6.6, weight="bold", color=WT_C)
put(fig, 4.65, y + 0.32, "Not in this grid: the battery took only the WT mice's DSs (%s DS2s). Root Canal finds %d BTs "
    "and %d IED in all seven WT recordings, against %s DSs: %.1f%% of their events, against %.0f%% in the IED+ "
    "recordings. What the WT mice do show is the circuit: at the same sink their DSs carry less fast power than any "
    "IED+ mouse's (page 3)." % (
        "{:,}".format(int((E.grp == "ctl").sum())), WT_RC["BT"], WT_RC["IED"], "{:,}".format(WT_RC["DS"]),
        100 * (WT_RC["BT"] + WT_RC["IED"]) / (WT_RC["BT"] + WT_RC["IED"] + WT_RC["DS"]), 100 * IEDP_RC_SHARE),
    3.0, size=6.0, color="#374151")
y += 3.05
put(fig, 0.5, y, "Read the grid bottom-left to top-right: a small current arriving on a quiet dentate is an IED or "
    "a BT %.0f%% of the time; a large current on an active dentate, %.0f%%. Each step in either direction raises the "
    "odds, and an active state triples them even at small currents (%.0f%% \u2192 %.0f%%). The state shifts the "
    "odds; the amplifying circuit is what lets it matter. (Current: the mean of the two sinks; state: the state "
    "index, page 8.)" % (
        100 * G3[0, 0], 100 * G3[2, 2], 100 * G3[0, 0], 100 * G3[0, 2]), 7.5, size=6.4)
y += 0.92
put(fig, 0.5, y, "What it means", 7.5, size=7.4, weight="bold")
put(fig, 0.5, y + 0.2, "No single hidden switch decides it. The KO circuit is the permissive ground (it amplifies every "
    "entorhinal volley); within it, an IED or BT comes when the volley lands on a dentate that is already firing and "
    "bursting \u2014 more synchronous population activity, the substrate for a population burst \u2014 and the bigger "
    "the volley, the likelier. This fits the KO granule cells' known burst firing and lost fast "
    "afterhyperpolarization (Abdulkareem et al., 2026): the moments of high activity are when bursting cells are "
    "closest to recruiting each other.", 7.5, size=6.2, color="#374151")
_rp = RP["windows"]["up_-130_-30"]
put(fig, 0.5, y + 1.05, "The small currents", 7.5, size=7.4, weight="bold")
put(fig, 0.5, y + 1.25, "The IEDs + BTs that ride a small current (%d: %d IEDs, %d BTs) are not a different kind of "
    "event: the same two entorhinal sinks, of the same size as their matched DSs, with no consistent extra current "
    "elsewhere and no other starting depth. What sets them apart is the moment they arrive: from about 130 ms before, "
    "the upper blade is already firing fast (100\u2013220 Hz higher in all 5 mice, P %s). WT small-current DSs pass "
    "through equally fast moments. The slower, seconds-long activity leans the same way but is not clear inside the "
    "small currents alone (pages 6\u20137). IEDs on their own: the same upper-blade fast activity predicts them where "
    "both sinks are small as where both are big (page 12)." % (
        L3["n_pairs"], L3["n_by_kind"].get("IED", 0), L3["n_by_kind"].get("BT", 0), F_.pnum(_rp["p"])),
    7.5, size=6.2, color="#374151")
save(pdf, fig, "v6_p2")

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
save(pdf, fig, "v6_p3")

# =================================================================================================== p4: the moment
TR = {lab: np.load(os.path.join(TRD, "%s_traces.npz" % lab)) for lab in CTL + IEDP}
pos = E.groupby("lab").cumcount().to_numpy()
W = E[E.grp == "ctl"]
cases = E.loc[P.case]
r_, c_ = linear_sum_assignment(((cases[["up_in", "lo_in"]].to_numpy()[:, None] -
                                 W[["up_in", "lo_in"]].to_numpy()[None]) ** 2).sum(-1))
wt_partner = W.index[c_]
fig, y = F_.page("2 \u00b7 The moment: before an IED or BT the upper blade is already firing fast (130\u201330 ms, all "
                 "five IED+ mice); on average the dentate also fires and bursts a little more, mostly in the last "
                 "second and mostly before BTs (4/5 mice)", "THE FINAL ANSWER \u00b7 THE MOMENT (AMENDED 12-22)", "4a")
y += 0.35
F_.letter(fig, 0.5, y, "a", "Each IED or BT minus the DS of its own mouse with the closest "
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
        ax.set_ylabel("IED or BT minus its\nmatched DS (within-mouse z)", fontsize=5.6, color="#4b5563")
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
F_.letter(fig, 0.5, y, "b", "The dentate's units over the 3 s before: the IED+ mice's IEDs + BTs, their DS partners in "
          "the same mouse and their WT DS partners (all at the same current).", width=7.4)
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
LBL = {"discharge": "IEDs + BTs (IED+ mice)", "ds2": "DSs (DS2), same IED+ mouse, same current",
       "wt": "WT DSs (DS2), same current"}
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
    "averaged (the WT line: each IED or BT's WT partner). The rise in the last ~0.1 s belongs to the event itself and "
    "is shared by all three. Before it, the IEDs + BTs line runs above both partners' through the last second (pink); "
    "further out the three are close. c tests this window by window.", 2.35, size=5.9, color="#374151")
fig.add_artist(plt.Rectangle((5.47 / 8.5, 1 - (y + 2.08) / 11), 2.5 / 8.5, 0.98 / 11, transform=fig.transFigure,
                             fc="#fbeef3", ec="#e7b6c8", lw=0.6))
put(fig, 5.55, y + 1.1, "Amended 12-22, with what we know now. Only the fast activity and the state index rise in all "
    "five mice; interneurons, bursts and firing rise in 4/5 (m28 goes the other way). The \u201c2 s\u201d cell "
    "measures differ mostly in the last second (pooled: from 0.9 s before) and mostly before BTs (IEDs alone fade: "
    "page 4b). They are average differences: per event, cell activity adds nothing to current + fast (pages 4d, 4f), "
    "and the state index's 5/5 partly comes from its own fast-activity part.", 2.35, size=5.4, color="#7a1f45")
y += 2.42
F_.letter(fig, 0.5, y, "c", "The units, window by window: each IED or BT minus its partner (log2 rate; dots: mice).",
          width=5.0)
F_.letter(fig, 5.85, y, "d", "Share of IED+ events that are an IED or BT, by the last second's firing.", width=2.2)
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
ax.set_xticks(xs)
ax.set_xticklabels(["low", "mid", "high"], fontsize=5.2)
ax.set_xlabel("dentate firing, last second\n(thirds, within mouse)", fontsize=5.2, color="#4b5563")
ax.set_ylabel("% IEDs + BTs", fontsize=5.4, color="#4b5563")
ax.set_ylim(-1.5, 32)
ax.legend(fontsize=5.0, frameon=False, loc="upper left")
clean(ax, 5.0)
y += rh * len(rows_w) + 0.6
put(fig, 0.5, y, "The difference sits in the last second before the event: against its own-mouse partner, %s over "
    "1 s\u201340 ms (%d/5 mice, P %s) and %s at 0.5\u20130.2 s (%d/5, P %s); 2\u20131 s leans the same way (P %s); "
    "3\u20132 s and the final 200\u201340 ms do not differ. Against WT partners the IED+ dentate fires more from 2 s "
    "on, in 5/5 mice. With both sinks in a logistic model (a constant per mouse), each doubling of the last second's "
    "firing multiplies the odds of an IED or BT by %.2f (95%% CI %.2f\u2013%.2f, P %s; per mouse %s). The rise is "
    "real but modest on its own (d: %.0f%% \u2192 %.0f%%, rising in %d/5 mice): it is one part of the state. IEDs alone: page 4b." % (
        pct(uw_d[LASTW]["mean_diff"]), uw_d[LASTW]["mice_up"], F_.pnum(uw_d[LASTW]["p"]), pct(uw_d[3]["mean_diff"]),
        uw_d[3]["mice_up"], F_.pnum(uw_d[3]["p"]), F_.pnum(uw_d[1]["p"]), FO["or_per_doubling"], FO["ci"][0],
        FO["ci"][1], F_.pnum(FO["p"]), ", ".join("%s %.2f" % (l, FO["per_mouse"][l]) for l in IEDP),
        100 * pf["ied_mean"][0], 100 * pf["ied_mean"][2], pf["ied_rising"]), 7.5, size=6.0, color="#374151")
put(fig, 0.5, y + 0.44, "Upper-blade 100\u2013220 Hz, 130\u201330 ms (\u201cfast activity\u201d, S3; used on pages 4a\u20134d).",
    7.5, size=6.0, weight="bold", color="#111827")
put(fig, 0.5, y + 0.6, "How strongly the upper blade oscillates at 100\u2013220 Hz just before the event. The LFP on the "
    "contact at the center of the mouse's upper DS2 sink (60, 120 and 180 Hz notched out) is "
    "band-passed at 100\u2013220 Hz (4th-order Butterworth, zero phase) and squared, giving its power over time. That "
    "power is averaged over the 100 ms window that runs from 130 ms to 30 ms before the event's peak, put on a log10 "
    "scale, and taken relative to the mouse's own median over all its events (0 = a typical moment for that mouse); "
    "stopping 30 ms short of the peak leaves the event's own onset out. Within each mouse it is then scaled by the "
    "spread of its events (median and MAD): \u201cper spread\u201d on pages 4c\u20134d is one such unit.", 7.5, size=6.0, color="#374151")
save(pdf, fig, "v6_p4")

# =================================================================================================== p4b: section 2, IEDs only
P4I, P4B, P4A = V4["pairs"]["ied"], V4["pairs"]["bt"], V4["pairs"]["both"]
IMB = V4["ied_minus_bt"]
D4 = V4["d"]
CV4 = np.load(os.path.join(TRD, "v4_curves.npz"))
fig, y = F_.page("2 (IEDs only) · Without the BTs, the upper blade's fast activity just before stands out more, "
                 "and the seconds-long firing less", "THE FINAL ANSWER · THE MOMENT, IEDS ONLY", "4b")
y += 0.2
put(fig, 0.5, y, "Page 4a again, with IEDs alone. The pairing was redone: each of the %d IEDs with the DS of its own mouse "
    "that has the closest two sinks (one to one, so the BTs no longer compete for partners), and with the closest WT "
    "DS. The same was done for the %d BTs alone, for comparison; pairing IEDs and BTs together gives page 4a's pairs "
    "exactly. IEDs per mouse: %s." % (
        V4["n_pairs"]["ied"], V4["n_pairs"]["bt"], ", ".join("%s %d" % (l, n) for l, n in zip(IEDP, P4I["n"]))),
    7.5, size=6.0, color="#374151")
y += 0.58
F_.letter(fig, 0.5, y, "a", "Each IED minus its DS partner (dots: mice; black bar: their mean). Grey tick: IEDs + BTs, as "
          "on page 4a; purple tick: BTs alone.", width=7.4)
y += 0.15
KEYS4 = ["S1", "S2", "S3", "S4", "state"]
words4 = [SW["S1"], SW["S2"], "upper-blade 100–220 Hz, 130–30 ms before", SW["S4"],
          "the state index (the four together)"]
allv = [v for k in KEYS4 for v in P4I["keys"][k]["per_mouse"] + P4B["keys"][k]["per_mouse"]]
ylo4, yhi4 = min(-0.3, min(allv) - 0.1), max(1.0, max(allv) + 0.15)
for k, (key, wd) in enumerate(zip(KEYS4, words4)):
    x0 = 0.95 + k * 1.42
    ax = F_.axes_in(fig, x0, y + 0.32, 1.12, 1.25)
    for lab, d in zip(IEDP, P4I["keys"][key]["per_mouse"]):
        ax.scatter(0, d, s=34, color=MCOL[lab], edgecolor="white", lw=0.5, zorder=3)
    ax.axhline(0, color=SOFT, lw=0.7, ls=(0, (2, 2)))
    ax.plot([-0.25, 0.25], [P4I["keys"][key]["mean_diff"]] * 2, color=INK, lw=1.6, zorder=4)
    ax.plot([0.33, 0.5], [P4A["keys"][key]["mean_diff"]] * 2, color=WT_C, lw=1.8)
    ax.plot([0.33, 0.5], [P4B["keys"][key]["mean_diff"]] * 2, color=BT_C, lw=1.8)
    ax.set_xlim(-0.6, 0.6)
    ax.set_xticks([])
    ax.set_ylim(ylo4, yhi4)
    clean(ax, 5.0)
    if k == 0:
        ax.set_ylabel("IED minus its matched\nDS (within-mouse z)", fontsize=5.6, color="#4b5563")
    put(fig, x0 - 0.05, y - 0.02, wd, 1.3, size=5.8, weight="bold", color=(IED_C if key == "state" else INK))
    pt = P4I["keys"][key]
    fig.text((x0 + 0.56) / 8.5, 1 - (y + 1.73) / 11, "IEDs: %d/5 up · P %s" % (pt["mice_up"], F_.pnum(pt["p"])),
             ha="center", fontsize=5.5, color=(IED_C if pt["p"] < 0.05 else SOFT), weight="bold")
    fig.text((x0 + 0.56) / 8.5, 1 - (y + 1.87) / 11, "IEDs against BTs: P %s" % F_.pnum(IMB["keys"][key]["p"]),
             ha="center", fontsize=5.0, color=SOFT)
hs = [Line2D([], [], ls="", marker="o", ms=4.5, mfc=MCOL[l], mec="white", label=l) for l in IEDP]
hs += [Line2D([], [], color=INK, lw=1.6, label="IEDs, mean of the mice"),
       Line2D([], [], color=WT_C, lw=1.6, label="IEDs + BTs (page 4a)"), Line2D([], [], color=BT_C, lw=1.6,
                                                                              label="BTs alone")]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.95 / 8.5, 1 - (y + 1.97) / 11), ncol=8, frameon=False,
           fontsize=5.4, handletextpad=0.3, columnspacing=0.9)
y += 2.62
F_.letter(fig, 0.5, y, "b", "The dentate's units over the 3 s before: IEDs alone, their DS partners and their WT DS "
          "partners (left); the same for BTs alone (right). Mean of the five mice, ± 1 SE; the last ~0.1 s is the "
          "event itself.", width=7.4)
y += 0.15
t4 = CV4["t"]


def trace4(x, w, nm, col, wd_case, ylab):
    ax = F_.axes_in(fig, x, y, w, 1.55)
    ax.axvspan(-1.0, -0.04, color="#f3e8ee", lw=0, zorder=0)
    for part, c, wd in (("wt", WT_C, "their WT DS partners, same current"),
                        ("ds2", DS_C, "their DS partners, same mouse, same current"), ("case", col, wd_case)):
        A = CV4["tr_%s_%s" % (nm, part)]
        m = np.nanmean(A, axis=0)
        se = np.nanstd(A, axis=0, ddof=1) / np.sqrt(A.shape[0])
        ms = np.convolve(m, k25, mode="same")
        ax.fill_between(t4, ms - se, ms + se, color=c, alpha=0.15, lw=0)
        ax.plot(t4, ms, color=c, lw=1.7, label=wd)
    ax.set_xlim(-3, -0.05)
    ax.set_ylim(-0.6, 1.2)
    ax.axhline(0, color=FAINT, lw=0.5, ls=(0, (2, 2)))
    ax.text(-0.52, 1.15, "the last second", fontsize=5.0, color=DIS_C, ha="center", va="top")
    ax.set_xlabel("s before the event's peak", fontsize=5.8, color="#4b5563")
    if ylab:
        ax.set_ylabel("dentate units, log2 rate\nvs the session (0 = session rate)", fontsize=5.6, color="#4b5563")
    else:
        ax.set_yticklabels([])
    h_, l_ = ax.get_legend_handles_labels()
    ax.legend(h_[::-1], l_[::-1], fontsize=5.0, frameon=False, loc="upper left")
    clean(ax, 5.0)


trace4(0.95, 4.3, "ied", IED_C, "IEDs (%d)" % V4["n_pairs"]["ied"], True)
trace4(5.5, 2.3, "bt", BT_C, "BTs (%d)" % V4["n_pairs"]["bt"], False)
y += 2.3
F_.letter(fig, 0.5, y, "c", "Window by window (log2 rate; dots: mice): IEDs minus their DS partner, IEDs minus their WT "
          "partner, and the IEDs' difference minus the BTs' (does taking the BTs out change it?).", width=7.4)
y += 0.42
rows_w = V4["windows"]["names"]
rh4 = 0.18
LW4 = len(rows_w) - 1
put(fig, 1.95, y - 0.17, "IEDs minus their own-mouse DS", 1.7, size=5.4, weight="bold", color=IED_C)
dotrows(fig, 1.95, y, 1.15, rh4, rows_w, P4I["win_ds2"], (-1.2, 1.2), "difference, log2 (0.2 = +15%)", lab_w=1.4,
        shade_rows=(LW4,))
put(fig, 3.85, y - 0.17, "IEDs minus their WT partner", 1.7, size=5.4, weight="bold", color=WT_C)
dotrows(fig, 3.85, y, 1.15, rh4, rows_w, P4I["win_wt"], (-1.2, 1.2), "difference, log2", labels=False,
        shade_rows=(LW4,))
put(fig, 5.75, y - 0.17, "IEDs minus BTs (each against its DS)", 2.0, size=5.4, weight="bold", color=BT_C)
dotrows(fig, 5.75, y, 1.15, rh4, rows_w,
        [{"mean_diff": v["diff"], "p": v["p"], "mice_up": v["mice_up"], "per_mouse": v["per_mouse"]}
         for v in IMB["win_ds2"]], (-1.2, 1.2), "difference of the differences, log2", labels=False,
        shade_rows=(LW4,))
mice_key(fig, 0.5, y + rh4 * len(rows_w) + 0.34, size=5.0, step=0.36)
y += rh4 * len(rows_w) + 0.66
wi, wb, ww = P4I["win_ds2"], P4B["win_ds2"], P4I["win_wt"]
pmin = min([v["p"] for v in IMB["keys"].values()] + [v["p"] for v in IMB["win_ds2"]])
h_ = put(fig, 0.5, y, "Did the BTs muddy section 2? Taking them out does not sharpen b and c. With IEDs alone the "
         "dentate's units run above their DS partners 0.5–0.2 s before (%s, %d/5 mice, P %s), but over the whole "
         "last second the difference is smaller and no longer clear (%s, %d/5, P %s); against WT partners it holds "
         "(%s, %d/5, P %s). Among IEDs and DSs, the share that are IEDs hardly rises with the last second's firing "
         "(%.0f%% → %.0f%% from the lowest to the highest third; odds ×%.2f per doubling, P %s). The BTs carried "
         "more of that firing (last second %s, %d/5, P %s; odds ×%.2f, P %s). What sharpens is the moment just "
         "before: the upper blade's fast activity in the 130–30 ms before is %.2f spreads above the IEDs' partners "
         "(%d/5, P %s), against %.2f for the BTs, and bursting holds (%d/5, P %s). The state index is the same for "
         "both (%+.2f and %+.2f), though for IEDs m34 barely moves (%+.2f). Against each other, IEDs and BTs differ "
         "significantly on no measure and in no window (smallest P %s); the IED-only averages rest on %d IEDs, %d of "
         "them in m3 and %d in m34." % (
             pct(wi[3]["mean_diff"]), wi[3]["mice_up"], F_.pnum(wi[3]["p"]), pct(wi[LW4]["mean_diff"]),
             wi[LW4]["mice_up"], F_.pnum(wi[LW4]["p"]), pct(ww[LW4]["mean_diff"]), ww[LW4]["mice_up"],
             F_.pnum(ww[LW4]["p"]), 100 * D4["ied"]["mean"][0], 100 * D4["ied"]["mean"][2], D4["ied"]["or"],
             F_.pnum(D4["ied"]["p"]), pct(wb[LW4]["mean_diff"]), wb[LW4]["mice_up"], F_.pnum(wb[LW4]["p"]),
             D4["bt"]["or"], F_.pnum(D4["bt"]["p"]), P4I["keys"]["S3"]["mean_diff"], P4I["keys"]["S3"]["mice_up"],
             F_.pnum(P4I["keys"]["S3"]["p"]), P4B["keys"]["S3"]["mean_diff"], P4I["keys"]["S2"]["mice_up"],
             F_.pnum(P4I["keys"]["S2"]["p"]), P4I["keys"]["state"]["mean_diff"], P4B["keys"]["state"]["mean_diff"],
             P4I["keys"]["state"]["per_mouse"][IEDP.index("m34")], F_.pnum(pmin), V4["n_pairs"]["ied"],
             P4I["n"][IEDP.index("m3")], P4I["n"][IEDP.index("m34")]), 7.5, size=5.9, color="#374151")
put(fig, 0.5, y + h_ + 0.12, "The BTs did not muddy section 2; they carried part of it. For IEDs the moment narrows: a "
    "dentate firing more 0.5–0.2 s before, and an upper blade firing fast from 130 ms before. The slower, "
    "seconds-long rise in firing on page 4a owes more to the BTs.",
    7.5, size=6.2, color=IED_C, weight="bold")
save(pdf, fig, "v6_p4b")

# =================================================================================================== p4c, p4d: no partners
V5 = json.load(open(os.path.join(DATA, "ki_v5.json")))
C_SINK, C_DG, C_FAST = "#a0522d", "#2a9d8f", "#0f5f57"
CV5 = np.load(os.path.join(TRD, "v5_curves.npz"))
CW = np.load(os.path.join(TRD, "window_curves.npz"))
VW = json.load(open(os.path.join(DATA, "ki_window.json")))
W5 = V5["words"]
A5, B5 = V5["all"], V5["big"]
SETW = {"all": "all IED+ events", "big": "both sinks big (page 5 a, upper right)"}
fig, y = F_.page("2 (no partners) \u00b7 IEDs against DSs in one model: the current and the upper blade's fast activity "
                 "each predict an IED; cell activity adds little beyond them", "THE FINAL ANSWER \u00b7 THE MOMENT, ONE MODEL",
                 "4c")
y += 0.25
put(fig, 0.5, y, "No matched partners and no WT partners. The difference between IED+ and WT is a property of the mouse "
    "(page 3: every IED+ mouse amplifies more than any WT mouse); here the question is which events of an IED+ mouse are "
    "IEDs. Every IED and DS of the five IED+ mice (BTs set aside: %d IEDs, %s DSs), and separately only those where both "
    "sinks are big (%d IEDs, %d DSs). Current enters the model instead of being matched away: the upper and lower sink "
    "(log2 against the mouse's median DS) and their interaction. Fast activity: the upper blade's 100\u2013220 Hz in the "
    "130\u201330 ms before. Cell activity: interneurons, bursts and dentate firing over the 2 s before, and dentate firing "
    "in the last second. Activity measures as within-mouse z; a constant per mouse." % (
        sum(A5["n_ied"].values()), "{:,}".format(sum(A5["n_ds"].values())), sum(B5["n_ied"].values()),
        sum(B5["n_ds"].values())), 7.5, size=6.0, color="#374151")
y += 1.0
F_.letter(fig, 0.5, y, "a", "Plain averages: the dentate's units over the 3 s before IEDs and DSs of the IED+ mice, and "
          "before the WT mice's DSs (mean of the mice, \u00b1 1 SE).", width=7.4)
y += 0.15
t5 = CV5["t"]
for k, sn in enumerate(("all", "big")):
    ax = F_.axes_in(fig, 0.95 + k * 3.6, y + 0.22, 3.1, 1.5)
    put(fig, 0.95 + k * 3.6, y, SETW[sn], 3.0, size=5.9, weight="bold", color=INK)
    for kind, c, wd in (("WT", WT_C, "before WT DSs (7 WT mice)"), ("DS", DS_C, "before IED+ DSs"),
                        ("IED", IED_C, "before IEDs")):
        A = CW["%s|trace|WT" % sn] if kind == "WT" else CV5["%s|trace|%s" % (sn, kind)]
        m = np.nanmean(A, axis=0)
        se = np.nanstd(A, axis=0, ddof=1) / np.sqrt(A.shape[0])
        ms = np.convolve(m, k25, mode="same")
        ax.fill_between(t5, ms - se, ms + se, color=c, alpha=0.15, lw=0)
        ax.plot(t5, ms, color=c, lw=1.7, label=wd)
    ax.axvspan(-1.0, -0.04, color="#f3e8ee", lw=0, zorder=0)
    ax.axvspan(-2.0125, -1.0125, color="#eef0f3", lw=0, zorder=0)
    ax.text(-1.5, 1.16, "2\u20131 s: page 4e", fontsize=4.8, color="#6b7280", ha="center", va="top")
    ax.axhline(0, color=FAINT, lw=0.5, ls=(0, (2, 2)))
    ax.set_xlim(-3, -0.05)
    ax.set_ylim(-0.6, 1.2)
    ax.set_xlabel("s before the event's peak", fontsize=5.6, color="#4b5563")
    if k == 0:
        ax.set_ylabel("dentate units, log2 rate\nvs the session", fontsize=5.6, color="#4b5563")
    ax.legend(fontsize=5.2, frameon=False, loc="upper left")
    clean(ax, 5.0)
y += 2.42
F_.letter(fig, 0.5, y, "b", "Each predictor with the others held fixed: odds ratio and 95% CI (one logistic model, a "
          "constant per mouse). Sinks per doubling; activity per within-mouse spread.", width=7.4)
y += 0.3
ORD = ["lu", "ll", "lu_x_ll", "S3_z", "S2_z", "S1_z", "S4_z", "fire1s_z"]
rh5 = 0.22
for k, (sn, R5) in enumerate((("all", A5), ("big", B5))):
    x0 = 2.45 + k * 2.85
    put(fig, x0, y - 0.05, SETW[sn], 2.4, size=5.6, weight="bold", color=INK)
    ax = F_.axes_in(fig, x0, y + 0.14, 1.7, rh5 * len(ORD))
    ax.set_ylim(len(ORD) - 0.5, -0.5)
    ax.set_xscale("log")
    ax.set_xlim(0.1, 10)
    ax.axvline(1, color=SOFT, lw=0.6)
    for i, c in enumerate(ORD):
        v = R5["coef"][c]
        col = (C_SINK if c in ("lu", "ll", "lu_x_ll") else (C_FAST if c == "S3_z" else C_DG))
        lo_, hi_ = max(v["lo"], 0.1), min(v["hi"], 10)
        ax.plot([lo_, hi_], [i, i], color=col, lw=1.2)
        ax.scatter(min(max(v["or"], 0.1), 10), i, s=18, color=col, zorder=3)
        sig = v["p"] < 0.05
        put(fig, x0 + 1.75, y + 0.14 + (i + 0.5) * rh5 - 0.06, "\u00d7%.2f \u00b7 P %s" % (v["or"], F_.pnum(v["p"])), 0.9,
            size=4.9, color=(IED_C if sig else "#6b7280"), weight=("bold" if sig else "normal"))
        if k == 0:
            put(fig, 0.5, y + 0.14 + (i + 0.5) * rh5 - 0.06, W5[c], 1.9, size=5.3, color=INK)
    ax.set_yticks([])
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda t_, _p: "\u00d7%g" % t_))
    ax.set_xlabel("odds ratio for an IED", fontsize=5.2, color="#4b5563")
    clean(ax, 4.8, left=False)
y += 0.14 + rh5 * len(ORD) + 0.45
put(fig, 0.5, y, "Interneuron firing and dentate firing over the 2 s are nearly the same measure here (r = 0.99 in every "
    "mouse; bursts r = 0.8\u20130.9 with both), so their separate odds ratios are not interpretable and their CIs are "
    "wide; read the cell measures as a block (c).", 7.5, size=5.4, color=SOFT)
y += 0.42
F_.letter(fig, 0.5, y, "c", "What each block adds once the other two are in (likelihood-ratio test of leaving it out).",
          width=7.4)
y += 0.2
BW5 = {"current": "current (both sinks + interaction)", "fast": "upper-blade fast activity",
       "cells": "cell activity (interneurons, bursts, firing 2 s and last second)"}
cxb = [0.5, 3.6, 4.95, 6.3]
for c_, h_ in zip(cxb, ["block", "all IED+ events", "both sinks big", ""]):
    put(fig, c_, y, h_, 2.0, size=5.4, weight="bold")
for i, b in enumerate(("current", "fast", "cells")):
    yy = y + 0.2 + i * 0.18
    put(fig, cxb[0], yy, BW5[b], 3.0, size=5.4)
    for j, R5 in enumerate((A5, B5)):
        v = R5["blocks"][b]
        put(fig, cxb[1 + j], yy, "\u03c7\u00b2 %.1f (df %d) \u00b7 P %s" % (v["lr"], v["df"], F_.pnum(v["p"])), 1.35,
            size=5.4, color=(IED_C if v["p"] < 0.05 else "#6b7280"), weight=("bold" if v["p"] < 0.05 else "normal"))
y += 0.2 + 3 * 0.18 + 0.2
ca, cb = A5["coef"], B5["coef"]
h_ = put(fig, 0.5, y, "In all IED+ events, an IED rather than a DS comes with a bigger upper sink (\u00d7%.2f per doubling, "
         "P %s), more so when the lower sink is big too (interaction \u00d7%.2f, P %s), and with the upper blade "
         "already firing fast (\u00d7%.2f per spread, P %s). Of the cell measures only bursting holds with the others in "
         "the model (\u00d7%.2f, P %s); as a block they add little (P %s). Where both sinks are big the same holds: the fast "
         "activity (\u00d7%.2f, P %s) and bursting (\u00d7%.2f, P %s); the current block still adds (P %s), though no "
         "single sink term is clear inside the quadrant. In a, the units run a little higher before IEDs over the last "
         "second, but that rise does not add once current and fast activity are known. The WT DSs' line (gray) is for "
         "reference only; it is not in the model. Page 4e looks at 2 to 1 s before." % (
             ca["lu"]["or"], F_.pnum(ca["lu"]["p"]), ca["lu_x_ll"]["or"], F_.pnum(ca["lu_x_ll"]["p"]), ca["S3_z"]["or"],
             F_.pnum(ca["S3_z"]["p"]), ca["S2_z"]["or"], F_.pnum(ca["S2_z"]["p"]), F_.pnum(A5["blocks"]["cells"]["p"]),
             cb["S3_z"]["or"], F_.pnum(cb["S3_z"]["p"]), cb["S2_z"]["or"], F_.pnum(cb["S2_z"]["p"]),
             F_.pnum(B5["blocks"]["current"]["p"])), 7.5, size=6.0, color="#374151")
save(pdf, fig, "v6_p4c")

# ---------------------------------------------------------------------------------------------------- p4d
MK5 = [("current", "current", C_SINK, "-"), ("fast", "fast activity", C_FAST, (0, (1, 1))),
       ("cells", "cell activity", C_DG, (0, (3, 1.5))), ("current + fast", "current + fast", "#d08a3c", "-"),
       ("all three", "all three", INK, "-")]
fig, y = F_.page("2 (no partners) \u00b7 Predicting IEDs: current and fast activity together reach AUC %.2f; adding cell "
                 "activity does not raise it" % A5["models"]["current + fast"]["mean"],
                 "THE FINAL ANSWER \u00b7 THE MOMENT, ONE MODEL", "4d")
y += 0.3
F_.letter(fig, 0.5, y, "a", "ROC curves inside each IED+ mouse, IEDs against DSs. Fitted with the five mice pooled (a "
          "constant per mouse), 5-fold cross-validation \u00d7 10; curves averaged over the repeats.", width=7.4)
y += 0.2
hs = [Line2D([], [], color=c, lw=1.6, ls=ls, label=wd) for _k, wd, c, ls in MK5]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.95 / 8.5, 1 - (y - 0.05) / 11), ncol=5, frameon=False,
           fontsize=5.4, handlelength=2.2, columnspacing=1.2)
y += 0.4
for r_, sn in enumerate(("all", "big")):
    R5 = V5[sn]
    put(fig, 0.5, y, SETW[sn], 4.0, size=6.2, weight="bold", color=INK)
    y += 0.2
    for k, lab in enumerate(IEDP):
        ax = F_.axes_in(fig, 0.95 + k * 1.43, y + 0.3, 1.15, 1.15)
        ax.plot([0, 1], [0, 1], color=FAINT, lw=0.5, ls=(0, (2, 2)))
        for j, (key_, _wd, c, ls) in enumerate(MK5):
            kk = "%s|%s|%s" % (sn, key_, lab)
            if kk in CV5.files:
                ax.plot(CV5["fpr"], CV5[kk], color=c, lw=1.2, ls=ls)
            ax.text(0.97, 0.04 + j * 0.095, "%.2f" % R5["models"][key_]["within"].get(lab, np.nan), fontsize=4.8, color=c,
                    ha="right", va="bottom", transform=ax.transAxes, weight="bold")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_aspect("equal")
        ax.set_xticks([0, 0.5, 1])
        ax.set_yticks([0, 0.5, 1])
        ax.set_title("%s\n%d IEDs, %d DSs" % (lab, R5["n_ied"][lab], R5["n_ds"][lab]), fontsize=5.4, color=MCOL[lab],
                     weight="bold", pad=2, linespacing=1.1)
        if k == 0:
            ax.set_ylabel("IEDs found", fontsize=5.2, color="#4b5563")
        else:
            ax.set_yticklabels([])
        ax.set_xlabel("DSs called an IED", fontsize=4.8, color="#4b5563")
        clean(ax, 4.6)
    y += 1.95
F_.letter(fig, 0.5, y, "b", "Area under the ROC curve, every mouse.", width=7.4)
y += 0.15
cx5 = [0.5, 2.3, 2.8, 3.3, 3.8, 4.3, 4.85, 5.5, 6.25, 6.85, 7.45]
put(fig, cx5[1], y, "all IED+ events", 3.0, size=5.6, weight="bold")
put(fig, cx5[8], y, "both sinks big: mean", 2.0, size=5.6, weight="bold")
y += 0.18
for c_, h_ in zip(cx5, ["model", "m13", "m28", "m3", "m5", "m34", "mean", "other 4 \u2192 this", "mice",
                        "other 4 \u2192 this", ""]):
    put(fig, c_, y, h_, 0.7 if c_ > 1 else 1.5, size=5.4, weight="bold", color=(MCOL.get(h_) or INK))
y += 0.2
MROWS = [("current", "current"), ("fast", "fast activity"), ("cells", "cell activity"), ("fast + cells", "fast + cells"),
         ("current + fast", "current + fast"), ("current + cells", "current + cells"), ("all three", "all three")]
for i, (key_, nm) in enumerate(MROWS):
    yy = y + i * 0.18
    hl = key_ in ("current + fast", "all three")
    if hl:
        fig.add_artist(plt.Rectangle((0.45 / 8.5, 1 - (yy + 0.16) / 11), 7.6 / 8.5, 0.18 / 11, transform=fig.transFigure,
                                     fc="#fbe9e9", ec="none"))
    va, vb = A5["models"][key_], B5["models"][key_]
    put(fig, cx5[0], yy, nm, 1.8, size=5.4, weight=("bold" if hl else "normal"))
    for j, lab in enumerate(IEDP):
        put(fig, cx5[1 + j], yy, "%.2f" % va["within"][lab], 0.5, size=5.4)
    put(fig, cx5[6], yy, "%.2f" % va["mean"], 0.5, size=5.4, weight="bold")
    put(fig, cx5[7], yy, "%.2f" % va["mean_lomo"], 0.5, size=5.4, color=SOFT)
    put(fig, cx5[8], yy, "%.2f" % vb["mean"], 0.5, size=5.4, weight="bold")
    put(fig, cx5[9], yy, "%.2f" % vb["mean_lomo"], 0.5, size=5.4, color=SOFT)
y += len(MROWS) * 0.18 + 0.12
put(fig, 0.5, y, "\u201cOther 4 \u2192 this\u201d: trained on the other four mice, tested on this one (mean of the five). "
    "m3 has 7 IEDs (5 where both sinks are big), so its AUC moves a lot from model to model.", 7.5, size=5.3, color=SOFT)
y += 0.4
am = A5["models"]
put(fig, 0.5, y, "The answer, without partners. The current alone predicts an IED with AUC %.2f, the upper blade's fast "
    "activity alone %.2f, cell activity alone %.2f. Current and fast activity together reach %.2f (trained on four mice "
    "and tested on the fifth, %.2f; above both alone in %d/5 mice); adding cell activity gives %.2f, no gain. Where "
    "both sinks are big: current + fast %.2f, all three %.2f. So, for IEDs: an amplifying circuit (page 3), a big "
    "entorhinal current, and an upper blade already firing fast just before. The slower cell activity leans the same way "
    "but carries nothing the other two do not: per event its difference is small, and much of it comes with the "
    "bigger currents and the faster upper blade (page 4f)." % (
        am["current"]["mean"], am["fast"]["mean"], am["cells"]["mean"], am["current + fast"]["mean"],
        am["current + fast"]["mean_lomo"], sum(am["current + fast"]["within"][l] > max(am["current"]["within"][l],
                                                                         am["fast"]["within"][l]) for l in IEDP),
        am["all three"]["mean"], B5["models"]["current + fast"]["mean"],
        B5["models"]["all three"]["mean"]), 7.5, size=6.2, color=IED_C, weight="bold")
save(pdf, fig, "v6_p4d")

# ---------------------------------------------------------------------------------------------------- p4e: 2 to 1 s
WA, WB = VW["all"], VW["big"]
fig, y = F_.page("2 \u00b7 Two to one second before: the dentate fires in bigger surges before an IED than before a DS; "
                 "WT DSs come at the same firing rate as IED+ DSs, but steadier", "THE FINAL ANSWER \u00b7 THE MOMENT, "
                 "2 TO 1 S BEFORE", "4e")
y += 0.25
put(fig, 0.5, y, "Window: 2 to 1 s before the event's peak (40 bins of 25 ms; gray on page 4c a). All dentate units of a "
    "recording pooled; each bin's spike count is recovered exactly from the traces. Measures per event: firing rate (log2 "
    "against the session's rate, 0 = the session); Fano factor (variance / mean of the 40 bin counts, log2; 0 = steady, "
    "Poisson-like firing, higher = firing that comes in surges); CV (SD / mean of the counts). Across events: the SD of "
    "the firing rate among a mouse's IEDs, or among its DSs. Events: IED+ mice %d IEDs and %s DSs (BTs set aside); WT "
    "mice %s DSs. IEDs against DSs: within each IED+ mouse, labels shuffled within mouse (20,000 times), the five mice "
    "weighted the same. WT against IED+: one value per mouse, exact permutation over all 792 splits of the 12 mice." % (
        WA["n"]["IED+ IED"], "{:,}".format(WA["n"]["IED+ DS"]), "{:,}".format(WA["n"]["WT DS"])), 7.5, size=6.0,
    color="#374151")
y += 0.9
PAN = [("rate", "firing rate, log2\nvs the session"), ("fano", "Fano factor, log2\n(0 = Poisson)"),
       ("cv", "CV of the bin counts"), ("sd_rate", "SD of the firing rate\nacross events")]
GX = [0, 1, 2]
GW = ["WT\nDSs", "IED+\nDSs", "IED+\nIEDs"]


def pline(fig, x, yy, txt, sig, w=1.6):
    put(fig, x, yy, txt, w, size=4.9, color=(IED_C if sig else "#6b7280"), weight=("bold" if sig else "normal"))


for r_, (sn, RW) in enumerate((("all", WA), ("big", WB))):
    F_.letter(fig, 0.5, y, "ab"[r_], ("All events" if sn == "all" else "Only events with both sinks big (page 5 a, "
              "upper right; WT: both sinks above the WT mouse's median DS)") + ". One dot per mouse; bar: mean of the "
              "mice; lines join each IED+ mouse's DSs and IEDs.", width=7.4)
    y += 0.3
    for k, (m, yl) in enumerate(PAN):
        x0 = 0.95 + k * 1.9
        ax = F_.axes_in(fig, x0, y, 1.3, 1.45)
        q2 = RW["q2"][m]
        wt = np.array([q2["wt_ds"][l] for l in CTL])
        ds = np.array([q2["iedp_ds"][l] for l in IEDP])
        ie = np.array([q2["iedp_ied"][l] for l in IEDP])
        jit = np.linspace(-0.16, 0.16, len(CTL))
        ax.scatter(GX[0] + jit, wt, s=13, color=[WTS[l] for l in CTL], ec="#4b5563", lw=0.3, zorder=3)
        for i, l in enumerate(IEDP):
            ax.plot([GX[1], GX[2]], [ds[i], ie[i]], color=MCOL[l], lw=0.7, alpha=0.7)
            ax.scatter([GX[1], GX[2]], [ds[i], ie[i]], s=13, color=MCOL[l], zorder=3, lw=0)
        for gx_, v, c in zip(GX, (wt, ds, ie), (WT_C, DS_C, IED_C)):
            ax.plot([gx_ - 0.27, gx_ + 0.27], [v.mean()] * 2, color=c, lw=2.0, zorder=4, solid_capstyle="butt")
        ax.set_xticks(GX)
        ax.set_xticklabels(GW, fontsize=4.9)
        ax.set_xlim(-0.5, 2.5)
        if m == "rate":
            ax.axhline(0, color=FAINT, lw=0.5, ls=(0, (2, 2)))
        ax.set_ylabel(yl, fontsize=5.2, color="#4b5563", linespacing=1.1)
        clean(ax, 4.8)
        q1 = RW["q1"][m]
        yy = y + 1.45 + 0.3
        pline(fig, x0 - 0.15, yy, "IEDs vs DSs (IED+): %d/5 up \u00b7 P %s" % (q1["mice_up"], F_.pnum(q1["p"])),
              q1["p"] < 0.05)
        a_, b_ = q2["ied_vs_wt"], q2["iedds_vs_wt"]
        pline(fig, x0 - 0.15, yy + 0.13, "IED+ IEDs vs WT DSs: P %s" % F_.pnum(a_["p_perm"]), a_["p_perm"] < 0.05)
        pline(fig, x0 - 0.15, yy + 0.26, "IED+ DSs vs WT DSs: P %s" % F_.pnum(b_["p_perm"]), b_["p_perm"] < 0.05)
    y += 1.45 + 0.3 + 0.72
mice_key(fig, 0.95, y - 0.12, size=5.0, step=0.36)
put(fig, 2.85, y - 0.12, "\u25cf WT mice (gray, one dot each)", 2.0, size=5.0, color=WT_C, weight="bold")
y += 0.22
F_.letter(fig, 0.5, y, "c", "IEDs minus DSs inside each IED+ mouse (the mouse's mean before its IEDs minus before its DSs).",
          width=7.4)
y += 0.22
cxw = [0.5, 2.45, 2.95, 3.45, 3.95, 4.45, 5.05, 5.85, 6.85]
for c_, h_ in zip(cxw, ["measure", "m13", "m28", "m3", "m5", "m34", "mean", "mice up \u00b7 P", "both sinks big"]):
    put(fig, c_, y, h_, 1.4, size=5.3, weight="bold", color=(MCOL.get(h_) or INK))
y += 0.19
QW = [("rate", "firing rate (log2)"), ("fano", "Fano factor (log2)"),
      ("fano_adj", "Fano factor beyond the rate (log2)"), ("cv", "CV of the bin counts"),
      ("sd_rate", "SD across events (log2 ratio)")]
for i, (m, nm) in enumerate(QW):
    yy = y + i * 0.17
    va, vb = WA["q1"][m], WB["q1"][m]
    put(fig, cxw[0], yy, nm, 1.95, size=5.3)
    for j, l in enumerate(IEDP):
        put(fig, cxw[1 + j], yy, "%+.2f" % va["per_mouse"][l], 0.5, size=5.3)
    put(fig, cxw[6], yy, "%+.2f" % va["mean"], 0.6, size=5.3, weight="bold")
    pline(fig, cxw[7], yy + 0.01, "%d/5 \u00b7 P %s" % (va["mice_up"], F_.pnum(va["p"])), va["p"] < 0.05, 1.0)
    pline(fig, cxw[8], yy + 0.01, "%+.2f \u00b7 %d/5 \u00b7 P %s" % (vb["mean"], vb["mice_up"], F_.pnum(vb["p"])),
          vb["p"] < 0.05, 1.3)
y += len(QW) * 0.17 + 0.08
put(fig, 0.5, y, "Fano factor beyond the rate: within each mouse, the log2 Fano factor regressed on the firing rate over the "
    "mouse's DSs; the IEDs' residual. It asks whether the surges are bigger than the higher rate alone would bring. The "
    "Fano factor of pooled units also grows with how many units a recording has and how together they fire, so between "
    "mice (a\u2013b) it is read with the CV beside it; pooled session rates are %.0f\u2013%.0f spikes/s in the WT "
    "recordings and %.0f\u2013%.0f in the IED+ ones." % (
        min(VW["pooled_rate_hz"][l] for l in CTL), max(VW["pooled_rate_hz"][l] for l in CTL),
        min(VW["pooled_rate_hz"][l] for l in IEDP), max(VW["pooled_rate_hz"][l] for l in IEDP)), 7.5, size=5.3,
    color=SOFT)
y += 0.5
r1, f1, fa1, c1, s1 = (WA["q1"][m] for m in ("rate", "fano", "fano_adj", "cv", "sd_rate"))
qr, qf, qc, qs = (WA["q2"][m] for m in ("rate", "fano", "cv", "sd_rate"))
put(fig, 0.5, y, "In the IED+ mice, 2 to 1 s before, the dentate fires a little more before an IED than before a DS (%s, "
    "%d/5 mice, P %s) and in bigger surges (Fano factor \u00d7%.2f, %d/5, P %s; CV %d/5, P %s), and the surges are "
    "bigger than the extra firing alone would bring (%d/5, P %s). From one IED to the next the rate is no more variable "
    "than from one DS to the next (%d/5, P %s): the variability is inside the second, not between events. WT against "
    "IED+: before WT DSs the dentate fires at the same rate as before IED+ DSs (P %s) and before IEDs (P %s), but more "
    "steadily: the CV is lower than before IED+ DSs (P %s) and lowest against IEDs (Fano P %s, CV P %s). So the "
    "surging firing is partly a property of the IED+ dentate (its DSs too) and grows further before an IED." % (
        pct(r1["mean"]), r1["mice_up"], F_.pnum(r1["p"]), 2 ** f1["mean"], f1["mice_up"], F_.pnum(f1["p"]),
        c1["mice_up"], F_.pnum(c1["p"]), fa1["mice_up"], F_.pnum(fa1["p"]), s1["mice_up"], F_.pnum(s1["p"]),
        F_.pnum(qr["iedds_vs_wt"]["p_perm"]), F_.pnum(qr["ied_vs_wt"]["p_perm"]), F_.pnum(qc["iedds_vs_wt"]["p_perm"]),
        F_.pnum(qf["ied_vs_wt"]["p_perm"]), F_.pnum(qc["ied_vs_wt"]["p_perm"])), 7.5, size=6.2, color=IED_C,
    weight="bold")
save(pdf, fig, "v6_p4e")

# =================================================================================================== p4f: why the cells add nothing
fig = draw_why(F_)
save(pdf, fig, "v6_p4f")

# =================================================================================================== p5: the current
fig, y = F_.page("3 \u00b7 The current sets the odds, most when both sinks are big \u2014 but %.0f%% of IEDs + BTs ride "
                 "a current smaller than the mouse's typical dentate spike" % pct_low,
                 "THE FINAL ANSWER \u00b7 THE CURRENT", 5)
y += 0.35
F_.letter(fig, 0.5, y, "a", "Every IED+ event's two sinks (each against its mouse's median dentate spike).", width=3.6)
F_.letter(fig, 4.4, y, "b", "Share of events that are an IED or BT, by both sinks together, mouse by mouse.", width=3.6)
y += 0.15
I = E[E.grp == "ied"].copy()
med_ds = I[I.dis == 0].groupby("lab")[["up_in", "lo_in"]].median()
I["up_r"] = I.up_in / I.lab.map(med_ds.up_in)
I["lo_r"] = I.lo_in / I.lab.map(med_ds.lo_in)
ax = F_.axes_in(fig, 0.95, y, 3.0, 2.8)
d0 = I[I.dis == 0]
ax.scatter(d0.up_r.clip(0.1, 8), d0.lo_r.clip(0.1, 8), s=2.5, color="#c9d6e6", lw=0, rasterized=True, label="DS (DS2)")
for k, c in (("BT", BT_C), ("IED", IED_C)):
    d1 = I[I.kind == k]
    ax.scatter(d1.up_r.clip(0.1, 8), d1.lo_r.clip(0.1, 8), s=9, color=c, edgecolor="white", lw=0.3, label=k, zorder=3)
ax.axvline(1, color=INK, lw=0.6, ls=(0, (3, 2)))
ax.axhline(1, color=INK, lw=0.6, ls=(0, (3, 2)))
ax.fill_between([1, 8], 1, 8, color="#fbeee0", alpha=0.7, lw=0, zorder=0)
QW = {"both_big": "both big", "upper_only": "upper only", "lower_only": "lower only", "both_small": "both small"}
for qk, (xx, yy, ha, va) in {"both_big": (7.6, 7.6, "right", "top"), "upper_only": (7.6, 0.11, "right", "bottom"),
                             "lower_only": (0.11, 7.6, "left", "top"), "both_small": (0.11, 0.11, "left", "bottom")}.items():
    qc_ = QC[qk]
    ax.text(xx, yy, "%s: %d events\n%d of the %d IEDs, %d of the %d BTs\nof its events: %.0f%% IEDs, %.0f%% BTs" % (
        QW[qk], qc_["pooled"]["all"], qc_["pooled"]["IED"], TOT["IED"], qc_["pooled"]["BT"], TOT["BT"],
        100 * qc_["share_IED_mean"], 100 * qc_["share_BT_mean"]), fontsize=4.6, ha=ha, va=va,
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
F_.letter(fig, 0.5, y, "c", "By quadrant: the share of events that are IEDs (red) and BTs (purple); bars: mean of the "
          "mice; dots: each mouse's IEDs.", width=3.6)
F_.letter(fig, 4.4, y, "d", "As a predictor of IEDs + BTs: ROC curves within mouse (mean of the five), nothing "
          "fitted. IEDs alone: page 10.", width=3.6)
y += 0.15
ax = F_.axes_in(fig, 0.95, y, 3.0, 2.2)
qn = ["both_small", "upper_only", "lower_only", "both_big"]
for i, qk in enumerate(qn):
    si_, sb_ = 100 * QC[qk]["share_IED_mean"], 100 * QC[qk]["share_BT_mean"]
    ax.bar(i, si_, 0.6, color=IED_C, lw=0, alpha=(0.95 if qk == "both_big" else 0.55))
    ax.bar(i, sb_, 0.6, bottom=si_, color=BT_C, lw=0, alpha=(0.85 if qk == "both_big" else 0.45))
    for j, lab in enumerate(IEDP):
        ax.scatter(i - 0.18 + j * 0.09, 100 * QC[qk]["share_IED_mice"][lab], s=10, color=MCOL[lab], edgecolor="white",
                   lw=0.3, zorder=3)
    ax.text(i, -6.5, "%d IEDs\n%d BTs" % (QC[qk]["pooled"]["IED"], QC[qk]["pooled"]["BT"]), ha="center", va="top",
            fontsize=4.8, color=(DIS_C if qk == "both_big" else SOFT), weight=("bold" if qk == "both_big" else "normal"))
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
ax.set_xlabel("DSs called an IED or BT (false positive rate)", fontsize=5.2, color="#4b5563")
ax.set_ylabel("IEDs + BTs found (true positive rate)", fontsize=5.4, color="#4b5563")
ax.legend(fontsize=4.8, frameon=False, loc="lower right")
clean(ax, 5.0)
y += 3.0
cp = SA["compare"]
put(fig, 0.5, y, "IEDs gather where both sinks are big: %d of the %d IEDs (%.0f%%) and %d of the %d BTs sit in that "
    "quadrant (a, c), where %.0f%% of events are an IED or BT, against %.0f%% (upper only), %.0f%% (lower only) and "
    "%.0f%% (both small); it is the highest quadrant in %d/5 mice. The two sinks interact (logistic, a constant per "
    "mouse; interaction P %s): each "
    "doubling of the lower sink multiplies the odds by %.2f when the upper sink is half its typical size, %.2f at its "
    "typical size and %.2f at twice it. So the lower sink counts when the upper sink is big too." % (
        QC["both_big"]["pooled"]["IED"], TOT["IED"], 100 * QC["both_big"]["of_all_IED"], QC["both_big"]["pooled"]["BT"],
        TOT["BT"], 100 * QD["mean_p"]["both_big"], 100 * QD["mean_p"]["upper_only"],
        100 * QD["mean_p"]["lower_only"], 100 * QD["mean_p"]["both_small"], QD["both_big_highest"], F_.pnum(SI["p"]),
        lo_or[-1], lo_or[0], lo_or[1]), 7.5, size=6.0, color="#374151")
put(fig, 0.5, y + 0.62, "As a single predictor, \u201cboth big\u201d (the smaller of the two sinks, each against its "
    "median) does not beat the upper sink alone: AUC %.2f against %.2f (bootstrap P %s; %d/5 mice higher), and the "
    "sum of the two (%.2f) does not either (P %s). Most events lie along the diagonal of a, where the two sinks rise "
    "together, so the upper sink already carries most of what the pair says. Fitted with their interaction "
    "(cross-validated, page 9), the two sinks reach AUC %.2f against %.2f for the two simply added \u2014 almost all "
    "of the gain in m3 (%.2f \u2192 %.2f). The current alone never comes close to deciding: %.0f%% of IEDs + BTs ride "
    "a current (the two sinks' mean) below the mouse's own median DS, and %d have both sinks below it. Inside the "
    "both-big quadrant, what tells an IED from a DS: page 11." % (
        mean_auc["both_min"], mean_auc["upper"], F_.pnum(cp["both_min_minus_upper"]["p"]),
        cp["both_min_minus_upper"]["mice_up"], mean_auc["both_sum"], F_.pnum(cp["both_sum_minus_upper"]["p"]),
        fit_ci["mean_within"], fit_ca["mean_within"], fit_ca["within"]["m3"], fit_ci["within"]["m3"], pct_low,
        QD["n_dis"]["both_small"]), 7.5, size=6.0, color="#374151")
save(pdf, fig, "v6_p5")

# =================================================================================================== p6: small currents
_lm = np.load(os.path.join(TRD, "low_maps.npz"))
_rs = np.load(os.path.join(TRD, "ramp_summary.npz"))
nl = L3["n_pairs"]
w_s3 = RP["windows"]["up_-130_-30"]
fig, y = F_.page("4 \u00b7 The small-current IEDs + BTs: the same entorhinal sinks, in the same place \u2014 they land "
                 "on an upper blade already firing fast", "THE FINAL ANSWER \u00b7 THE SMALL CURRENTS", 6)
y += 0.3
put(fig, 0.5, y, "Just under a quarter of the IEDs + BTs (%d of %d: %d of the %d IEDs, %d of the %d BTs) come on two "
    "sinks smaller than the mouse's typical DS. Each was paired with a DS of the same mouse with the closest two sinks "
    "(also below the median), so the current is held fixed. Are they a different kind of event, made by current from "
    "somewhere else? Or the same entorhinal volley arriving at a different moment?" % (
        nl, low["n_dis"], L3["n_by_kind"].get("IED", 0), TOT["IED"], L3["n_by_kind"].get("BT", 0), TOT["BT"]), 7.5,
    size=6.3,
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
for j, (key_, wd) in enumerate((("csd_dis", "small-current IEDs + BTs"), ("csd_ds2", "their matched DSs"))):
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
for key_, col, wd in (("up_wt_mice", WT_C, "WT: small-current DSs"),
                      ("up_ds2_mice", DS_C, "IED+: their matched DSs"),
                      ("up_dis_mice", DIS_C, "IED+: small-current IEDs + BTs")):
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
    "%.2f\u2013%.2f). m3 (%.2f) and m5 (%.2f) differ more: m5's IEDs + BTs add a strong source just above the lower "
    "sink as they peak, which is why the median is shown. The current off the two sinks is not larger (c)." % (
        L3["profile_r_dis_ds2"], min(rpm["m13"], rpm["m28"], rpm["m34"]), max(rpm["m13"], rpm["m28"], rpm["m34"]),
        rpm["m3"], rpm["m5"]), 3.6, size=5.8, color="#374151")
put(fig, 4.4, y, "Nothing differs 1 s to 130 ms before. From about 130 ms to 30 ms before (pink), the upper blade's "
    "100\u2013220 Hz power runs higher before the IEDs + BTs in every mouse; the grey band is the event's own rise. The "
    "lower blade: %d/5 mice, P %s (each mouse on page 7)." % (
        RP["windows"]["lo_-130_-30"]["mice_up"], F_.pnum(RP["windows"]["lo_-130_-30"]["p"])), 3.6, size=5.8,
    color="#374151")
y += 0.78
F_.letter(fig, 0.5, y, "c", "IED or BT minus its matched DS, every IED+ mouse (one dot each).", width=3.9)
F_.letter(fig, 4.75, y, "d", "Share of events that are an IED or BT, by the state index (thirds, within mouse).", width=3.3)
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
ax.set_xticks(xs)
ax.set_xticklabels(["quiet", "middle", "active"], fontsize=5.6)
ax.set_ylabel("% of events that are a BT or an IED", fontsize=5.6, color="#4b5563")
ax.set_ylim(-1.5, 45)
ax.legend(fontsize=5.0, frameon=False, loc="upper left")
clean(ax, 5.2)
y += rh * len(ROWS) + 0.42
put(fig, 0.5, y, "Small currents: \u00d7%.1f from the quietest to the most active third (%.0f%% \u2192 %.0f%%), rising "
    "in %d/5 mice; large currents: \u00d7%.1f. Inside the small-current events alone, the unfitted state index tells an "
    "IED or BT from a DS in every mouse (AUC %.2f on average, %d/5 above chance; within-mouse permutation "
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
save(pdf, fig, "v6_p6")

# =================================================================================================== p7: timing shown
fig, y = F_.page("4 (continued) \u00b7 The timing, mouse by mouse: in every IED+ mouse the small-current IEDs + BTs "
                 "land on an upper blade already firing fast; WT DSs pass through equally fast moments",
                 "THE FINAL ANSWER \u00b7 THE SMALL CURRENTS, SHOWN", 7)
y += 0.35
F_.letter(fig, 0.5, y, "e", "Upper blade, window by window: each small-current IED or BT minus its matched DS, "
          "100\u2013220 Hz (log10 power; dots: mice).", width=3.75)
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
F_.letter(fig, 0.5, y, "g", "Small currents only: share of events that are an IED or BT, by the upper blade's fast activity in the "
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
ax.set_xticks(xs)
ax.set_xticklabels(["slowest third", "middle", "fastest third"], fontsize=5.4)
ax.set_ylabel("% of small-current events that are a BT or an IED", fontsize=5.4, color="#4b5563")
ax.set_ylim(-1.5, 30)
ax.legend(fontsize=4.8, frameon=False, loc="upper left", ncol=2)
clean(ax, 5.2)
ax = F_.axes_in(fig, 4.85, y, 2.95, 2.1)
for nm, col, wd in (("fast", DIS_C, "fast activity, 130\u201330 ms"), ("slow", "#2a9d8f", "slower: interneurons, bursts, "
                                                                                          "firing (2 s)"),
                    ("state", INK, "the state index (all four)")):
    ax.plot(xs, [100 * v for v in SMC[nm]["ied_mean"]], "-o", color=col, lw=2.0, ms=4.2, mec="white",
            label="%s \u00b7 rising %d/5" % (wd, SMC[nm]["ied_rising"]))
ax.set_xticks(xs)
ax.set_xticklabels(["lowest third", "middle", "highest third"], fontsize=5.4)
ax.set_ylabel("% of small-current events that are an IED or BT", fontsize=5.4, color="#4b5563")
ax.set_ylim(-1.5, 20)
ax.legend(fontsize=4.8, frameon=False, loc="upper left")
clean(ax, 5.2)
y += 2.55
sw = SMC["units_windows"]
put(fig, 0.5, y, "g. Among small-current events, an IED or BT is about twice as likely in the fastest third (%.0f%% "
    "\u2192 %.0f%%, rising in %d/5 mice; m34, with 4 small-current IEDs + BTs, does not). WT small-current DSs reach "
    "equally fast moments: their fastest third (%d DSs) sits %.1f spreads above their own median, the IED+ fastest "
    "third %.1f. (The battery holds only WT DSs; the seven WT recordings have %d IEDs + BTs in all.)" % (
        100 * fs["ied_mean"][0], 100 * fs["ied_mean"][2], fs["ied_rising"], n_wt_fast_top, fs["level_wt"][2],
        fs["level_ied"][2], WT_RC["IED"] + WT_RC["BT"]), 7.5, size=5.9, color="#374151")
put(fig, 0.5, y + 0.45, "h. The slower measures alone add less at small currents (%.0f%% \u2192 %.0f%%, rising in %d/5), "
    "and in the small-current pairs the dentate's units differ in no window from 3 s to 40 ms (best: 3\u20132 s, "
    "%d/5 up, P %s; the last second %d/5, P %s). The state index, which carries the fast activity, rises in %d/5 "
    "(%.0f%% \u2192 %.0f%%)." % (
        100 * SMC["slow"]["ied_mean"][0], 100 * SMC["slow"]["ied_mean"][2], SMC["slow"]["ied_rising"], sw[0]["mice_up"],
        F_.pnum(sw[0]["p"]), sw[LASTW]["mice_up"], F_.pnum(sw[LASTW]["p"]), SMC["state"]["ied_rising"],
        100 * SMC["state"]["ied_mean"][0], 100 * SMC["state"]["ied_mean"][2]), 7.5, size=5.9, color="#374151")
y += 0.95
put(fig, 0.5, y, "What holds, mouse by mouse. The small-current IEDs + BTs are ordinary entorhinal volleys that "
    "arrive while the upper blade is already firing fast (100\u2013220 Hz, from ~130 ms before; every IED+ mouse). In "
    "an amplifying circuit that is enough for a small volley to tip over; WT DSs pass through equally fast moments "
    "in a circuit that does not amplify. The longer, seconds-long activity matters across all IEDs + BTs (page 4) "
    "but, inside the small currents alone, it is not clear: the timing that tips a small volley is the last ~130 ms "
    "at the upper blade. IEDs on their own: page 12.", 7.5, size=6.2, color=DIS_C, weight="bold")
save(pdf, fig, "v6_p7")

# =================================================================================================== p8: the flower
fig, y = F_.page("Together, event by event: an IED or BT needs the whole flower; WT never grows the circuit petal, "
                 "even when its dentate is active", "THE FINAL ANSWER \u00b7 THE FLOWER", 8)
y += 0.3
put(fig, 0.5, y, "How to read it. One flower per mouse, six petals, one per measure (numbered as in the definitions at "
    "the bottom). The dashed circle is the WT median. A petal reaching past the circle is above the WT median, one "
    "inside it below; every half radius of the circle is one WT spread. IED+ mice: their IEDs + BTs (filled) over "
    "their own DSs (black outline). WT mice: their DSs (filled, pale).", 7.5, size=6.1,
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


put(fig, 0.5, y, "IED+ mice: IEDs + BTs (filled) over their DSs (outline)", 7.4, size=6.4, weight="bold",
    color=DIS_C)
for k, lab in enumerate(IEDP):
    flower_ax(0.55 + k * 1.5, y + 0.38, 1.4, lab)
y += 1.95
put(fig, 0.5, y, "WT mice: DSs", 7.4, size=6.4, weight="bold", color=WT_C)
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
F_.letter(fig, 2.75, y + 0.05, "b", "In the IED+ mice the share of IEDs + BTs climbs with the state index.", width=4.9)
ax = F_.axes_in(fig, 3.1, y + 0.2, 1.9, 1.55)
ob = R["output_by_state"]
ax.plot(xs, [100 * ob["IED+"][str(t_)]["p_dis"] for t_ in xs], "-o", color=DIS_C, lw=2, ms=4.5, mec="white",
        label="IED+")
ax.set_xticks(xs)
ax.set_xticklabels(["quiet", "middle", "active"], fontsize=5.4)
ax.set_xlabel("state index before the event (thirds)", fontsize=5.4, color="#4b5563")
ax.set_ylabel("% IEDs + BTs", fontsize=5.6, color="#4b5563")
ax.set_ylim(-1, 30)
ax.legend(fontsize=5.2, frameon=False, loc="upper left")
clean(ax, 5.2)
put(fig, 5.25, y + 0.25, "In the IED+ mice the share of IEDs + BTs climbs from %.0f%% to %.0f%% from the quietest to "
    "the most active third of moments (WT: only its DSs were measured).\n\nm2 (WT) has interneuron, burst and firing petals "
    "as large as an IED+ mouse's, a circuit petal inside the WT range, and no IEDs. The lab notes m2 may have had "
    "health issues; it stays in." % (100 * ob["IED+"]["0"]["p_dis"], 100 * ob["IED+"]["2"]["p_dis"]), 2.55, size=5.9,
    color="#374151")
y += 2.2
put(fig, 0.5, y, "The six petals", 7.5, size=7.2, weight="bold")
DEF = [
    ("gain", "Circuit (the gain). The mouse's dentate-spike fast power (250\u2013475 Hz, log10 against the event's own "
             "baseline) at the WT median upper sink, read off its own line (page 3 a\u2013b), against the median WT "
             "mouse. One value per mouse, the same for its IEDs + BTs and its DSs."),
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
put(fig, 0.5, yy + 0.06, "Petals 2\u20136: the median over that group of events (a mouse's IEDs + BTs, or its DSs), "
    "minus the median of all WT DSs, divided by their spread (1.4826 \u00d7 MAD). Petal 1: the "
    "mouse's gain divided by the spread of the seven WT gains. The state index (pages 2, 4, 6, 7) is the plain mean of "
    "petals 3\u20136 measured within each mouse (each a robust z over that mouse's events), fixed before it was tested.",
    7.5, size=5.9, color=SOFT)
save(pdf, fig, "v6_p8")

# =================================================================================================== p9: prediction
fig, y = F_.page("How far it goes, IEDs + BTs against DSs: current and state each carry their own share; the two "
                 "sinks together help a little, mostly in m3", "THE FINAL ANSWER \u00b7 PREDICTION AND NEXT STEPS", 9)
y += 0.35
F_.letter(fig, 0.5, y, "a", "ROC curves, IEDs + BTs against DSs inside each IED+ mouse (fitted models: 5-fold "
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
    ax.set_title("%s\n%d IEDs + BTs" % (lab, PM[lab]["n_dis"]), fontsize=5.8, color=MCOL[lab], weight="bold", pad=2,
                 linespacing=1.1)
    ax.set_xticks([0, 0.5, 1])
    ax.set_yticks([0, 0.5, 1])
    if k == 0:
        ax.set_ylabel("IEDs + BTs found", fontsize=5.4, color="#4b5563")
    else:
        ax.set_yticklabels([])
    ax.set_xlabel("DSs called\nan IED or BT", fontsize=5.0, color="#4b5563")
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
    "tested on this one (mean of the five). Page 10 refits every model for IEDs alone.", 7.5, size=5.5, color=SOFT)
y += 0.42
put(fig, 0.5, y, "Current + state gives AUC %s (mean %.2f). Adding the two sinks' interaction lifts the current alone "
    "from %.2f to %.2f (m3: %.2f \u2192 %.2f; the others move by 0.01\u20130.02) and current + state from %.2f to %.2f. "
    "Unfitted, the upper sink alone (%.2f) is as good as any combination of the two sinks; m3's dip below 0.5 for "
    "the added model is most likely the downward bias cross-validation shows when a signal is weak (29 IEDs + BTs; "
    "unfitted, m3's upper sink gives %.2f). Current + state beats the current alone in %d/5 mice and the state alone in %d/5. Neither is close "
    "to a perfect predictor: what tips an amplified dentate into an IED or BT is spread across current and state, with "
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
save(pdf, fig, "v6_p9")
# =================================================================================================== version 3: new pages
CV3 = np.load(os.path.join(TRD, "v3_curves.npz"))
FPR3 = CV3["fpr"]
C_SINK, C_DG, C_FAST = "#a0522d", "#2a9d8f", "#0f5f57"
QCOL = {"both_big": "#e9a25b", "upper_only": "#f4cda3", "lower_only": "#c9d3e3", "both_small": "#7f9cc4"}
QWORD = {"both_big": "both big", "upper_only": "upper only", "lower_only": "lower only", "both_small": "both small"}
SHORT = V3["short"]
SKEYS = [k for k, _w in SHORT]
SWORD = dict(SHORT)
TW = {"ied": "IEDs against DSs", "ied_bt": "IEDs + BTs against DSs", "bt": "BTs against DSs"}
PMT = V3["counts"]["per_mouse_totals"]


def bp(p):
    """a bootstrap P (2,000 resamples)"""
    return "< 0.001" if p < 0.001 else F_.pnum(p)


def kdir(r):
    """mice on the side of the mean"""
    if "mean_mice" not in r:
        return 0, 0
    up = r["mice_up"] if r["mean_mice"] >= 0.5 else r["n_mice"] - r["mice_up"]
    return up, r["n_mice"]


def auc_rows(fig, x, y, w, rh, keys, res, labels=True, lab_w=1.75, xlim=(0.25, 1.0), stat_w=0.75):
    ax = F_.axes_in(fig, x, y, w, rh * len(keys))
    ax.set_ylim(len(keys) - 0.5, -0.5)
    ax.set_xlim(*xlim)
    ax.axvline(0.5, color=SOFT, lw=0.6)
    for i, k in enumerate(keys):
        r = res[k]
        for lab, v in r["per_mouse"].items():
            ax.scatter(v, i, s=12, color=MCOL[lab], edgecolor="white", lw=0.3, zorder=3)
        if "mean_mice" in r:
            ax.plot([r["mean_mice"]] * 2, [i - 0.32, i + 0.32], color=INK, lw=1.2, zorder=4)
            up, n = kdir(r)
            sig = r["p_mice"] < 0.05
            put(fig, x + w + 0.05, y + (i + 0.5) * rh - 0.055, "%.2f · %d/%d · P %s" % (
                r["mean_mice"], up, n, F_.pnum(r["p_mice"])), stat_w, size=4.9,
                color=(IED_C if sig else "#6b7280"), weight=("bold" if sig else "normal"))
        if labels:
            put(fig, x - lab_w - 0.05, y + (i + 0.5) * rh - 0.055, SWORD[k], lab_w, size=5.2,
                color=(INK if k not in ("lu", "ll") else "#4b5563"))
    ax.set_yticks([])
    ax.set_xlabel("AUC inside each mouse (0.5: no better than chance)", fontsize=5.0, color="#4b5563")
    clean(ax, 4.7, left=False)
    return ax


def roc_panel(fig, x, y, s, keys, curve_prefix, xl, yl):
    ax = F_.axes_in(fig, x, y, s, s)
    ax.plot([0, 1], [0, 1], color=FAINT, lw=0.5, ls=(0, (2, 2)))
    for key_, _wd, c, ls in keys:
        ax.plot(FPR3, CV3[curve_prefix + key_], color=c, lw=1.3, ls=ls)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_aspect("equal")
    ax.set_xticks([0, 0.5, 1])
    ax.set_yticks([0, 0.5, 1])
    ax.set_xlabel(xl, fontsize=5.0, color="#4b5563", labelpad=1.5)
    ax.set_ylabel(yl, fontsize=5.0, color="#4b5563", labelpad=1.5)
    clean(ax, 4.7)
    return ax


def model_table(fig, x, y, entries, cols, name_w=1.12, cw=(0.7, 0.3), size=4.9, rh=0.165):
    """A line sample and a short name per model, then per target its pooled AUC (95% CI) and the mean of the mice."""
    W_, H_ = fig.get_size_inches()
    cx_ = x + 0.32 + name_w
    for h_, hc, _res in cols:
        put(fig, cx_, y, h_, cw[0] + cw[1], size=size + 0.3, weight="bold", color=hc)
        put(fig, cx_, y + 0.15, "pooled (95% CI)", cw[0], size=size - 0.4, color=SOFT)
        put(fig, cx_ + cw[0], y + 0.15, "mice", cw[1], size=size - 0.4, color=SOFT)
        cx_ += cw[0] + cw[1] + 0.06
    for i, (key_, nm, c, ls) in enumerate(entries):
        yy = y + 0.34 + i * rh
        fig.add_artist(Line2D([x / W_, (x + 0.26) / W_], [1 - (yy + 0.055) / H_] * 2, transform=fig.transFigure,
                              color=c, lw=1.4, ls=ls))
        put(fig, x + 0.32, yy, nm, name_w, size=size, color=c, weight="bold")
        cx_ = x + 0.32 + name_w
        for _h, _hc, res in cols:
            f = res[key_]
            put(fig, cx_, yy, "%.2f (%.2f–%.2f)" % (f["pooled"], f["ci"][0], f["ci"][1]), cw[0], size=size)
            put(fig, cx_ + cw[0], yy, "%.2f" % f["mean_mice"] if np.isfinite(f["mean_mice"]) else "—", cw[1],
                size=size, weight="bold")
            cx_ += cw[0] + cw[1] + 0.06
    return y + 0.34 + len(entries) * rh


MQK = [("upper_sink", "upper sink alone", C_SINK, (0, (3, 1.5))),
       ("sinks", "the sinks, fitted", C_SINK, "-"),
       ("state_index", "state index", C_DG, (0, (3, 1.5))),
       ("fast", "upper-blade fast activity", C_FAST, (0, (1, 1))),
       ("dentate", "dentate activity, fitted", C_DG, "-"),
       ("short", "whole short list, fitted", INK, "-")]
MODEL_NOTE = ("Nothing fitted: the upper sink; the state index; the upper blade's 100–220 Hz in the 130–30 ms "
              "before. Fitted (logistic, trained on the other four mice and tested on the fifth): the sinks (both and "
              "their interaction); the dentate's activity (S1–S4 and the last second's firing); the whole short "
              "list (the ten measures below). Pooled: the five mice's held-out events together. Mice: the mean AUC of "
              "the mice with at least 5 of the events being called.")

# =================================================================================================== p10: IEDs alone
fig, y = F_.page("IEDs on their own are a little easier to predict than IEDs + BTs — almost all of it in m3, which "
                 "has 7 IEDs; BTs on their own are the hardest", "VERSION 3 · IEDS ON THEIR OWN", 10)
y += 0.35
F_.letter(fig, 0.5, y, "a", "Version 2's models (page 9) refitted for three targets: ROC curves inside each IED+ mouse, "
          "mean of the five (fitted models: 5-fold cross-validation × 10, as on page 9).", width=7.4)
y += 0.2
RC10 = [("un_upper sink", "upper sink alone (nothing fitted)", C_SINK, (0, (3, 1.5)), "unfitted", "upper sink", "sink"),
        ("un_state index", "state index (nothing fitted)", C_DG, (0, (3, 1.5)), "unfitted", "state index", "state"),
        ("fit_" + K_CI, "current: both sinks + their interaction", C_SINK, "-", "fitted", K_CI, "current"),
        ("fit_" + K_CIS, "current (both sinks + interaction) + state", INK, "-", "fitted", K_CIS, "current + state")]
hs = [Line2D([], [], color=c, lw=1.6, ls=ls, label=wd) for _k, wd, c, ls, _a, _b, _s in RC10]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.95 / 8.5, 1 - (y - 0.05) / 11), ncol=4, frameon=False,
           fontsize=5.4, handlelength=2.2, columnspacing=1.2)
y += 0.4
TG = [("ied_bt", "version 2: %d against %s" % (TOT["IED"] + TOT["BT"], "{:,}".format(TOT["DS"])), DIS_C),
      ("ied", "%d against %s; BTs set aside" % (TOT["IED"], "{:,}".format(TOT["DS"])), IED_C),
      ("bt", "%d against %s; IEDs set aside" % (TOT["BT"], "{:,}".format(TOT["DS"])), BT_C)]
XL = {"ied_bt": "DSs called an IED or BT", "ied": "DSs called an IED", "bt": "DSs called a BT"}
YL = {"ied_bt": "IEDs + BTs found", "ied": "IEDs found", "bt": "BTs found"}
for k, (t, sub, col) in enumerate(TG):
    x0 = 0.95 + k * 2.45
    put(fig, x0, y, TW[t], 2.2, size=6.6, weight="bold", color=col)
    put(fig, x0, y + 0.17, sub, 2.2, size=5.4, color=SOFT)
    ax = F_.axes_in(fig, x0, y + 0.42, 1.85, 1.85)
    ax.plot([0, 1], [0, 1], color=FAINT, lw=0.5, ls=(0, (2, 2)))
    for j, (key_, _wd, c, ls, kind_, nm, sh) in enumerate(RC10):
        ax.plot(FPR3, CV3["lump_%s_%s" % (t, key_)].mean(0), color=c, lw=1.4, ls=ls)
        ax.text(0.97, 0.04 + j * 0.09, "%s  %.2f" % (sh, LP[t][kind_][nm]["mean_within"]), fontsize=5.2, color=c,
                ha="right", va="bottom", transform=ax.transAxes, weight="bold")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_aspect("equal")
    ax.set_xticks([0, 0.5, 1])
    ax.set_yticks([0, 0.5, 1])
    ax.set_xlabel(XL[t], fontsize=5.2, color="#4b5563")
    ax.set_ylabel(YL[t], fontsize=5.2, color="#4b5563")
    clean(ax, 5.0)
y += 2.75
F_.letter(fig, 0.5, y, "b", "Area under the ROC curve: IEDs against DSs mouse by mouse, beside the means for the other "
          "two targets.", width=7.4)
y += 0.15
ROWS10 = [("upper sink alone", "unfitted", "upper sink"), ("lower sink alone", "unfitted", "lower sink"),
          ("state index (the four)", "unfitted", "state index"),
          ("current: both sinks added", "fitted", "current (both sinks, added)"),
          ("current: both sinks + their interaction", "fitted", K_CI),
          ("state: the four measures fitted", "fitted", "state, four measures fitted"),
          ("current + state", "fitted", K_CS),
          ("current (both sinks + interaction) + state", "fitted", K_CIS),
          ("current + state index", "fitted", "current + state index")]
cx = [0.5, 3.0, 3.45, 3.9, 4.35, 4.8, 5.3, 5.8, 6.35, 6.95, 7.5]
put(fig, cx[1], y, "IEDs against DSs", 4.0, size=5.8, weight="bold", color=IED_C)
put(fig, cx[9], y, "mean, other targets", 1.2, size=5.8, weight="bold", color=SOFT)
y += 0.2
heads = [("model", INK), ("m13", MCOL["m13"]), ("m28", MCOL["m28"]), ("m3", MCOL["m3"]), ("m5", MCOL["m5"]),
         ("m34", MCOL["m34"]), ("mean", INK), ("without m3", INK), ("other 4 → this", INK), ("IEDs + BTs", DIS_C),
         ("BTs", BT_C)]
for c_, (h_, hc) in zip(cx, heads):
    put(fig, c_, y, h_, 0.6 if c_ > 1 else 2.0, size=5.5, weight="bold", color=hc)
for j, lab in enumerate(IEDP):
    put(fig, cx[1 + j], y + 0.16, "%d IEDs" % LP["ied"]["n_pos"][lab], 0.5, size=4.8, color=SOFT)
y += 0.36
rh = 0.185
for i, (nm, how, key_) in enumerate(ROWS10):
    yy = y + i * rh
    hl = key_ == K_CIS
    if hl:
        fig.add_artist(plt.Rectangle((0.45 / 8.5, 1 - (yy + rh - 0.03) / 11), 7.6 / 8.5, rh / 11,
                                     transform=fig.transFigure, fc="#fbe9e9", ec="none"))
    d_ = LP["ied"][how][key_]
    put(fig, cx[0], yy, nm + ("" if how == "fitted" else " (nothing fitted)"), 2.5, size=5.4,
        weight=("bold" if hl else "normal"))
    for j, lab in enumerate(IEDP):
        put(fig, cx[1 + j], yy, "%.2f" % d_["within"][lab], 0.5, size=5.5)
    put(fig, cx[6], yy, "%.2f" % d_["mean_within"], 0.5, size=5.5, weight="bold")
    put(fig, cx[7], yy, "%.2f" % no_m3(d_["within"]), 0.5, size=5.5)
    put(fig, cx[8], yy, ("%.2f" % d_["mean_lomo"]) if how == "fitted" else "—", 0.5, size=5.5, color=SOFT)
    put(fig, cx[9], yy, "%.2f" % LP["ied_bt"][how][key_]["mean_within"], 0.5, size=5.5, color=DIS_C)
    put(fig, cx[10], yy, "%.2f" % LP["bt"][how][key_]["mean_within"], 0.5, size=5.5, color=BT_C)
y += len(ROWS10) * rh + 0.1
put(fig, 0.5, y, "“Other 4 → this”: trained on the other four IED+ mice, tested on this one (mean of the "
    "five). Without m3: the mean of the other four mice, since m3's 7 IEDs make its AUC unstable.", 7.5, size=5.4,
    color=SOFT)
y += 0.42
F_.letter(fig, 5.35, y, "c", "Mouse by mouse: current (both sinks + interaction) + state.", width=2.6)
ax = F_.axes_in(fig, 5.65, y + 0.2, 2.15, 1.7)
xs3 = [0, 1, 2]
vlast = {lab: LP["bt"]["fitted"][K_CIS]["within"][lab] for lab in IEDP}
for lab, yl_ in zip(IEDP, spread([vlast[l] for l in IEDP], 0.028)):
    vv = [LP[t]["fitted"][K_CIS]["within"][lab] for t in ("ied_bt", "ied", "bt")]
    ax.plot(xs3, vv, "-o", color=MCOL[lab], lw=1.2, ms=3.6, mec="white", mew=0.4)
    ax.text(2.12, yl_, lab, fontsize=4.8, color=MCOL[lab], va="center")
ax.axhline(0.5, color=FAINT, lw=0.5, ls=(0, (2, 2)))
ax.set_xticks(xs3)
ax.set_xticklabels(["IEDs + BTs", "IEDs", "BTs"], fontsize=5.2)
ax.set_xlim(-0.3, 2.45)
ax.set_ylim(0.4, 1.0)
ax.set_ylabel("AUC against DSs", fontsize=5.2, color="#4b5563")
clean(ax, 4.8)
dlt = ", ".join("%s %.2f → %.2f" % (l, LB[K_CIS]["within"][l], LI[K_CIS]["within"][l]) for l in IEDP)
put(fig, 0.5, y, "What it means", 4.6, size=7.0, weight="bold")
put(fig, 0.5, y + 0.2, "Lumping hid a little. IEDs on their own are told from DSs better than IEDs + BTs are: by the "
    "current alone %.2f against %.2f, and once the state is added %.2f against %.2f. The gain is uneven (%s): m3, with 7 "
    "IEDs, jumps; m5 and m34 rise a little; m13 and m28 do not. Without m3 it is %.2f against %.2f. BTs on their own are "
    "predicted worst and gain nothing from the state (%.2f with it, %.2f without), so the state's share of version 2's "
    "AUC came mostly from the IEDs (the state alone: IEDs %.2f, BTs %.2f). Trained on four mice and tested on the "
    "fifth, IEDs alone reach %.2f against %.2f." % (
        LI[K_CI]["mean_within"], LB[K_CI]["mean_within"], LI[K_CIS]["mean_within"], LB[K_CIS]["mean_within"], dlt,
        no_m3(LI[K_CIS]["within"]), no_m3(LB[K_CIS]["within"]), LT[K_CIS]["mean_within"], LT[K_CI]["mean_within"],
        LI["state, four measures fitted"]["mean_within"], LT["state, four measures fitted"]["mean_within"],
        LI[K_CIS]["mean_lomo"], LB[K_CIS]["mean_lomo"]), 4.6, size=6.0, color="#374151")
save(pdf, fig, "v6_p10")

# =================================================================================================== p11: both sinks big
nb = QC["both_big"]["pooled"]
fig, y = F_.page("Both sinks big: an IED rather than a DS comes with an upper blade already firing fast, a bursting "
                 "dentate and still bigger sinks — none decides alone", "VERSION 3 · THE STRONG-INPUT QUADRANT",
                 11)
y += 0.25
put(fig, 0.5, y, "Only the events of page 5 a's upper-right quadrant, both sinks above the mouse's median DS: %d IEDs, "
    "%d BTs and %d DSs (IEDs per mouse: %s). Every measure is taken before the event (each window ends 30 ms or more "
    "before the peak), except the sinks' own size." % (
        nb["IED"], nb["BT"], nb["DS"], ", ".join("%s %d" % (l, QB["ied"]["n_pos"][l]) for l in IEDP)), 7.5, size=6.0,
    color="#374151")
y += 0.52
F_.letter(fig, 0.5, y, "a", "ROC curves inside the quadrant, and the area under each.", width=7.4)
y += 0.08
h_ = put(fig, 0.66, y, MODEL_NOTE, 7.3, size=5.3, color=SOFT)
y += h_ + 0.12
for k, t in enumerate(("ied", "ied_bt")):
    x0 = 0.95 + k * 2.2
    put(fig, x0, y, TW[t], 2.0, size=6.0, weight="bold", color=(IED_C if t == "ied" else DIS_C))
    roc_panel(fig, x0, y + 0.2, 1.75, MQK, "q_both_big_%s_" % t,
              "DSs called an IED" if t == "ied" else "DSs called an IED or BT",
              "IEDs found" if t == "ied" else "IEDs + BTs found")
model_table(fig, 5.15, y + 0.2, MQK, [("IEDs", IED_C, QB["ied"]["fitted"]), ("IEDs + BTs", DIS_C, QB["ied_bt"]["fitted"])],
            name_w=1.02, cw=(0.62, 0.27))
put(fig, 5.15, y + 1.55, "Fitted models against each other (pooled, bootstrap): IEDs, the whole short list against the "
    "sinks %+.2f (P %s), against the dentate's activity %+.2f (P %s). IEDs + BTs: %+.2f (P %s) and %+.2f (P %s)." % (
        QB["ied"]["compare"]["short_minus_sinks"]["diff"], bp(QB["ied"]["compare"]["short_minus_sinks"]["p"]),
        QB["ied"]["compare"]["short_minus_dentate"]["diff"], bp(QB["ied"]["compare"]["short_minus_dentate"]["p"]),
        QB["ied_bt"]["compare"]["short_minus_sinks"]["diff"], bp(QB["ied_bt"]["compare"]["short_minus_sinks"]["p"]),
        QB["ied_bt"]["compare"]["short_minus_dentate"]["diff"], bp(QB["ied_bt"]["compare"]["short_minus_dentate"]["p"])),
    2.85, size=5.0, color=SOFT)
y += 2.55
F_.letter(fig, 0.5, y, "b", "Each short-list measure alone, nothing fitted: AUC inside each mouse (dots), the mean of "
          "the mice (bar); right: mean · mice on its side of 0.5 · P (labels shuffled within mouse).", width=7.4)
y += 0.22
put(fig, 2.3, y - 0.05, TW["ied"], 1.6, size=5.8, weight="bold", color=IED_C)
put(fig, 5.35, y - 0.05, TW["ied_bt"], 1.6, size=5.8, weight="bold", color=DIS_C)
y += 0.14
rhb = 0.165
auc_rows(fig, 2.3, y, 1.5, rhb, SKEYS, QB["ied"]["short"], labels=True, lab_w=1.75)
auc_rows(fig, 5.35, y, 1.5, rhb, SKEYS, QB["ied_bt"]["short"], labels=False)
mice_key(fig, 0.5, y + rhb * len(SKEYS) + 0.3, size=5.0, step=0.36)
y += rhb * len(SKEYS) + 0.85
SC_ = QB["ied"]["screen"]
NTOP = 8
top = sorted(V3["screen_keys"], key=lambda k: -abs(SC_[k].get("mean_mice", 0.5) - 0.5))[:NTOP]
SAME = {"up_hfa1_100": "= S3, short list", "int_2s": "= S1", "cells_dg_burst": "= S2", "cells_dg_2s": "= S4",
        "fire1s": "short list"}
F_.letter(fig, 0.5, y, "c", "The screen: all %d pre-event measures, ranked by how far the mice's mean AUC sits from 0.5 "
          "(IEDs against DSs). The top %d; red: higher before the IED. Nothing outside the short list's kind of "
          "measure (fast activity at the blades, bursting, firing) comes close to the upper blade's fast activity." % (
              len(V3["screen_keys"]), NTOP), width=7.4)
y += 0.17
cxs = [0.5, 3.75, 4.45, 4.95, 5.55, 6.2]
for c_, h_ in zip(cxs, ["measure (window ends 30 ms or more before the peak)", "AUC, mice", "mice", "P", "pooled",
                        "IEDs + BTs: AUC, P"]):
    put(fig, c_, y, h_, 3.2 if c_ < 1 else 1.4, size=5.2, weight="bold")
y += 0.19
for i, k in enumerate(top):
    yy = y + i * 0.152
    r = SC_[k]
    up, n = kdir(r)
    put(fig, cxs[0], yy, "%d. %s" % (i + 1, V3["labels"][k]) + (("  (%s)" % SAME[k]) if k in SAME else ""), 3.2,
        size=5.2, color=INK)
    put(fig, cxs[1], yy, "%.2f" % r["mean_mice"], 0.5, size=5.2, weight="bold",
        color=(IED_C if r["mean_mice"] > 0.5 else DS_C))
    put(fig, cxs[2], yy, "%d/%d" % (up, n), 0.5, size=5.2)
    put(fig, cxs[3], yy, F_.pnum(r["p_mice"]), 0.6, size=5.2)
    put(fig, cxs[4], yy, "%.2f" % r["pooled"], 0.5, size=5.2, color=SOFT)
    rb = QB["ied_bt"]["screen"][k]
    put(fig, cxs[5], yy, "%.2f · P %s" % (rb["mean_mice"], F_.pnum(rb["p_mice"])), 1.2, size=5.2, color=DIS_C)
y += NTOP * 0.152 + 0.14
qb, qbb = QB["ied"], QB["ied_bt"]
pmf = qb["fitted"]["short"]["per_mouse"]
put(fig, 0.5, y, "The answer for this quadrant. When both sinks are big, what makes an IED rather than a DS is what "
    "makes one anywhere: the upper blade already firing fast in the 130–30 ms before (AUC %.2f, %d/5 mice), a "
    "dentate that has been bursting and firing (state index %.2f, %d/5; bursts %.2f), and, even within the quadrant, a "
    "bigger pair of sinks (%.2f, %.2f). Each says about as much as the others. Together, trained on four mice, they "
    "reach %.2f on average (from %s %.2f to %s %.2f): far from a rule. For IEDs + BTs the sinks count for more (%.2f) "
    "and the dentate for less (%.2f)." % (
        qb["short"]["S3"]["mean_mice"], kdir(qb["short"]["S3"])[0], qb["short"]["state"]["mean_mice"],
        kdir(qb["short"]["state"])[0], qb["short"]["S2"]["mean_mice"], qb["short"]["lu"]["mean_mice"],
        qb["short"]["ll"]["mean_mice"], qb["fitted"]["short"]["mean_mice"], min(pmf, key=pmf.get), min(pmf.values()),
        max(pmf, key=pmf.get), max(pmf.values()), qbb["fitted"]["sinks"]["mean_mice"],
        qbb["fitted"]["dentate"]["mean_mice"]), 7.5, size=6.0, color=IED_C, weight="bold")
save(pdf, fig, "v6_p11")

# =================================================================================================== p12: two types?
fig, y = F_.page("Weak-input IEDs are not a second kind: where both sinks are small, the same upper-blade fast activity "
                 "predicts an IED as strongly as where both are big; they are rarer because the current is small",
                 "VERSION 3 · TWO TYPES?", 12)
y += 0.35
F_.letter(fig, 0.5, y, "a", "Where each mouse's IEDs fall (page 5 a's quadrants).", width=3.6)
F_.letter(fig, 4.45, y, "b", "Inside the both-small quadrant: ROC curves, as on page 11.", width=3.5)
y += 0.2
ax = F_.axes_in(fig, 1.15, y + 0.05, 2.7, 1.75)
rows12 = IEDP + ["all"]
QORD = ["both_big", "upper_only", "lower_only", "both_small"]
for i, lab in enumerate(rows12):
    tot_ = TOT["IED"] if lab == "all" else PMT[lab]["IED"]
    left = 0.0
    for q in QORD:
        n_ = QC[q]["pooled"]["IED"] if lab == "all" else QC[q]["per_mouse"][lab]["IED"]
        w_ = n_ / tot_
        ax.barh(i, w_, left=left, color=QCOL[q], height=0.7, lw=0)
        if w_ >= 0.07:
            ax.text(left + w_ / 2, i, str(n_), ha="center", va="center", fontsize=5.0, color=INK)
        left += w_
ax.set_yticks(range(len(rows12)))
ax.set_yticklabels(["%s · %d IEDs" % (l, PMT[l]["IED"]) for l in IEDP] + ["all · %d IEDs" % TOT["IED"]],
                   fontsize=5.2)
for tl_, lab in zip(ax.get_yticklabels(), rows12):
    tl_.set_color(MCOL.get(lab, INK))
    tl_.set_fontweight("bold")
ax.invert_yaxis()
ax.set_xlim(0, 1)
ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda t_, _p: "%d%%" % round(100 * t_)))
ax.set_xlabel("share of the mouse's IEDs (numbers: IEDs)", fontsize=5.2, color="#4b5563")
clean(ax, 4.8)
for j, q in enumerate(QORD):
    xq = 1.15 + j * 0.7
    fig.add_artist(plt.Rectangle((xq / 8.5, 1 - (y + 2.27) / 11), 0.1 / 8.5, 0.1 / 11, transform=fig.transFigure,
                                 fc=QCOL[q], ec="none"))
    put(fig, xq + 0.13, y + 2.18, QWORD[q], 0.6, size=5.0, color="#4b5563")
put(fig, 0.5, y + 2.42, "Share of the quadrant's own events that are IEDs (mean of the mice): %s." % ", ".join(
    "%s %.0f%%" % (QWORD[q], 100 * QC[q]["share_IED_mean"]) for q in QORD), 3.6, size=5.4, color="#374151")
for k, t in enumerate(("ied", "ied_bt")):
    x0 = 4.75 + k * 1.75
    put(fig, x0, y - 0.02, "%s\n(%d against %d)" % (TW[t], sum(QS[t]["n_pos"].values()), sum(QS[t]["n_neg"].values())),
        1.7, size=5.3, weight="bold", color=(IED_C if t == "ied" else DIS_C))
    roc_panel(fig, x0, y + 0.36, 1.4, MQK, "q_both_small_%s_" % t,
              "DSs called an IED" if t == "ied" else "DSs called\nan IED or BT",
              "IEDs found" if t == "ied" else "IEDs + BTs found")
ye = model_table(fig, 4.45, y + 2.2, MQK, [("IEDs", IED_C, QS["ied"]["fitted"]),
                                          ("IEDs + BTs", DIS_C, QS["ied_bt"]["fitted"])], name_w=0.98, cw=(0.62, 0.27))
put(fig, 4.45, ye + 0.04, "Mice: the mean of m13 and m28, the only mice with 5 or more IEDs here (IEDs per mouse: %s)."
    % ", ".join("%s %d" % (l, QS["ied"]["n_pos"][l]) for l in IEDP), 3.5, size=4.9, color=SOFT)
y = max(y + 2.85, ye + 0.62)
F_.letter(fig, 0.5, y, "c", "Each measure on its own, where both sinks are small (open) and where both are big (filled): "
          "pooled AUC with its 95% CI. Right: does the measure work differently in the two quadrants? (measure × "
          "quadrant, logistic with a constant per mouse; odds per spread small / big).", width=7.4)
y += 0.3
put(fig, 2.3, y - 0.05, TW["ied"], 1.6, size=5.8, weight="bold", color=IED_C)
put(fig, 5.35, y - 0.05, TW["ied_bt"], 1.6, size=5.8, weight="bold", color=DIS_C)
y += 0.14
rhc = 0.22
for col_x, t, labels in ((2.3, "ied", True), (5.35, "ied_bt", False)):
    ax = F_.axes_in(fig, col_x, y, 1.5, rhc * len(SKEYS))
    ax.set_ylim(len(SKEYS) - 0.5, -0.5)
    ax.set_xlim(0.3, 0.85)
    ax.axvline(0.5, color=SOFT, lw=0.6)
    for i, k in enumerate(SKEYS):
        for qd, dy, fc in (("both_small", 0.16, "white"), ("both_big", -0.16, QCOL["both_big"])):
            r = V3["quadrants"][qd][t]["short"][k]
            ec = QCOL["both_small"] if qd == "both_small" else "#b8732a"
            ax.plot(r["ci_pooled"], [i + dy] * 2, color=ec, lw=1.0)
            ax.scatter(r["pooled"], i + dy, s=16, facecolor=fc, edgecolor=ec, lw=0.9, zorder=3)
        if labels:
            put(fig, col_x - 1.8, y + (i + 0.5) * rhc - 0.06, SWORD[k], 1.75, size=5.3,
                color=(INK if k not in ("lu", "ll") else "#4b5563"))
        tt = TT[t].get(k)
        txt = ("×%.2f / ×%.2f · P %s" % (tt["or_small"], tt["or_big"], F_.pnum(tt["p_interaction"]))
               if tt else "defines the quadrants")
        put(fig, col_x + 1.55, y + (i + 0.5) * rhc - 0.06, txt, 1.0, size=4.9, color=("#6b7280" if tt else FAINT))
    ax.set_yticks([])
    ax.set_xlabel("pooled AUC (0.5: no better than chance)", fontsize=5.2, color="#4b5563")
    clean(ax, 4.8, left=False)
y += rhc * len(SKEYS) + 0.5
s3s, s3b = QS["ied"]["short"]["S3"], QB["ied"]["short"]["S3"]
h_ = put(fig, 0.5, y, "The answer to the two-types idea. The idea predicts that IEDs riding weak inputs need a more "
         "active dentate than IEDs riding strong ones, so the dentate measures should separate IEDs from DSs better "
         "where both sinks are small. They do not. The upper blade's fast activity predicts an IED in both quadrants "
         "(small: AUC %.2f, P %s; big: %.2f, P %s) with about the same odds per spread (×%.2f and ×%.2f). The "
         "state index leans the same way in both (×%.2f and ×%.2f), and no measure works differently in the "
         "two (every interaction P ≥ %.2f). Only the sinks change: inside the small quadrant their size predicts "
         "nothing. What differs between the two kinds of moments is how often an IED comes (%.0f%% of events where both "
         "sinks are small, %.0f%% where both are big): the current setting the odds, as on page 5." % (
             s3s["pooled"], F_.pnum(s3s["p_pooled"]), s3b["pooled"], F_.pnum(s3b["p_pooled"]),
             TT["ied"]["S3"]["or_small"], TT["ied"]["S3"]["or_big"], TT["ied"]["state"]["or_small"],
             TT["ied"]["state"]["or_big"], min(v["p_interaction"] for v in TT["ied"].values()),
             100 * QC["both_small"]["share_IED_mean"], 100 * QC["both_big"]["share_IED_mean"]), 7.5, size=6.0,
         color="#374151")
put(fig, 0.5, y + h_ + 0.15, "One recipe, two settings: an amplifying circuit, an upper blade already firing fast, and "
    "a current whose size sets the odds. A weak volley needs the same moment a strong one does; it simply finds it "
    "less often. The limit: %d IEDs where both sinks are small, %d of them in m13 and m28, so a moderate difference "
    "between the quadrants cannot be ruled out." % (
        QC["both_small"]["pooled"]["IED"], QS["ied"]["n_pos"]["m13"] + QS["ied"]["n_pos"]["m28"]), 7.5, size=6.1,
    color=IED_C, weight="bold")
save(pdf, fig, "v6_p12")
pdf.close()
print("version 6 written")
