"""The DS1 / DS2 separation menu (12-14): a zoomed-out story menu. Ten signatures of the DS1 / DS2 split, each shown as
it is in controls (typical, easy) and as PTEN mice break it.

  python sm_pages.py [cover] [overview] [s1 ... s10] [methods] [merge]
"""
import glob
import os
import sys

import numpy as np
from matplotlib.lines import Line2D

import sm_common  # noqa: F401  (points bm_common at this menu's folder and adds the separation measures)
import bm_common as B
from bm_common import F, r, P, vals, CTL, PTEN, LABS, EV, UG
from bm_pages_a import legend, GA, GB, GC, GD
from bm_pages_b import pair_dots, DS1_MICE

E4 = np.load(os.path.join(B.D, "pipe_ev4_ks_m26+m61_s30.npz"))
C1, C2 = "#c2571a", "#2f6db5"          # DS1 orange, DS2 blue (the pipeline figures' colors)


def ctl_range(measure):
    v = [vals(measure)[l] for l in CTL if np.isfinite(vals(measure)[l])]
    return (min(v), max(v)) if v else (np.nan, np.nan)


def own_scaled(l, types):
    ref = -np.nanmin(B.uprofile(l, (2,)))
    return B.uprofile(l, types) / ref


def profile_axes(ax, mice, types, title, color):
    for l in mice:
        ax.plot(own_scaled(l, types), UG, color=color if l in PTEN else color, lw=0.9 if l in CTL else 1.0,
                alpha=0.85, ls="--" if l == "m7" else "-")
    ax.set_ylim(1.6, -0.6)
    ax.set_xlim(-1.4, 1.4)
    ax.axvline(0, color=F.FAINT, lw=0.5)
    for v_ in (0, 1):
        ax.axhline(v_, color=F.SOFT, lw=0.4, ls=":")
    ax.set_title(title, fontsize=6.3, pad=3)
    ax.set_xlabel("CSD (the mouse's\nDS2 sink = −1)", fontsize=5.8)


def frame_ticks(ax, show=True):
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["upper\nsink", "lower\nsink"] if show else [], fontsize=5.6)


def blocks(ctl, pten, read, numbers, caveat):
    return [("In controls (typical)", ctl), ("In PTEN mice (weird)", pten), ("How to read it", read),
            ("Numbers", numbers), ("Caveats", caveat)]


def kick(n, name):
    return "SIGNATURE %d · %s" % (n, name)


# ============================================================================== OVERVIEW
def overview():
    fig, y = F.page("Every mouse's two DS types at a glance: the same picture in every control with DS1s, a different "
                    "one in almost every PTEN mouse", "THE WHOLE STORY IN ONE PAGE", 2)
    from matplotlib.lines import Line2D as L2
    fig.legend(handles=[L2([], [], color=C2, lw=1.4, label="DS2, average"), L2([], [], color=C1, lw=1.4, label="DS1, average"),
                        L2([], [], color=F.SOFT, lw=0.6, ls=":", label="the recording's own two DS sinks (0 and 1)")],
               loc="upper left", bbox_to_anchor=(0.55 / 8.5, 1 - (y + 0.05) / 11), ncol=3, frameon=False, fontsize=6.5)
    rows = [("7 CONTROLS", CTL, y + 0.55), ("9 PTEN MICE, BY KNOCKOUT", PTEN, y + 4.75)]
    for name, mice, yy in rows:
        F.put(fig, 0.55, yy, name, 5, size=7.5, weight="bold", color=F.C_POS)
        n = len(mice)
        w = (7.4 - 0.12 * (n - 1)) / 9
        for k, l in enumerate(mice):
            ax = F.axes_in(fig, 0.75 + k * (w + 0.12), yy + 0.75, w, 2.6)
            t = EV[EV.lab == l].type.to_numpy()
            ax.plot(own_scaled(l, (2,)), UG, color=C2, lw=1.2)
            if (t == 1).sum() >= 3:
                ax.plot(own_scaled(l, (1,)), UG, color=C1, lw=1.2)
            ax.set_ylim(1.6, -0.6)
            ax.set_xlim(-1.3, 1.3)
            ax.axvline(0, color=F.FAINT, lw=0.4)
            for v_ in (0, 1):
                ax.axhline(v_, color=F.SOFT, lw=0.4, ls=":")
            frame_ticks(ax, k == 0)
            ax.set_xticks([-1, 0, 1])
            ax.tick_params(labelsize=5.2)
            sep = B.PER.loc[l, "sep_step3"]
            sub = "control" if l in CTL else "%.0f%% KO, %s" % (F.ko(l), "IED+" if F.subgroup(l) == "IED+" else "IED−")
            ax.set_title("%s\n%s\nDS1 %d, DS2 %d\n%sseparation %s" % (
                l, sub, (t == 1).sum(), (t == 2).sum(), ("DS3 %d, " % (t == 3).sum()) if (t == 3).sum() else "",
                "n/a" if not np.isfinite(sep) else "%.2f" % sep), fontsize=5.4, pad=3,
                color=F.C_CTL if l in CTL else F.color_of(l), linespacing=1.15)
            if (t == 1).sum() < 3:
                ax.text(0.5, 0.03, "too few DS1s\nto average", transform=ax.transAxes, ha="center", fontsize=5.0,
                        color=F.SOFT)
    F.put(fig, 0.55, 9.55, "Each panel is one recording on its own depth axis (0 = its upper-blade DS sink, 1 = its lower), "
          "both types scaled to that mouse's own DS2 sink, so only shape and position are compared. Controls: wherever "
          "DS1s exist (m26, m61, m60, m59) the orange DS1 sinks sit beyond the blue DS2 sinks on both blades, smaller, "
          "with the same shape from mouse to mouse; m22, m21 and m2 make almost no DS1s. PTEN: m13's DS1 sinks sit inside "
          "DS2's; m3's DS1 sinks on its DS2's lower sink; m8's DS1 has a lower-blade sink but no upper one; m33 and m7 "
          "make DS1s by the dozen. The ten signatures that follow put numbers on each of these.", 7.4, size=6.8, color="#333333",
          line=1.3)
    B.save(fig, "02_overview")


# ============================================================================== S1 crisp split
def s1():
    fig, y = F.page("The split is crisp in every control with DS1s; in two PTEN mice it blurs, and only PTEN mice make "
                    "in-between DSs", kick(1, "A CRISP SPLIT"), 3)
    legend(fig, y + 0.05)
    F.letter(fig, 0.5, GA[0], "a", "Separation index through the pipeline (1 = the two types' sinks never overlap): "
             "controls end high; m8 and m3 never get there", width=5.3)
    xs = [0, 1, 2]
    for k, (grp, title) in enumerate(((CTL, "controls"), (PTEN, "PTEN mice"))):
        ax = F.axes_in(fig, 0.9 + k * 2.55, GA[1], 2.2, GA[2])
        for l in grp:
            yy = [B.PER.loc[l, c] for c in ("sep_old", "sep_ica", "sep_step3")]
            col = F.C_CTL if l in CTL else F.color_of(l)
            ax.plot(xs, yy, color=col, lw=1.0, marker="o", ms=3, mec="white", mew=0.4, ls="--" if l == "m7" else "-")
            if np.isfinite(yy[2]) and yy[2] < 0.7:
                ax.text(2.08, yy[2], l, fontsize=5.6, va="center", color=col)
        ax.set_xticks(xs)
        ax.set_xticklabels(["old types", "ICA alone", "ICA + Kilosort\n(step 3)"], fontsize=5.8)
        ax.set_ylim(0, 1.02)
        ax.set_xlim(-0.2, 2.45)
        ax.set_title(title, fontsize=6.4, pad=3)
        if k == 0:
            ax.set_ylabel("separation index")
        else:
            ax.set_yticklabels([])
    F.letter(fig, 0.5, GB[0], "b", "Step-3 separation, mouse by mouse: m8 and m3 far below every control", width=5.3)
    ab = F.axes_in(fig, 0.9, GB[1] - 0.15, 3.15, GB[2])
    B.single_case(ab, "sep_step3", "separation index\n(step 3)")
    ae = F.axes_in(fig, 4.65, GB[1] - 0.15, 1.0, GB[2])
    B.either_panel(ae, "sep_step3")
    F.letter(fig, 0.5, GC[0], "c", "Bootstrap stability: every control DS1 keeps its type in 200 refits; m3's, m8's and "
             "m13's do not (brackets: either direction)", width=5.3)
    for k, (m, lab_) in enumerate((("stable", "DSs keeping their type\nin ≥ 95% of refits"),
                                   ("stable_ds1", "DS1s keeping their type\nin ≥ 95% of refits"))):
        ax = F.axes_in(fig, 0.9 + k * 2.6, GC[1], 2.1, GC[2])
        vv = {l: 100 * x for l, x in vals(m).items()}
        F.dots(ax, vv, {l: ("CTL" if l in CTL else "PTEN") for l in LABS}, ["CTL", "PTEN"],
               xlabels=["Control", "PTEN"], ylabel=lab_ + " (%)", names=("m3", "m8", "m13") if m == "stable_ds1" else ("m3",))
        F.defer_brackets(ax, [(0, 1, float(r(m).either_p))])
    F.letter(fig, 0.5, GD[0], "d", "In-between DSs (DS3, posterior 0.2–0.8): none in any control, one to five in "
             "five PTEN mice", width=5.3)
    ad = F.axes_in(fig, 0.9, GD[1], 4.75, GD[2])
    order = CTL + PTEN
    for k, l in enumerate(order):
        x = k + (0.6 if l in PTEN else 0)
        ad.bar(x, B.PER.loc[l, "n_ds3"], color=F.C_CTL if l in CTL else F.color_of(l), lw=0, width=0.7)
    ad.set_xticks([k + (0.6 if l in PTEN else 0) for k, l in enumerate(order)])
    ad.set_xticklabels(order, fontsize=5.8)
    ad.tick_params(axis="x", length=0)
    ad.set_ylabel("DS3s")
    rs, rd3 = r("sep_step3"), r("n_ds3")
    lo_c, hi_c = ctl_range("sep_step3")
    B.text_column(fig, GA[0], blocks(
        "Wherever a control makes DS1s, step 3 splits them from DS2s almost without overlap (separation %.2f to %.2f), "
        "every DS1 keeps its type when the fit is redone on resampled data, and no DS falls in between." % (lo_c, hi_c),
        "Most PTEN mice split as cleanly. Two do not: m8 (%.2f) and m3 (%.2f) never separate at any step. Only %.0f%% of "
        "m3's DS1s keep their type under resampling, %.0f%% of m8's and %.0f%% of m13's; in-between DSs appear only in "
        "PTEN mice." % (B.PER.loc["m8", "sep_step3"], B.PER.loc["m3", "sep_step3"], 100 * B.PER.loc["m3", "stable_ds1"],
                         100 * B.PER.loc["m8", "stable_ds1"], 100 * B.PER.loc["m13", "stable_ds1"]),
        "Separation index: 1 minus how much the DS1s' and DS2s' sink profiles overlap relative to their overlap within "
        "each type (Bhattacharyya, DS3s out); it needs 2 or more of each type, so m21, m22 and m5 have none. Stability: "
        "200 bootstrap refits of step 3.",
        "Step-3 separation: PTEN vs control %s, either direction %s; m3 and m8 alone %s, %s. DS1 stability, either "
        "direction %s. DS3: high knockout vs control %s, either direction %s." % (
            P(rs.PTEN_vs_CTL_p), P(rs.either_p), P(rs.ch_m3), P(rs.ch_m8), P(r("stable_ds1").either_p),
            P(rd3.highKO_vs_CTL_p), P(rd3.either_p)),
        "The separable / not separable call is yours; only the index is shown. Controls' DS1 stability is 100% in all "
        "four, so the single-case test cannot run on it; the either-direction test can."))
    B.save(fig, "03_s1_crisp_split")


# ============================================================================== S2 routes agree
def s2():
    fig, y = F.page("In controls the sinks and the cells name the same type for 94–100% of DSs; in m33, m3 and m7 "
                    "they part ways two to four times as often", kick(2, "EVERY ROUTE AGREES"), 4)
    legend(fig, y + 0.05)
    F.letter(fig, 0.5, GA[0], "a", "Two independent routes to a type for every DS (sinks alone, cells alone), both "
             "confident: how often they disagree", width=5.3)
    v = {l: 100 * x for l, x in vals("conflict").items()}
    F.three_ways(fig, 0.9, GA[1] + 0.25, 4.75, GA[2] - 0.2, v, "sinks and cells name\ndifferent types (%)",
                 names_ied=("m33", "m3", "m7"))
    F.letter(fig, 0.5, GB[0], "b", "Which way they disagree: mostly a DS1-shaped sink whose cells fire like a DS2's",
             width=5.3)
    ab = F.axes_in(fig, 0.9, GB[1] - 0.1, 4.75, GB[2])
    order = CTL + PTEN
    for k, l in enumerate(order):
        tC, tU = E4["tC|" + l], E4["tU|" + l]
        both = np.isin(tC, [1, 2]) & np.isin(tU, [1, 2])
        a_ = 100 * ((tC == 1) & (tU == 2)).sum() / max(both.sum(), 1)
        b_ = 100 * ((tC == 2) & (tU == 1)).sum() / max(both.sum(), 1)
        x = k + (0.6 if l in PTEN else 0)
        ab.bar(x, a_, color=C1, width=0.7, lw=0)
        ab.bar(x, b_, bottom=a_, color=C2, width=0.7, lw=0)
    ab.set_xticks([k + (0.6 if l in PTEN else 0) for k, l in enumerate(order)])
    ab.set_xticklabels(order, fontsize=5.8)
    ab.tick_params(axis="x", length=0)
    ab.set_ylabel("DSs (%)")
    ab.legend(handles=[Line2D([], [], color=C1, lw=6, label="sinks say DS1, cells say DS2"),
                       Line2D([], [], color=C2, lw=6, label="sinks say DS2, cells say DS1")], fontsize=5.8, frameon=False,
              loc="upper left")
    F.letter(fig, 0.5, GC[0], "c", "Mouse by mouse: m33, m7 and m3 beyond the controls", width=5.3)
    ac = F.axes_in(fig, 0.9, GC[1], 3.15, GC[2])
    B.PER["conflict_pct"] = B.PER["conflict"] * 100
    B.RES.loc["conflict_pct"] = B.RES.loc["conflict"]
    B.single_case(ac, "conflict_pct", "sinks and cells name\ndifferent types (%)")
    ae = F.axes_in(fig, 4.65, GC[1], 1.0, GC[2])
    B.either_panel(ae, "conflict")
    F.letter(fig, 0.5, GD[0], "d", "ICA alone and step 3 agree in every mouse: the sinks' own split is not the problem",
             width=5.3)
    ad = F.axes_in(fig, 0.9, GD[1], 2.1, GD[2])
    va = {l: 100 * x for l, x in vals("agree_ica").items()}
    F.dots(ad, va, {l: ("CTL" if l in CTL else "PTEN") for l in LABS}, ["CTL", "PTEN"], xlabels=["Control", "PTEN"],
           ylabel="ICA alone = step 3\n(% of DSs)")
    F.defer_brackets(ad, [(0, 1, float(r("agree_ica").PTEN_vs_CTL_p))], show_ns=True)
    rc = r("conflict")
    vc = vals("conflict")
    B.text_column(fig, GA[0], blocks(
        "Step 3 asks two witnesses for every DS: where its sinks sit (ICA) and how the dentate cells fire. In controls "
        "they disagree on %.0f%% to %.0f%% of DSs." % (100 * min(vc[l] for l in CTL), 100 * max(vc[l] for l in CTL)),
        "In m33 (%.0f%%), m3 (%.0f%%) and m7 (%.0f%%) they disagree far more. In m33 and m7 nearly always the same way, "
        "a DS1-shaped sink with DS2-like firing; in m3 both ways. The sinks alone still split the same way ICA does (d), "
        "so it is the cells that changed." % (100 * vc["m33"], 100 * vc["m3"], 100 * vc["m7"]),
        "Sinks-only and cells-only types are step 3's own intermediate calls (each at 80% certainty). Only DSs where both "
        "are confident count. d: share of DSs typed the same by ICA alone (step 2) and by step 3.",
        "Disagreement: IED groups %s; either direction %s; on their own %s. ICA alone vs step 3: PTEN vs control %s." % (
            P(rc.IED3_p), P(rc.either_p), ", ".join(l for l in PTEN if rc["ch_" + l] < 0.05) or "none",
            P(r("agree_ica").PTEN_vs_CTL_p)),
        "Step 3 weighs the cells' firing by the templates' (m26, m61) DS1 and DS2 signatures; a mouse whose cells "
        "fire differently is exactly where this test speaks."))
    B.save(fig, "04_s2_routes_agree")


# ============================================================================== S3 DS2 anchor
def s3():
    fig, y = F.page("DS2 stays a DS2 in every mouse: a rule made from controls recognizes 97–100% of every PTEN "
                    "mouse's DS2s. The weirdness is DS1's", kick(3, "THE ANCHOR"), 5)
    legend(fig, y + 0.05)
    F.letter(fig, 0.5, GA[0], "a", "Every mouse's average DS2 on its own axis, scaled to its own sink: controls (left), "
             "PTEN (right)", width=5.3)
    for k, (grp, title) in enumerate(((CTL, "7 controls"), (PTEN, "9 PTEN mice"))):
        ax = F.axes_in(fig, 0.9 + k * 2.55, GA[1], 2.2, GA[2])
        for l in grp:
            ax.plot(own_scaled(l, (2,)), UG, color=F.C_CTL if l in CTL else F.color_of(l), lw=1.0,
                    ls="--" if l == "m7" else "-")
        ax.set_ylim(1.6, -0.6); ax.set_xlim(-1.4, 1.6)
        ax.axvline(0, color=F.FAINT, lw=0.5)
        for v_ in (0, 1):
            ax.axhline(v_, color=F.SOFT, lw=0.4, ls=":")
        ax.set_title(title, fontsize=6.4, pad=3)
        ax.set_xlabel("CSD (the mouse's DS2 sink = −1)", fontsize=5.8)
        frame_ticks(ax, k == 0)
    F.letter(fig, 0.5, GB[0], "b", "Share of each mouse's DS2s that a rule built from the other controls calls DS2",
             width=5.3)
    ab = F.axes_in(fig, 0.9, GB[1] - 0.15, 4.75, GB[2])
    order = CTL + PTEN
    for k, l in enumerate(order):
        x = k + (0.6 if l in PTEN else 0)
        ab.bar(x, 100 * B.PER.loc[l, "rule_ds2"], color=F.C_CTL if l in CTL else F.color_of(l), width=0.7, lw=0)
    ab.set_ylim(80, 101)
    ab.set_xticks([k + (0.6 if l in PTEN else 0) for k, l in enumerate(order)])
    ab.set_xticklabels(order, fontsize=5.8)
    ab.tick_params(axis="x", length=0)
    ab.set_ylabel("DS2s recognized\nas DS2 (%)")
    F.letter(fig, 0.5, GC[0], "c", "How closely each mouse's DS2s match the other controls' DS2 (cosine, own axis): "
             "m7 and m3 a little less", width=5.3)
    ac = F.axes_in(fig, 0.9, GC[1], 3.15, GC[2])
    B.single_case(ac, "ds2_match", "DS2 match to\ncontrols (cosine)")
    ae = F.axes_in(fig, 4.65, GC[1], 1.0, GC[2])
    B.either_panel(ae, "ds2_match")
    F.letter(fig, 0.5, GD[0], "d", "And DS2s still move the cells in every mouse", width=5.3)
    F.three_ways(fig, 0.9, GD[1] + 0.2, 4.75, GD[2] - 0.2, vals("mua_rec|DS2|median"), "cells on DS2s\n(log2 over baseline)",
                 names_ied=())
    rr = r("ds2_match")
    B.text_column(fig, GA[0], blocks(
        "A DS2 has the same shape in every control: a sink just beyond each blade's source, the two blades in step. A "
        "rule made from the other controls recognizes %.0f%% to 100%% of each control's DS2s." % (
            100 * min(vals("rule_ds2")[l] for l in CTL)),
        "The same rule recognizes %.0f%% to 100%% of every PTEN mouse's DS2s, and DS2s recruit cells as in controls. Their "
        "shapes match the controls' a little less (m7, m3). So DS2 is the stable reference; what PTEN breaks is DS1 "
        "(signatures 4–8)." % (100 * min(vals("rule_ds2")[l] for l in PTEN)),
        "The rule: each DS's CSD at the peak on the recording's own axis, scaled to unit length, goes to whichever of the "
        "OTHER controls' averages, DS1 or DS2, it matches better (cosine). A control is never judged by a rule that "
        "includes it. Cells: threshold crossings in the DS window over baseline, log2.",
        "DS2 recognized: controls %.1f–100%%, PTEN %.1f–100%%. DS2 match: either direction %s; PTEN vs control "
        "%s. Cells on DS2s: PTEN vs control %s." % (
            100 * min(vals("rule_ds2")[l] for l in CTL), 100 * min(vals("rule_ds2")[l] for l in PTEN), P(rr.either_p),
            P(rr.PTEN_vs_CTL_p), P(r("mua_rec|DS2|median").PTEN_vs_CTL_p)),
        "The rule only ever chooses between DS1 and DS2; a DS unlike both still gets one of the two."))
    B.save(fig, "05_s3_ds2_anchor")


# ============================================================================== S4 DS1 identity
def s4():
    fig, y = F.page("A DS1 is the same event in every control; in m3, m8 and m13 it is not one the controls would "
                    "recognize", kick(4, "WHAT A DS1 IS"), 6)
    legend(fig, y + 0.05)
    F.letter(fig, 0.5, GA[0], "a", "Average DS1 of every mouse with 5 or more DS1s, scaled to its own DS2 sink: the "
             "controls overlap; the PTEN mice scatter", width=5.3)
    cm = [l for l in DS1_MICE if l in CTL]
    pm = [l for l in DS1_MICE if l in PTEN]
    for k, (grp, title) in enumerate(((cm, "4 controls"), (pm, "7 PTEN mice"))):
        ax = F.axes_in(fig, 0.9 + k * 2.55, GA[1], 2.2, GA[2])
        for l in grp:
            ax.plot(own_scaled(l, (1,)), UG, color=F.C_CTL if l in CTL else F.color_of(l), lw=1.0,
                    ls="--" if l == "m7" else "-")
            if l in ("m3", "m13", "m8"):
                p = own_scaled(l, (1,))
                i = int(np.nanargmin(p))
                ax.text(p[i] - 0.05, UG[i], l, fontsize=5.4, ha="right", va="center", color=F.color_of(l))
        ax.set_ylim(1.6, -0.6); ax.set_xlim(-1.0, 1.0)
        ax.set_xticks([-1, -0.5, 0, 0.5, 1])
        ax.axvline(0, color=F.FAINT, lw=0.5)
        for v_ in (0, 1):
            ax.axhline(v_, color=F.SOFT, lw=0.4, ls=":")
        ax.set_title(title, fontsize=6.4, pad=3)
        ax.set_xlabel("CSD (the mouse's DS2 sink = −1)", fontsize=5.8)
        frame_ticks(ax, k == 0)
    F.letter(fig, 0.5, GB[0], "b", "Share of each mouse's DS1s that the rule built from the other controls calls DS1",
             width=5.3)
    ab = F.axes_in(fig, 0.9, GB[1] - 0.15, 4.75, GB[2])
    for k, l in enumerate(DS1_MICE):
        x = k + (0.6 if l in PTEN else 0)
        ab.bar(x, 100 * B.PER.loc[l, "rule_ds1"], color=F.C_CTL if l in CTL else F.color_of(l), width=0.7, lw=0)
        ab.text(x, 100 * B.PER.loc[l, "rule_ds1"] + 2, "%.0f" % (100 * B.PER.loc[l, "rule_ds1"]), ha="center", fontsize=5.4)
    ab.set_ylim(0, 112)
    ab.set_xticks([k + (0.6 if l in PTEN else 0) for k, l in enumerate(DS1_MICE)])
    ab.set_xticklabels(DS1_MICE, fontsize=6)
    ab.tick_params(axis="x", length=0)
    ab.set_ylabel("DS1s recognized\nas DS1 (%)")
    F.letter(fig, 0.5, GC[0], "c", "How closely each mouse's DS1s match the other controls' DS1 (cosine): m3's point the "
             "opposite way", width=5.3)
    ac = F.axes_in(fig, 0.9, GC[1], 3.15, GC[2])
    B.single_case(ac, "ds1_match", "DS1 match to\ncontrols (cosine)")
    ac.axhline(0, color=F.FAINT, lw=0.6, ls=":")
    ae = F.axes_in(fig, 4.65, GC[1], 1.0, GC[2])
    B.either_panel(ae, "ds1_match")
    F.letter(fig, 0.5, GD[0], "d", "m3 and m8 up close: their DS1 (orange) against their DS2 (blue) and the controls' "
             "DS1 (gray)", width=5.3)
    tpl = np.nanmean([own_scaled(l, (1,)) for l in cm], axis=0)
    for k, l in enumerate(("m26", "m3", "m8")):
        ax = F.axes_in(fig, 0.9 + k * 1.6, GD[1], 1.3, GD[2])
        if l != "m26":
            ax.plot(tpl, UG, color=F.FAINT, lw=2.2)
        ax.plot(own_scaled(l, (2,)), UG, color=C2, lw=1.0)
        ax.plot(own_scaled(l, (1,)), UG, color=C1, lw=1.2)
        ax.set_ylim(1.6, -0.6); ax.set_xlim(-1.3, 1.3)
        ax.axvline(0, color=F.FAINT, lw=0.4)
        for v_ in (0, 1):
            ax.axhline(v_, color=F.SOFT, lw=0.4, ls=":")
        frame_ticks(ax, k == 0)
        ax.set_title(l + (" (control)" if l in CTL else " (%.0f%% KO)" % F.ko(l)), fontsize=6, pad=2,
                     color=F.C_CTL if l in CTL else F.color_of(l))
    rr = r("ds1_match")
    rd = vals("rule_ds1")
    B.text_column(fig, GA[0], blocks(
        "A DS1 is a smaller sink beyond the DS2 sink on both blades, and it looks the same in every control with DS1s: "
        "the rule built from the other controls recognizes every one of their DS1s (100%).",
        "In four PTEN mice it recognizes all of them (m1, m28, m7) or nearly (m33, %.0f%%). In three it does not: m13 "
        "(%.0f%%), m8 (%.0f%%) and m3 (%.0f%%), whose DS1s carry their sink where control DS1s carry a source." % (
            100 * rd["m33"], 100 * rd["m13"], 100 * rd["m8"], 100 * rd["m3"]),
        "As signature 3: own-axis CSD at the peak, unit length, cosine to the other controls' average DS1 and DS2; a DS1 "
        "is recognized when it matches the DS1 average better. Only mice with 5 or more DS1s (3 for the match).",
        "DS1 recognized: either direction %s. DS1 match: m3 %.2f against controls %.2f to %.2f (m3 alone %s); either "
        "direction %s." % (P(r("rule_ds1").either_p), vals("ds1_match")["m3"], ctl_range("ds1_match")[0],
                           ctl_range("ds1_match")[1], P(rr.ch_m3), P(rr.either_p)),
        "Four controls make enough DS1s to average, so the control DS1 is a four-mouse picture. m8 and m13 have 5 and 6 "
        "DS1s."))
    B.save(fig, "06_s4_ds1_identity")


# ============================================================================== S5 DS1 beyond DS2
def s5():
    fig, y = F.page("In controls DS1's sink lies beyond DS2's on both blades by a set share; m13 flips the order, m3's "
                    "lower blade loses the gap", kick(5, "WHERE DS1 SITS"), 7)
    legend(fig, y + 0.05)
    F.letter(fig, 0.5, GA[0], "a", "DS1 (orange) and DS2 (blue) of two controls and two PTEN mice, each on its own axis",
             width=5.3)
    for k, l in enumerate(("m26", "m61", "m13", "m3")):
        ax = F.axes_in(fig, 0.9 + k * 1.22, GA[1], 1.05, GA[2])
        ax.plot(own_scaled(l, (2,)), UG, color=C2, lw=1.1)
        ax.plot(own_scaled(l, (1,)), UG, color=C1, lw=1.1)
        ax.set_ylim(1.6, -0.6); ax.set_xlim(-1.3, 1.3)
        ax.axvline(0, color=F.FAINT, lw=0.4)
        for v_ in (0, 1):
            ax.axhline(v_, color=F.SOFT, lw=0.4, ls=":")
        frame_ticks(ax, k == 0)
        ax.set_title(l + (" (control)" if l in CTL else " (%.0f%% KO)" % F.ko(l)), fontsize=6, pad=2,
                     color=F.C_CTL if l in CTL else F.color_of(l))
        ax.set_xlabel("CSD (own DS2 = −1)", fontsize=5.6)
    F.letter(fig, 0.5, GB[0], "b", "How far DS1's sink lies beyond DS2's, outward, as a share of the recording's span",
             width=5.3)
    for k, (m, lab_) in enumerate((("up_offset12", "upper blade"), ("lo_offset12", "lower blade"))):
        ax = F.axes_in(fig, 0.9 + k * 2.6, GB[1] - 0.15, 2.15, GB[2])
        B.single_case(ax, m, "%s: DS1 beyond\nDS2 (share of span)" % lab_)
        ax.axhline(0, color=F.FAINT, lw=0.6, ls=":")
        ax.tick_params(axis="x", labelsize=4.8)
    F.letter(fig, 0.5, GC[0], "c", "Each DS's two blades placed between the mouse's own DS2 (0) and DS1 (1) depths "
             "(▲ upper, ▼ lower)", width=5.3)
    ad = F.axes_in(fig, 0.9, GC[1], 4.75, GC[2])
    for k, l in enumerate(DS1_MICE):
        d = EV[(EV.lab == l) & (EV.type.isin([1, 2]))]
        x = k + (0.7 if l in PTEN else 0)
        for b, off, mk in (("up", -0.15, "^"), ("lo", 0.15, "v")):
            vv = d[b + "_rel12"].to_numpy()
            t = d.type.to_numpy()
            jit = (np.random.RandomState(k).rand(vv.size) - 0.5) * 0.18
            ad.scatter(x + off + jit[t == 2], vv[t == 2], s=2, color=C2, alpha=0.25, lw=0, marker=mk)
            ad.scatter(x + off + jit[t == 1], vv[t == 1], s=6, color=C1, alpha=0.9, lw=0, marker=mk)
    for v_ in (0, 1):
        ad.axhline(v_, color=F.FAINT, lw=0.5, ls=":")
    ad.axhline(0.5, color=F.LEADER, lw=0.5)
    ad.set_ylim(-1.5, 2.5)
    ad.set_xticks([k + (0.7 if l in PTEN else 0) for k, l in enumerate(DS1_MICE)])
    ad.set_xticklabels(DS1_MICE, fontsize=6)
    ad.tick_params(axis="x", length=0)
    ad.set_ylabel("0 = own DS2 depth,\n1 = own DS1 depth", fontsize=6)
    F.letter(fig, 0.5, GD[0], "d", "DSs whose two blades disagree (one at DS1 depth, the other at DS2 depth): m3 most",
             width=5.3)
    ae = F.axes_in(fig, 0.9, GD[1], 2.1, GD[2])
    vd = {l: 100 * x for l, x in vals("discord").items()}
    F.dots(ae, vd, {l: ("CTL" if l in CTL else "PTEN") for l in LABS}, ["CTL", "PTEN"], xlabels=["Control", "PTEN"],
           ylabel="blades disagree (%)", names=("m3", "m59", "m8"))
    ou, ol = vals("up_offset12"), vals("lo_offset12")
    B.text_column(fig, GA[0], blocks(
        "In every control with DS1s the DS1 sink lies farther out than the DS2 sink on both blades, by %.2f to %.2f of "
        "the recording's span on the upper blade and %.2f to %.2f on the lower: the lateral entorhinal input lands "
        "beyond the medial." % (ctl_range("up_offset12") + ctl_range("lo_offset12")),
        "m13's DS1 sink lies inside DS2's on both blades (%.2f, %.2f): the order is flipped. m3's lower-blade DS1 and DS2 "
        "sinks coincide (%.2f), and %.0f%% of its DSs put one blade at DS1 depth and the other at DS2 depth. m7's DS1 "
        "lies farther out than any control's (lower %.2f)." % (
            ou["m13"], ol["m13"], ol["m3"], 100 * vals("discord")["m3"], ol["m7"]),
        "Positions are on the recording's own axis (0 = its upper DS sink, 1 = its lower), so a distance is a share of "
        "its span whatever the probe's angle. Outward = away from the other blade. c: every DS; d: the share of DSs whose "
        "two blades fall on opposite sides of 0.5 in c.",
        "Upper blade: m13 alone %s; IED groups %s. Lower blade: m13 alone %s, m7 %s. Blades disagree: PTEN vs control %s "
        "(control m59 %.0f%%)." % (P(r("up_offset12").ch_m13), P(r("up_offset12").IED3_p), P(r("lo_offset12").ch_m13),
                                   P(r("lo_offset12").ch_m7), P(r("discord").PTEN_vs_CTL_p), 100 * vals("discord")["m59"]),
        "Needs 3 or more DS1s (offsets) or 5 (c, d). Disagreeing blades also occur in one control (m59)."))
    B.save(fig, "07_s5_where_ds1_sits")


# ============================================================================== S6 cells
def s6():
    fig, y = F.page("Control cells sign the split, quiet on DS1 and firing on DS2; in m7 and m3 the cells fire on both",
                    kick(6, "THE CELLS' SIGNATURE"), 8)
    legend(fig, y + 0.05)
    E = B.PS["edges"]
    cen = (E[:-1] + E[1:]) / 2 * 1000
    for row, (mice, yy, head) in enumerate(((["m26", "m61", "m60", "m59"], GA[0], "Controls: DS2s (blue) move the "
                                             "cells; DS1s (orange) barely"),
                                            (["m33", "m1", "m7", "m3"], GB[0] - 0.25, "PTEN: m33 and m1 like the controls; "
                                             "m7's and m3's DS1s fire as hard or nearly"))):
        F.letter(fig, 0.5, yy, "ab"[row], head, width=5.3)
        for k, l in enumerate(mice):
            ax = F.axes_in(fig, 0.9 + k * 1.22, yy + 0.3, 1.05, 1.15)
            H = B.PS["ks|" + l].astype(float)
            t = EV[EV.lab == l].type.to_numpy()
            for typ, col in ((2, C2), (1, C1)):
                mm = H[t == typ].mean(0)
                base = mm[(cen >= -100) & (cen < -50)].mean()
                ax.plot(cen, np.log2((np.convolve(mm, np.ones(3) / 3, "same") + 1e-3) / max(base, 1e-3)), color=col, lw=1.0)
            ax.axvline(0, color=F.FAINT, lw=0.5); ax.axhline(0, color=F.FAINT, lw=0.5, ls=":")
            ax.set_xlim(-50, 80); ax.set_ylim(-2, 4.5)
            if k:
                ax.set_yticklabels([])
            else:
                ax.set_ylabel("spikes over\nbaseline (log2)", fontsize=6)
            ax.set_title("%s (%s)" % (l, "control" if l in CTL else "%.0f%% KO" % F.ko(l)), fontsize=6, pad=2,
                         color=F.C_CTL if l in CTL else F.color_of(l))
            ax.set_xlabel("ms from the DS peak", fontsize=5.8)
    F.letter(fig, 0.5, GC[0], "c", "How well the cells tell DS1 from DS2 (AUC; 1 = every DS1 quieter): m7 and m3 below "
             "every control", width=5.3)
    ac = F.axes_in(fig, 0.9, GC[1], 3.15, GC[2])
    B.single_case(ac, "cells_auc12", "cells tell DS1\nfrom DS2 (AUC)")
    ac.axhline(0.5, color=F.FAINT, lw=0.6, ls=":")
    F.letter(fig, 0.5, GD[0], "d", "Cell recruitment on DS1s and DS2s, mouse by mouse", width=5.3)
    ad = F.axes_in(fig, 0.9, GD[1] + 0.1, 4.75, GD[2] - 0.1)
    pair_dots(ad, "mua_rec|DS1|median", "mua_rec|DS2|median", DS1_MICE, "cells (log2\nover baseline)")
    ad.axhline(0, color=F.FAINT, lw=0.6, ls=":")
    ra = r("cells_auc12")
    va = vals("cells_auc12")
    B.text_column(fig, GA[0], blocks(
        "The dentate cells are the second witness of the split: they stay nearly silent on a DS1 and fire hard on a DS2. "
        "The cells alone tell the two apart with AUC %.2f to %.2f." % ctl_range("cells_auc12"),
        "m8, m13 and m28 keep that signature fully; m1 (%.2f) and m33 (%.2f) a little weaker. In m7 (%.2f) and m3 (%.2f) "
        "the DS1s recruit the cells almost as much as the DS2s, so the cells no longer separate the types." % (
            va["m1"], va["m33"], va["m7"], va["m3"]),
        "a, b: Kilosort units inside the DS frame, spikes per 1 ms around every DS of each type over the pre-DS baseline. "
        "c: the AUC of each DS's recruitment (threshold crossings, −10..+15 ms over baseline), DS2s against DS1s. "
        "d: each mouse's median recruitment on its DS1s and on its DS2s.",
        "AUC: m7 alone %s, m3 alone %s; either direction %s. DS1 recruitment: controls %.2f to %.2f, m7 %.2f, m3 %.2f." % (
            P(ra.ch_m7), P(ra.ch_m3), P(ra.either_p), ctl_range("mua_rec|DS1|median")[0],
            ctl_range("mua_rec|DS1|median")[1], vals("mua_rec|DS1|median")["m7"], vals("mua_rec|DS1|median")["m3"]),
        "Only 4 controls have enough DS1s; the step-3 split itself used these cells, so a mouse whose cells do not "
        "separate the types was typed mainly by its sinks."))
    B.save(fig, "08_s6_cells")


# ============================================================================== S7 bursts
def s7():
    fig, y = F.page("In controls a DS1's spikes come in bursts far less often than a DS2's; the more knockout, the more "
                    "DS1s burst, and in m3, m7 and m13 the two types look alike", kick(7, "BURSTS"), 9)
    legend(fig, y + 0.05)
    F.letter(fig, 0.5, GA[0], "a", "Share of the DS window's Kilosort spikes that come in bursts, DS1s and DS2s, each "
             "mouse with 5 or more DS1s", width=5.3)
    aa = F.axes_in(fig, 0.9, GA[1] + 0.1, 4.75, GA[2] - 0.1)
    pair_dots(aa, "ks_burst_share|DS1", "ks_burst_share|DS2", DS1_MICE, "spikes in bursts\n(share)")
    F.letter(fig, 0.5, GB[0], "b", "DS1 burst share against knockout", width=5.3)
    ab = F.axes_in(fig, 0.9, GB[1] - 0.1, 2.3, GB[2])
    F.ko_scatter(ab, vals("ks_burst_share|DS1"), ylabel="DS1 spikes\nin bursts (share)")
    rb = r("ks_burst_share|DS1")
    ab.set_title("PTEN ρ %+.2f, %s" % (rb.KO_dose_PTEN_effect, P(rb.KO_dose_PTEN_p)), fontsize=5.8, color=F.SOFT,
                 loc="left", pad=3)
    F.letter(fig, 0.5, GC[0], "c", "The gap between the types (DS2 minus DS1 burst share): m3, m7 and m13 below every "
             "control (the band from 4 controls is wide)", width=5.3)
    ac = F.axes_in(fig, 0.9, GC[1], 3.15, GC[2])
    B.single_case(ac, "ks_burst_d12", "DS2 minus DS1\nburst share")
    ac.axhline(0, color=F.FAINT, lw=0.6, ls=":")
    F.letter(fig, 0.5, GD[0], "d", "A dentate unit's extra chance of firing in a DS1 window (median unit): no group "
             "difference, m7 highest", width=5.3)
    ad = F.axes_in(fig, 0.9, GD[1], 2.1, GD[2])
    vp = vals("unit_part|DS1")
    F.dots(ad, vp, {l: ("CTL" if l in CTL else "PTEN") for l in LABS}, ["CTL", "PTEN"], xlabels=["Control", "PTEN"],
           ylabel="DS1 window minus\nbaseline chance", names=("m7", "m3", "m1"))
    ad.axhline(0, color=F.FAINT, lw=0.6, ls=":")
    F.defer_brackets(ad, [(0, 1, float(r("unit_part|DS1").PTEN_vs_CTL_p))], show_ns=True)
    vd = vals("ks_burst_d12")
    B.text_column(fig, GA[0], blocks(
        "A burst (a spike within 6 ms of the same unit's previous spike) is how a granule cell answers strong input. In "
        "controls %.0f%% to %.0f%% of a DS2's spikes are bursts, and far fewer of a DS1's: the gap is %.2f to %.2f." % (
            100 * ctl_range("ks_burst_share|DS2")[0], 100 * ctl_range("ks_burst_share|DS2")[1],
            ctl_range("ks_burst_d12")[0], ctl_range("ks_burst_d12")[1]),
        "In PTEN mice the DS1's burst share climbs with knockout, and in m3 (%.2f), m7 (%.2f) and m13 (%.2f) the gap "
        "almost closes: DS1s set off bursts like DS2s do." % (vd["m3"], vd["m7"], vd["m13"]),
        "Kilosort 4 units inside the DS frame (all 16 mice; m61, m60, m59 sorted for this menu with the lab's settings). "
        "Spikes counted in the DS window (−10..+15 ms). d: each unit's chance of a spike in a DS1 window minus its "
        "chance in any window of that length; the mouse's median unit.",
        "DS1 burst share against knockout: ρ %+.2f, %s. Gap: outside the 4-control band on its own: %s. Unit DS1 "
        "participation: PTEN vs control %s." % (rb.KO_dose_PTEN_effect, P(rb.KO_dose_PTEN_p),
                         ", ".join(l for l in PTEN if r("ks_burst_d12")["ch_" + l] < 0.05) or "none",
                         P(r("unit_part|DS1").PTEN_vs_CTL_p)),
        "Four controls have enough DS1s. Bursts by an ISI rule include any fast-firing unit, interneurons too."))
    B.save(fig, "09_s7_bursts")


# ============================================================================== S8 timing
def s8():
    fig, y = F.page("A control DS1 reaches the upper blade 1–3 ms before the lower; in PTEN mice that order is "
                    "lost, while DS2 timing never changes", kick(8, "TIMING"), 10)
    legend(fig, y + 0.05)
    F.letter(fig, 0.5, GA[0], "a", "Every DS1's sink followed at its own upper- and lower-blade contact (each scaled to "
             "its peak)", width=5.3)
    for k, l in enumerate(("m26", "m59", "m8", "m3")):
        ax = F.axes_in(fig, 0.9 + k * 1.22, GA[1], 1.05, GA[2])
        tm, up, lo = B.time_courses(l, (1,))
        for X, col, ls, lab_ in ((up, F.INK, "-", "upper"), (lo, C2, "--", "lower")):
            mm = X.mean(0)
            ax.plot(tm, mm / mm[np.abs(tm) <= 8].max(), color=col, lw=1.1, ls=ls, label=lab_)
        ax.axvline(0, color=F.FAINT, lw=0.5)
        ax.set_xlim(-15, 20); ax.set_ylim(-0.4, 1.1)
        if k:
            ax.set_yticklabels([])
        else:
            ax.set_ylabel("DS1 sink (scaled)", fontsize=6)
            ax.legend(fontsize=5.4, frameon=False, loc="lower right", handlelength=1.6)
        lg = vals("lag|DS1|median")[l]
        ax.set_title("%s (%s)\nlower %s upper by %.1f ms" % (l, "control" if l in CTL else "%.0f%% KO" % F.ko(l),
                                                             "after" if lg > 0 else "before", abs(lg)), fontsize=5.8,
                     pad=2, color=F.C_CTL if l in CTL else F.color_of(l))
        ax.set_xlabel("ms from the DS peak", fontsize=5.8)
    F.letter(fig, 0.5, GB[0], "b", "Lower-blade minus upper-blade sink peak time, DS1 (orange) and DS2 (blue), each mouse",
             width=5.3)
    ab = F.axes_in(fig, 0.9, GB[1] - 0.05, 4.75, GB[2] - 0.05)
    pair_dots(ab, "lag|DS1|median", "lag|DS2|median", DS1_MICE, "lower minus upper\nsink peak (ms)")
    ab.axhline(0, color=F.FAINT, lw=0.6, ls=":")
    F.letter(fig, 0.5, GC[0], "c", "DS1 lag, mouse by mouse: m8 earliest; m1, m13 and m3 at zero or below", width=5.3)
    ac = F.axes_in(fig, 0.9, GC[1], 3.15, GC[2])
    B.single_case(ac, "lag|DS1|median", "DS1: lower minus\nupper (ms)")
    ac.axhline(0, color=F.FAINT, lw=0.6, ls=":")
    ac2 = F.axes_in(fig, 4.65, GC[1], 1.0, GC[2])
    vv = vals("lag|DS1|median")
    F.dots(ac2, vv, {l: ("CTL" if l in CTL else "PTEN") for l in LABS}, ["CTL", "PTEN"], xlabels=["Ctl", "PTEN"],
           ylabel="ms")
    F.defer_brackets(ac2, [(0, 1, float(r("lag|DS1|median").PTEN_vs_CTL_p))])
    F.letter(fig, 0.5, GD[0], "d", "DS2: no change in any grouping", width=5.3)
    F.three_ways(fig, 0.9, GD[1] + 0.2, 4.75, GD[2] - 0.2, vals("lag|DS2|median"), "DS2: lower minus\nupper (ms)")
    rl = r("lag|DS1|median")
    B.text_column(fig, GA[0], blocks(
        "A DS1 sweeps the dentate: its sink peaks in the upper blade first and in the lower %.1f to %.1f ms later. A DS2 "
        "hits both blades within a fraction of a millisecond." % ctl_range("lag|DS1|median"),
        "In PTEN mice the DS1 sweep is gone in four of seven: the lower blade ties (m13, %.1f ms) or leads (m8 %.1f, m3 "
        "%.1f, m1 %.1f). DS2 timing is untouched." % (vv["m13"], vv["m8"], vv["m3"], vv["m1"]),
        "Each DS's sink is followed at its own deepest upper-blade and lower-blade contact, found per DS inside the "
        "recording's own frame; peak times come from the 1 kHz CSD with sub-sample interpolation. The mouse's median. "
        "Time does not depend on the probe's angle.",
        "DS1: PTEN vs control %s; IED+ vs control %s; high knockout vs control %s; m8 alone %s. DS2: PTEN vs control %s." % (
            P(rl.PTEN_vs_CTL_p), P(rl.IEDpos_vs_CTL_p), P(rl.highKO_vs_CTL_p), P(rl.ch_m8),
            P(r("lag|DS2|median").PTEN_vs_CTL_p)),
        "Four controls and seven PTEN mice have enough DS1s. A 1 ms lead is one sample of the 1 kHz CSD; the sub-sample "
        "peak makes it measurable, not large."))
    B.save(fig, "10_s8_timing")


# ============================================================================== S9 how many
def s9():
    s_ = vals("ds1_share")
    cmax = max(s_[l] for l in CTL)
    fig, y = F.page("How many DS1s a mouse makes: %.1f–%.1f%% of DSs in controls, and the IED+ mice stay in that "
                    "range; two IED− mice make far more, m33 %.1f and m7 %.1f times the most of any control" % (
                        100 * min(s_[l] for l in CTL), 100 * cmax, s_["m33"] / cmax, s_["m7"] / cmax),
                    kick(9, "HOW MANY DS1s"), 11)
    legend(fig, y + 0.05)
    v = {l: 100 * x for l, x in vals("ds1_share").items()}
    F.letter(fig, 0.5, GA[0], "a", "DS1 share of each mouse's typed DSs: IED− above IED+", width=5.3)
    F.three_ways(fig, 0.9, GA[1] + 0.25, 4.75, GA[2] - 0.2, v, "DS1s (% of DS1 + DS2)", names_ied=("m33", "m7", "m5"))
    F.letter(fig, 0.5, GB[0], "b", "Check: the share the control rule calls DS1 tracks step 3's, so m33's and m7's many "
             "DS1s are control-like DS1s", width=5.3)
    ab = F.axes_in(fig, 0.9, GB[1] - 0.1, 2.3, GB[2])
    vr = {l: 100 * x for l, x in vals("rule_ds1_share").items()}
    for l in LABS:
        F.mouse_dot(ab, v[l], vr[l], l)
    F.defer_labels(ab, [(v[l], vr[l]) for l in ("m33", "m7", "m26", "m61")], ["m33", "m7", "m26", "m61"])
    F.note_y(ab, list(vr.values()))
    mx = max(max(v.values()), max(vr.values())) * 1.08
    ab.plot([0, mx], [0, mx], color=F.FAINT, lw=0.6, ls=":")
    ab.set_xlabel("DS1 share, step 3 (%)")
    ab.set_ylabel("DS1 share, control\nrule (%)")
    ab2 = F.axes_in(fig, 3.65, GB[1] - 0.1, 2.0, GB[2])
    vrate = vals("ds1_rate")
    F.dots(ab2, vrate, {l: F.subgroup(l) for l in LABS}, ["CTL", "IED-", "IED+"], xlabels=["Ctl", "IED−", "IED+"],
           ylabel="DS1s per minute", names=("m33", "m7"))
    F.letter(fig, 0.5, GC[0], "c", "Mouse by mouse, and in either direction", width=5.3)
    ac = F.axes_in(fig, 0.9, GC[1], 3.15, GC[2])
    B.PER["ds1_share_pct"] = B.PER["ds1_share"] * 100
    B.RES.loc["ds1_share_pct"] = B.RES.loc["ds1_share"]
    B.single_case(ac, "ds1_share_pct", "DS1s (% of typed DSs)")
    ae = F.axes_in(fig, 4.65, GC[1], 1.0, GC[2])
    B.either_panel(ae, "ds1_share")
    F.letter(fig, 0.5, GD[0], "d", "Over the session: each mouse's DS1s as ticks in time (first 30 minutes)", width=5.3)
    ad = F.axes_in(fig, 0.9, GD[1], 4.75, GD[2])
    order = CTL + PTEN
    for k, l in enumerate(order):
        d = EV[EV.lab == l]
        t1 = d[d.type == 1].t.to_numpy() / 60
        ad.vlines(t1[t1 <= 30], k - 0.35, k + 0.35, color=F.C_CTL if l in CTL else F.color_of(l), lw=0.8)
    ad.set_yticks(range(len(order)))
    ad.set_yticklabels(order, fontsize=5.2)
    ad.set_ylim(len(order) - 0.5, -0.5)
    ad.set_xlim(0, 30)
    ad.set_xlabel("minutes into the session")
    rs = r("ds1_share")
    B.text_column(fig, GA[0], blocks(
        "DS1s are the rarer type: %.1f%% to %.1f%% of typed DSs, and three controls (m22, m21, m2) make one or two in "
        "half an hour." % (100 * ctl_range("ds1_share")[0], 100 * ctl_range("ds1_share")[1]),
        "The IED+ mice stay in the control range (%.1f%% to %.1f%%; m5 none). Two IED− mice make many: m33 %.0f%% and "
        "m7 %.0f%%, "
        "and a rule built only from control DS1s finds the same share in them, so these are DS1s of the control kind." % (
            100 * min(vals("ds1_share")[l] for l in PTEN if F.subgroup(l) == "IED+"),
            100 * max(vals("ds1_share")[l] for l in PTEN if F.subgroup(l) == "IED+"), v["m33"], v["m7"]),
        "DS1 share = DS1s / (DS1s + DS2s) at step 3. b: step-3 share against the share the other-controls rule calls "
        "DS1 (signature 4); the dotted line is equality. d: every DS1 in the first 30 minutes.",
        "DS1 share: IED groups %s; IED− vs IED+ %s; either direction %s. Control-rule share: IED groups %s." % (
            P(rs.IED3_p), P(rs.IEDpos_vs_IEDneg_p), P(rs.either_p), P(r("rule_ds1_share").IED3_p)),
        "A DS1 has to be detected as a DS first; small DS1s may be missed in recordings with weak sinks (m3, m7)."))
    B.save(fig, "11_s9_how_many")


# ============================================================================== S10 scorecard
CHECKS = [
    ("crisp split", "sep_step3", "min"),
    ("sinks and cells agree", "conflict", "max"),
    ("DS2 recognized", "rule_ds2", "min"),
    ("DS1 recognized", "rule_ds1", "min"),
    ("DS1 beyond DS2, upper", "up_offset12", "min"),
    ("DS1 beyond DS2, lower", "lo_offset12", "min"),
    ("cells quiet on DS1", "cells_auc12", "min"),
    ("DS1 bursts low", "ks_burst_share|DS1", "max"),
    ("DS1 upper blade first", "lag|DS1|median", "min"),
    ("DS1 share in range", "ds1_share", "both"),
]


def score(l, measure, how):
    """inside the 95% band where a new control would fall (Crawford-Howell, built from the controls OTHER than this
    mouse); one-sided for checks with a good direction. Where those controls all share one value (a share of 100%),
    the band is that value +- 2 points."""
    from scipy import stats as st_
    v = vals(measure)
    x = v[l]
    ref = np.array([v[q] for q in CTL if q != l and np.isfinite(v[q])])
    if not np.isfinite(x) or ref.size < 3:
        return None
    mu, sd = ref.mean(), ref.std(ddof=1)
    h = st_.t.ppf(0.975, ref.size - 1) * sd * np.sqrt(1 + 1.0 / ref.size) if sd > 0 else 0.02
    lo, hi = mu - h, mu + h
    if how == "min":
        return bool(x >= lo)
    if how == "max":
        return bool(x <= hi)
    return bool(lo <= x <= hi)


def s10():
    order = CTL + PTEN
    S = {(l, j): score(l, m, how) for l in order for j, (_n, m, how) in enumerate(CHECKS)}
    broke = {l: sum(1 for j in range(len(CHECKS)) if S[(l, j)] is False) for l in order}
    told = {l: sum(1 for j in range(len(CHECKS)) if S[(l, j)] is not None) for l in order}
    many = sorted([l for l in PTEN if broke[l] >= 3], key=lambda l: -broke[l])
    none = [l for l in PTEN if broke[l] == 0 and told[l] >= 8]
    cmax = max(broke[l] for l in CTL)
    fig, y = F.page("The scorecard: controls break at most %d of the ten signatures; %d PTEN mice break %d to %d, each a "
                    "different set, while %s keep the control split" % (
                        cmax, len(many), min(broke[l] for l in many), max(broke[l] for l in many), " and ".join(none)),
                    kick(10, "THE SCORECARD"), 12)
    legend(fig, y + 0.05)
    F.letter(fig, 0.5, GA[0], "a", "Each mouse against the band where a new control would fall (built from the OTHER "
             "controls): green inside, red outside, gray too few DS1s to tell", width=5.3)
    ax = F.axes_in(fig, 1.85, GA[1] + 0.05, 3.8, 4.4)
    import matplotlib.patches as mp
    for i, l in enumerate(order):
        for j in range(len(CHECKS)):
            s = S[(l, j)]
            fc = "#f2f3f5" if s is None else ("#dcebdc" if s else "#f3cfcf")
            ax.add_patch(mp.Rectangle((j - 0.5, i - 0.5), 1, 1, fc=fc, ec="white", lw=1.2))
            ax.text(j, i, "–" if s is None else ("✓" if s else "✗"), ha="center", va="center",
                    fontsize=8, color=F.FAINT if s is None else ("#2e7d32" if s else "#c62828"), weight="bold",
                    fontfamily="DejaVu Sans")
    ax.set_xlim(-0.5, len(CHECKS) - 0.5); ax.set_ylim(len(order) - 0.5, -0.5)
    ax.set_xticks(range(len(CHECKS)))
    ax.set_xticklabels([c[0] for c in CHECKS], rotation=55, ha="right", rotation_mode="anchor", fontsize=6)
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels(["%s%s" % (l, "" if l in CTL else "  %.0f%%" % F.ko(l)) for l in order], fontsize=6.3)
    for t, l in zip(ax.get_yticklabels(), order):
        t.set_color(F.C_CTL if l in CTL else F.color_of(l))
    ax.tick_params(length=0)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.axhline(len(CTL) - 0.5, color=F.INK, lw=0.8)
    yb = GA[1] + 5.85
    F.letter(fig, 0.5, yb, "b", "Signatures broken per mouse, of those that can be told", width=5.3)
    ab = F.axes_in(fig, 0.9, yb + 0.28, 4.75, 1.25)
    for k, l in enumerate(order):
        x = k + (0.6 if l in PTEN else 0)
        ab.bar(x, broke[l], color=F.C_CTL if l in CTL else F.color_of(l), width=0.7, lw=0)
        ab.text(x, broke[l] + 0.08, "%d/%d" % (broke[l], told[l]), ha="center", fontsize=5.2, color=F.SOFT)
    ab.set_xticks([k + (0.6 if l in PTEN else 0) for k, l in enumerate(order)])
    ab.set_xticklabels(order, fontsize=5.8)
    ab.tick_params(axis="x", length=0)
    ab.set_ylabel("signatures broken")
    ab.set_ylim(0, max(broke.values()) + 1)
    which = {l: [CHECKS[j][0] for j in range(len(CHECKS)) if S[(l, j)] is False] for l in order}
    B.text_column(fig, GA[0], [
        ("What it adds up to", "The ten signatures hang together in controls: no control falls outside the band on "
         "more than %d. In PTEN mice the bundle comes apart, and differently each time: %s. %s keep every signature "
         "they can be tested on." % (cmax, "; ".join("%s breaks %s" % (l, ", ".join(which[l])) for l in many),
                                     " and ".join(none))),
        ("How to read it", "A check passes when the mouse sits inside the 95% band where a new control would fall, built "
         "from the controls other than itself (Crawford–Howell), one-sided where only one direction is a break "
         "(e.g. a crisper split is never a fail). Where the other controls all share one value (100% of DS1s recognized) "
         "the band is ±2 points. Checks that need DS1s need 3 to 5; mice without show gray."),
        ("Numbers", "Broken / testable: %s." % "; ".join("%s %d/%d" % (l, broke[l], told[l]) for l in order)),
        ("Why it matters", "A typical DS1/DS2 split is a bundle: two sink positions, two shapes, two firing patterns, a "
         "timing order, a rate, and agreement between sinks and cells. A sparse PTEN knockout pulls the bundle apart, and "
         "where it pulls differs from mouse to mouse."),
        ("Caveats", "Bands built from 3 controls (the DS1 checks) are wide, so those checks are lenient; the formal tests "
         "are on the signature pages. Treat the card as a map of where each mouse departs."),
    ])
    B.save(fig, "12_s10_scorecard")


# ============================================================================== COVER
ROWS = [
    ("1", "A crisp split", "Separation 0.82–0.93; every DS1 stable; no DS3", "m8 and m3 never separate; DS3s only in PTEN",
     lambda: "m3 alone %s; DS3 high KO %s" % (P(r("sep_step3").ch_m3), P(r("n_ds3").highKO_vs_CTL_p)), 3),
    ("2", "Every route agrees", "Sinks and cells disagree on 0–6% of DSs", "m33 20%, m3 12%, m7 11%; DS1 sinks, DS2 cells",
     lambda: "IED groups %s" % P(r("conflict").IED3_p), 4),
    ("3", "DS2, the anchor", "Same DS2 in every control", "Still 97–100% control-like in every PTEN mouse",
     lambda: "DS2 match, either %s" % P(r("ds2_match").either_p), 5),
    ("4", "What a DS1 is", "A control rule recognizes 100% of control DS1s", "m3 30%, m8 60%, m13 83%; m3's DS1 inverted",
     lambda: "either %s; m3 alone %s" % (P(r("rule_ds1").either_p), P(r("ds1_match").ch_m3)), 6),
    ("5", "Where DS1 sits", "Beyond DS2 on both blades by a set share", "m13 flipped; m3's lower blade merged",
     lambda: "m13 alone %s" % P(r("up_offset12").ch_m13), 7),
    ("6", "The cells' signature", "Quiet on DS1, firing on DS2 (AUC 0.88–0.97)", "m7 and m3 fire on both (AUC 0.66)",
     lambda: "m7, m3 alone %s, %s" % (P(r("cells_auc12").ch_m7), P(r("cells_auc12").ch_m3)), 8),
    ("7", "Bursts", "DS1s burst far less than DS2s", "DS1 bursts rise with knockout; the gap closes",
     lambda: "ρ %+.2f, %s" % (r("ks_burst_share|DS1").KO_dose_PTEN_effect, P(r("ks_burst_share|DS1").KO_dose_PTEN_p)), 9),
    ("8", "Timing", "DS1 upper blade first by 1–3 ms", "Lower ties or leads in 4 of 7; DS2 unchanged",
     lambda: "PTEN vs control %s" % P(r("lag|DS1|median").PTEN_vs_CTL_p), 10),
    ("9", "How many DS1s", "0.4–8.5% of DSs", "IED+ in range; m33 23%, m7 13%",
     lambda: "IED groups %s; either %s" % (P(r("rule_ds1_share").IED3_p), P(r("ds1_share").either_p)), 11),
    ("10", "The scorecard", "Each control breaks at most 1 of 10", "m3 5, m7 4, m8 3, m33 3, m13 3; m1, m28 none",
     lambda: "all ten at once", 12),
]


def cover():
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(8.5, 11))
    F.put(fig, 0.6, 0.55, "BARRY LAB · DS1 AND DS2 · THE ZOOMED-OUT STORY · 2026-12-14", 7.4, size=7,
          color=F.C_POS, weight="bold")
    h = F.put(fig, 0.6, 0.78, "DS1 and DS2: a typical, easy split in every control, and the ten ways PTEN mice break it",
              7.3, size=19, weight="bold", line=1.12)
    y = 0.78 + h + 0.12
    y += F.put(fig, 0.6, y, "16 mice, one baseline recording each (7 controls, 9 sparse PTEN knockouts). Every DS typed by "
               "the final pipeline up to step 3 (ICA + Kilosort); nothing removed. Depth only ever on each recording's "
               "own axis. Exploratory: one number per mouse, generous tests, no correction.", 7.3, size=8.6,
               color=F.SOFT, line=1.3) + 0.22
    F.put(fig, 0.6, y, "The story in one paragraph", 7.3, size=9, weight="bold")
    y += 0.26
    y += F.put(fig, 0.6, y, "In a control dentate gyrus the two dentate spikes are easy to tell apart. Wherever DS1s occur "
               "they sit in one place (beyond DS2 on both blades), have one shape (the same in every control), leave the "
               "cells quiet, sweep from the upper blade to the lower, and make up a few percent of events; every route to "
               "the split, sinks or cells, agrees. A sparse PTEN knockout leaves DS2 alone and pulls DS1 apart. In some "
               "mice DS1 stops looking like a DS1 (m3, m8, m13), sits in the wrong place (m13 flipped, m3 merged), sets "
               "the cells firing and bursting (m7, m3), loses its sweep (m8, m1, m13, m3), or appears far more often "
               "(m33, m7). Each mouse breaks its own subset, which is why the split "
               "looks \"weird\" rather than simply worse.", 7.3, size=7.8, line=1.32) + 0.3
    F.put(fig, 0.6, y, "The ten signatures", 7.3, size=9, weight="bold")
    y += 0.3
    cols = [0.6, 0.95, 2.1, 3.85, 5.7, 7.62]
    for x, t in zip(cols, ["#", "Signature", "In controls (typical)", "In PTEN mice (weird)", "Best number", "Page"]):
        F.put(fig, x, y, t, 1.9, size=6.8, color=F.SOFT, weight="bold")
    y += 0.25
    for n, sig, ctl, pten, num, pg in ROWS:
        hs = [F.put(fig, cols[0], y, n, 0.3, size=6.9), F.put(fig, cols[1], y, sig, 1.1, size=6.9, weight="bold"),
              F.put(fig, cols[2], y, ctl, 1.65, size=6.6), F.put(fig, cols[3], y, pten, 1.75, size=6.6),
              F.put(fig, cols[4], y, num(), 1.85, size=6.6), F.put(fig, cols[5], y, str(pg), 0.3, size=6.9)]
        y += max(hs) + 0.1
        fig.add_artist(plt.Line2D([0.6 / 8.5, 8.0 / 8.5], [1 - (y - 0.05) / 11] * 2, color=F.GRID, lw=0.6))
    y += 0.15
    F.put(fig, 0.6, y, "Page 2: every mouse's two types in one picture. Page 13: methods and files. The companion menu "
          "(DS_PTEN_vs_CTL_Menu_121426) holds the full battery and the Figure 6 A–B alternatives.", 7.3, size=6.8,
          color=F.SOFT)
    fig.text(0.5 / 8.5, 1 - 10.72 / 11, F.FOOTER, fontsize=6.5, color=F.FAINT, ha="left", va="bottom")
    fig.text(1 - 0.5 / 8.5, 1 - 10.72 / 11, "1", fontsize=6.5, color=F.FAINT, ha="right", va="bottom")
    B.save(fig, "01_menu")


def methods():
    fig, y = F.page("Methods and files", "METHODS", 13)
    left = [
        ("Mice and DSs", "7 controls (m26, m61, m60, m59, m22, m21, m2) and 9 PTEN knockouts (m8, m33, m1, m13, m28, m7, "
         "m3, m5, m34), one baseline session each; the poster's Halo DS set; m6 out. Types: the final pipeline's step 3 "
         "(drift-corrected CSD; ICA generators seed a two-group split of each DS's sink positions; the dentate cells "
         "pick the DS1 generator and are weighed with the sinks; DS1 / DS2 at 80% posterior, DS3 between). No step 4."),
        ("Depth", "Only on each recording's own axis: u = 0 at its upper-blade DS sink, 1 at its lower (from the mean of "
         "all its DSs). Profiles for shape: the CSD at the DS peak (±3 ms) on 45 points of u −0.6..1.6, scaled "
         "to unit length; for display, scaled to the mouse's own DS2 sink."),
        ("The control rule", "For each mouse, the average DS1 and DS2 profiles of the other controls (those with 3 or "
         "more of the type). Each DS goes to the one it matches better (cosine). A control is never judged by a rule "
         "that includes it."),
        ("Separation, stability", "Separation index of step 2 (ICA alone), step 3 and the old Root Canal types "
         "(Bhattacharyya overlap of the types' sink profiles, DS3 out). Stability: step 3 refitted on 200 bootstrap "
         "resamples; a DS is stable when it keeps its type in ≥ 95%."),
    ]
    right = [
        ("Cells", "Threshold crossings (all 16 mice) for recruitment; Kilosort 4.0.37 units for firing curves and bursts "
         "(lab sorts for 13 mice; m61, m60, m59 sorted for this round on the VACC with the lab's settings, checked by "
         "resorting m26: 95% of the lab's spikes matched). Burst: a spike within 6 ms of the same unit's previous one."),
        ("Statistics", "One number per mouse. Group tests: the generous rule (smallest P of the applicable tests). "
         "Either direction: |robust z| against the controls (Mann–Whitney, Welch; Brown–Forsythe and "
         "Fligner–Killeen only when PTEN mice spread more). Single case: Crawford & Howell 1998 against the "
         "controls that have the measure. Exploratory; no correction."),
        ("Files", "This folder: the merged PDF, pages/, tables/ (separation_per_mouse.csv, separation_results.csv) and "
         "code/ (sep0_measures.py, sm_common.py, sm_pages.py; the battery code it builds on is in the companion menu). "
         "Working copies: Tool development/ICA/DS Signatures/code."),
    ]
    for col, x, items in ((0, 0.6, left), (1, 4.55, right)):
        yy = 1.3
        for h, t in items:
            F.put(fig, x, yy, h, 3.5, size=8, weight="bold")
            yy += 0.2
            yy += F.put(fig, x, yy, t, 3.5, size=6.7, color="#333333", line=1.32) + 0.2
    B.save(fig, "13_methods")


def merge():
    import shutil
    import subprocess
    out = os.path.join(B.OUT, "DS1_DS2_Separation_Menu_121426.pdf")
    files = sorted(glob.glob(os.path.join(B.PAGES, "*.pdf")))
    src = ("import fitz, sys\nd = fitz.open()\nfor f in sys.argv[2:]:\n    d.insert_pdf(fitz.open(f))\n"
           "d.save(sys.argv[1], garbage=3, deflate=True)\nprint(d.page_count, 'pages')\n")
    py = os.path.join(os.environ["USERPROFILE"], "miniconda3", "python.exe")
    r_ = subprocess.run([py, "-c", src, out] + files, capture_output=True, text=True)
    print(r_.stdout.strip(), out)
    tab, code = os.path.join(B.OUT, "tables"), os.path.join(B.OUT, "code")
    os.makedirs(tab, exist_ok=True); os.makedirs(code, exist_ok=True)
    sp = sm_common.SP.copy()
    sp.insert(0, "group", ["control" if l in CTL else "PTEN" for l in sp.index])
    sp.insert(1, "IED_status", [F.subgroup(l) for l in sp.index])
    sp.insert(2, "knockout_pct", [F.ko(l) for l in sp.index])
    extra = ["conflict", "up_offset12", "lo_offset12", "discord", "cells_auc12", "ks_burst_share|DS1", "ks_burst_d12",
             "lag|DS1|median", "lag|DS2|median", "ds1_share", "ds1_rate", "unit_part|DS1"]
    for c in extra:
        sp[c] = B.PER[c].reindex(sp.index)
    sp.to_csv(os.path.join(tab, "separation_per_mouse.csv"))
    B.RES.loc[[m for m in list(sm_common.SR.index) + extra if m in B.RES.index]].to_csv(
        os.path.join(tab, "separation_results.csv"))
    here = os.path.dirname(os.path.abspath(__file__))
    for f in ("sep0_measures.py", "sm_common.py", "sm_pages.py"):
        shutil.copy2(os.path.join(here, f), code)
    open(os.path.join(B.OUT, "README.txt"), "w", encoding="utf-8").write(
        "DS1 and DS2: a typical, easy split in every control, and the ten ways PTEN mice break it (2026-12-14)\n"
        "A zoomed-out story menu. Ten signatures of the DS1/DS2 split, each as it is in the 7 controls and as the 9 PTEN "
        "mice break it. Step-3 types, depth only on each recording's own axis, exploratory (generous P, no correction).\n\n"
        "DS1_DS2_Separation_Menu_121426.pdf   the thirteen pages\n"
        "pages/   PDF and 300 dpi PNG per page\n"
        "tables/  separation_per_mouse.csv (every number used, per mouse), separation_results.csv (every lens)\n"
        "code/    sep0_measures.py (separation, stability, the control rule), sm_common.py, sm_pages.py\n"
        "The full battery behind several signatures, and the Figure 6 A-B alternatives, are in the companion menu "
        "../DS_PTEN_vs_CTL_Menu_121426.\n")
    print("tables, code, README")


if __name__ == "__main__":
    for w in (sys.argv[1:] or ["cover", "overview", "s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s10",
                                "methods", "merge"]):
        globals()[w]()
