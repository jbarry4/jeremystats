"""Page 4f of What sets up an IED v6 (and the last page of the narrative summary): why the timing of the dentate's
firing adds nothing to current + fast. Reads ki_why.json and why_curves.npz (ki22_why_cells_compute.py).

  from ki24_why_page import draw_why; fig = draw_why(F_)
"""
import json
import os

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
LUMP, DSC, MATC, RNDC, GRAY = "#b2245a", "#2f6fb0", "#e08a1e", "#8fb3d9", "#9ca3af"


def _clean(ax, size=5.2):
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    for s_ in ("left", "bottom"):
        ax.spines[s_].set_color("#6b7280")
    ax.tick_params(labelsize=size, color="#6b7280", labelcolor="#4b5563")


def draw_why(F_, number="4f", kicker="THE FINAL ANSWER \u00b7 THE MOMENT, WHY THE CELLS ADD NOTHING"):
    J = json.load(open(os.path.join(DATA, "ki_why.json")))
    C = np.load(os.path.join(TRD, "why_curves.npz"))
    a, b = J["v2"], J["v1"]
    INK = F_.INK

    def put(fig, x, y, txt, w, size=6.0, color=INK, weight="normal"):
        return F_.put(fig, x, y, txt, w, size=size, color=color, weight=weight)

    fig, y = F_.page("Why the dentate's firing adds nothing to current + fast: its difference per event is small (d %.2f), "
                     "and much of what there is comes with the bigger currents and the faster upper blade" % a["d_late"],
                     kicker, number)
    y += 0.05
    put(fig, 0.5, y, "IEDs + BTs (325) against IED+ DSs (1,677), the five IED+ mice. Current + fast = both sinks, their "
        "product and the upper blade's 100\u2013220 Hz over 130\u201330 ms, with a constant per mouse (the model of page "
        "4d), within-mouse AUC %.2f. Firing = all dentate units, log2 against the session's rate, as on pages 4a and 4c; "
        "\u201clate\u201d = 0.8 to 0.3 s before the peak, where the pooled firing gap is (IED_Firing_Before_Pooled, page 4). "
        "Every measure is a within-mouse z score, so d is in units of a mouse's own spread." % a["auc_cf"], 7.5,
        size=6.0, color="#374151")
    y += 0.66
    # ------------------------------------------------------------------------------------------------ a: the ceiling
    F_.letter(fig, 0.5, y, "a", "The ceiling: what any predictor of separation d could add to current + fast, even "
              "if it were independent of them.", width=3.6)
    F_.letter(fig, 4.45, y, "b", "Per event: the late firing overlaps; current + fast separate.", width=3.6)
    y += 0.42
    ax = F_.axes_in(fig, 0.95, y, 3.05, 1.75)
    dg, g = C["v2_dgrid"], C["v2_theory_gain"]
    ax.plot(dg, g, color=INK, lw=1.4, label="largest possible gain (an independent predictor)")
    ax.axhline(0, color=GRAY, lw=0.6, ls=(0, (2, 2)), label="no gain")
    for tgt, txt in ((0.01, "+0.01"), (0.05, "+0.05")):
        dn = a["d_needed_%.2f" % tgt]
        ax.plot([dn, dn], [0, tgt], color=GRAY, lw=0.5)
        ax.plot([0, dn], [tgt, tgt], color=GRAY, lw=0.5)
        ax.text(dn + 0.02, tgt - 0.004, "%s needs d %.2f" % (txt, dn), fontsize=5.0, color="#4b5563", va="top")
    gl = a["theory_independent"] - a["theory_cf_only"]
    ax.plot(a["d_late"], gl, "o", color=LUMP, ms=6, mec="white", zorder=5,
            label="late firing: ceiling +%.3f (d %.2f)" % (gl, a["d_late"]))
    ax.plot(a["d_late"], a["gain_late"][0], "o", color="white", mec=LUMP, mew=1.3, ms=6, zorder=5,
            label="late firing: measured gain %+.4f" % a["gain_late"][0])
    gm = float(np.interp(a["d_mid"], dg, g))
    ax.plot(a["d_mid"], gm, "s", color=GRAY, ms=5, mec="white", zorder=5,
            label="middle firing, 2\u20130.8 s: ceiling +%.3f (d %.2f)" % (gm, a["d_mid"]))
    ax.set_xlim(0, 1.0)
    ax.set_ylim(-0.01, 0.12)
    ax.set_xlabel("separation d of the added predictor (IEDs + BTs minus DSs, in SDs)", fontsize=5.6, color="#4b5563")
    ax.set_ylabel("AUC gained over current + fast\n(within mouse)", fontsize=5.6, color="#4b5563")
    ax.legend(fontsize=4.9, frameon=False, loc="upper left")
    _clean(ax)
    # ------------------------------------------------------------------------------------------------ b: overlap
    yv, late, cfz = C["v2_y"], C["v2_late"], C["v2_cfz"]
    bins = np.linspace(-4, 4, 41)
    for k, (v, nm, dv) in enumerate(((late, "late firing (0.8\u20130.3 s before), within-mouse z", a["d_late"]),
                                     (cfz, "current + fast score, within-mouse z", a["d_cf"]))):
        ax = F_.axes_in(fig, 4.9, y + k * 0.98, 3.0, 0.68)
        ax.hist(np.clip(v[yv == 0], -4, 4), bins=bins, density=True, color=DSC, alpha=0.45, label="IED+ DSs")
        ax.hist(np.clip(v[yv == 1], -4, 4), bins=bins, density=True, histtype="step", color=LUMP, lw=1.3,
                label="IEDs + BTs")
        ax.axvline(np.median(v[yv == 0]), color=DSC, lw=0.8, ls=(0, (2, 1.5)))
        ax.axvline(np.median(v[yv == 1]), color=LUMP, lw=0.8, ls=(0, (2, 1.5)))
        ax.set_xlim(-4, 4)
        ax.set_ylabel("share of events\n(density)", fontsize=5.2, color="#4b5563")
        ax.set_xlabel(nm, fontsize=5.4, color="#4b5563")
        ax.text(3.9, ax.get_ylim()[1] * 0.95, "d %.2f" % dv, fontsize=6.0, color=LUMP, ha="right", va="top",
                weight="bold")
        h_, l_ = ax.get_legend_handles_labels()
        h_ += [Line2D([], [], color=GRAY, lw=0.8, ls=(0, (2, 1.5)))]
        l_ += ["medians"]
        ax.legend(h_, l_, fontsize=4.8, frameon=False, loc="upper left")
        _clean(ax, 5.0)
    y += 2.38
    # ------------------------------------------------------------------------------------------------ c: matched
    F_.letter(fig, 0.5, y, "c", "Holding current + fast fixed: the firing before IEDs + BTs, before all IED+ DSs, before "
              "DSs of the same mice, and before DSs of the same mice with the same current + fast score (3 nearest "
              "each). Pooled events, mean \u00b1 1 SE, 200 ms smoothing.", width=7.4)
    y += 0.42
    t = C["t"]
    ax = F_.axes_in(fig, 0.95, y, 4.55, 1.6)
    ax.axvspan(-0.8, -0.3, color="#f3e8ee", lw=0, zorder=0)
    for key, col, lab, lw in (("v2_ds", GRAY, "all IED+ DSs", 1.2), ("v2_rds", RNDC, "DSs of the same mice", 1.2),
                              ("v2_mds", MATC, "DSs of the same mice, same current + fast", 1.7),
                              ("v2_tg", LUMP, "IEDs + BTs", 1.9)):
        ax.plot(t, C[key], color=col, lw=lw, label=lab, zorder=3)
        if key + "_se" in C.files:
            ax.fill_between(t, C[key] - C[key + "_se"], C[key] + C[key + "_se"], color=col, alpha=0.15, lw=0)
    ax.set_xlim(-3, -0.05)
    ax.set_ylim(-0.45, 0.5)
    ax.axhline(0, color=GRAY, lw=0.5, ls=(0, (2, 2)))
    ax.text(-0.55, 0.47, "late window", fontsize=5.0, color=LUMP, ha="center", va="top")
    ax.set_xlabel("s before the event's peak", fontsize=5.6, color="#4b5563")
    ax.set_ylabel("dentate units, log2 rate\nvs the session (0 = session rate)", fontsize=5.6, color="#4b5563")
    ax.legend(fontsize=5.0, frameon=False, loc="upper left")
    _clean(ax)
    put(fig, 5.8, y + 0.02, "The late-window gap (IEDs + BTs minus DSs, log2):", 2.2, size=5.9, weight="bold")
    rows = [("against all IED+ DSs", "%+.3f" % a["late_diff_all_ds"], GRAY),
            ("against DSs of the same mice", "%+.3f (95%% %+.3f to %+.3f)" % (
                a["late_diff_mouse_matched"], *a["late_diff_mouse_matched_boot"]), RNDC),
            ("same mice, same current + fast", "%+.3f (95%% %+.3f to %+.3f)" % (
                a["late_diff_matched"], *a["late_diff_matched_ci"]), MATC)]
    yy = y + 0.32
    for nm, val, col in rows:
        put(fig, 5.8, yy, nm, 2.2, size=5.7, color=col, weight="bold")
        put(fig, 5.8, yy + 0.13, val, 2.2, size=5.7, color="#374151")
        yy += 0.36
    put(fig, 5.8, yy + 0.04, "%.0f%% of the pooled gap is the mix of mice (m5 has 688 of the 1,677 DSs); most of "
        "the rest goes when current + fast are held fixed. The matched DSs' score sits within %.2f SD of their IED or "
        "BT's." % (100 * (1 - a["late_diff_mouse_matched"] / a["late_diff_all_ds"]), a["matched_cf_spread"]), 2.25, size=5.5, color="#374151")
    y += 2.3
    # ------------------------------------------------------------------------------------------------ d: timing
    F_.letter(fig, 0.5, y, "d", "The timing, window by window (200 ms windows, 3 to 0.3 s before): the firing's "
              "separation d, before and after removing current + fast; and the AUC each window adds to current + fast.",
              width=7.4)
    y += 0.42
    xc = C["wstart"] + 0.1
    ax = F_.axes_in(fig, 0.95, y, 3.25, 1.15)
    ax.axhline(0, color=GRAY, lw=0.5, ls=(0, (2, 2)))
    ax.plot(xc, a["d_by_window"], "-o", color=LUMP, lw=1.2, ms=2.5, label="firing, d")
    ax.plot(xc, a["d_by_window_resid"], "-o", color=MATC, lw=1.2, ms=2.5, label="firing beyond current + fast, d")
    ax.set_xlim(-3.0, -0.3)
    ax.set_ylim(-0.12, 0.25)
    ax.set_xlabel("window center, s before the peak", fontsize=5.5, color="#4b5563")
    ax.set_ylabel("separation d\n(IEDs + BTs minus DSs)", fontsize=5.5, color="#4b5563")
    ax.legend(fontsize=5.0, frameon=False, loc="upper left")
    _clean(ax)
    ax = F_.axes_in(fig, 4.75, y, 3.15, 1.15)
    gw = np.array(a["gain_by_window"])
    lo, hi = np.array(a["gain_by_window_lo"]), np.array(a["gain_by_window_hi"])
    ax.bar(xc, gw, width=0.075, color=LUMP, alpha=0.8, label="mean gain (10 repeats)")
    ax.vlines(xc, lo, hi, color=INK, lw=0.6, label="range over repeats")
    ax.axhline(0, color=GRAY, lw=0.5)
    ax.axhline(0.01, color=GRAY, lw=0.5, ls=(0, (2, 2)), label="+0.01 (needs d 0.27)")
    ax.set_xlim(-3.05, -0.25)
    ax.set_ylim(-0.006, 0.014)
    ax.set_xlabel("window center, s before the peak", fontsize=5.5, color="#4b5563")
    ax.set_ylabel("AUC gained over\ncurrent + fast (within mouse)", fontsize=5.5, color="#4b5563")
    ax.legend(fontsize=4.9, frameon=False, loc="upper left", ncol=1)
    _clean(ax)
    y += 1.62
    put(fig, 0.5, y, "Why. (1) Size: inside a mouse the late firing separates IEDs + BTs from DSs by d %.2f (alone AUC "
        "%.2f), against d %.2f for current + fast. Two such predictors, even if fully independent, can reach at most "
        "AUC %.3f instead of %.3f (+%.3f); a firing measure would need d %.2f to add 0.01 and d %.2f to add 0.05. "
        "(2) Overlap: the firing is not independent. Removing what current + fast predict cuts the firing's d in the "
        "last 0.5 s from %.2f to %.2f (d), and DSs matched on current + fast close %.0f%% of the late gap that is left once "
        "the mice are matched (c). (3) Timing: no window from 3 "
        "to 0.3 s before adds more than %+.3f, and the whole curve, every window at once, loses %.3f (more terms, same "
        "information, more noise). Measured gain of the late window: %+.4f. IEDs alone: d %.2f, ceiling +%.3f, measured "
        "%+.4f, whole curve %+.3f." % (
            a["d_late"], a["auc_late_alone"], a["d_cf"], a["theory_independent"], a["theory_cf_only"],
            a["theory_independent"] - a["theory_cf_only"], a["d_needed_0.01"], a["d_needed_0.05"],
            np.mean(a["d_by_window"][-5:]), np.mean(a["d_by_window_resid"][-5:]),
            100 * (1 - a["late_diff_matched"] / a["late_diff_mouse_matched"]), max(a["gain_by_window"]), -a["gain_curve"], a["gain_late"][0], b["d_late"],
            b["theory_independent"] - b["theory_cf_only"], b["gain_late"][0], b["gain_curve"]), 7.5, size=5.9,
        color="#374151")
    y += 0.72
    put(fig, 0.5, y, "So the firing's timing is real in the average but tells the model nothing new: the extra firing "
        "before IEDs + BTs is small for any one event, and much of it belongs to the events that already have a big "
        "current and a fast upper blade. Current + fast remain the whole per-event answer; the firing describes the "
        "state those events arrive in.", 7.5, size=6.3, color=LUMP, weight="bold")
    return fig
