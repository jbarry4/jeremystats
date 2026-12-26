"""PTEN vs control DS battery menu (12-14): stories 4-7 (cells, DS1 cells, blade timing, uniformity).

  python bm_pages_b.py [s4] [s5] [s6] [s7]
"""
import sys

import numpy as np

import bm_common as B
from bm_common import F, r, P, vals, CTL, PTEN, LABS, EV
from bm_pages_a import legend, GA, GB, GC, GD

DS1_MICE = [l for l in LABS if (EV[EV.lab == l].type == 1).sum() >= 5]


def pair_dots(ax, measure1, measure2, mice, ylabel, c1=F.C_DS1, c2="#2f6db5", l1="DS1", l2="DS2"):
    v1, v2 = vals(measure1), vals(measure2)
    xs = []
    for k, l in enumerate(mice):
        x = k + (0.7 if l in PTEN else 0)
        xs.append(x)
        ax.plot([x, x], [v1[l], v2[l]], color=F.LEADER, lw=1.0, zorder=1)
        ax.scatter([x], [v1[l]], s=26, color=c1, edgecolor="white", lw=0.5, zorder=3, marker="D" if l == "m7" else "o")
        ax.scatter([x], [v2[l]], s=26, color=c2, edgecolor="white", lw=0.5, zorder=3, marker="D" if l == "m7" else "o")
    F.note_y(ax, [v1[l] for l in mice] + [v2[l] for l in mice])
    ax.set_xticks(xs)
    ax.set_xticklabels(mice, fontsize=6)
    for t, l in zip(ax.get_xticklabels(), mice):
        t.set_color(F.C_CTL if l in CTL else F.color_of(l))
    ax.tick_params(axis="x", length=0)
    ax.set_ylabel(ylabel)
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([], [], ls="", marker="o", ms=4, mfc=c1, mec="white", label=l1),
                       Line2D([], [], ls="", marker="o", ms=4, mfc=c2, mec="white", label=l2)], loc="upper left",
              bbox_to_anchor=(0.0, 1.14), ncol=2, frameon=False, fontsize=5.8, handletextpad=0.2, columnspacing=0.8)


# ============================================================================== STORY 4
def s4():
    fig, y = F.page("DS2s recruit a larger share of the dentate's cells in PTEN mice: three of four units in the "
                    "high-knockout mice, two of five in controls", "STORY 4 · CELLS · WHO FIRES WITH THE DS", 6)
    legend(fig, y + 0.05)
    m = "unit_recruited|DS2"
    rr = r(m)
    v = vals(m)
    F.letter(fig, 0.5, GA[0], "a", "Each dot one Kilosort unit: its chance of a spike in a DS2's window against its chance "
             "in any window of the same length", width=5.3)
    axs = [F.axes_in(fig, 0.9 + k * 2.55, GA[1], 2.2, GA[2]) for k in range(2)]
    for ax, grp, title in ((axs[0], CTL, "7 controls"), (axs[1], PTEN, "9 PTEN mice")):
        for l in grp:
            U = B.PS["ks_units|" + l]
            ax.scatter(np.clip(U[4], 1e-3, 1), np.clip(U[3], 1e-3, 1), s=5, lw=0, alpha=0.65,
                       color=F.C_CTL if l in CTL else F.color_of(l), marker="D" if l == "m7" else "o")
        xx = np.logspace(-3, 0, 20)
        ax.plot(xx, np.clip(2 * xx, 0, 1), color=F.INK, lw=0.7, ls="--")
        ax.plot(xx, xx, color=F.FAINT, lw=0.6, ls=":")
        ax.set_xscale("log"); ax.set_yscale("log")
        ax.set_xlim(1e-3, 1); ax.set_ylim(1e-3, 1.1)
        import matplotlib.ticker as mt
        for axis in (ax.xaxis, ax.yaxis):
            axis.set_major_locator(mt.FixedLocator([0.001, 0.01, 0.1, 1]))
            axis.set_major_formatter(mt.FuncFormatter(lambda v_, _p: "%g" % v_))
            axis.set_minor_formatter(mt.NullFormatter())
        ax.set_xlabel("baseline chance of a spike\nin a 25 ms window")
        ax.set_title(title, fontsize=6.6, pad=3)
        ax.text(0.03, 0.97, "dashed: twice baseline\n(above = recruited)", transform=ax.transAxes, fontsize=5.4, va="top",
                color=F.SOFT)
    axs[0].set_ylabel("chance of a spike\nin a DS2 window")
    axs[1].set_yticklabels([])
    F.letter(fig, 0.5, GB[0], "b", "Share of each mouse's dentate units recruited by DS2s: high knockout and IED+ above "
             "control", width=5.3)
    F.three_ways(fig, 0.9, GB[1], 4.75, GB[2], v, "units recruited\nby DS2 (share)", names_ied=("m26", "m3", "m1"))
    F.letter(fig, 0.5, GC[0], "c", "Mouse by mouse, and in either direction", width=5.3)
    ac = F.axes_in(fig, 0.9, GC[1], 3.15, GC[2])
    B.single_case(ac, m, "units recruited\nby DS2 (share)")
    ae = F.axes_in(fig, 4.65, GC[1], 1.0, GC[2])
    B.either_panel(ae, m)
    F.letter(fig, 0.5, GD[0], "d", "Firing around the DS2 (Kilosort units, every DS2, each mouse's mean): a taller "
             "peak in the IED+ mice", width=5.3)
    ad = F.axes_in(fig, 0.9, GD[1], 4.75, GD[2])
    E = B.PS["edges"]
    cen = (E[:-1] + E[1:]) / 2 * 1000
    for l in LABS:
        H = B.PS["ks|" + l].astype(float)
        t = EV[EV.lab == l].type.to_numpy()
        mm = H[t == 2].mean(0)
        base = mm[(cen >= -100) & (cen < -50)].mean()
        k = np.ones(3) / 3
        yy = np.log2((np.convolve(mm, k, "same") + 1e-3) / (base + 1e-3))
        ad.plot(cen, yy, color=F.C_CTL if l in CTL else F.color_of(l), lw=0.8 if l in CTL else 1.1,
                ls="--" if l == "m7" else "-", zorder=2 if l in CTL else 3)
    ad.axvline(0, color=F.FAINT, lw=0.6)
    ad.axhline(0, color=F.FAINT, lw=0.5, ls=":")
    ad.set_xlim(-60, 100)
    ad.set_xlabel("time from the DS peak (ms)")
    ad.set_ylabel("spikes over\nbaseline (log2)")
    rp = r("ks_psth_peak|DS2")
    cm = np.median([v[l] for l in CTL]); hm = np.median([v[l] for l in PTEN if F.ko(l) >= 15])
    ru = r("units_per_100um")
    B.text_column(fig, GA[0], [
        ("The claim", "PTEN DS2s draw in more of the dentate's cells. In controls a DS2 doubles the firing chance of "
         "about two units in five; in high-knockout mice, of three in four. The cells that join are the event's own: "
         "the firing peak around the DS2 rises with it."),
        ("How to read it", "Units are Kilosort 4 clusters whose depth falls inside the DS's own frame (u −0.6 to 1.6), "
         "every cluster Kilosort kept, no hand curation. A unit is recruited when its chance of firing in the 25 ms DS "
         "window (−10 to +15 ms) is at least twice its chance in any 25 ms of the session. b: the share of each "
         "mouse's units recruited. m61, m60 and m59 were sorted for this battery on the VACC with the lab's Kilosort "
         "settings; resorting m26 the same way matched 95% of the lab's spikes within 0.5 ms."),
        ("What it shows", "Recruited share: controls %.2f, high knockout %.2f (median). PTEN vs control %s; high "
         "knockout vs control %s; IED+ vs control %s; either direction %s. On their own: %s. Firing peak around DS2: "
         "IED+ vs control %s." % (cm, hm, P(rr.PTEN_vs_CTL_p), P(rr.highKO_vs_CTL_p), P(rr.IEDpos_vs_CTL_p),
                                   P(rr.either_p), ", ".join(l for l in PTEN if rr["ch_" + l] < 0.05) or "none",
                                   P(rp.IEDpos_vs_CTL_p))),
        ("Why it matters", "Knockout granule cells are larger and fire more readily. A DS2 is the medial entorhinal input "
         "arriving at the middle molecular layer; in PTEN mice that same input moves far more of the dentate's cells."),
        ("Caveats", "PTEN recordings also hold more units per 100 µm of probe (PTEN vs control %s), so a share, not a "
         "count, is tested here. Kilosort units include interneurons; nothing here separates cell types." %
         P(ru.PTEN_vs_CTL_p)),
    ])
    B.save(fig, "06_story4_cells_recruited")


# ============================================================================== STORY 5
def s5():
    fig, y = F.page("DS1s stop being quiet: in m7, m3 and m1 the cells fire on DS1s too, and the cells and the sinks "
                    "disagree more often", "STORY 5 · CELLS · THE DS1 SIGNATURE", 7)
    legend(fig, y + 0.05)
    F.letter(fig, 0.5, GA[0], "a", "Cell recruitment on DS1s and DS2s, every mouse with 5 or more DS1s: controls' DS1s "
             "recruit little; m7's, m3's and m1's recruit more than any control's", width=5.3)
    aa = F.axes_in(fig, 0.9, GA[1], 4.75, GA[2])
    pair_dots(aa, "mua_rec|DS1|median", "mua_rec|DS2|median", DS1_MICE, "cell recruitment\n(log2 over baseline)")
    aa.axhline(0, color=F.FAINT, lw=0.6, ls=":")
    F.letter(fig, 0.5, GB[0], "b", "How well the cells tell DS1 from DS2 (AUC; 1 = every DS1 quieter than every DS2): "
             "m7 and m3 lowest", width=5.3)
    ab = F.axes_in(fig, 0.9, GB[1], 3.15, GB[2])
    B.single_case(ab, "cells_auc12", "cells tell DS1\nfrom DS2 (AUC)")
    ab.axhline(0.5, color=F.FAINT, lw=0.6, ls=":")
    ab2 = F.axes_in(fig, 4.65, GB[1], 1.0, GB[2])
    v = vals("conflict")
    F.dots(ab2, {l: 100 * v[l] for l in LABS}, {l: F.subgroup(l) for l in LABS}, ["CTL", "IED-", "IED+"],
           xlabels=["Ctl", "IED−", "IED+"], ylabel="sinks and cells name\ndifferent types (% of DSs)",
           names=("m33", "m3", "m7"))
    rc = r("conflict")
    F.defer_brackets(ab2, F.group_pairs({l: 100 * v[l] for l in LABS}, {l: F.subgroup(l) for l in LABS},
                                        ["CTL", "IED-", "IED+"], F.IED_PAIRS))
    F.letter(fig, 0.5, GC[0], "c", "The share of a DS1's cell spikes that come in bursts rises with knockout", width=5.3)
    ac = F.axes_in(fig, 0.9, GC[1], 2.3, GC[2])
    vb = vals("ks_burst_share|DS1")
    F.ko_scatter(ac, vb, ylabel="DS1 window spikes\nin bursts (share)")
    rb = r("ks_burst_share|DS1")
    ac.set_title("PTEN ρ %+.2f, %s" % (rb.KO_dose_PTEN_effect, P(rb.KO_dose_PTEN_p)), fontsize=5.8, color=F.SOFT,
                 loc="left", pad=3)
    ac2 = F.axes_in(fig, 3.65, GC[1], 2.0, GC[2])
    pair_dots(ac2, "ks_burst_share|DS1", "ks_burst_share|DS2", DS1_MICE, "spikes in bursts\n(share)")
    ac2.tick_params(axis="x", labelsize=5.0)
    F.letter(fig, 0.5, GD[0], "d", "Firing around DS1s and DS2s (Kilosort): controls' DS1s move the cells a little; m3's "
             "DS1s fire as hard as its DS2s, m7's nearly", width=5.3)
    E = B.PS["edges"]
    cen = (E[:-1] + E[1:]) / 2 * 1000
    for k, l in enumerate(("m26", "m60", "m7", "m3")):
        ax = F.axes_in(fig, 0.9 + k * 1.22, GD[1], 1.05, GD[2])
        H = B.PS["ks|" + l].astype(float)
        t = EV[EV.lab == l].type.to_numpy()
        for typ, col in ((2, "#2f6db5"), (1, F.C_DS1)):
            mm = H[t == typ].mean(0)
            base = mm[(cen >= -100) & (cen < -50)].mean()
            yy = np.log2((np.convolve(mm, np.ones(3) / 3, "same") + 1e-3) / max(base, 1e-3))
            ax.plot(cen, yy, color=col, lw=1.0)
        ax.axvline(0, color=F.FAINT, lw=0.5)
        ax.axhline(0, color=F.FAINT, lw=0.5, ls=":")
        ax.set_xlim(-50, 80)
        ax.set_ylim(-2, 4.5)
        if k:
            ax.set_yticklabels([])
        ax.set_title("%s (%s)" % (l, "control" if l in CTL else "%.0f%% KO" % F.ko(l)), fontsize=6.2, pad=2,
                     color=F.C_CTL if l in CTL else F.color_of(l))
        ax.set_xlabel("ms from the DS peak", fontsize=6)
        if k == 0:
            ax.set_ylabel("spikes over baseline, log2\n(DS1 orange, DS2 blue)", fontsize=6)
    v1 = vals("mua_rec|DS1|median")
    ra = r("cells_auc12")
    B.text_column(fig, GA[0], [
        ("The claim", "The cells are what told DS1 from DS2 in the pipeline: in every control the dentate cells stay "
         "nearly silent on a DS1 and fire on a DS2. In some PTEN mice that signature fades. m7, m3 and m1 recruit cells on "
         "their DS1s, the cells no longer separate the two types as well, and the DS1s that do recruit fire in bursts."),
        ("How to read it", "Recruitment is threshold crossings in the DS window (−10 to +15 ms) over the session "
         "baseline, log2, on the contacts inside the DS's own frame; it exists for every mouse. Types are step 3's. b: "
         "AUC of recruitment, DS1s against DS2s (0.5 = no difference). Right of b: the share of DSs where the sinks "
         "alone and the cells alone confidently name different types. c: share of DS1-window Kilosort spikes that come "
         "within 6 ms of the same unit's previous spike."),
        ("What it shows", "DS1 recruitment, log2: controls %.2f to %.2f; m7 %.2f, m3 %.2f, m1 %.2f. AUC: controls %.2f "
         "to %.2f; m7 %.2f, m3 %.2f. Disagreement between sinks and cells: control / IED− / IED+ %s; m33 %.0f%%, "
         "m3 %.0f%%, m7 %.0f%%. DS1 burst share against knockout: ρ %+.2f, %s." % (
             min(v1[l] for l in CTL if np.isfinite(v1[l])), max(v1[l] for l in CTL if np.isfinite(v1[l])), v1["m7"],
             v1["m3"], v1["m1"], min(vals("cells_auc12")[l] for l in CTL if np.isfinite(vals("cells_auc12")[l])),
             max(vals("cells_auc12")[l] for l in CTL if np.isfinite(vals("cells_auc12")[l])), vals("cells_auc12")["m7"],
             vals("cells_auc12")["m3"], P(rc.IED3_p), 100 * v["m33"], 100 * v["m3"], 100 * v["m7"],
             rb.KO_dose_PTEN_effect, P(rb.KO_dose_PTEN_p))),
        ("Why it matters", "DS1 is the lateral entorhinal input to the outer molecular layer, normally too distal to move "
         "the granule cells. Cells that fire on it, in bursts, are what you would expect from knockout cells with "
         "overgrown dendrites reaching that input. It also means the cells cannot be the DS1 referee in these mice."),
        ("Caveats", "Only four controls (m26, m61, m60, m59) and seven PTEN mice have 5 or more DS1s, so a and b rest on "
         "small numbers; m7 and m3 have 16 and 10 DS1s."),
    ])
    B.save(fig, "07_story5_ds1_cells")


# ============================================================================== STORY 6
def s6():
    fig, y = F.page("For DS1 the two blades fall out of step: the upper blade leads by 1–3 ms in every control, "
                    "the lower blade leads or ties in 4 of 7 PTEN mice", "STORY 6 · TIMING · BLADE TO BLADE", 8)
    legend(fig, y + 0.05)
    F.letter(fig, 0.5, GA[0], "a", "Every DS1 of a control and of a PTEN mouse: the sink's time course at its own "
             "upper- and lower-blade contact (each scaled to its peak)", width=5.3)
    for k, l in enumerate(("m26", "m61", "m8", "m3")):
        ax = F.axes_in(fig, 0.9 + k * 1.22, GA[1], 1.05, GA[2])
        tm, up, lo = B.time_courses(l, (1,))
        for X, col, ls, lab_ in ((up, F.INK, "-", "upper"), (lo, "#2f6db5", "--", "lower")):
            mm = X.mean(0)
            ax.plot(tm, mm / mm[np.abs(tm) <= 8].max(), color=col, lw=1.1, ls=ls, label=lab_)
        ax.axvline(0, color=F.FAINT, lw=0.5)
        ax.set_xlim(-15, 20)
        ax.set_ylim(-0.4, 1.1)
        if k:
            ax.set_yticklabels([])
        lg = vals("lag|DS1|median")[l]
        ax.set_title("%s (%s)\nlower %s upper by %.1f ms" % (l, "control" if l in CTL else "%.0f%% KO" % F.ko(l),
                                                             "after" if lg > 0 else "before", abs(lg)),
                     fontsize=6.0, pad=2, color=F.C_CTL if l in CTL else F.color_of(l))
        ax.set_xlabel("ms from the DS peak", fontsize=6)
        if k == 0:
            ax.set_ylabel("DS1 sink\n(scaled to its peak)", fontsize=6)
            ax.legend(fontsize=5.4, frameon=False, loc="lower right", handlelength=1.6)
    F.letter(fig, 0.5, GB[0], "b", "Lower-blade minus upper-blade sink peak time: DS1 differs from control, DS2 does not",
             width=5.3)
    for k, (m, t) in enumerate((("lag|DS1|median", "DS1"), ("lag|DS2|median", "DS2"))):
        ax = F.axes_in(fig, 0.9 + k * 2.7, GB[1], 2.0, GB[2])
        vv = vals(m)
        g = {l: F.subgroup(l) for l in LABS}
        F.dots(ax, vv, g, ["CTL", "IED-", "IED+"], xlabels=["Control", "IED−", "IED+"],
               ylabel="%s: lower minus upper\nsink peak (ms)" % t, names=("m8", "m3", "m1") if t == "DS1" else ())
        ax.axhline(0, color=F.FAINT, lw=0.6, ls=":")
        pr = F.group_pairs(vv, g, ["CTL", "IED-", "IED+"], F.IED_PAIRS)
        F.defer_brackets(ax, pr)
    F.letter(fig, 0.5, GC[0], "c", "Mouse by mouse (DS1, the 4 controls with 5 or more DS1s as the reference)", width=5.3)
    ac = F.axes_in(fig, 0.9, GC[1], 3.15, GC[2])
    B.single_case(ac, "lag|DS1|median", "DS1: lower minus upper\nsink peak (ms)")
    ac.axhline(0, color=F.FAINT, lw=0.6, ls=":")
    ac2 = F.axes_in(fig, 4.65, GC[1], 1.0, GC[2])
    vv = vals("lag|DS1|median")
    F.dots(ac2, vv, {l: ("CTL" if l in CTL else "PTEN") for l in LABS}, ["CTL", "PTEN"], xlabels=["Ctl", "PTEN"],
           ylabel="ms")
    F.defer_brackets(ac2, [(0, 1, float(r("lag|DS1|median").PTEN_vs_CTL_p))])
    F.letter(fig, 0.5, GD[0], "d", "And the DS1's upper-blade sink is weaker in PTEN mice (common scale)", width=5.3)
    ad = F.axes_in(fig, 0.9, GD[1], 2.1, GD[2])
    vu = {l: x / B.REF for l, x in vals("up_amp|DS1|median").items()}
    g2 = {l: ("CTL" if l in CTL else "PTEN") for l in LABS}
    F.dots(ad, vu, g2, ["CTL", "PTEN"], xlabels=["Control", "PTEN"], ylabel="DS1 upper-blade sink\n(control average "
           "DS = 1)", log=True)
    F.defer_brackets(ad, [(0, 1, float(r("up_amp|DS1|median").PTEN_vs_CTL_p))])
    ad2 = F.axes_in(fig, 3.55, GD[1], 2.1, GD[2])
    vl = {l: x / B.REF for l, x in vals("lo_amp|DS1|median").items()}
    F.dots(ad2, vl, g2, ["CTL", "PTEN"], xlabels=["Control", "PTEN"], ylabel="DS1 lower-blade sink\n(control average "
           "DS = 1)", log=True)
    F.defer_brackets(ad2, [(0, 1, float(r("lo_amp|DS1|median").PTEN_vs_CTL_p))], show_ns=True)
    rl = r("lag|DS1|median")
    lgv = vals("lag|DS1|median")
    B.text_column(fig, GA[0], [
        ("The claim", "In controls a DS1 reaches the upper blade first and the lower blade 1 to 3 ms later, as an input "
         "that sweeps along the perforant path would. In PTEN mice that order breaks for DS1 (not for DS2): the lower "
         "blade ties or leads in m8, m1, m13 and m3, and the DS1's upper-blade sink is weaker."),
        ("How to read it", "Each DS's sink is followed at its own deepest upper-blade contact and its own deepest "
         "lower-blade contact (found per DS, inside the recording's own frame); the peak time of each comes from the "
         "1 kHz CSD with sub-sample interpolation. The number is lower-blade peak minus upper-blade peak, the mouse's "
         "median; positive means the upper blade fires first. Time is not affected by the probe's angle."),
        ("What it shows", "DS1: controls +%.1f to +%.1f ms; PTEN %+.1f to %+.1f ms (PTEN vs control %s; IED+ vs control "
         "%s; high knockout vs control %s). DS2: no difference (PTEN vs control %s). DS1 upper-blade sink: PTEN vs "
         "control %s; lower-blade sink %s." % (
             min(lgv[l] for l in CTL if np.isfinite(lgv[l])), max(lgv[l] for l in CTL if np.isfinite(lgv[l])),
             min(lgv[l] for l in PTEN if np.isfinite(lgv[l])), max(lgv[l] for l in PTEN if np.isfinite(lgv[l])),
             P(rl.PTEN_vs_CTL_p), P(rl.IEDpos_vs_CTL_p), P(rl.highKO_vs_CTL_p), P(r("lag|DS2|median").PTEN_vs_CTL_p),
             P(r("up_amp|DS1|median").PTEN_vs_CTL_p), P(r("lo_amp|DS1|median").PTEN_vs_CTL_p))),
        ("Why it matters", "With Story 1 (current moving to the lower blade) and Story 5 (cells firing on DS1), the lateral "
         "entorhinal input no longer lands on the dentate the way it does in controls."),
        ("Caveats", "Only mice with 5 or more DS1s count (4 controls, 7 PTEN), so this is the smallest sample in the "
         "menu. A 1 ms lead is one sample of the 1 kHz CSD; the sub-sample peak makes it measurable, not large."),
    ])
    B.save(fig, "08_story6_blade_timing")


# ============================================================================== STORY 7
def s7():
    fig, y = F.page("In IED+ mice the lower blade's DSs become stereotyped: one DS's sink is much like the next",
                    "STORY 7 · UNIFORMITY · HOW ALIKE THE DSs ARE", 9)
    legend(fig, y + 0.05)
    m = "lo_area|all|spread"
    rr = r(m)
    v = vals(m)
    F.letter(fig, 0.5, GA[0], "a", "Every DS's lower-blade total sink over its own mouse's median: the IED+ mice's "
             "curves are steeper (narrower)", width=5.3)
    aa = F.axes_in(fig, 0.9, GA[1], 4.75, GA[2])
    for l in LABS:
        x = B.ev(l).lo_area.to_numpy(float)
        x = x[np.isfinite(x) & (x > 0)]
        x = np.sort(np.log2(x / np.median(x)))
        yy = np.arange(1, x.size + 1) / x.size
        if l in CTL:
            aa.step(x, yy, where="post", color=F.C_CTL, lw=0.7, alpha=0.8)
        else:
            aa.step(x, yy, where="post", color=F.color_of(l), lw=1.1, ls="--" if l == "m7" else "-")
    aa.set_xlim(-3, 2)
    aa.set_ylim(0, 1.02)
    aa.set_xlabel("each DS's lower-blade total sink over its mouse's median (log2)")
    aa.set_ylabel("share of the\nmouse's DSs")
    F.letter(fig, 0.5, GB[0], "b", "Spread of the lower-blade sink from DS to DS (interquartile range / median): IED+ "
             "below control", width=5.3)
    F.three_ways(fig, 0.9, GB[1], 4.75, GB[2], v, "lower-blade sink spread\n(IQR / median)", names_ied=("m33",))
    F.letter(fig, 0.5, GC[0], "c", "Mouse by mouse: m13, m5 and m34 narrower than the controls; m33 far wider", width=5.3)
    ac = F.axes_in(fig, 0.9, GC[1], 3.15, GC[2])
    B.single_case(ac, m, "lower-blade sink spread\n(IQR / median)")
    ac2 = F.axes_in(fig, 4.65, GC[1], 1.0, GC[2])
    B.either_panel(ac2, m)
    F.letter(fig, 0.5, GD[0], "d", "The upper blade, and the deepest sink, for comparison", width=5.3)
    for k, (mm, lab_) in enumerate((("up_area|all|spread", "upper-blade sink spread"),
                                    ("deep_amp|all|spread", "deepest sink spread (6A)"))):
        ax = F.axes_in(fig, 0.9 + k * 2.7, GD[1], 2.0, GD[2])
        vv = vals(mm)
        g = {l: F.subgroup(l) for l in LABS}
        F.dots(ax, vv, g, ["CTL", "IED-", "IED+"], xlabels=["Control", "IED−", "IED+"], ylabel=lab_ + "\n(IQR / median)")
        F.defer_brackets(ax, F.group_pairs(vv, g, ["CTL", "IED-", "IED+"], F.IED_PAIRS))
    B.text_column(fig, GA[0], [
        ("The claim", "Where the PTEN dentate has IEDs, its lower blade produces DSs of nearly one size: the usual "
         "spread from small to large DSs narrows. The upper blade narrows less. m33, the one mouse whose current "
         "shifted to the upper blade (Story 1), goes the other way: its lower-blade DSs vary the most."),
        ("How to read it", "For each DS the lower blade's total sink is the area of its sink lobe at the DS peak. Spread "
         "is the mouse's interquartile range divided by its median: 0.5 means the middle half of its DSs spans half "
         "the typical size. It is a ratio within one recording, so the probe's distance to the layer cancels."),
        ("What it shows", "Lower blade: IED+ vs control %s; high knockout vs control %s; IED groups %s; either direction "
         "%s. On their own: %s. Upper blade: IED+ vs control %s. Deepest sink: IED+ vs control %s." % (
             P(rr.IEDpos_vs_CTL_p), P(rr.highKO_vs_CTL_p), P(rr.IED3_p), P(rr.either_p),
             ", ".join(l for l in PTEN if rr["ch_" + l] < 0.05) or "none", P(r("up_area|all|spread").IEDpos_vs_CTL_p),
             P(r("deep_amp|all|spread").IEDpos_vs_CTL_p))),
        ("Why it matters", "Stereotyped population events are what hypersynchrony looks like from outside: the same "
         "cells recruited the same way each time. It sits in the blade that carries the current (Story 1) and the "
         "recruited cells (Story 4)."),
        ("Caveats", "The first story menu found the same for IED+ mice with all DSs pooled; this is the step-3 set and "
         "tells the blades apart."),
    ])
    B.save(fig, "09_story7_uniformity")


if __name__ == "__main__":
    for w in (sys.argv[1:] or ["s4", "s5", "s6", "s7"]):
        globals()[w]()
