"""THE DENTATE'S FIRING BEFORE THE EVENT, POOLED (12-22): the report for ki13_pooled_compute.py.

  python ki14_pooled_report.py -> Menus, etc/IED_State_121826/IED_Firing_Before_Pooled.pdf, png/pool_p*.png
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
os.makedirs(PNG, exist_ok=True)
J = json.load(open(os.path.join(DATA, "ki_pooled.json")))
C = np.load(os.path.join(TRD, "pooled_curves.npz"))
T, FR = C["t"], C["fr"]
plt.rcParams.update({"font.family": "Arial", "axes.linewidth": 0.5, "xtick.major.width": 0.5, "ytick.major.width": 0.5,
                     "xtick.major.size": 2.0, "ytick.major.size": 2.0, "pdf.fonttype": 42})
F_.FOOTER = ("The dentate's firing before the event, pooled \u00b7 7 WT and 5 IED+ recordings \u00b7 events pooled, "
             "spike level \u00b7 exploratory, P values uncorrected \u00b7 2026-12-22")
INK, SOFT, FAINT = F_.INK, F_.SOFT, "#b9bec7"
WT_C, DS_C, IED_C, LUMP_C = "#8a8f98", "#2f6db5", "#d62728", "#b2245a"
VER = {"v1": {"tg": "IEDs", "col": IED_C, "long": "IEDs alone", "cap": "IEDs alone"},
       "v2": {"tg": "IEDs + BTs", "col": LUMP_C, "long": "IEDs and BTs lumped", "cap": "IEDs and BTs lumped"}}
SETC = {"all": "All events", "big": "Both sinks big (page 5 a of What sets up an IED, upper right)"}
SETW = {"all": "all events", "big": "both sinks big (page 5 a of What sets up an IED, upper right)"}
PAIRW = {"tg-ds": "%s vs IED+ DSs", "ds-wt": "IED+ DSs vs WT DSs", "tg-wt": "%s vs WT DSs"}
K8 = np.ones(8) / 8


def put(fig, x, y, txt, w, size=6.0, color=INK, weight="normal"):
    return F_.put(fig, x, y, txt, w, size=size, color=color, weight=weight)


def clean(ax, size=5.0):
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    for s_ in ("left", "bottom"):
        ax.spines[s_].set_color("#6b7280")
    ax.tick_params(labelsize=size, color="#6b7280", labelcolor="#4b5563")


def P(p):
    return F_.pnum(p)


def save(pdf, fig, name):
    pdf.savefig(fig, dpi=300)
    fig.savefig(os.path.join(PNG, name + ".png"), dpi=170)
    plt.close(fig)


def gcol(g, ver):
    return {"wt": WT_C, "ds": DS_C, "tg": VER[ver]["col"]}[g]


def gname(g, ver, short=False):
    return {"wt": "WT DSs", "ds": "IED+ DSs", "tg": VER[ver]["tg"]}[g]


def pairname(pr, ver):
    return PAIRW[pr] % VER[ver]["tg"] if "%s" in PAIRW[pr] else PAIRW[pr]


def sig_put(fig, x, y, txt, p, w=2.0, size=5.0):
    put(fig, x, y, txt, w, size=size, color=(IED_C if p < 0.05 else "#6b7280"), weight=("bold" if p < 0.05 else "normal"))


pdf = PdfPages(os.path.join(OUT, "IED_Firing_Before_Pooled.pdf"))
A1, A2 = J["v1|all"], J["v2|all"]
B1, B2 = J["v1|big"], J["v2|big"]


def cl_best(R, pr, lo=-3.1, hi=0.0):
    cl = [c for c in R["clusters"][pr] if c["from"] >= lo - 1e-9 and c["to"] <= hi + 1e-9]
    return min(cl, key=lambda c: c["p"]) if cl else None


# =========================================================================================================== p1
fig, y = F_.page("The dentate's firing before an event, every event pooled: WT and IED+ DSs differ in shape; the ups and "
                 "downs before IEDs are sampling; a 6\u20137 Hz firing rhythm runs before every event, strongest in "
                 "the IED+ mice",
                 "THE DENTATE'S FIRING BEFORE THE EVENT \u00b7 POOLED", 1)
y += 0.15
put(fig, 0.5, y, "What this is. Page 4c a of What sets up an IED (version 5) plots the dentate's units over the 3 s before "
    "an event: the mean of each mouse, then the mean of the mice. Here the same traces are analyzed with every event "
    "pooled, one event one sample, as asked. Three groups: DSs of the 7 WT mice, DSs of the 5 IED+ mice, and the IED+ "
    "mice's IEDs (version 1, pages 2\u20133) or IEDs and BTs lumped (version 2, pages 4\u20135). Each set is run on all "
    "events and on events with both sinks big.", 7.5, size=6.2, color="#374151")
y += 0.72
rows = [
    ("1  How do the three time courses differ, and where?",
     "Cluster permutation test on the pooled traces (pages 2, 4): a t-test at every 25 ms bin, runs of |t| > 2 scored "
     "together, compared with the biggest run in 2,000 shuffles of the group labels, which allows for having tested every "
     "bin. Before WT DSs the firing sits higher from 3 to %.1f s before than before IED+ DSs (P %s). WT DSs show the "
     "early bump (3 to 2 s above 2 to 0.8 s: %+.3f log2, against %+.3f for IED+ DSs, P %s). The final rise starts "
     "%.2f s before WT DSs and %.2f s before IED+ DSs (P %s), and is bigger in IED+ DSs (P %s)." % (
         -cl_best(A1, "ds-wt")["to"], P(cl_best(A1, "ds-wt")["p"]), A1["shape"]["bump"]["mean"]["wt"],
         A1["shape"]["bump"]["mean"]["ds"], P(A1["shape"]["bump"]["ds-wt"]["p"]), -A1["onset"]["wt"]["t0"],
         -A1["onset"]["ds"]["t0"], P(A1["onset_diff"]["ds-wt"]["p"]), P(A1["shape"]["rise"]["ds-wt"]["p"]))),
    ("2  Is the up-and-down before IEDs (2 to 0.8 s) variability or a rhythm?",
     "The up-and-down of the mean curve is sampling. Means of %d IED+ DSs drawn with the IEDs' mix of mice wiggle as "
     "much (the IEDs' wiggle %.3f; draws: median %.3f, 95th percentile %.3f; P %s), and no rhythm is locked to the "
     "event: the IEDs' phases line up across events no more than in those draws at any frequency from 1.7 to 10 Hz "
     "(P %s). Inside single events there is a rhythm, before every kind of event: the firing's spectrum peaks near "
     "6\u20137 Hz and its autocorrelation has a second peak at about 150 ms. It is stronger in the IED+ dentate than in "
     "WT (rhythm index, IED+ DSs %.3f against WT DSs %.3f, P %s). Before IEDs it is %.3f, against %.3f for DSs with "
     "the IEDs' mix of mice (P %s)." % (
         A1["n"]["tg"], A1["wiggle"]["tg"], A1["wiggle_null"]["median"], A1["wiggle_null"]["p95"],
         P(A1["wiggle_null"]["p"]), P(A1["itc"]["p_max_2_10"]), A1["shape"]["rhythm"]["mean"]["ds"],
         A1["shape"]["rhythm"]["mean"]["wt"], P(A1["shape"]["rhythm"]["ds-wt"]["p"]), A1["matched"]["rhythm"]["tg"],
         A1["matched"]["rhythm"]["ds_matched"], P(A1["matched"]["rhythm"]["p"]))),
    ("3  With the BTs lumped in (%d events), does the picture change?" % A2["n"]["tg"],
     "The wiggle goes away (%.3f, smaller than the median of as many IED+ DSs, %.3f), as sampling predicts. What "
     "remains is a rise: firing is higher before IEDs + BTs than before IED+ DSs from %.2f to %.2f s before (cluster P %s); "
     "against DSs with the same mix of mice, the 2 to 0.8 s window is higher (P %s), more of the firing's structure "
     "sits at 6\u201310 Hz (P %s) and the rhythm index is %.3f against %.3f (P %s; where both sinks are big, P %s). The rise starts %.2f s before, earlier than IED+ DSs' (pooled P %s) but not earlier than DSs "
     "with the same mix of mice (%.2f s before, P %s)." % (
         A2["wiggle"]["tg"], A2["wiggle_null"]["median"], -cl_best(A2, "tg-ds")["from"], -cl_best(A2, "tg-ds")["to"],
         P(cl_best(A2, "tg-ds")["p"]), P(A2["matched"]["middle"]["p"]), P(A2["matched"]["share 6-10 Hz"]["p"]),
         A2["matched"]["rhythm"]["tg"], A2["matched"]["rhythm"]["ds_matched"], P(A2["matched"]["rhythm"]["p"]),
         P(B2["matched"]["rhythm"]["p"]),
         -A2["onset"]["tg"]["t0"], P(A2["onset_diff"]["tg-ds"]["p"]), -A2["matched"]["onset"]["ds_matched"],
         P(A2["matched"]["onset"]["p"]))),
    ("4  What pooling does to the comparisons",
     "Pooled, a mouse with more events weighs more, and the IEDs come from a different mix of mice than the DSs (m5 has "
     "%d of the %s IED+ DSs but %d of the %d IEDs). Some pooled IED-vs-DS differences are that mix: the IEDs' Fano "
     "factor is lower than IED+ DSs' pooled (P %s) but not against DSs with the same mix (P %s). So every IED-vs-DS "
     "result here is also given against DSs with the IEDs' mix of mice. WT against IED+ cannot be matched this way; "
     "their pooled P values treat %s events from 12 mice as independent, so they are smaller than a test of the mice "
     "would give (page 4e of version 5, one value per mouse: the 2 to 1 s firing rate does not differ, P 0.84)." % (
         A1["n_by_mouse"]["ds"]["m5"], "{:,}".format(A1["n"]["ds"]), A1["n_by_mouse"]["tg"].get("m5", 0), A1["n"]["tg"],
         P(A1["shape"]["fano"]["tg-ds"]["p"]), P(A1["matched"]["fano"]["p"]),
         "{:,}".format(A1["n"]["wt"] + A1["n"]["ds"]))),
]
for head, body in rows:
    h = put(fig, 0.5, y, head, 7.5, size=7.0, weight="bold")
    h2 = put(fig, 0.5, y + h + 0.06, body, 7.5, size=6.2, color="#374151")
    y += h + h2 + 0.24
y += 0.05
put(fig, 0.5, y, "In short", 7.5, size=7.0, weight="bold", color=IED_C)
y += 0.2
put(fig, 0.5, y, "The IED+ dentate's DSs come out of lower firing than WT DSs over the 3 to 1.3 s before and lack the WT "
    "early bump. The ups and downs of the mean curve before IEDs are what %d events give, not a rhythm locked to the "
    "event. Inside each event the dentate fires on a 6\u20137 Hz rhythm before every kind of event, stronger in the "
    "IED+ mice than in WT; before IEDs + BTs it leans stronger again than before DSs of the same mice (P %s; P %s "
    "where both sinks are big). Adding the BTs also leaves a plain difference in level: the IED+ dentate fires more "
    "over the last second before an IED or BT than before its own DSs; the earlier start of that rise comes from which "
    "mice the IEDs and BTs come from." % (A1["n"]["tg"], P(A2["matched"]["rhythm"]["p"]),
                                          P(B2["matched"]["rhythm"]["p"])), 7.5, size=6.4, color=IED_C, weight="bold")
y += 0.95
put(fig, 0.5, y, "Terms. Firing: all dentate units of a recording pooled, 25 ms bins, log2 of the rate against the "
    "session's rate (0 = the session's rate); the curves are smoothed over 200 ms, as on page 4c a. Window means: early "
    "3 to 2 s, middle 2 to 0.8 s, late 0.8 to 0.15 s before the peak; the early bump = early minus middle; the late "
    "rise = late minus middle. Start of the rise: the best flat-then-straight-rise fit to the group's mean curve, from 2 "
    "to 0.15 s; its 95% interval from 2,000 resamplings of the events. Wiggle: how much the mean curve goes up and down "
    "over 2 to 0.8 s (the SD of the 200 ms-smoothed mean minus the 600 ms-smoothed mean). Spectrum: each event's bin "
    "counts over 2 to 0.8 s (48 bins), divided by what firing with no structure (Poisson) gives, so 1 = no structure; "
    "a rhythm makes a peak. Rhythm index: the autocorrelation of the bin counts at 125\u2013175 ms minus at "
    "75\u2013100 ms (its second peak over the dip before it; 0 = no rhythm). Phase consistency (ITC): 0 = phases random across events, 1 = all aligned. Mix-matched DSs: "
    "2,000 draws of IED+ DSs, as many from each mouse as the IEDs (or IEDs + BTs) have. Event-level tests: Welch's "
    "t-test.", 7.5, size=5.6, color=SOFT)
save(pdf, fig, "pool_p1")


# =========================================================================================================== time
def page_time(ver, num):
    R_all = J["%s|all" % ver]
    tgw = VER[ver]["tg"]
    c = cl_best(R_all, "tg-ds")
    head = ("before %s and IED+ DSs the firing does not separate" % tgw) if (c is None or c["p"] >= 0.05) else \
        ("before %s the firing rises above IED+ DSs from %.1f to %.1f s before" % (tgw, -c["from"], -c["to"]))
    fig, y = F_.page("%s \u00b7 The time course, pooled: WT DSs ride higher firing than IED+ DSs from 3 to 1.3 s before; "
                     "%s" % (VER[ver]["cap"], head),
                     "THE DENTATE'S FIRING BEFORE THE EVENT \u00b7 VERSION %s, %s" % (ver[1], VER[ver]["long"].upper()), num)
    y += 0.2
    for k, sn in enumerate(("all", "big")):
        R = J["%s|%s" % (ver, sn)]
        key = "%s|%s" % (ver, sn)
        F_.letter(fig, 0.5, y, "ab"[k], "%s: pooled mean \u00b1 1 SE (%s WT DSs, %s IED+ DSs, %d %s); below, where each "
                  "pair differs (cluster permutation)." % (SETC[sn], "{:,}".format(R["n"]["wt"]),
                                                           "{:,}".format(R["n"]["ds"]), R["n"]["tg"], tgw), width=7.4)
        y += 0.32
        ax = F_.axes_in(fig, 1.35, y, 6.5, 2.0)
        for g in ("wt", "ds", "tg"):
            m, se = C["%s|mean|%s" % (key, g)], C["%s|se|%s" % (key, g)]
            ax.fill_between(T, m - se, m + se, color=gcol(g, ver), alpha=0.16, lw=0)
            ax.plot(T, m, color=gcol(g, ver), lw=1.6, label="before " + gname(g, ver))
        ax.axhline(0, color=FAINT, lw=0.5, ls=(0, (2, 2)))
        for x_ in (-2.0, -0.8):
            ax.axvline(x_, color=FAINT, lw=0.5, ls=(0, (1, 2)))
        ax.text(-2.5, 0.97, "early", transform=ax.get_xaxis_transform(), fontsize=4.8, color=SOFT, ha="center", va="top")
        ax.text(-1.4, 0.97, "middle", transform=ax.get_xaxis_transform(), fontsize=4.8, color=SOFT, ha="center", va="top")
        ax.text(-0.45, 0.97, "late", transform=ax.get_xaxis_transform(), fontsize=4.8, color=SOFT, ha="center", va="top")
        for g in ("wt", "ds", "tg"):
            t0 = R["onset"][g]["t0"]
            ax.plot([t0], [ax.get_ylim()[0] if False else -0.33], marker="^", ms=4, color=gcol(g, ver), clip_on=False)
        ax.set_xlim(-3, -0.05)
        ax.set_ylim(-0.33, 0.45)
        ax.set_xticklabels([])
        ax.set_ylabel("dentate units, log2 rate\nvs the session", fontsize=5.4, color="#4b5563")
        ax.legend(fontsize=5.2, frameon=False, loc="upper left", bbox_to_anchor=(0.0, 0.92))
        clean(ax)
        y += 2.0
        ax2 = F_.axes_in(fig, 1.35, y + 0.04, 6.5, 0.75)
        prs = ["tg-ds", "ds-wt", "tg-wt"]
        for i, pr in enumerate(prs):
            for cl in R["clusters"][pr]:
                if cl["p"] >= 0.2:
                    continue
                col = IED_C if cl["p"] < 0.05 else "#c9ccd1"
                ax2.plot([cl["from"], cl["to"]], [i, i], color=col, lw=4.0, solid_capstyle="butt")
                ax2.text((cl["from"] + cl["to"]) / 2, i - 0.22, "%s P %s" % ("higher" if cl["sign"] > 0 else "lower",
                                                                         P(cl["p"])),
                         fontsize=4.4, color=(IED_C if cl["p"] < 0.05 else "#6b7280"), va="bottom", ha="center",
                         weight=("bold" if cl["p"] < 0.05 else "normal"))
            put(fig, 0.5, y + 0.04 + (i + 0.5) * 0.75 / 3 - 0.05, pairname(pr, ver), 0.85, size=4.6, color=SOFT)
        ax2.set_ylim(len(prs) - 0.5, -0.5)
        ax2.set_xlim(-3, -0.05)
        ax2.set_yticks([])
        ax2.spines["left"].set_visible(False)
        ax2.set_xlabel("s before the event's peak", fontsize=5.4, color="#4b5563")
        for i in range(len(prs)):
            ax2.axhline(i, color="#eef0f3", lw=4.0, zorder=0)
        clean(ax2)
        ax2.spines["left"].set_visible(False)
        y += 0.75 + 0.42
        put(fig, 1.35, y - 0.1, "Bars: runs of bins where the first group of the pair is higher or lower (|t| > 2), red "
            "when P < 0.05 against the biggest run in 2,000 label shuffles, gray when P < 0.2. Triangles: where each "
            "group's final rise starts (fit to the pooled mean). Onset: %s." % "; ".join(
                "%s %.2f s (%.2f to %.2f)" % (gname(g, ver), R["onset"][g]["t0"], R["onset"][g]["lo"], R["onset"][g]["hi"])
                for g in ("wt", "ds", "tg")), 6.5, size=5.0, color=SOFT)
        y += 0.45
    R = R_all
    put(fig, 0.5, y, "Read. Before WT DSs the firing sits a little above the session's rate at 3 to 2 s, dips, and rises "
        "again from about %.2f s before. Before IED+ DSs it stays lower (the run from 3 to %.1f s before, P %s) and its "
        "rise starts earlier, %.2f s before. Before %s: %s" % (
            -R["onset"]["wt"]["t0"], -cl_best(R, "ds-wt")["to"], P(cl_best(R, "ds-wt")["p"]), -R["onset"]["ds"]["t0"],
            tgw, ("no run separates them from IED+ DSs; their curve goes up and down between 2 and 0.8 s (page %d tests "
                  "whether that is more than sampling)." % (num + 1)) if (c is None or c["p"] >= 0.05) else
            ("the firing runs above IED+ DSs from %.2f to %.2f s before (P %s); the up-and-down of version 1 is gone "
             "(page %d)." % (-c["from"], -c["to"], P(c["p"]), num + 1))), 7.5, size=6.1, color="#374151")
    return fig


# =========================================================================================================== shape
def page_shape(ver, num):
    R = J["%s|all" % ver]
    Rb = J["%s|big" % ver]
    key = "%s|all" % ver
    tgw = VER[ver]["tg"]
    wig = R["wiggle_null"]
    fig, y = F_.page("%s \u00b7 Variability or rhythm? %s" % (
        VER[ver]["cap"],
        ("The up-and-down before IEDs is the size %d events give; a 6\u20137 Hz rhythm runs before every event" %
         R["n"]["tg"]) if ver == "v1" else
        ("With %d events the up-and-down is gone; the firing is higher, and its 6\u20137 Hz rhythm leans stronger "
         "than before DSs of the same mice" % R["n"]["tg"])),
        "THE DENTATE'S FIRING BEFORE THE EVENT \u00b7 VERSION %s, %s" % (ver[1], VER[ver]["long"].upper()), num)
    y += 0.15
    F_.letter(fig, 0.5, y, "a", "The dentate's firing in three windows before the event, and the change between them "
              "(all events). Below each plot: P values (pooled Welch t-test; last line: against IED+ DSs from the same "
              "mice).", width=7.4)
    y += 0.12
    sw = "IEDs + BTs" if ver == "v2" else "IEDs"
    hs = [Line2D([], [], marker="o", ls="none", ms=4, color=WT_C, label="before WT DSs (mean \u00b1 1 SE)"),
          Line2D([], [], marker="o", ls="none", ms=4, color=DS_C, label="before IED+ DSs"),
          Line2D([], [], marker="o", ls="none", ms=4, color=VER[ver]["col"], label="before " + sw),
          Line2D([], [], marker="s", ls="-", lw=0.8, ms=3, color=DS_C, mfc="white",
                 label="before IED+ DSs from the same mice as the %s (%d drawn; line: 95%% of 2,000 draws)" % (
                     sw, R["n"]["tg"]))]
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(0.95 / 8.5, 1 - y / 11), ncol=2, frameon=False,
               fontsize=5.2, handlelength=1.6, columnspacing=1.4)
    y += 0.62
    MS = [("early", "early, 3\u20132 s before", "mean firing, log2\nvs the session's rate"),
          ("middle", "middle, 2\u20130.8 s before", "mean firing, log2\nvs the session's rate"),
          ("late", "late, 0.8\u20130.15 s before", "mean firing, log2\nvs the session's rate"),
          ("bump", "early bump\n(early \u2212 middle)", "difference, log2\n(+ = higher early)"),
          ("rise", "late rise\n(late \u2212 middle)", "difference, log2\n(+ = higher late)")]
    for k, (m, nm, yl) in enumerate(MS):
        x0 = 1.1 + k * 1.47
        ax = F_.axes_in(fig, x0, y, 0.9, 1.05)
        ax.set_ylabel(yl, fontsize=4.8, color="#4b5563", linespacing=1.05, labelpad=1.5)
        for i, g in enumerate(("wt", "ds", "tg")):
            se = R["shape"][m]["%s-%s" % ("ds" if g == "ds" else "tg", "wt")]["se_b" if g == "wt" else "se_a"]
            v = R["shape"][m]["mean"][g]
            ax.errorbar(i, v, yerr=se, fmt="o", ms=4, color=gcol(g, ver), lw=1.0, capsize=0)
        mt = R["matched"][m]
        ax.errorbar(3.0, mt["ds_matched"], yerr=[[mt["ds_matched"] - mt["lo"]], [mt["hi"] - mt["ds_matched"]]],
                    fmt="s", ms=3, color=DS_C, mfc="white", lw=0.8, capsize=0)
        ax.axhline(0, color=FAINT, lw=0.5, ls=(0, (2, 2)))
        ax.set_xticks([0, 1, 2, 3.0])
        ax.set_xticklabels(["WT\nDSs", "IED+\nDSs", "IEDs" if ver == "v1" else "IEDs\n+BTs", "same\nmice"],
                           fontsize=4.0)
        ax.set_xlim(-0.5, 3.5)
        ax.set_title(nm, fontsize=5.4, color=INK, pad=3, weight="bold", linespacing=1.1)
        clean(ax, 4.6)
        yy = y + 1.05 + 0.27
        for j, pr in enumerate(("ds-wt", "tg-ds", "tg-wt")):
            v = R["shape"][m][pr]
            sig_put(fig, x0 - 0.42, yy + j * 0.12, "%s: P %s" % (
                {"ds-wt": "IED+ DS vs WT", "tg-ds": "%s vs IED+ DS" % ("IED" if ver == "v1" else "IED+BT"),
                 "tg-wt": "%s vs WT" % ("IED" if ver == "v1" else "IED+BT")}[pr], P(v["p"])), v["p"], w=1.45, size=4.6)
        sig_put(fig, x0 - 0.42, yy + 3 * 0.12, "%s vs same-mice DS: P %s" % ("IED" if ver == "v1" else "IED+BT",
                                                                           P(mt["p"])), mt["p"], w=1.45, size=4.6)
    y += 1.05 + 0.27 + 0.72
    F_.letter(fig, 0.5, y, "b", "Sampling. Left: the %s' mean curve against means of as many IED+ DSs with the same mix of "
              "mice (band: 95%% of 2,000 draws; thin lines: five of them). Right: how much each mean curve goes up and "
              "down over 2 to 0.8 s." % tgw, width=7.4)
    y += 0.42
    ax = F_.axes_in(fig, 0.95, y, 4.3, 1.55)
    ax.fill_between(T, C["%s|matched_lo" % key], C["%s|matched_hi" % key], color=DS_C, alpha=0.13, lw=0,
                    label="95% of 2,000 such means")
    for i_, d in enumerate(C["%s|draws" % key]):
        ax.plot(T, np.convolve(d, K8, mode="same"), color=DS_C, lw=0.5, alpha=0.5,
                label=("five of those means" if i_ == 0 else None))
    ax.plot(T, C["%s|matched_mean" % key], color=DS_C, lw=1.2, ls=(0, (3, 1.5)), label="mean of %d IED+ DSs from the same mice, average of draws" % R["n"]["tg"])
    ax.plot(T, C["%s|mean|tg" % key], color=VER[ver]["col"], lw=1.7, label=tgw)
    ax.axvspan(-2.0, -0.8, color="#f3f4f6", lw=0, zorder=0)
    ax.set_xlim(-3, -0.05)
    ax.set_ylim(-0.4, 0.5)
    ax.axhline(0, color=FAINT, lw=0.5, ls=(0, (2, 2)))
    ax.set_xlabel("s before the event's peak", fontsize=5.2, color="#4b5563")
    ax.set_ylabel("log2 rate vs the session", fontsize=5.2, color="#4b5563")
    ax.legend(fontsize=5.0, frameon=False, loc="upper left")
    clean(ax, 4.8)
    ax = F_.axes_in(fig, 5.85, y, 1.9, 1.55)
    wn = C["%s|wig_null" % key]
    ax.hist(wn, bins=40, color=DS_C, alpha=0.5, lw=0, label="%d same-mice IED+ DSs\n(2,000 draws)" % R["n"]["tg"])
    ax.axvline(R["wiggle"]["tg"], color=VER[ver]["col"], lw=1.6, label="%s (P %s)" % (tgw, P(wig["p"])))
    ax.set_xlabel("wiggle of the mean curve, 2 to 0.8 s\n(SD of its ups and downs, log2)", fontsize=5.0,
                  color="#4b5563")
    ax.set_ylabel("number of draws", fontsize=5.0, color="#4b5563")
    ax.legend(fontsize=4.6, frameon=False, loc="upper right")
    clean(ax, 4.6)
    y += 1.55 + 0.62
    F_.letter(fig, 0.5, y, "c", "Rhythm, 2 to 0.8 s before. Left: each event's spectrum against Poisson (1 = no "
              "structure), mean of events. Middle: autocorrelation of the bin counts. Right: phase consistency across "
              "%s against as many mix-matched IED+ DSs." % tgw, width=7.4)
    y += 0.42
    ax = F_.axes_in(fig, 0.95, y, 2.0, 1.45)
    sel = FR >= 0.8
    for g in ("wt", "ds", "tg"):
        m, se = C["%s|spec|%s" % (key, g)][sel], C["%s|specse|%s" % (key, g)][sel]
        ax.fill_between(FR[sel], m - se, m + se, color=gcol(g, ver), alpha=0.15, lw=0)
        ax.plot(FR[sel], m, color=gcol(g, ver), lw=1.3, label=gname(g, ver))
    ax.set_xscale("log")
    ax.set_xticks([1, 2, 5, 10, 20])
    ax.set_xticklabels(["1", "2", "5", "10", "20"])
    ax.axhline(1, color=FAINT, lw=0.5, ls=(0, (2, 2)))
    ax.set_xlabel("Hz", fontsize=5.2, color="#4b5563")
    ax.set_ylabel("power / Poisson level\n(1 = no structure)", fontsize=5.2, color="#4b5563")
    ax.legend(fontsize=4.8, frameon=False, loc="upper right")
    clean(ax, 4.8)
    ax = F_.axes_in(fig, 3.55, y, 1.9, 1.45)
    lags = np.arange(1, 21) * 25
    for g in ("wt", "ds", "tg"):
        m, se = C["%s|acf|%s" % (key, g)], C["%s|acfse|%s" % (key, g)]
        ax.fill_between(lags, m - se, m + se, color=gcol(g, ver), alpha=0.15, lw=0)
        ax.plot(lags, m, color=gcol(g, ver), lw=1.3, label=gname(g, ver))
    ax.axhline(0, color=FAINT, lw=0.5, ls=(0, (2, 2)))
    ax.set_xlabel("lag, ms", fontsize=5.2, color="#4b5563")
    ax.set_ylabel("autocorrelation of the bin counts", fontsize=5.2, color="#4b5563")
    ax.legend(fontsize=4.8, frameon=False, loc="upper right")
    clean(ax, 4.8)
    ax = F_.axes_in(fig, 6.0, y, 1.8, 1.45)
    ax.fill_between(FR[sel], 0, C["%s|itc_null95" % key][sel], color=DS_C, alpha=0.15, lw=0, label="mix-matched DSs, 95%")
    ax.plot(FR[sel], C["%s|itc_nullmed" % key][sel], color=DS_C, lw=0.9, ls=(0, (3, 1.5)),
            label="mix-matched DSs, median")
    ax.plot(FR[sel], C["%s|itc|tg" % key][sel], color=VER[ver]["col"], lw=1.4, label=tgw)
    ax.set_xscale("log")
    ax.set_xticks([1, 2, 5, 10, 20])
    ax.set_xticklabels(["1", "2", "5", "10", "20"])
    ax.set_xlabel("Hz", fontsize=5.2, color="#4b5563")
    ax.set_ylabel("phase consistency (ITC)", fontsize=5.2, color="#4b5563")
    ax.legend(fontsize=4.6, frameon=False, loc="upper right")
    clean(ax, 4.8)
    y += 1.45 + 0.42
    sh = R["shape"]
    mt = R["matched"]
    rh = sh["rhythm"]
    put(fig, 0.5, y, "Rhythm index (the autocorrelation's second peak, 125\u2013175 ms, over its dip, 75\u2013100 ms): "
        "WT DSs %.3f, IED+ DSs %.3f (P %s), %s %.3f against %.3f for mix-matched DSs (P %s); both sinks big %.3f "
        "against %.3f (P %s). Share of each event's structured power (mean; pooled P %s vs IED+ DSs | P vs mix-matched "
        "DSs): %s." % (rh["mean"]["wt"], rh["mean"]["ds"], P(rh["ds-wt"]["p"]), tgw, mt["rhythm"]["tg"],
                       mt["rhythm"]["ds_matched"], P(mt["rhythm"]["p"]), Rb["matched"]["rhythm"]["tg"],
                       Rb["matched"]["rhythm"]["ds_matched"], P(Rb["matched"]["rhythm"]["p"]), tgw, "; ".join("%s %s %.2f, IED+ DSs %.2f, WT %.2f (P %s | %s)" % (
            b, tgw, sh["share " + b]["mean"]["tg"], sh["share " + b]["mean"]["ds"], sh["share " + b]["mean"]["wt"],
            P(sh["share " + b]["tg-ds"]["p"]), P(mt["share " + b]["p"])) for b in ("1-3 Hz", "3-6 Hz", "6-10 Hz",
                                                                                   "10-20 Hz"))), 7.5, size=5.2,
        color=SOFT)
    y += 0.55
    mb = Rb["matched"]
    if ver == "v1":
        txt = ("Read. Means of %d IED+ DSs drawn with the IEDs' mix of mice go up and down as much as the IEDs' curve "
               "(wiggle %.3f against a median of %.3f, P %s): the ups and downs are sampling. No frequency shows phases "
               "lined up across IEDs beyond those draws (P %s for the largest from 1.7 to 10 Hz): nothing rhythmic is "
               "locked to the event. Inside single events the firing has a rhythm near 6\u20137 Hz (the spectral "
               "peak; the autocorrelation's second peak at about 150 ms) before every kind of event, stronger in IED+ "
               "DSs than WT DSs (P %s); before IEDs it is %.3f against %.3f for DSs of the same mice (P %s). Firing "
               "inside each event is as uneven as before DSs from the same mice (Fano factor P %s, CV P %s). Both sinks "
               "big: wiggle P %s; mix-matched rhythm index P %s, 10\u201320 Hz share P %s." % (
                   R["n"]["tg"], R["wiggle"]["tg"], wig["median"], P(wig["p"]), P(R["itc"]["p_max_2_10"]),
                   P(sh["rhythm"]["ds-wt"]["p"]), mt["rhythm"]["tg"], mt["rhythm"]["ds_matched"],
                   P(mt["rhythm"]["p"]), P(mt["fano"]["p"]), P(mt["cv"]["p"]), P(Rb["wiggle_null"]["p"]),
                   P(mb["rhythm"]["p"]), P(mb["share 10-20 Hz"]["p"])))
    else:
        txt = ("Read. With %d events the curve's ups and downs shrink to %.3f, below the median of as many mix-matched "
               "DSs (%.3f): version 1's wiggle was sampling. What is left is a level and a shape: firing above "
               "mix-matched DSs over 2 to 0.8 s (P %s) and in the late window (P %s). Inside events the 6\u20137 Hz rhythm "
               "leans stronger than before DSs of the same mice (rhythm index %.3f against %.3f, P %s) and more of the "
               "structure sits at 6\u201310 Hz (P %s), with no phase locked to the event (P %s). Both sinks big: "
               "rhythm index P %s, late window P %s, 3\u20136 Hz share lower (P %s), 6\u201310 Hz higher (P %s)." % (
                   R["n"]["tg"], R["wiggle"]["tg"], wig["median"], P(mt["middle"]["p"]), P(mt["late"]["p"]),
                   mt["rhythm"]["tg"], mt["rhythm"]["ds_matched"], P(mt["rhythm"]["p"]),
                   P(mt["share 6-10 Hz"]["p"]), P(R["itc"]["p_max_2_10"]), P(mb["rhythm"]["p"]), P(mb["late"]["p"]),
                   P(mb["share 3-6 Hz"]["p"]), P(mb["share 6-10 Hz"]["p"])))
    put(fig, 0.5, y, txt, 7.5, size=6.1, color="#374151")
    return fig


save(pdf, page_time("v1", 2), "pool_p2")
save(pdf, page_shape("v1", 3), "pool_p3")
save(pdf, page_time("v2", 4), "pool_p4")
save(pdf, page_shape("v2", 5), "pool_p5")
pdf.close()
print("written")
