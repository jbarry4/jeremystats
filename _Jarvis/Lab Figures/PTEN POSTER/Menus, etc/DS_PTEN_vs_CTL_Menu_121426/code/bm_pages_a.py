"""PTEN vs control DS battery menu (12-14): stories 1-3 (place, size, fast power: the poster's 6A-B with every lens).

  python bm_pages_a.py [s1] [s2] [s3]
"""
import sys

import numpy as np
from matplotlib.lines import Line2D

import bm_common as B
from bm_common import F, r, P, vals, CTL, PTEN, LABS, EV, UG

HIGH = [l for l in PTEN if F.ko(l) >= 15]
# the page grid (inches from the top): panel heading, axes top, axes height
GA, GB, GC, GD = (1.95, 2.22, 1.5), (4.4, 4.85, 1.25), (6.75, 7.02, 1.3), (8.95, 9.2, 1.05)
LOW = [l for l in PTEN if F.ko(l) < 15]


def legend(fig, y, extra=None):
    F.legend_mice(fig, 0.55, y, extra)
    F.bracket_note(fig, 0.6, y + 0.27)


def profiles_row(fig, x, y, w, h, groups, types=(1, 2, 3), xlim=None, title_size=6.6):
    """small multiples: each group's mice, mean CSD at the DS peak on the blade-to-blade axis (depth on y)."""
    n = len(groups)
    gap = 0.18
    wi = (w - gap * (n - 1)) / n
    axs = []
    for k, (title, mice) in enumerate(groups):
        ax = F.axes_in(fig, x + k * (wi + gap), y, wi, h)
        for l in mice:
            p = B.uprofile(l, types)
            ax.plot(p, UG, color=F.color_of(l) if l not in CTL else F.C_CTL, lw=1.0 if l in CTL else 1.3,
                    ls="--" if l == "m7" else "-", zorder=3 if l not in CTL else 2)
        ax.axvline(0, color=F.FAINT, lw=0.5)
        for v in (0.0, 1.0):
            ax.axhline(v, color=F.SOFT, lw=0.45, ls=":")
        ax.set_ylim(1.6, -0.6)
        ax.set_xlim(*(xlim or (-2.6, 1.6)))
        ax.set_title(title, fontsize=title_size, color=F.INK, pad=3)
        ax.set_xlabel("CSD at the DS peak\n(control average sink = −1)", fontsize=6.0)
        if k == 0:
            ax.set_yticks([0, 0.5, 1])
            ax.set_yticklabels(["upper-blade\nDS sink", "midway", "lower-blade\nDS sink"], fontsize=5.8)
        else:
            ax.set_yticks([0, 0.5, 1])
            ax.set_yticklabels([])
        axs.append(ax)
    return axs


# ============================================================================== STORY 1
def s1():
    fig, y = F.page("In every high-knockout mouse the dentate spike's current tips toward the lower blade; one "
                    "low-knockout mouse tips the other way", "STORY 1 · PLACE · WHERE THE CURRENT GOES", 3)
    legend(fig, y + 0.05)
    m = "balance|all|median"
    rr = r(m)
    v = vals(m)
    # a: profiles
    F.letter(fig, 0.5, GA[0], "a", "Each group's average DSs on one common scale: the high-knockout mice carry the "
             "bigger sink in the lower blade", width=5.3)
    profiles_row(fig, 0.9, GA[1], 4.75, GA[2], [("Controls (7)", CTL), ("Low knockout, 4–5% (3)", LOW),
                                                   ("High knockout, 19–28% (6)", HIGH)])
    # b: three groupings
    F.letter(fig, 0.5, GB[0], "b", "Blade balance (each DS's lower over upper sink; the mouse's median): high knockout "
             "and IED+ above control", width=5.3)
    a1, a2, a3, T = F.three_ways(fig, 0.9, GB[1], 4.75, GB[2], v, "blade balance\nlog2(lower / upper sink)",
                                 names_ied=("m33", "m13", "m3"))
    for a in (a1, a2, a3):
        a.axhline(0, color=F.FAINT, lw=0.6, ls=":", zorder=0)
    # c: single case + either
    F.letter(fig, 0.5, GC[0], "c", "Mouse by mouse: m13 and m3 beyond the controls toward the lower blade, m33 beyond "
             "them toward the upper", width=5.3)
    ac = F.axes_in(fig, 0.9, GC[1], 3.15, GC[2])
    B.single_case(ac, m, "blade balance\nlog2(lower / upper sink)")
    ac.axhline(0, color=F.FAINT, lw=0.6, ls=":", zorder=0)
    ae = F.axes_in(fig, 4.65, GC[1], 1.0, GC[2])
    B.either_panel(ae, m)
    # d: every DS
    F.letter(fig, 0.5, GD[0], "d", "Every DS, not a few: whole distributions move (each line one mouse)", width=5.3)
    ad = F.axes_in(fig, 0.9, GD[1], 4.75, GD[2])
    for l in LABS:
        d = B.ev(l)
        x = np.log2(d.lo_amp.to_numpy() / d.up_amp.to_numpy())
        x = np.sort(x[np.isfinite(x)])
        yy = np.arange(1, x.size + 1) / x.size
        if l in CTL:
            ad.step(x, yy, where="post", color=F.C_CTL, lw=0.7, alpha=0.8, zorder=2)
        else:
            ad.step(x, yy, where="post", color=F.color_of(l), lw=1.1, zorder=3, ls="--" if l == "m7" else "-")
            if l in ("m13", "m3", "m33"):
                k = int(0.5 * x.size)
                F.defer_labels(ad, [(x[k], yy[k])], [l])
    ad.axvline(0, color=F.FAINT, lw=0.6, ls=":")
    ad.set_xlim(-4, 5)
    ad.set_ylim(0, 1.02)
    ad.set_xlabel("each DS's blade balance, log2(lower / upper sink):  ← upper bigger | lower bigger →")
    ad.set_ylabel("share of the\nmouse's DSs")
    # numbers for the text
    pos_c = sum(v[l] > 0 for l in CTL)
    pos_h = sum(v[l] > 0 for l in HIGH)
    frac = {l: float(np.mean(np.log2(B.ev(l).lo_amp / B.ev(l).up_amp) > 0)) for l in LABS}
    fc = np.median([frac[l] for l in CTL])
    fh = [frac[l] for l in HIGH]
    B.text_column(fig, 1.95, [
        ("The claim", "Knockout moves the dentate spike's current between the two blades. In all six high-knockout "
         "mice the lower (infrapyramidal) blade carries more of it than the upper. Two mice go to the extreme: m13 and "
         "m3. m33, at 4% knockout, goes the other way."),
        ("How to read it", "Depth runs down the page. 0 is where this recording's own upper-blade DS sink sits, 1 its "
         "lower-blade sink, so no layer is guessed. Blade balance divides one DS's lower-blade sink peak by its own "
         "upper-blade peak; both come from the same probe in the same moment. 0 means even, +1 the lower blade twice "
         "the upper. Each dot is one mouse (the median of its DSs). In c the gray band is where a new control mouse "
         "would fall 95% of the time; a star marks a PTEN mouse outside it on its own test. The small panel asks whether "
         "PTEN mice sit farther from the control center in either direction."),
        ("What it shows", "Balance above 0 in %d of 6 high-knockout mice against %d of 7 controls (high knockout vs "
         "control %s; IED+ vs control %s; PTEN vs control %s; either direction %s). On their own: m13 (+%.1f) and m3 "
         "(+%.1f) toward the lower blade, m33 (%.1f) toward the upper. Single DSs with the bigger lower sink: %.0f%% in "
         "the median control, %.0f–%.0f%% in the high-knockout mice." % (
             pos_h, pos_c, P(rr.highKO_vs_CTL_p), P(rr.IEDpos_vs_CTL_p), P(rr.PTEN_vs_CTL_p), P(rr.either_p),
             v["m13"], v["m3"], v["m33"], 100 * fc, 100 * min(fh), 100 * max(fh))),
        ("Why it matters", "The poster's theta current doubles in the infrapyramidal blade and marks the IED mice "
         "(Figure 4). The DS points the same way: the blade that holds most knockout cells takes over the dentate's own "
         "population event."),
        ("Caveats", "A probe that crosses one blade on a slant reads that blade's sink smaller, so one mouse alone "
         "could be placement. Six of six high-knockout mice shifted the same way is not what random placement gives."),
    ])
    B.save(fig, "03_story1_lower_blade")


# ============================================================================== STORY 2
def s2():
    fig, y = F.page("Some PTEN mice carry a far bigger DS sink and others a far smaller one, each on one blade; the "
                    "poster's deepest-sink number averages them away", "STORY 2 · SIZE · FIGURE 6A, EVERY LENS", 4)
    legend(fig, y + 0.05)
    deep = vals("deep_amp|all|median")
    rd = r("deep_amp|all|median")
    F.letter(fig, 0.5, 1.95, "a", "The poster's 6A number (deepest sink anywhere, the mouse's median): no group differs "
             "from control", width=5.3)
    v = {l: deep[l] / B.REF for l in LABS}
    a1, a2, a3, T = F.three_ways(fig, 0.9, 2.4, 4.75, 1.2, v, "deepest DS sink\n(control average = 1)", log=True,
                                 names_ied=("m13",))
    lo = vals("lo_amp|all|median")
    up = vals("up_amp|all|median")
    F.letter(fig, 0.5, 4.3, "b", "Blade by blade, mouse by mouse: m13's lower-blade sink is %.1f times the control "
             "average; m33's lower and m3's upper sinks are the smallest" % (lo["m13"] / B.REF), width=5.3)
    for k, (nm, dd, lab_) in enumerate((("lo_amp|all|median", lo, "lower-blade sink\n(control average = 1)"),
                                        ("up_amp|all|median", up, "upper-blade sink\n(control average = 1)"))):
        ax = F.axes_in(fig, 0.9 + k * 2.6, 4.58, 2.15, 1.3)
        save_ = B.PER[nm].copy()
        B.PER[nm] = B.PER[nm] / B.REF
        B.single_case(ax, nm, lab_, log=True)
        B.PER[nm] = save_
        ax.axhline(1, color=F.FAINT, lw=0.5, ls=":")
        ax.tick_params(axis="x", labelsize=5.0)
    F.letter(fig, 0.5, 6.6, "c", "What a median hides: the share of each mouse's DSs bigger than 95% of control DSs "
             "(up) or smaller than 95% of them (down)", width=5.3)
    ax = F.axes_in(fig, 0.9, 6.88, 4.75, 1.55)
    order = CTL + PTEN
    for k, l in enumerate(order):
        x = k + (0.6 if l in PTEN else 0)
        for col, off, alpha in (("lo_amp", -0.17, 1.0), ("up_amp", 0.17, 0.45)):
            g = float(B.PER.loc[l, "giant|" + col])
            t = float(B.PER.loc[l, "tiny|" + col])
            c = F.C_CTL if l in CTL else F.color_of(l)
            ax.bar(x + off, g, width=0.32, color=c, alpha=alpha, lw=0)
            ax.bar(x + off, -t, width=0.32, color=c, alpha=alpha, lw=0, hatch="////" if alpha < 1 else None)
    ax.axhline(0, color=F.INK, lw=0.6)
    for v_ in (0.05, -0.05):
        ax.axhline(v_, color=F.FAINT, lw=0.5, ls=":")
    ax.set_xticks([k + (0.6 if l in PTEN else 0) for k, l in enumerate(order)])
    ax.set_xticklabels(order, fontsize=5.8)
    ax.tick_params(axis="x", length=0)
    ax.set_ylim(-1.05, 1.05)
    ax.set_yticks([-1, -0.5, 0, 0.5, 1])
    ax.set_yticklabels(["100%", "50%", "0", "50%", "100%"])
    ax.set_ylabel("DSs smaller | bigger\nthan 95% of control DSs")
    ax.text(0.01, 0.98, "solid: lower blade   faint, hatched: upper blade   dotted: 5%, what a control mouse would show",
            transform=ax.transAxes, fontsize=5.6, color=F.SOFT, va="top")
    F.letter(fig, 0.5, GD[0], "d", "Either direction: PTEN mice sit farther from the controls in small upper-blade "
             "sinks and in blade balance, not in the deepest sink", width=5.3)
    ad = F.axes_in(fig, 0.9, GD[1], 1.05, GD[2])
    B.either_panel(ad, "tiny|up_area", ylabel="small upper sinks:\ndistance from controls")
    ad2 = F.axes_in(fig, 2.55, GD[1], 1.05, GD[2])
    B.either_panel(ad2, "balance|all|median", ylabel="blade balance:\ndistance from controls")
    ad3 = F.axes_in(fig, 4.2, GD[1], 1.05, GD[2])
    B.either_panel(ad3, "deep_amp|all|median", log=True, ylabel="deepest sink (6A):\ndistance from controls")
    ch = {l: r("lo_amp|all|median")["ch_" + l] for l in PTEN}
    cu = {l: r("up_amp|all|median")["ch_" + l] for l in PTEN}
    g13 = float(B.PER.loc["m13", "giant|lo_amp"])
    g5 = float(B.PER.loc["m5", "giant|lo_area"])
    gmax = max(float(B.PER.loc[l, "giant|lo_amp"]) for l in CTL)
    gmax_c = [l for l in CTL if float(B.PER.loc[l, "giant|lo_amp"]) == gmax][0]
    B.text_column(fig, 1.95, [
        ("The claim", "Yes, some PTEN mice have a much bigger DS sink, and the poster's number hides it. Knockout moves "
         "sink size in both directions, each on one blade: up in m13 (and m5) on the lower blade, down in m33, m7 and "
         "m3. One number per mouse taken wherever the sink is deepest mixes the blades and the directions, and lands "
         "back inside the control range."),
        ("How to read it", "a repeats Figure 6A with this battery (every DS typed by step 3; the deepest sink anywhere "
         "between u −0.6 and 1.6; one common scale, control average = 1). b splits it by blade and tests each "
         "mouse alone (gray band: where a new control mouse would fall). c counts single DSs: bars up are DSs bigger "
         "than 95% of all control DSs (each control weighted equally), bars down smaller than 95%; a control mouse "
         "shows about 5% each way. d: distance from the control center, either direction."),
        ("What it shows", "6A with this battery's DSs and tests: PTEN vs control %s, IED+ vs control %s, IED− vs control %s (the "
         "IED− mice are smaller). Lower blade, mouse alone: m13 %.1f times the control average (%s). Upper blade: "
         "m3 alone below the controls (%s). %.0f%% of m13's DSs and %.0f%% of m5's lower-blade total sinks are beyond "
         "95%% of control DSs (most of any control: %s, %.0f%%). m33's lower sinks and m3's upper sinks are almost all "
         "below 95%% of control DSs." % (
             P(rd.PTEN_vs_CTL_p), P(rd.IEDpos_vs_CTL_p), P(rd.IEDneg_vs_CTL_p), lo["m13"] / B.REF, P(ch["m13"]),
             P(cu["m3"]), 100 * g13, 100 * g5, gmax_c, 100 * gmax)),
        ("Alternative figure for 6A", "Panel b (or c) in place of 6A's violins: it keeps every mouse visible and "
         "shows which ones leave the control range, on which blade."),
        ("Caveats", "Absolute sink size also depends on how close the probe passes to the layer; the controls span 0.5 "
         "to 1.7 on this scale. That is why each mouse is tested against the controls' own spread, and why Story 1's "
         "within-recording balance is the steadier number."),
    ])
    B.save(fig, "04_story2_sink_size")


# ============================================================================== STORY 3
def s3():
    fig, y = F.page("Fast power leaves the control range in 8 of 9 PTEN mice, up with IEDs and down without; a PTEN "
                    "against control average sees nothing", "STORY 3 · FAST POWER · FIGURE 6B, EVERY LENS", 5)
    legend(fig, y + 0.05)
    m = "hf|all|median"
    rr = r(m)
    v = vals(m)
    F.letter(fig, 0.5, GA[0], "a", "One PTEN group against control: nothing (%s). Either direction: far apart (%s). "
             "Each mouse alone (right): 8 of 9 outside the controls" % (P(rr.PTEN_vs_CTL_p), P(rr.either_p)), width=5.3)
    a0 = F.axes_in(fig, 0.9, GA[1], 1.2, GA[2])
    F.dots(a0, v, {l: ("CTL" if l in CTL else "PTEN") for l in LABS}, ["CTL", "PTEN"], xlabels=["Control", "PTEN"],
           ylabel="fast power at the DS (dB)")
    F.defer_brackets(a0, [(0, 1, float(rr.PTEN_vs_CTL_p))], show_ns=True)
    a0b = F.axes_in(fig, 2.55, GA[1], 1.05, GA[2])
    B.either_panel(a0b, m)
    ac = F.axes_in(fig, 4.05, GA[1], 1.6, GA[2])
    hs = B.single_case(ac, m, "", order=PTEN)
    ac.tick_params(axis="x", labelsize=4.6)
    F.letter(fig, 0.5, GB[0], "b", "The direction is set by IEDs, not by how much knockout: the three groupings", width=5.3)
    F.three_ways(fig, 0.9, GB[1], 4.75, GB[2], v, "fast power at the DS (dB)", names_ied=("m7",))
    F.letter(fig, 0.5, GC[0], "c", "6B, blade by blade: fast power for a standard sink on either blade separates IED+ "
             "from control", width=5.3)
    for k, (nm, lab_) in enumerate((("hf_std_up|all", "for a standard\nupper-blade sink (dB)"),
                                    ("hf_std_lo|all", "for a standard\nlower-blade sink (dB)"),
                                    ("hf_std|all", "for a standard\ndeepest sink (dB, 6B)"))):
        ax = F.axes_in(fig, 0.9 + k * 1.75, GC[1], 1.2, GC[2])
        vv = vals(nm)
        g = {l: F.subgroup(l) for l in LABS}
        F.dots(ax, vv, g, ["CTL", "IED-", "IED+"], xlabels=["Ctl", "IED−", "IED+"], ylabel=lab_ if k == 0 else lab_)
        F.defer_brackets(ax, F.group_pairs(vv, g, ["CTL", "IED-", "IED+"], F.IED_PAIRS))
    F.letter(fig, 0.5, GD[0], "d", "Every DS: the IED+ mice's whole distributions sit right of every control, the "
             "IED− mice's left", width=5.3)
    ad = F.axes_in(fig, 0.9, GD[1], 4.75, GD[2])
    B.ecdf(ad, "hf", xlabel="fast (240–420 Hz) power of each DS (dB over its own baseline)", label_mice=("m7", "m28"))
    ad.set_ylabel("share of the\nmouse's DSs")
    up = [l for l in PTEN if rr["ch_" + l] < 0.05 and rr["t_" + l] > 0]
    dn = [l for l in PTEN if rr["ch_" + l] < 0.05 and rr["t_" + l] < 0]
    B.text_column(fig, 1.95, [
        ("The claim", "Fast power at the DS is the strongest PTEN signal in the battery, and the reason a PTEN-vs-control "
         "test misses it is that it moves both ways: up in every IED+ mouse, down in the IED− mice. Tested in either "
         "direction, or mouse by mouse, it is unmistakable."),
        ("How to read it", "Fast power is the Root Canal number of each DS: 240–420 Hz power in the 33 ms around the "
         "event, in dB over the same contact 150 ms earlier (the poster's). a: one PTEN group (left), distance from the "
         "control center either way (middle), and each PTEN mouse alone against the controls' 95% band (right). c: as "
         "Figure 6B, fast power after removing each mouse's own dependence on sink size, with the sink measured on one "
         "blade at a time."),
        ("What it shows", "PTEN vs control %s; either direction %s; 8 of 9 PTEN mice outside the control band on their "
         "own (above: %s; below: %s; inside: m33). IED+ vs control %s; IED− vs control %s. Standard sink on the "
         "upper blade: IED+ vs control %s; lower blade %s; deepest sink (6B) %s." % (
             P(rr.PTEN_vs_CTL_p), P(rr.either_p), ", ".join(up), ", ".join(dn), P(rr.IEDpos_vs_CTL_p),
             P(rr.IEDneg_vs_CTL_p), P(r("hf_std_up|all").IEDpos_vs_CTL_p), P(r("hf_std_lo|all").IEDpos_vs_CTL_p),
             P(r("hf_std|all").IEDpos_vs_CTL_p))),
        ("Alternative figure for 6B", "Panel a's right-hand plot (each PTEN mouse against the control band) says in one "
         "picture what 6B needs two groupings for, and does not wash out the IED− mice."),
        ("Caveats", "Fast power is a ratio to a moment 150 ms earlier, so a busier or quieter baseline moves it too. The "
         "fast-power band is not in the CSD used for typing, so the typing cannot have made this."),
    ])
    B.save(fig, "05_story3_fast_power")


if __name__ == "__main__":
    which = sys.argv[1:] or ["s1", "s2", "s3"]
    for w in which:
        globals()[w]()
