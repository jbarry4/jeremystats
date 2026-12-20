"""WHAT SETS UP AN IED (12-18), step 4: the two reports.

  python ki4_reports.py -> Menus, etc/IED_State_121826/{IED_State_Final_Answer.pdf, IED_State_Supplement.pdf, png/}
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
E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
P = pd.read_csv(os.path.join(DATA, "ki_pairs_final.csv"))
U = pd.read_csv(os.path.join(DATA, "ki_univariate.csv"))
AUC = pd.read_csv(os.path.join(DATA, "ki_auc.csv"))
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
PM = R["per_mouse"]
PT = R["pair_tests"]
G3 = np.array(R["grid_p_dis"])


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


g_ied = [GAIN[l] for l in IEDP]
g_wt = [GAIN[l] for l in CTL]
low = R["low_input"]
pct_low = 100.0 * low["n_dis_low"] / low["n_dis"]
F_.FOOTER = ("What sets up an IED \u00b7 7 WT and 5 IED+ recordings, %d events, %d discharges \u00b7 spike level \u00b7 "
             "exploratory, P values uncorrected \u00b7 2026-12-18" % (N["events"], N["bt"] + N["ied"]))

# =================================================================================================== FINAL ANSWER
pdf = PdfPages(os.path.join(OUT, "IED_State_Final_Answer.pdf"))
fig, y = F_.page("The same entorhinal current becomes an IED when three things meet: a circuit that amplifies, a "
                 "dentate that is already active, and enough current", "THE FINAL ANSWER \u00b7 WHAT SETS UP AN IED", 1)
y += 0.1
put(fig, 0.5, y, "The question. In the IED+ mice the same pair of entorhinal (DS2) sinks sometimes gives a dentate "
    "spike and sometimes a borderline transient or an IED, even when the current is small; in WT it never gives an "
    "IED. What is different at the moments it does? We looked at every event (%d) and at what the dentate was doing "
    "before each one, after Klorig et al.'s pre-stimulus battery." % N["events"], 7.5, size=6.4, color="#374151")
y += 0.62
tw = 2.42
tile(fig, 0.5, y, tw, 1.3, "1", "A circuit that amplifies",
     "At the same sink, every IED+ mouse's dentate spikes carry %s\u2013%s the fast power of the median WT mouse; "
     "no WT mouse passes %s. All 5 IED+, none of 7 WT." % (gx(min(g_ied)), gx(max(g_ied)), gx(max(g_wt))), DS_C)
tile(fig, 0.5 + tw + 0.12, y, tw, 1.3, "2", "A dentate already active",
     "Before a discharge, against a dentate spike of the same current in the same mouse: more interneuron firing, "
     "bursting and firing over the 2 s before, more upper-blade 100\u2013220 Hz in the last 100 ms. Together: all 5 "
     "IED+ mice (P %s); each alone in 4\u20135 of 5." % F_.pnum(PT["state"]["p"]), DIS_C)
tile(fig, 0.5 + 2 * (tw + 0.12), y, tw, 1.3, "3", "Enough current",
     "A bigger sink raises the odds, but %.0f%% of discharges (%d of %d) come on a sink smaller than the mouse's "
     "typical dentate spike. Current sets the odds; it is not the cause. What tips the small ones: page 5." % (
         pct_low, low["n_dis_low"], low["n_dis"]),
     BT_C)
y += 1.6
F_.letter(fig, 0.5, y, "a", "Current and state set the odds together \u2014 but only where the circuit amplifies.",
          width=7.4)
y += 0.2
for k, (lab_, Gm, col) in enumerate((("IED+ mice (5): share of events that are a BT or an IED", G3, DIS_C),
                                       ("WT mice (7): the same, with the same split", np.zeros((3, 3)), WT_C))):
    ax = F_.axes_in(fig, 0.95 + k * 3.7, y + 0.18, 2.6, 2.4)
    im = ax.imshow(Gm, cmap=CM_OUT, vmin=0, vmax=0.4, origin="lower", aspect="auto")
    for a in range(3):
        for b in range(3):
            ax.text(b, a, "%.0f%%" % (100 * Gm[a, b]), ha="center", va="center", fontsize=9, weight="bold",
                    color=("white" if Gm[a, b] < 0.25 else INK))
    ax.set_xticks([0, 1, 2])
    ax.set_xticklabels(["quiet", "middle", "active"], fontsize=6)
    ax.set_yticks([0, 1, 2])
    ax.set_yticklabels(["small", "middle", "large"], fontsize=6)
    ax.set_xlabel("dentate state before the event (thirds, within mouse)", fontsize=6, color="#4b5563")
    ax.set_ylabel("entorhinal current (thirds)", fontsize=6, color="#4b5563")
    for s_ in ax.spines.values():
        s_.set_visible(False)
    ax.tick_params(length=0)
    fig.text((0.95 + k * 3.7) / 8.5, 1 - (y + 0.1) / 11, lab_, fontsize=6.6, weight="bold", color=col)
y += 3.05
put(fig, 0.5, y, "Read the left grid bottom-left to top-right: a small current arriving on a quiet dentate becomes a "
    "discharge %.0f%% of the time; a large current on an active dentate, %.0f%%. Each step in either direction raises "
    "the odds, and an active state triples them even at small currents (%.0f%% \u2192 %.0f%%). In WT the same "
    "currents and the same range of states never make one (right grid), and their dentate spikes' fast power does "
    "not rise with the state at all. The state shifts the odds; the amplifying circuit is what lets it matter." % (
        100 * G3[0, 0], 100 * G3[2, 2], 100 * G3[0, 0], 100 * G3[0, 2]), 7.5, size=6.4)
y += 0.92
put(fig, 0.5, y, "What it means", 7.5, size=7.4, weight="bold")
put(fig, 0.5, y + 0.2, "No single hidden switch decides it. The KO circuit is the permissive ground (it amplifies every "
    "entorhinal volley); within it, a discharge comes when the volley lands on a dentate that is already firing and "
    "bursting \u2014 more synchronous population activity, the substrate for a population burst \u2014 and the bigger "
    "the volley, the likelier. This fits the KO granule cells' known burst firing and lost fast "
    "afterhyperpolarization (Abdulkareem et al., 2026): the moments of high activity are when bursting cells are "
    "closest to recruiting each other.", 7.5, size=6.2, color="#374151")
_l3 = json.load(open(os.path.join(DATA, "ki_low3.json")))
_rp = json.load(open(os.path.join(DATA, "ki_ramp.json")))["windows"]["up_-130_-30"]
put(fig, 0.5, y + 1.05, "The small currents", 7.5, size=7.4, weight="bold")
put(fig, 0.5, y + 1.25, "The discharges that ride a small current (%d) are not a different kind of event: the same two "
    "entorhinal sinks, of the same size as their matched dentate spikes, with no consistent extra current elsewhere "
    "and no other starting depth. What sets them apart is the moment they arrive. From about 130 ms before, the upper "
    "blade is already firing fast (100–220 Hz higher in all 5 mice, P %s), on a dentate that has been more active "
    "for seconds (the state index, higher in all 5). At small currents the state matters most: from the quietest to "
    "the most active third the share of discharges rises ×%.1f, against ×%.1f at large currents (page 5)." % (
        _l3["n_pairs"], F_.pnum(_rp["p"]), json.load(open(os.path.join(DATA, "ki_low2.json")))["low_ratio_active_quiet"],
        json.load(open(os.path.join(DATA, "ki_low2.json")))["high_ratio_active_quiet"]), 7.5, size=6.2,
    color="#374151")
save(pdf, fig, "final_p1")

# ---- page 2: the circuit
fig, y = F_.page("1 \u00b7 The circuit: every IED+ mouse turns the same sink into %s\u2013%s the fast power of WT; no "
                 "WT mouse comes close" % (gx(min(g_ied)), gx(max(g_ied))), "THE FINAL ANSWER \u00b7 THE CIRCUIT", 2)
y += 0.35
F_.letter(fig, 0.5, y, "a", "Each mouse's dentate spikes: fast power against the upper sink (its own least-squares "
          "line; the dashed line is the WT median sink).", width=4.2)
F_.letter(fig, 5.1, y, "b", "Each mouse's line read at the WT median sink.", width=2.9)
y += 0.15
ax = F_.axes_in(fig, 0.95, y, 3.6, 2.9)
for lab in CTL + IEDP:
    q = E[(E.lab == lab) & (E.dis == 0)]
    b = np.polyfit(q.up_in, q.up_hf, 1)                      # the same fit the gain is read from
    gx_ = np.exp(np.linspace(np.log(max(np.percentile(q.up_in, 5), 0.6)), np.log(np.percentile(q.up_in, 95)), 40))
    ax.plot(gx_, np.polyval(b, gx_), color=COLM[lab], lw=(2.0 if lab in IEDP else 1.4), alpha=0.95)
    ax.text(gx_[-1] * 1.03, np.polyval(b, gx_[-1]), lab, fontsize=5.0, color=COLM[lab], va="center")
ax.axvline(float(E[E.grp == "ctl"].up_in.median()), color=INK, lw=0.6, ls=(0, (3, 2)))
ax.set_xscale("log")
ax.set_xticks([2, 5, 10, 20])
ax.set_xticklabels(["2", "5", "10", "20"])
ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
ax.set_xlabel("upper DS2 sink (\u00d7 the recording's own noise)", fontsize=6, color="#4b5563")
ax.set_ylabel("fast power 250\u2013475 Hz (log10 vs baseline)", fontsize=6, color="#4b5563")
clean(ax)
ax = F_.axes_in(fig, 5.45, y, 2.4, 2.9)
for gi, (labs_, nm) in enumerate(((CTL, "WT (7)"), (IEDP, "IED+ (5)"))):
    xs = gi + np.linspace(-0.15, 0.15, len(labs_))
    for x_, l in zip(xs, labs_):
        ax.scatter(x_, 10 ** GAIN[l], s=44, color=COLM[l], edgecolor="white", lw=0.6, zorder=3)
        if gi == 1:
            ax.text(x_ + 0.08, 10 ** GAIN[l], l, fontsize=5, color=COLM[l], va="center")
ax.axhspan(10 ** max(g_wt), 10 ** min(g_ied), color="#f3e8ee", lw=0, zorder=0)
ax.text(0.5, np.sqrt(10 ** max(g_wt) * 10 ** min(g_ied)), "gap", ha="center", va="center", fontsize=6, color=DIS_C)
ax.set_yscale("log", base=2)
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda t_, _p: "\u00d7%g" % t_))
ax.set_xticks([0, 1])
ax.set_xticklabels(["WT (7)", "IED+ (5)"], fontsize=6)
ax.set_xlim(-0.5, 1.6)
ax.set_ylabel("fast power at the same sink, \u00d7 the median WT mouse", fontsize=6, color="#4b5563")
clean(ax)
y += 3.35
put(fig, 0.5, y, "At the WT median sink (dashed), where most dentate spikes of both groups fall, every IED+ line "
    "sits above every WT line; slopes vary from mouse to mouse but do not differ by group (input-output battery, "
    "P 0.20\u20130.88 by blade and output), so the IED+ lines are lifted rather than steepened (m3's line is steep and "
    "dips among the WT lines at its smallest currents). Read at that sink, the five IED+ mice give %s, %s, "
    "%s, %s and %s; the seven WT mice %s to %s. Exact Mann-Whitney, 7 against 5: P 0.0025, the smallest it can "
    "reach (complete separation). This is the permissive ground: it is there for every dentate spike in an IED+ mouse, "
    "discharge or not, and absent in every WT mouse." % tuple([gx(GAIN[l]) for l in IEDP] + [gx(min(g_wt)), gx(max(g_wt))]),
    7.5, size=6.3)
save(pdf, fig, "final_p2")

# ---- page 3: the moment
TR = {lab: np.load(os.path.join(TRD, "%s_traces.npz" % lab)) for lab in CTL + IEDP}
pos = E.groupby("lab").cumcount().to_numpy()
W = E[E.grp == "ctl"]
cases = E.loc[P.case]
r_, c_ = linear_sum_assignment(((cases[["up_in", "lo_in"]].to_numpy()[:, None] -
                                 W[["up_in", "lo_in"]].to_numpy()[None]) ** 2).sum(-1))
wt_partner = W.index[c_]
fig, y = F_.page("2 \u00b7 The moment: before a discharge the dentate is already firing, bursting and fast \u2014 in "
                 "all five IED+ mice, against a dentate spike of the same current", "THE FINAL ANSWER \u00b7 THE MOMENT", 3)
y += 0.35
F_.letter(fig, 0.5, y, "a", "Each discharge against the dentate spike of its own mouse with the closest pair of sinks: "
          "each measure's difference, every mouse.", width=7.4)
y += 0.15
keys = ["S1", "S2", "S3", "S4", "state"]
words = [SW["S1"], SW["S2"], SW["S3"], SW["S4"], "the state index (the four together)"]
for k, (key, wd) in enumerate(zip(keys, words)):
    ax = F_.axes_in(fig, 0.95 + k * 1.42, y + 0.32, 1.12, 1.9)
    for lab in IEDP:
        d = PM[lab][key]["pair_mean_diff"]
        ax.scatter(0, d, s=34, color=MCOL[lab], edgecolor="white", lw=0.5, zorder=3)
    ax.axhline(0, color=FAINT, lw=0.6, ls=(0, (2, 2)))
    mu = np.mean([PM[l][key]["pair_mean_diff"] for l in IEDP])
    ax.plot([-0.25, 0.25], [mu, mu], color=INK, lw=1.6)
    ax.set_xlim(-0.6, 0.6)
    ax.set_xticks([])
    lo_ = min(-0.2, min(PM[l][key]["pair_mean_diff"] for l in IEDP) - 0.1)
    ax.set_ylim(lo_, max(0.9, max(PM[l][key]["pair_mean_diff"] for l in IEDP) + 0.15))
    clean(ax, 5.0)
    if k == 0:
        ax.set_ylabel("discharge minus its DS2 (within-mouse z)", fontsize=5.6, color="#4b5563")
    put(fig, 0.95 + k * 1.42 - 0.05, y - 0.02, wd, 1.3, size=5.8, weight="bold",
        color=(DIS_C if key == "state" else INK))
    pt = PT[key]
    fig.text((0.95 + k * 1.42 + 0.56) / 8.5, 1 - (y + 2.36) / 11, "%d/5 up \u00b7 P %s" % (pt["mice_up"], F_.pnum(pt["p"])),
             ha="center", fontsize=5.6, color=(DIS_C if pt["p"] < 0.05 else SOFT), weight="bold")
hs = [Line2D([], [], ls="", marker="o", ms=4.5, mfc=MCOL[l], mec="white", label=l) for l in IEDP]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.95 / 8.5, 1 - (y + 2.5) / 11), ncol=5, frameon=False,
           fontsize=5.6, handletextpad=0.2, columnspacing=0.8)
y += 3.0
F_.letter(fig, 0.5, y, "b", "The dentate's units over the 3 s before: discharges, their DS2 partners (same mouse, same "
          "current) and their WT partners (same current).", width=7.4)
y += 0.15
t = TR["m13"]["t"]
ax = F_.axes_in(fig, 0.95, y, 4.3, 2.3)
curves = {"discharge": [], "IED+ DS2, same current": [], "WT DS2, same current": []}
for lab in IEDP:
    pp = P[P.lab == lab]
    tr = TR[lab]["cells_dg"].astype(float)
    curves["discharge"].append(np.nanmean(np.log2(tr[pos[pp.case]] + 0.25), axis=0))
    curves["IED+ DS2, same current"].append(np.nanmean(np.log2(tr[pos[pp.ds2]] + 0.25), axis=0))
wtc = []
for idx in wt_partner:
    lab = E.lab[idx]
    wtc.append(np.log2(TR[lab]["cells_dg"][pos[idx]].astype(float) + 0.25))
cols3 = {"discharge": DIS_C, "IED+ DS2, same current": DS_C, "WT DS2, same current": WT_C}
k25 = np.ones(8) / 8
for nm in curves:
    if nm.startswith("WT"):
        m = np.nanmean(wtc, axis=0)
        se = np.nanstd(wtc, axis=0) / np.sqrt(len(wtc))
    else:
        A = np.array(curves[nm])
        m, se = A.mean(axis=0), A.std(axis=0, ddof=1) / np.sqrt(len(A))
    ms = np.convolve(m, k25, mode="same")
    ax.fill_between(t, ms - se, ms + se, color=cols3[nm], alpha=0.15, lw=0)
    ax.plot(t, ms, color=cols3[nm], lw=1.8, label=nm)
ax.set_xlim(-3, -0.05)
ax.set_ylim(-0.5, 1.1)
ax.axhline(0, color=FAINT, lw=0.5, ls=(0, (2, 2)))
ax.set_xlabel("s before the event's peak", fontsize=6, color="#4b5563")
ax.set_ylabel("dentate units, log2 rate vs the session", fontsize=6, color="#4b5563")
ax.legend(fontsize=5.6, frameon=False, loc="upper left")
clean(ax)
put(fig, 5.55, y + 0.05, "Over the last second the dentate fires more before a discharge than before a dentate spike "
    "of the same current, in its own mouse or in WT; further out the three are close. (Each line: 25 ms bins, "
    "mice averaged; the rise in the last 0.2 s is the event's own onset.) The 2 s measures in a pick this up, "
    "together with the bursts and the fast activity.\n\nThe four measures and the index are each against the recording's own baseline, so they mean "
    "the same in every mouse. The index is their plain average, fixed before it was tested: nothing in it is fitted "
    "to the outcome. Matched pairs: %d; within-mouse sign-flip permutation, each mouse weighted the same." % N["pairs"],
    2.35, size=5.9, color="#374151")
y += 2.75
put(fig, 0.5, y, "WT m2 is the exception that proves the rule: its dentate spikes arrive on a dentate as active and "
    "bursty as an IED+ mouse's (page 6), yet it never makes an IED \u2014 because its circuit does not amplify (page 2).",
    7.5, size=6.2, color=DIS_C, weight="bold")
save(pdf, fig, "final_p3")

# ---- page 4: the current
fig, y = F_.page("3 \u00b7 The current sets the odds, not the outcome: %.0f%% of discharges ride a sink smaller than "
                 "the mouse's typical dentate spike" % pct_low, "THE FINAL ANSWER \u00b7 THE CURRENT", 4)
y += 0.35
F_.letter(fig, 0.5, y, "a", "Every IED+ event's two sinks (each against its mouse's median dentate spike).", width=3.6)
F_.letter(fig, 4.4, y, "b", "Share of events that are a discharge, by sink size, mouse by mouse.", width=3.6)
y += 0.15
I = E[E.grp == "ied"].copy()
med_ds = I[I.dis == 0].groupby("lab")[["up_in", "lo_in"]].median()
I["up_r"] = I.up_in / I.lab.map(med_ds.up_in)
I["lo_r"] = I.lo_in / I.lab.map(med_ds.lo_in)
ax = F_.axes_in(fig, 0.95, y, 3.2, 3.0)
d0 = I[I.dis == 0]
ax.scatter(d0.up_r.clip(0.1, 8), d0.lo_r.clip(0.1, 8), s=2.5, color="#c9d6e6", lw=0, rasterized=True, label="DS2")
for k, c in (("BT", BT_C), ("IED", IED_C)):
    d1 = I[I.kind == k]
    ax.scatter(d1.up_r.clip(0.1, 8), d1.lo_r.clip(0.1, 8), s=9, color=c, edgecolor="white", lw=0.3, label=k, zorder=3)
ax.axvline(1, color=INK, lw=0.6, ls=(0, (3, 2)))
ax.axhline(1, color=INK, lw=0.6, ls=(0, (3, 2)))
ax.fill_between([0.1, 1], 0.1, 1, color="#f3e8ee", alpha=0.6, lw=0, zorder=0)
ax.text(0.13, 0.13, "both sinks below the typical dentate spike", fontsize=5.2, color=DIS_C)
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
ax.legend(fontsize=5.6, frameon=False, loc="upper left", markerscale=1.5)
clean(ax)
ax = F_.axes_in(fig, 4.75, y, 3.0, 3.0)
I["in_r"] = (I.up_r * I.lo_r) ** 0.5
for lab in IEDP:
    q = I[I.lab == lab]
    bins = pd.qcut(q.in_r.rank(method="first"), 5, labels=False)
    xs = [q.in_r[bins == b].median() for b in range(5)]
    ys = [q.dis[bins == b].mean() for b in range(5)]
    ax.plot(xs, np.array(ys) * 100, "-o", color=MCOL[lab], lw=1.5, ms=3.5, mec="white", mew=0.4, label=lab)
ax.set_xscale("log")
ax.xaxis.set_major_locator(matplotlib.ticker.FixedLocator([0.25, 0.5, 1, 2, 4]))
ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda t_, _p: "\u00d7%g" % t_))
ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
ax.axvline(1, color=INK, lw=0.6, ls=(0, (3, 2)))
ax.set_xlabel("both sinks together, \u00d7 the mouse's median DS2 (fifths)", fontsize=6, color="#4b5563")
ax.set_ylabel("% of events that are a BT or an IED", fontsize=6, color="#4b5563")
ax.legend(fontsize=5.6, frameon=False, loc="upper left")
clean(ax)
y += 3.45
put(fig, 0.5, y, "The odds climb with the current in every IED+ mouse, but never to certainty and never from zero: "
    "%d of the %d discharges (%s) arrive with a combined sink below the mouse's own median dentate spike. Within a "
    "mouse, the current alone tells a discharge from a dentate spike with AUC %s (m3: %.2f, no better than chance). "
    "Bigger current is part of the story; it is not what decides it." % (
        low["n_dis_low"], low["n_dis"], ", ".join("%s %d/%d" % (l, v[0], v[1]) for l, v in low["per_mouse"].items()),
        " ".join("%.2f" % R["auc"]["input"]["within"][l] for l in IEDP), R["auc"]["input"]["within"]["m3"]),
    7.5, size=6.3)
save(pdf, fig, "final_p4")

# ---- page 5: the small-current discharges (ki5_lowcurrent, ki5b, ki5c, ki5d, ki5e)
L2 = json.load(open(os.path.join(DATA, "ki_low2.json")))
L3 = json.load(open(os.path.join(DATA, "ki_low3.json")))
RP = json.load(open(os.path.join(DATA, "ki_ramp.json")))
_lm = np.load(os.path.join(TRD, "low_maps.npz"))
_rs = np.load(os.path.join(TRD, "ramp_summary.npz"))
nl = L3["n_pairs"]
w_s3 = RP["windows"]["up_-130_-30"]
fig, y = F_.page("4 · The small-current discharges: the same entorhinal sinks, in the same place — they land "
                 "on an upper blade already firing fast", "THE FINAL ANSWER · THE SMALL CURRENTS", 5)
y += 0.3
put(fig, 0.5, y, "A quarter of the discharges (%d of %d: %d BTs, %d IEDs) come on two sinks smaller than the mouse's "
    "typical dentate spike. Each was paired with a dentate spike of the same mouse with the closest two sinks (also "
    "below the median), so the current is held fixed. Are they a different kind of event, made by current from "
    "somewhere else? Or the same entorhinal volley arriving at a different moment?" % (
        nl, low["n_dis"], L3["n_by_kind"].get("BT", 0), L3["n_by_kind"].get("IED", 0)), 7.5, size=6.3,
    color="#374151")
y += 0.62
F_.letter(fig, 0.5, y, "a", "The same current, in the same place: CSD, the median of the five mice.", width=3.7)
F_.letter(fig, 4.4, y, "b", "The upper blade wakes up ~130 ms before (100–220 Hz).", width=3.7)
y += 0.2
ugl, tl = _lm["ug"], _lm["t"]
tm = (tl >= -60) & (tl <= 20)
um = (ugl >= -0.4) & (ugl <= 1.4)
MED = {k_: np.nanmedian(_lm[k_ + "_mice"], axis=0) for k_ in ("csd_dis", "csd_ds2")}   # m5's source would swamp a mean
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
cax.set_ylabel("current, sink +", fontsize=5.0, color="#4b5563", labelpad=1)
ax = F_.axes_in(fig, 4.85, y + 0.15, 2.95, 2.0)
tr = _rs["t"] * 1000
tmr = (tr >= -600) & (tr <= 45)
for key_, col, wd in (("up_wt_mice", WT_C, "WT: small-current dentate spikes"),
                      ("up_ds2_mice", DS_C, "IED+: their matched dentate spikes"),
                      ("up_dis_mice", DIS_C, "IED+: small-current discharges")):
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
ax.set_ylabel("upper blade 100–220 Hz, log10, vs the\nmouse's own 1.0–0.6 s before; mice averaged", fontsize=5.4,
              color="#4b5563")
ax.legend(fontsize=5.0, frameon=False, loc="upper left", bbox_to_anchor=(0.0, 0.83))
clean(ax, 5.2)
y += 2.65
rpm = dict(zip(IEDP, L3["profile_r_per_mouse"]))
put(fig, 0.5, y, "The sinks sit where their partners' sit (profile at the peak, mice averaged: r = %.2f; m13, m28, m34 "
    "%.2f–%.2f). m3 (%.2f) and m5 (%.2f) differ more: m5's discharges add a strong source just above the lower "
    "sink as they peak, which is why the median is shown. The current off the two sinks is not larger (c)." % (
        L3["profile_r_dis_ds2"], min(rpm["m13"], rpm["m28"], rpm["m34"]), max(rpm["m13"], rpm["m28"], rpm["m34"]),
        rpm["m3"], rpm["m5"]), 3.6, size=5.8, color="#374151")
put(fig, 4.4, y, "Nothing differs 1 s to 130 ms before. From about 130 ms to 30 ms before (pink), the upper blade's "
    "100–220 Hz runs higher before the discharge in every mouse; the grey band is the event's own rise. The lower "
    "blade: %d/5 mice, P %s." % (RP["windows"]["lo_-130_-30"]["mice_up"], F_.pnum(RP["windows"]["lo_-130_-30"]["p"])),
    3.6, size=5.8, color="#374151")
y += 0.78
F_.letter(fig, 0.5, y, "c", "Discharge minus its matched dentate spike, every IED+ mouse (one dot each).", width=3.9)
F_.letter(fig, 4.75, y, "d", "Share that are a discharge, by the dentate state (thirds, within mouse).", width=3.3)
y += 0.22
ROWS = [("S3", "upper-blade 100–220 Hz, last 100 ms"), ("state", "state index (the four, unfitted)"),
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
    put(fig, 4.15, y + (i + 0.5) * rh - 0.06, "%d/5 · P %s" % (tt_["mice_up"], F_.pnum(tt_["p"])), 0.6, size=5.2,
        color=(DIS_C if i < 5 and tt_["mice_up"] == 5 else "#6b7280"))
put(fig, 0.5, y + 5.5 * rh - 0.06, "not different", 2.0, size=5.4, color=SOFT, weight="bold")
ax.set_yticks([])
ax.set_xticks([-3, -2, -1, 0, 1, 2, 3])
ax.set_xlabel("difference, × the measure's spread in the mouse", fontsize=5.4, color="#4b5563")
clean(ax, 5.0, left=False)
for k, lab in enumerate(IEDP):
    put(fig, 0.5 + k * 0.38, y + rh * len(ROWS) + 0.12, "● " + lab, 0.4, size=5.2, color=MCOL[lab], weight="bold")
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
put(fig, 0.5, y, "Small currents: ×%.1f from the quietest to the most active third (%.0f%% → %.0f%%), rising "
    "in %d/5 mice; large currents: ×%.1f. Inside the small-current events alone, the unfitted state index tells a "
    "discharge from a dentate spike in every mouse (AUC %.2f on average, %d/5 above chance; within-mouse permutation "
    "P %s). The state does relatively more of the work when the current is small." % (
        L2["low_ratio_active_quiet"], 100 * L2["low_p_by_state_mean"][0], 100 * L2["low_p_by_state_mean"][2],
        L2["low_mice_rising"], L2["high_ratio_active_quiet"], L2["low_auc_mean"], L2["low_auc_above"],
        F_.pnum(L2["low_auc_perm_p"])), 7.5, size=5.9, color="#374151")
y += 0.5
put(fig, 0.5, y, "The answer for the small currents. They are ordinary entorhinal volleys: the same two sinks, the same "
    "size as their partners, no consistent extra current off the two sinks, no other starting depth, no shorter "
    "interval since the last event. What they have is timing — they arrive while the upper blade is already "
    "firing fast (100–220 Hz, from ~130 ms before; every mouse) on a dentate that has been more active for "
    "seconds (the state index, every mouse). In an amplifying circuit that is enough for a small volley to tip "
    "over; in WT the same moments pass without one.", 7.5, size=6.2, color=DIS_C, weight="bold")
save(pdf, fig, "final_p5")

# ---- page 6: the flower, spike level
fig, y = F_.page("Together, event by event: a discharge needs the whole flower; WT never grows the circuit petal, "
                 "even when its dentate is active", "THE FINAL ANSWER \u00b7 THE FLOWER", 6)
y += 0.3
put(fig, 0.5, y, "Six petals, each against the WT dentate spikes (0 = the WT median; one unit = the WT spread): the "
    "current, the circuit's gain, and the four measures of the moment. For each IED+ mouse its discharges (filled) "
    "over its dentate spikes (outline); for each WT mouse its dentate spikes.", 7.5, size=6.1, color="#374151")
y += 0.5
PETS = ["gain", "input", "S1", "S2", "S3", "S4"]
PW = {"gain": "circuit", "input": "current", "S1": "interneurons", "S2": "bursts", "S3": "fast, 100 ms", "S4": "firing"}
PC = {"gain": DS_C, "input": BT_C, "S1": "#2a9d8f", "S2": "#c47a2c", "S3": "#d62728", "S4": "#7a4fa3"}


def flower(ax, vals, fill, edge, alpha=0.85, lw=0.0):
    r0 = 1.0
    for i, p in enumerate(PETS):
        v = max(-0.9, min(4.5, vals[p]))
        ang = 90 - i * 60
        ax.add_patch(Wedge((0, 0), r0 + 0.5 * v, ang - 22, ang + 22, width=None, fc=(PC[p] if fill else "none"),
                           ec=(edge or PC[p]), lw=lw, alpha=alpha))


for k, lab in enumerate(IEDP + CTL):
    rr, cc = divmod(k, 6)
    ax = F_.axes_in(fig, 0.6 + cc * 1.25, y + rr * 1.55, 1.15, 1.15)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_xlim(-3.3, 3.3)
    ax.set_ylim(-3.3, 3.3)
    ax.add_patch(plt.Circle((0, 0), 1.0, fc="none", ec=FAINT, lw=0.5, ls=(0, (2, 2))))
    fl = R["flower"][lab]
    if "discharge" in fl:
        flower(ax, fl["discharge"], True, None, alpha=0.9)
        flower(ax, fl["DS2"], False, INK, alpha=1.0, lw=0.7)
    else:
        flower(ax, fl["DS2"], True, None, alpha=0.55)
    ax.set_title(lab, fontsize=7, weight="bold", color=(MCOL.get(lab) or "#6b6b6b"), pad=1)
axl = F_.axes_in(fig, 0.6 + 5 * 1.25 - 0.1, y + 3.55, 1.35, 1.35)
axl.set_aspect("equal")
axl.axis("off")
axl.set_xlim(-3.3, 3.3)
axl.set_ylim(-3.3, 3.3)
flower(axl, {p: 2.5 for p in PETS}, True, None, alpha=0.35)
for i, p in enumerate(PETS):
    ang = np.radians(90 - i * 60)
    axl.text(2.75 * np.cos(ang), 2.75 * np.sin(ang), PW[p], fontsize=5.0, ha="center", va="center", color=PC[p],
             weight="bold")
y += 3.35
F_.letter(fig, 0.5, y, "b", "The state matters only where the circuit amplifies.", width=7.4)
y += 0.15
ax = F_.axes_in(fig, 0.95, y, 3.1, 2.3)
ob = R["output_by_state"]
xs = [0, 1, 2]
ax.plot(xs, [100 * ob["IED+"][str(t_)]["p_dis"] for t_ in xs], "-o", color=DIS_C, lw=2, ms=5, mec="white",
        label="IED+: % of events that are a discharge")
ax.plot(xs, [100 * ob["WT"][str(t_)]["p_dis"] for t_ in xs], "-o", color=WT_C, lw=2, ms=5, mec="white",
        label="WT: the same")
ax.set_xticks(xs)
ax.set_xticklabels(["quiet", "middle", "active"], fontsize=6)
ax.set_xlabel("dentate state before the event (thirds, within mouse)", fontsize=6, color="#4b5563")
ax.set_ylabel("% discharges", fontsize=6, color="#4b5563")
ax.set_ylim(-1, 30)
ax.legend(fontsize=5.6, frameon=False, loc="upper left")
clean(ax)
put(fig, 4.4, y + 0.05, "In the IED+ mice the share of discharges climbs from %.0f%% to %.0f%% from the quietest to "
    "the most active third of moments. In WT it is 0%% in every third, and WT dentate spikes' fast power does not "
    "rise with the state either (median %.2f, %.2f, %.2f log10 across the thirds).\n\nm2 shows why the circuit petal "
    "is the necessary one: its dentate spikes come with interneuron, burst and firing petals as large as an IED+ "
    "mouse's, and a circuit petal inside the WT range. No IED." % (
        100 * ob["IED+"]["0"]["p_dis"], 100 * ob["IED+"]["2"]["p_dis"], ob["WT"]["0"]["hf_median_of_mice"],
        ob["WT"]["1"]["hf_median_of_mice"], ob["WT"]["2"]["hf_median_of_mice"]), 2.15, size=6.0, color="#374151")
save(pdf, fig, "final_p6")

# ---- page 7: how well it predicts, and what next
fig, y = F_.page("How far it goes: current and state each carry their own share, in every IED+ mouse and in mice the "
                 "model never saw", "THE FINAL ANSWER \u00b7 PREDICTION AND NEXT STEPS", 7)
y += 0.35
F_.letter(fig, 0.5, y, "a", "Discharge against dentate spike, inside each IED+ mouse: area under the ROC curve.",
          width=7.4)
y += 0.15
ax = F_.axes_in(fig, 0.95, y, 6.6, 2.4)
sets = [("input", "current alone", BT_C), ("state index (unfitted)", "state index alone (nothing fitted)", DIS_C),
        ("state (fitted)", "state, four measures fitted", "#e08aa8"), ("input + state", "current + state", INK)]
for j, (key, wd, col) in enumerate(sets):
    for k, lab in enumerate(IEDP):
        v = R["auc"][key]["within"][lab]
        vl = R["auc"][key]["lomo"][lab]
        x0 = k + (j - 1.5) * 0.17
        ax.bar(x0, v - 0.5, 0.15, bottom=0.5, color=col, lw=0, label=(wd if k == 0 else None))
        ax.plot([x0 - 0.06, x0 + 0.06], [vl, vl], color="white" if j != 1 else INK, lw=1.2)
ax.axhline(0.5, color=SOFT, lw=0.6)
ax.set_ylim(0.3, 0.9)
ax.set_xticks(range(5))
ax.set_xticklabels(IEDP, fontsize=6)
ax.set_ylabel("AUC (bar: within mouse, 5-fold \u00d7 10; tick: trained on the other four)", fontsize=5.6,
              color="#4b5563")
ax.legend(fontsize=5.6, frameon=False, ncol=4, loc="upper left")
clean(ax)
y += 2.85
put(fig, 0.5, y, "The current alone gives AUC 0.64\u20130.79 in four mice and nothing in m3; the state gives "
    "0.54\u20130.65 on its own in all five, including mice held out of training. Their effects add (the grid on page "
    "1). Neither is close to a perfect predictor \u2014 an honest result: what tips an amplified dentate into a "
    "discharge is spread across current and state, with much left unmeasured (we see one shank, no behavior, no "
    "sleep scoring).", 7.5, size=6.3)
y += 0.85
put(fig, 0.5, y, "What would test it", 7.5, size=7.4, weight="bold")
nxt = ["Sleep and behavior. Klorig et al. found the evoked discharge threshold lowest in REM and highest in wake. Our "
       "recordings carry no sleep scoring; the state index may be partly a sleep-stage index. Scoring the sessions "
       "(or using the wheel) would say which.",
       "Close the loop. If the active-dentate moments are the window, stimulating the perforant path (or waiting for "
       "a dentate spike) during them should give IEDs in IED+ mice and still nothing in WT.",
       "The cells. Separate KO granule cells from interneurons and mossy cells (waveform, bursting, opto-tagging) "
       "and ask which population's pre-event activity carries the state.",
       "More IED+ mice. Five mice put a floor of 0.0625 on any mouse-level sign test; the event-level tests here are "
       "within-mouse permutations, valid for these mice."]
yy = y + 0.25
for i, s_ in enumerate(nxt):
    h = put(fig, 0.7, yy, "%d. %s" % (i + 1, s_), 7.2, size=6.1, color="#374151")
    yy += h + 0.08
save(pdf, fig, "final_p7")
pdf.close()
print("final answer written")

# =================================================================================================== SUPPLEMENT
F_.FOOTER = ("What sets up an IED \u00b7 supplement: how we got there \u00b7 exploratory, P values uncorrected "
             "\u00b7 2026-12-18")
pdf = PdfPages(os.path.join(OUT, "IED_State_Supplement.pdf"))
fig, y = F_.page("How we got there", "SUPPLEMENT \u00b7 1 \u00b7 THE ROAD", 1)
y += 0.25
steps = [
    ("Panel J, redone on the two sinks", "No layer labels: \u201cMML\u201d became each recording's two largest DS2 "
     "sinks. Same-current comparisons became possible."),
    ("The input-output battery", "Every event's input (the two sinks, in units of the recording's own noise) against "
     "its outputs (fast power 250\u2013475 Hz, chosen from the data; Kilosort cells). The IED+ curves are lifted, "
     "not steepened: at the same current they carry ~3\u00d7 the fast power. BTs and IEDs sit far above their own "
     "mouse's DS2s at the same input."),
    ("The question that left", "If the current is the same, what decides? The Klorig et al. poster (pre-stimulus "
     "activity predicts whether a fixed light pulse triggers a discharge) gave the design: measure the state before "
     "each event, model the outcome, keep the input as the baseline."),
    ("Matched current", "Each of the %d discharges paired with the DS2 of its own mouse with the closest two sinks, "
     "and with the WT DS2 with the closest two sinks." % N["pairs"]),
    ("The battery (ki1)", "Each recording read continuously (Jarvis's CSC reader, 2 kHz, 20 contacts: the two sinks, "
     "midway, toward CA1, and the CSD neighbors); 123 measures per event in nine families: slow rhythms, brain-state "
     "context (10 and 60 s), dynamics, fast activity, aperiodic slope, CSD build-up, Kilosort cells, timing, and the "
     "event's own onset."),
    ("The last 100 ms (ki1b)", "From the \u00b1100 ms reads at every contact: depth \u00d7 time maps of current and "
     "fast activity, each sink's onset, rise and charge."),
    ("What held", "Ranked by agreement across the five IED+ mice at matched current, then checked in subsets "
     "(isolated events, IED only, BT only, low current), in WT, and as a fixed, unfitted index."),
    ("What did not", "Theta phase at the event, slow voltage shifts, aperiodic slope, brain-state context over 10 or "
     "60 s, cross-blade coherence, and the time since the last event: none moved consistently in all five mice."),
    ("The small currents (ki5, ki5b–e)", "The 75 discharges whose two sinks sit below the mouse's median dentate "
     "spike, each paired with a small-current dentate spike of its own mouse with the closest two sinks. Tested: "
     "where the current is (the whole dentate's CSD at the peak: share off the two sinks, depth of the deepest sink, "
     "a sink between the blades and whether it starts first, the depth where fast activity starts) against when the "
     "event comes (the state, time since the last event). For the timing, the 100–220 Hz envelope at both sinks "
     "was re-read around every event (1 s before to 50 ms after, 10 ms bins, against the mouse's own 1.0–0.6 s "
     "before). Within-mouse sign-flip permutations, 20,000 flips, mice weighted the same."),
]
for i, (h_, b_) in enumerate(steps):
    fig.text(0.62 / 8.5, 1 - (y + 0.02) / 11, "%d" % (i + 1), fontsize=14, weight="bold", color=DIS_C, va="top")
    hh = put(fig, 1.0, y, h_, 6.9, size=7.0, weight="bold")
    bb = put(fig, 1.0, y + hh + 0.02, b_, 6.9, size=6.1, color="#374151")
    y += hh + bb + 0.22
save(pdf, fig, "supp_p1")

# ---- supplement 2: methods
fig, y = F_.page("Methods", "SUPPLEMENT \u00b7 2 \u00b7 WHAT WAS MEASURED AND HOW IT WAS TESTED", 2)
y += 0.25
meth = [
    ("Recordings and events", "7 WT and 5 IED+ PTEN recordings (the panel J set). Events: Root Canal's Halo classes; "
     "WT: DS2 only (step-3 ICA + Kilosort typing); IED+: DS2, BT, IED. %d events: %d WT DS2, %d IED+ DS2, %d BT, %d "
     "IED." % (N["events"], N["wt_ds2"], N["ied_ds2"], N["bt"], N["ied"])),
    ("Input", "Each blade's sink at its own contact \u00b11 (the recording's two largest DS2 sinks), at the peak "
     "\u00b13 ms less 10\u201320 ms before, over the recording's quiet-moment noise."),
    ("Pre-event window", "Ends 30 ms before the peak (before the rise); 2 s, 500 ms and 100 ms long. Context: 10 and "
     "60 s. Onset: \u221215 to \u22125 ms."),
    ("The four state measures", "S1: putative interneurons (dentate units \u2265 8 Hz over the session), rate in the "
     "2 s before, log2 against their session rate. S2: share of dentate unit spikes in bursts (inter-spike interval "
     "< 6 ms within a unit), 2 s. S3: upper-blade 100\u2013220 Hz power (Butterworth band, squared) in the 100 ms "
     "before, log10 against the recording's median. S4: all dentate units, 2 s, log2 against the session rate. "
     "Dentate units: Kilosort clusters (good and multi-unit) whose median depth lies from 2 contacts outside the "
     "upper sink to 2 outside the lower sink; split at halfway for the blades."),
    ("The state index", "The mean of S1\u2013S4, each as a within-mouse robust z (median, MAD). Fixed before it was "
     "tested; no weights fitted."),
    ("Circuit gain", "Each mouse's DS2s: fast power on log upper sink (least squares), read at the WT DS2s' median "
     "sink; against the median WT mouse."),
    ("Tests", "Matched pairs: mean pair difference per mouse, then over mice (each weighted the same); sign-flip "
     "permutation within mice (20,000). Univariate: each feature residualized on the two sinks (fit on the mouse's "
     "DS2s), AUC discharge vs DS2 per mouse, Stouffer across mice. Prediction: logistic regression (L2), within "
     "mouse 5-fold \u00d7 10, and leave one mouse out. Mouse level: exact Mann-Whitney, 7 vs 5. Raw P, no correction "
     "(exploratory)."),
    ("Software", "Jarvis CSC reader and Kilosort sorts (the lab's own), numpy/scipy/scikit-learn/statsmodels; code: "
     "Tool development/IED Forms/code/ki1_extract.py, ki1b_fine.py, ki2_models.py, ki3_compute.py, ki4_reports.py."),
]
for h_, b_ in meth:
    hh = put(fig, 0.5, y, h_, 7.5, size=7.0, weight="bold")
    bb = put(fig, 0.5, y + hh + 0.02, b_, 7.5, size=6.1, color="#374151")
    y += hh + bb + 0.2
save(pdf, fig, "supp_p2")

# ---- supplement 3: the fingerprint, every feature
fig, y = F_.page("Every measure at matched current, ranked: fast activity and firing in the last 0.1\u20132 s lead, in "
                 "four or five of the five IED+ mice each", "SUPPLEMENT \u00b7 3 \u00b7 THE FINGERPRINT", 3)
y += 0.25
put(fig, 0.5, y, "Each measure residualized on the two sinks inside each IED+ mouse; AUC of discharge against DS2 per "
    "mouse (dots), median (bar). Top 34 by Stouffer P across the five mice. Shaded: the event's own onset (not a "
    "pre-event state).", 7.5, size=6.0, color="#374151")
y += 0.4
Ut = U.head(34).reset_index(drop=True)
ax = F_.axes_in(fig, 2.5, y, 4.3, 8.2)
for i, r in Ut.iterrows():
    aucs = [float(a) for a in str(r.aucs).split()]
    if r.family == "onset":
        ax.axhspan(i - 0.45, i + 0.45, color="#f3f4f6", lw=0, zorder=0)
    for a_, l in zip(aucs, IEDP):
        ax.scatter(a_, i, s=12, color=MCOL[l], edgecolor="white", lw=0.3, zorder=3)
    ax.plot([r.auc_median] * 2, [i - 0.35, i + 0.35], color=INK, lw=1.4)
    ax.text(0.27, i, "%s  (%s)" % (r.feature, r.family), ha="right", va="center", fontsize=5.4,
            color=(SOFT if r.family == "onset" else INK))
    ax.text(0.83, i, "%d/5 \u00b7 %s" % (r.n_above if r.auc_median >= 0.5 else 5 - r.n_above, F_.pstr(r.stouffer_p)),
            va="center", fontsize=5.0, color=SOFT)
ax.axvline(0.5, color=SOFT, lw=0.6, ls=(0, (2, 2)))
ax.set_xlim(0.28, 0.8)
ax.set_ylim(len(Ut) - 0.5, -0.5)
ax.set_yticks([])
ax.set_xlabel("AUC, discharge vs DS2 at matched current", fontsize=6, color="#4b5563")
clean(ax, 5.2, left=False)
save(pdf, fig, "supp_p3")

# ---- supplement 4: Klorig ladder
fig, y = F_.page("Feature families, Klorig-style: the current is the baseline, and no single family adds much on top",
                 "SUPPLEMENT \u00b7 4 \u00b7 THE FAMILIES", 4)
y += 0.3
ax = F_.axes_in(fig, 3.2, y, 3.9, 6.0)
for i, r in AUC.iterrows():
    w = json.loads(r.within.replace("'", '"')) if isinstance(r.within, str) else r.within
    lo_ = json.loads(r.lomo.replace("'", '"')) if isinstance(r.lomo, str) else r.lomo
    for l, v in w.items():
        ax.scatter(v, i, s=12, color=MCOL[l], edgecolor="white", lw=0.3, zorder=3)
    ax.plot([r.within_median] * 2, [i - 0.35, i + 0.35], color=INK, lw=1.5)
    ax.plot([r.lomo_median] * 2, [i - 0.3, i + 0.3], color=DIS_C, lw=1.5)
    ax.text(0.33, i, r.set, ha="right", va="center", fontsize=5.8)
ax.axvline(0.5, color=SOFT, lw=0.6, ls=(0, (2, 2)))
ax.set_xlim(0.35, 0.9)
ax.set_ylim(len(AUC) - 0.5, -0.5)
ax.set_yticks([])
ax.set_xlabel("AUC, discharge vs DS2 (dots: each mouse within; black: median within; magenta: median leave-one-mouse-out)",
              fontsize=5.6, color="#4b5563")
clean(ax, 5.2, left=False)
y += 6.4
put(fig, 0.5, y, "Ridge logistic regression (C 0.1), features as within-mouse robust z, input (the two sinks and "
    "their squares) as the baseline. Adding any one pre-event family to the current leaves the AUC near 0.74\u20130.76; "
    "only the onset family (the event's own first milliseconds) adds, most for IEDs (0.84) \u2014 that is the event "
    "being recognized, not the state that set it up. With 123 correlated measures the full model overfits; the four "
    "consistent measures, averaged without fitting, carry the state on page 3 of the answer.", 7.5, size=6.2)
save(pdf, fig, "supp_p4")

# ---- supplement 5: the last 100 ms
_fm = np.load(os.path.join(TRD, "fine_maps.npz"))
FM = {k: _fm[k] for k in _fm.files}
FDm = pd.read_csv(os.path.join(DATA, "ki_fine.csv"))
key = dict(zip(zip(FDm.lab, FDm.t_pk.round(6)), range(len(FDm))))
fig, y = F_.page("The last 100 ms: the discharge's extra fast activity starts about 30 ms before the peak, as the "
                 "sinks build \u2014 part of the event, not a state before it", "SUPPLEMENT \u00b7 5 \u00b7 THE LAST 100 MS", 5)
y += 0.3
tt = FM["t"]
ug = FM["ug"]
for j, (nm, wd, vlim, cm) in enumerate((("csd", "current (sink +)", 3, CM_IN), ("hfa1", "100\u2013220 Hz", 0.25, CM_OUT),
                                        ("hfa2", "250\u2013475 Hz", 0.3, CM_OUT))):
    per = []
    for lab in IEDP:
        pp = P[P.lab == lab]
        a = [key.get((lab, round(E.t_pk[i], 6))) for i in pp.case]
        b = [key.get((lab, round(E.t_pk[i], 6))) for i in pp.ds2]
        ok = [(x_, z_) for x_, z_ in zip(a, b) if x_ is not None and z_ is not None]
        A = np.nanmean([FM[nm][x_].astype(float) for x_, _z in ok], axis=0)
        B = np.nanmean([FM[nm][z_].astype(float) for _x, z_ in ok], axis=0)
        per.append(A - B)
    D = np.nanmean(per, axis=0)
    ax = F_.axes_in(fig, 0.95 + j * 2.35, y + 0.25, 2.05, 3.4)
    im = ax.imshow(D, aspect="auto", cmap=("RdBu_r" if nm == "csd" else "PuOr_r"), vmin=-vlim, vmax=vlim,
                   extent=[tt[0], tt[-1], ug[-1], ug[0]], interpolation="bilinear")
    for uu in (0, 1):
        ax.axhline(uu, color=INK, lw=0.4, ls=(0, (2, 2)))
    ax.axvline(0, color=INK, lw=0.4)
    ax.axvline(-30, color=DIS_C, lw=0.6, ls=(0, (3, 2)))
    ax.set_yticks([0, 0.5, 1] if j == 0 else [])
    if j == 0:
        ax.set_yticklabels(["upper sink", "midway", "lower sink"])
    ax.set_xlabel("ms from the peak", fontsize=6, color="#4b5563")
    ax.set_title("%s: discharge minus its DS2" % wd, fontsize=6.4, pad=3)
    clean(ax, 5.2)
    cax = F_.axes_in(fig, 0.95 + j * 2.35, y + 4.05, 2.05, 0.08)
    cb = fig.colorbar(im, cax=cax, orientation="horizontal")
    cb.outline.set_visible(False)
    cax.tick_params(labelsize=4.8, length=0)
y += 4.55
put(fig, 0.5, y, "Mouse-averaged differences between each discharge and its matched dentate spike, on each "
    "recording's own V (upper sink 0, lower sink 1). Dashed red: 30 ms before the peak, where the pre-event window "
    "of the main analysis ends. The fast activity difference opens inside the last 30 ms, in both blades (\u221230 to "
    "\u221210 ms: higher in 5 of 5 mice for both bands), while 60\u201330 ms before there is none. The state that "
    "matters is therefore the slower one (seconds; page 3 of the answer), and the 100\u2013220 Hz rise in the 100 ms "
    "before is measured on absolute power against the recording's median, not against the event's own baseline.",
    7.5, size=6.1)
save(pdf, fig, "supp_p5")

# ---- supplement 6: robustness and caveats
rob = pd.read_csv(os.path.join(DATA, "ki_robust.csv")) if os.path.exists(os.path.join(DATA, "ki_robust.csv")) else None
fig, y = F_.page("Robustness, the WT mice one by one, and the caveats", "SUPPLEMENT \u00b7 6 \u00b7 CHECKS", 6)
y += 0.3
if rob is not None:
    F_.letter(fig, 0.5, y, "a", "How many of the five IED+ mice show each measure higher before discharges, by subset.",
              width=7.4)
    y += 0.2
    cols = [c for c in rob.columns if c != "subset"]
    for j, c in enumerate(["subset"] + cols):
        put(fig, 0.6 + (0 if j == 0 else 2.3 + (j - 1) * 0.95), y, c, 2.2 if j == 0 else 0.9, size=5.8, weight="bold",
            color=SOFT)
    for i, r in rob.iterrows():
        yy = y + 0.25 + i * 0.22
        put(fig, 0.6, yy, r.subset, 2.2, size=5.8)
        for j, c in enumerate(cols):
            put(fig, 2.9 + j * 0.95, yy, str(r[c]), 0.9, size=5.8)
    y += 0.25 + len(rob) * 0.22 + 0.3
F_.letter(fig, 0.5, y, "b", "Every mouse, one by one: each state measure's median before their dentate spikes, and the "
          "circuit's gain.", width=7.4)
y += 0.2
hdr = ["mouse", "interneurons", "bursts", "firing", "circuit gain"]
for j, h_ in enumerate(hdr):
    put(fig, 0.6 + j * 1.3, y, h_, 1.2, size=5.8, weight="bold", color=SOFT)
for i, lab in enumerate(CTL + IEDP):
    q = E[(E.lab == lab) & (E.dis == 0)]
    vals = [lab, "%+.2f" % q.int_2s.median(), "%.2f" % q.cells_dg_burst.median(), "%+.2f" % q.cells_dg_2s.median(),
            gx(GAIN[lab])]
    for j, v in enumerate(vals):
        put(fig, 0.6 + j * 1.3, y + 0.22 + i * 0.2, v, 1.2, size=5.8,
            color=(MCOL.get(lab, INK) if j == 0 and lab in MCOL else INK))
y += 0.22 + 12 * 0.2 + 0.25
cav = ["The state measures are modest one by one (AUC 0.54\u20130.65); their strength is that they agree in every IED+ "
       "mouse and generalize to held-out mice, not that they predict any single event well.",
       "WT m2's dentate spikes come on an active, bursty dentate (its sort has 175 units, more multi-unit clusters); "
       "only the circuit petal separates it from the IED+ mice.",
       "Kilosort can under-count spikes inside large synchronous events; the state measures end 30 ms before the peak, "
       "away from that.",
       "One shank, no sleep scoring, no behavior: the state index may partly be a sleep-stage or arousal index.",
       "Discharges = BT + IED (325). IED alone: the state index is higher in 5 of 5 mice; the single measures in "
       "3\u20135 of 5 (table a)."]
put(fig, 0.5, y, "Caveats", 7.5, size=7.2, weight="bold")
yy = y + 0.22
for s_ in cav:
    h = put(fig, 0.7, yy, "\u2022 " + s_, 7.2, size=6.0, color="#374151")
    yy += h + 0.06
save(pdf, fig, "supp_p6")
pdf.close()
print("supplement written")
