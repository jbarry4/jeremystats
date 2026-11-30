"""The Jeremy menu's CNO supplement (2026-11-29): the two CNO questions, each on pages in the Jeremy menu's format (kicker,
the question word for word, "Results show:" in one sentence, lettered panels whose headings state the finding, and the
text column: how it was measured, what it shows, reading, caveats), then every mouse and how the supplement was made.

  python cpages.py cover qa qa2 qb qb2 qb3 every how

Reads data/q_rates.json, q_fast_rc.json (this folder's c6 and c7) and the VACC numbers (data/vacc_menu/...).
"""
import json
import os
import pickle
import sys
import warnings

import numpy as np
from matplotlib import patches
from matplotlib.lines import Line2D
from matplotlib import transforms

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cfig as F  # noqa: E402
import cno_lib as L  # noqa: E402

OUT = os.path.join(os.path.dirname(HERE), "pages")
DATE = "2026-11-29"
TX, TW = 5.95, 2.05
G3 = ["CTL", "IED-", "IED+"]
GW = {"CTL": "Control", "IED-": "IED−", "IED+": "IED+"}
QUESTIONS = {
    "A": "How do IED rates differ post CNO (for PTEN, with KO %, KO Hi Lo, IED+/IED-) it may increase/decrease it for some.",
    "B": "seeing how fast (240-420 Hz) power changes in the CNO sessions for (Control, IED-, and IED+) and (Control, Hi, Lo) "
         "mice and a KO% scale",
}
PAGE_OF = {"A": 2, "A2": 3, "B": 4, "B2": 5, "B3": 6, "every": 7, "how": 8}
R = json.load(open(os.path.join(L.DATA, "q_rates.json")))
FR = json.load(open(os.path.join(L.DATA, "q_fast_rc.json")))
ANSWER = {}


def vm(name):
    """A number file the VACC made (data/vacc_menu), or None while it is not home."""
    p = os.path.join(L.DATA, "vacc_menu", name)
    if not os.path.exists(p):
        return None
    with open(p, "rb") as fh:
        return pickle.load(fh)


# ============================================================================ page frame and text
def jpage(key, results, kicker):
    fig = F.plt.figure(figsize=(8.5, 11))
    F.put(fig, 0.5, 0.42, kicker, 7.5, size=7, color=F.C_POS, weight="bold")
    y = 0.62
    q = QUESTIONS.get(key[0]) if key in ("A", "B") else None
    if q:
        y += F.put(fig, 0.5, y, "Asked: “%s”" % q, 7.5, size=8.6, color=F.SOFT, style="italic") + 0.06
    y += F.put(fig, 0.5, y, "Results show: " + results, 7.5, size=12, weight="bold")
    fig._hdr_y = max(1.55, y + 0.12)
    fig.text(1 - 0.5 / 8.5, 1 - 10.72 / 11, "%s" % PAGE_OF[key], fontsize=6.5, color=F.FAINT, ha="right", va="bottom")
    fig.text(0.5 / 8.5, 1 - 10.72 / 11, "Jeremy menu, CNO supplement · exploratory, P values uncorrected · %s" % DATE,
             fontsize=6.5, color=F.FAINT, ha="left", va="bottom")
    return fig, y + 0.12


def textcol(fig, blocks, y=None):
    y = getattr(fig, "_hdr_y", 1.55) if y is None else y
    for head, body in blocks:
        if head:
            y += F.put(fig, TX, y, head, TW, size=7.2, weight="bold") + 0.03
        y += F.put(fig, TX, y, body, TW, size=6.6, color=F.INK) + 0.14
    return y


def P(p):
    return F.pnum(p)


def legend_sessions(fig, x, y):
    """Mice by group, and the two sessions: open = baseline (the Jeremy menu's recording), filled = CNO."""
    W, H = fig.get_size_inches()
    hs = [Line2D([], [], ls="", marker="o", ms=4.5, mfc=F.C_CTL, mec="white", label="Control"),
          Line2D([], [], ls="", marker="o", ms=4.5, mfc=F.C_NEG, mec="white", label="PTEN IED−"),
          Line2D([], [], ls="", marker="o", ms=4.5, mfc=F.C_POS, mec="white", label="PTEN IED+"),
          Line2D([], [], ls="", marker="o", ms=4.5, mfc="white", mec=F.SOFT, label="baseline (open)"),
          Line2D([], [], ls="", marker="o", ms=4.5, mfc=F.SOFT, mec="white", label="CNO (filled)")]
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(x / W, 1 - y / H), ncol=len(hs), frameon=False, fontsize=6.3,
               handletextpad=0.3, columnspacing=1.0)


def bracket_note(fig, x, y, extra=""):
    F.put(fig, x, y, "Brackets: * P < 0.05, ** < 0.01, *** < 0.001, one number per mouse (generous, uncorrected); star beside a "
          "CNO dot: that mouse's own change, every event; no mark: P ≥ 0.05. Every-event group tests are in the text." + extra, 5.25, size=5.8, color=F.SOFT)


# ============================================================================ drawing
def paired_groups(ax, base, cno, ylabel, per_mouse_p=None, within=None, events=None, log=False, names=(), sym=None):
    """Every mouse's baseline (open) and CNO (filled) value joined by a line, in its group's column pair. Brackets: the
    paired test within the group (3 mice or more); in square brackets above the pair, the event-level test; a star by a CNO
    dot is that mouse's own test (CNO against its baseline)."""
    if log:
        ax.set_yscale("log")
    if sym is not None:
        ax.set_yscale("symlog", linthresh=sym, linscale=0.6)
    rng = np.random.RandomState(5)
    pairs, allv = [], []
    for k, g in enumerate(G3):
        x0, x1 = 3 * k, 3 * k + 1.2
        labs = [l for l in L.LABS if L.MICE[l]["subgroup"] == g and l in base and l in cno
                and np.isfinite(base[l]) and np.isfinite(cno[l])]
        for l in labs:
            col = F.color_of(l)
            j = rng.uniform(-0.12, 0.12)
            ax.plot([x0 + j, x1 + j], [base[l], cno[l]], color=col, lw=0.9, alpha=0.85, zorder=2)
            ax.scatter([x0 + j], [base[l]], s=20, facecolor="white", edgecolor=col, lw=0.9, zorder=4)
            ax.scatter([x1 + j], [cno[l]], s=20, color=col, edgecolor="white", lw=0.4, zorder=4)
            allv += [base[l], cno[l]]
            if per_mouse_p is not None and np.isfinite(per_mouse_p.get(l, np.nan)) and per_mouse_p[l] < 0.05:
                ax.text(x1 + j + 0.22, cno[l], F.stars(per_mouse_p[l]), fontsize=5.6, color=F.INK, va="center", ha="left",
                        zorder=5)
            if l in names:
                F.defer_labels(ax, [(x1 + j, cno[l])], [l])
        if labs:
            ax.plot([x0 - 0.3, x0 + 0.3], [np.median([base[l] for l in labs])] * 2, color=F.INK, lw=1.1, zorder=3)
            ax.plot([x1 - 0.3, x1 + 0.3], [np.median([cno[l] for l in labs])] * 2, color=F.INK, lw=1.1, zorder=3)
        if within is not None and within.get(g, {}).get("n", 0) >= 3:
            pairs.append((x0, x1, within[g]["p"]))
        if False:
            s = F.stars(events[g])
            ax.text((x0 + x1) / 2, 1.0, "[%s]" % (s if s != "n.s." else "n.s."), transform=ax.get_xaxis_transform(),
                    ha="center", va="bottom", fontsize=5.6, color=F.SOFT, clip_on=False)
    F.note_y(ax, allv)
    F.defer_brackets(ax, pairs)
    ax.set_xticks([0, 1.2, 3, 4.2, 6, 7.2])
    ax.set_xticklabels(["base", "CNO"] * 3, fontsize=5.6)
    for k, g in enumerate(G3):
        ax.text(3 * k + 0.6, -0.16, GW[g], transform=ax.get_xaxis_transform(), ha="center", va="top", fontsize=6.4,
                color=F.INK, weight="bold")
    ax.set_xlim(-0.7, 7.9)
    ax.set_ylabel(ylabel)
    ax.tick_params(axis="x", length=0)
    return ax


def forest(ax, rows, xlabel):
    """rows: [(label, rr, lo, hi, p, color)] on a log axis; an arrow where the interval runs off the axis (a mouse with
    none at baseline has no upper end)."""
    lo_ax, hi_ax = 0.05, 40.0
    ax.set_xscale("log")
    for i, (lab, rr, lo, hi, p, col) in enumerate(rows):
        y = len(rows) - 1 - i
        a, b = max(lo, lo_ax * 1.05), min(hi, hi_ax / 1.05)
        ax.plot([a, b], [y, y], color=col, lw=1.2, solid_capstyle="butt", zorder=2)
        if hi > hi_ax:
            ax.annotate("", xy=(hi_ax, y), xytext=(hi_ax / 1.6, y), arrowprops=dict(arrowstyle="->", color=col, lw=1.0))
        if np.isfinite(rr) and lo_ax < rr < hi_ax:
            ax.scatter([rr], [y], s=18, color=col, edgecolor="white", lw=0.4, zorder=4)
        elif np.isinf(rr):
            ax.text(hi_ax * 0.95, y + 0.28, "none at baseline", fontsize=4.8, color=F.SOFT, ha="right", va="bottom")
        s = F.stars(p)
        ax.text(1.02, y, (s if s != "n.s." else "") , transform=ax.get_yaxis_transform(), fontsize=5.6, va="center",
                ha="left", color=F.INK, clip_on=False)
    ax.axvline(1.0, color=F.FAINT, lw=0.7, zorder=0)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows][::-1], fontsize=5.8)
    ax.set_xlim(lo_ax, hi_ax)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    ax.set_xticks([0.1, 0.25, 0.5, 1, 2, 4, 10, 25])
    ax.set_xticklabels(["0.1", "¼", "½", "1", "2", "4", "10", "25"])
    ax.set_xlabel(xlabel)
    ax.tick_params(axis="y", length=0)


def three_change(fig, x, y, w, h, vals, ylabel, names_ied=(), events=None):
    """The menu's three groupings of one number per mouse (here: CNO minus baseline): IED groups | KO groups | % KO, with
    a zero line; the event-level test of each group's change in square brackets under its name."""
    a1, a2, a3, T = F.three_ways(fig, x, y, w, h, vals, ylabel, names_ied=names_ied)
    for a in (a1, a2, a3):
        a.axhline(0, color=F.FAINT, lw=0.6, zorder=0)
    if False:
        for k, g in enumerate(G3):
            if g in events and np.isfinite(events[g]):
                s = F.stars(events[g])
                a1.text(k, 1.0, "[%s]" % s, transform=a1.get_xaxis_transform(), ha="center", va="bottom", fontsize=5.6,
                        color=F.SOFT)
    return a1, a2, a3, T


def ev_p(block, key):
    """P of one term of an event-level model, or nan."""
    try:
        return float(block[key]["p"])
    except (KeyError, TypeError):
        return float("nan")


# ============================================================================ question A: IED rates
def qa():
    S = R["sets"]["halo"]
    K = S["kinds"]["IED"]
    sh = S["share"]["IED"]
    rb, rc, per = K["rate_base"], K["rate_cno"], K["per_mouse"]
    ev = K["events"]
    evg = {g: ev_p(ev.get("by_group", {}), g) for g in G3}
    D = K["diff_tests"]
    Dsh = sh["diff_tests"]
    W_ = K["within"]
    up = [l for l in L.PT if per[l]["n_cno"] / L.CNO_MIN[l] > per[l]["n_base"] / L.BASE_MIN[l] and np.isfinite(per[l]["p"])
          and per[l]["p"] < 0.05]
    res = ("CNO raised the IED rate in three of the four IED+ mice (m28 ×%.1f, m5 ×%.1f, m34 ×%.1f) and "
           "lowered it in m13 (×%.2f); IED-class events appeared in IED− m8 and in control m2 (one or two in two other "
           "controls). As a share of each mouse's events, IEDs rose most where knockout is highest (ρ %+.2f, P %s)."
           % (per["m28"]["rr"], per["m5"]["rr"], per["m34"]["rr"], per["m13"]["rr"], Dsh["KO_dose_all"]["effect"],
              P(Dsh["KO_dose_all"]["p"])))
    ANSWER["A"] = res
    fig, y = jpage("A", res, "JEREMY MENU · CNO SUPPLEMENT · QUESTION A")
    legend_sessions(fig, 0.55, y)
    bracket_note(fig, 0.62, y + 0.2)
    y += 0.62
    # a: every mouse, baseline to CNO
    F.letter(fig, 0.4, y + 0.08, "a", "Every mouse, baseline to CNO: IED-class events per minute rise in m28, m5, m34, m8 and "
             "m2, and fall in m13 (each mouse's own test by its CNO dot)", width=5.3)
    a = F.axes_in(fig, 0.8, y + 0.5, 2.5, 1.55)
    paired_groups(a, rb, rc, "IED-class events per minute", per_mouse_p={l: per[l]["p"] for l in L.LABS}, within=W_,
                  events=evg, names=("m2", "m8", "m13", "m28", "m5", "m34"))
    # c (right of a): rate ratios
    rows = []
    for l in ["m2", "m8", "m13", "m28", "m5", "m34"]:
        p_ = per[l]
        if np.isfinite(p_["p"]):
            rows.append(("%s (%d → %d)" % (l, p_["n_base"], p_["n_cno"]), p_["rr"], p_["lo"], p_["hi"], p_["p"],
                         F.color_of(l)))
    a2 = F.axes_in(fig, 4.15, y + 0.5, 1.55, 1.55)
    forest(a2, rows, "CNO rate over baseline rate")
    a2.set_title("b  CNO rate over baseline rate (95%\ninterval), mice with 5 or more IED events", fontsize=6.4, loc="left",
                 weight="bold", pad=4)
    # c: the change three ways
    yc = y + 2.55
    dv = {l: rc[l] - rb[l] for l in L.LABS}
    F.letter(fig, 0.4, yc + 0.08, "c", "The change in rate (CNO minus baseline) grows with %% knockout over all mice "
             "(P %s); IED+ and high-knockout mice against control P %s"
             % (P(D["KO_dose_all"]["p"]), P(D["IEDpos_vs_CTL"]["p"])), width=5.3)
    three_change(fig, 0.75, yc + 0.62, 4.75, 1.05, dv, "Change in IED-class\nevents per minute", events=evg)
    # d: share of events
    yd = yc + 2.3
    shv = {l: sh["cno"][l] - sh["base"][l] for l in L.LABS}
    F.letter(fig, 0.4, yd + 0.08, "d", "As a share of each mouse's events, IED-class events rise in IED+ mice against "
             "control (P %s) and with %% knockout (ρ %+.2f, P %s); m13's share holds at %.0f%%"
             % (P(Dsh["IEDpos_vs_CTL"]["p"]), Dsh["KO_dose_all"]["effect"], P(Dsh["KO_dose_all"]["p"]), sh["cno"]["m13"]),
             width=5.3)
    three_change(fig, 0.75, yd + 0.62, 4.75, 1.05, shv, "Change in the IED share\nof events (points of %)")
    Kbt = S["kinds"]["BT+IED"]
    evbt = Kbt["events"].get("by_group", {})
    textcol(fig, [
        ("How it was measured", "Root Canal classes, as in the menu: the Halo set (the normal control DS border, 5% grace, "
         "with its halo) and the hand-sorted IED (P-spike) border, the same borders at baseline and after CNO. IED class = "
         "inside the IED border or captured by its halo. Rates divide by each recording's length; the CNO recording is the "
         "one made after the injection, the baseline the menu's own. Each mouse's own test is exact (given its total, the CNO "
         "count is binomial at the two recordings' share of time). Duplicate stamps were removed first (the PTEN rule)."),
        ("What it shows", "IED+: m28 %.2f → %.2f per minute, m5 %.2f → %.2f, m34 %.2f → %.2f (P %s, %s, %s), "
         "m13 %.2f → %.2f (P %s). IED−: m8 0 → %.2f (P %s), m33 none in either. Controls: m2 0 → %.2f "
         "(9 events in a 7.6-minute recording), m60 and m61 one and two events, m26 one in each. Every event (counts, each "
         "mouse its own baseline): IED+ rate ×%.1f (P %s). Over all 13 mice the rate rose in %d and fell in %d (P %s)."
         % (rb["m28"], rc["m28"], rb["m5"], rc["m5"], rb["m34"], rc["m34"], P(per["m28"]["p"]), P(per["m5"]["p"]),
            P(per["m34"]["p"]), rb["m13"], rc["m13"], P(per["m13"]["p"]), rc["m8"], P(per["m8"]["p"]), rc["m2"],
            ev["by_group"]["IED+"]["rr"], P(ev["by_group"]["IED+"]["p"]), W_["all"]["n_up"], W_["all"]["n_down"],
            P(W_["all"]["p"]))),
        ("Reading", "CNO did not quiet the IEDs: in three of four IED+ mice they came more often and made up more of the "
         "events, and two mice that had none at baseline made some. m13 is the exception for the rate, not the share: its "
         "whole event rate fell, and IEDs stayed %.0f%% of its events." % sh["cno"]["m13"]),
        ("Caveats", "Two IED− mice (m1, m3 and m7 have no Locked CNO recording), so the IED− and low-knockout "
         "columns carry no mouse-level test, and high knockout is the same four mice as IED+. The CNO recordings were made "
         "1 to 4 hours after the baseline on the same day (1 to 3 days later for m5, m2, m8 and m13), and their lengths differ "
         "(m2 7.6 minutes, m13 95). DS rates rose in controls too, so per-minute rates partly track the mouse's state; panel d "
         "is the check that does not."),
    ])
    F.save(fig, OUT, "02_qa_ied_rates")


def qa2():
    """The whole ladder: DS, BT and IED class per minute, the Strict set, and BT and IED together."""
    S, St = R["sets"]["halo"], R["sets"]["strict"]
    KD, KB, KI = S["kinds"]["DS"], S["kinds"]["BT"], S["kinds"]["IED"]
    KS = St["kinds"]["IED"]
    KBI = S["kinds"]["BT+IED"]
    shb = S["share"]["BT+IED"]
    evd = {g: ev_p(KD["events"].get("by_group", {}), g) for g in G3}
    evb = {g: ev_p(KB["events"].get("by_group", {}), g) for g in G3}
    res = ("The IED result is not the dentate spikes coming more often: DS rates rose in controls and IED− mice but "
           "fell in all four IED+ mice, while BTs and IED-class events took a larger share of the IED+ mice's events; the "
           "Strict set agrees.")
    ANSWER["A2"] = res
    fig, y = jpage("A2", res, "JEREMY MENU · CNO SUPPLEMENT · QUESTION A, SUPPLEMENT")
    legend_sessions(fig, 0.55, y)
    bracket_note(fig, 0.62, y + 0.2)
    y += 0.62
    F.put(fig, 0.5, y - 0.02, "CONCERN: CNO recordings were made later in the day; a calmer mouse makes more dentate spikes, "
          "so IEDs per minute could rise for that reason alone.", 5.2, size=6.6, color=F.C_POS, weight="bold")
    y += 0.62
    F.letter(fig, 0.4, y + 0.08, "a", "DS per minute rise in controls (paired P %s) and in both IED− mice, but fall in "
             "all four IED+ mice (paired P %s)" % (P(KD["within"]["CTL"]["p"]), P(KD["within"]["IED+"]["p"])), width=2.55)
    a = F.axes_in(fig, 0.8, y + 0.55, 2.05, 1.45)
    paired_groups(a, KD["rate_base"], KD["rate_cno"], "DS per minute", per_mouse_p={l: KD["per_mouse"][l]["p"] for l in L.LABS},
                  within=KD["within"], events=evd, names=("m2", "m8"))
    F.letter(fig, 3.2, y + 0.08, "b", "BTs per minute rise in six of seven controls (P %s) and in m8; in IED+ mice in three "
             "of four" % P(KB["within"]["CTL"]["p"]), width=2.4)
    a = F.axes_in(fig, 3.55, y + 0.55, 2.05, 1.45)
    paired_groups(a, KB["rate_base"], KB["rate_cno"], "BTs per minute", per_mouse_p={l: KB["per_mouse"][l]["p"] for l in L.LABS},
                  within=KB["within"], events=evb, names=("m2", "m8", "m26"))
    yb = y + 2.55
    F.put(fig, 0.5, yb - 0.1, "RESOLVE: as a share of all a mouse's events (which does not move with how often the mouse "
          "rests), BTs and IEDs together rose in every IED+ mouse and in m8 and m2.", 5.2, size=6.6, color=F.INK, weight="bold")
    yb += 0.35
    shv = {l: shb["cno"][l] - shb["base"][l] for l in L.LABS}
    Ds = shb["diff_tests"]
    F.letter(fig, 0.4, yb + 0.08, "c", "BT and IED share of events: up in IED+ mice against control (P %s) and with %% "
             "knockout (ρ %+.2f, P %s)" % (P(Ds["IEDpos_vs_CTL"]["p"]), Ds["KO_dose_all"]["effect"],
                                                 P(Ds["KO_dose_all"]["p"])), width=5.3)
    a = F.axes_in(fig, 0.8, yb + 0.55, 2.3, 1.25)
    paired_groups(a, shb["base"], shb["cno"], "BT + IED class\n(% of events)", per_mouse_p={l: shb["per_mouse"][l]["p"] for l in L.LABS},
                  within=shb["within"], names=("m2", "m8", "m13"))
    a = F.axes_in(fig, 3.7, yb + 0.55, 1.75, 1.25)
    F.ko_scatter(a, shv, ylabel="Change (points of %)")
    a.axhline(0, color=F.FAINT, lw=0.6, zorder=0)
    rp, ra = Ds.get("KO_dose_PTEN", {}), Ds.get("KO_dose_all", {})
    a.set_title("PTEN ρ %+.2f, %s\nall ρ %+.2f, %s" % (rp.get("effect", np.nan), F.pstr(rp.get("p", np.nan)),
                                                             ra.get("effect", np.nan), F.pstr(ra.get("p", np.nan))),
                fontsize=5.8, color=F.SOFT, loc="left", pad=3)
    yc = yb + 2.6
    F.letter(fig, 0.4, yc + 0.08, "d", "The Strict set (10% control DS border, no halo) gives the same IED picture: up in "
             "m28, m5, m34, m8 and m2, down in m13", width=2.55)
    a = F.axes_in(fig, 0.8, yc + 0.62, 2.3, 1.25)
    paired_groups(a, KS["rate_base"], KS["rate_cno"], "IED class per minute\n(Strict set)",
                  per_mouse_p={l: KS["per_mouse"][l]["p"] for l in L.LABS}, within=KS["within"],
                  names=("m2", "m8", "m13", "m5"))
    # e: the IED rate through each CNO recording
    F.letter(fig, 3.2, yc + 0.08, "e", "IEDs come at the raised rate from the first minutes of each CNO recording; the rate "
             "does not climb through it", width=2.4)
    a5 = F.axes_in(fig, 3.6, yc + 0.62, 2.05, 1.25)
    TLc = R["timeline"]["cno"]
    KI = S["kinds"]["IED"]
    for l in ["m2", "m8", "m13", "m28", "m5", "m34"]:
        e_ = np.asarray(TLc[l]["edges"])
        r_ = np.asarray(TLc[l]["IED"])
        mids = (e_[:-1] + e_[1:]) / 2
        a5.plot(mids, r_, color=F.color_of(l), lw=0.9, marker="o", ms=1.8, zorder=3)
        a5.scatter([-9], [KI["rate_base"][l]], s=14, facecolor="white", edgecolor=F.color_of(l), lw=0.8, zorder=4)
        F.defer_labels(a5, [(mids[-1], r_[-1])], [l])
    a5.axvline(-4.5, color=F.GRID, lw=0.8)
    a5.set_xlim(-13, 97)
    a5.set_xticks([-9, 0, 30, 60, 90])
    a5.set_xticklabels(["base", "0", "30", "60", "90"])
    a5.set_xlabel("Minutes into the CNO recording\n(5-minute bins; open: whole baseline)", fontsize=5.8)
    a5.set_ylabel("IED class per minute")
    F.note_y(a5, [v for l in ["m2", "m8", "m13", "m28", "m5", "m34"] for v in TLc[l]["IED"]])
    textcol(fig, [
        ("How it was measured", "The same Root Canal runs as question A. DS = inside the control DS border or captured by its "
         "halo; BT = between the two borders; IED class as before. Share = the class's events over all the recording's "
         "events. The Strict set is the menu's check set: the stricter 10% DS border and no halo."),
        ("What it shows", "DS per minute, controls: %d of 7 up (P %s); IED+: all 4 down (P %s). BTs and IEDs together as a "
         "share: m28 %.0f%% → %.0f%%, m5 %.0f%% → %.0f%%, m34 %.0f%% → %.0f%%, m13 %.0f%% → %.0f%%, m8 "
         "0 → %.1f%%, m2 %.1f%% → %.1f%%. Strict IED class per minute: m28 %.2f → %.2f, m5 %.2f → %.2f, "
         "m34 %.2f → %.2f, m13 %.2f → %.2f."
         % (KD["within"]["CTL"]["n_up"], P(KD["within"]["CTL"]["p"]), P(KD["within"]["IED+"]["p"]), shb["base"]["m28"],
            shb["cno"]["m28"], shb["base"]["m5"], shb["cno"]["m5"], shb["base"]["m34"], shb["cno"]["m34"], shb["base"]["m13"],
            shb["cno"]["m13"], shb["cno"]["m8"], shb["base"]["m2"], shb["cno"]["m2"], KS["rate_base"]["m28"],
            KS["rate_cno"]["m28"], KS["rate_base"]["m5"], KS["rate_cno"]["m5"], KS["rate_base"]["m34"], KS["rate_cno"]["m34"],
            KS["rate_base"]["m13"], KS["rate_cno"]["m13"])),
        ("Reading", "If CNO had only made the mice rest more, every class would rise together and the shares would hold. "
         "Instead the IED+ mice made fewer dentate spikes and more abnormal events, so the balance of their events moved "
         "toward the IED border."),
        ("Caveats", "Behavior was not scored in these recordings; the share is a check on state, not a measure of it. The "
         "classes come from three numbers per event (amplitude, fast power, half-width), so an event whose fast power rises "
         "can move class (question B)."),
    ])
    F.save(fig, OUT, "03_qa_supplement")


# ============================================================================ question B: fast power (Root Canal)
def qb():
    K = FR["kinds"]["DS"]
    mb, mc, d = K["base"], K["cno"], K["diff"]
    ev = K["events"]
    evg = {"CTL": ev_p(ev.get("by_group", {}), "c_CTL"), "IED-": ev_p(ev.get("by_group", {}), "c_IEDn"),
           "IED+": ev_p(ev.get("by_group", {}), "c_IEDp")}
    TB, TC, TD = K["base_tests"], K["cno_tests"], K["diff_tests"]
    res = ("CNO leaves the fast-power ranking where it was: after CNO the IED+ mice's DS still carry the most 240–420 Hz "
           "power (against control P %s) and it still rises with %% knockout (P %s); the change itself follows neither group "
           "nor knockout, and is largest in IED− m8 (%+.1f dB)."
           % (P(TC["IEDpos_vs_CTL"]["p"]), P(TC["KO_dose_all"]["p"]), d["m8"]))
    ANSWER["B"] = res
    fig, y = jpage("B", res, "JEREMY MENU · CNO SUPPLEMENT · QUESTION B")
    legend_sessions(fig, 0.55, y)
    bracket_note(fig, 0.62, y + 0.2)
    y += 0.62
    F.letter(fig, 0.4, y + 0.08, "a", "Every mouse, baseline to CNO: DS fast power rises in m8, m2, m26, m13 and m5, falls in "
             "m60 and m61, and holds in the rest (each mouse's own test, every DS, by its CNO dot)", width=5.3)
    a = F.axes_in(fig, 0.8, y + 0.62, 2.6, 1.45)
    paired_groups(a, mb, mc, "DS fast power (dB)", per_mouse_p={l: K["per_mouse"][l]["p"] for l in K["per_mouse"]},
                  within=K["within"], events=evg, names=("m8", "m2", "m26", "m13", "m5", "m60", "m61"))
    # b: the CNO session alone, as the menu drew the baseline (Story 1 / question 6)
    a2 = F.axes_in(fig, 4.15, y + 0.62, 1.4, 1.45)
    g = {l: F.subgroup(l) for l in mc}
    F.dots(a2, mc, g, G3, ylabel="DS fast power after CNO (dB)", xlabels=["Ctl", "IED−", "IED+"])
    F.defer_brackets(a2, F.group_pairs(mc, g, G3, F.IED_PAIRS))
    a2.set_title("b  After CNO alone: IED+ above\ncontrol (P %s), as at baseline\n(P %s)" % (
        P(TC["IEDpos_vs_CTL"]["p"]), P(TB["IEDpos_vs_CTL"]["p"])), fontsize=6.3, loc="left", weight="bold", pad=4)
    yc = y + 2.6
    F.letter(fig, 0.4, yc + 0.08, "c", "The change in DS fast power (CNO minus baseline) follows neither the IED groups "
             "(IED+ against control P %s) nor %% knockout (all mice P %s)" % (P(TD["IEDpos_vs_CTL"]["p"]),
                                                                            P(TD["KO_dose_all"]["p"])), width=5.3)
    three_change(fig, 0.75, yc + 0.62, 4.75, 1.05, d, "Change in DS\nfast power (dB)", names_ied=("m8", "m2", "m26"),
                 events=evg)
    # d: BTs and IED class of the IED+ mice (question 7's classes), baseline and CNO
    yd = yc + 2.3
    KB, KI = FR["kinds"]["BT"], FR["kinds"]["IED"]
    F.letter(fig, 0.4, yd + 0.08, "d", "The IED+ mice keep the menu's ladder after CNO, DS < BT < IED class; their BTs and "
             "IED-class events gain fast power in all four, most in m28 (paired over mice P %s and %s)"
             % (P(KB["within"]["IED+"]["p"]), P(KI["within"]["IED+"]["p"])), width=5.3)
    a4 = F.axes_in(fig, 0.8, yd + 0.6, 4.6, 1.15)
    xs = {"DS": 0, "BT": 1, "IED": 2}
    cols = {"DS": F.C_DS, "BT": F.C_PDS, "IED": F.C_IED}
    allv = []
    for k, kind in enumerate(("DS", "BT", "IED")):
        KK = FR["kinds"][kind]
        for j, l in enumerate(L.POS):
            if l not in KK["base"]:
                continue
            x0 = 4 * k + j * 0.8
            a4.plot([x0, x0 + 0.45], [KK["base"][l], KK["cno"][l]], color=cols[kind], lw=0.9, zorder=2)
            a4.scatter([x0], [KK["base"][l]], s=16, facecolor="white", edgecolor=cols[kind], lw=0.9, zorder=4)
            a4.scatter([x0 + 0.45], [KK["cno"][l]], s=16, color=cols[kind], edgecolor="white", lw=0.4, zorder=4)
            allv += [KK["base"][l], KK["cno"][l]]
            a4.text(x0 + 0.22, -0.03, l, transform=a4.get_xaxis_transform(), ha="center", va="top", fontsize=5.2,
                    color=F.SOFT)
        a4.text(4 * k + 1.4, -0.2, {"DS": "DS", "BT": "BT", "IED": "IED class"}[kind], transform=a4.get_xaxis_transform(),
                ha="center", va="top", fontsize=6.4, color=cols[kind], weight="bold")
    F.note_y(a4, allv)
    a4.set_xticks([])
    a4.set_xlim(-0.6, 11.4)
    a4.set_ylabel("Fast power (dB)")
    jtext_ev = ev.get("vs_control", {})
    textcol(fig, [
        ("How it was measured", "Root Canal's fast power, the measure of Story 1 and of the menu's questions 6 and 7: each "
         "event's 240–420 Hz power over ±25 ms against the 40 ms centred 150 ms before it (5 kHz read, Welch "
         "spectrum, the event's best contact), in dB. One number per mouse = the median over its DS (5 or more in each "
         "recording). Every event: a mixed model of fast power on CNO and group, each mouse with its own level and "
         "its own CNO change, t tests on mice."),
        ("What it shows", "Baseline: IED+ against control P %s, %% knockout over all mice ρ %+.2f (P %s), the menu's "
         "result. After CNO: P %s and ρ %+.2f (P %s). Change: m8 %+.1f dB, m2 %+.1f, m26 %+.1f, m13 %+.1f, m5 %+.1f, "
         "m60 %+.1f, m61 %+.1f; the rest within ±0.4. Every event: control %+.1f dB (P %s), IED− %+.1f (P %s), IED+ "
         "%+.1f (P %s); IED− against control P %s, IED+ against control P %s."
         % (P(TB["IEDpos_vs_CTL"]["p"]), TB["KO_dose_all"]["effect"], P(TB["KO_dose_all"]["p"]), P(TC["IEDpos_vs_CTL"]["p"]),
            TC["KO_dose_all"]["effect"], P(TC["KO_dose_all"]["p"]), d["m8"], d["m2"], d["m26"], d["m13"], d["m5"], d["m60"],
            d["m61"], ev["by_group"]["c_CTL"]["b"], P(ev["by_group"]["c_CTL"]["p"]), ev["by_group"]["c_IEDn"]["b"],
            P(ev["by_group"]["c_IEDn"]["p"]), ev["by_group"]["c_IEDp"]["b"], P(ev["by_group"]["c_IEDp"]["p"]),
            P(ev_p(jtext_ev, "cno:g_neg")), P(ev_p(jtext_ev, "cno:g_pos")))),
        ("Reading", "Silencing the knockout cells with CNO did not take the IED+ mice's extra fast power away: their dentate "
         "spikes still carry more of it than controls'. Where fast power moved, it moved in single mice of every group, and "
         "most in m8, the IED− mouse that also gained BTs and IED-class events."),
        ("Caveats", "Only two IED− mice, so their column has no mouse-level test, and high knockout is the IED+ group "
         "itself. Fast power is a field measure taken at one contact per event; question B's next pages read it at a "
         "standard synaptic current and in each layer."),
    ])
    F.save(fig, OUT, "04_qb_fast_power")


# ============================================================================ the words of pages 5 and 6, from the numbers
def _dir(v):
    return "rose" if v > 0 else "fell"


def ANSWER_B2(fs, sk):
    TB, TC, TD = fs["base_tests"], fs["cno_tests"], fs["diff_tests"]
    pc = TC.get("IEDpos_vs_CTL", {}).get("p", np.nan)
    pb = TB.get("IEDpos_vs_CTL", {}).get("p", np.nan)
    pd_ = TD.get("IEDpos_vs_CTL", {}).get("p", np.nan)
    pk = TD.get("KO_dose_all", {}).get("p", np.nan)
    s = ("At a standard synaptic current the IED+ mice's DS still produce more fast power than controls' after CNO "
         "(P %s; baseline P %s)" % (P(pc), P(pb))) if pc < 0.05 else (
        "At a standard synaptic current the IED+ mice's lead in fast power is %s after CNO (against control P %s; baseline "
        "P %s)" % ("smaller" if np.nanmedian([fs["diff"][l] for l in L.POS if l in fs["diff"]]) <
                   np.nanmedian([fs["diff"][l] for l in L.CTL if l in fs["diff"]]) else "no longer clear", P(pc), P(pb)))
    s += ("; the change itself follows neither group (P %s) nor %% knockout (P %s)" % (P(pd_), P(pk))
          if (not pd_ < 0.05 and not pk < 0.05) else "; the change differs with group or knockout (IED+ against control "
          "P %s, %% knockout P %s)" % (P(pd_), P(pk)))
    return s + "."


def WHAT_B2(fs, sk, ev):
    TB, TC, TD = fs["base_tests"], fs["cno_tests"], fs["diff_tests"]
    bg = ev.get("by_group", {})
    vc = ev.get("vs_control", {})
    big = sorted(((abs(v), l, v) for l, v in fs["diff"].items()), reverse=True)[:4]
    return ("Fast power for a standard sink, baseline: IED+ against control P %s, %% knockout over all mice P %s (the menu's "
            "question 1b). After CNO: P %s and P %s. Largest changes: %s. Sink at its peak, baseline to CNO: paired over "
            "all mice P %s. Every event: control %+.1f dB (P %s), IED− %+.1f (P %s), IED+ %+.1f (P %s); IED+ against "
            "control P %s."
            % (P(TB.get("IEDpos_vs_CTL", {}).get("p", np.nan)), P(TB.get("KO_dose_all", {}).get("p", np.nan)),
               P(TC.get("IEDpos_vs_CTL", {}).get("p", np.nan)), P(TC.get("KO_dose_all", {}).get("p", np.nan)),
               ", ".join("%s %+.1f dB" % (l, v) for _a, l, v in big), P(sk["within"]["all"]["p"]),
               bg.get("c_CTL", {}).get("b", np.nan), P(bg.get("c_CTL", {}).get("p", np.nan)),
               bg.get("c_IEDn", {}).get("b", np.nan), P(bg.get("c_IEDn", {}).get("p", np.nan)),
               bg.get("c_IEDp", {}).get("b", np.nan), P(bg.get("c_IEDp", {}).get("p", np.nan)),
               P(vc.get("cno:g_pos", {}).get("p", np.nan))))


def READING_B2(fs, sk):
    pc = fs["cno_tests"].get("IEDpos_vs_CTL", {}).get("p", np.nan)
    if pc < 0.05:
        return ("The menu's efficacy result holds through CNO: the same synaptic current still drives more fast power in "
                "IED+ mice. Silencing the knockout granule cells did not bring their output per input down to control.")
    return ("Through CNO the IED+ mice's extra output per input is no longer clear: either CNO narrowed the coupling from "
            "input to output, or the smaller CNO samples blur it; the per-mouse changes on the left say which mice moved.")


def ANSWER_B3(M, keys, Pm, cols, best):
    n = sum(1 for i in range(len(keys)) for j in range(len(cols)) if np.isfinite(Pm[i][j]) and Pm[i][j] < 0.05)
    tot = sum(1 for i in range(len(keys)) for j in range(len(cols)) if np.isfinite(Pm[i][j]))
    k = M["lower MML center"]
    tb, tc = k["base_tests"].get("KO_dose_all", {}), k["cno_tests"].get("KO_dose_all", {})
    return ("Layer by layer the change with CNO is at chance (%d of %d comparisons under 0.05), and the menu's question-4 "
            "result holds after CNO: the fast-power center still rises with knockout, most in the lower MML (ρ %+.2f, "
            "P %s; baseline ρ %+.2f, P %s)." % (n, tot, tc.get("effect", np.nan), P(tc.get("p", np.nan)),
                                                     tb.get("effect", np.nan), P(tb.get("p", np.nan))))


def HEAD_B3a(M, keys, Pm, cols):
    n = sum(1 for i in range(len(keys)) for j in range(len(cols)) if np.isfinite(Pm[i][j]) and Pm[i][j] < 0.05)
    tot = sum(1 for i in range(len(keys)) for j in range(len(cols)) if np.isfinite(Pm[i][j]))
    return "%d of %d comparisons reach P < 0.05" % (n, tot)


def WHAT_B3(M, keys, Pm, cols):
    sig = [(Pm[i][j], keys[i], cols[j][2].replace("\n", " ")) for i in range(len(keys)) for j in range(len(cols))
           if np.isfinite(Pm[i][j]) and Pm[i][j] < 0.05]
    s1 = ("Under 0.05: " + "; ".join("%s, %s (P %s)" % (k, c.lower(), P(p)) for p, k, c in sorted(sig)) + ". ") if sig else ""
    rows = []
    for k in ("lower MML center", "lower OML center", "upper OML center", "lower MML gain"):
        bt, ct = M[k]["base_tests"], M[k]["cno_tests"]
        rows.append("%s against %% knockout, baseline P %s, CNO P %s; IED+ against control, baseline P %s, CNO P %s" % (
            k, P(bt.get("KO_dose_all", {}).get("p", np.nan)), P(ct.get("KO_dose_all", {}).get("p", np.nan)),
            P(bt.get("IEDpos_vs_CTL", {}).get("p", np.nan)), P(ct.get("IEDpos_vs_CTL", {}).get("p", np.nan))))
    return s1 + "Each recording on its own: " + "; ".join(rows) + "."


def READING_B3(M, keys, Pm, cols):
    return ("Where in the molecular layer the DS's fast power sits is a property of each knockout mouse that CNO leaves in "
            "place: the higher-knockout mice's DS keep their power centered higher, in the lower blade most of all, after the "
            "knockout cells are silenced. The gains (how much power) were weaker at baseline and are weaker still after CNO.")


# ============================================================================ question B at a standard sink (question 1)
_SL = None


def SL():
    global _SL
    if _SL is None:
        _SL = json.load(open(os.path.join(L.DATA, "q_sink_layers.json")))
    return _SL


def qb2():
    M = SL()["measures"]
    sk, fs = M["sink"], M["fast_std"]
    ev = SL().get("fast_std_events", {})
    evg = {"CTL": ev_p(ev.get("by_group", {}), "c_CTL"), "IED-": ev_p(ev.get("by_group", {}), "c_IEDn"),
           "IED+": ev_p(ev.get("by_group", {}), "c_IEDp")}
    TB, TC, TD = fs["base_tests"], fs["cno_tests"], fs["diff_tests"]
    SD = sk["diff_tests"]
    res = ANSWER_B2(fs, sk)
    ANSWER["B2"] = res
    fig, y = jpage("B2", res, "JEREMY MENU · CNO SUPPLEMENT · QUESTION B AT A STANDARD SYNAPTIC CURRENT")
    legend_sessions(fig, 0.55, y)
    bracket_note(fig, 0.62, y + 0.2)
    y += 0.95
    F.letter(fig, 0.4, y + 0.08, "a", "The input: each mouse's DS sink at its peak, baseline to CNO, on the baseline "
             "controls' scale (paired, all mice P %s)" % P(sk["within"]["all"]["p"]), width=2.55)
    a = F.axes_in(fig, 0.8, y + 0.62, 2.05, 1.45)
    paired_groups(a, sk["base"], sk["cno"], "DS sink at its peak\n(baseline control average = 1)", within=sk["within"],
                  names=tuple(l for l in L.LABS if abs(sk["diff"].get(l, 0)) > 0.35))
    F.letter(fig, 3.2, y + 0.08, "b", "The output: fast power for a standard sink, baseline to CNO (paired, PTEN P %s, "
             "controls P %s)" % (P(fs["within"]["PTEN"]["p"]), P(fs["within"]["CTL"]["p"])), width=2.45)
    a = F.axes_in(fig, 3.6, y + 0.62, 2.05, 1.45)
    paired_groups(a, fs["base"], fs["cno"], "Fast power for a\nstandard sink (dB)", within=fs["within"], events=evg,
                  names=tuple(l for l in L.LABS if abs(fs["diff"].get(l, 0)) > 2.0))
    yc = y + 2.6
    F.letter(fig, 0.4, yc + 0.08, "c", "The change in fast power for a standard sink: IED+ against control P %s; against %% "
             "knockout, all mice P %s, PTEN P %s" % (P(TD.get("IEDpos_vs_CTL", {}).get("p", np.nan)),
                                                    P(TD.get("KO_dose_all", {}).get("p", np.nan)),
                                                    P(TD.get("KO_dose_PTEN", {}).get("p", np.nan))), width=5.3)
    three_change(fig, 0.75, yc + 0.62, 4.75, 1.05, fs["diff"], "Change in fast power\nfor a standard sink (dB)",
                 names_ied=tuple(l for l in L.LABS if abs(fs["diff"].get(l, 0)) > 2.0), events=evg)
    yd = yc + 2.3
    F.letter(fig, 0.4, yd + 0.08, "d", "Output against input in each group, baseline (thin, open) and CNO (thick, filled): "
             "the IED+ curve stays on top", width=5.3)
    cv = SL()["curves"]
    mids = np.asarray(cv["mids"])
    for k, g in enumerate(G3):
        a = F.axes_in(fig, 0.8 + k * 1.62, yd + 0.55, 1.3, 1.15)
        for sess, lw, mk, fc in (("base", 0.8, "o", "white"), ("cno", 1.5, "o", None)):
            c = cv["curves"]["%s|%s" % (sess, g)]
            m_, se = np.asarray(c["mean"], float), np.asarray(c["se"], float)
            col = F.GROUP_COLOR[g] if g != "CTL" else "#6b6b6b"
            if sess == "cno":
                a.fill_between(mids, m_ - se, m_ + se, color=F.GROUP_COLOR[g], alpha=0.18, lw=0)
            a.plot(mids, m_, color=col, lw=lw, zorder=3)
            a.scatter(mids, m_, s=9, facecolor=fc or col, edgecolor=col, lw=0.7, zorder=4)
        a.axvline(0, color=F.FAINT, lw=0.6, ls=":")
        a.set_xticks([-2, -1, 0, 1, 2])
        a.set_xticklabels(["¼", "½", "1", "2", "4"], fontsize=5.6)
        labs_g = {"CTL": L.CTL, "IED-": L.NEG, "IED+": L.POS}[g]
        nb_, nc_ = (sum(1 for l in labs_g if l in fs[s_]) for s_ in ("base", "cno"))
        a.set_title(GW[g] + (" (%d mice)" % nb_ if nb_ == nc_ else " (%d mice; %d after CNO)" % (nb_, nc_)), fontsize=6.2,
                    loc="left")
        a.set_xlabel("DS sink (control = 1)", fontsize=5.8)
        if k == 0:
            a.set_ylabel("Fast power at\nthe DS (dB)")
        a.set_ylim(4, 26)
    textcol(fig, [
        ("How it was measured", "The menu's question 1, both recordings the same way. Input: each DS's sink at its peak (the "
         "deepest dentate sink, ±3 ms, from the X-ray read), median per mouse, every mouse and both recordings divided "
         "by one number, the baseline controls' average. Output: each DS's Root Canal fast power fitted against log2 of its "
         "sink within each mouse and recording (Theil–Sen) and read at the control-average sink: the fast power a "
         "standard synaptic current produces. Every event: a mixed model of fast power on the sink, CNO and group, each "
         "mouse with its own level and its own CNO change."),
        ("What it shows", WHAT_B2(fs, sk, ev)),
        ("Reading", READING_B2(fs, sk)),
        ("Caveats", "The CNO cards use the room's default depth band, as most baseline cards did. m61's CNO average DS has "
         "no lower-blade sink the landmark rule can find (not at the default band, nor at the band drawn on its baseline "
         "card), so m61 is out of this page and the next. The sink scale assumes the same probe gain in both recordings; "
         "the output measure compares events within each recording first. Two IED− mice: no mouse-level test for that "
         "column."),
    ])
    F.save(fig, OUT, "05_qb_standard_sink")


# ============================================================================ question B in each blade and layer (question 4)
def qb3():
    S_ = SL()
    M = S_["measures"]
    keys = ["%s %s %s" % (b, ly, w) for b in ("upper", "lower") for ly in ("MML", "OML") for w in ("center", "gain")]
    cols = [("within", "all", "Baseline →\nCNO, all\n(paired)"), ("within", "CTL", "Controls\n(paired)"),
            ("within", "PTEN", "PTEN 6\n(paired)"), ("within", "IED+", "IED+ 4\n(paired)"),
            ("diff_tests", "IEDpos_vs_CTL", "Change:\nIED+ against\ncontrol"),
            ("diff_tests", "KO_dose_all", "Change:\nagainst\n% KO, all"),
            ("diff_tests", "KO_dose_PTEN", "Change:\nagainst\n% KO, PTEN")]
    Pm, Em = [], []
    for k in keys:
        rp, re_ = [], []
        for part, cid, _w in cols:
            t = (M[k].get(part) or {}).get(cid, {})
            p = t.get("p", np.nan)
            e = t.get("mean_diff", t.get("effect", np.nan)) if part == "within" else t.get("effect", np.nan)
            rp.append(p if np.isfinite(p) else np.nan)
            re_.append(e if np.isfinite(e) else 0.0)
        Pm.append(rp)
        Em.append(re_)
    best = min(((Pm[i][j], i, j) for i in range(len(keys)) for j in range(len(cols)) if np.isfinite(Pm[i][j])),
               default=(np.nan, 0, 0))
    res = ANSWER_B3(M, keys, Pm, cols, best)
    ANSWER["B3"] = res
    fig, y = jpage("B3", res, "JEREMY MENU · CNO SUPPLEMENT · QUESTION B IN EACH BLADE AND LAYER")
    legend_sessions(fig, 0.55, y)
    bracket_note(fig, 0.62, y + 0.2)
    y += 0.7
    F.letter(fig, 0.4, y + 0.08, "a", "Every layer measure, every comparison: %s" % HEAD_B3a(M, keys, Pm, cols), width=5.3)
    rl = []
    for k in keys:
        b_, ly, w_ = k.split()
        rl.append("%s %s, fast-power %s" % (b_.capitalize(), ly, "center (Hz)" if w_ == "center" else "gain (dB)"))
    p_grid(fig, 0.4, y + 0.78, 5.35, rl, [c[2] for c in cols], Pm, Em, "", cell_h=0.2, label_w=1.75)
    yb = y + 0.78 + 0.2 * len(keys) + 0.45
    F.put(fig, 0.5, yb - 0.25, "Cells: the generous P of each comparison (red: higher after CNO or rising with knockout; blue: "
          "lower; darker: smaller P; bold: P < 0.05). m61 is out of this page: its CNO recording has no landmarks.", 5.3,
          size=5.9, color=F.SOFT)
    yb += 0.15
    # the layer of the menu's question-4 result (the fast-power center rising with knockout, most in the lower MML)
    kb = "lower MML center"
    blade, layer, which = kb.split()
    F.letter(fig, 0.4, yb + 0.08, "b", "The %s %s, where the menu found the fast-power center rising with knockout: the power "
             "each DS adds over the moment before it, baseline (thin) and CNO (thick), mean of each group's mice"
             % (blade, layer), width=5.3)
    fr = np.asarray(S_["freqs"], float)
    m = (fr >= 100) & (fr <= 500)
    spec = S_["spectra"]["%s %s" % (blade, layer)]
    for k, g in enumerate(G3):
        a = F.axes_in(fig, 0.8 + k * 1.62, yb + 0.5, 1.3, 1.15)
        labs = {"CTL": L.CTL, "IED-": L.NEG, "IED+": L.POS}[g]
        for sess, lw in (("base", 0.8), ("cno", 1.6)):
            rows = [np.asarray(spec[sess][l], float)[m] for l in labs if l in spec[sess]]
            if not rows:
                continue
            mu = np.mean(rows, axis=0)
            col = F.GROUP_COLOR[g] if g != "CTL" else "#6b6b6b"
            a.plot(fr[m], mu, color=col, lw=lw)
            if sess == "cno" and len(rows) >= 2:
                se = np.std(rows, axis=0, ddof=1) / np.sqrt(len(rows))
                a.fill_between(fr[m], mu - se, mu + se, color=F.GROUP_COLOR[g], alpha=0.18, lw=0)
        a.set_title(GW[g], fontsize=6.2, loc="left")
        a.set_xlabel("Frequency (Hz)", fontsize=5.8)
        if k == 0:
            a.set_ylabel("DS power over the\nmoment before (dB)")
        a.set_xticks([100, 300, 500])
    yc = yb + 2.35
    F.letter(fig, 0.4, yc + 0.08, "c", "Each mouse, baseline to CNO: the %s %s's fast-power %s" % (
        blade, layer, "center" if which == "center" else "gain"), width=2.55)
    a = F.axes_in(fig, 0.8, yc + 0.6, 2.05, 1.35)
    Mk = M[kb]
    paired_groups(a, Mk["base"], Mk["cno"], "Fast-power %s\n(%s)" % ("center" if which == "center" else "gain",
                                                                     "Hz" if which == "center" else "dB"),
                  within=Mk["within"], names=tuple(l for l in L.LABS if l in Mk["diff"] and abs(Mk["diff"][l]) >
                                                   np.nanpercentile(np.abs(list(Mk["diff"].values())), 75)))
    tb, tc = Mk["base_tests"].get("KO_dose_all", {}), Mk["cno_tests"].get("KO_dose_all", {})
    F.letter(fig, 3.2, yc + 0.08, "d", "Against %% knockout the center rises in both recordings: baseline ρ %+.2f (P %s), "
             "CNO ρ %+.2f (P %s)" % (tb.get("effect", np.nan), P(tb.get("p", np.nan)), tc.get("effect", np.nan),
                                          P(tc.get("p", np.nan))), width=2.45)
    a = F.axes_in(fig, 3.6, yc + 0.6, 2.05, 1.35)
    for sess, vals, hollow in (("base", Mk["base"], True), ("cno", Mk["cno"], False)):
        xs = [L.KO[l] for l in L.LABS if l in vals]
        ys = [vals[l] for l in L.LABS if l in vals]
        for l in [l for l in L.LABS if l in vals]:
            F.mouse_dot(a, L.KO[l] + (-0.5 if hollow else 0.5), vals[l], l, hollow=hollow)
        F.fit_line(a, xs, ys, color=F.SOFT if hollow else F.C_POS)
        F.note_y(a, ys)
    a.set_xlabel("PTEN knockout (% of granule cells)")
    a.set_ylabel("Fast-power center (Hz)")
    a.set_xlim(-2, 31)
    textcol(fig, [
        ("How it was measured", "The menu's question 4, both recordings the same way: the 2 kHz reads, the CSD averaged over "
         "each blade's MML and OML contacts, and for each DS the power over ±25 ms against −100 to −50 ms "
         "(Hann window, 2,048-point FFT), averaged over the mouse's DS. Fast-power center = where the added power sits "
         "between 100 and 500 Hz; gain = its mean from 250 to 500 Hz. Layers are the menu's tight layers (MML on DS2's sink, "
         "OML on DS1's, ±40 µm), found again in each CNO recording from its own DS types, because the probe can "
         "move between recordings."),
        ("What it shows", WHAT_B3(M, keys, Pm, cols)),
        ("Reading", READING_B3(M, keys, Pm, cols)),
        ("Caveats", "One number per mouse only on this page (the reads keep each mouse's mean spectrum, not each event's). "
         "Two IED− mice. The CNO recordings' layers rest on the room's default depth band and on each recording's own "
         "DS1/DS2 split."),
    ])
    F.save(fig, OUT, "06_qb_layers")


def p_grid(fig, x, y, w, row_labels, col_labels, Pm, Em, title, cell_h=0.16, label_w=1.75):
    """The menu's P grid: rows = results, columns = comparisons; color = direction (red up, blue down), darker = smaller
    P; bold = P < 0.05; a dash where there are too few mice."""
    import matplotlib
    nr, nc = len(row_labels), len(col_labels)
    cw = (w - label_w) / nc
    a = F.axes_in(fig, x + label_w, y, cw * nc, cell_h * nr)
    a.set_xlim(0, nc)
    a.set_ylim(nr, 0)
    a.axis("off")
    cmap = matplotlib.colormaps["RdBu_r"]
    for i in range(nr):
        for j in range(nc):
            p, e = Pm[i][j], Em[i][j]
            if not np.isfinite(p):
                a.add_patch(patches.Rectangle((j, i), 1, 1, facecolor="#f4f5f7", edgecolor="white", lw=0.8))
                a.text(j + 0.5, i + 0.5, "—", ha="center", va="center", fontsize=5.6, color=F.FAINT)
                continue
            strength = min(-np.log10(max(p, 1e-6)), 4.0) / 4.0
            val = 0.5 + 0.5 * strength * (1 if e > 0 else -1)
            a.add_patch(patches.Rectangle((j, i), 1, 1, facecolor=cmap(val), edgecolor="white", lw=0.8))
            a.text(j + 0.5, i + 0.5, F.pnum(p), ha="center", va="center", fontsize=5.3,
                   color="white" if strength > 0.55 else F.INK, weight="bold" if p < 0.05 else "normal")
    W, H = fig.get_size_inches()
    for i, lab_ in enumerate(row_labels):
        fig.text((x + label_w - 0.06) / W, 1 - (y + (i + 0.5) * cell_h) / H, lab_, fontsize=5.7, ha="right", va="center",
                 color=F.INK)
    for j, lab_ in enumerate(col_labels):
        fig.text((x + label_w + (j + 0.5) * cw) / W, 1 - (y - 0.05) / H, lab_, fontsize=5.4, ha="center", va="bottom",
                 color=F.INK, weight="bold")
    return a


# ============================================================================ every mouse
def table_page(fig, x, y, cols, rows, size=6.0, line=0.165, shade=None):
    """A plain table: cols = [(header, width in, align)], rows = lists of strings (a row of one string is a section)."""
    W, H = fig.get_size_inches()
    xx = x
    for head, w, al in cols:
        F.put(fig, xx if al == "left" else xx + w - 0.05, y, head, w, size=size, weight="bold", color=F.SOFT,
              ha="left" if al == "left" else "right")
        xx += w
    y += 0.32
    for r in rows:
        if len(r) == 1:
            y += 0.06
            F.put(fig, x, y, r[0], 6.5, size=size + 0.4, weight="bold", color=F.C_POS)
            y += line + 0.02
            continue
        if shade and shade(r):
            fig.add_artist(patches.Rectangle((x / W - 0.004, 1 - (y + line - 0.035) / H), (sum(c[1] for c in cols)) / W,
                                             line / H, transform=fig.transFigure, facecolor="#f6f0f4", edgecolor="none",
                                             zorder=0))
        xx = x
        for (head, w, al), v in zip(cols, r):
            fig.text((xx if al == "left" else xx + w - 0.05) / W, 1 - y / H, v, fontsize=size, ha=al, va="top",
                     color=F.INK)
            xx += w
        y += line
    return y


def every():
    S, St = R["sets"]["halo"], R["sets"]["strict"]
    K = FR["kinds"]["DS"]
    ded = json.load(open(os.path.join(L.DATA, "dedupe_report.json")))
    ndup = {}
    for r_ in ded:
        ndup[r_["lab"]] = ndup.get(r_["lab"], 0) + len(r_["times"]) - 1
    fig = F.plt.figure(figsize=(8.5, 11))
    F.put(fig, 0.5, 0.42, "JEREMY MENU · CNO SUPPLEMENT · EVERY MOUSE", 7.5, size=7, color=F.C_POS, weight="bold")
    h = F.put(fig, 0.5, 0.62, "Every mouse, both recordings: events, rates and DS fast power (Halo set; Strict set IED rate "
              "beside it)", 7.5, size=12, weight="bold")
    y = 0.62 + h + 0.15
    cols = [("Mouse", 0.48, "left"), ("KO %", 0.42, "right"), ("Min", 0.38, "right"), ("DS", 0.42, "right"),
            ("BT", 0.36, "right"), ("IED", 0.36, "right"), ("IED/min", 0.52, "right"), ("Share %", 0.55, "right"),
            ("Fast dB", 0.55, "right"), ("Strict IED/min", 0.82, "right"), ("Dupes", 0.48, "right"),
            ("Recording", 1.6, "left")]
    rows = []
    for g, labs in (("Control", L.CTL), ("PTEN IED− (low knockout)", L.NEG), ("PTEN IED+ (high knockout)", L.POS)):
        rows.append([g])
        for l in labs:
            for sess in ("base", "cno"):
                c = (S["counts_base"] if sess == "base" else S["counts_cno"])[l]
                mins = (L.BASE_MIN if sess == "base" else L.CNO_MIN)[l]
                sh = 100.0 * c["IED"] / c["n"]
                fp = K["base" if sess == "base" else "cno"].get(l, np.nan)
                si = St["kinds"]["IED"]["rate_base" if sess == "base" else "rate_cno"][l]
                key = L.MICE[l]["base_key" if sess == "base" else "cno_key"]
                rows.append([("%s base" % l) if sess == "base" else "     CNO", "%.1f" % L.KO[l] if sess == "base" else "",
                             "%.0f" % mins, str(c["DS"]), str(c["BT"]), str(c["IED"]), "%.2f" % (c["IED"] / mins),
                             "%.1f" % sh, "%.1f" % fp if np.isfinite(fp) else "—", "%.2f" % si,
                             "" if sess == "base" else str(ndup.get(l, 0)), key[:4].replace("_", " ") + " " + key[5:9].lstrip("0")
                             .replace("s", "s") + "  " + key[10:20]])
    rows.append(["Pooled in Root Canal, in no test"])
    cc = S["counts_cno"]
    for l, why in (("m59s11", "m59's second CNO recording, two days after its baseline"),
                   ("m6", "excluded by the lab at baseline")):
        c = cc[l]
        mins = L.CNO_MIN[l]
        rows.append(["%s CNO" % l, "", "%.0f" % mins, str(c["DS"]), str(c["BT"]), str(c["IED"]), "%.2f" % (c["IED"] / mins),
                     "%.1f" % (100.0 * c["IED"] / c["n"]), "", "", str(ndup.get(l, 0)), why])
    y = table_page(fig, 0.45, y, cols, rows, size=5.9, line=0.158, shade=lambda r: r[0].strip() == "CNO")
    y += 0.12
    y += F.put(fig, 0.5, y, "No Locked CNO recording (checked in Jarvis and in the lab's shared database, 2026-11-29): "
               + "; ".join(L.CM["missing"][k] for k in ("m1", "m3", "m7")) + ".", 7.5, size=6.3, color=F.SOFT) + 0.08
    y += F.put(fig, 0.5, y, "Columns: Min = the recording's length in minutes; DS, BT, IED = the Root Canal Halo set's classes "
               "(the control DS border and the hand-sorted IED border, the same at baseline and after CNO); Share = IED class "
               "over all the recording's events; Fast dB = median Root Canal fast power (240–420 Hz) of its DS; Strict = "
               "the check set (10% control DS border, no halo); Dupes = stamps marked Garbage by the duplicate rule before Root "
               "Canal (two stamps of one event under 10 ms apart). Baseline rows are the Jeremy menu's own numbers.", 7.5,
               size=6.3, color=F.SOFT)
    fig.text(1 - 0.5 / 8.5, 1 - 10.72 / 11, "%s" % PAGE_OF["every"], fontsize=6.5, color=F.FAINT, ha="right", va="bottom")
    fig.text(0.5 / 8.5, 1 - 10.72 / 11, "Jeremy menu, CNO supplement · exploratory, P values uncorrected · %s" % DATE,
             fontsize=6.5, color=F.FAINT, ha="left", va="bottom")
    F.save(fig, OUT, "07_every_mouse")


# ============================================================================ how it was made
def words_of(c):
    """A run's class counts in the figures' words."""
    g = lambda *ks: sum(int(c.get(k, 0)) for k in ks)
    return "DS {:,}, BT {:,}, IED class {:,}, outside both {:,}".format(g("ds", "halo_ds"), g("both", "halo_amb"),
                                                                      g("pspike", "halo_pspike"), g("neither"))


def how():
    C2 = L.C2
    C3 = json.load(open(os.path.join(L.DATA, "c3_ids.json")))
    hc = json.load(open(os.path.join(L.DATA, "rc_cno_halo_run.json")))["counts"]
    sc = json.load(open(os.path.join(L.DATA, "rc_cno_strict_run.json")))["counts"]
    ded = json.load(open(os.path.join(L.DATA, "dedupe_report.json")))
    nd = {}
    for r_ in ded:
        nd[r_["lab"]] = nd.get(r_["lab"], 0) + len(r_["times"]) - 1
    fig = F.plt.figure(figsize=(8.5, 11))
    F.put(fig, 0.5, 0.42, "JEREMY MENU · CNO SUPPLEMENT · HOW IT WAS MADE", 7.5, size=7, color=F.C_POS, weight="bold")
    h = F.put(fig, 0.5, 0.62, "How the CNO recordings were put through the menu's pipeline, and what is now in Jarvis", 7.5,
              size=12, weight="bold")
    y = 0.62 + h + 0.2
    gap = {l: "%s, %s" % (L.MICE[l]["base_key"][10:20], L.MICE[l]["cno_key"][10:20]) for l in L.LABS}
    blocks = [
        ("1. Which recordings", "Every mouse of the Jeremy menu with a Locked CNO recording, checked in Jarvis and in the lab's "
         "shared database on 2026-11-29: 7 controls (m2, m21, m22, m26, m59, m60, m61), IED− m8 and m33, IED+ m13, m28, "
         "m5 and m34. Each is compared with the menu's own baseline recording of the same mouse. m59 has two CNO recordings: "
         "s10 was made the same day as the menu's baseline (m59 s4, 2025-07-07), so s10 is the one in every test; s11 (two "
         "days later) and m6 (excluded by the lab) are in the Root Canal pool and in no test. Not Locked: "
         + "; ".join(L.CM["missing"][k] for k in ("m1", "m3", "m7")) + ". Without m7, high knockout and IED+ are the same "
         "four mice, and low knockout and IED− the same two."),
        ("2. Duplicate stamps", "The PTEN rule of 2026-11-19, as the baseline sets had it: Spike stamps under 10 ms apart are "
         "one event; the stamp with the deepest CSD sink (±2 ms, from the Root Canal read) stays a Spike and the other "
         "becomes Garbage, nothing moved or deleted. %d stamps in %d of the 15 CNO Lock sets (m8 %d, m5 %d, m13 %d, m6 %d, "
         "m2 %d, m61 %d, the rest 1 or 2), filed as a new version of each Lock set tagged “dedupe”."
         % (sum(nd.values()), len(nd), nd.get("m8", 0), nd.get("m5", 0), nd.get("m13", 0), nd.get("m6", 0), nd.get("m2", 0),
            nd.get("m61", 0))),
        ("3. Root Canal (filed in Jarvis)", "Pool %s, “CTL & PTEN CNO (Optimized parameters)”: the 15 CNO sets, %s "
         "events, measured with the PTEN pools' Optimized parameters (amplitude after 10–150 Hz, fast power 240–420 "
         "Hz, half-width). Halo set %s v%s: the normal control DS border (178daabb125c v4, drawn around the baseline control "
         "pool, 5%% grace) and the hand-sorted IED border (4e5ce690d4b1 v2) with the halo at reach 2, margin 1.5: %s. Strict "
         "set %s v%s: the 10%% control DS border (4a29af93e601 v4) and the same IED border, no halo: %s. Both sit in Root "
         "Canal's folder “CNO”. No recording was read again: each deduped set is a subset of the read the lab PC "
         "made in October and November, which Jarvis accepts as read; the subsets were filed under their own names and put "
         "on the VACC shelf, so any computer opens them."
         % (C2["pool"], "{:,}".format(sum(hc.values())), C2["halo"], C2["halo_run_v"], words_of(hc), C2["strict"],
            C2["strict_run_v"], words_of(sc))),
        ("4. X-ray and the Extraction Room (on the VACC, not filed)", "The Halo set's DS of every CNO recording read by X-ray "
         "Many (folder %s) and extracted into a private room in a copy of Jarvis on the VACC (room %s, “Dentate Spike "
         "CNO”, v%s), each card at the room's default depth band (the edges of the two bottom sinks), as most baseline "
         "cards were. m61's default band cut off its lower blade, so its CNO card was given the band drawn by hand on its "
         "baseline card (contacts 23 to 54); its average DS still has no landmarks, so m61 is out of the sink and layer "
         "pages. Then the menu's freeze: the deep round, the battery's data set, landmarks, the DS1/DS2 winner and the "
         "tight layers, exactly as for baseline (the fallback DS1-to-DS2 distance is the baseline's own, 53 and 57 µm). "
         "Nothing of this step is in the shared Jarvis."
         % (C3.get("folder"), C3.get("room", "?"), C3.get("room_v", "?"))),
        ("5. The menu's reads", "Every CNO Root Canal event read again at the menu's settings (Jarvis's X-ray reader, 2 kHz, "
         "±100 ms, 20 µm per contact) for the frequency and layer measures; the baseline numbers are the menu's own "
         "frozen files (jeremy_battery and jeremy_freq, tight-layer edition)."),
        ("6. Statistics", "Exploratory, as in the menu: one number per mouse and the smallest P of the standard tests, no "
         "correction; two groups need three mice each, so the two IED− mice carry no mouse-level group test. Within a "
         "group, baseline against CNO is paired (paired t, Wilcoxon). Each mouse's own change is tested on its events (exact "
         "rate test for counts, Mann–Whitney for fast power). Every event together: counts as a Poisson model with each "
         "mouse its own baseline (overdispersion estimated); continuous measures as a mixed model with each mouse's own level "
         "and own CNO change; t tests on mice."),
        ("7. Where things are", "Lab Figures/PTEN_CNO_Menu_112926: this PDF, the pages, tables/ (every number), code/ (the "
         "VACC scripts in code/vacc). VACC: /gpfs2/scratch/sakhava1/pten_cno (the Jarvis copy, staged recordings, room, "
         "battery, menu numbers)."),
    ]
    for head, body in blocks:
        y += F.put(fig, 0.5, y, head, 7.5, size=8.0, weight="bold") + 0.04
        y += F.put(fig, 0.5, y, body, 7.5, size=7.0, color=F.INK) + 0.16
    fig.text(1 - 0.5 / 8.5, 1 - 10.72 / 11, "%s" % PAGE_OF["how"], fontsize=6.5, color=F.FAINT, ha="right", va="bottom")
    fig.text(0.5 / 8.5, 1 - 10.72 / 11, "Jeremy menu, CNO supplement · exploratory, P values uncorrected · %s" % DATE,
             fontsize=6.5, color=F.FAINT, ha="left", va="bottom")
    F.save(fig, OUT, "08_how_it_was_made")


# ============================================================================ cover
def cover():
    fig = F.plt.figure(figsize=(8.5, 11))
    W, H = fig.get_size_inches()
    F.put(fig, 0.6, 0.6, "BARRY LAB · JEREMY MENU · CNO SUPPLEMENT · %s" % DATE, 7.3, size=7, color=F.C_POS,
          weight="bold")
    h = F.put(fig, 0.6, 0.85, "IED rates and fast power after CNO, in the Jeremy menu's mice", 7.3, size=17, weight="bold")
    y = 0.85 + h + 0.1
    y += F.put(fig, 0.6, y, "Thirteen of the menu's sixteen mice have a Locked CNO recording: 7 controls, 2 PTEN IED− (low "
               "knockout) and 4 PTEN IED+ (high knockout). Each CNO recording went through the menu's pipeline with the "
               "baseline's own borders (the normal control DS border and the hand-sorted IED border) and is compared with the "
               "same mouse's baseline recording from the menu. Exploratory: one number per mouse, generous tests, no "
               "correction, with every event tested together beside it. Every page starts with the question word for word and "
               "a one-sentence answer.", 7.3, size=8.2, color=F.SOFT) + 0.3
    cols = [(0.6, 0.35, "#"), (1.0, 2.55, "Asked"), (3.7, 4.0, "Results show"), (7.8, 0.4, "Page")]
    for x, w, t in cols:
        F.put(fig, x, y, t, w, size=6.8, weight="bold", color=F.SOFT)
    y += 0.25
    rows = [("A", "“%s”" % QUESTIONS["A"], ANSWER.get("A", ""), "2"),
            ("A+", "Supplement: was it only the mice resting more (DS, BTs, shares, Strict set, time course)?",
             ANSWER.get("A2", ""), "3"),
            ("B", "“%s”" % QUESTIONS["B"], ANSWER.get("B", ""), "4"),
            ("B+", "The same fast power at a standard synaptic current (the menu's question 1)", ANSWER.get("B2", ""), "5"),
            ("B+", "The same fast power in each blade and layer (the menu's question 4)", ANSWER.get("B3", ""), "6"),
            ("", "Every mouse, both recordings", "Counts, rates and fast power of every mouse in a table.", "7"),
            ("", "How it was made", "Which recordings, the duplicate rule, what is now in Jarvis, the statistics.", "8")]
    for row in rows:
        hs = []
        for (x, w, _t), val in zip(cols, row):
            hs.append(F.put(fig, x, y, val, w, size=6.7, color=F.INK, style="italic" if x == 1.0 else "normal",
                            weight="bold" if x == 0.6 else "normal"))
        y += max(hs) + 0.12
        fig.add_artist(Line2D([0.6 / W, 8.2 / W], [1 - (y - 0.06) / H] * 2, color=F.GRID, lw=0.6))
    y += 0.2
    F.put(fig, 0.6, y, "Words and marks used on every page", 7.3, size=7.6, weight="bold", color=F.INK)
    y += 0.32
    legend_sessions(fig, 0.65, y)
    y += 0.3
    glossary = [
        ("Baseline, CNO", "Baseline is the menu's own recording of each mouse; CNO is the recording made after CNO, mostly "
                          "1 to 4 hours later the same day (1 to 3 days later for m5, m2, m8 and m13)."),
        ("DS, BT, IED class", "The Root Canal Halo set's classes: dentate spikes, borderline transients between the DS and IED "
                              "borders (BT) and the IED class, with the same borders in both recordings."),
        ("Fast power", "Root Canal's measure: each event's 240 to 420 Hz power over the moment before it, in dB, at its best "
                       "contact. Pages 5 and 6 read it as the menu's questions 1 and 4 did."),
        ("Hi / Lo KO", "High knockout (15% or more) is m13, m28, m5 and m34, the IED+ mice; low knockout (under 10%) is m8 and "
                       "m33, the IED− mice. % knockout: controls at 0."),
        ("P values", "Generous and uncorrected: the smallest P of the standard tests on one number per mouse. Brackets: * < "
                     "0.05, ** < 0.01, *** < 0.001. In square brackets: every event together, each mouse its own baseline."),
    ]
    for term, text in glossary:
        h1 = F.put(fig, 0.6, y, term, 1.4, size=6.6, weight="bold", color=F.INK)
        h2 = F.put(fig, 2.1, y, text, 5.8, size=6.6, color=F.SOFT)
        y += max(h1, h2) + 0.1
    fig.text(0.6 / W, 1 - 10.72 / H, "Jeremy menu, CNO supplement · exploratory, P values uncorrected · %s" % DATE,
             fontsize=6.5, color=F.FAINT)
    fig.text(1 - 0.5 / W, 1 - 10.72 / H, "1", fontsize=6.5, color=F.FAINT, ha="right")
    F.save(fig, OUT, "01_menu")


if __name__ == "__main__":
    for w in sys.argv[1:]:
        globals()[w]()
