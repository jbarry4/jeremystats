"""PREDICTING IEDs FROM THE DENTATE'S FIRING (12-22): the report for ki15_roc_compute.py.

  python ki16_roc_report.py -> Menus, etc/IED_State_121826/IED_Firing_ROC.pdf, png/roc_p*.png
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
J = json.load(open(os.path.join(DATA, "ki_roc.json")))
C = np.load(os.path.join(TRD, "roc_curves.npz"))
FPR = C["fpr"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
MCOL = {"m13": "#1f6f8b", "m28": "#c47a2c", "m5": "#2a9d8f", "m34": "#7a4fa3", "m3": "#c2185b"}
plt.rcParams.update({"font.family": "Arial", "axes.linewidth": 0.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
                     "xtick.major.size": 2.0, "ytick.major.size": 2.0, "pdf.fonttype": 42})
F_.FOOTER = ("Predicting IEDs from the dentate's firing \u00b7 5 IED+ recordings \u00b7 spike level \u00b7 exploratory, "
             "P values uncorrected \u00b7 2026-12-22")
INK, SOFT, FAINT = F_.INK, F_.SOFT, "#b9bec7"
RED = "#d62728"
VER = {"v2": "IEDs + BTs", "v1": "IEDs"}
MODELS = [("firing windows", "firing windows (middle, late, dip)", "#b2245a", "-"),
          ("firing curve", "firing curve (100 ms steps)", "#e08aa8", (0, (3, 1.5))),
          ("current + fast", "current + fast (best so far)", "#a0522d", "-"),
          ("current + fast + firing windows", "current + fast + firing windows", "#111827", "-"),
          ("current + fast + firing curve", "current + fast + firing curve", "#6b7280", (0, (3, 1.5)))]
UNF = [("early", "early, 3\u20132 s"), ("middle", "middle, 2\u20130.8 s"), ("late", "late, 0.8 s to the cutoff"),
       ("dip", "dip (middle \u2212 early)")]
CUTW = {"0.15": "end 0.15 s before", "0.30": "end 0.3 s before (strict forecast)"}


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


def sig(fig, x, y, txt, p, w=1.0, size=5.3):
    put(fig, x, y, txt, w, size=size, color=(RED if p < 0.05 else "#4b5563"), weight=("bold" if p < 0.05 else "normal"))


def ukey(c, ck):
    return "late_" + ck if c == "late" else c


pdf = PdfPages(os.path.join(OUT, "IED_Firing_ROC.pdf"))
A, B = J["v2|all"], J["v1|all"]
Ab, Bb = J["v2|big"], J["v1|big"]


def m_(R, ck, way, nm):
    v = R["cuts"][ck][way][nm]
    return v["auc"] if way == "pooled" else v["mean"]


# ================================================================================================================ p1
cf, cw, cfw = "current + fast", "firing windows", "current + fast + firing windows"
fig, y = F_.page("Predicting IEDs from the dentate's firing: the difference is real on average but too small "
                 "event by event to predict; current + fast stays the predictor", "PREDICTING IEDs FROM THE DENTATE'S "
                 "FIRING", 1)
y += 0.15
put(fig, 0.5, y, "Why. The pooled time course (IED_Firing_Before_Pooled, page 4) showed that before an IED or BT the IED+ "
    "dentate skips the dip that comes 2 to 0.8 s before its own DSs, and fires more from 0.9 to 0.3 s before. Here that "
    "firing is turned into predictors and tested by ROC: IEDs + BTs against IED+ DSs (the main run, %d against %s), and "
    "IEDs alone against IED+ DSs (%d against the same DSs). Two ways, as asked: every event pooled, and within mouse "
    "(a constant per mouse, the firing as within-mouse z, the AUC computed inside each mouse). Two cutoffs: the "
    "predictors end 0.15 s before the event's peak, as on the figure, or 0.3 s before, a strict forecast." % (
        sum(A["n_pos"].values()), "{:,}".format(sum(A["n_ds"].values())), sum(B["n_pos"].values())), 7.5, size=6.1,
    color="#374151")
y += 0.95
# the summary table
put(fig, 0.5, y, "AUC, all events (cross-validated; within mouse = mean of the five mice)", 7.5, size=7.0, weight="bold")
y += 0.25
cx = [0.5, 2.65, 3.4, 4.15, 4.9, 5.75, 6.5, 7.25]
put(fig, cx[1], y, "IEDs + BTs vs IED+ DSs", 2.9, size=5.6, weight="bold", color="#b2245a")
put(fig, cx[5], y, "IEDs vs IED+ DSs", 2.2, size=5.6, weight="bold", color=RED)
y += 0.17
for c_, h_ in zip(cx, ["model", "pooled\n0.15 s", "pooled\n0.3 s", "within\n0.15 s", "within\n0.3 s", "pooled\n0.3 s",
                       "within\n0.3 s", ""]):
    put(fig, c_, y, h_, 0.75 if c_ > 1 else 1.5, size=5.3, weight="bold")
y += 0.32
for i, (nm, wd, col, _ls) in enumerate(MODELS):
    yy = y + i * 0.18
    hl = nm == cfw
    if hl:
        fig.add_artist(plt.Rectangle((0.45 / 8.5, 1 - (yy + 0.16) / 11), 7.6 / 8.5, 0.18 / 11, transform=fig.transFigure,
                                     fc="#fbe9e9", ec="none"))
    put(fig, cx[0], yy, wd, 2.1, size=5.4, color=col, weight=("bold" if hl else "normal"))
    vals = [m_(A, "0.15", "pooled", nm), m_(A, "0.30", "pooled", nm), m_(A, "0.15", "within", nm),
            m_(A, "0.30", "within", nm), m_(B, "0.30", "pooled", nm), m_(B, "0.30", "within", nm)]
    for j, v in enumerate(vals):
        put(fig, cx[1 + j], yy, "%.2f" % v, 0.6, size=5.4, weight=("bold" if hl else "normal"))
y += len(MODELS) * 0.18 + 0.15
put(fig, 0.5, y, "Pooled: one AUC over all held-out events, no mouse terms. Within: a constant per mouse, the AUC inside each "
    "mouse, averaged. Current + fast: both sinks and their interaction, and the upper blade's 100\u2013220 Hz over the "
    "130\u201330 ms before (What sets up an IED v5, page 4d).", 7.5, size=5.2, color=SOFT)
y += 0.45
ap, aw = A["cuts"]["0.30"]["add_pooled"], A["cuts"]["0.30"]["add_within"]
bp, bw = B["cuts"]["0.30"]["add_pooled"], B["cuts"]["0.30"]["add_within"]
un = A["cuts"]["0.30"]["unfitted"]
un15 = A["cuts"]["0.15"]["unfitted"]
rows = [
    ("1  Does the firing on its own predict an IED or BT?",
     "Barely. The three firing windows give AUC %.2f pooled (P %s) and %.2f within mouse (%d/5 mice above 0.5; "
     "predictors ending 0.3 s before). The best single window, the late one (0.8\u20130.3 s), gives %.2f pooled "
     "(P %s) and %.2f within mouse (%d/5 mice, P %s). The pooled edge is partly which mice the IEDs and BTs come from: "
     "inside each mouse the firing barely separates them." % (
         m_(A, "0.30", "pooled", cw), P(A["cuts"]["0.30"]["pooled"][cw]["p"]), m_(A, "0.30", "within", cw),
         A["cuts"]["0.30"]["within"][cw]["mice_above_half"], un["late_0.30"]["pooled"], P(un["late_0.30"]["p_pooled"]),
         un["late_0.30"]["mean_within"], un["late_0.30"]["mice_above_half"], P(un["late_0.30"]["p_within"]))),
    ("2  Why the figure and the ROC disagree",
     "The figure shows the mean of 325 events, whose SE is small; the ROC asks about one event at a time. Over "
     "0.8\u20130.3 s the IEDs + BTs fire 0.11 log2 more than IED+ DSs, but single events spread with an SD of 0.51 "
     "log2 (effect size d = 0.22; in the middle window d = 0.12). An effect of that size gives an AUC near 0.56: real "
     "and reproducible on average, too small to call single events. The firing of one event is a few hundred spikes "
     "of a few units, so it is a noisy measure of the dentate's state."),
    ("3  Does it add to the best model so far?",
     "Hardly. Adding the firing windows to current + fast: AUC %.3f \u2192 %.3f pooled (likelihood-ratio P %s; the "
     "late window +%.2f per SD, P %s) and %.3f \u2192 %.3f within mouse (P %s). The pooled gain is the mice again." % (
         m_(A, "0.30", "pooled", cf), m_(A, "0.30", "pooled", cfw), P(ap["p"]), ap["coef_sd"]["late_0.30"],
         P(ap["p_each"]["late_0.30"]), m_(A, "0.30", "within", cf), m_(A, "0.30", "within", cfw), P(aw["p"]))),
    ("4  Closer to the event, or the whole curve?",
     "Ending at 0.15 s instead of 0.3 s changes nothing (current + fast + firing windows %.2f against %.2f pooled). "
     "The whole curve in 100 ms steps does worse than the three windows (with current + fast %.2f against %.2f): with "
     "30 noisy time steps the model fits noise." % (
         m_(A, "0.15", "pooled", cfw), m_(A, "0.30", "pooled", cfw),
         m_(A, "0.30", "pooled", "current + fast + firing curve"), m_(A, "0.30", "pooled", cfw))),
    ("5  IEDs alone",
     "With %d IEDs the firing alone gives %.2f pooled and %.2f within mouse, and adds nothing to current + fast "
     "(%.2f \u2192 %.2f pooled, P %s; %.2f \u2192 %.2f within, P %s). Both sinks big, either version: the same." % (
         sum(B["n_pos"].values()), m_(B, "0.30", "pooled", cw), m_(B, "0.30", "within", cw), m_(B, "0.30", "pooled", cf),
         m_(B, "0.30", "pooled", cfw), P(bp["p"]), m_(B, "0.30", "within", cf), m_(B, "0.30", "within", cfw),
         P(bw["p"]))),
]
for head, body in rows:
    h = put(fig, 0.5, y, head, 7.5, size=6.8, weight="bold")
    h2 = put(fig, 0.5, y + h + 0.05, body, 7.5, size=6.1, color="#374151")
    y += h + h2 + 0.2
SUMMARY_Y = y
save_p1 = fig


# ============================================================================================================ per version
def page_main(ver, num):
    R, Rb = J["%s|all" % ver], J["%s|big" % ver]
    tw = VER[ver]
    fig, y = F_.page("%s against IED+ DSs: ROC curves and AUCs, pooled and within mouse" % tw,
                     "PREDICTING IEDs FROM THE DENTATE'S FIRING \u00b7 %s" % tw.upper(), num)
    y += 0.15
    F_.letter(fig, 0.5, y, "a", "Pooled ROC curves (all events; every event one sample). Left: predictors end 0.15 s "
              "before the peak. Right: 0.3 s before.", width=7.4)
    y += 0.25
    hs = [Line2D([], [], color=c, lw=1.6, ls=ls, label=wd) for _n, wd, c, ls in MODELS]
    hs.append(Line2D([], [], color=FAINT, lw=0.8, ls=(0, (2, 2)), label="chance (AUC 0.5)"))
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.95 / 8.5, 1 - y / 11), ncol=3, frameon=False,
               fontsize=5.3, handlelength=2.2, columnspacing=1.2)
    y += 0.5
    for k, ck in enumerate(("0.15", "0.30")):
        x0 = 1.0 + k * 3.6
        ax = F_.axes_in(fig, x0, y + 0.2, 2.2, 2.2)
        ax.plot([0, 1], [0, 1], color=FAINT, lw=0.8, ls=(0, (2, 2)))
        for j, (nm, wd, col, ls) in enumerate(MODELS):
            ax.plot(FPR, C["%s|all|%s|pooled|%s" % (ver, ck, nm)], color=col, lw=1.3, ls=ls)
            v = R["cuts"][ck]["pooled"][nm]
            put(fig, x0 + 2.3, y + 0.25 + j * 0.3, "%.2f (%.2f\u2013%.2f)" % (v["auc"], v["lo"], v["hi"]), 1.0, size=5.3,
                color=col, weight="bold")
            put(fig, x0 + 2.3, y + 0.38 + j * 0.3, "P %s" % P(v["p"]), 1.0, size=4.8, color=SOFT)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_aspect("equal")
        ax.set_xlabel("false-positive rate (DSs called %s)" % tw, fontsize=5.3, color="#4b5563")
        ax.set_ylabel("true-positive rate (%s found)" % tw, fontsize=5.3, color="#4b5563")
        put(fig, x0, y, "predictors %s" % CUTW[ck], 3.0, size=5.8, weight="bold")
        clean(ax)
    y += 2.72
    put(fig, 1.0, y, "Numbers beside each plot: pooled AUC (95% interval, resampling events) and P against chance "
        "(1,000 shuffles of the outcome).", 7.0, size=5.1, color=SOFT)
    y += 0.4
    F_.letter(fig, 0.5, y, "b", "Within mouse: AUC inside each mouse (a constant per mouse; firing as within-mouse z), "
              "predictors ending 0.3 s before. \u201cOther 4 \u2192 this\u201d: trained on four mice, tested on the "
              "fifth. Last column: both sinks big.", width=7.4)
    y += 0.42
    cx = [0.5, 2.6, 3.15, 3.7, 4.25, 4.8, 5.4, 6.05, 6.95]
    hd = ["model", "m13", "m28", "m3", "m5", "m34", "mean", "other 4 \u2192 this", "both big: mean"]
    for c_, h_ in zip(cx, hd):
        put(fig, c_, y, h_, 0.9 if c_ > 1 else 1.5, size=5.3, weight="bold", color=(MCOL.get(h_) or INK))
    y += 0.2
    for i, (nm, wd, col, _ls) in enumerate(MODELS):
        yy = y + i * 0.18
        v, vb = R["cuts"]["0.30"]["within"][nm], Rb["cuts"]["0.30"]["within"][nm]
        put(fig, cx[0], yy, wd, 2.1, size=5.3, color=col)
        for j, l in enumerate(IEDP):
            put(fig, cx[1 + j], yy, "%.2f" % v["within"][l] if l in v["within"] else "\u2014", 0.5, size=5.3)
        put(fig, cx[6], yy, "%.2f" % v["mean"], 0.5, size=5.3, weight="bold")
        put(fig, cx[7], yy, "%.2f" % v["mean_lomo"], 0.5, size=5.3, color=SOFT)
        put(fig, cx[8], yy, "%.2f" % vb["mean"], 0.5, size=5.3)
    y += len(MODELS) * 0.18 + 0.1
    put(fig, 0.5, y, "Events per mouse (%s / DSs): %s. Both sinks big: %d %s, %d DSs." % (
        tw, ", ".join("%s %d / %d" % (l, R["n_pos"][l], R["n_ds"][l]) for l in IEDP), sum(Rb["n_pos"].values()), tw,
        sum(Rb["n_ds"].values())), 7.5, size=5.1, color=SOFT)
    y += 0.32
    F_.letter(fig, 0.5, y, "c", "Each firing window on its own (no model): its AUC, pooled and inside each mouse "
              "(above 0.5 = higher before %s)." % tw, width=7.4)
    y += 0.25
    cx2 = [0.5, 2.1, 2.85, 3.45, 3.95, 4.45, 4.95, 5.45, 6.1, 6.9]
    for c_, h_ in zip(cx2, ["window", "pooled", "P", "m13", "m28", "m3", "m5", "m34", "mean \u00b7 mice", "P"]):
        put(fig, c_, y, h_, 0.9, size=5.3, weight="bold", color=(MCOL.get(h_) or INK))
    y += 0.2
    for ck in ("0.30", "0.15"):
        for i, (c, wd) in enumerate(UNF):
            if c != "late" and ck == "0.15":
                continue
            v = R["cuts"][ck]["unfitted"][ukey(c, ck)]
            lab = wd if c != "late" else "late, 0.8\u2013%s s" % ck.rstrip("0").rstrip(".")
            put(fig, cx2[0], y, lab, 1.6, size=5.3)
            put(fig, cx2[1], y, "%.2f" % v["pooled"], 0.5, size=5.3)
            sig(fig, cx2[2], y, P(v["p_pooled"]), v["p_pooled"], 0.6)
            for j, l in enumerate(IEDP):
                put(fig, cx2[3 + j], y, "%.2f" % v["within"][l] if l in v["within"] else "\u2014", 0.5, size=5.3)
            put(fig, cx2[8], y, "%.2f \u00b7 %d/5" % (v["mean_within"], v["mice_above_half"]), 0.8, size=5.3)
            sig(fig, cx2[9], y, P(v["p_within"]), v["p_within"], 0.6)
            y += 0.17
    y += 0.12
    F_.letter(fig, 0.5, y, "d", "Does the firing add to current + fast? Likelihood-ratio test of adding the three firing "
              "windows (predictors ending 0.3 s before); coefficients per SD.", width=7.4)
    y += 0.25
    for way, wd in (("add_pooled", "pooled (no mouse terms)"), ("add_within", "within mouse (a constant per mouse)")):
        v = R["cuts"]["0.30"][way]
        vb = Rb["cuts"]["0.30"][way]
        sig(fig, 0.5, y, "%s: \u03c7\u00b2 %.1f (df %d), P %s; middle %+.2f (P %s), late %+.2f (P %s), dip %+.2f (P %s). "
            "Both sinks big: P %s." % (wd, v["lr"], v["df"], P(v["p"]), v["coef_sd"]["middle"], P(v["p_each"]["middle"]),
                                       v["coef_sd"]["late_0.30"], P(v["p_each"]["late_0.30"]), v["coef_sd"]["dip"],
                                       P(v["p_each"]["dip"]), P(vb["p"])), v["p"], 7.4, 5.5)
        y += 0.2
    return fig, y


def page_mice(ver, num):
    R = J["%s|all" % ver]
    tw = VER[ver]
    fig, y = F_.page("%s: ROC curves inside each mouse (within-mouse models)" % tw,
                     "PREDICTING IEDs FROM THE DENTATE'S FIRING \u00b7 %s" % tw.upper(), num)
    y += 0.2
    hs = [Line2D([], [], color=c, lw=1.6, ls=ls, label=wd) for _n, wd, c, ls in MODELS]
    hs.append(Line2D([], [], color=FAINT, lw=0.8, ls=(0, (2, 2)), label="chance (AUC 0.5)"))
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.95 / 8.5, 1 - y / 11), ncol=3, frameon=False,
               fontsize=5.3, handlelength=2.2, columnspacing=1.2)
    y += 0.5
    for r_, ck in enumerate(("0.15", "0.30")):
        F_.letter(fig, 0.5, y, "ab"[r_], "Predictors %s. Numbers: each model's AUC in that mouse, in the legend's order."
                  % CUTW[ck], width=7.4)
        y += 0.3
        for k, l in enumerate(IEDP):
            ax = F_.axes_in(fig, 0.95 + k * 1.45, y + 0.3, 1.15, 1.15)
            ax.plot([0, 1], [0, 1], color=FAINT, lw=0.6, ls=(0, (2, 2)))
            for j, (nm, wd, col, ls) in enumerate(MODELS):
                kk = "%s|all|%s|within|%s|%s" % (ver, ck, nm, l)
                if kk in C.files:
                    ax.plot(FPR, C[kk], color=col, lw=1.0, ls=ls)
                a = R["cuts"][ck]["within"][nm]["within"].get(l, np.nan)
                ax.text(0.97, 0.04 + (4 - j) * 0.095, "%.2f" % a, fontsize=4.7, color=col, ha="right", va="bottom",
                        transform=ax.transAxes, weight="bold")
            ax.set_xlim(0, 1)
            ax.set_ylim(0, 1)
            ax.set_aspect("equal")
            ax.set_xticks([0, 0.5, 1])
            ax.set_yticks([0, 0.5, 1])
            ax.set_title("%s\n%d %s, %d DSs" % (l, R["n_pos"][l], tw, R["n_ds"][l]), fontsize=5.3, color=MCOL[l],
                         weight="bold", pad=3, linespacing=1.35)
            ax.set_xlabel("false-positive rate", fontsize=4.8, color="#4b5563")
            if k == 0:
                ax.set_ylabel("true-positive rate", fontsize=5.0, color="#4b5563")
            clean(ax, 4.6)
        y += 1.95
    return fig, y


save(pdf, save_p1, "roc_p1")
for ver, n0 in (("v2", 2), ("v1", 4)):
    f, _ = page_main(ver, n0)
    save(pdf, f, "roc_p%d" % n0)
    f, _ = page_mice(ver, n0 + 1)
    save(pdf, f, "roc_p%d" % (n0 + 1))
pdf.close()
print("written")
