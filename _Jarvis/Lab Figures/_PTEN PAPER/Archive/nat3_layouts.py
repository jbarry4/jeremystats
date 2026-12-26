"""PAPER FIGURE 1, three layouts of the same panels (12-17), to choose between.

  python nat3_layouts.py            -> Fig_DS2_PTEN_v1/_v2/_v3 .pdf/.png (+ _stats.tsv each)
  python nat3_layouts.py v2         -> just that one

All three put the measures in one order - size, balance, fast power, units - and then the four together, and each
measure's own picture sits inside the same tinted card as its three tests (IED groups, knockout groups, against %
knockout), so a reader can see at a glance what belongs with what.

  v1  Measures down the left, the conclusion as a column on the right.
  v2  Four measure cards in a two-column flow, the conclusion filling the right-hand column below them.
  v3  Answer first: the four axes together across the top, the four measures beneath in two columns.

Drawings: nat3_panels.py (nat1_figure.py's panels, plus the fast-power group row that figure did not have).
"""
import sys

import nat3_panels as P


# =============================================================== v1
def v1():
    P.start(183.0, 244.0)
    # ---------------- left: the four measures, in order
    P.block(2, 3, 108, 103, "1  Size · how deep each blade's sink is", "size",
            "every mouse's average DS2 first")
    P.letter(4, 12, "a")
    P.profiles(18, 14, 86, 27)
    P.letter(4, 46, "b")
    P.head(9.5, 46.4, "Peak DS2 sink, upper blade then lower (1 = control average)", size=5.4, color=P.SOFT)
    P.measure_row(22, 52, 82, 23, P.M.UP, "Upper-blade\nsink", names=("m3",), what="upper-blade sink", small=True)
    P.measure_row(22, 80, 82, 23, P.M.LO, "Lower-blade\nsink", names=("m13",), what="lower-blade sink", small=True)

    P.block(2, 109, 108, 36, "2  Balance · which blade the sink leans to", "balance",
            "placement cancels")
    P.letter(4, 118, "c")
    P.measure_row(22, 118, 82, 23, P.M.SH, "Upper share", names=("m13", "m3", "m33"), what="upper share", small=True)

    P.block(2, 148, 108, 45, "3  Fast power · the ripple the DS2 carries", "fast", "beyond what its sink predicts")
    P.letter(4, 157, "d")
    P.fast_compass(12, 157, 33, 33, names=False)
    P.letter(50, 157, "e")
    P.measure_row(58, 158, 48, 26, P.GAIN, "Fast power\n(dB)", names=("m28", "m34"), what="fast power", small=True)

    P.block(2, 196, 108, 45, "4  Units · how many dentate cells it recruits", "units", "spike rate rule")
    P.letter(4, 205, "f")
    P.units_compass(12, 205, 33, 33, names=False)
    P.letter(50, 205, "g")
    P.measure_row(58, 206, 48, 26, P.R.UNITS, "Units recruited\n(share)", names=("m26",), what="units recruited",
                  small=True)

    # ---------------- right: the four together
    P.block(112, 3, 69, 238, "5  All four together", "together")
    P.letter(114, 12, "h")
    P.head(119, 12.4, "Combined distance", size=5.4, color=P.SOFT)
    P.measure_row(130, 18, 49, 23, P.R.W4["dist"], "Distance\n(control s.d.)", what="combined distance", small=True)
    P.letter(114, 47, "i")
    P.axis_key(120, 47, 58, 10, ncol=2)
    P.flower(115, 58, 64, legend=False)
    P.letter(114, 128, "j")
    P.head(119, 128.4, "What carries each mouse", size=5.4, color=P.SOFT)
    P.bars(126, 136, 52, 36)
    P.mouse_key(115, 178, 64, 22, ncol=1)
    P.save("Fig_DS2_PTEN_v1")


# =============================================================== v2
LEGEND_TITLE = ("Fig. 1 | PTEN knockout reshapes the dentate spike in mouse-specific ways that together set every "
                "PTEN mouse apart from controls.")
LEGEND_BODY = (
    "Control mice (n = 7, gray) and PTEN mice (n = 9; light pink, without interictal discharges, IED−; magenta, "
    "with IEDs, IED+; diamond, m7, 24% knockout without IEDs). Low knockout (KO), 4–5% of granule cells (n = 3); "
    "high KO, 19–28% (n = 6). Second dentate spikes (DS2s) only, 69–688 per mouse, typed by their sinks and "
    "by dentate unit firing; DS1s and in-between events are excluded. Depth is read on each recording's own axis "
    "(0, the upper blade's mean DS sink; 1, the lower blade's), so no layer is assigned across mice. In every trio "
    "of tests the panels run: by IED status, by knockout group, and against % knockout with a Theil–Sen fit over "
    "all 16 mice (controls at 0) and Spearman's ρ.\n"
    "a, Each mouse's average DS2 current source density at the DS2 peak, by group, on one scale (control average "
    "sink = −1). b, Peak DS2 sink on the upper blade (top) and the lower blade (bottom); each dot is one mouse's "
    "average DS2, with 1 the controls' average deepest DS2 sink. c, Balance: each DS2's upper-blade share of its own "
    "sink, upper / (upper + lower), averaged per mouse (0.5, even). Both sinks are measured from the same probe at "
    "the same moment, so where the electrode sat cancels. d, Input–output compass: the 240–420 Hz fast power "
    "of each mouse's typical DS2 against its sink size, both relative to controls; dashed line, how fast power "
    "follows sink size within control mice; dashed ellipse, where a new control mouse would fall with P = 0.05; pink "
    "region, more fast power than that mouse's sink predicts. e, Fast power beyond what the sink predicts. f, The "
    "same compass for the share of the dentate's Kilosort units each DS2 recruits. g, Units recruited; a unit counts "
    "as recruited when its mean spike count in the DS2 window is at least twice the count its session-average rate "
    "predicts. h, Combined distance of each mouse's typical DS2 from the control pattern over balance, size, fast "
    "power and units, each axis in units of the controls' s.d. and each control measured against the other six. "
    "i, That distance split by axis for every PTEN mouse (dashed, ±2 s.d.). j, The same distance for every "
    "mouse, each petal colored by the axes that carry it; dashed ring, P = 0.05 for one mouse against a new control "
    "drawn from the controls' spread.\n"
    "Bars in b, c, e, g and h are group means. Group comparisons, two-sided Welch's t-test, shown where P < 0.05; "
    "single mice in d, f and j, Hotelling's single-case test (d, f) or a simulated single-case null (j). Exploratory "
    "analyses; P values are not corrected for multiple comparisons. Every test is listed in "
    "Fig_DS2_PTEN_v2_stats.tsv, each group comparison also under an exact Mann–Whitney test and an exact "
    "permutation test of the difference in means.")


def v2():
    """the four measures in two columns, the conclusion across the foot, the legend beneath it."""
    P.start(183.0, 292.0)
    # ---------------- left column: size, then balance
    P.block(2, 3, 88, 100, "1  Size · how deep each blade's sink is", "size", "the shape first")
    P.letter(2, 13, "a")
    P.profiles(14, 15, 74, 24)
    P.letter(2, 45, "b")
    P.head(7, 45.4, "Peak DS2 sink, upper blade then lower", size=5.4, color=P.SOFT)
    P.measure_row(20, 51, 68, 21, P.M.UP, "Upper-blade\nsink", names=("m3",), what="upper-blade sink", small=True)
    P.measure_row(20, 78, 68, 21, P.M.LO, "Lower-blade\nsink", names=("m13",), what="lower-blade sink", small=True)

    P.block(2, 108, 88, 42, "2  Balance · which blade the sink leans to", "balance", "placement cancels")
    P.letter(2, 118, "c")
    P.measure_row(20, 121, 68, 23, P.M.SH, "Upper share", names=("m13", "m3", "m33"), what="upper share", small=True)

    # ---------------- right column: fast power, then units, each picture above its own three tests
    P.block(95, 3, 86, 73, "3  Fast power · the ripple the DS2 carries", "fast", "beyond its own sink")
    P.letter(95, 13, "d")
    P.fast_compass(117, 13, 33, 30, names=False)
    P.letter(95, 51, "e")
    P.measure_row(113, 52, 63, 21, P.GAIN, "Fast power\n(dB)", names=("m28", "m34"), what="fast power", small=True)

    P.block(95, 81, 86, 73, "4  Units · how many dentate cells it recruits", "units", "spike rate rule")
    P.letter(95, 91, "f")
    P.units_compass(117, 91, 33, 30, names=False)
    P.letter(95, 129, "g")
    P.measure_row(113, 130, 63, 21, P.R.UNITS, "Units recruited\n(share)", names=("m26",), what="units recruited",
                  small=True)

    # ---------------- the foot: all four together
    P.block(2, 159, 179, 60, "5  All four together · every PTEN mouse sits outside the controls", "together")
    P.letter(2, 169, "h")
    P.head(7, 169.4, "Combined distance from the control pattern", size=5.4, color=P.SOFT)
    P.measure_row(20, 175, 70, 20, P.R.W4["dist"], "Distance\n(control s.d.)", what="combined distance", small=True)
    P.letter(2, 198, "i")
    P.head(7, 198.4, "What carries each mouse", size=5.4, color=P.SOFT)
    P.bars(22, 205, 68, 19)
    P.letter(95, 169, "j")
    P.flower(94, 166, 56, legend=False)
    P.axis_key(152, 172, 29, 18, ncol=1)
    P.mouse_key(152, 194, 30, 24, ncol=1)
    P.legend_block(2, 234, 179, LEGEND_TITLE, LEGEND_BODY)
    P.save("Fig_DS2_PTEN_v2", legend_txt=LEGEND_TITLE + "\n\n" + LEGEND_BODY + "\n")


# =============================================================== v3
def v3():
    P.start(183.0, 246.0)
    # ---------------- the answer, across the top
    P.block(2, 3, 179, 86, "The answer · size, balance, fast power and units together set every PTEN mouse apart",
            "together")
    P.letter(4, 12, "a")
    P.flower(6, 13, 64, legend=False)
    P.axis_key(8, 11, 60, 7, ncol=2)
    P.mouse_key(8, 76, 70, 12, ncol=2)
    P.letter(80, 12, "b")
    P.head(85, 12.4, "Combined distance from the control pattern", size=5.4, color=P.SOFT)
    P.measure_row(96, 18, 80, 26, P.R.W4["dist"], "Distance\n(control s.d.)", what="combined distance", small=True)
    P.letter(80, 50, "c")
    P.head(85, 50.4, "What carries each mouse", size=5.4, color=P.SOFT)
    P.bars(92, 56, 84, 28)

    # ---------------- the four measures beneath: shape on the left, the two output measures on the right
    P.block(2, 93, 90, 103, "1  Size · how deep each blade's sink is", "size", "the shape first")
    P.letter(4, 102, "d")
    P.profiles(14, 105, 74, 26)
    P.letter(4, 136, "e")
    P.measure_row(20, 142, 68, 23, P.M.UP, "Upper-blade\nsink", names=("m3",), what="upper-blade sink", small=True)
    P.measure_row(20, 170, 68, 23, P.M.LO, "Lower-blade\nsink", names=("m13",), what="lower-blade sink", small=True)

    P.block(2, 200, 90, 44, "2  Balance · which blade it leans to", "balance", "placement cancels")
    P.letter(4, 209, "f")
    P.measure_row(20, 213, 68, 25, P.M.SH, "Upper share", names=("m13", "m3", "m33"), what="upper share", small=True)

    P.block(95, 93, 86, 74, "3  Fast power · the ripple the DS2 carries", "fast", "beyond its own sink")
    P.letter(97, 102, "g")
    P.fast_compass(116, 102, 33, 31, names=False)
    P.letter(97, 140, "h")
    P.measure_row(112, 141, 64, 24, P.GAIN, "Fast power\n(dB)", names=("m28", "m34"), what="fast power", small=True)

    P.block(95, 171, 86, 75, "4  Units · how many dentate cells it recruits", "units", "spike rate rule")
    P.letter(97, 180, "i")
    P.units_compass(116, 180, 33, 31, names=False)
    P.letter(97, 216, "j")
    P.measure_row(112, 217, 64, 24, P.R.UNITS, "Units recruited\n(share)", names=("m26",), what="units recruited",
                  small=True)
    P.save("Fig_DS2_PTEN_v3")


if __name__ == "__main__":
    want = [a for a in sys.argv[1:] if a in ("v1", "v2", "v3")] or ["v1", "v2", "v3"]
    for w in want:
        {"v1": v1, "v2": v2, "v3": v3}[w]()
