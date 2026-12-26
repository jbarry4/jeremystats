"""FINAL REPORT (12-16): PTEN vs control DS2s. Sink, balance, fast power: some PTEN mice differ on each, not all;
together every PTEN mouse is apart from the controls. Sets up the IED story.

  python fr1_final.py   -> Menus, etc/DS2_PTEN_vs_CTL_Final_121626/  (pages/, the merged PDF needs fitz: merge step)
  miniconda python fr1_final.py merge

DS2s only (step-3 types), each mouse against the 7 controls, exploratory P values (uncorrected).
"""
import json
import os
import shutil
import sys

OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\DS2_PTEN_vs_CTL_Final_121626"
NAME = "DS2_PTEN_vs_CTL_Final_121626.pdf"
ORDER = ["01_summary", "02_sink", "03_balance", "04_fast_power", "05_units", "06_all_four", "07_next_ieds"]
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
from scipy import stats as st  # noqa: E402

import bp1_ds2_blades as M  # noqa: E402
import fu3_pages as U  # noqa: E402
import bat_stats as S  # noqa: E402
from bm_common import F, CTL, PTEN, LABS  # noqa: E402
import bm_common as B  # noqa: E402

PAGES = os.path.join(OUT, "pages")
os.makedirs(PAGES, exist_ok=True)
F.FOOTER = "PTEN vs control dentate spikes \u00b7 final report, DS2s only \u00b7 exploratory, P values uncorrected \u00b7 2026-12-16"
F.KO_ALL_LINE, F.KO_W, F.DASHED_ONLY = True, 0.24, True
B.TX, B.TW = 5.95, 2.05
P = F.pstr
_page = F.page
NUM = {}


def page(title, kicker, number=None):
    return _page(title, kicker, NUM.get("n"))


F.page = page
U.PAGES = PAGES
U.SHOW10 = False
U.SIG_LEG = U.SIG_LEG[:1]
U.PG_BAL, U.PG_SIZE, U.PG_BS = "page 3", "page 2", "pages 2–3"
IEDP = [l for l in PTEN if F.subgroup(l) == "IED+"]
IEDN = [l for l in PTEN if F.subgroup(l) == "IED-"]


def single_case(v):
    """Crawford & Howell: each PTEN mouse against the 7 controls (two-sided), and the band edges at P 0.05 / 0.10."""
    c = np.array([v[l] for l in CTL])
    n, m, s = c.size, c.mean(), c.std(ddof=1)
    k = s * np.sqrt(1 + 1.0 / n)
    p = {l: float(2 * st.t.sf(abs(v[l] - m) / k, n - 1)) for l in PTEN}
    band = {q: st.t.ppf(1 - q / 2, n - 1) * k for q in (0.05, 0.10)}
    return p, m, band


def strip(ax, v, ylabel, names=()):
    p, m, band = single_case(v)
    rng = np.random.RandomState(4)
    for x, l in zip((rng.rand(len(CTL)) - 0.5) * 0.36, CTL):
        F.mouse_dot(ax, x, v[l], l)
    for k_, l in enumerate(PTEN):
        x = k_ + 1.2
        F.mouse_dot(ax, x, v[l], l, s=30 if l != "m7" else 34)
        mk = F.stars(p[l]) if p[l] < 0.05 else ("\u2020" if p[l] < 0.10 else "")
        if mk:
            ax._stars = getattr(ax, "_stars", []) + [(x, v[l], mk)]
    for sgn in (-1, 1):
        ax.axhline(m + sgn * band[0.05], zorder=1, **U.SIG05)
    F.note_y(ax, list(v.values()) + [m + band[0.05], m - band[0.05]])
    ax.set_xticks([0] + [k_ + 1.2 for k_ in range(len(PTEN))])
    ax.set_xticklabels(["7\ncontrols"] + ["%s\n%.0f%%" % (l, F.ko(l)) for l in PTEN], fontsize=5.6)
    ax.tick_params(axis="x", length=0)
    ax.set_xlim(-0.55, len(PTEN) + 0.75)
    ax.set_ylabel(ylabel)
    return p


def save(fig, name):
    U.save(fig, name)


def contr(v):
    return {r["contrast"]: r for r in S.contrasts(v)}


def beyond(p, q=0.05):
    return [l for l in PTEN if p[l] < q]


def words(ls):
    return ", ".join(ls) if ls else "none"


# ---------------------------------------------------------------- the numbers
SINK_UP_P, _, _ = single_case(M.UP)
SINK_LO_P, _, _ = single_case(M.LO)
SH_P, _, _ = single_case(M.SH)
IO = U.CJ["io"]
IO_P = {l: IO["dev"][l]["p"] for l in PTEN}
# units recruited (12-16, u1_units_audit.py): the share of the mouse's dentate Kilosort units (inside the DS frame, firing
# at all) whose spike count in the DS2 window is at least twice their session-average count for 25 ms. Spike RATE, not
# the chance of >= 1 spike: a chance cannot pass 1, so a unit firing above ~28 Hz (chance > 0.5) could never count, and
# the controls' dentate units fire 2-3 times faster than the PTEN mice's (all of m26's dentate units are 30-64 Hz).
_AU = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "u1_units_audit.json")))
UNITS = {l: float(np.mean([u["cw"] >= 2 * u["cb_sess"] for u in _AU[l]["units"] if -0.6 <= u["u"] <= 1.6 and u["rate"] > 0.05]))
         for l in LABS}
UNITS_OLD = B.vals("unit_recruited|DS2")         # the battery's chance-based share, kept for comparison
UNIT_HZ = {l: float(np.median([u["rate"] for u in _AU[l]["units"] if -0.6 <= u["u"] <= 1.6 and u["rate"] > 0.05]))
           for l in LABS}
UN_P, _, _ = single_case(UNITS)
AX = ["balance", "size", "fast", "units"]
AX_COL = {"balance": U.C_BAL, "size": U.C_SIZE, "fast": U.C_FAST, "units": "#c2571a"}
AX_WORD = {"balance": "balance (page 3)", "size": "size (page 2)", "fast": "fast power (page 4)",
           "units": "units recruited (page 5)"}


def whole4():
    """balance, size, fast power (the typical DS2) and units recruited: each in the controls' SD (a control against
    the other six), one distance per mouse; single-case P from a new control drawn from the controls' own spread."""
    C = U.CE.groupby("lab")[["x", "y", "h"]].median().reindex(LABS)
    C.columns = ["balance", "size", "fast"]
    C["units"] = [UNITS[l] for l in LABS]
    z, d = {}, {}
    for l in LABS:
        ref = C.loc[[q for q in CTL if q != l]]
        zz = (C.loc[l] - ref.mean()) / ref.std(ddof=1)
        z[l] = {k_: float(zz[k_]) for k_ in AX}
        d[l] = float(np.sqrt((zz ** 2).sum()))
    rng = np.random.default_rng(1)
    Cc = C.loc[CTL].to_numpy()
    sim = []
    for _ in range(20000):
        k_ = rng.multivariate_normal(Cc.mean(0), np.cov(Cc.T), size=7)
        sim.append(np.sqrt((((k_[6] - k_[:6].mean(0)) / k_[:6].std(0, ddof=1)) ** 2).sum()))
    sim = np.array(sim)
    c = np.array([d[l] for l in CTL]); p_ = np.array([d[l] for l in PTEN])
    ps = {"Mann-Whitney": st.mannwhitneyu(p_, c, alternative="greater").pvalue}
    t = st.ttest_ind(p_, c, equal_var=False)
    ps["Welch"] = t.pvalue / 2 if t.statistic > 0 else 1 - t.pvalue / 2
    return dict(z=z, dist=d, null_95=float(np.percentile(sim, 95)), single_p={l: float((sim >= d[l]).mean()) for l in LABS},
                farther_p=float(min(ps.values())), contrasts=contr(d), n_beyond=int(sum(d[l] > c.max() for l in PTEN)))


W4 = whole4()
W_P = W4["single_p"]
SINK_ANY = sorted(set(beyond(SINK_UP_P)) | set(beyond(SINK_LO_P)), key=PTEN.index)
SINK_ANY10 = sorted(set(beyond(SINK_UP_P, 0.1)) | set(beyond(SINK_LO_P, 0.1)), key=PTEN.index)
LENS = [
    ("Sink size (either blade)", SINK_ANY, SINK_ANY10, "IED\u2212 smaller, upper blade %s, lower %s" % (
        P(contr(M.UP)["IEDneg_vs_CTL"]["p"]), P(contr(M.LO)["IEDneg_vs_CTL"]["p"]))),
    ("Balance (upper share)", beyond(SH_P), beyond(SH_P, 0.1), "IED+ toward the lower blade %s" % P(contr(M.SH)["IEDpos_vs_CTL"]["p"])),
    ("Fast power for its sink", beyond(IO_P), beyond(IO_P, 0.1), "PTEN farther than controls %s" % P(IO["lenses"]["farther_p"])),
    ("Units recruited", beyond(UN_P), beyond(UN_P, 0.1), "PTEN more than controls %s" % P(contr(UNITS)["PTEN_vs_CTL"]["p"])),
    ("All four together", beyond(W_P), beyond(W_P, 0.1), "PTEN farther than controls %s" % P(W4["farther_p"])),
]


# ---------------------------------------------------------------- page 1: the summary
def p_summary():
    NUM["n"] = 1
    fig, y = F.page("Every PTEN mouse's DS2 is different from the controls', but each in its own way: some in sink "
                    "size, some in balance, some in fast power, some in the cells they recruit; together they "
                    "separate PTEN from control",
                    "FINAL REPORT \u00b7 DS2s, PTEN VS CONTROL")
    F.put(fig, 0.5, y + 0.15, "The story in five steps. Each row asks which PTEN mice are, on their own, outside the 7 "
          "controls (single-case P < 0.05; in brackets, the extra mice at P < 0.10). No one measure catches every "
          "mouse; the combination does.", 7.5, size=8.5, color=F.SOFT, line=1.3)
    yy = y + 0.85
    cols = [0.5, 2.45, 4.6, 6.25]
    for x, h in zip(cols, ["Lens", "PTEN mice outside the controls", "How many", "Group test"]):
        F.put(fig, x, yy, h, 2.0, size=8.5, weight="bold")
    yy += 0.3
    fig.add_artist(plt.Line2D([0.5 / 8.5, 8.0 / 8.5], [1 - yy / 11] * 2, color=F.FAINT, lw=0.6))
    for i, (h, a, a10, g) in enumerate(LENS):
        yy += 0.15
        extra = [l for l in a10 if l not in a]
        last = i == len(LENS) - 1
        F.put(fig, cols[0], yy, h, 1.9, size=9, weight="bold", color=F.C_POS if last else F.INK)
        F.put(fig, cols[1], yy, words(a) + (("  (+ %s)" % words(extra)) if extra else ""), 2.05, size=9)
        F.put(fig, cols[2], yy, "%d of 9" % len(a) + (" (%d)" % len(a10) if extra else ""), 1.5, size=9,
              weight="bold" if last else "normal")
        F.put(fig, cols[3], yy, g, 1.85, size=8, color=F.SOFT)
        yy += 0.62
        fig.add_artist(plt.Line2D([0.5 / 8.5, 8.0 / 8.5], [1 - (yy - 0.12) / 11] * 2, color="#e6e8ec", lw=0.5))
    yy += 0.2
    blocks = [
        ("1 \u00b7 Sink (page 2)", "Absolute sink size on each blade. Placement makes the controls spread 4-fold, so only "
         "the mice that move far stand out: %s. As groups, the IED\u2212 mice have smaller sinks." % words(SINK_ANY)),
        ("2 \u00b7 Balance (page 3)", "Each DS2's upper-blade share of its own sink, upper / (upper + lower). Placement "
         "cancels inside a DS2, so the controls are tight. Outside them: %s. As a group, IED+ mice tip toward the "
         "lower blade. Sink and balance together are the DS2's shape." % words(beyond(SH_P))),
        ("3 \u00b7 Fast power (page 4)", "The DS2's high-frequency (240\u2013420 Hz) power, read against the sink it "
         "rides on. Outside the controls: %s; the IED+ mice louder than their sink predicts, m8, m1 and m7 quieter."
         % words(beyond(IO_P))),
        ("4 \u00b7 Units (page 5)", "The share of the dentate's Kilosort units a DS2 recruits, read against the sink "
         "it rides on. In controls it does not follow sink size; PTEN DS2s recruit more (PTEN vs control %s), %d of 9 "
         "above every control. On their own: %s." % (P(contr(UNITS)["PTEN_vs_CTL"]["p"]), sum(
             UNITS[l] > max(UNITS[q] for q in CTL) for l in PTEN), words(beyond(UN_P)))),
        ("5 \u00b7 All four (page 6)", "One distance per mouse from balance, size, fast power and units. %d of 9 PTEN "
         "mice are farther from the control pattern than any control (PTEN vs control %s); %d of 9 pass P 0.05 on "
         "their own." % (W4["n_beyond"], P(W4["farther_p"]), len(beyond(W_P)))),
        ("Next \u00b7 IEDs (page 7)", "How each mouse leaves the control pattern lines up with whether it has IEDs."),
    ]
    for h, t in blocks:
        F.put(fig, 0.5, yy, h, 2.0, size=8.5, weight="bold")
        yy += F.put(fig, 2.45, yy, t, 5.55, size=8, color="#333333", line=1.3) + 0.18
    save(fig, "01_summary")


# ---------------------------------------------------------------- page 2: sink
def p_sink():
    NUM["n"] = 2
    fig, y = F.page("Sink: some PTEN mice carry a different DS2 sink, not all. %d of 9 leave the controls on one blade "
                    "or the other" % len(SINK_ANY), "1 \u00b7 SINK \u00b7 SHAPE, PART ONE")
    F.legend_mice(fig, 0.55, y + 0.05, extra=U.SIG_LEG)
    F.letter(fig, 0.5, 1.95, "a", "Each group's average DS2 on one common scale", width=5.3)
    M.profiles_row(fig, 0.9, 2.22, 4.75, 1.5, [("Controls (7)", CTL), ("Low knockout, 4\u20135% (3)", M.LOW),
                                                 ("High knockout, 19\u201328% (6)", M.HIGH)])
    F.letter(fig, 0.5, 4.45, "b", "Each blade's sink, by group (black line: the group's average)", width=5.3)
    axs = []
    for k_, (v, top, nm) in enumerate(((M.UP, 4.95, "upper"), (M.LO, 6.75, "lower"))):
        F.put(fig, 0.66, top - 0.36, nm.capitalize() + " blade", 2.0, size=7.0, weight="bold")
        a1, a2, a3, _ = F.three_ways(fig, 0.9, top, 4.75, 1.05, v, "%s-blade sink\n(common scale)" % nm,
                                     names_ied=("m3",) if nm == "upper" else ("m13", "m33"), center=np.mean)
        axs += [a1, a2, a3]
    F.link_y(*axs)
    F.letter(fig, 0.5, 8.55, "c", "Each PTEN mouse alone against the controls (dashed: P 0.05)", width=5.3)
    a = F.axes_in(fig, 0.9, 8.8, 2.25, 1.2)
    strip(a, M.UP, "upper-blade sink")
    b = F.axes_in(fig, 3.45, 8.8, 2.25, 1.2)
    strip(b, M.LO, "lower-blade sink")
    for ax in (a, b):
        ax.tick_params(axis="x", labelsize=4.6)
    cu, cl = contr(M.UP), contr(M.LO)
    B.text_column(fig, 1.95, [
        ("Some, not all", "On its own, a PTEN mouse leaves the controls on the upper blade: %s; on the lower blade: "
         "%s. The rest sit inside the controls' range." % (words(beyond(SINK_UP_P)), words(beyond(SINK_LO_P)))),
        ("By group", "The IED\u2212 mice have smaller sinks on both blades (upper %s, lower %s); upper blade, all PTEN "
         "%s. The IED+ mice average control size because m13 is the biggest and m3 among the smallest: they cancel." % (
             P(cu["IEDneg_vs_CTL"]["p"]), P(cl["IEDneg_vs_CTL"]["p"]), P(cu["PTEN_vs_CTL"]["p"]))),
        ("How to read it", "DS2s only (step 3's types). Each dot is a mouse's average DS2 sink peak on that blade; 1 is "
         "the controls' average deepest DS2 sink, so the blades share one scale. In c, a PTEN mouse past the dashed "
         "lines is outside the controls at P < 0.05 on its own (Crawford & Howell); * P < 0.05, \u2020 < 0.10."),
        ("Why not more", "Absolute size depends on how close the probe passes each blade: the controls span %.2f to "
         "%.2f on the upper blade. Only big changes clear that. Page 3 removes it." % (
             min(M.UP[l] for l in CTL), max(M.UP[l] for l in CTL))),
    ])
    save(fig, "02_sink")


# ---------------------------------------------------------------- page 3: balance
def p_balance():
    NUM["n"] = 3
    fig, y = F.page("Balance: some PTEN mice shift their DS2 current between the blades, not all. %d of 9 leave the "
                    "controls on their own" % len(beyond(SH_P)), "2 \u00b7 BALANCE \u00b7 SHAPE, PART TWO")
    F.legend_mice(fig, 0.55, y + 0.05, extra=U.SIG_LEG)
    F.letter(fig, 0.5, 1.95, "a", "Each DS2's upper-blade share of its own sink, upper / (upper + lower): every DS2 of "
             "every mouse (box: middle half; line: median)", width=5.3)
    ax = F.axes_in(fig, 0.9, 2.25, 4.75, 1.7)
    D2 = M.D2
    order = CTL + PTEN
    xs = [k_ + (0.7 if l in PTEN else 0) for k_, l in enumerate(order)]
    rng = np.random.RandomState(1)
    for x, l in zip(xs, order):
        d = D2[D2.lab == l]
        s_ = (d.up_amp / (d.up_amp + d.lo_amp)).to_numpy()
        s_ = s_[np.isfinite(s_)]
        c = F.C_CTL if l in CTL else F.color_of(l)
        ax.scatter(x + (rng.rand(s_.size) - 0.5) * 0.5, s_, s=1.2, color=c, alpha=0.25, lw=0, zorder=1)
        q1, q2, q3 = np.percentile(s_, [25, 50, 75])
        ax.add_patch(plt.Rectangle((x - 0.3, q1), 0.6, q3 - q1, fill=False, ec=c if l in CTL else F.INK, lw=0.9, zorder=3))
        ax.plot([x - 0.3, x + 0.3], [q2, q2], color=F.INK, lw=1.3, zorder=4)
    lo_, hi_ = np.percentile(np.concatenate([(D2[D2.lab == l].up_amp / (D2[D2.lab == l].up_amp + D2[D2.lab == l].lo_amp)).to_numpy() for l in CTL]), [25, 75])
    ax.axhspan(lo_, hi_, color="#eef0f3", zorder=0, lw=0)
    ax.axhline(0.5, color=F.SOFT, lw=0.6, ls="--", zorder=0)
    ax.set_xticks(xs)
    ax.set_xticklabels(order, fontsize=5.6)
    ax.tick_params(axis="x", length=0)
    ax.set_ylim(0, 1)
    ax.set_ylabel("upper share\n(0.5 = even)")
    ax.text(0.01, 0.98, "gray band: the middle half of all control DS2s", transform=ax.transAxes, fontsize=5.4,
            color=F.SOFT, va="top")
    F.letter(fig, 0.5, 4.55, "b", "Each mouse's average share, by group", width=5.3)
    F.three_ways(fig, 0.9, 5.05, 4.75, 1.2, M.SH, "upper share\nupper / (upper + lower)", names_ied=("m13", "m3", "m33"),
                 center=np.mean)
    F.letter(fig, 0.5, 7.0, "c", "Each PTEN mouse alone against the controls (dashed: P 0.05)", width=5.3)
    a = F.axes_in(fig, 0.9, 7.3, 4.75, 1.35)
    strip(a, M.SH, "upper share")
    a.axhline(0.5, color=F.SOFT, lw=0.5, ls="--", zorder=0)
    cs = contr(M.SH)
    B.text_column(fig, 1.95, [
        ("Some, not all", "On its own, a PTEN mouse's balance leaves the controls in %s. m13 (%.2f) and m3 (%.2f) carry "
         "four fifths of their DS2 sink in the lower blade; m33 (%.2f) tips the other way. The other mice stay near "
         "even." % (words(beyond(SH_P)), M.SH["m13"], M.SH["m3"], M.SH["m33"])),
        ("By group", "IED+ mice tip toward the lower blade (%s), as do the high-knockout mice (%s); against %% "
         "knockout over all mice %s." % (P(cs["IEDpos_vs_CTL"]["p"]), P(cs["highKO_vs_CTL"]["p"]),
                                          P(cs["KO_dose_all"]["p"]))),
        ("Why balance", "Both sinks of one DS2 come from the same probe at the same moment, so dividing one by their "
         "total cancels what placement does to size. The controls run only %.2f to %.2f, where their raw sinks ran "
         "4-fold. The same idea as Story 1's lower-over-upper balance, on a 0 to 1 scale." % (
             min(M.SH[l] for l in CTL), max(M.SH[l] for l in CTL))),
        ("Shape", "Pages 2 and 3 together are the DS2's shape: how big its sinks are and how they split between the "
         "blades. Some PTEN mice change one, some the other, some neither (%s)." % words(
             [l for l in PTEN if l not in set(SINK_ANY) | set(beyond(SH_P))])),
    ])
    save(fig, "03_balance")


def p_fast():
    NUM["n"] = 4
    U.page_io()
    os.replace(os.path.join(PAGES, "04_io_compass.png"), os.path.join(PAGES, "04_fast_power.png"))
    os.replace(os.path.join(PAGES, "04_io_compass.pdf"), os.path.join(PAGES, "04_fast_power.pdf"))


# ---------------------------------------------------------------- page 5: units (the input-output compass for cells)
SINK_S = {l: IO["dev"][l]["center"][0] for l in LABS}           # the typical DS2's sink size, log2 against control
UN_CM = float(np.mean([UNITS[l] for l in CTL]))
UN_Y = {l: UNITS[l] - UN_CM for l in LABS}
UN_SLOPE = float(st.theilslopes([UN_Y[l] for l in CTL], [SINK_S[l] for l in CTL])[0])
UN_GAIN = {l: UN_Y[l] - UN_SLOPE * SINK_S[l] for l in LABS}  # recruitment beyond what the sink predicts
UN_GAIN_P, _, _ = single_case(UN_GAIN)


def p_units():
    NUM["n"] = 5
    from matplotlib.lines import Line2D
    fig, y0 = F.page("Units: PTEN DS2s recruit more of the dentate's cells than their sinks predict. In controls, "
                     "recruitment does not follow sink size; %d of 9 PTEN mice sit above every control" % sum(
                         UNITS[l] > max(UNITS[q] for q in CTL) for l in PTEN),
                     "4 · UNITS · THE INPUT–OUTPUT COMPASS FOR CELLS")
    F.legend_mice(fig, 0.6, y0 + 0.02, extra=U.SIG_LEG + [Line2D([], [], color=F.SOFT, lw=0.8, ls=(0, (4, 2)),
                                                                label="how recruitment follows the sink in controls")])
    ya = y0 + 0.5
    F.letter(fig, 0.5, ya, "a", "Each mouse's typical DS2: how big its sinks are (input) and what share of the "
             "dentate's units it recruits (output), both against the controls", width=5.3)
    ax = F.axes_in(fig, 0.95, ya + 0.2, 4.6, 3.6)
    xl = (-2.6, 1.6)
    yl = (min(UN_Y.values()) - 0.12, max(UN_Y.values()) + 0.12)
    ax.set_xlim(*xl); ax.set_ylim(*yl)
    xx = np.array(xl)
    ax.fill_between(xx, UN_SLOPE * xx, yl[1], color="#f7eef3", lw=0, zorder=0)
    ax.fill_between(xx, yl[0], UN_SLOPE * xx, color="#eef3f7", lw=0, zorder=0)
    ref = np.array([[SINK_S[l], UN_Y[l]] for l in CTL])
    n, p_ = ref.shape
    T2c = st.f.ppf(0.95, p_, n - p_) * p_ * (n - 1.0) / (n - p_)
    U.ellipse(ax, ref.mean(0), np.cov(ref.T, ddof=1), float(np.sqrt(T2c * (n + 1.0) / n)), fill=False,
              ec=U.SIG05["color"], lw=U.SIG05["lw"], ls=U.SIG05["ls"], zorder=0.6)
    ax.plot(xx, UN_SLOPE * xx, color=F.SOFT, lw=0.8, ls=(0, (4, 2)), zorder=1)
    ax.axhline(0, color="#d9dce2", lw=0.5, zorder=0.7); ax.axvline(0, color="#d9dce2", lw=0.5, zorder=0.7)
    ax.text(-2.5, yl[1] - 0.03, "more cells than its sink predicts", fontsize=6.2, color=F.C_POS, weight="bold", va="top")
    ax.text(1.5, yl[0] + 0.03, "fewer cells than its sink predicts", fontsize=6.2, color="#3d6f9e", weight="bold",
            ha="right", va="bottom")
    pts, names = [], []
    for l in CTL + PTEN:
        c = (SINK_S[l], UN_Y[l])
        ctl = l in CTL
        ax.plot([0, c[0]], [0, c[1]], color=F.C_CTL if ctl else F.color_of(l), lw=0.8 if ctl else 1.5,
                ls="--" if l == "m7" else "-", zorder=3 if ctl else 4)
        F.mouse_dot(ax, c[0], c[1], l, s=14 if ctl else 30, z=6)
        pts.append(c); names.append(l)
    F.defer_labels(ax, pts, names, size=5.8)
    ax.set_xticks([-2, -1, 0, 1]); ax.set_xticklabels(["×¼", "×½", "×1", "×2"])
    tk = [t for t in np.arange(-0.6, 0.61, 0.1) if yl[0] <= t <= yl[1]]
    ax.set_yticks(tk)
    ax.set_yticklabels(["%+.0f" % (100 * t) if abs(t) > 1e-9 else "0" for t in tk])
    ax.set_xlabel("sink size against the control's (both blades, typical DS2)")
    ax.set_ylabel("units recruited against the controls'\n(percentage points of the dentate's units)")
    yb = ya + 4.55
    F.letter(fig, 0.5, yb, "b", "Recruitment beyond what the sink predicts, each PTEN mouse alone against the controls "
             "(dashed: P 0.05)", width=5.3)
    bx = F.axes_in(fig, 0.95, yb + 0.25, 4.85, 1.35)
    strip(bx, {l: 100 * UN_GAIN[l] for l in LABS}, "beyond the sink\n(percentage points)")
    yc = yb + 2.05
    F.letter(fig, 0.5, yc, "c", "The share of units recruited, by group (Story 4)", width=5.3)
    F.three_ways(fig, 0.95, yc + 0.45, 4.85, 1.15, UNITS, "units recruited\nby DS2 (share)", names_ied=("m26", "m3", "m1"),
                 center=np.mean)
    cu = contr(UNITS)
    cg = contr(UN_GAIN)
    B.text_column(fig, ya + 0.12, [
        ("The claim", "The cells are the DS2's output in a second sense: how many of the dentate's units fire with "
         "it. In controls this does not follow the sink (bigger and smaller DS2s recruit about the same share), so "
         "the dashed line is nearly flat. PTEN DS2s sit above it whatever their sink; %s recruit the most." % words(
             sorted(PTEN, key=lambda l: -UNITS[l])[:3])),
        ("How to read it", "x is the typical DS2's sink size, as on page 4. y: the share of the mouse's dentate "
         "Kilosort units whose spike rate in the DS2 window (−10 to +15 ms) is at least twice their session "
         "average, minus the controls' average (%.0f%%). The dashed line is how recruitment follows sink size across "
         "the 7 controls (Theil–Sen); the dashed outline, where a new control would fall (P 0.05). b takes each "
         "mouse's distance above or below that line." % (100 * UN_CM)),
        ("What it shows", "Units recruited: controls %.0f%% to %.0f%% (m26 lowest), PTEN %.0f%% to %.0f%%. PTEN vs "
         "control %s; IED+ %s; high knockout %s. Beyond what the sink predicts, on their own: %s (PTEN vs control "
         "%s)." % (100 * min(UNITS[l] for l in CTL), 100 * max(UNITS[l] for l in CTL), 100 * min(UNITS[l] for l in PTEN),
                    100 * max(UNITS[l] for l in PTEN), P(cu["PTEN_vs_CTL"]["p"]), P(cu["IEDpos_vs_CTL"]["p"]),
                    P(cu["highKO_vs_CTL"]["p"]), words(beyond(UN_GAIN_P)), P(cg["PTEN_vs_CTL"]["p"]))),
        ("Rate, not chance (12-16)", "Story 4 counted a unit as recruited when its chance of at least one spike "
         "doubled. A chance cannot pass 1, so any unit firing faster than about 28 Hz could never count, however hard "
         "it fired with the DS2. The controls' dentate units fire faster than the PTEN mice's (median %.0f–%.0f "
         "against %.1f–%.0f Hz), and every one of m26's dentate units runs at 30–64 Hz while firing in "
         "90–100%% of its DS2s, which made m26 the far outlier (%.0f%% recruited). Counting spikes instead fixes "
         "this for every mouse: m26 %.0f%%, the other controls %.0f–%.0f%%." % (
             min(UNIT_HZ[l] for l in CTL), max(UNIT_HZ[l] for l in CTL), min(UNIT_HZ[l] for l in PTEN),
             max(UNIT_HZ[l] for l in PTEN), 100 * UNITS_OLD["m26"], 100 * UNITS["m26"],
             100 * min(UNITS[l] for l in CTL if l != "m26"), 100 * max(UNITS[l] for l in CTL if l != "m26"))),
        ("Caveats", "Kilosort units include interneurons and multi-unit clusters; nothing here separates cell types. "
         "PTEN recordings hold more units per 100 µm, which is why a share is used."),
    ])
    save(fig, "05_units")


# ---------------------------------------------------------------- page 6: all four together (the petals)
def p_whole4():
    NUM["n"] = 6
    from matplotlib.patches import Polygon, Rectangle
    Dd, Zz, null, sp = W4["dist"], W4["z"], W4["null_95"], W4["single_p"]
    nb = W4["n_beyond"]
    fig, y0 = F.page("All four together: %s PTEN mouse sits farther from the control pattern than any control, "
                     "each by its own mix of balance, size, fast power and units" % (
                         "every" if nb == 9 else "%d of 9" % nb),
                     "SHAPE + FAST POWER + UNITS · ONE DEVIATION PER MOUSE")
    ya = y0 + 0.35
    F.letter(fig, 0.5, ya, "a", "Each petal is one mouse; its length is how far its typical DS2 sits from the control "
             "pattern, colored by what carries the distance", width=5.3)
    S0 = 4.3
    ax = F.axes_in(fig, 0.95, ya + 0.3, S0, S0)
    lim = 5.0
    ax.set_xlim(-lim, lim); ax.set_ylim(-lim, lim); ax.set_aspect("equal"); ax.axis("off")
    r0, k = 1.0, 0.36
    th = np.linspace(0, 2 * np.pi, 361)
    for rr in (2, 4, 6, 8, 10):
        ax.plot((r0 + rr * k) * np.cos(th), (r0 + rr * k) * np.sin(th), color="#e1e3e8", lw=0.45, zorder=1)
        ax.text(0, r0 + rr * k, "%d" % rr, fontsize=4.8, color=F.FAINT, ha="center", va="center", zorder=1.5,
                bbox=dict(fc="white", ec="none", pad=0.2))
    ax.plot((r0 + null * k) * np.cos(th), (r0 + null * k) * np.sin(th), zorder=5, **U.SIG05)
    angs = {}
    for i, l in enumerate(PTEN):
        angs[l] = 72 - i * 144 / 8
    for i, l in enumerate(CTL):
        angs[l] = 108 + i * 144 / 6
    for l in LABS:
        a = angs[l]
        u = np.array([np.cos(np.radians(a)), np.sin(np.radians(a))])
        nrm = np.array([-u[1], u[0]]) * 0.15
        r, tot = r0, Dd[l]
        for key in AX:
            seg = Zz[l][key] ** 2 / tot * k if tot > 0 else 0
            if seg > 0:
                q = np.array([r * u + nrm, (r + seg) * u + nrm, (r + seg) * u - nrm, r * u - nrm])
                ax.add_patch(Polygon(q, closed=True, fc=AX_COL[key], ec="white", lw=0.35, zorder=3,
                                     alpha=1.0 if l in PTEN else 0.55))
            r += seg
        tx, ty = (r + 0.25) * u
        ha = "left" if u[0] > 0.1 else ("right" if u[0] < -0.1 else "center")
        ax.text(tx, ty, l + ("\n%.0f%%" % F.ko(l) if l in PTEN else ""), fontsize=5.8, ha=ha, va="center",
                color=F.INK if l in CTL else F.color_of(l), weight="bold", linespacing=1.0)
    ax.text(-r0 - 1.4, -lim + 0.4, "7 controls", fontsize=6.5, color=F.SOFT, ha="right", weight="bold")
    ax.text(r0 + 1.4, -lim + 0.4, "9 PTEN mice, by knockout", fontsize=6.5, color=F.SOFT, ha="left", weight="bold")
    ga = np.radians(235)
    ax.text((r0 + null * k + 0.12) * np.cos(ga), (r0 + null * k + 0.12) * np.sin(ga), "dashed: P = 0.05",
            fontsize=5.0, color=F.SOFT, ha="right", va="top")
    ax.legend([Rectangle((0, 0), 1, 1, fc=AX_COL[key]) for key in AX], [AX_WORD[key] for key in AX],
              loc="upper left", bbox_to_anchor=(-0.13, 1.08), frameon=False, fontsize=5.8, handlelength=1.0)
    yb = ya + S0 + 0.68
    F.letter(fig, 0.5, yb, "b", "Which way, axis by axis (each in units of the controls' spread; a control against "
             "the other six)", width=5.3)
    bx = F.axes_in(fig, 1.55, yb + 0.2, 4.25, 1.2)
    order = CTL + PTEN
    Mx = np.array([[Zz[l][kk] for l in order] for kk in AX])
    bx.imshow(Mx, cmap="RdBu_r", vmin=-7, vmax=7, aspect="auto", interpolation="nearest")
    for i in range(len(AX)):
        for j in range(len(order)):
            v = Mx[i, j]
            bx.text(j, i, "%+.1f" % v if abs(v) < 9.95 else "%+.0f" % v, ha="center", va="center", fontsize=5.0,
                    color="white" if abs(v) > 4.2 else F.INK)
    bx.axvline(len(CTL) - 0.5, color="white", lw=2.5)
    bx.set_yticks(range(len(AX)))
    bx.set_yticklabels(["balance\n(+ lower blade)", "size\n(+ bigger)", "fast power\n(+ louder)",
                        "units\n(+ more recruited)"], fontsize=5.8)
    bx.set_xticks(range(len(order))); bx.set_xticklabels(order, fontsize=5.8)
    for t_, l in zip(bx.get_xticklabels(), order):
        t_.set_color(F.INK if l in CTL else F.color_of(l))
    bx.tick_params(length=0)
    for s_ in bx.spines.values():
        s_.set_visible(False)
    yc = yb + 1.95
    F.letter(fig, 0.5, yc, "c", "The distance by group", width=5.3)
    F.three_ways(fig, 0.95, yc + 0.45, 4.85, 1.2, Dd, "distance from the\ncontrol pattern", names_ied=("m1",),
                 center=np.mean)
    rc = [Dd[l] for l in CTL]
    dom = {l: max(AX, key=lambda kk: Zz[l][kk] ** 2) for l in PTEN}
    by = {kk: [l for l in PTEN if dom[l] == kk] for kk in AX}
    C4 = W4["contrasts"]
    B.text_column(fig, ya + 0.12, [
        ("The claim", "Shape (sink and balance), fast power and units together: %d of 9 PTEN mice are farther from the "
         "control pattern than any control is from the other six. What carries each one differs: %s. Units add at "
         "least 2 SD in %s. One test on one axis averages these away; the distance does not." % (
             nb, "; ".join("%s in %s" % ({"fast": "fast power"}.get(kk, kk), words(by[kk])) for kk in AX if by[kk]),
             words([l for l in PTEN if W4["z"][l]["units"] >= 2]))),
        ("How to read it", "Four numbers per mouse: its typical DS2's balance and size, its fast power, and the share "
         "of units its DS2s recruit, each divided by how much the 7 controls differ on it (a control against the other "
         "six). The petal's length is the root of the sum of their squares; each color's share is that axis's share "
         "of the squared distance. The dashed ring is where a new control, drawn from the controls' own spread, "
         "falls 95% of the time (P 0.05)."),
        ("What it shows", "Distance: controls %.1f to %.1f; PTEN %.1f to %.1f. PTEN farther than controls %s; IED+ "
         "%s, IED− %s, high knockout %s, low knockout %s. Outside the dashed ring on their own: %s." % (
             min(rc), max(rc), min(Dd[l] for l in PTEN), max(Dd[l] for l in PTEN), P(W4["farther_p"]),
             P(C4["IEDpos_vs_CTL"]["p"]), P(C4["IEDneg_vs_CTL"]["p"]), P(C4["highKO_vs_CTL"]["p"]),
             P(C4["lowKO_vs_CTL"]["p"]), words(beyond(W_P)))),
        ("Caveats", "Seven controls set every scale. The axes are not independent (bigger sinks carry more fast "
         "power). Units come from Kilosort with no hand curation."),
    ])
    save(fig, "06_all_four")


# ---------------------------------------------------------------- page 7: setting up the IED story
def p_next():
    NUM["n"] = 7
    fig, y = F.page("Where this leads: how a PTEN mouse leaves the control pattern lines up with its IEDs",
                    "NEXT · THE IED STORY")
    Z = W4["z"]
    F.letter(fig, 0.5, 1.95, "a", "Each PTEN mouse's departure on each axis (units of the controls' spread), "
             "IED− mice left, IED+ right", width=7.5)
    ax = F.axes_in(fig, 0.9, 2.45, 6.9, 2.6)
    order = IEDN + IEDP
    lab = {"balance": "balance (+ lower blade)", "size": "size (+ bigger)", "fast": "fast power (+ louder)",
           "units": "units (+ more recruited)"}
    for i, l in enumerate(order):
        for j, k_ in enumerate(AX):
            ax.bar(i + (j - 1.5) * 0.2, Z[l][k_], width=0.19, color=AX_COL[k_], label=lab[k_] if i == 0 else None)
    ax.axhline(0, color=F.INK, lw=0.6)
    for yv in (-2, 2):
        ax.axhline(yv, color=F.FAINT, lw=0.5, ls="--")
    ax.set_xticks(range(len(order)))
    ax.set_xticklabels(["%s\n%.0f%%" % (l, F.ko(l)) for l in order])
    ax.tick_params(axis="x", length=0)
    ax.set_ylabel("departure from the controls\n(controls' SD; dashed ±2)")
    ax.legend(fontsize=6.3, frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=4)
    ax.text(0.2, 0.02, "IED−", transform=ax.transAxes, fontsize=8, weight="bold", color=F.C_NEG)
    ax.text(0.75, 0.02, "IED+", transform=ax.transAxes, fontsize=8, weight="bold", color=F.C_POS)
    C4, g, cu = W4["contrasts"], IO["gain_lenses"], contr(UNITS)
    fn = lambda ls, k_: np.mean([Z[l][k_] for l in ls])
    F.put(fig, 0.5, 5.75, "What the IED groups share", 7.5, size=9, weight="bold")
    yy = 6.05
    for h, t in [
        ("IED+ (m13, m28, m3, m5, m34)", "Louder fast power than their sinks predict in every one (IED+ vs control "
         "%s), the balance tipped toward the lower blade (mean %+.1f SD), and more units recruited (IED+ vs control "
         "%s). The loud, lower-blade-heavy DS2 that pulls in more cells." % (
             P(g["IEDpos_vs_CTL"]["p"]), fn(IEDP, "balance"), P(cu["IEDpos_vs_CTL"]["p"]))),
        ("IED− (m8, m33, m1, m7)", "Smaller sinks (mean size %+.1f SD) and quieter fast power in every one "
         "(mean %+.1f SD; m33 least)%s. The small, quiet DS2." % (fn(IEDN, "size"), fn(IEDN, "fast"), (
             ", yet %s still recruit%s more units than any control" % (
                 words([l for l in IEDN if UNITS[l] > max(UNITS[q] for q in CTL)]),
                 "s" if len([l for l in IEDN if UNITS[l] > max(UNITS[q] for q in CTL)]) == 1 else ""))
             if any(UNITS[l] > max(UNITS[q] for q in CTL) for l in IEDN) else "")),
        ("Both", "Both groups are far from control on the combined distance (IED+ %s, IED− %s) but in opposite "
         "directions on fast power and balance, which is why a single PTEN-vs-control test on one axis misses them; "
         "units recruited rise in both." % (P(C4["IEDpos_vs_CTL"]["p"]), P(C4["IEDneg_vs_CTL"]["p"]))),
        ("The question for the IED story", "Does the loud, lower-blade-heavy DS2 that recruits more cells come with "
         "IEDs, or before them? Next: DS2s against the IEDs themselves (timing, which blade the IED starts in, and "
         "whether the DS2s nearest an IED are the loudest and recruit the most cells)."),
    ]:
        F.put(fig, 0.5, yy, h, 2.1, size=8.2, weight="bold")
        yy += F.put(fig, 2.7, yy, t, 5.3, size=8, color="#333333", line=1.3) + 0.25
    save(fig, "07_next_ieds")


if __name__ == "__main__":
    p_summary()
    p_sink()
    p_balance()
    p_fast()
    p_units()
    p_whole4()
    p_next()
    for f_ in os.listdir(PAGES):
        if f_.startswith(("05_all_three", "06_next_ieds")):
            os.remove(os.path.join(PAGES, f_))
    shutil.copy2(os.path.abspath(__file__), OUT)
    json.dump({h: dict(p05=a, p10=a10, group=g) for h, a, a10, g in LENS}, open(os.path.join(OUT, "summary.json"), "w"),
              indent=1)
