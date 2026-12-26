"""CNO 6 (12-17). The CNO menu: the final report's analysis, baseline against CNO, for the 13 mice with a Locked CNO
recording.

  python cn6_pages.py            -> Menus, etc/DS2_CNO_Menu_121726/pages/*.pdf + .png
  miniconda python cn6_pages.py merge

Pages: 1 what this is and what it found, 2 the sinks, 3 the balance, 4 the fast power, 5 the units, 6 the four axes
together, 7 how it was made. Numbers from cn5_facts.py (data/cno_facts.json); drawing in the story menus' house style.
"""
import json
import os
import sys

OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\DS2_CNO_Menu_121726"
NAME = "DS2_CNO_Menu_121726.pdf"
ORDER = ["01_what", "02_sink", "03_balance", "04_fast_power", "05_units", "06_all_four", "07_how"]
if len(sys.argv) > 1 and sys.argv[1] == "merge":
    import fitz
    doc = fitz.open()
    for p in ORDER:
        doc.insert_pdf(fitz.open(os.path.join(OUT, "pages", p + ".pdf")))
    doc.save(os.path.join(OUT, NAME))
    print("merged", len(ORDER), "pages")
    sys.exit(0)

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bat_fig as F  # noqa: E402
import cn0_common as N  # noqa: E402

D = os.path.join(os.path.dirname(HERE), "data")
PAGES = os.path.join(OUT, "pages")
os.makedirs(PAGES, exist_ok=True)
FACTS = json.load(open(os.path.join(D, "cno_facts.json")))
M = FACTS["mice"]
CTL, PTEN, LABS = N.CTL, N.PTEN, N.LABS
IEDN = [l for l in PTEN if N.SUB[l] == "IED-"]
IEDP = [l for l in PTEN if N.SUB[l] == "IED+"]
GROUPS = [("Control", CTL), ("IED\u2212", IEDN), ("IED+", IEDP)]
F.FOOTER = ("PTEN dentate spikes after CNO \u00b7 DS2s only \u00b7 exploratory, P values uncorrected \u00b7 2026-12-17")
F.KO_ALL_LINE, F.KO_W, F.DASHED_ONLY = True, 0.30, True
TX, TW = 5.95, 2.05
P = F.pstr


def val(sess, key):
    return {l: float(M[l][sess][key]) for l in LABS}


def change(key):
    return {l: float(M[l]["cno"][key]) - float(M[l]["base"][key]) for l in LABS}


def text_column(fig, y0, blocks):
    y = y0
    for h, t in blocks:
        F.put(fig, TX, y, h, TW, size=8.2, weight="bold")
        y += 0.2
        y += F.put(fig, TX, y, t, TW, size=6.9, color="#333333", line=1.32) + 0.2
    return y


def save(fig, name):
    F.finish(fig)
    for ax in fig.axes:
        for x, y, s in getattr(ax, "_stars", []):
            ax.annotate(s, (x, y), xytext=(0, 4.5), textcoords="offset points", ha="center", va="bottom", fontsize=6.6,
                        color=F.INK, zorder=7)
    fig.savefig(os.path.join(PAGES, name + ".png"), dpi=300)
    fig.savefig(os.path.join(PAGES, name + ".pdf"), dpi=600)
    plt.close(fig)
    print(name, flush=True)


def pair_panel(ax, key, ylabel, groups=GROUPS):
    """Every mouse twice, baseline and after CNO, joined; the group's mean as a bar on each side; the exact paired
    test above each group."""
    b, c = val("base", key), val("cno", key)
    W = FACTS["within"][key]
    xs = []
    for k, (name, mice) in enumerate(groups):
        x0, x1 = 2.2 * k, 2.2 * k + 0.9
        xs += [x0, x1]
        for l in mice:
            if not (np.isfinite(b[l]) and np.isfinite(c[l])):
                continue
            ax.plot([x0, x1], [b[l], c[l]], color=F.color_of(l), lw=0.8, alpha=0.75, zorder=2)
            F.mouse_dot(ax, x0, b[l], l, s=18)
            F.mouse_dot(ax, x1, c[l], l, s=18)
        for x, v in ((x0, b), (x1, c)):
            vs = [v[l] for l in mice if np.isfinite(v[l])]
            if vs:
                ax.plot([x - 0.26, x + 0.26], [np.mean(vs)] * 2, color=F.INK, lw=1.2, zorder=4, solid_capstyle="butt")
        w = W.get(name if name != "IED\u2212" else "IED-", W.get(name))
        if w and w.get("mean") is not None:
            ax._pairp = getattr(ax, "_pairp", []) + [((x0 + x1) / 2, name, w)]
    vals = [v for l in LABS for v in (b[l], c[l]) if np.isfinite(v)]
    F.note_y(ax, vals)
    ax.set_xticks(xs)
    ax.set_xticklabels(["base", "CNO"] * len(groups), fontsize=5.8)
    ax.tick_params(axis="x", length=0)
    ax.set_xlim(-0.6, 2.2 * (len(groups) - 1) + 1.5)
    ax.set_ylabel(ylabel)
    return ax


def pair_titles(ax):
    """group names and their paired P, once the limits are final."""
    lo, hi = ax.get_ylim()
    for x, name, w in getattr(ax, "_pairp", []):
        tail = P(w["p"]) if np.isfinite(w.get("p", np.nan)) else "%d mice, no test" % w["n"]
        ax.text(x, hi, "%s\n%+.3f, %s" % (name, w["mean"], tail), ha="center", va="bottom", fontsize=5.8,
                color=F.SOFT, transform=ax.transData, clip_on=False)


def change_row(fig, x, y, w, h, key, ylabel):
    """the change (CNO minus baseline) by group, and against % knockout."""
    v = change(key)
    gap = 0.32
    w1 = (w - gap) * 0.45
    a1 = F.axes_in(fig, x, y, w1, h)
    a2 = F.axes_in(fig, x + w1 + gap, y, w - w1 - gap, h)
    g1 = {l: F.subgroup(l) for l in LABS}
    F.dots(a1, v, g1, ["CTL", "IED-", "IED+"], ylabel=ylabel, xlabels=["Control", "IED\u2212", "IED+"], center=np.mean)
    for a in (a1, a2):
        a.axhline(0, color=F.FAINT, lw=0.7, zorder=1)
    bt = FACTS["between"][key]
    pairs = []
    for k, g in ((1, "IED-"), (2, "IED+")):
        t = bt.get(g + " vs Control, change", {})
        if np.isfinite(t.get("perm", np.nan)):
            pairs.append((0, k, t["perm"]))
    F.defer_brackets(a1, pairs)
    F.ko_scatter(a2, v)
    k = FACTS["ko"][key]
    a2.set_title("change against %% knockout\n\u03c1 %+.2f, %s" % (k["rho"], P(k["p"])), fontsize=5.8, color=F.SOFT,
                 loc="left", pad=3)
    F.link_y(a1, a2)
    return a1, a2


def words(ls):
    return ", ".join(ls) if ls else "none"


def moved(key, mice, thr=0.0):
    """mice whose measure moved up / down after CNO."""
    v = change(key)
    up = [l for l in mice if np.isfinite(v[l]) and v[l] > thr]
    dn = [l for l in mice if np.isfinite(v[l]) and v[l] < -thr]
    return up, dn


def w(key, group):
    return FACTS["within"][key][group]


def b(key, group, kind="change"):
    return FACTS["between"][key]["%s vs Control, %s" % (group, kind)]


MEAS = {"up": ("upper-blade sink", "upper sink\n(controls' deepest DS2 = 1)"),
        "lo": ("lower-blade sink", "lower sink\n(controls' deepest DS2 = 1)"),
        "share": ("balance", "upper share of the sink\nupper / (upper + lower)"),
        "gain": ("fast power beyond its sink", "fast power beyond its sink (dB)"),
        "units": ("units recruited", "share of dentate units recruited"),
        "dist4": ("the four axes together", "distance from the baseline\ncontrol pattern (SD)")}


def measure_page(key, number, kicker, title, extra_blocks=(), second=None):
    """One measure: every mouse baseline against CNO, then the change by group and against % knockout. `second` draws
    a second measure the same way on the lower half (the two blades share a page)."""
    fig, y = F.page(title, kicker, number)
    keys = [key] if second is None else [key, second]
    h = 2.7 if second is None else 1.7
    step = h + (0.78 if second is None else 0.55)
    tops = []
    for k, kk in enumerate(keys):
        yy = y + 0.25 + k * step
        a = F.axes_in(fig, 0.78, yy, 4.6, h)
        pair_panel(a, kk, MEAS[kk][1])
        F.letter(fig, 0.5, yy - 0.2, "ab"[k], "%s: every mouse, baseline and after CNO" % MEAS[kk][0])
        tops.append(a)
    y2 = y + 0.25 + len(keys) * step + 0.3
    for k, kk in enumerate(keys):
        yy = y2 + k * step
        change_row(fig, 0.78, yy, 4.6, h, kk, "change in the %s\n(CNO minus baseline)" % MEAS[kk][0])
        F.letter(fig, 0.5, yy - 0.2, ("cd"[k] if second else "b"),
                 "the change in the %s" % MEAS[kk][0] if second else "the change itself")
    blocks = []
    for kk in keys:
        wc, wp, wn = w(kk, "Control"), w(kk, "PTEN"), w(kk, "IED+")
        up_c, dn_c = moved(kk, CTL)
        up_p, dn_p = moved(kk, PTEN)
        tp = b(kk, "IED+")
        ko = FACTS["ko"][kk]
        blocks.append(("What happens to the %s" % MEAS[kk][0],
                       "Controls: %d of %d mice up, mean %+.3f, paired %s. PTEN: %d of %d up, mean %+.3f, paired %s; "
                       "IED+ alone %+.3f, %s. The IED+ change against the controls' change: %s. Against %% knockout: "
                       "rho %+.2f, %s. The two IED- mice: %s." % (
                           len(up_c), wc["n"], wc["mean"], P(wc["p"]), len(up_p), wp["n"], wp["mean"], P(wp["p"]),
                           wn["mean"], P(wn["p"]), P(tp["perm"]), ko["rho"], P(ko["p"]),
                           ", ".join("%s %+.3f" % (l, change(kk)[l]) for l in IEDN))))
    blocks.append(("How to read it",
                   "A line joins each mouse's two recordings; the bar is the group's mean. Within a group the test is "
                   "an exact paired one (every way of flipping the signs of its mice's changes); between groups it is "
                   "the exact permutation test of the difference in the changes. Two mice cannot carry a group test, "
                   "so IED- is described, not tested. In CNO the high-knockout mice and the IED+ mice are the same "
                   "four: m1, m3 and m7 have no Locked CNO recording."))
    text_column(fig, y + 0.1, blocks + list(extra_blocks))
    for a in tops:
        pair_titles(a)
    save(fig, number)


# ---------------------------------------------------------------- page 1
def headline(key):
    """one line per measure for the cover: who moves, and whether the move separates the groups."""
    wc, wp = w(key, "Control"), w(key, "PTEN")
    tp = b(key, "IED+")
    return dict(ctl=wc, pten=wp, iedp=w(key, "IED+"), between=tp["perm"], ko=FACTS["ko"][key])


def page_what():
    fig, y = F.page("CNO: what changes in the dentate spike, and in whom",
                    "The final report's four measures, baseline against CNO", "01_what")
    ax = F.axes_in(fig, 0.78, y + 0.25, 4.6, 2.6)
    ax.axis("off")
    hdr = ["mouse", "group", "KO", "DS2s base → CNO", "minutes", "units in frame", "note"]
    cw = [0.45, 0.68, 0.38, 1.05, 0.65, 0.78, 0.6]
    x0 = 0.0
    for t, w_ in zip(hdr, cw):
        ax.text(x0, 1.0, t, fontsize=6.2, weight="bold", color=F.INK, transform=ax.transAxes, va="top")
        x0 += w_ / 4.6
    for k, l in enumerate(LABS):
        yy = 0.93 - 0.066 * k
        m = M[l]
        note = []
        if N.GAP[l]:
            note.append("%d d apart" % N.GAP[l])
        if FACTS["stationary"][l]["cno"]["walks"] or FACTS["stationary"][l]["base"]["walks"]:
            note.append("walks")
        cells = [l, {"CTL": "control", "IED-": "PTEN IED−", "IED+": "PTEN IED+"}[m["subgroup"]],
                 "%.0f%%" % m["ko"], "%d → %d" % (m["base"]["n"], m["cno"]["n"]),
                 "%.0f → %.0f" % (N.BASE[l].dur_min, N.R[l].dur_min), "%d" % UNITS_N.get(l, 0),
                 ", ".join(note)]
        x0 = 0.0
        for t, w_ in zip(cells, cw):
            ax.text(x0, yy, t, fontsize=6.0, color=F.color_of(l) if t == l else "#333333", transform=ax.transAxes,
                    va="top")
            x0 += w_ / 4.6
    F.letter(fig, 0.5, y + 0.15, "a", "the 13 mice with a Locked CNO recording")
    ax2 = F.axes_in(fig, 0.78, y + 3.35, 4.6, 2.3)
    keys = ["up", "lo", "share", "gain", "units", "dist4"]
    for k, kk in enumerate(keys):
        h = headline(kk)
        sd = ctl_sd(kk)
        for g, col in (("ctl", F.C_CTL), ("pten", F.C_POS)):
            ax2.plot([k], [h[g]["mean"] / sd], marker="o", ms=5, color=col, mec="white", mew=0.5, zorder=4)
        ax2.plot([k, k], [h["ctl"]["mean"] / sd, h["pten"]["mean"] / sd], color=F.FAINT, lw=0.8, zorder=2)
        for g, col, dy in (("ctl", F.C_CTL, -1), ("pten", F.C_POS, 1)):
            if np.isfinite(h[g]["p"]) and h[g]["p"] < 0.05:
                ax2.annotate(F.stars(h[g]["p"]), (k, h[g]["mean"] / sd), xytext=(5, 0), textcoords="offset points",
                             fontsize=6.5, color=col, va="center")
    ax2.axhline(0, color=F.FAINT, lw=0.7)
    ax2.set_xticks(range(len(keys)))
    ax2.set_xticklabels([MEAS[k][0].replace(" beyond its sink", "\nbeyond its sink").replace("-blade", "\nblade")
                         for k in keys], fontsize=5.8)
    ax2.tick_params(axis="x", length=0)
    ax2.set_ylabel("mean change after CNO\n(in baseline-control SDs of that measure)")
    ax2.set_xlim(-0.5, len(keys) - 0.5)
    F.letter(fig, 0.5, y + 3.25, "b", "the mean change in each measure: controls (gray) and PTEN (magenta)")
    # ---- what this design could have seen
    ax3 = F.axes_in(fig, 0.78, y + 6.35, 4.6, 2.3)
    DET = FACTS["detectable"]
    floor = np.mean([DET[kk]["detectable_80"] / DET[kk]["control_change_sd"] for kk in keys
                     if DET[kk]["detectable_80"]])
    for k, kk in enumerate(keys):
        d = DET[kk]
        ax3.bar(k, abs(d["pten_change"]) / d["control_change_sd"], 0.5, color=F.C_POS, alpha=0.85, lw=0, zorder=3)
        ax3.annotate("%+.2f" % d["pten_change"], (k, abs(d["pten_change"]) / d["control_change_sd"]),
                     xytext=(0, 3), textcoords="offset points", ha="center", fontsize=5.4, color=F.SOFT)
    ax3.axhline(floor, color=F.INK, lw=1.0, ls=(0, (4, 2)), zorder=4)
    ax3.text(len(keys) - 0.55, floor, "  what 7 and 6 mice can catch", fontsize=5.8, color=F.INK, va="bottom",
             ha="right")
    ax3.set_xticks(range(len(keys)))
    ax3.set_xticklabels([MEAS[k][0].replace(" beyond its sink", "\nbeyond its sink").replace("-blade", "\nblade")
                         for k in keys], fontsize=5.8)
    ax3.tick_params(axis="x", length=0)
    ax3.set_ylabel("the PTEN mice's change,\nin control-change SDs")
    ax3.set_xlim(-0.5, len(keys) - 0.5)
    ax3.set_ylim(0, floor * 1.18)
    F.letter(fig, 0.5, y + 6.25, "c",
             "what 7 controls and 6 PTEN mice could have caught: the PTEN change against the floor")
    small = [MEAS[kk][0] for kk in keys if DET[kk]["detectable_80"] and
             abs(DET[kk]["pten_change"]) < DET[kk]["detectable_80"]]
    mv = FACTS["move_vs_gap"]
    text_column(fig, y + 0.1, [
        ("What this is",
         "The final report asked what a PTEN mouse's dentate spike looks like at rest. This asks what CNO does to it, "
         "in the same four measures and on the same scale, for the 13 mice whose CNO recording is Locked. Every "
         "number is taken against the baseline controls, so baseline and CNO are points on one axis. DS2s only, "
         "typed %s." % TYPING_WORD),
        ("What it found",
         "Nothing moves. No measure changes after CNO in any group (every paired P above %.2f), and no group's change "
         "differs from the controls' (every P above %.2f). The control mice, which have no DREADD, move about as much "
         "between their two recordings as the PTEN mice do." % (
             min(headline(kk)["ctl"]["p"] for kk in keys), min(headline(kk)["between"] for kk in keys))),
        ("Why that is not an answer",
         "Panel c: each bar is what the PTEN mice actually did, measured in how much the control mice themselves "
         "wander between two recordings. The dashed line is the smallest PTEN-only effect that 7 and 6 mice would "
         "catch four times in five under the test used here. Every measure comes in at a third to a half of that "
         "line%s. These are not null results; they are the size of the experiment.\n\n"
         "In plain numbers, the effect would have to be about %.1f times the controls' own session-to-session "
         "spread - for the lower-blade sink, %.2f on a scale where the controls' deepest DS2 sink is 1." % (
             "" if len(small) == len(keys) else " (%s)" % ", ".join(small), floor, DET["lo"]["detectable_80"])),
        ("What else is in the way",
         "A mouse's whole DS2 cloud sits somewhere else in the second recording: %.0f um away on average when the "
         "probe was never pulled, %.0f um when it was (rho %+.2f, %s). Two recordings are not even stationary within "
         "themselves (page 7). And m1, m3 and m7 have no CNO recording, so the high-knockout mice and the IED+ mice "
         "are the same four: nothing here can tell a knockout effect from an IED effect." % (
             mv["same_day"], mv["later_day"], mv["rho"], P(mv["p"])))])
    save(fig, "01_what")


# ---------------------------------------------------------------- page 6
def page_all_four():
    fig, y = F.page("All four together: does CNO move a mouse toward the controls, or away?",
                    "Balance, size, fast power and units as one distance", "06_all_four")
    a = F.axes_in(fig, 0.78, y + 0.1, 4.6, 2.3)
    pair_panel(a, "dist4", MEAS["dist4"][1])
    F.letter(fig, 0.5, y + 0.02, "a", "distance from the baseline control pattern")
    pair_titles(a)
    y2 = y + 2.95
    AX = ["balance", "size", "fast", "units"]
    gap = 0.3
    wd = (4.6 - 3 * gap) / 4
    for k, axn in enumerate(AX):
        ax = F.axes_in(fig, 0.78 + k * (wd + gap), y2, wd, 1.9)
        for l in LABS:
            zb, zc = M[l]["base"]["z"][axn], M[l]["cno"]["z"][axn]
            if not (np.isfinite(zb) and np.isfinite(zc)):
                continue
            ax.plot([0, 1], [zb, zc], color=F.color_of(l), lw=0.8, alpha=0.8)
            F.mouse_dot(ax, 0, zb, l, s=14)
            F.mouse_dot(ax, 1, zc, l, s=14)
        for lv in (-2, 2):
            ax.axhline(lv, color=F.FAINT, lw=0.6, ls=(0, (3, 2)))
        ax.axhline(0, color=F.FAINT, lw=0.7)
        ax.set_xticks([0, 1])
        ax.set_xticklabels(["base", "CNO"], fontsize=5.8)
        ax.tick_params(axis="x", length=0)
        ax.set_xlim(-0.35, 1.35)
        ax.set_title({"fast": "fast power"}.get(axn, axn), fontsize=6.2, color=F.INK, loc="left", pad=3)
        if k == 0:
            ax.set_ylabel("against the baseline controls (SD)")
    F.letter(fig, 0.5, y2 - 0.1, "b", "each axis on its own")
    y3 = y2 + 2.55
    change_row(fig, 0.78, y3, 4.6, 2.0, "dist4", "change in the distance\n(CNO minus baseline)")
    F.letter(fig, 0.5, y3 - 0.1, "c", "the change in the distance")
    wc, wp = w("dist4", "Control"), w("dist4", "PTEN")
    far_b = [l for l in PTEN if M[l]["base"]["dist4"] > max(M[q]["base"]["dist4"] for q in CTL)]
    far_c = [l for l in PTEN if M[l]["cno"]["dist4"] > max(M[q]["cno"]["dist4"] for q in CTL)]
    text_column(fig, y + 0.1, [
        ("The one number",
         "Each mouse's typical DS2 is placed on four axes - balance, size, fast power and units - each in units of "
         "the baseline controls' spread, and the distance is how far that point sits from the baseline controls' "
         "centre. It is the final report's last figure, asked of both recordings."),
        ("What CNO does to it",
         "Controls: mean %+.3f SD, paired %s. PTEN: %+.3f SD, paired %s. The PTEN change against the controls': %s.\n\n"
         "Beyond every control at baseline: %s. After CNO: %s." % (
             wc["mean"], P(wc["p"]), wp["mean"], P(wp["p"]), P(b("dist4", "PTEN")["perm"]), words(far_b), words(far_c))),
        ("Why a distance and not four tests",
         "The final report's point was that no single axis catches every PTEN mouse: each one is odd in its own way. "
         "A distance keeps that, and asks the plain question about CNO - whether a mouse becomes more or less like a "
         "control overall.")])
    save(fig, "06_all_four")


# ---------------------------------------------------------------- page 7
def page_how():
    fig, y = F.page("How it was made", "Every step, and what it cost", "07_how")
    DET = FACTS["detectable"]
    STILL = [l for l in LABS if not (FACTS["stationary"][l]["cno"]["walks"] or FACTS["stationary"][l]["base"]["walks"])]
    blocks = [
        ("The recordings",
         "The 13 Locked CNO recordings of the PTEN study (the CNO supplement, 2026-11-29), each against its own "
         "mouse's baseline recording - the one the final report used. The events are that supplement's Halo set, "
         "frozen on the VACC; fast power is Root Canal's own number for each event, matched by time."),
        ("Typing the events",
         "DS2s only, as in the final report. A CNO recording is not always a fair thing to refit on its own (m2's is "
         "7.6 minutes, m28's holds 156 DSs), so the events were typed two ways: the mouse's own baseline model "
         "carried over, and the whole pipeline refitted on the CNO recording. These pages use the refit, because a "
         "mouse's whole DS2 cloud can sit somewhere else in the second recording and the refit still reads it as "
         "that recording's DS2 population. It makes no difference to any conclusion here: the two typings agree on "
         "11 of the 13 mice, and every number is in data/cno_facts_carry.json as well.\n\n"
         "What a DS1 is comes from the baseline round: in m26's and m61's CNO recordings the ICA finds no DS1 "
         "component at all, so the fit is handed those two mice's baseline unit signature and DS1 spread and fits "
         "everything else on the CNO recording.\n\n"
         "The pipeline's last step, which drops events whose shape is unlike the reference recordings' own, is not "
         "used: its references are m26, m61 and m60's CNO recordings, one of which walks (right), and it would have "
         "taken 118 of m28's 156 DSs - a measurement of how unlike m26 that mouse is, not quality control."),
        ("The sorts",
         "Kilosort 4.0.37 on all 13 CNO recordings, with the lab's Config B settings, the same converter and the same "
         "environment as the baseline control sorts (VACC, one H200 at a time). The lab has its own sorts for 9 of "
         "the 13 and none for m22, m59, m60 and m61, so all 13 were sorted again to be sorted alike; on m26's CNO "
         "recording, where both exist, the two sorts find 44 units each, 97% of their spikes land within half a "
         "millisecond of one another, and the units measure comes out the same to two decimals (cn1b_sort_check.py). "
         "That measure counts a unit as recruited when its mean spike count in the DS2 window is at least twice the "
         "count its session-average rate predicts - spike rate, not the chance of a spike, which has a ceiling that "
         "fast units cannot pass."),
        ("Two repairs",
         "m61's CNO recording had no landmarks: the battery's detector needs the upper blade's source centroid above "
         "the lower one, and its two source peaks land 1 micron the wrong way round, although both blades are plain. "
         "Peaks less than half a contact apart are now treated as one source, which is what the recipe says they "
         "are.\n\nNo CNO recording has a Sextant placement, and the ICA needs to know where the dentate is. The "
         "battery's own analysed band, padded six contacts, stands in; on the baseline recordings, where both exist, "
         "it lands 2.5 contacts from Sextant's at the top and 0.5 at the bottom."),
        ("Two recordings are not stationary",
         "The report takes one typical DS2 per recording, which assumes the recording holds still. Two do not. In "
         "m13's CNO recording the two sinks move about 50 um apart in the last third - the upper one inward, the "
         "lower one outward, amplitudes unchanged - and both typings call most of that third DS1. m21's walks the "
         "same way. The spike-based drift correction sees nothing in either, because it catches the probe moving, "
         "not the laminae moving past a probe that has not; the baseline round saw the same thing in m26, whose "
         "sinks slide 22-33 um while its units stay put.\n\n"
         "Nothing is re-aligned here - the lab decided against source-based alignment in the baseline round - so "
         "cn1c_stationary.py scores both recordings of every mouse, and every test is run again on the %d mice that "
         "hold still (data/cno_facts.json, within_still). No conclusion changes." % len(STILL)),
        ("The statistics",
         "Exploratory, uncorrected. Within a group, baseline against CNO: the exact paired sign-flip permutation test. "
         "Between groups, on the change: the exact permutation test of the difference in means, with Welch and the "
         "exact Mann-Whitney alongside in the JSON. Against % knockout: Spearman. A group needs three mice, so the "
         "two IED- mice are described, not tested. Every test is also run on the 9 mice whose two recordings are the "
         "same day, since for the other four the probe was pulled and put back between them."),
        ("What the next experiment needs",
         "Taking the differences these 13 mice showed at face value and asking how many mice it would take to catch "
         "them four times in five: %s. Two of the measures are within reach of a study a few times this size; the "
         "others, on these numbers, are not - the effect is far smaller than how much a control mouse's own two "
         "recordings differ. The cheapest gain is not more mice but less wander between the two recordings: both on "
         "the same day, with the probe left in place, and long enough that neither session is a few minutes." % (
             "; ".join("%s %s" % (MEAS[kk][0], "%d per group" % DET[kk]["n_per_group_80"]
                                  if DET[kk]["n_per_group_80"] else "more than 200 per group")
                       for kk in ("up", "lo", "units", "share")))),
        ("The files",
         "cn0_common.py the recordings; cn1_spikes.py the sorts and the per-event numbers; cn1b_sort_check.py our "
         "sorts against the lab's; cn1c_stationary.py the walking check; cn2_types.py the refit; cn3_carry.py the "
         "carried model; cn4_measures.py the measures; cn5_facts.py every number and test (data/cno_facts.json); "
         "cn6_pages.py these pages."),
    ]
    yy = y + 0.1
    for k, (h, t) in enumerate(blocks):
        x = 0.78 if k < 3 else 4.1
        if k == 3:
            yy = y + 0.1
        F.put(fig, x, yy, h, 2.9, size=8.6, weight="bold")
        yy += 0.22
        yy += F.put(fig, x, yy, t, 2.9, size=7.0, color="#333333", line=1.35) + 0.3
    save(fig, "07_how")


def ctl_sd(key):
    """the baseline controls' spread in that measure, so changes in different measures can share one axis."""
    v = np.array([M[l]["base"][key] for l in CTL], float)
    v = v[np.isfinite(v)]
    s = float(np.std(v, ddof=1))
    return s if s > 0 else 1.0


UNITS_N = {}
TYPING_WORD = {"carry": "by each mouse's own baseline model, carried over to its CNO events",
               "refit": "by the pipeline refitted on the CNO recordings"}[FACTS["typing"]]

if __name__ == "__main__":
    _u = json.load(open(os.path.join(D, "cno_units.json")))
    UNITS_N.update({l: _u[l]["n_units_frame"] for l in LABS})
    want = sys.argv[1:] or ORDER
    if "01_what" in want:
        page_what()
    if "02_sink" in want:
        measure_page("up", "02_sink", "The two blades' sinks", "What CNO does to the size of the sink", second="lo")
    if "03_balance" in want:
        measure_page("share", "03_balance", "The balance between the blades",
                     "What CNO does to where the sink sits between the blades")
    if "04_fast_power" in want:
        measure_page("gain", "04_fast_power", "Fast power beyond the sink",
                     "What CNO does to the ripple the DS2 carries")
    if "05_units" in want:
        measure_page("units", "05_units", "The cells", "What CNO does to how many dentate units the DS2 recruits")
    if "06_all_four" in want:
        page_all_four()
    if "07_how" in want:
        page_how()
    if not sys.argv[1:]:
        import shutil
        code = os.path.join(OUT, "code")
        os.makedirs(code, exist_ok=True)
        for f_ in ("cn0_common.py", "cn1_spikes.py", "cn1b_sort_check.py", "cn1c_stationary.py", "cn2_types.py", "cn3_carry.py", "cn4_measures.py",
                   "cn5_facts.py", "cn6_pages.py"):
            shutil.copy2(os.path.join(HERE, f_), code)
        shutil.copy2(os.path.join(D, "cno_facts.json"), OUT)
        shutil.copy2(os.path.join(D, "cno_carry.json"), os.path.join(OUT, "cno_typing.json"))
        print("code and numbers copied to", OUT)

