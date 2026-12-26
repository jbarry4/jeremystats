"""THE ACTIVE DENTATE, MEASURED BETTER (12-22): the report for ki25 (extraction), ki26 (first pass) and ki26b (summed
counts). Separate from the narrative summary.

  python ki27_mua_report.py -> Menus, etc/IED_State_121826/IED_State_MUA.pdf, png/mua_p*.png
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
from matplotlib.patches import Patch  # noqa: E402
import matplotlib.ticker  # noqa: E402

warnings.filterwarnings("ignore")
sys.path.insert(0, r"c:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\code")
import bat_fig as F_  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\IED_State_121826"
PNG = os.path.join(OUT, "png")
J = json.load(open(os.path.join(DATA, "ki_mua_sum.json")))
J1 = json.load(open(os.path.join(DATA, "ki_mua.json")))
C = np.load(os.path.join(TRD, "mua_sum_curves.npz"))
T, LT = C["t"], C["lag_t"]
IEDP = ["m13", "m28", "m3", "m5", "m34"]
MCOL = {"m13": "#1f6f8b", "m28": "#c47a2c", "m5": "#2a9d8f", "m34": "#7a4fa3", "m3": "#c2185b"}
plt.rcParams.update({"font.family": "Arial", "axes.linewidth": 0.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
                     "xtick.major.size": 2.0, "ytick.major.size": 2.0, "pdf.fonttype": 42})
F_.FOOTER = ("The active dentate, measured better: multi-unit activity \u00b7 12 recordings (5 IED+, 7 WT) \u00b7 "
             "exploratory, P values uncorrected \u00b7 2026-12-22, pages 4\u201310 added 12-23")
INK, FAINT = F_.INK, "#b9bec7"
RED, LUMP, DSC, WTC = "#d62728", "#b2245a", "#1f6f8b", "#8a919e"
E1C = "#fde68a"
V2, V1 = J["v2"], J["v1"]
GRP = [("wt", "WT DSs (1,857)", WTC), ("ds", "IED+ DSs (1,677)", DSC), ("tg", "IEDs + BTs (325)", LUMP)]


def put(fig, x, y, txt, w, size=6.0, color=INK, weight="normal"):
    return F_.put(fig, x, y, txt, w, size=size, color=color, weight=weight)


def P(p):
    return "< 0.0001" if p < 1e-4 else F_.pnum(p)


def clean(ax, size=5.0):
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    for s_ in ("left", "bottom"):
        ax.spines[s_].set_color("#6b7280")
    ax.tick_params(labelsize=size, color="#6b7280", labelcolor="#4b5563")


def lab(ax, xl, yl, size=5.3):
    ax.set_xlabel(xl, fontsize=size, color="#4b5563")
    ax.set_ylabel(yl, fontsize=size, color="#4b5563")


def box(v, k=4):
    return np.convolve(v, np.ones(k) / k, mode="same")


def save(pdf, fig, name):
    pdf.savefig(fig, dpi=300)
    fig.savefig(os.path.join(PNG, name + ".png"), dpi=170)
    plt.close(fig)


def zwin_permouse(tg=("IED", "BT")):
    """per IED+ mouse: mean within-mouse robust z of the summed count in 100 ms windows (step 25 ms), target minus DS;
    the same measure the statistics use."""
    import pandas as pd
    E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
    starts = np.round(np.arange(-2.0, -0.075, 0.025), 3)
    out = []
    for l in IEDP:
        z = np.load(os.path.join(TRD, "%s_mua.npz" % l))
        cr = np.nan_to_num(z["cross"]).sum(axis=1)
        ex = float(z["rate"].sum() * 0.025)
        kk = E[E.lab == l].kind.to_numpy()
        row = []
        for a in starts:
            m = (T >= a - 1e-9) & (T < a + 0.1 - 1e-9)
            v = np.log2((cr[:, m].sum(axis=1) + 0.5) / (ex * m.sum() + 0.5))
            md = np.median(v)
            mad = 1.4826 * np.median(np.abs(v - md))
            v = ((v - md) / (mad if mad > 0 else v.std())).clip(-5, 5)
            row.append(v[np.isin(kk, tg)].mean() - v[kk == "DS"].mean())
        out.append(row)
    return starts + 0.05, np.array(out)


def shade(ax, e1=True):
    if e1:
        ax.axvspan(-0.5, -0.3, color=E1C, alpha=0.55, lw=0, zorder=0)
    ax.axvspan(-0.13, -0.03, color="#e5e7eb", alpha=0.9, lw=0, zorder=0)


e = V2["epochs"]
e_1 = V1["epochs"]
m2, m1 = V2["models"], V1["models"]
ld2, ld1 = V2["lead"], V1["lead"]
rmc = V2["mua_vs_cells_E1_r"]
pdf = PdfPages(os.path.join(OUT, "IED_State_MUA.pdf"))
# ================================================================================================================ p1
fig, y = F_.page("Multi-unit activity confirms the epoch: 500\u2013300 ms before an IED the dentate is already more "
                 "active, in all five mice. It does not call single events, and it does not lead to the fast activity",
                 "A NEW THING \u00b7 THE ACTIVE DENTATE, MEASURED BETTER", 1)
y += 0.12
put(fig, 0.5, y, "The two questions (12-22). 1  A better per-event state estimate: multi-unit activity from the raw "
    "signal on the dentate contacts, over 500\u2013300 ms before the event. 2  Does the late epoch lead to the fast "
    "activity: does activity at 500\u2013300 ms predict the upper blade's fast power at 130\u201330 ms, and does that "
    "link differ before IEDs + BTs and before DSs? Outside the narrative summary; the epoch was fixed before looking.",
    7.5, size=6.1, color="#374151")
y += 0.58
put(fig, 0.5, y, "The measures", 7.5, size=6.8, weight="bold")
y += 0.2
zb = J["zero_bins"]
terms = [
    ("multi-unit count", "the raw signal (30 kHz) on every dentate contact (the upper sink row \u2212 2 to the lower "
     "sink row + 2, bad rows out; 14 to 33 contacts per recording), filtered 300\u20133,000 Hz, negative crossings of "
     "4.5 noise SDs (noise = MAD / 0.6745). An epoch's crossings, summed over contacts and over the epoch, against "
     "what the contacts' session rates would give, log2. Sampling every spike the contacts see, sorted or not."),
    ("upper, lower", "the same, upper-blade contacts (above the middle row) or lower-blade contacts only."),
    ("multi-unit power", "300\u20133,000 Hz power, each contact against its own session median, log10, averaged over "
     "contacts: no threshold."),
    ("sorted units", "the Kilosort dentate units, as in IED_Firing_Units, for comparison."),
    ("fast activity", "the upper sink row's 100\u2013220 Hz power, the S3 of the Final Answer (here r = 0.97 with it)."),
    ("epochs", "E1 = 500\u2013300 ms before the peak (yellow in the figures); late = 800\u2013300 ms; 2\u20131 s; the fast "
     "window 130\u201330 ms (grey). Each measure is a robust z inside each mouse."),
    ("first pass", "ki26 averaged the log of each 25 ms bin. The crossings come in bursts (%d\u2013%d%% of 25 ms bins "
     "hold none on any contact), so that mostly counted empty bins and found nothing (E1 d = %+.2f). Summing the "
     "crossings first (ki26b) is the right estimate and is what this report shows." % (
         round(100 * min(zb.values())), round(100 * max(zb.values())), J1["v2"]["epochs"]["mua_E1"]["d"]))]
for a, b in terms:
    put(fig, 0.5, y, a, 1.4, size=5.8, weight="bold")
    h = put(fig, 1.95, y, b, 6.05, size=5.8, color="#374151")
    y += max(h, 0.12) + 0.06
y += 0.1
put(fig, 0.5, y, "Before the event against IED+ DSs, inside each mouse (mice higher of 5 \u00b7 within-mouse label "
    "shuffle P \u00b7 AUC inside each mouse)", 7.5, size=6.6, weight="bold")
y += 0.22
cx = [0.5, 2.3, 3.55, 4.8, 6.05]
for c_, h_ in zip(cx, ["measure", "IEDs + BTs, E1", "IEDs alone, E1", "IEDs + BTs, 2\u20131 s",
                       "IEDs + BTs, 130\u201330 ms"]):
    put(fig, c_, y, h_, 1.25 if c_ > 1 else 1.7, size=5.3, weight="bold")
y += 0.18
ROWS = [("mua", "multi-unit count"), ("mua_up", "  upper blade"), ("mua_lo", "  lower blade"),
        ("muap", "multi-unit power"), ("cells", "sorted units")]
for m, nm in ROWS:
    put(fig, cx[0], y, nm, 1.7, size=5.5)
    for c_, (E_, ek) in zip(cx[1:], ((e, "E1"), (e_1, "E1"), (e, "base"), (e, "fastwin"))):
        v = E_["%s_%s" % (m, ek)]
        put(fig, c_, y, "d %+.2f \u00b7 %d/5 \u00b7 P %s \u00b7 %.2f" % (v["d"], v["mice_up"], P(v["p"]),
                                                                          v["auc_within"]), 1.25, size=5.2,
            weight=("bold" if (v["p"] < 0.05 and v["mice_up"] >= 4) else "normal"))
    y += 0.16
y += 0.1
rows = [
    ("1  Is the dentate more active 500\u2013300 ms before an IED?",
     "Yes, a little, and consistently. Multi-unit activity at E1 is higher before IEDs + BTs (d = %+.2f, 4/5 mice, P %s) "
     "and before IEDs alone in all five mice (d = %+.2f, P %s), on both blades. The sorted units say the same (d = "
     "%+.2f, 4/5, P %s). It is a state of the whole dentate, not of a few cells: the multi-unit count and the units "
     "agree event by event (r = %.2f\u2013%.2f inside each mouse), and the threshold-free power does not see it "
     "(d = %+.2f), so it is more spikes, not a louder background." % (
         e["mua_E1"]["d"], P(e["mua_E1"]["p"]), e_1["mua_E1"]["d"], P(e_1["mua_E1"]["p"]), e["cells_E1"]["d"],
         P(e["cells_E1"]["p"]), min(rmc.values()), max(rmc.values()), e["muap_E1"]["d"])),
    ("2  Does a better measure call single events?",
     "No. It is the same size as the sorted units' lift (d about 0.2), because it reads the same cells: AUC inside each "
     "mouse %.2f (IEDs alone %.2f). Added to current + fast it changes nothing (%.4f \u2192 %.4f; IEDs alone %.4f "
     "\u2192 %.4f); upper and lower blade separately, the same (%+.4f)." % (
         m2["MUA E1 alone"]["auc"], m1["MUA E1 alone"]["auc"], m2["current + fast"]["auc"],
         m2["current + fast + MUA E1"]["auc"], m1["current + fast"]["auc"], m1["current + fast + MUA E1"]["auc"],
         m2["current + fast + MUA E1 upper + lower"]["gain_vs_cf"])),
    ("3  Does the activity at 500\u2013300 ms lead to the fast activity at 130\u201330 ms?",
     "Barely, and the same way before DSs as before IEDs. Inside each mouse the fast activity follows the E1 count at "
     "r = %.2f before IED+ DSs, %.2f before IEDs + BTs, %.2f before WT DSs (slopes differ by %+.2f z per z, P %s; "
     "IEDs alone %.2f, P %s). The link only appears in the last 200 ms, where spikes and fast power share a window "
     "(r about 0.5 in the last 100 ms, every group)." % (
         ld2["mua_E1_z"]["ds_r"], ld2["mua_E1_z"]["tg_r"], ld2["mua_E1_z"]["wt_r"], ld2["mua_E1_z"]["diff"],
         P(ld2["mua_E1_z"]["p_diff"]), ld1["mua_E1_z"]["tg_r"], P(ld1["mua_E1_z"]["p_diff"]))),
    ("4  Is the fast activity just more spiking?",
     "No. In the fast window itself the multi-unit count is no higher before IEDs + BTs than before DSs (d = %+.2f; "
     "IEDs alone %+.2f), while the fast power there is the best single predictor we have. Whatever the upper blade "
     "does in the last 130 ms is not a larger number of spikes." % (e["mua_fastwin"]["d"], e_1["mua_fastwin"]["d"])),
]
for head, body in rows:
    h = put(fig, 0.5, y, head, 7.5, size=6.5, weight="bold")
    h2 = put(fig, 0.5, y + h + 0.04, body, 7.5, size=5.9, color="#374151")
    y += h + h2 + 0.14
WQ = json.load(open(os.path.join(DATA, "ki_wt_quieting.json")))
wq = WQ["wt_vs_iedp"]["lo|E1|dip"]
h = put(fig, 0.5, y, "5  Added 12-23: does the dentate quiet less before IED+ DSs than before WT DSs, mouse by mouse?", 7.5,
        size=6.5, weight="bold")
h2 = put(fig, 0.5, y + h + 0.04, "Not as a group. On the lower blade three IED+ mice (m13, m28, m34) quiet far less than "
         "any WT mouse, but two (m3, m5) quiet as deeply as WT, so 7 WT against 5 IED+ mice gives P %s (exact; lower "
         "blade, 500\u2013300 ms against 2\u20131.5 s). The pooled gap in the figures is real for three mice, not for "
         "the genotype group (page 4)." % P(wq["p_perm"]), 7.5, size=5.9, color="#374151")
y += h + h2 + 0.14
FE = json.load(open(os.path.join(DATA, "ki_fast_early.json")))
h = put(fig, 0.5, y, "6  Added 12-23: is the early fast bump (500\u2013300 ms) the active dentate?", 7.5, size=6.5,
        weight="bold")
h2 = put(fig, 0.5, y + h + 0.04, "Yes. In the same window, event by event, fast power tracks the multi-unit count at "
         "r = %.2f and the sorted units at r = %.2f (IED+ DSs), from 2 s before to the event. With the spikes removed, "
         "the early bump is gone (d %+.2f \u2192 %+.2f). But at 130\u201330 ms the part of the fast power that the "
         "spikes do not explain is what separates IEDs from DSs, in all five mice (d %+.2f, P %s; IEDs alone %+.2f) "
         "(page 5)." % (FE["r_E1"]["mua_E1_z"]["ds"], FE["r_E1"]["cells_E1_z"]["ds"], FE["v2"]["diff"]["fast_E1"]["d"],
                        FE["v2"]["diff"]["fast_E1_minus_mua"]["d"], FE["v2"]["diff"]["fast_fw_minus_mua"]["d"],
                        P(FE["v2"]["diff"]["fast_fw_minus_mua"]["p"]), FE["v1"]["diff"]["fast_fw_minus_mua"]["d"]),
         7.5, size=5.9, color="#374151")
y += h + h2 + 0.14
put(fig, 0.5, y + 0.02, "Where it lands. The epoch is real: half a second before an IED the dentate is already more "
    "active, every mouse. But it is a nudge of the whole population that is shared with the DSs' variation, it does "
    "not set up the fast activity, and it adds nothing once the current and the fast activity are known. The "
    "difference between a DS and an IED, one event at a time, is still decided in the last 130 ms.", 7.5, size=6.2,
    color=LUMP, weight="bold")
save(pdf, fig, "mua_p1")

# ================================================================================================================ p2
fig, y = F_.page("1 \u00b7 The better state estimate: more spikes on every dentate contact 500\u2013300 ms before IEDs, "
                 "a fifth of an SD, too small to call one event", "THE ACTIVE DENTATE \u00b7 MULTI-UNIT ACTIVITY", 2)
y += 0.2
F_.letter(fig, 0.5, y, "a", "Pooled time course of the multi-unit count, all dentate contacts, IED+ mice and WT "
          "(mean of crossings against the session rate, log2; 100 ms running mean; band = 1 SE). With P values and "
          "each mouse: page 9.", width=7.4)
y += 0.28
hs = [Line2D([], [], color=c, lw=1.4, label=n) for _, n, c in GRP]
hs += [Patch(color=E1C, alpha=0.55, label="E1, 500\u2013300 ms"), Patch(color="#e5e7eb", label="fast window")]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.5 / 8.5, 1 - y / 11), ncol=5, frameon=False, fontsize=5.4)
y += 0.22
win = (T >= -2.0) & (T <= -0.02)
for k, (part, ttl) in enumerate((("all", "all dentate contacts"), ("up", "upper-blade contacts"),
                                 ("lo", "lower-blade contacts"))):
    ax = F_.axes_in(fig, 0.95 + k * 2.5, y + 0.15, 2.0, 1.55)
    shade(ax)
    lo_, hi_ = [], []
    for g, nm, col in GRP:
        mu = box(C["v2_cnt%s_%s" % (part, g)])
        a_, b_ = box(C["v2_cnt%s_%s_lo" % (part, g)]), box(C["v2_cnt%s_%s_hi" % (part, g)])
        ax.fill_between(T[win], a_[win], b_[win], color=col, alpha=0.18, lw=0)
        ax.plot(T[win], mu[win], color=col, lw=1.2)
        lo_.append(a_[win].min())
        hi_.append(b_[win].max())
    ax.axhline(0, color=FAINT, lw=0.6, ls=(0, (2, 2)))
    ax.set_xlim(-2.0, 0)
    ax.set_ylim(min(lo_) - 0.05, max(hi_) + 0.05)
    ax.set_title(ttl, fontsize=5.6, color=INK, weight="bold", pad=3)
    lab(ax, "time before the event peak (s)", "crossings vs session rate (log2)" if k == 0 else "")
    clean(ax)
y += 0.15 + 1.55 + 0.9
F_.letter(fig, 0.5, y, "b", "Each IED+ mouse, the measure the statistics use: summed count in a sliding 100 ms window, "
          "robust z inside the mouse, IEDs + BTs minus its own DSs. Above 0 = more spikes before IEDs + BTs.",
          width=4.1)
y += 0.3
hs = [Line2D([], [], color=MCOL[l], lw=1.2, label=l) for l in IEDP]
hs += [Line2D([], [], color=INK, lw=2.0, label="mean of the mice")]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.5 / 8.5, 1 - y / 11), ncol=6, frameon=False, fontsize=5.2,
           columnspacing=1.0, handlelength=1.6)
y += 0.2
ax = F_.axes_in(fig, 0.95, y + 0.1, 3.3, 1.6)
shade(ax)
tz, pz = zwin_permouse()
for i, l in enumerate(IEDP):
    ax.plot(tz, pz[i], color=MCOL[l], lw=0.9, alpha=0.9)
ax.plot(tz, pz.mean(axis=0), color=INK, lw=2.0)
ax.axhline(0, color=FAINT, lw=0.6, ls=(0, (2, 2)))
ax.set_xlim(-2.0, 0)
lab(ax, "center of the 100 ms window (s before the peak)", "IEDs + BTs minus DSs (z)")
clean(ax)
# c: effect sizes
put(fig, 4.75, y - 0.5, "c  Effect size by epoch (within-mouse z, d)", 3.3, size=6.6, weight="bold")
hs = [Line2D([], [], marker="o", ls="none", ms=4.2, color=LUMP, label="IEDs + BTs"),
      Line2D([], [], marker="o", ls="none", ms=4.2, mfc="white", color=RED, label="IEDs alone")]
ax = F_.axes_in(fig, 5.65, y + 0.25, 2.35, 1.45)
EPS = [("base", "2\u20131 s"), ("late", "800\u2013300 ms"), ("E1", "500\u2013300 ms"), ("fastwin", "130\u201330 ms")]
MM = [("mua", "count", "o"), ("muap", "power", "s"), ("cells", "units", "^")]
for j, (ek, en) in enumerate(EPS):
    for i, (m, mn, mk) in enumerate(MM):
        yy = j + (i - 1) * 0.22
        ax.plot(e["%s_%s" % (m, ek)]["d"], yy, mk, ms=3.6, color=LUMP)
        ax.plot(e_1["%s_%s" % (m, ek)]["d"], yy, mk, ms=3.6, mfc="white", color=RED)
ax.axvline(0, color=FAINT, lw=0.7, ls=(0, (2, 2)))
ax.set_yticks(range(len(EPS)))
ax.set_yticklabels([en for _, en in EPS])
ax.set_ylim(len(EPS) - 0.5, -0.5)
ax.set_xlim(-0.35, 0.35)
lab(ax, "d (higher before IEDs / BTs \u2192)", "epoch before the peak")
clean(ax)
hs += [Line2D([], [], marker=mk, ls="none", ms=3.6, color="#6b7280", label=mn) for _, mn, mk in MM]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(4.75 / 8.5, 1 - (y - 0.3) / 11), ncol=5, frameon=False,
           fontsize=5.0, handletextpad=0.2, columnspacing=0.7)
y += 0.1 + 1.6 + 0.55
F_.letter(fig, 0.5, y, "d", "Inside each mouse, one event at a time: AUC of the E1 count alone, per mouse, and every "
          "model's AUC (within-mouse cross-validation, 5-fold \u00d7 10, the same folds).", width=7.4)
y += 0.3
ax = F_.axes_in(fig, 0.95, y + 0.1, 2.3, 1.7)
for i, l in enumerate(IEDP):
    ax.bar(i - 0.18, e["mua_E1"]["auc_per_mouse"][l] - 0.5, 0.34, bottom=0.5, color=LUMP)
    ax.bar(i + 0.18, e_1["mua_E1"]["auc_per_mouse"][l] - 0.5, 0.34, bottom=0.5, color="white", edgecolor=RED, lw=0.8)
ax.axhline(0.5, color=FAINT, lw=0.7, ls=(0, (2, 2)))
ax.set_xticks(range(5))
ax.set_xticklabels(IEDP)
ax.set_ylim(0.4, 0.7)
lab(ax, "IED+ mouse", "AUC of the E1 count (0.5 = chance)")
clean(ax)
fig.legend(handles=[Patch(color=LUMP, label="IEDs + BTs vs DSs"),
                    Patch(facecolor="white", edgecolor=RED, label="IEDs alone vs DSs"),
                    Line2D([], [], color=FAINT, lw=0.7, ls=(0, (2, 2)), label="chance")],
           loc="upper left", bbox_to_anchor=(0.95 / 8.5, 1 - (y - 0.08) / 11), ncol=3, frameon=False, fontsize=5.0)
ML = [("current + fast", "current + fast"), ("current + fast + MUA E1", "+ count at E1"),
      ("current + fast + MUA E1 upper + lower", "+ upper and lower count at E1"),
      ("current + fast + MUA late", "+ count 800\u2013300 ms"), ("current + fast + cells E1", "+ sorted units at E1"),
      ("current + MUA E1 (no fast)", "current + count at E1 (no fast)"), ("current alone", "current alone"),
      ("fast alone", "fast alone"), ("MUA E1 alone", "count at E1 alone"), ("MUA 2-1 s alone", "count 2\u20131 s alone")]
ax = F_.axes_in(fig, 5.2, y + 0.1, 2.8, 1.7)
for i, (k, nm) in enumerate(ML):
    ax.barh(i - 0.19, m2[k]["auc"] - 0.5, 0.36, left=0.5, color=LUMP)
    ax.barh(i + 0.19, m1[k]["auc"] - 0.5, 0.36, left=0.5, color="white", edgecolor=RED, lw=0.8)
ax.set_yticks(range(len(ML)))
ax.set_yticklabels([nm for _, nm in ML], fontsize=4.9)
ax.set_ylim(len(ML) - 0.5, -0.6)
ax.set_xlim(0.45, 0.78)
ax.axvline(0.5, color=FAINT, lw=0.7, ls=(0, (2, 2)))
ax.axvline(m2["current + fast"]["auc"], color=LUMP, lw=0.6, ls=(0, (1, 1)))
ax.axvline(m1["current + fast"]["auc"], color=RED, lw=0.6, ls=(0, (1, 1)))
lab(ax, "AUC inside each mouse", "")
ax.set_ylabel("model", fontsize=5.3, color="#4b5563", labelpad=1)
clean(ax, 4.9)
fig.legend(handles=[Patch(color=LUMP, label="IEDs + BTs"), Patch(facecolor="white", edgecolor=RED, label="IEDs alone"),
                    Line2D([], [], color=INK, lw=0.6, ls=(0, (1, 1)), label="current + fast")],
           loc="upper left", bbox_to_anchor=(5.2 / 8.5, 1 - (y - 0.08) / 11), ncol=3, frameon=False, fontsize=5.0)
y += 0.1 + 1.7 + 0.5
put(fig, 0.5, y, "Reading it. The lift at 500\u2013300 ms is real and consistent (IEDs alone: higher in 5/5 mice, P %s), "
    "but one event at a time it is weak (AUC per mouse %.2f\u2013%.2f for IEDs alone, %.2f\u2013%.2f for IEDs + BTs), "
    "and it adds %+.4f to current + fast. The sorted units already carried it: the count and the units agree event by "
    "event at r = %.2f\u2013%.2f. The dip 2\u20131 s before IEDs + BTs in panel a is not consistent across mice "
    "(d = %+.2f, %d/5 higher, P %s)." % (
        P(e_1["mua_E1"]["p"]), min(e_1["mua_E1"]["auc_per_mouse"].values()),
        max(e_1["mua_E1"]["auc_per_mouse"].values()), min(e["mua_E1"]["auc_per_mouse"].values()),
        max(e["mua_E1"]["auc_per_mouse"].values()), m1["current + fast + MUA E1"]["gain_vs_cf"], min(rmc.values()),
        max(rmc.values()), e["mua_base"]["d"], e["mua_base"]["mice_up"], P(e["mua_base"]["p"])),
    7.5, size=6.0, color="#374151")
save(pdf, fig, "mua_p2")

# ================================================================================================================ p3
fig, y = F_.page("2 \u00b7 The lead: activity 500\u2013300 ms before does not set up the fast activity, before IEDs or "
                 "before DSs; spikes and fast power meet only in the last 200 ms", "THE ACTIVE DENTATE \u00b7 DOES THE "
                 "LATE EPOCH LEAD TO THE FAST ACTIVITY?", 3)
y += 0.2
F_.letter(fig, 0.5, y, "a", "Lag map: inside each mouse, the correlation of each event's fast activity (130\u201330 ms) "
          "with its activity in every 100 ms window before the peak, by group.", width=7.4)
y += 0.28
hs = [Line2D([], [], color=c, lw=1.4, marker="o", ms=2.5, label=n) for _, n, c in GRP]
hs += [Patch(color=E1C, alpha=0.55, label="E1"), Patch(color="#e5e7eb", label="fast window (self)")]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.5 / 8.5, 1 - y / 11), ncol=5, frameon=False, fontsize=5.4)
y += 0.22
for k, (key, ttl) in enumerate((("muaall", "multi-unit count, all contacts"), ("muaup", "multi-unit count, upper blade"),
                                ("cells", "sorted units"))):
    ax = F_.axes_in(fig, 0.95 + k * 2.5, y + 0.15, 2.0, 1.6)
    shade(ax)
    for g, nm, col in GRP:
        ax.plot(LT, C["v2_lag_%s_%s" % (key, g)], color=col, lw=1.1, marker="o", ms=2.2)
    ax.axhline(0, color=FAINT, lw=0.6, ls=(0, (2, 2)))
    ax.set_xlim(-2.0, 0)
    ax.set_ylim(-0.2, 0.65)
    ax.set_title(ttl, fontsize=5.6, color=INK, weight="bold", pad=3)
    lab(ax, "center of the 100 ms window (s before the peak)",
        "r with the fast activity (130\u201330 ms)" if k == 0 else "")
    clean(ax)
y += 0.15 + 1.6 + 0.55
F_.letter(fig, 0.5, y, "b", "The link at E1, and the control windows: correlation of the fast activity with each state "
          "measure inside each mouse, by group. P = difference of slopes, IEDs + BTs vs IED+ DSs, by within-mouse label "
          "shuffle (5,000).", width=7.4)
y += 0.36
ST = [("mua_E1_z", "count, E1"), ("mua_up_E1_z", "upper count, E1"), ("cells_E1_z", "sorted units, E1"),
      ("muap_E1_z", "power, E1"), ("mua_base_z", "count, 2\u20131 s"), ("mua_fastwin_z", "count, 130\u201330 ms")]
ax = F_.axes_in(fig, 0.95, y + 0.1, 4.3, 1.75)
for i, (sc, nm) in enumerate(ST):
    for j, (g, gn, col) in enumerate(GRP):
        ax.bar(i + (j - 1) * 0.26, ld2[sc]["%s_r" % g], 0.24, color=col)
    ax.text(i, max(0, ld2[sc]["ds_r"], ld2[sc]["tg_r"], ld2[sc]["wt_r"]) + 0.03, "P %s" % P(ld2[sc]["p_diff"]),
            fontsize=4.8, ha="center", color="#4b5563")
ax.set_xticks(range(len(ST)))
ax.set_xticklabels([nm for _, nm in ST], fontsize=4.9)
ax.axhline(0, color=FAINT, lw=0.6)
ax.set_ylim(-0.15, 0.72)
lab(ax, "state measure and window", "r with the fast activity (130\u201330 ms)")
clean(ax, 4.9)
fig.legend(handles=[Patch(color=c, label=n) for _, n, c in GRP], loc="upper left",
           bbox_to_anchor=(0.95 / 8.5, 1 - (y - 0.1) / 11), ncol=3, frameon=False, fontsize=5.2)
put(fig, 5.55, y + 0.1, "Slopes (z of fast per z of state), IEDs + BTs / IED+ DSs / WT", 2.5, size=5.6, weight="bold")
yy = y + 0.42
for sc, nm in ST:
    put(fig, 5.55, yy, nm, 1.15, size=5.3)
    put(fig, 6.7, yy, "%.2f / %.2f / %.2f" % (ld2[sc]["tg_slope"], ld2[sc]["ds_slope"], ld2[sc]["wt_slope"]), 1.3,
        size=5.3)
    yy += 0.17
put(fig, 5.55, yy + 0.05, "IEDs alone, count at E1: r %.2f, slope difference %+.2f, P %s." % (
    ld1["mua_E1_z"]["tg_r"], ld1["mua_E1_z"]["diff"], P(ld1["mua_E1_z"]["p_diff"])), 2.5, size=5.3, color="#374151")
y += 0.1 + 1.75 + 0.55
F_.letter(fig, 0.5, y, "c", "For reference, the fast activity's own time course (upper sink row, 100\u2013220 Hz power "
          "against the recording's median, log10; 100 ms running mean; band = 1 SE).", width=7.4)
y += 0.3
ax = F_.axes_in(fig, 0.95, y + 0.1, 3.3, 1.55)
shade(ax)
w2 = (T >= -2.0) & (T <= -0.02)
for g, nm, col in GRP:
    mu, se = box(C["v2_fast_%s" % g]), box(C["v2_fast_%s_se" % g])
    ax.fill_between(T[w2], (mu - se)[w2], (mu + se)[w2], color=col, alpha=0.18, lw=0)
    ax.plot(T[w2], mu[w2], color=col, lw=1.2, label=nm)
ax.set_xlim(-2.0, 0)
lab(ax, "time before the event peak (s)", "fast power vs median (log10)")
clean(ax)
ax.legend(fontsize=5.0, frameon=False, loc="upper left")
put(fig, 4.65, y + 0.1, "Reading it", 3.3, size=6.0, weight="bold")
put(fig, 4.65, y + 0.3, "Activity at 500\u2013300 ms predicts the fast activity only weakly (r about 0.1, about 1%% of "
    "its variance), and no better before IEDs + BTs than before DSs (P %s), or in WT. The fast activity rises in "
    "the last 200 ms, and only there does it share variance with the spike count (r about 0.5), in every group alike. "
    "Yet in its own window the count does not differ between IEDs and DSs (d %+.2f) while the fast power does. So "
    "the late epoch does not feed the fast activity, and the fast activity is not just more spikes: it is something "
    "the upper blade does in the last 130 ms on top of them." % (P(ld2["mua_E1_z"]["p_diff"]),
                                                                    e["mua_fastwin"]["d"]),
    3.35, size=5.8, color="#374151")
save(pdf, fig, "mua_p3")

# ================================================================================================================ p4
WQ = json.load(open(os.path.join(DATA, "ki_wt_quieting.json")))
CTLM = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
fig, y = F_.page("Added 12-23 \u00b7 Mouse by mouse, the dentate does not quiet less before IED+ DSs than before WT DSs "
                 "as a group: three IED+ mice quiet far less than any WT mouse, two quiet like WT",
                 "THE ACTIVE DENTATE \u00b7 WT AGAINST IED+, ONE VALUE PER MOUSE", 4)
y += 0.12
put(fig, 0.5, y, "Why. In the pooled curves (page 2, a) the lower blade quiets less before IED+ DSs than before WT DSs. "
    "Pooled events overstate a genotype difference, so here each mouse gives one value: its DSs' multi-unit count "
    "against the session rate (log2 of the mean), at 500\u2013300 ms (level), and that level minus its own level at "
    "2\u20131.5 s before (dip: the quieting itself). WT (7 mice) against IED+ (5 mice): every split of the 12 mice "
    "into 7 + 5 (792, exact), and Mann-Whitney.", 7.5, size=6.0, color="#374151")
y += 0.62
F_.letter(fig, 0.5, y, "a", "One dot per mouse, DSs only. Lower values = deeper quieting before the DS.", width=7.4)
y += 0.3
cols = [("lo", "dip", "lower blade, dip"), ("lo", "level", "lower blade, level"), ("up", "dip", "upper blade, dip"),
        ("all", "dip", "all contacts, dip")]
for k, (part, kind, ttl) in enumerate(cols):
    r = WQ["wt_vs_iedp"]["%s|E1|%s" % (part, kind)]
    ax = F_.axes_in(fig, 0.95 + k * 1.85, y + 0.55, 1.35, 1.8)
    xw = np.linspace(-0.15, 0.15, len(CTLM))
    xi = np.linspace(-0.12, 0.12, len(IEDP))
    for i, l in enumerate(CTLM):
        ax.plot(xw[i], r["wt"][i], "o", ms=4.2, color=WTC)
    for i, l in enumerate(IEDP):
        ax.plot(1 + xi[i], r["iedp"][i], "o", ms=4.6, color=MCOL[l])
        left = i % 2 == 1
        ax.text(1 + xi[i] + (-0.1 if left else 0.1), r["iedp"][i], l, fontsize=4.4, color=MCOL[l], va="center",
                ha=("right" if left else "left"))
    ax.plot([-0.3, 0.3], [np.mean(r["wt"])] * 2, color=INK, lw=1.0)
    ax.plot([0.7, 1.3], [np.mean(r["iedp"])] * 2, color=INK, lw=1.0)
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["WT", "IED+"])
    ax.set_xlim(-0.5, 1.6)
    ax.set_title("%s\nP %s (exact) \u00b7 MW %s" % (ttl, P(r["p_perm"]), P(r["p_mw"])), fontsize=5.2, color=INK,
                 pad=3, linespacing=1.3)
    lab(ax, "genotype group", "change, log2 (500\u2013300 ms vs 2\u20131.5 s)" if kind == "dip" else
        "count vs session rate, log2")
    clean(ax, 4.8)
fig.legend(handles=[Line2D([], [], marker="o", ls="none", ms=4.2, color=WTC, label="WT mouse (7)")] +
           [Line2D([], [], marker="o", ls="none", ms=4.2, color=MCOL[l], label=l) for l in IEDP] +
           [Line2D([], [], color=INK, lw=1.0, label="group mean")],
           loc="upper left", bbox_to_anchor=(0.5 / 8.5, 1 - (y - 0.05) / 11), ncol=7, frameon=False, fontsize=5.2)
y += 0.55 + 1.8 + 0.62
F_.letter(fig, 0.5, y, "b", "Each mouse's lower-blade count before its DSs (log2 of the mean against the session rate; "
          "100 ms running mean). Grey lines = WT mice; colors = IED+ mice; yellow band = 500–300 ms, grey band = fast window.", width=7.4)
y += 0.3
import pandas as pd  # noqa: E402
EV = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
ax = F_.axes_in(fig, 0.95, y + 0.1, 4.0, 2.0)
shade(ax)
wv = (T >= -2.0) & (T <= -0.02)
for l in CTLM + IEDP:
    z = np.load(os.path.join(TRD, "%s_mua.npz" % l))
    s_ = z["rows"] >= int(z["mid"])
    kk = EV[EV.lab == l].kind.to_numpy()
    c = np.nan_to_num(z["cross"])[kk == "DS"][:, s_].sum(axis=1) / float(z["rate"][s_].sum() * 0.025)
    cv = box(np.log2(c.mean(axis=0)))
    ax.plot(T[wv], cv[wv], color=(WTC if l in CTLM else MCOL[l]), lw=(0.8 if l in CTLM else 1.3),
            alpha=(0.8 if l in CTLM else 1.0))
ax.axhline(0, color=FAINT, lw=0.6, ls=(0, (2, 2)))
ax.set_xlim(-2.0, 0)
lab(ax, "time before the DS peak (s)", "lower-blade count vs session rate (log2)")
clean(ax)
ax.legend(handles=[Line2D([], [], color=WTC, lw=0.8, label="WT mouse")] +
          [Line2D([], [], color=MCOL[l], lw=1.3, label=l) for l in IEDP],
          fontsize=5.0, frameon=False, loc="lower left", ncol=2)
wi = WQ["within_iedp"]
put(fig, 5.3, y + 0.1, "Inside the IED+ mice (the same measure)", 2.7, size=6.0, weight="bold")
put(fig, 5.3, y + 0.32, "IEDs alone minus DSs, per mouse, 500\u2013300 ms:\nall contacts, level %s (5/5 higher)\n"
    "lower blade, dip %s (5/5)\nupper blade, level %s (5/5)\nWith 5 mice the smallest possible sign-flip P is 0.0625; "
    "every mouse goes the same way. IEDs + BTs: 3\u20134 of 5 (the mean of raw counts is pulled by bursts; the "
    "summed-count z of page 1 gives 4/5)." % (
        " ".join("%+.2f" % v for v in wi["ied|all|E1|level"]["per_mouse"]),
        " ".join("%+.2f" % v for v in wi["ied|lo|E1|dip"]["per_mouse"]),
        " ".join("%+.2f" % v for v in wi["ied|up|E1|level"]["per_mouse"])), 2.75, size=5.5, color="#374151")
y += 0.1 + 2.0 + 0.55
put(fig, 0.5, y, "Reading it. Every mouse, WT and IED+, quiets before its DSs; nothing differs 2\u20131.5 s before "
    "(P %s). The pooled gap between WT and IED+ DSs is carried by m13, m28 and m34, whose lower blade stays well above "
    "every WT mouse; m3 and m5 quiet as deeply as WT. With 7 against 5 mice that is not a genotype difference "
    "(lower-blade dip P %s). It could be one inside the IED+ group (which mice, which knockout level), but 3 against "
    "2 mice cannot test that. What does hold in every IED+ mouse is the within-mouse contrast: before its IEDs the "
    "dentate is less quiet than before its own DSs." % (
        P(WQ["wt_vs_iedp"]["lo|pre|level"]["p_perm"]), P(WQ["wt_vs_iedp"]["lo|E1|dip"]["p_perm"])),
    7.5, size=6.1, color=LUMP, weight="bold")
save(pdf, fig, "mua_p4")

# ================================================================================================================ p5
FE = json.load(open(os.path.join(DATA, "ki_fast_early.json")))
FC = np.load(os.path.join(TRD, "fast_early_curves.npz"))
f2, f1 = FE["v2"], FE["v1"]
fig, y = F_.page("Added 12-23 \u00b7 The early fast bump is the active dentate seen through the fast band; the fast "
                 "activity that predicts IEDs at 130\u201330 ms is the part the spikes do not explain",
                 "THE ACTIVE DENTATE \u00b7 FAST POWER AND SPIKES IN THE SAME WINDOW", 5)
y += 0.12
put(fig, 0.5, y, "Why. Page 3 asked whether activity at 500\u2013300 ms leads to fast power at 130\u201330 ms (r about "
    "0.1). It never compared the two in the same window, where both curves bump before IEDs + BTs (pages 2a and 3c). "
    "Here: fast power (upper sink row, 100\u2013220 Hz) and spikes in the same window, event by event inside each "
    "mouse; then which of the two carries the difference between IEDs and DSs, by removing the other inside each "
    "mouse (linear residual).", 7.5, size=6.0, color="#374151")
y += 0.62
F_.letter(fig, 0.5, y, "a", "Same-window correlation, every 100 ms window before the peak: fast power against the "
          "multi-unit count (left) and the sorted units (right), inside each mouse, by group. Is the drop at the end real? Page 6.",
          width=7.4)
y += 0.3
hs = [Line2D([], [], color=c, lw=1.4, marker="o", ms=2.5, label=n) for _, n, c in GRP]
hs += [Patch(color=E1C, alpha=0.55, label="E1, 500\u2013300 ms"), Patch(color="#e5e7eb", label="fast window")]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.5 / 8.5, 1 - y / 11), ncol=5, frameon=False, fontsize=5.4)
y += 0.22
for k, (key, ttl) in enumerate((("mua", "fast power vs multi-unit count"), ("cells", "fast power vs sorted units"))):
    ax = F_.axes_in(fig, 0.95 + k * 2.55, y + 0.15, 2.05, 1.55)
    shade(ax)
    for g, nm, col in GRP:
        ax.plot(FC["lag_t"], FC["same_%s_%s" % (key, g)], color=col, lw=1.1, marker="o", ms=2.2)
    ax.set_xlim(-2.0, 0)
    ax.set_ylim(0, 1)
    ax.set_title(ttl, fontsize=5.6, color=INK, weight="bold", pad=3)
    lab(ax, "center of the 100 ms window (s before the peak)", "r, same window, inside each mouse")
    clean(ax)
ax = F_.axes_in(fig, 6.25, y + 0.15, 1.75, 1.55)
pmr = FE["r_E1_per_mouse"]
for j, (g, nm, col) in enumerate(GRP):
    vals = list(pmr[g].items())
    xs = np.linspace(-0.15, 0.15, len(vals)) + j
    for x_, (l, v) in zip(xs, vals):
        ax.plot(x_, v, "o", ms=3.8, color=(MCOL[l] if l in MCOL else WTC))
ax.set_xticks([0, 1, 2])
ax.set_xticklabels(["WT DSs", "IED+ DSs", "IEDs + BTs"], fontsize=4.8)
ax.set_ylim(0, 1)
ax.set_title("each mouse, count vs fast at E1", fontsize=5.6, color=INK, weight="bold", pad=3)
lab(ax, "group (colors = IED+ mice, grey = WT)", "r inside the mouse")
clean(ax)
y += 0.15 + 1.55 + 0.6
F_.letter(fig, 0.5, y, "b", "Which one carries the difference? IEDs + BTs minus IED+ DSs inside each mouse (z), each "
          "measure as is and with the other removed. Dots = mice; bar = mean; d, mice higher, P (label shuffle "
          "inside each mouse, 20,000).", width=7.4)
y += 0.3
ROWS5 = [("fast_E1", "fast power, 500\u2013300 ms"), ("fast_E1_minus_mua", "  minus the spike count"),
         ("mua_E1", "spike count, 500\u2013300 ms"), ("mua_E1_minus_fast", "  minus the fast power"),
         ("fast_fw", "fast power, 130\u201330 ms"), ("mua_fw", "spike count, 130\u201330 ms"),
         ("fast_fw_minus_mua", "  fast power minus the spike count"),
         ("fast_fw_minus_cells", "  fast power minus the sorted units")]
ax = F_.axes_in(fig, 2.55, y + 0.05, 2.6, 1.9)
for i, (k, nm) in enumerate(ROWS5):
    r2, r1 = f2["diff"][k], f1["diff"][k]
    pm = r2["per_mouse"]
    ax.barh(i, np.mean(list(pm.values())), 0.6, color=("#f3d1de" if i >= 4 else "#e5e7eb"), lw=0)
    for l, v in pm.items():
        ax.plot(v, i, "o", ms=3.4, color=MCOL[l])
    put(fig, 0.5, y + 0.05 + (i + 0.5) * 1.9 / len(ROWS5) - 0.06, nm, 2.0, size=5.4,
        weight=("bold" if not nm.startswith("  ") else "normal"))
    put(fig, 5.3, y + 0.05 + (i + 0.5) * 1.9 / len(ROWS5) - 0.06,
        "d %+.2f \u00b7 %d/5 \u00b7 P %s   |   IEDs alone d %+.2f \u00b7 %d/5 \u00b7 P %s" % (
            r2["d"], r2["mice_up"], P(r2["p"]), r1["d"], r1["mice_up"], P(r1["p"])), 2.75, size=5.2,
        weight=("bold" if (r2["p"] < 0.05 and r2["mice_up"] == 5) else "normal"))
ax.axvline(0, color=FAINT, lw=0.7, ls=(0, (2, 2)))
ax.set_yticks([])
ax.set_ylim(len(ROWS5) - 0.5, -0.5)
lab(ax, "IEDs + BTs minus DSs, within-mouse z (higher before IEDs + BTs \u2192)", "")
clean(ax)
ax.spines["left"].set_visible(False)
fig.legend(handles=[Line2D([], [], marker="o", ls="none", ms=3.4, color=MCOL[l], label=l) for l in IEDP] +
           [Patch(color="#e5e7eb", label="mean of mice, 500\u2013300 ms"),
            Patch(color="#f3d1de", label="mean of mice, 130\u201330 ms")],
           loc="upper left", bbox_to_anchor=(2.55 / 8.5, 1 - (y + 2.3) / 11), ncol=7, frameon=False, fontsize=5.0,
           columnspacing=0.8, handletextpad=0.3)
y += 0.05 + 1.9 + 0.55
h_ = put(fig, 0.5, y, "How to read a row. Each row is one measure, taken from every event and z-scored inside its own mouse. "
         "The question each row asks: is this measure higher before IEDs + BTs than before DSs, in the same mice? "
         "Dots: for each IED+ mouse, its mean before IEDs + BTs minus its mean before its own DSs (0 = no difference); "
         "the bar is the mean of the five. On the right, d = the same difference over all events in pooled SDs "
         "(0.2 small, 0.5 medium); n/5 = mice in which it is higher before IEDs + BTs; P = how often a difference this "
         "large (the mean of the five mice's differences) turns up when the labels IED/BT and DS are shuffled inside "
         "each mouse (20,000 times), that is, if the measure had nothing to do with the type of event. \"Minus\" rows "
         "use what is left of the measure after removing, inside each mouse, the part a straight line on the other "
         "measure predicts: fast power with the spikes accounted for, or the spikes with fast power accounted for. If "
         "a row loses its difference when the other is removed, the two carried the same thing. IEDs alone: the same "
         "against IED+ DSs, IEDs only (151). These test average differences, not single events: calling single events "
         "is the AUC in panel c.", 7.5, size=5.6, color="#374151")
y += h_ + 0.14
mm2, mm1 = f2["models"], f1["models"]
put(fig, 0.5, y, "c  Added to current + fast (within-mouse AUC, the same folds; IEDs + BTs / IEDs alone)", 7.5, size=6.6,
    weight="bold")
y += 0.22
for k in ("current + fast", "current + fast + fast E1", "current + fast + fast E1 + MUA E1",
          "current + fast E1 (no late fast)", "current alone", "fast E1 alone", "fast 130-30 alone"):
    put(fig, 0.7, y, k.replace("fast E1", "fast 500\u2013300 ms").replace("MUA E1", "spike count 500\u2013300 ms")
        .replace("130-30", "130\u201330 ms").replace("(no late fast)", "(in place of the 130\u201330 ms fast)"), 3.6,
        size=5.5)
    put(fig, 4.4, y, "%.4f / %.4f   (%+.4f / %+.4f)" % (mm2[k]["auc"], mm1[k]["auc"], mm2[k]["gain_vs_cf"],
                                                      mm1[k]["gain_vs_cf"]), 3.0, size=5.5)
    y += 0.135
y += 0.07
d2 = f2["diff"]
put(fig, 0.5, y, "Reading it. Fast power and dentate firing are tightly coupled all along (r = %.2f with the count, %.2f "
    "with the units, IED+ DSs at 500\u2013300 ms; every mouse 0.36\u20130.75), so the early bump in fast power is the "
    "active dentate seen through the fast band: remove the spikes and it is gone (d %+.2f \u2192 %+.2f), while the "
    "spike count keeps about half of its lift without the fast power (d %+.2f, 5/5 mice, P 0.098). It adds nothing to current + fast. At "
    "130\u201330 ms it turns around: the spike count does not differ (d %+.2f), and the fast power that the spikes do "
    "not explain separates IEDs + BTs from DSs better than the raw fast power (d %+.2f \u2192 %+.2f; minus the units "
    "%+.2f; 5/5 mice, P %s). So the fast activity has two parts: one that rides on dentate firing, and one, just before "
    "the event, that does not. The second is the predictor, and it comes from somewhere other than more spikes." % (
        FE["r_E1"]["mua_E1_z"]["ds"], FE["r_E1"]["cells_E1_z"]["ds"], d2["fast_E1"]["d"], d2["fast_E1_minus_mua"]["d"],
        d2["mua_E1_minus_fast"]["d"], d2["mua_fw"]["d"], d2["fast_fw"]["d"], d2["fast_fw_minus_mua"]["d"],
        d2["fast_fw_minus_cells"]["d"], P(d2["fast_fw_minus_mua"]["p"])), 7.5, size=6.1, color=LUMP, weight="bold")
save(pdf, fig, "mua_p5")

# ================================================================================================================ p6
SD = json.load(open(os.path.join(DATA, "ki_same_window_drop.json")))
SM = np.load(os.path.join(TRD, "same_window_drop.npz"))
MT = SM["map_t"]


def PB(p):
    return "< 0.001" if p < 0.001 else F_.pnum(p)


fig, y = F_.page("Added 12-23 \u00b7 The drop is real: fast power starts to come apart from the spikes about 150 ms "
                 "before every kind of event, by the same amount; in the last 100 ms, and during the event, it comes "
                 "apart far more before IEDs + BTs", "THE ACTIVE DENTATE \u00b7 THE SAME-WINDOW r, CLOSE UP", 6)
y += 0.12
put(fig, 0.5, y, "Why. On page 5a the correlation between fast power and spikes, in the same window, falls in the last "
    "window before the peak. Is that more than noise, and is it special to IEDs + BTs? Here: 50 ms windows every 25 ms "
    "(finer than page 5), running past the peak; 95% intervals by resampling events inside each mouse (300 for the "
    "curves, 1,000 for the tests); and the drop measured on equal 100 ms windows against a reference window, "
    "400\u2013300 ms before (green), on the same events.", 7.5, size=6.0, color="#374151")
y += 0.62
F_.letter(fig, 0.5, y, "a", "Same-window r, fast power against the multi-unit count (left) and the sorted units "
          "(right), 50 ms windows, inside each mouse; band = 95% interval.", width=7.4)
y += 0.3
REFC = "#bfe3c6"
hs = [Line2D([], [], color=c, lw=1.4, label=n) for _, n, c in GRP]
hs += [Patch(color=REFC, label="reference, 400\u2013300 ms"), Patch(color="#e5e7eb", label="fast window, 130\u201330 ms"),
       Line2D([], [], color=INK, lw=0.7, ls=(0, (3, 2)), label="event peak")]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.5 / 8.5, 1 - y / 11), ncol=6, frameon=False, fontsize=5.2,
           columnspacing=1.0)
y += 0.22
for k, (key, ttl) in enumerate((("mua", "fast power vs multi-unit count"), ("cells", "fast power vs sorted units"))):
    for j, (xa, xb, w_, sub) in enumerate(((-2.0, 0.12, 2.0, "2 s before to 100 ms after"),
                                           (-0.6, 0.12, 1.45, "close up, last 600 ms"))):
        x0 = [0.95, 2.85, 4.6, 6.5][2 * k + j]
        ax = F_.axes_in(fig, x0, y + 0.15, 1.7 if j == 0 else 1.2, 1.6)
        ax.axvspan(-0.4, -0.3, color=REFC, alpha=0.8, lw=0, zorder=0)
        ax.axvspan(-0.13, -0.03, color="#e5e7eb", alpha=0.9, lw=0, zorder=0)
        ax.axvline(0, color=INK, lw=0.7, ls=(0, (3, 2)))
        for g, nm, col in GRP:
            ax.fill_between(MT, SM["map_%s_%s_lo" % (key, g)], SM["map_%s_%s_hi" % (key, g)], color=col, alpha=0.2, lw=0)
            ax.plot(MT, SM["map_%s_%s" % (key, g)], color=col, lw=1.1)
        ax.set_xlim(xa, xb)
        ax.set_ylim(-0.3, 1)
        ax.axhline(0, color=FAINT, lw=0.6)
        ax.set_title("%s\n%s" % (ttl, sub), fontsize=5.2, color=INK, weight="bold", pad=3, linespacing=1.3)
        lab(ax, "window center (s from the peak)", "r, same window, inside each mouse" if j == 0 else "", size=5.0)
        clean(ax, 4.7)
y += 0.15 + 1.6 + 0.6
F_.letter(fig, 0.5, y, "b", "The drop, on equal 100 ms windows: r at 400\u2013300 ms minus r in each later window, the "
          "same events (bar = all mice pooled inside each mouse, line = 95% interval, dots = each IED+ mouse).",
          width=7.4)
y += 0.3
WL = [("fw", "130\u201330 ms before"), ("last", "100\u20130 ms before"), ("event", "0\u2013100 ms after")]
for k, (key, ttl) in enumerate((("mua", "multi-unit count"), ("cells", "sorted units"))):
    ax = F_.axes_in(fig, 0.95 + k * 3.65, y + 0.45, 3.0, 1.75)
    for i, (w, wn) in enumerate(WL):
        for j, (g, gn, col) in enumerate(GRP):
            dd = SD["drop"]["%s|%s|%s" % (key, g, w)]
            x_ = i + (j - 1) * 0.27
            ax.bar(x_, dd["drop"], 0.24, color=col, alpha=0.85)
            ax.plot([x_, x_], [dd["lo"], dd["hi"]], color=INK, lw=0.8)
            if g != "wt":
                for l, v in SD["drop_per_mouse"]["%s|%s|%s" % (key, g, w)].items():
                    ax.plot(x_ + 0.06 * (IEDP.index(l) - 2), v, "o", ms=2.6, color=MCOL[l], mec="white", mew=0.3)
        tv = SD["tg_vs_ds"]["%s|%s" % (key, w)]
        ax.text(i, 0.98, "IEDs + BTs vs DSs:\n%+.2f, P %s" % (tv["diff"], PB(tv["p_boot"])), fontsize=4.6, ha="center",
                va="top", color="#4b5563", transform=ax.get_xaxis_transform())
    ax.axhline(0, color=FAINT, lw=0.6)
    ax.set_xticks(range(len(WL)))
    ax.set_xticklabels([wn for _, wn in WL], fontsize=4.9)
    ax.set_ylim(-0.25, 1.0)
    ax.set_title(ttl, fontsize=5.6, color=INK, weight="bold", pad=3)
    lab(ax, "window, compared with 400\u2013300 ms before", "drop in r (reference minus window)")
    clean(ax, 4.8)
fig.legend(handles=[Patch(color=c, alpha=0.85, label=n) for _, n, c in GRP] +
           [Line2D([], [], color=INK, lw=0.8, label="95% interval")] +
           [Line2D([], [], marker="o", ls="none", ms=2.8, color=MCOL[l], label=l) for l in IEDP],
           loc="upper left", bbox_to_anchor=(0.5 / 8.5, 1 - (y - 0.02) / 11), ncol=9, frameon=False, fontsize=5.0,
           columnspacing=0.8, handletextpad=0.3)
y += 0.45 + 1.75 + 0.5
h_ = put(fig, 0.5, y, "How to read the P values. Each bar asks: inside each mouse, do fast power and spikes go together less "
         "in this window than in the reference window (400\u2013300 ms before), on the same events? The drop is r in "
         "the reference minus r in the window (0 = just as coupled). The interval and the P (panel c) come from "
         "resampling the events inside each mouse 1,000 times; P = how often the resampled drop is 0 or below (two-"
         "sided). The text above each set of bars asks a second question: is the drop bigger before IEDs + BTs than "
         "before IED+ DSs? It is the difference of the two drops, with its P from the same resampling.", 7.5, size=5.6,
         color="#374151")
y += h_ + 0.16
put(fig, 0.5, y, "c  The numbers (r at 400\u2013300 ms \u2192 r in the window; drop, 95% interval, P by resampling)", 7.5,
    size=6.6, weight="bold")
y += 0.22
for key, kn in (("mua", "multi-unit count"), ("cells", "sorted units")):
    for g, gn, col in GRP:
        r0 = SD["r"]["%s|%s|ref" % (key, g)]["r"]
        cells_ = []
        for w, wn in WL:
            dd = SD["drop"]["%s|%s|%s" % (key, g, w)]
            cells_.append("%s %.2f (%+.2f, %+.2f to %+.2f, P %s)" % (
                wn.split(" ")[0], SD["r"]["%s|%s|%s" % (key, g, w)]["r"], dd["drop"], dd["lo"], dd["hi"],
                PB(dd["p_boot"])))
        put(fig, 0.5, y, "%s, %s" % (kn, gn), 1.9, size=5.2, weight="bold")
        put(fig, 2.4, y, "r %.2f \u2192   " % r0 + "   \u00b7   ".join(cells_), 5.6, size=5.0)
        y += 0.16
    y += 0.04
y += 0.08
tvm, tvc = SD["tg_vs_ds"]["mua|fw"], SD["tg_vs_ds"]["cells|last"]
put(fig, 0.5, y, "Reading it. Yes, the drop is real, and it has two parts. 1  About 150 ms before the peak fast power starts "
    "to come apart from the spikes before every kind of event, IED+ DSs, IEDs + BTs and WT DSs, by about the same "
    "amount (130\u201330 ms: drop %.2f before DSs, %.2f before IEDs + BTs; difference %+.2f, P %s). That is the window "
    "where the fast power beyond the spikes predicts IEDs (page 5b), so the IED difference is in how much is added, not "
    "in whether the coupling loosens. 2  In the last 100 ms, and above all during the event, the coupling breaks far "
    "more for IEDs + BTs (sorted units, last 100 ms: %+.2f more, P %s; during the event r falls to %.2f). The fast "
    "activity of an IED has a large part that the dentate's spikes do not account for." % (
        SD["drop"]["mua|ds|fw"]["drop"], SD["drop"]["mua|tg|fw"]["drop"], tvm["diff"], PB(tvm["p_boot"]),
        tvc["diff"], PB(tvc["p_boot"]), SD["r"]["cells|tg|event"]["r"]), 7.5, size=6.1, color=LUMP, weight="bold")
save(pdf, fig, "mua_p6")

# ================================================================================================================ p7
PE = json.load(open(os.path.join(DATA, "ki_peri_event.json")))
PC = np.load(os.path.join(TRD, "peri_event.npz"))
TP = PC["t"]
G4 = [("wt", "WT DSs (1,857)", WTC), ("ds", "IED+ DSs (1,677)", DSC), ("ied", "IEDs (151)", RED),
      ("bt", "BTs (174)", "#e08aa8")]
G3 = [("wt", "WT DSs", WTC), ("ds", "IED+ DSs", DSC), ("tg", "IEDs + BTs", LUMP)]
zm = (TP > -0.2 - 1e-9) & (TP < 0.1 + 1e-9)
fig, y = F_.page("Added 12-23 \u00b7 Around the peak, 200 ms before to 100 ms after: there is no silence after IEDs; "
                 "in the peak's own 25 ms, IEDs + BTs with the most fast power have the fewest sorted spikes",
                 "THE ACTIVE DENTATE \u00b7 THE PEAK, CLOSE UP", 7)
y += 0.12
put(fig, 0.5, y, "What the r on page 6 is. It is not fast power minus spikes. For one time bin, across the events of one "
    "mouse, it asks: do the events with more fast power also have more firing? r = 1: they rise and fall together "
    "event by event; 0: unrelated; below 0: the events with more fast power have less firing. Here the bins are single "
    "25 ms bins (the finest the saved traces hold), not the 50 ms sliding windows of page 6, which blur each point over "
    "\u00b125 ms and so make the drop seem to start earlier than it does. Time 0 = the event peak; the bin at 0 spans "
    "\u221212.5 to +12.5 ms.", 7.5, size=6.0, color="#374151")
y += 0.7
F_.letter(fig, 0.5, y, "a", "What happens on average: sorted units, multi-unit count (both against the session rate) and "
          "fast power, mean per 25 ms bin; band = 95% interval (events resampled inside each mouse).", width=7.4)
y += 0.3
hs = [Line2D([], [], color=c, lw=1.3, marker="o", ms=2.4, label=n) for _, n, c in G4]
hs += [Line2D([], [], color=INK, lw=0.7, ls=(0, (3, 2)), label="event peak"),
       Line2D([], [], color=FAINT, lw=0.7, ls=(0, (2, 2)), label="session rate")]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.5 / 8.5, 1 - y / 11), ncol=6, frameon=False, fontsize=5.3)
y += 0.22
for k, (nm, ttl, yl, lg) in enumerate((("units", "sorted units", "rate vs session rate (log scale)", True),
                                       ("count", "multi-unit count", "count vs session rate (log scale)", True),
                                       ("fast", "fast power (upper sink row)", "fast power vs median (log10)", False))):
    ax = F_.axes_in(fig, 0.95 + k * 2.5, y + 0.15, 1.95, 1.35)
    ax.axvline(0, color=INK, lw=0.7, ls=(0, (3, 2)))
    for g, gn, col in G4:
        ax.fill_between(TP[zm], PC["mean_%s_%s_lo" % (nm, g)][zm], PC["mean_%s_%s_hi" % (nm, g)][zm], color=col,
                        alpha=0.18, lw=0)
        ax.plot(TP[zm], PC["mean_%s_%s" % (nm, g)][zm], color=col, lw=1.1, marker="o", ms=1.8)
    if lg:
        ax.set_yscale("log", base=2)
        ax.axhline(1, color=FAINT, lw=0.7, ls=(0, (2, 2)))
    ax.set_xlim(-0.2, 0.1)
    ax.set_title(ttl, fontsize=5.6, color=INK, weight="bold", pad=3)
    lab(ax, "time from the peak (s)", yl, size=5.0)
    clean(ax, 4.8)
y += 0.15 + 1.35 + 0.55
F_.letter(fig, 0.5, y, "b", "Event by event, the same 25 ms bin: r of fast power with the sorted units (left) and with "
          "the multi-unit count (middle), inside each mouse, 95% interval; right, each mouse's r in the peak bin.",
          width=7.4)
y += 0.3
hs = [Line2D([], [], color=c, lw=1.3, marker="o", ms=2.4, label=n) for _, n, c in G3]
fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.5 / 8.5, 1 - y / 11), ncol=3, frameon=False, fontsize=5.3)
y += 0.22
for k, (nm, ttl) in enumerate((("units", "fast power vs sorted units"), ("count", "fast power vs multi-unit count"))):
    ax = F_.axes_in(fig, 0.95 + k * 2.5, y + 0.15, 1.95, 1.35)
    ax.axvline(0, color=INK, lw=0.7, ls=(0, (3, 2)))
    ax.axhline(0, color=FAINT, lw=0.6)
    for g, gn, col in G3:
        ax.fill_between(TP[zm], PC["r_%s_%s_lo" % (nm, g)][zm], PC["r_%s_%s_hi" % (nm, g)][zm], color=col, alpha=0.18,
                        lw=0)
        ax.plot(TP[zm], PC["r_%s_%s" % (nm, g)][zm], color=col, lw=1.1, marker="o", ms=1.8)
    ax.set_xlim(-0.2, 0.1)
    ax.set_ylim(-0.8, 1)
    ax.set_title(ttl, fontsize=5.6, color=INK, weight="bold", pad=3)
    lab(ax, "time from the peak (s)", "r, same 25 ms bin, inside each mouse", size=5.0)
    clean(ax, 4.8)
ax = F_.axes_in(fig, 5.95, y + 0.15, 1.95, 1.35)
pr = PE["per_mouse_r_peak"]
for j, (g, gn, col) in enumerate(G3):
    vals = list(pr[g].items())
    xs = np.linspace(-0.15, 0.15, len(vals)) + j
    for x_, (l, v) in zip(xs, vals):
        ax.plot(x_, v, "o", ms=3.6, color=(MCOL[l] if l in MCOL else WTC))
ax.axhline(0, color=FAINT, lw=0.6)
ax.set_xticks([0, 1, 2])
ax.set_xticklabels([gn for _, gn, _ in G3], fontsize=4.8)
ax.set_ylim(-0.8, 1)
ax.set_title("peak bin, fast vs units, each mouse", fontsize=5.6, color=INK, weight="bold", pad=3)
lab(ax, "group (colors = IED+ mice, grey = WT)", "r inside the mouse", size=5.0)
clean(ax, 4.8)
y += 0.15 + 1.35 + 0.55
F_.letter(fig, 0.5, y, "c", "For context, the sorted units from 300 ms before to 500 ms after (rate against the session "
          "rate, log scale): is there a pause after IEDs?", width=7.4)
y += 0.3
ax = F_.axes_in(fig, 0.95, y + 0.1, 3.6, 1.15)
wide = (TP > -0.3 - 1e-9)
ax.axvline(0, color=INK, lw=0.7, ls=(0, (3, 2)))
ax.axhline(1, color=FAINT, lw=0.7, ls=(0, (2, 2)))
for g, gn, col in G4:
    ax.fill_between(TP[wide], PC["mean_units_%s_lo" % g][wide], PC["mean_units_%s_hi" % g][wide], color=col, alpha=0.15,
                    lw=0)
    ax.plot(TP[wide], PC["mean_units_%s" % g][wide], color=col, lw=1.1, label=gn)
ax.set_yscale("log", base=2)
ax.set_xlim(-0.3, 0.5)
lab(ax, "time from the peak (s)", "units vs session rate (log scale)", size=5.0)
clean(ax, 4.8)
ax.legend(fontsize=4.8, frameon=False, loc="upper right")
po = PE["post"]
put(fig, 4.85, y + 0.1, "Rate against the session rate, 300\u2013200 ms before \u2192 mean 50\u2013500 ms after "
    "(lowest bin):\nWT DSs %.2f \u2192 %.2f (%.2f)\nIED+ DSs %.2f \u2192 %.2f (%.2f)\nIEDs %.2f \u2192 %.2f (%.2f)\n"
    "BTs %.2f \u2192 %.2f (%.2f)\nAfter every kind of event the units stay above their session rate; no bin after the "
    "peak falls below it." % tuple(v for g in ("wt", "ds", "ied", "bt") for v in (po[g]["pre_300_200"],
                                                                               po[g]["post_mean_50_500"],
                                                                               po[g]["post_min"])),
    3.15, size=5.4, color="#374151")
y += 0.1 + 1.15 + 0.45
rt = PC["r_units_tg"]
j0 = int(np.argmin(np.abs(TP)))
put(fig, 0.5, y, "Reading it. 1  Before the event the coupling is the same for IEDs + BTs and IED+ DSs (r about 0.6 to "
    "0.7 in every bin): that is the point, the coupling does not differ; what differs (page 5b) is the extra fast power "
    "on top of it. 2  The fall is confined to the peak's own 25 ms bin: r with the units is %.2f, %.2f and %.2f in the "
    "bins at \u221250, \u221225 and 0 ms, and %.2f 25 ms after; below zero in all five mice (%.2f to %.2f), while IED+ "
    "and WT DSs stay positive. 3  It is not a silence: on average every group fires about eight times its session rate "
    "in that bin, and after IEDs the units stay above their session rate for the next 500 ms; at 25 ms resolution there "
    "is no pause. 4  So in the peak bin of an IED or BT, the events with the most fast power show the fewest sorted "
    "spikes, while the multi-unit count still rises with the fast power (r %.2f). That pattern fits spikes being lost "
    "to sorting inside the largest IEDs (overlapping, distorted waveforms) as well as a true brief local silence; "
    "these traces cannot tell the two apart. Settling it needs the raw signal at 1\u20135 ms resolution around each "
    "peak." % (rt[j0 - 2], rt[j0 - 1], rt[j0], rt[j0 + 1], min(pr["tg"].values()), max(pr["tg"].values()),
               PC["r_count_tg"][j0]), 7.5, size=6.0, color=LUMP, weight="bold")
save(pdf, fig, "mua_p7")

# ================================================================================================================ p8
PD = json.load(open(os.path.join(DATA, "ki_peak_decoupling.json")))
pu, pc = PD["units"], PD["count"]


def PS(p):
    return "< 0.001" if p < 0.001 else F_.pnum(p)


fig, y = F_.page("Added 12-23 \u00b7 Within the IED, fast oscillations are significantly less coupled to dentate firing "
                 "than during DSs; before the event the coupling is the same", "THE ACTIVE DENTATE \u00b7 THE "
                 "DECOUPLING AT THE PEAK (STANDALONE FIGURE)", 8)
y += 0.15
F_.embed_png(fig, 0.5, y, 7.5, 7.5 * 3.85 / 7.2,
             os.path.join(OUT, "IED_Peak_Decoupling.png"))
y += 7.5 * 3.85 / 7.2 + 0.25
tt = np.array(PD["t"])


def sig_bins(d):
    return ", ".join(("%+d ms" % round(1000 * t)).replace("+0 ms", "0 ms") for t, p in zip(tt, d["p"]) if p < 0.01)


rows = [
    ("What is compared", "For each 25 ms bin, inside each IED+ mouse: do the events with more upper-blade fast power "
     "(100\u2013220 Hz) also have more dentate firing? That is r (1 = together, 0 = unrelated, below 0 = more fast "
     "power with less firing). The P asks whether r differs between IEDs + BTs and IED+ DSs: the IED/BT and DS labels "
     "are shuffled inside each mouse 5,000 times and r is recomputed for both groups."),
    ("At the peak", "Sorted units: r %.2f within IEDs + BTs against %.2f within IED+ DSs (difference %+.2f, P %s); "
     "below zero in all five mice. Multi-unit count, which does not depend on spike sorting: %.2f against %.2f "
     "(difference %+.2f, P %s)." % (pu["peak"]["r_tg"], pu["peak"]["r_ds"], pu["peak"]["diff"], PS(pu["peak"]["p"]),
                                     pc["peak"]["r_tg"], pc["peak"]["r_ds"], pc["peak"]["diff"],
                                     PS(pc["peak"]["p"]))),
    ("How long", "Bins with P < 0.01: sorted units %s; multi-unit count %s. From 200 to 50 ms before the peak the "
     "coupling is the same for IEDs + BTs and DSs (one bin, 150 ms before, is lower for IEDs + BTs). So: within the IED, "
     "not around it." % (sig_bins(pu), sig_bins(pc))),
    ("Caveat", "The sorted units' reversal is larger than the multi-unit drop; part of it may be spikes lost to sorting "
     "inside the most synchronous IEDs (the multi-unit count sees about twice the firing in IEDs that the units do, "
     "page 7). The multi-unit result does not depend on sorting. A true brief silence is not ruled out; settling it "
     "needs the raw signal at 1\u20135 ms. Exploratory, P uncorrected; P from shuffling events inside each mouse, with "
     "five mice as the mouse-level support."),
]
for head, body in rows:
    put(fig, 0.5, y, head, 1.4, size=6.2, weight="bold")
    h = put(fig, 1.95, y, body, 6.05, size=6.0, color="#374151")
    y += max(h, 0.14) + 0.12
y += 0.05
put(fig, 0.5, y, "For the narrative: within the IED, fast oscillations are significantly less coupled to dentate firing "
    "than during DSs (multi-unit activity, r %.2f vs %.2f; sorted units, %.2f vs %.2f, below zero in all five IED+ mice; both P %s), "
    "while before the event the coupling is the same." % (pc["peak"]["r_tg"], pc["peak"]["r_ds"], pu["peak"]["r_tg"],
                                                          pu["peak"]["r_ds"], PS(max(pc["peak"]["p"], pu["peak"]["p"]))),
    7.5, size=6.4, color=LUMP, weight="bold")
save(pdf, fig, "mua_p8")

# ================================================================================================================ p9
IO = json.load(open(os.path.join(DATA, "ki_io_units.json")))
Bb = IO["B"]
EP = json.load(open(os.path.join(DATA, "ki_e1_pooled.json")))
fig, y = F_.page("Added 12-23 \u00b7 Page 2a with pooled P values: at 500\u2013300 ms IEDs + BTs carry more spikes than "
                 "IED+ DSs and than WT DSs, on all, upper and lower contacts",
                 "THE ACTIVE DENTATE \u00b7 THE TIME COURSE, DRESSED", 9)
y += 0.1
F_.embed_png(fig, 0.5, y, 7.5, 7.5 * 4.0 / 8.0, os.path.join(OUT, "IED_MUA_TimeCourse.png"))
y += 7.5 * 4.0 / 8.0 + 0.15
put(fig, 0.5, y, "What the P values compare. The test is the curve as drawn: every event of a group pooled, mice together. "
    "Each event gets one number, its mean multi-unit count against its recording's session rate over 500\u2013300 ms; the "
    "statistic is log2 of one group's mean minus the other's; P = event labels shuffled across the pooled events (20,000). "
    "Blue against grey (not drawn): all contacts \u00d7%.2f, P %s; upper \u00d7%.2f, P %s; lower \u00d7%.2f, P %s.\n\n"
    "What pooling assumes. Pooling treats each event as independent, so a mouse with many events weighs more and "
    "differences between mice count as differences between groups. Asked within each mouse instead, red against blue "
    "holds (all P %s, 4/5 mice; upper P %s; lower P %s). Asked with one value per mouse, red against grey does not "
    "(P %s, %s, %s): the mice spread widely, and m3 and m5 sit with the lowest WT mice." % (
        EP["all"]["ds_vs_wt"]["ratio"], P(EP["all"]["ds_vs_wt"]["p_perm"]), EP["up"]["ds_vs_wt"]["ratio"],
        P(EP["up"]["ds_vs_wt"]["p_perm"]), EP["lo"]["ds_vs_wt"]["ratio"], P(EP["lo"]["ds_vs_wt"]["p_perm"]),
        F_.pnum(Bb["all"]["tg_vs_ds"]["p"]), F_.pnum(Bb["up"]["tg_vs_ds"]["p"]), F_.pnum(Bb["lo"]["tg_vs_ds"]["p"]),
        F_.pnum(Bb["all"]["tg_vs_wt"]["p_perm"]), F_.pnum(Bb["up"]["tg_vs_wt"]["p_perm"]),
        F_.pnum(Bb["lo"]["tg_vs_wt"]["p_perm"])), 7.5, size=6.0, color="#374151")
save(pdf, fig, "mua_p9")

# ================================================================================================================ p10
A_ = IO["A"]
CTLM = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
WTSH = dict(zip(CTLM, ["#6b7280", "#9ca3af", "#4b5563", "#a1a1aa", "#71717a", "#8a919e", "#c4c7cc"]))


def colm(l):
    return MCOL.get(l, WTSH.get(l, WTC))


fig, y = F_.page("Added 12-23 \u00b7 Input/output with firing: at the same DS2 sink, every IED+ mouse makes more fast "
                 "power, but only three make more spikes; inside IEDs + BTs the spike count rises above the DS line in "
                 "all five mice", "THE ACTIVE DENTATE \u00b7 THE CIRCUIT WITH UNITS AND MULTI-UNIT ACTIVITY", 10)
y += 0.12
put(fig, 0.5, y, "The question. The circuit figure (Final Answer v6, page 3) showed that at the same DS2 sink every IED+ "
    "mouse makes more fast power than any WT mouse. Does that hold for firing? Same method, DSs only: for each mouse, "
    "firing in the event (the three 25 ms bins around the peak, \u221237.5 to +37.5 ms, against the session rate, log2) "
    "against the upper sink (\u00d7 the recording's own noise), a least-squares line, read at the WT median sink and "
    "expressed against the median WT mouse. Then, for IEDs + BTs: how far above its own mouse's DS line each event sits.",
    7.5, size=6.0, color="#374151")
y += 0.75
F_.letter(fig, 0.5, y, "a", "Each mouse's DSs: the multi-unit count in the event against the upper sink (its own line); "
          "dashed = WT median upper sink.", width=4.2)
F_.letter(fig, 5.1, y, "b", "Each mouse read at the dashed line, \u00d7 the median WT mouse.", width=2.9)
y += 0.2
k_m = "up_in|mua_pk"
ax = F_.axes_in(fig, 0.95, y, 3.6, 2.2)
for l in CTLM + IEDP:
    fb = A_[k_m]["fits"][l]
    gx_ = np.exp(np.linspace(np.log(max(fb["x5"], 0.6)), np.log(fb["x95"]), 40))
    ax.plot(gx_, np.polyval(fb["b"], gx_), color=colm(l), lw=(2.0 if l in IEDP else 1.2))
    ax.text(gx_[-1] * 1.03, np.polyval(fb["b"], gx_[-1]), l, fontsize=4.8, color=colm(l), va="center")
ax.axvline(A_[k_m]["xref"], color=INK, lw=0.6, ls=(0, (3, 2)))
ax.set_xscale("log")
ax.set_xticks([2, 5, 10, 20])
ax.set_xticklabels(["2", "5", "10", "20"])
ax.xaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
lab(ax, "upper DS2 sink (\u00d7 the recording's own noise)", "multi-unit count in the event\n(log2 vs session rate)")
clean(ax)
ax.legend(handles=[Line2D([], [], color=WTC, lw=1.2, label="WT mouse (7)")] +
          [Line2D([], [], color=MCOL[l], lw=2.0, label=l) for l in IEDP], fontsize=4.8, frameon=False,
          loc="upper left", ncol=2)
ax = F_.axes_in(fig, 5.45, y, 2.55, 2.2)
OUTS = [("up_in|up_hf", "fast power\n(the circuit)", 10), ("up_in|mua_pk", "multi-unit\ncount", 2),
        ("up_in|units_pk", "sorted\nunits", 2)]
for j, (k_, nm, base) in enumerate(OUTS):
    G_ = A_[k_]["gain"]
    for i, l in enumerate(CTLM):
        ax.plot(j - 0.18 + 0.02 * (i - 3), base ** G_[l], "o", ms=3.2, color=WTC)
    for i, l in enumerate(IEDP):
        ax.plot(j + 0.18 + 0.025 * (i - 2), base ** G_[l], "o", ms=3.6, color=MCOL[l])
    ax.text(j, 9.5, "P %s\n%d/5 above\nevery WT" % (F_.pnum(A_[k_]["p_perm"]), A_[k_]["n_ied_above_all_wt"]),
            fontsize=4.6, ha="center", va="top", color="#4b5563")
ax.axhline(1, color=FAINT, lw=0.6, ls=(0, (2, 2)))
ax.set_yscale("log", base=2)
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda t_, _p: "\u00d7%g" % t_))
ax.set_ylim(0.4, 10)
ax.set_xticks(range(3))
ax.set_xticklabels([nm for _, nm, _ in OUTS], fontsize=5.0)
ax.set_xlim(-0.5, 2.5)
lab(ax, "output (grey = WT left, colors = IED+ right)", "at the WT median sink,\n\u00d7 the median WT mouse")
clean(ax, 4.8)
y += 2.2 + 0.6
F_.letter(fig, 0.5, y, "c", "Inside each IED+ mouse: IEDs + BTs (filled) and IEDs alone (open) against that mouse's DS "
          "line, the mean distance above it (at each event's own sink). P = sign flips over the 5 mice (smallest "
          "possible 0.0625).", width=7.4)
y += 0.3
ax = F_.axes_in(fig, 0.95, y + 0.05, 4.0, 1.7)
for j, (k_, nm, base) in enumerate(OUTS):
    for tk, mk in (("tg", "o"), ("ied", "o")):
        rr = A_[k_]["resid"][tk]
        for i, l in enumerate(IEDP):
            v = base ** rr["per_mouse"][l]
            ax.plot(j + (-0.15 if tk == "tg" else 0.15) + 0.03 * (i - 2), v, mk, ms=3.6, color=MCOL[l],
                    mfc=(MCOL[l] if tk == "tg" else "white"))
        ax.text(j + (-0.15 if tk == "tg" else 0.15), 0.135, "%d/5\nP %s" % (rr["up"], F_.pnum(rr["p"])), fontsize=4.5,
                ha="center", color="#4b5563")
ax.axhline(1, color=FAINT, lw=0.6, ls=(0, (2, 2)))
ax.set_yscale("log", base=2)
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda t_, _p: "\u00d7%g" % t_))
ax.set_ylim(0.125, 256)
ax.set_xticks(range(3))
ax.set_xticklabels(["fast power", "multi-unit count", "sorted units"], fontsize=5.2)
lab(ax, "output", "IED or BT against its mouse's DS line\n(\u00d7, at the same sink)")
clean(ax, 4.8)
ax.legend(handles=[Line2D([], [], marker="o", ls="none", ms=3.6, color=INK, label="IEDs + BTs"),
                   Line2D([], [], marker="o", ls="none", ms=3.6, color=INK, mfc="white", label="IEDs alone")] +
          [Line2D([], [], marker="o", ls="none", ms=3.4, color=MCOL[l], label=l) for l in IEDP],
          fontsize=4.8, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=7)
au, am, af = A_["up_in|units_pk"], A_["up_in|mua_pk"], A_["up_in|up_hf"]
put(fig, 5.25, y + 0.05, "Lower sink instead of upper: the same (multi-unit P %s, units P %s, fast P %s). Slopes do "
    "not differ by group (multi-unit P %s; the lift is a shift of the whole line, not a steeper one).\n\nThe three mice whose spike count is lifted (m13, m28, m34) are the "
    "same three whose dentate does not quiet before DSs (page 4); m3 and m5 behave like WT on both." % (
        F_.pnum(A_["lo_in|mua_pk"]["p_perm"]), F_.pnum(A_["lo_in|units_pk"]["p_perm"]),
        F_.pnum(A_["lo_in|lo_hf"]["p_perm"]), F_.pnum(am["slope_p_mw"])), 2.75, size=5.5, color="#374151")
y += 0.05 + 1.7 + 0.45
put(fig, 0.5, y, "Reading it. For DSs, the input/output lift that is universal is in the fast power: at the WT median sink "
    "every IED+ mouse sits above every WT mouse (\u00d7%.1f to \u00d7%.1f, P %s). The multi-unit count is lifted in "
    "three IED+ mice (\u00d7%.1f to \u00d7%.1f; P %s as a group) and the sorted units in one (P %s). So more fast power "
    "for the same current is not simply more spikes. Inside IEDs + BTs, at their own sink, the spike count sits above "
    "the mouse's DS line in all five mice (\u00d7%.2f on average) and the fast power far more (\u00d7%.0f); the sorted "
    "units do not rise (1/5), consistent with spikes lost to sorting in IEDs (page 7). Multi-unit counts are against each "
    "recording's own session rate; mice with a low baseline (m28) can show a large ratio." % (
        min(10 ** af["gain"][l] for l in IEDP), max(10 ** af["gain"][l] for l in IEDP), F_.pnum(af["p_perm"]),
        min(2 ** am["gain"][l] for l in ("m13", "m28", "m34")), max(2 ** am["gain"][l] for l in ("m13", "m28", "m34")),
        F_.pnum(am["p_perm"]), F_.pnum(au["p_perm"]), 2 ** am["resid"]["tg"]["mean"], 10 ** af["resid"]["tg"]["mean"]),
    7.5, size=6.1, color=LUMP, weight="bold")
save(pdf, fig, "mua_p10")
pdf.close()
print("written")
