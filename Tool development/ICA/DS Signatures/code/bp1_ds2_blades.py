"""DS2s only, blade by blade (12-16): Story 1's page with panel b split into the two blades.

  python bp1_ds2_blades.py   -> Menus, etc/DS2_Blade_by_Blade_121626/

a: each group's average DS2 on the blade-to-blade axis (one common scale).
b: each mouse's average upper-blade and lower-blade DS2 sink, three ways (IED groups, knockout groups, % knockout).
Step-3 types, depth on each recording's own axis, exploratory P (generous, uncorrected), as in the battery menu.
"""
import os
import shutil

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import bm_common as B
from bm_common import F, CTL, PTEN, LABS, EV, UG
F.KO_ALL_LINE, F.KO_W = True, 0.24

OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\DS2_Blade_by_Blade_121626"
NAME = "DS2_Blade_by_Blade_121626"
F.FOOTER = "PTEN vs control dentate spikes \u00b7 DS2s blade by blade \u00b7 exploratory, P values uncorrected \u00b7 2026-12-16"
H = 12.3
WW = 13.5
B.TX, B.TW = 11.3, 1.95
LOW = [l for l in PTEN if F.ko(l) < 15]
HIGH = [l for l in PTEN if F.ko(l) >= 15]
D2 = EV[EV.type == 2]
REF2 = float(np.mean([D2[D2.lab == l].deep_amp.mean() for l in CTL]))     # controls' average deepest DS2 sink = 1


def per_mouse(col, fn="mean"):
    return {l: float(getattr(D2[D2.lab == l][col], fn)()) / REF2 for l in LABS}


UP, LO = per_mouse("up_amp"), per_mouse("lo_amp")


def deviation(v):
    """|mouse - control average|, on the common scale: how far from control, either way (12-16, no log)."""
    ref = np.mean([v[q] for q in CTL])
    return {l: float(abs(v[l] - ref)) for l in LABS}


DUP, DLO = deviation(UP), deviation(LO)
# c: each DS2's upper-blade share of its own sink, upper / (upper + lower): probe distance cancels within the DS2
SH = {l: float((D2[D2.lab == l].up_amp / (D2[D2.lab == l].up_amp + D2[D2.lab == l].lo_amp)).mean()) for l in LABS}
DSH = deviation(SH)


def head(title, kicker):
    fig = plt.figure(figsize=(WW, H))
    F.put(fig, 0.5, 0.42, kicker, 7.5, size=7, color=F.C_POS, weight="bold")
    h = F.put(fig, 0.5, 0.62, title, 11.5, size=13, weight="bold")
    fig.text(0.5 / WW, 1 - (H - 0.28) / H, F.FOOTER, fontsize=6.5, color=F.FAINT, ha="left", va="bottom")
    return fig, 0.62 + h + 0.08


def profiles_row(fig, x, y, w, h, groups):
    gap = 0.18
    wi = (w - gap * (len(groups) - 1)) / len(groups)
    for k, (title, mice) in enumerate(groups):
        ax = F.axes_in(fig, x + k * (wi + gap), y, wi, h)
        for l in mice:
            p = B.uprofile(l, (2,), scale=False) / REF2
            ax.plot(p, UG, color=F.color_of(l) if l not in CTL else F.C_CTL, lw=1.0 if l in CTL else 1.3,
                    ls="--" if l == "m7" else "-", zorder=3 if l not in CTL else 2)
        ax.axvline(0, color=F.FAINT, lw=0.5)
        for v in (0.0, 1.0):
            ax.axhline(v, color=F.SOFT, lw=0.45, ls=":")
        ax.set_ylim(1.6, -0.6)
        ax.set_xlim(-2.6, 1.6)
        ax.set_title(title, fontsize=6.6, color=F.INK, pad=3)
        ax.set_xlabel("CSD at the DS2 peak\n(control average DS2 sink = \u22121)", fontsize=6.0)
        ax.set_yticks([0, 0.5, 1])
        ax.set_yticklabels(["upper-blade\nDS sink", "midway", "lower-blade\nDS sink"] if k == 0 else [], fontsize=5.8)


def build():
    T = {}
    fig, y = head("DS2s blade by blade: the upper-blade sink is smaller in 8 of 9 PTEN mice; the lower-blade sink "
                  "shrinks in the IED\u2212 mice and holds at control in the IED+ mice", "DS2s ONLY \u00b7 EACH BLADE ON ITS OWN")
    F.legend_mice(fig, 0.55, y + 0.05)
    F.put(fig, 0.6, y + 0.32, "Black line: the group's average. Brackets: * P < 0.05, ** < 0.01 (generous, uncorrected); "
          "no bracket: P \u2265 0.05. Dotted: the controls' average.", 5.0, size=5.8, color=F.SOFT)
    F.letter(fig, 0.5, 1.95, "a", "Each group's average DS2 on one common scale: in the high-knockout mice the upper-"
             "blade sink is the smaller one", width=5.3)
    profiles_row(fig, 0.9, 2.22, 4.75, 1.5, [("Controls (7)", CTL), ("Low knockout, 4\u20135% (3)", LOW),
                                               ("High knockout, 19\u201328% (6)", HIGH)])
    F.letter(fig, 0.5, 4.42, "b", "Left: each blade's DS2 sink, averaged as it is (ups and downs can cancel). Right: "
             "each mouse's distance from the control average, either way, so bigger and smaller both count",
             width=10.0)
    axes, daxes = [], []
    for key, vals, top, sub, names in (
            ("up", UP, 4.98, "Upper blade", ("m3", "m28")),
            ("lo", LO, 7.12, "Lower blade", ("m13", "m33"))):
        F.put(fig, 0.66, top - 0.36, sub, 2.0, size=7.0, weight="bold", color=F.INK)
        a1, a2, a3, T[key] = F.three_ways(fig, 0.9, top, 4.75, 1.2, vals,
                                          "%s-blade DS2 sink\n(common scale)" % sub.split()[0].lower(),
                                          names_ied=names, center=np.mean)
        cm = float(np.mean([vals[l] for l in CTL]))
        for a in (a1, a2, a3):
            a.axhline(cm, color=F.FAINT, lw=0.6, ls=":", zorder=0)
        axes += [a1, a2, a3]
        dv = DUP if key == "up" else DLO
        F.put(fig, 5.96, top - 0.36, sub + ": distance from control, either way", 4.0, size=7.0, weight="bold",
              color=F.INK)
        d1, d2, d3, T["d" + key] = F.three_ways(fig, 6.2, top, 4.3, 1.2, dv,
                                                "distance from control\n|mouse − control average|",
                                                names_ied=names, center=np.mean)
        daxes += [d1, d2, d3]
    F.link_y(*axes)
    F.link_y(*daxes)
    top = 9.85
    F.letter(fig, 0.5, top - 0.62, "c", "A third way: each DS2's upper-blade share of its own sink, upper / (upper + "
             "lower), averaged per mouse. Placement cancels inside each DS2, the controls tighten, and the effect shows "
             "both as an average (left) and as a distance either way (right)", width=10.0)
    s1, s2, s3, T["sh"] = F.three_ways(fig, 0.9, top, 4.75, 1.2, SH, "upper-blade share\nupper / (upper + lower)",
                                       names_ied=("m13", "m3", "m33"), center=np.mean)
    cm = float(np.mean([SH[l] for l in CTL]))
    for a in (s1, s2, s3):
        a.axhline(cm, color=F.FAINT, lw=0.6, ls=":", zorder=0)
        a.axhline(0.5, color=F.SOFT, lw=0.5, ls="--", zorder=0)
    t1, t2, t3, T["dsh"] = F.three_ways(fig, 6.2, top, 4.3, 1.2, DSH,
                                        "distance from control\n|share − control average|",
                                        names_ied=("m13", "m3", "m33"), center=np.mean)

    def p(k, c):
        return F.pstr(T[k][c]["p"]) if c in T[k] else "n/a"

    def avg(v, mice):
        return float(np.mean([v[l] for l in mice]))
    ied_neg = [l for l in PTEN if F.subgroup(l) == "IED-"]
    ied_pos = [l for l in PTEN if F.subgroup(l) == "IED+"]
    below = [l for l in PTEN if UP[l] < avg(UP, CTL)]
    above = [l for l in PTEN if l not in below]
    B.text_column(fig, 1.45, [
        ("The claim", "Split by blade, the DS2's shift toward the lower blade (Story 1) is mostly the upper blade "
         "getting smaller. The upper-blade sink drops in almost every PTEN mouse. The lower-blade sink follows IEDs: "
         "smaller in the IED\u2212 mice, at control size in the IED+ mice, with m13 twice the controls."),
        ("How to read it", "DS2s only (step 3's types; no DS1s, no DS3s). a: each mouse's average DS2, depth down the "
         "page, 0 at this recording's own upper-blade DS sink and 1 at its lower. b: for every DS2, the sink peak on each "
         "blade; each dot is the mouse's average, the black line the group's average. One scale for a and b: 1 is the "
         "controls' average deepest DS2 sink, so the two blades can be compared."),
        ("What it shows", "Upper blade: %d of 9 PTEN mice below the control average (%s above); PTEN %.2f against "
         "control %.2f (%s); IED\u2212 %s, low knockout %s, high knockout %s. Lower blade: IED\u2212 %.2f against "
         "control %.2f (%s); IED+ %.2f (%s against control, %s against IED\u2212); m13 %.2f, m33 %.2f. Against "
         "%% knockout, PTEN mice only: upper %s, lower %s." % (
             len(below), ", ".join(above), avg(UP, PTEN), avg(UP, CTL), p("up", "PTEN_vs_CTL"), p("up", "IEDneg_vs_CTL"),
             p("up", "lowKO_vs_CTL"), p("up", "highKO_vs_CTL"), avg(LO, ied_neg), avg(LO, CTL), p("lo", "IEDneg_vs_CTL"),
             avg(LO, ied_pos), p("lo", "IEDpos_vs_CTL"), p("lo", "IEDpos_vs_IEDneg"), LO["m13"], LO["m33"],
             p("up", "KO_dose_PTEN"), p("lo", "KO_dose_PTEN"))),
        ("Distance from control (right)", "Each mouse's blade sink minus the controls' average, sign dropped, on "
         "the same scale as the left, so a mouse 0.5 above and one 0.5 below both count 0.5. No group differs on "
         "either blade (upper: PTEN %s, IED− %s; lower: PTEN %s, IED+ %s). The controls themselves sit up to "
         "%.2f from their own average (m2), as far as most PTEN mice; m13's lower blade (%.2f) is the one clear "
         "outlier. The left's effects are groups moving one way, and the average is the test that sees that." % (
             p("dup", "PTEN_vs_CTL"), p("dup", "IEDneg_vs_CTL"), p("dlo", "PTEN_vs_CTL"), p("dlo", "IEDpos_vs_CTL"),
             DUP["m2"], DLO["m13"])),
("A third way: the share (c)", "Both blades of one DS2 come from the same probe at the same moment, so "
         "dividing a DS2's upper sink by its own total removes most of what probe distance does to absolute size. 0.5 "
         "means even (dashed). The controls fall from %.2f to %.2f, against %.2f to %.2f for the upper sink alone "
         "(b), so a PTEN mouse no longer has to beat placement to stand out. Average: IED+ %s, high knockout %s, PTEN "
         "%s, against %% knockout %s. Distance either way: PTEN %s, IED+ %s, high knockout %s. m13 (%.2f) and m3 "
         "(%.2f) have lost most of their upper share; m33 (%.2f) goes the other way and now counts as far, not as a "
         "cancellation. This is Story 1's balance put on a 0 to 1 scale." % (
             min(SH[l] for l in CTL), max(SH[l] for l in CTL), min(UP[l] for l in CTL), max(UP[l] for l in CTL),
             p("sh", "IEDpos_vs_CTL"), p("sh", "highKO_vs_CTL"), p("sh", "PTEN_vs_CTL"), p("sh", "KO_dose_all"),
             p("dsh", "PTEN_vs_CTL"), p("dsh", "IEDpos_vs_CTL"), p("dsh", "highKO_vs_CTL"), SH["m13"], SH["m3"],
             SH["m33"])),
        ("Caveats", "Absolute sink size also depends on how close the probe passes to each blade; the controls span "
         "%.2f to %.2f on the upper blade. One mouse alone could be placement; a group shift on one blade only is "
         "harder to explain that way." % (min(UP[l] for l in CTL), max(UP[l] for l in CTL))),
    ])
    os.makedirs(OUT, exist_ok=True)
    F.finish(fig)
    fig.savefig(os.path.join(OUT, NAME + ".png"), dpi=300)
    fig.savefig(os.path.join(OUT, NAME + ".pdf"), dpi=600)
    plt.close(fig)
    upm, lom = per_mouse("up_amp", "median"), per_mouse("lo_amp", "median")
    pd.DataFrame([dict(mouse=l, group="control" if l in CTL else "PTEN", IED_status=F.subgroup(l), knockout_pct=F.ko(l),
                       n_DS2=int((D2.lab == l).sum()), upper_blade_DS2_sink_average=UP[l],
                       lower_blade_DS2_sink_average=LO[l], upper_blade_DS2_sink_median=upm[l],
                       lower_blade_DS2_sink_median=lom[l], upper_share_average=SH[l], upper_share_distance_from_control=DSH[l]) for l in LABS]).to_csv(
        os.path.join(OUT, NAME + "_per_mouse.csv"), index=False)
    rows = []
    for k, w in (("up", "upper blade"), ("lo", "lower blade"), ("dup", "upper blade, distance"), ("dlo", "lower blade, distance"), ("sh", "upper share"), ("dsh", "upper share, distance")):
        for c, r in T[k].items():
            rows.append(dict(blade=w, contrast=r["words"], P=r["p"], test=r["test"], effect=r["effect"]))
    pd.DataFrame(rows).to_csv(os.path.join(OUT, NAME + "_tests.csv"), index=False)
    shutil.copy2(os.path.abspath(__file__), OUT)
    print("written", OUT)


if __name__ == "__main__":
    build()
