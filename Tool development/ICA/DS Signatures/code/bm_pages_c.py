"""PTEN vs control DS battery menu (12-14): stories 8-10, the cover, the primer, the adjustment page, methods; and
the merge into one PDF.

  python bm_pages_c.py [s8] [s9] [s10] [cover] [primer] [adjust] [methods] [merge]
"""
import glob
import os
import sys

import numpy as np
from matplotlib.colors import TwoSlopeNorm
from matplotlib.patches import FancyBboxPatch

import bm_common as B
from bm_common import F, r, P, vals, CTL, PTEN, LABS, EV, UG
from bm_pages_a import legend, GA, GB, GC, GD
from bm_pages_b import pair_dots, DS1_MICE

FP = [  # the fingerprint: (measure, short name, log)
    ("balance|all|median", "blade balance\n(lower / upper)", False),
    ("lo_amp|all|median", "lower-blade\nsink", True),
    ("up_amp|all|median", "upper-blade\nsink", True),
    ("lo_area|all|spread", "lower-blade\nsize spread", False),
    ("hf|all|median", "fast power", False),
    ("hf_std|all", "fast power,\nstandard sink", False),
    ("unit_recruited|DS2", "units recruited\nby DS2", False),
    ("ks_burst_gain|all", "burst spikes\nper DS", False),
    ("mua_rec|DS1|median", "cells on\nDS1s", False),
    ("lag|DS1|median", "DS1 blade lag", False),
    ("conflict", "sinks vs cells\ndisagree", False),
    ("ushape_odd", "DSs unlike\ncontrols", False),
    ("n_rate", "DSs per\nminute", True),
]


def robust_z(measure, log=False):
    v = vals(measure)
    f = (lambda x: np.log2(x)) if log else (lambda x: x)
    c = np.array([f(v[l]) for l in CTL if np.isfinite(v[l])])
    md = np.median(c)
    sd = 1.4826 * np.median(np.abs(c - md))
    sd = sd if sd > 0 else np.std(c, ddof=1)
    return {l: (f(v[l]) - md) / sd if np.isfinite(v[l]) else np.nan for l in LABS}


# ============================================================================== STORY 8
def s8():
    fig, y = F.page("Every PTEN mouse leaves the control range, but on its own set of DS measures; only the IED+ mice "
                    "resemble each other, and group averages wash the rest out",
                    "STORY 8 · THE WHOLE PICTURE · MOUSE BY MOUSE", 10)
    legend(fig, y + 0.05)
    Z = np.array([[robust_z(m, lg)[l] for m, _n, lg in FP] for l in PTEN])
    S = np.array([[r(m)["ch_" + l] < 0.05 if np.isfinite(r(m)["ch_" + l]) else False for m, _n, _lg in FP] for l in PTEN])
    F.letter(fig, 0.5, GA[0], "a", "Each PTEN mouse against the controls on 13 measures (robust z); a dot where the "
             "mouse alone is outside the controls", width=5.3)
    ax = F.axes_in(fig, 1.55, GA[1], 3.85, 2.75)
    Zc = np.clip(Z, -8, 8)
    im = ax.imshow(Zc, cmap="PuOr_r", norm=TwoSlopeNorm(0, -8, 8), aspect="auto", interpolation="nearest")
    for i in range(Z.shape[0]):
        for j in range(Z.shape[1]):
            if not np.isfinite(Z[i, j]):
                ax.add_patch(FancyBboxPatch((j - 0.5, i - 0.5), 1, 1, boxstyle="square,pad=0", fc="#f4f4f4", ec="none"))
                ax.text(j, i, "–", ha="center", va="center", fontsize=6, color=F.FAINT)
            elif S[i, j]:
                ax.scatter([j], [i], s=9, color=F.INK, zorder=3)
    ax.set_yticks(range(len(PTEN)))
    ax.set_yticklabels(["%s  %.0f%%  %s" % (l, F.ko(l), "IED+" if F.subgroup(l) == "IED+" else "IED−") for l in PTEN],
                       fontsize=6.2)
    for t, l in zip(ax.get_yticklabels(), PTEN):
        t.set_color(F.color_of(l))
    ax.set_xticks(range(len(FP)))
    ax.set_xticklabels([n for _m, n, _lg in FP], rotation=90, fontsize=5.8)
    ax.tick_params(length=0)
    for sp in ax.spines.values():
        sp.set_visible(False)
    cb = F.axes_in(fig, 5.5, GA[1], 0.09, 2.75)
    cbar = fig.colorbar(im, cax=cb)
    cbar.set_ticks([-8, -4, 0, 4, 8])
    cbar.ax.tick_params(labelsize=5.5)
    cb.set_ylabel("robust z (capped at ±8)", fontsize=5.8)
    n_out = S.sum(1)
    yb = 6.15
    F.letter(fig, 0.5, yb, "b", "How many of the 13 each mouse leaves on its own, and how alike the mice's rows are",
             width=5.3)
    ab = F.axes_in(fig, 0.9, yb + 0.42, 2.2, 1.35)
    for k, l in enumerate(PTEN):
        ab.bar(k, n_out[k], color=F.color_of(l), lw=0)
    ab.set_xticks(range(len(PTEN)))
    ab.set_xticklabels(PTEN, fontsize=5.8, rotation=0)
    ab.tick_params(axis="x", length=0)
    ab.set_ylabel("measures outside\nthe controls (of 13)")
    ac = F.axes_in(fig, 3.75, yb + 0.42, 1.4, 1.4)
    Zf = np.nan_to_num(np.clip(Z, -8, 8))
    Cm = np.corrcoef(Zf)
    imc = ac.imshow(Cm, cmap="RdGy_r", vmin=-1, vmax=1, interpolation="nearest")
    ac.set_xticks(range(len(PTEN))); ac.set_yticks(range(len(PTEN)))
    ac.set_xticklabels(PTEN, rotation=90, fontsize=5.2); ac.set_yticklabels(PTEN, fontsize=5.2)
    ac.tick_params(length=0)
    cb2 = F.axes_in(fig, 5.22, yb + 0.42, 0.07, 1.4)
    c2 = fig.colorbar(imc, cax=cb2)
    c2.set_ticks([-1, 0, 1]); c2.ax.tick_params(labelsize=5.2)
    cb2.set_ylabel("rows correlate", fontsize=5.4)
    iu = np.triu_indices(len(PTEN), 1)
    pos = [PTEN.index(l) for l in PTEN if F.subgroup(l) == "IED+"]
    within = [Cm[i, j] for i, j in zip(*iu) if i in pos and j in pos]
    others = [Cm[i, j] for i, j in zip(*iu) if not (i in pos and j in pos)]
    # c: the whole battery, two lenses
    yc = 8.55
    R_ = B.RES[B.RES.family != "adjustment"]
    pg = R_.PTEN_vs_CTL_p.to_numpy(float)
    pe = R_.either_p.to_numpy(float)
    ok = np.isfinite(pg) & np.isfinite(pe)
    only_e = int(((pe < 0.05) & (pg >= 0.05) & ok).sum())
    only_g = int(((pg < 0.05) & (pe >= 0.05) & ok).sum())
    both = int(((pg < 0.05) & (pe < 0.05) & ok).sum())
    F.letter(fig, 0.5, yc, "c", "All %d battery measures with both lenses: %d clear P < 0.05 only when either direction counts, "
             "%d only as one PTEN group" % (ok.sum(), only_e, only_g), width=5.3)
    ad = F.axes_in(fig, 0.9, yc + 0.28, 2.3, 1.3)
    xg, ye = -np.log10(np.clip(pg[ok], 1e-6, 1)), -np.log10(np.clip(pe[ok], 1e-6, 1))
    ad.scatter(xg, ye, s=6, color=F.SOFT, alpha=0.55, lw=0)
    for nm, lab_ in (("hf|all|median", "fast power"), ("balance|all|median", "blade balance"),
                     ("ks_burst_gain|all", "burst spikes"), ("unit_recruited|DS2", "units recruited")):
        rr_ = B.RES.loc[nm]
        x_, y_ = -np.log10(rr_.PTEN_vs_CTL_p), -np.log10(rr_.either_p)
        ad.scatter([x_], [y_], s=14, color=F.C_POS, zorder=3)
        F.defer_labels(ad, [(x_, y_)], [lab_], color=F.C_POS)
    for v_ in (-np.log10(0.05),):
        ad.axvline(v_, color=F.FAINT, lw=0.6, ls=":"); ad.axhline(v_, color=F.FAINT, lw=0.6, ls=":")
    ad.set_xlabel("PTEN vs control, −log10 P")
    ad.set_ylabel("either direction,\n−log10 P")
    ad.set_xlim(0, 4); ad.set_ylim(0, 4.2)
    F.put(fig, 3.55, yc + 0.35, "Dotted lines: P = 0.05. Up-left of both lines: a measure that moves in PTEN mice in "
          "both directions, so one PTEN mean sits on the control mean. Measures that pass both: %d." % both, 2.0,
          size=6.2, color=F.SOFT)
    B.text_column(fig, GA[0], [
        ("The claim", "Every PTEN mouse leaves the control range somewhere, but mostly in its own way. The measures that "
         "move most (fast power, blade balance, sink size, cell bursts) move in opposite directions in different mice. "
         "The IED+ mice share a pattern; the IED− mice each have their own. Averaged as one PTEN group these "
         "cancel; read mouse by mouse, or in either direction, they do not."),
        ("How to read it", "Each cell is one mouse on one measure: how many control spreads (median absolute deviation "
         "× 1.48) it sits from the control median. Purple below, orange above. A dot marks the mouse alone outside "
         "the 7 controls on a Crawford–Howell single-case test (P < 0.05), the test of the single-case panels in "
         "Stories 1–7. A dash: the measure needs 5 or more DS1s and the mouse has fewer. b, right: how alike two "
         "mice's rows are. c: every battery measure as one dot."),
        ("What it shows", "Measures outside the controls per mouse: %s. Rows of two IED+ mice correlate %.2f on average; "
         "any other pair %.2f. Across the battery, %d measures clear P < 0.05 only in either direction and %d only as "
         "one group." % (", ".join("%s %d" % (l, n) for l, n in zip(PTEN, n_out)), np.mean(within), np.mean(others),
                         only_e, only_g)),
        ("Why it matters", "The viral hit is mosaic: different mice lose PTEN in different cells and different blades. "
         "A study powered on group means will keep finding \"no difference\" for measures like the deepest sink. The "
         "single-case and either-direction tests used throughout this menu fit that design."),
        ("Caveats", "The 13 measures were picked because they lead stories here, so a is a summary, not a test. Robust z "
         "grows fast where controls agree closely (fast power), so colors compare better within a column than across."),
    ])
    B.save(fig, "10_story8_fingerprints")


# ============================================================================== STORY 9
def s9():
    fig, y = F.page("The DSs that look unlike any control DS are the knockout's signature, not junk: they keep their "
                    "own mouse's blade balance and are only a little weaker", "STORY 9 · STEP 4 · WHAT FAILS, AND WHY", 11)
    legend(fig, y + 0.05)
    UC = B.UC
    fl = float(UC["floor"])
    F.letter(fig, 0.5, GA[0], "a", "Each DS's profile in its own frame against the other controls' DS2: m3's passing "
             "and failing DSs both carry the big lower-blade sink", width=5.3)
    grid = UC["grid"]
    for k, l in enumerate(("m26", "m13", "m3", "m33")):
        ax = F.axes_in(fig, 0.9 + k * 1.22, GA[1], 1.05, GA[2])
        at0 = B.PS["at0|" + l].astype(float)
        u = B.PS["u|" + l]
        o = np.argsort(u)
        Pm = np.array([np.interp(grid, u[o], a[o], left=np.nan, right=np.nan) for a in at0])
        Pm = Pm / np.linalg.norm(np.nan_to_num(Pm), axis=1, keepdims=True)
        t = EV[EV.lab == l].type.to_numpy()
        cc = UC["cos|" + l]
        keep = (t == 1) | (t == 2)
        odd = keep & (cc < fl)
        ok = keep & ~odd
        T = UC["tpl2|" + l]
        ax.plot(T / np.nanmax(np.abs(T)), grid, color=F.FAINT, lw=2.4)
        for sel, col, lab_ in ((ok, F.INK, "passes"), (odd, "#c2571a", "fails")):
            if sel.sum() >= 2:
                mm = np.nanmean(Pm[sel], axis=0)
                ax.plot(mm / np.nanmax(np.abs(mm)), grid, color=col, lw=1.1)
        ax.set_ylim(1.6, -0.6)
        ax.axvline(0, color=F.FAINT, lw=0.5)
        for v_ in (0, 1):
            ax.axhline(v_, color=F.SOFT, lw=0.4, ls=":")
        ax.set_title("%s (%s)\n%d of %d fail" % (l, "control" if l in CTL else "%.0f%% KO" % F.ko(l), odd.sum(),
                                                 keep.sum()), fontsize=6.0, pad=2,
                     color=F.C_CTL if l in CTL else F.color_of(l))
        ax.set_xlabel("profile (scaled)", fontsize=6)
        ax.set_yticks([0, 1])
        ax.set_yticklabels(["upper\nsink", "lower\nsink"] if k == 0 else [], fontsize=5.6)
    from matplotlib.lines import Line2D
    fig.legend(handles=[Line2D([], [], color=F.FAINT, lw=2.4, label="the other controls' average DS2"),
                        Line2D([], [], color=F.INK, lw=1.1, label="this mouse's DSs that pass"),
                        Line2D([], [], color="#c2571a", lw=1.1, label="this mouse's DSs that fail")],
               loc="upper left", bbox_to_anchor=(0.9 / 8.5, 1 - (GA[1] + GA[2] + 0.34) / 11), ncol=3, frameon=False,
               fontsize=5.8, handlelength=1.8, columnspacing=1.2)
    m = "ushape_odd"
    rr = r(m)
    F.letter(fig, 0.5, GB[0] + 0.12, "b", "Share of each mouse's DSs whose profile matches the controls worse than 95% "
             "of control DS2s do", width=5.3)
    ab = F.axes_in(fig, 0.9, GB[1] - 0.03, 3.15, GB[2])
    v = vals(m)
    B.PER[m + "_pct"] = B.PER[m] * 100
    B.RES.loc[m + "_pct"] = B.RES.loc[m]
    B.single_case(ab, m + "_pct", "DSs unlike the\ncontrols (%)")
    ae = F.axes_in(fig, 4.65, GB[1] - 0.03, 1.0, GB[2])
    B.either_panel(ae, m)
    F.letter(fig, 0.5, GC[0] - 0.1, "c", "Within each mouse, failing against passing DSs: the same blade balance; a little "
             "less fast power and fewer cells, yet IED+ failures stay above every control", width=5.3)
    rows = []
    for l in LABS:
        d = EV[EV.lab == l]
        t = d.type.to_numpy()
        cc = UC["cos|" + l]
        keep = (t == 1) | (t == 2)
        odd = keep & (cc < fl)
        ok = keep & ~odd
        if odd.sum() < 5:
            rows.append(None)
            continue
        bal = np.log2(d.lo_amp / d.up_amp).to_numpy()
        rows.append(dict(l=l, b_ok=np.nanmedian(bal[ok]), b_odd=np.nanmedian(bal[odd]), h_ok=np.nanmedian(d.hf[ok]),
                         h_odd=np.nanmedian(d.hf[odd]), c_ok=np.nanmedian(d.mua_rec[ok]),
                         c_odd=np.nanmedian(d.mua_rec[odd])))
    rows = [q for q in rows if q]
    PAIRED = {}
    for k, (a_, b_, lab_) in enumerate((("b_ok", "b_odd", "blade balance\nlog2(lower / upper)"),
                                        ("h_ok", "h_odd", "fast power (dB)"),
                                        ("c_ok", "c_odd", "cell recruitment\n(log2)"))):
        ax = F.axes_in(fig, 0.9 + k * 1.72, GC[1], 1.3, GC[2])
        for q in rows:
            col = F.C_CTL if q["l"] in CTL else F.color_of(q["l"])
            ax.plot([0, 1], [q[a_], q[b_]], color=col, lw=1.0, marker="o", ms=3.2, mec="white", mew=0.4,
                    ls="--" if q["l"] == "m7" else "-")
        ax.set_xticks([0, 1]); ax.set_xticklabels(["passes", "fails"])
        ax.set_xlim(-0.3, 1.3)
        ax.set_ylabel(lab_)
        from scipy.stats import wilcoxon
        pt = [q for q in rows if q["l"] in PTEN]
        if len(pt) >= 5:
            p = wilcoxon([q[a_] for q in pt], [q[b_] for q in pt]).pvalue
            PAIRED[a_] = p
            ax.set_title("PTEN mice, paired %s" % P(p), fontsize=5.6, color=F.SOFT, pad=2)
    F.letter(fig, 0.5, GD[0], "d", "Mice whose DSs fail most are the ones whose blade balance moved most (Story 1)",
             width=5.3)
    ad = F.axes_in(fig, 0.9, GD[1], 2.3, GD[2])
    bal = vals("balance|all|median")
    xs = {l: abs(bal[l]) for l in LABS}
    for l in LABS:
        F.mouse_dot(ad, xs[l], 100 * v[l], l)
    F.defer_labels(ad, [(xs[l], 100 * v[l]) for l in ("m3", "m13", "m33", "m7")], ["m3", "m13", "m33", "m7"])
    F.note_y(ad, [100 * v[l] for l in LABS])
    from bat_stats import corr
    cr = corr([xs[l] for l in LABS], [v[l] for l in LABS])
    F.fit_line(ad, [xs[l] for l in LABS], [100 * v[l] for l in LABS])
    ad.set_xlabel("|blade balance| of the mouse")
    ad.set_ylabel("DSs unlike the\ncontrols (%)")
    ad.set_title("all 16 mice: ρ %+.2f, %s" % (cr["rho"], P(cr["p"])), fontsize=5.8, color=F.SOFT, loc="left", pad=3)
    worst = sorted(PTEN, key=lambda l: -v[l])[:4]
    B.text_column(fig, GA[0], [
        ("The claim", "Step 4 of the pipeline threw out DSs unlike the controls' DSs, and threw out far more PTEN DSs "
         "than control DSs. Measured in each recording's own frame, with no geometry assumed, the PTEN DSs that fail "
         "are not noise: within each mouse they keep the same blade balance as its DSs that pass, and in the IED+ mice "
         "their fast power stays above every control's. They are a little weaker than the mouse's passing DSs (less "
         "fast power, fewer cells). They fail mostly because the whole mouse's DS has changed, above all where the "
         "current moved between the blades."),
        ("How to read it", "Each DS's CSD at the peak is laid on the recording's own axis (0 = its upper DS sink, 1 = "
         "its lower), scaled to unit length, and compared (cosine) with the other controls' average DS of its type. The "
         "cutoff is the 5th percentile of control DS2s against the other controls, %.2f; a control mouse loses about 5%%. "
         "c pairs each mouse's passing and failing DSs (mice with 5 or more failing DSs)." % fl),
        ("What it shows", "Most failing DSs: %s. Either direction %s. Failing against passing, PTEN mice paired: blade "
         "balance %s, fast power %s, cells %s. Failing share against |blade balance|: ρ %+.2f, %s." % (
             ", ".join("%s %.0f%%" % (l, 100 * v[l]) for l in worst), P(rr.either_p), P(PAIRED.get("b_ok", np.nan)),
             P(PAIRED.get("h_ok", np.nan)), P(PAIRED.get("c_ok", np.nan)), cr["rho"], P(cr["p"]))),
        ("Why it matters", "Answering the step-4 question: in these mice the DSs a control template rejects are the "
         "knockout's effect. Removing them washes the effect out; this menu keeps every DS step 3 typed."),
        ("Caveats", "The frame stretches each recording between its own two DS sinks, so a mouse whose sinks sit "
         "unusually far apart is drawn to the same height as any other; what remains is the shape."),
    ])
    B.save(fig, "11_story9_failing_dss")


# ============================================================================== STORY 10
def s10():
    fig, y = F.page("Where DS1 sits beside DS2 breaks in two PTEN mice: m13's DS1 sink lies inside DS2's on both "
                    "blades; in m3's lower blade the two coincide", "STORY 10 · DS1 AND DS2 · THE TWO INPUTS", 12)
    legend(fig, y + 0.05)
    F.letter(fig, 0.5, GA[0], "a", "DS1 (orange) and DS2 (blue) average profiles in each recording's own frame",
             width=5.3)
    for k, l in enumerate(("m26", "m60", "m13", "m3")):
        ax = F.axes_in(fig, 0.9 + k * 1.22, GA[1], 1.05, GA[2])
        ref2 = -np.nanmin(B.uprofile(l, (2,)))
        for typ, col in ((2, "#2f6db5"), (1, F.C_DS1)):
            p = B.uprofile(l, (typ,)) / ref2
            ax.plot(p, UG, color=col, lw=1.2)
        ax.set_ylim(1.6, -0.6)
        ax.set_xlim(-1.25, 1.25)
        ax.axvline(0, color=F.FAINT, lw=0.5)
        for v_ in (0, 1):
            ax.axhline(v_, color=F.SOFT, lw=0.4, ls=":")
        ax.set_title("%s (%s)" % (l, "control" if l in CTL else "%.0f%% KO" % F.ko(l)), fontsize=6.2, pad=2,
                     color=F.C_CTL if l in CTL else F.color_of(l))
        ax.set_xlabel("CSD (the mouse's\nDS2 sink = −1)", fontsize=5.8)
        ax.set_yticks([0, 1])
        ax.set_yticklabels(["upper\nsink", "lower\nsink"] if k == 0 else [], fontsize=5.6)
    F.letter(fig, 0.5, GB[0], "b", "How far DS1's sink sits beyond DS2's, outward, as a share of the recording's own "
             "sink-to-sink span", width=5.3)
    for k, (m, lab_) in enumerate((("up_offset12", "upper blade: DS1\nbeyond DS2 (share)"),
                                   ("lo_offset12", "lower blade: DS1\nbeyond DS2 (share)"))):
        ax = F.axes_in(fig, 0.9 + k * 2.6, GB[1] - 0.15, 2.15, GB[2])
        B.single_case(ax, m, lab_)
        ax.axhline(0, color=F.FAINT, lw=0.6, ls=":")
        ax.tick_params(axis="x", labelsize=4.8)
    F.letter(fig, 0.5, GC[0], "c", "How cleanly each recording's DS1s and DS2s separate (step 3; 1 = no overlap) and how "
             "often a DS's two blades disagree on its type", width=5.3)
    ac = F.axes_in(fig, 0.9, GC[1], 2.3, GC[2])
    vs = vals("separation")
    F.dots(ac, vs, {l: F.subgroup(l) for l in LABS}, ["CTL", "IED-", "IED+"], xlabels=["Control", "IED−", "IED+"],
           ylabel="separation index\n(step 3)", names=("m8", "m3"))
    ac2 = F.axes_in(fig, 3.65, GC[1], 2.0, GC[2])
    vd = {l: 100 * x for l, x in vals("discord").items()}
    F.dots(ac2, vd, {l: ("CTL" if l in CTL else "PTEN") for l in LABS}, ["CTL", "PTEN"], xlabels=["Control", "PTEN"],
           ylabel="DSs whose blades\ndisagree (%)", names=("m3", "m59", "m8"))
    F.letter(fig, 0.5, GD[0], "d", "Each DS1's blades, mouse by mouse: where its upper and lower sinks sit between the "
             "mouse's own DS2 (0) and DS1 (1) depths", width=5.3)
    ad = F.axes_in(fig, 0.9, GD[1], 4.75, GD[2])
    for k, l in enumerate(DS1_MICE):
        d = EV[(EV.lab == l) & (EV.type.isin([1, 2]))]
        x = k + (0.7 if l in PTEN else 0)
        for b, off, mk in (("up", -0.15, "^"), ("lo", 0.15, "v")):
            vv = d[b + "_rel12"].to_numpy()
            t = d.type.to_numpy()
            jit = (np.random.RandomState(k).rand(vv.size) - 0.5) * 0.18
            ad.scatter(x + off + jit[t == 2], vv[t == 2], s=2, color="#2f6db5", alpha=0.25, lw=0, marker=mk)
            ad.scatter(x + off + jit[t == 1], vv[t == 1], s=6, color=F.C_DS1, alpha=0.9, lw=0, marker=mk)
    ad.axhline(0, color=F.FAINT, lw=0.5, ls=":"); ad.axhline(1, color=F.FAINT, lw=0.5, ls=":")
    ad.axhline(0.5, color=F.LEADER, lw=0.5)
    ad.set_ylim(-1.5, 2.5)
    ad.set_xticks([k + (0.7 if l in PTEN else 0) for k, l in enumerate(DS1_MICE)])
    ad.set_xticklabels(DS1_MICE, fontsize=6)
    ad.tick_params(axis="x", length=0)
    ad.set_ylabel("sink depth, 0 = own DS2,\n1 = own DS1 (▲ upper, ▼ lower)", fontsize=6)
    ou, ol = vals("up_offset12"), vals("lo_offset12")
    B.text_column(fig, GA[0], [
        ("The claim", "In controls and in most PTEN mice the DS1 sink lies farther out along the dendrites than the DS2 "
         "sink on both blades: the lateral entorhinal input lands beyond the medial. Two knockout mice break that "
         "order. In m13 the DS1 sink lies inside DS2's on both blades (the order is flipped). In m3 the lower blade's "
         "DS1 and DS2 sinks coincide, and a quarter of its DSs have one blade at DS1 depth and the other at DS2 depth."),
        ("How to read it", "Positions are on the recording's own axis (0 = its upper DS sink, 1 = its lower), so a "
         "distance is a share of that recording's span, whatever the probe's angle. Outward is away from the other "
         "blade. d: every DS (blue DS2s, orange DS1s), each blade placed between the same mouse's own DS2 and DS1 "
         "depths; a DS with one blade above 0.5 and the other below disagrees with itself."),
        ("What it shows", "DS1 beyond DS2, upper blade: controls %.2f to %.2f; m13 %.2f. Lower: controls %.2f to %.2f; "
         "m13 %.2f, m3 %.2f. Disagreeing blades: m3 %.0f%%, most of any mouse (control m59 %.0f%%)." % (
             min(ou[l] for l in CTL if np.isfinite(ou[l])), max(ou[l] for l in CTL if np.isfinite(ou[l])), ou["m13"],
             min(ol[l] for l in CTL if np.isfinite(ol[l])), max(ol[l] for l in CTL if np.isfinite(ol[l])), ol["m13"],
             ol["m3"], vd["m3"], vd["m59"])),
        ("Why it matters", "This is the DS whose top blade looks like DS2 and bottom blade like DS1, measured inside "
         "each mouse. It is rare in most mice and common in m3, the mouse with the lowest separation and the most "
         "lower-heavy DSs (Story 1)."),
        ("Caveats", "Needs 3 or more DS1s (offsets) or 5 (panel d); m21, m22, m2, m5 and m34 have too few. The "
         "separable / not separable call is left to the reader; only the index is shown."),
    ])
    B.save(fig, "12_story10_ds1_ds2_order")


# ============================================================================== COVER
def menu_rows():
    rb, rh, rd, ru = r("balance|all|median"), r("hf|all|median"), r("deep_amp|all|median"), r("unit_recruited|DS2")
    lo = vals("lo_amp|all|median")
    R_ = B.RES[B.RES.family != "adjustment"]
    only_e = int(((R_.either_p < 0.05) & (R_.PTEN_vs_CTL_p >= 0.05)).sum())
    n_hf = int(sum(rh["ch_" + l] < 0.05 for l in PTEN))
    return [
        ("1", "Place", "The lower blade takes over",
         "In all 6 high-knockout mice the DS's current sits more in the lower (infrapyramidal) blade; m13 and m3 go to "
         "the extreme, m33 (4%) the other way.", "high KO vs control %s; either direction %s" % (
             P(rb.highKO_vs_CTL_p), P(rb.either_p)), 3),
        ("2", "Size (6A)", "Bigger sinks, hidden on one blade",
         "Some PTEN mice carry a far bigger sink (m13's lower blade %.1f× control), others far smaller ones; the "
         "deepest-sink number averages them away." % (lo["m13"] / B.REF),
         "6A PTEN vs control %s; m13 alone %s" % (P(rd.PTEN_vs_CTL_p), P(r("lo_amp|all|median")["ch_m13"])), 4),
        ("3", "Fast power (6B)", "Two directions",
         "Fast power leaves the control range in %d of 9 PTEN mice, up with IEDs, down without; one PTEN group sees "
         "nothing." % n_hf, "PTEN vs control %s; either direction %s" % (P(rh.PTEN_vs_CTL_p), P(rh.either_p)), 5),
        ("4", "Cells", "DS2 moves more of the dentate",
         "DS2s recruit three of four dentate units in high-knockout mice, two of five in controls (Kilosort, all 16).",
         "PTEN vs control %s; high KO %s" % (P(ru.PTEN_vs_CTL_p), P(ru.highKO_vs_CTL_p)), 6),
        ("5", "Cells", "DS1s stop being quiet",
         "In m7, m3 and m1 the cells fire on DS1s; the cells stop telling DS1 from DS2; DS1 bursts rise with knockout.",
         "m7, m3 alone %s, %s; bursts ρ %+.2f, %s" % (P(r("cells_auc12")["ch_m7"]), P(r("cells_auc12")["ch_m3"]),
                                                          r("ks_burst_share|DS1").KO_dose_PTEN_effect,
                                                          P(r("ks_burst_share|DS1").KO_dose_PTEN_p)), 7),
        ("6", "Timing", "DS1 blades out of step",
         "A DS1 reaches the upper blade 1–3 ms before the lower in controls; the lower ties or leads in 4 of 7 PTEN "
         "mice.", "PTEN vs control %s" % P(r("lag|DS1|median").PTEN_vs_CTL_p), 8),
        ("7", "Uniformity", "Stereotyped lower-blade DSs",
         "IED+ mice's lower-blade DSs vary little from one to the next; m33 the most.",
         "IED+ vs control %s" % P(r("lo_area|all|spread").IEDpos_vs_CTL_p), 9),
        ("8", "Whole picture", "Every mouse, its own way",
         "Each PTEN mouse leaves the controls on its own measures; only the IED+ mice look alike; %d battery measures "
         "show only in either direction." % only_e, "per-mouse fingerprints", 10),
        ("9", "Step 4", "Failing DSs are the signature",
         "DSs unlike any control DS keep their mouse's blade balance; they fail because the mouse's DS changed.",
         "either direction %s" % P(r("ushape_odd").either_p), 11),
        ("10", "DS1 and DS2", "The order breaks in two mice",
         "m13's DS1 sink lies inside DS2's on both blades; m3's lower-blade DS1 and DS2 coincide.",
         "m13 alone %s" % P(r("up_offset12")["ch_m13"]), 12),
    ]


def cover():
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(8.5, 11))
    F.put(fig, 0.6, 0.55, "BARRY LAB · PTEN VS CONTROL DENTATE SPIKES · THE STEP-4 DEEP DIVE · 2026-12-14", 7.4,
          size=7, color=F.C_POS, weight="bold")
    h = F.put(fig, 0.6, 0.78, "What is different about PTEN dentate spikes: a battery of %d measures and the ten stories "
              "it supports" % (len(B.RES) - int((B.RES.family == "adjustment").sum())), 7.3, size=19, weight="bold",
              line=1.12)
    y = 0.78 + h + 0.12
    y += F.put(fig, 0.6, y, "16 mice, one baseline recording each: 7 controls and 9 sparse PTEN knockouts (4 without IEDs, "
               "5 with). Every DS typed by the final pipeline up to step 3 (time order, drift, ICA + Kilosort: DS1 / DS2 / "
               "DS3); nothing removed after that. Exploratory: one number per mouse, generous tests, no correction.",
               7.3, size=8.6, color=F.SOFT, line=1.3) + 0.2
    F.put(fig, 0.6, y, "The rule every measure keeps", 7.3, size=9, weight="bold")
    y += 0.24
    y += F.put(fig, 0.6, y, "No cell layer is guessed and no geometry is assumed. Depth is always relative to the recording "
               "itself: 0 where its upper-blade DS sink sits, 1 where its lower-blade sink sits, so a distance is a share "
               "of that recording's own span and the probe's angle cancels. Sizes are on one common scale (control "
               "average = 1). Timing, firing and fast power need no depth at all.", 7.3, size=7.6, line=1.3) + 0.18
    F.put(fig, 0.6, y, "Three lenses on every measure", 7.3, size=9, weight="bold")
    y += 0.24
    y += F.put(fig, 0.6, y, "Group tests (control / IED− / IED+, control / low / high knockout, % knockout, PTEN vs "
               "control). Either direction: do PTEN mice sit farther from the control center than controls do, whichever "
               "way? Single case: each PTEN mouse alone against the 7 controls (Crawford–Howell). The last two exist "
               "because the viral hit differs from mouse to mouse, and a group mean washes out mice that move in opposite "
               "directions.", 7.3, size=7.6, line=1.3) + 0.2
    F.put(fig, 0.6, y, "The narrative in one paragraph", 7.3, size=9, weight="bold")
    y += 0.24
    y += F.put(fig, 0.6, y, "A sparse PTEN knockout reshapes the dentate spike mouse by mouse. In every high-knockout mouse "
               "the DS's current moves toward the lower blade, the blade that carries most knockout cells and where the "
               "theta current doubles; there some DSs grow far beyond any control's and become stereotyped, while in "
               "other mice sinks shrink. Fast power at the DS leaves the control range in almost every PTEN mouse, up "
               "where there are IEDs and down where there are none. The cells change with it: DS2s recruit far more of "
               "the dentate's units, and in some mice the cells start firing, in bursts, on DS1s that should leave them "
               "silent, while the two blades fall out of step for DS1. Because each mouse breaks in its own way, one "
               "PTEN group average hides most of this; the DSs a control template rejects are the knockout's signature, "
               "not noise.", 7.3, size=7.6, line=1.32) + 0.25
    F.put(fig, 0.6, y, "The menu", 7.3, size=9, weight="bold")
    y += 0.3
    cols = [0.6, 0.95, 1.75, 3.45, 6.05, 7.62]
    heads = ["#", "Step", "Story", "What we could claim", "Best number (uncorrected)", "Page"]
    for x, t in zip(cols, heads):
        F.put(fig, x, y, t, 2.4, size=6.8, color=F.SOFT, weight="bold")
    y += 0.25
    for row in menu_rows():
        n, fam, story, claim, num, page_ = row
        hs = [F.put(fig, cols[0], y, n, 0.3, size=6.9),
              F.put(fig, cols[1], y, fam, 0.78, size=6.9),
              F.put(fig, cols[2], y, story, 1.62, size=6.9, weight="bold"),
              F.put(fig, cols[3], y, claim, 2.5, size=6.6, line=1.25),
              F.put(fig, cols[4], y, num, 1.5, size=6.6, line=1.25),
              F.put(fig, cols[5], y, str(page_), 0.3, size=6.9)]
        y += max(hs) + 0.1
        fig.add_artist(plt.Line2D([0.6 / 8.5, 8.0 / 8.5], [1 - (y - 0.05) / 11] * 2, color=F.GRID, lw=0.6))
    y += 0.1
    F.put(fig, 0.6, y, "Page 2: the mice, the frame and the lenses. Page 13: what the unitless depth did (and why it may "
          "be a result itself). Page 14: methods, files, what next. Tables of every measure and every test are in the "
          "tables folder.", 7.3, size=6.8, color=F.SOFT)
    fig.text(0.5 / 8.5, 1 - 10.72 / 11, "PTEN vs control dentate spikes · battery menu · exploratory, P values "
             "uncorrected · 2026-12-14", fontsize=6.5, color=F.FAINT, ha="left", va="bottom")
    fig.text(1 - 0.5 / 8.5, 1 - 10.72 / 11, "1", fontsize=6.5, color=F.FAINT, ha="right", va="bottom")
    B.save(fig, "01_menu")


# ============================================================================== PRIMER
def primer():
    import sigcommon as C
    from drift1_estimate import correct
    fig, y = F.page("The mice, the frame every depth is measured in, and the three lenses", "PRIMER · HOW TO READ "
                    "THIS MENU", 2)
    F.letter(fig, 0.5, 1.25, "a", "A control's DSs (m26, every DS averaged): CSD by depth and time, depth on the "
             "recording's own axis", width=5.3)
    lab = "m26"
    rr_ = C.R[lab]
    dr = np.load(os.path.join(B.D, "drift1.npz"))["d|" + lab]
    X = np.moveaxis(C.dsdata.fill_bad(np.moveaxis(np.asarray(rr_.csd, float), 1, -1), list(rr_.bad_rows)), -1, 1)
    X = correct(X, dr) * 2.5 / B.REF
    M = X.mean(0)
    L = rr_.landmarks
    u = (np.arange(64) - L["U"]) / (L["L"] - L["U"])
    tm = np.asarray(rr_.t_ms, float)
    ax = F.axes_in(fig, 1.1, 1.55, 2.6, 2.1)
    keep = (u >= -0.6) & (u <= 1.6)
    vm = np.nanpercentile(np.abs(M[keep]), 99)
    ax.imshow(M[keep], aspect="auto", cmap="RdBu_r", vmin=-vm, vmax=vm,
              extent=[tm[0], tm[-1], u[keep][-1] + 0.5 / (L["L"] - L["U"]), u[keep][0] - 0.5 / (L["L"] - L["U"])])
    for v_, t_ in ((0, "u = 0: upper-blade DS sink"), (1, "u = 1: lower-blade DS sink")):
        ax.axhline(v_, color=F.INK, lw=0.5, ls=":")
        ax.text(-29, v_ - 0.04, t_, fontsize=5.6, va="bottom", color=F.INK)
    ax.set_xlim(-30, 30)
    ax.set_xlabel("time from the DS peak (ms)")
    ax.set_ylabel("depth on the recording's own axis (u)")
    ax.text(0.02, 0.02, "blue: sink   red: source", transform=ax.transAxes, fontsize=5.6, color=F.SOFT)
    F.put(fig, 4.15, 1.6, "Every depth in this menu is a position on this axis: 0 at the recording's own upper-blade "
          "DS sink, 1 at its lower-blade sink, both taken from the mean of all its DSs. Upper blade = u below 0.5, lower "
          "= u from 0.5. Nothing else about the anatomy is used: no layer labels, no cell-layer guess, no micrometers "
          "across mice. Each DS's sinks are then found on its own, per blade, in u −0.6 to 1.6.", 1.55, size=6.3,
          color="#333333", line=1.3)
    F.letter(fig, 0.5, 4.3, "b", "The 16 mice and their step-3 DSs", width=5.3)
    cols = ["mouse", "group", "KO %", "minutes", "DSs", "DS1", "DS2", "DS3", "Kilosort units", "sorted by"]
    xs = [0.55, 1.05, 1.75, 2.2, 2.7, 3.1, 3.5, 3.9, 4.3, 5.0]
    yy = 4.55
    for x, c in zip(xs, cols):
        F.put(fig, x, yy, c, 0.9, size=6.3, color=F.SOFT, weight="bold")
    yy += 0.2
    for l in LABS:
        d = EV[EV.lab == l]
        t = d.type.to_numpy()
        src = "lab" if l not in ("m61", "m60", "m59") else "VACC (new)"
        row = [l, "control" if l in CTL else ("PTEN " + ("IED+" if F.subgroup(l) == "IED+" else "IED−")),
               "%.1f" % F.ko(l) if l in PTEN else "0", "%.0f" % d.dur_min.iloc[0], str(len(d)), str((t == 1).sum()),
               str((t == 2).sum()), str((t == 3).sum()), "%d" % d.ks_units.iloc[0], src]
        for x, c in zip(xs, row):
            F.put(fig, x, yy, c, 1.2, size=6.3, color=F.C_CTL if (l in CTL and x == xs[0]) else
                  (F.color_of(l) if x == xs[0] else F.INK))
        yy += 0.165
    F.put(fig, 0.55, yy + 0.05, "m6 is out (an injected wild type whose injection missed); m51 has 5 events. Units: "
          "Kilosort 4 clusters whose depth falls inside the DS frame.", 5.2, size=5.9, color=F.SOFT)
    F.letter(fig, 0.5, 8.15, "c", "The three lenses, and what a star means", width=5.3)
    F.put(fig, 0.6, 8.4, "Group tests. One number per mouse (its median over its DSs, or a ratio within it). Every "
          "applicable test is run and the smallest P is shown (two groups: Mann–Whitney, Welch t, Student t; three "
          "groups: ANOVA, Kruskal–Wallis, ordered trend; knockout %: Spearman, exact for nine mice, Pearson, "
          "Kendall). Brackets: * < 0.05, ** < 0.01, *** < 0.001.\n\nEither direction. Each mouse's distance from the "
          "control median in control spreads (|robust z|; a control is measured against the other six). PTEN against "
          "control on that distance (Mann–Whitney, Welch), and Brown–Forsythe and Fligner–Killeen counted "
          "only when PTEN mice spread more.\n\nSingle case. One PTEN mouse against the 7 controls (Crawford & Howell "
          "1998: a t test of one value against a small sample, df 6). The gray band in those panels is where a new "
          "control mouse would fall 95% of the time; a star above a mouse is its own P.", 5.1, size=6.4, color="#333333",
          line=1.3)
    B.text_column(fig, 1.25, [
        ("What this round is", "The deep dive the pipeline's step 4 was meant to be. Step 3 types every DS; step 4 used "
         "to throw away DSs unlike control DSs, and threw away far more PTEN DSs. Here nothing is thrown away: each DS is "
         "measured, and the question is what differs."),
        ("What changed since the last menus", "Types come from the final pipeline (ICA + Kilosort), not the Root Canal "
         "classifiers. m6 is out. m61, m60 and m59 were spike-sorted on the VACC (Kilosort 4.0.37 with the lab's "
         "settings), so every mouse has Kilosort units. Depth no longer leans on any layer estimate."),
        ("How the pages work", "Each page leads with the finding, then panels from how the number is taken to what it "
         "shows, with every mouse visible. Mouse colors: control gray, PTEN IED− light, IED+ dark, m7 a diamond."),
    ])
    B.save(fig, "02_primer")


# ============================================================================== THE ADJUSTMENT
def adjust():
    fig, y = F.page("What the unitless depth did: spans differ 2.5-fold within the controls themselves, and taking them "
                    "out changed no group result", "THE ADJUSTMENT · MICROMETERS AGAINST THE RECORDING'S OWN SPAN", 13)
    legend(fig, y + 0.05)
    F.letter(fig, 0.5, GA[0], "a", "The ruler: each recording's span between its two DS sinks, in micrometers", width=5.3)
    v = vals("span_um")
    F.three_ways(fig, 0.9, GA[1] + 0.25, 4.75, GA[2] - 0.15, v, "upper-to-lower DS\nsink span (µm)",
                 names_ied=("m2", "m22", "m5", "m3"))
    F.letter(fig, 0.5, GB[0] + 0.1, "b", "Sink width at half peak in micrometers (left) and as a share of the span "
             "(right): neither differs, before or after", width=5.3)
    for k, (m, lab_) in enumerate((("lo_fw_um|all|median", "lower width (µm)"),
                                   ("lo_fw_u|all|median", "lower width (share)"),
                                   ("up_fw_um|all|median", "upper width (µm)"),
                                   ("up_fw_u|all|median", "upper width (share)"))):
        ax = F.axes_in(fig, 0.95 + k * 1.24, GB[1] + 0.1, 0.82, GB[2])
        vv = vals(m)
        g = {l: ("CTL" if l in CTL else "PTEN") for l in LABS}
        F.dots(ax, vv, g, ["CTL", "PTEN"], xlabels=["Ctl", "PTEN"], ylabel=lab_)
        F.defer_brackets(ax, [(0, 1, float(r(m).PTEN_vs_CTL_p))], show_ns=True)
        ax.yaxis.label.set_size(5.8)
    F.letter(fig, 0.5, GC[0] + 0.1, "c", "Where the span comes from: recordings with one source between the blades have "
             "the short spans, those with two the long ones", width=5.3)
    import sigcommon as C
    ax = F.axes_in(fig, 0.9, GC[1] + 0.1, 2.3, GC[2])
    gap = {l: C.R[l].landmarks["source_gap_um"] * 0.4 for l in LABS}
    for l in LABS:
        F.mouse_dot(ax, gap[l], v[l], l)
    F.note_y(ax, [v[l] for l in LABS])
    F.defer_labels(ax, [(gap[l], v[l]) for l in ("m2", "m26", "m61", "m5", "m3")], ["m2", "m26", "m61", "m5", "m3"])
    ax.set_xlabel("distance between the two\nsources at the DS peak (µm)")
    ax.set_ylabel("sink-to-sink span (µm)")
    ax2 = F.axes_in(fig, 3.65, GC[1] + 0.1, 2.0, GC[2])
    vb = vals("srcsink|all|median")
    F.dots(ax2, vb, {l: F.subgroup(l) for l in LABS}, ["CTL", "IED-", "IED+"], xlabels=["Ctl", "IED−", "IED+"],
           ylabel="source between the blades\n/ mean sink peak", log=True)
    ax2.set_title("the older center-source ratio", fontsize=5.8, color=F.SOFT, pad=3)
    cs = [v[l] for l in CTL]
    B.text_column(fig, GA[0], [
        ("The question", "Inside one recording, depths in micrometers still depend on the angle and place the probe "
         "crosses the dentate (ML/AP). Every depth in this menu is therefore a share of the recording's own span "
         "between its two DS sinks. This page shows what that adjustment did."),
        ("What it shows", "Spans: controls %.0f to %.0f µm, PTEN %.0f to %.0f (PTEN vs control %s). They follow "
         "the probe's path: where it crosses near the crest there is one source between the blades and the span is "
         "short (m2, m26, m61); where it crosses the hilus between two separate blades there are two sources and the "
         "span is long. Sink widths differ by neither group, in micrometers or as a share. The older ratio of the "
         "source between the blades to the two sinks does not differ either (IED groups %s)." % (
             min(cs), max(cs), min(v[l] for l in PTEN), max(v[l] for l in PTEN), P(r("span_um").PTEN_vs_CTL_p),
             P(r("srcsink|all|median").IED3_p))),
        ("Is it a result?", "Not a group one: the spans of PTEN and control mice overlap, so no story here depends on "
         "the ruler. What the ruler does do is make positions comparable across mice whose probes crossed at "
         "different places. As noted when this was raised, a ratio such as center source over the two adjacent sinks "
         "washes out when a sink broadens; the per-blade measures in Stories 1, 2 and 7 avoid that by measuring each "
         "blade's sink on its own."),
        ("Caveats", "Two separate sources need a hilus wide enough to resolve, so the span also depends on the "
         "dentate's own shape. Within one recording the u axis is linear between the two sinks; nothing beyond them is "
         "rescaled."),
    ])
    B.save(fig, "13_the_adjustment")


# ============================================================================== METHODS
def methods():
    import matplotlib.pyplot as plt
    fig, y = F.page("Methods, files, and what each story needs next", "METHODS · FILES · WHAT NEXT", 14)
    left = [
        ("Recordings and events", "16 mice (7 controls: m26, m61, m60, m59, m22, m21, m2; 9 PTEN: m8, m33, m1, m13, "
         "m28, m7, m3, m5, m34), one baseline session each, H3 probe, 64 contacts 20 µm apart. The DS events are "
         "the Halo set (battery v6), the poster's own; the pipeline's step 1 drift correction (Kilosort-style "
         "registration of spike depths) is applied to the CSD. CSD at the DS peak = mean over ±3 ms, ×2.5 "
         "for true µA/mm²."),
        ("Types", "The final pipeline's step 3 (data/pipe.npz both|): ICA generators seed a two-group split of each "
         "DS's sink positions; the dentate cells pick which generator is DS1 and are weighed with the sinks; DS1 or "
         "DS2 at 80% certainty, DS3 between. No garbage step."),
        ("Per DS", "Per blade (u < 0.5 upper, ≥ 0.5 lower, inside u −0.6..1.6): sink peak, its depth "
         "(parabolic sub-contact), width at half peak, total sink (area of the negative lobe), and the sink's time "
         "course at its own contact (peak time, 10–90% rise, decay, width at half peak, 1 kHz with sub-sample "
         "crossings); the source between the blades; the deepest sink anywhere (the poster's 6A number); position "
         "between the same mouse's DS1 and DS2 depths. Fast power: the poster's Root Canal number of the same events "
         "(240–420 Hz, ±16.5 ms against 150 ms earlier, dB). Own-frame shape: the profile on a 45-point u "
         "grid, unit length, cosine against the other controls' average of its type."),
        ("Cells", "Raw threshold crossings (300–5000 Hz, common median reference, −4.5 σ) on contacts "
         "inside the DS frame, all 16 mice: recruitment = log2 of crossings in −10..+15 ms over the session "
         "baseline. Kilosort 4.0.37 units (lab sorts for 13 mice; m61, m60, m59 sorted this round on a VACC H200 with "
         "the lab's Config B: batch 90000, Th 7/6, nblocks 0, CAR, channels 7, 37, 58 dropped; the raw .ncs converted as "
         "the lab's perpl_NLX2Binary.m does). Replication: m26 resorted the same way gave 76 units against the lab's "
         "80 (27 good each) and 95% of the lab's spikes within 0.5 ms. Bursts: a spike within 6 ms of the same unit's "
         "previous spike."),
        ("Statistics", "One number per mouse. Group: the story menus' generous rule (smallest P of the applicable "
         "tests). Either direction and single case as on page 2. Exploratory; no correction. Measures needing DS1s use "
         "mice with at least 5 (3 for offsets)."),
    ]
    right = [
        ("Files", "This folder: the merged PDF, pages/ (PDF and 300 dpi PNG per page), tables/ "
         "(battery_per_mouse.csv: every measure per mouse; battery_results.csv: every lens on every measure; "
         "battery_P_below_0.05.csv: what passes any lens), code/ (bat0_events.py, bat1_battery.py, bm_*.py and the "
         "VACC sort scripts). The working copies live in Tool development/ICA/DS Signatures/code."),
        ("What each story needs next", "1 and 2: histology per blade (where the knockout cells are in each mouse) to set "
         "against each mouse's blade balance and sink size. 3: nothing new; it is the poster's 6B redrawn. 4 and 5: "
         "Phy-curated units, or a waveform split of granule cells from interneurons. 6: more DS1s, i.e. longer "
         "recordings. 7: the same in the CNO sessions. 9: decide whether step 4 should stay off for PTEN mice; this "
         "menu says yes. 10: m13 and m3 on a second session."),
        ("Open decisions", "Step 4 (garbage) is left out here. If it comes back it should use the own-frame comparison "
         "of Story 9, never micrometers across mice, and should not be applied to PTEN mice without looking at what it "
         "removes. Kilosort now exists for m61, m60 and m59; the pipeline's step 3 still uses raw crossings for them, so "
         "the accepted labels are unchanged (pipe1_run.py pins this)."),
    ]
    yy = 1.55
    for h, t in left:
        F.put(fig, 0.6, yy, h, 3.6, size=8, weight="bold")
        yy += 0.2
        yy += F.put(fig, 0.6, yy, t, 3.6, size=6.6, color="#333333", line=1.32) + 0.18
    yy = 1.55
    for h, t in right:
        F.put(fig, 4.55, yy, h, 3.4, size=8, weight="bold")
        yy += 0.2
        yy += F.put(fig, 4.55, yy, t, 3.4, size=6.6, color="#333333", line=1.32) + 0.18
    B.save(fig, "14_methods_files_next")


def merge():
    """one PDF of every page, by PyMuPDF (miniconda's Python has it; the main Python does not)."""
    import subprocess
    out = os.path.join(B.OUT, "DS_PTEN_vs_CTL_Menu_121426.pdf")
    files = sorted(glob.glob(os.path.join(B.PAGES, "*.pdf")))
    src = ("import fitz, sys\nd = fitz.open()\nfor f in sys.argv[2:]:\n    d.insert_pdf(fitz.open(f))\n"
           "d.save(sys.argv[1], garbage=3, deflate=True)\nprint(d.page_count, 'pages')\n")
    py = os.path.join(os.environ["USERPROFILE"], "miniconda3", "python.exe")
    r_ = subprocess.run([py, "-c", src, out] + files, capture_output=True, text=True)
    print(r_.stdout.strip(), r_.stderr.strip()[-300:], out)


if __name__ == "__main__":
    for w in (sys.argv[1:] or ["s8", "s9", "s10"]):
        globals()[w]()
