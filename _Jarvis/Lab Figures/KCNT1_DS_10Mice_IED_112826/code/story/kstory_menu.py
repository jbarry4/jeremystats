"""KCNT1 DS story menu (round 3, 2026-11-29), in the PTEN DS story menu's page style (figlib / kfig): a claim for a title,
panels whose headings state what they show, a text column (the claim, how to read it, what it shows, why it matters, caveats,
to replicate), mouse-level brackets and spike-level tests on every story, and a power analysis for the next batch.

Light: reads small files made on the VACC, in story/data/: the per-event sink profiles (ev_spill.py), the before / after battery
(around.pkl), the time-frequency maps (ev_tf.py, reduced by tf_reduce.py), the per-event band ratios (ev_around.py), variant B's
border sweep; and the round 3 prelude (Root Canal numbers of every event).

  python kstory_menu.py [pages: menu oml power shape sure merge]   -> story/menu/<nn>_<name>.png / .pdf, KCNT1_DS_Story_Menu_112926.pdf
"""
import ast
import json
import math
import os
import pickle
import sys

import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(HERE, "..", "menus"))
sys.path.insert(0, os.path.join(HERE, "..", "vacc"))
sys.path.insert(0, HERE)
os.environ.setdefault("KBAT", os.path.join(HERE, "..", "battery"))
os.environ.setdefault("KMICE", os.path.join(HERE, "..", "kmice.json"))
import figlib as F  # noqa: E402
import kfig as G  # noqa: E402
import kstats as K  # noqa: E402
import evstats as ES  # noqa: E402
import perm  # noqa: E402
import spill_stats as SS  # noqa: E402

DATA = os.environ.get("KSTORY_DATA", os.path.join(ROOT, "story", "data"))
OUT = os.environ.get("KSTORY_OUT", os.path.join(ROOT, "story", "menu"))
GORD = ("WT", "Het", "Hom")
XOF = {"WT": 0, "Het": 1, "Hom": 2}
TESTED = ES.TESTED
GENO = ES.GENO
LABS10 = ["m1619", "m526", "m531", "m1609", "m576", "m1606", "m530", "m1603", "m306", "m1604"]
SEX = {"m1619": "F", "m526": "F", "m531": "F", "m1609": "M", "m576": "M", "m1606": "M", "m530": "F", "m1603": "F", "m306": "F",
       "m1604": "M"}
DOSEV = np.array([ES.DOSE[GENO[l]] for l in TESTED], float)
TX, TW = 5.95, 2.05                                          # text column (in)
OML_SHADE, MML_SHADE, OML_INK = "#fbe3cf", "#fdf0e4", "#a0522d"
G.DATE = "2026-11-29"
G.FOOT = ("KCNT1 DS story menu · round 3 · 9 mice tested (2 WT, 4 Het, 3 Hom; m531 left out: 10 DS) · exploratory, "
          "P values uncorrected · 2026-11-29")
KIND = {"ds": "DS", "halo_ds": "DS", "both": "BT", "halo_amb": "BT", "pspike": "IED", "halo_pspike": "IED", "neither": "outside"}
BANDS7 = [("d14", "1-4", "1–4"), ("th", "4-12", "4–12"), ("b15", "15-30", "15–30"), ("g30", "30-60", "30–60"),
          ("g60", "60-100", "60–100"), ("rip", "100-250", "100–250"), ("mua", "MUA", "MUA")]


# ============================================================================================== statistics helpers
def mtests(values):
    """The menu's tests on one number per mouse (m531 out): the smallest P of the applicable tests (kstats)."""
    v = {l: float(values[l]) for l in TESTED if l in values and np.isfinite(values[l])}
    return K.run(v, GENO, {l: ES.DOSE[GENO[l]] for l in v}, SEX)


_DR = None


def _dr():
    global _DR
    if _DR is None:
        R = np.array([st.rankdata(g) for g in perm.PERMS])
        R = R - R.mean(axis=1, keepdims=True)
        _DR = R / np.sqrt((R ** 2).sum(axis=1, keepdims=True))
    return _DR


def exact_rows(X):
    """Spearman rho with gene dose for each row of X (rows x 9 mice, TESTED order), its exact two-sided P over all 1,260
    relabelings, and the null (1,260 x rows) for family tests."""
    X = np.atleast_2d(np.asarray(X, float))
    R = np.array([st.rankdata(r) for r in X])
    R = R - R.mean(axis=1, keepdims=True)
    R = R / np.sqrt((R ** 2).sum(axis=1, keepdims=True))
    d = st.rankdata(DOSEV)
    d = (d - d.mean()) / np.sqrt(((d - d.mean()) ** 2).sum())
    obs = R @ d
    null = _dr() @ R.T
    P = np.mean(np.abs(null) >= np.abs(obs)[None] - 1e-12, axis=0)
    return obs, P, null


def exact_rho(values):
    x = np.array([values[l] for l in TESTED], float)
    if not np.isfinite(x).all():
        return np.nan, np.nan
    r, p, _n = exact_rows(x[None])
    return float(r[0]), float(p[0])


def family(X):
    """The mean rho over a family of measures against the same relabelings: exact P, and how many lean negative."""
    obs, P, null = exact_rows(X)
    m = obs.mean()
    nm = null.mean(axis=1)
    return float(m), float(np.mean(np.abs(nm) >= abs(m) - 1e-12)), int((obs < 0).sum()), len(obs), obs, P


def pq(p):
    return F.pnum(p) if p is not None and np.isfinite(p) else "n/a"


def stars(p):
    if p is None or not np.isfinite(p):
        return ""
    return "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""


def n_for_power(g=None, rho=None, power=0.8, alpha=0.05):
    """Mice for 80% power (two-sided 0.05): a group, for two genotypes from Hedges g (t test; at least 4, the fewest an exact
    rank test needs to reach P < 0.05); or in all, for a gene-dose rank correlation from rho (Fisher z)."""
    if g is not None:
        from statsmodels.stats.power import TTestIndPower
        g = abs(float(g))
        if not np.isfinite(g) or g < 0.05:
            return None
        tp = TTestIndPower()
        for n in range(2, 400):
            if tp.power(effect_size=g, nobs1=n, alpha=alpha, ratio=1.0) >= power:
                return max(4, n)
        return None
    r = min(abs(float(rho)), 0.99)
    z = math.atanh(r)
    return int(math.ceil(((st.norm.ppf(1 - alpha / 2) + st.norm.ppf(power)) / z) ** 2 + 3))


def power_curve(g, ns):
    from statsmodels.stats.power import TTestIndPower
    tp = TTestIndPower()
    return np.array([tp.power(effect_size=abs(g), nobs1=n, alpha=0.05, ratio=1.0) for n in ns])


def power_words(t, key="WT_Hom"):
    g = (t.get(key) or {}).get("g", np.nan)
    rho = (t.get("dose") or {}).get("rho", np.nan)
    n1, n1h = n_for_power(g=g), n_for_power(g=g / 2 if np.isfinite(g) else None)
    n2, n2h = n_for_power(rho=rho), n_for_power(rho=rho / 2)
    who = key.replace("_", " against ")
    return ("Power for the next batch (80%%, two-sided 0.05): %s, Hedges g %+.1f here, needs %s mice a group (%s if the true "
            "effect is half this); the gene-dose trend, ρ %+.2f here, %d mice in all (%d at half)" % (who, g, n1, n1h, rho, n2, n2h))


# ============================================================================================== drawing helpers
def textcol(fig, y, blocks, x=TX, w=TW, size=6.45):
    for head, body in blocks:
        if head:
            y += F.put(fig, x, y, head, w, size=7.2, weight="bold") + 0.03
        y += F.put(fig, x, y, body, w, size=size, color=F.INK) + 0.12
    return y


def legend_mice(fig, x, y, m531=True):
    W, H = fig.get_size_inches()
    hs = [Line2D([], [], ls="", marker="o", ms=4.6, mfc=G.GCOL[g], mec="white", label=g + (" (KCNT1 Y796H)" if g == "Hom" else ""))
          for g in GORD]
    if m531:
        hs.append(Line2D([], [], ls="", marker="o", ms=4.2, mfc="white", mec=G.GCOL["WT"], label="m531 (WT, 10 DS: drawn open, left out)"))
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(x / W, 1 - y / H), ncol=len(hs), frameon=False, fontsize=6.3,
               handletextpad=0.3, columnspacing=1.1)


def key_note(fig, x, y):
    F.put(fig, x, y, "Dots: one per mouse, bar = median. Brackets: * P < 0.05, ** < 0.01, *** < 0.001 (the menu's tests, generous, "
                     "uncorrected); none, P ≥ 0.05. Spike panels: every DS; stars from all spikes pooled, (in brackets) from the "
                     "mixed model with the mouse as a random effect.", 5.2, size=5.8, color=F.SOFT)


def mouse_panel(fig, x, y, w, h, values, ylabel, title=None, hollow=("m531",), log=False, dose=True, names=True, ref=None,
                short=False):
    """kfig's genotype dots with the menu's brackets (laid out when the page is saved); returns (axes, tests)."""
    ax = F.axes_in(fig, x, y, w, h)
    t = mtests(values)
    G.geno_dots(ax, {l: v for l, v in values.items() if np.isfinite(v)}, t=t, ylabel=ylabel, hollow=hollow, log=log, names=names,
                ref=ref)
    if dose and short:
        ax.text(0.0, -0.1, "ρ %+.2f, P %s" % (t["dose"]["rho"], pq(t["dose"]["p"])), transform=ax.transAxes, fontsize=5.3, va="top")
    elif dose:
        G.dose_line(ax, t, y=-0.14, size=5.4)
    if title:
        ax.set_title(title, fontsize=6.3, loc="left", color=F.INK, pad=4)
    return ax, t


def exact_under(ax, values, y=-0.1):
    r_, p_ = exact_rho(values)
    ax.text(0.0, y, "ρ %+.2f, P %s exact" % (r_, pq(p_)), transform=ax.transAxes, fontsize=5.3, va="top")
    return r_, p_


def spike_panel(ax, per_mouse, ylabel, clip=None, label_n="DS", logmodel=False):
    """Every event of each genotype as a violin (IQR bar, median dot); brackets where either test gives P < 0.05: stars from
    all spikes pooled (Mann-Whitney), in brackets from the mixed model (random intercept per mouse; Gaussian GEE where it does
    not converge; on the log of the values when logmodel). Returns (pooled, mixed)."""
    df = ES.frame(per_mouse)
    po = ES.pooled_number(df)
    if logmodel:
        dl = df[df.value > 0].copy()
        dl["value"] = np.log(dl["value"])
        mi = ES.mixed_number(dl)
        mi["log"] = True
    else:
        mi = ES.mixed_number(df)
    data = [df.value[df.geno == g].values for g in GORD]
    if clip:
        data = [np.clip(d, clip[0], clip[1]) for d in data]
    vp = ax.violinplot(data, positions=range(3), widths=0.8, showextrema=False)
    for b, g in zip(vp["bodies"], GORD):
        b.set_facecolor(G.GCOL[g])
        b.set_edgecolor("none")
        b.set_alpha(0.45)
    for i, d in enumerate(data):
        q1, q2, q3 = np.percentile(d, [25, 50, 75])
        ax.plot([i, i], [q1, q3], color=F.INK, lw=2.2, solid_capstyle="butt", zorder=4)
        ax.scatter([i], [q2], s=13, color="white", edgecolor=F.INK, lw=0.7, zorder=5)
    lo = min(np.percentile(d, 0.5) for d in data)
    hi = max(np.percentile(d, 99.5) for d in data)
    span = (hi - lo) or 1.0
    sig = [(a, b, po.get(a + "_" + b), mi.get(a + "_" + b)) for a, b in ES.PAIRS]
    sig = [s for s in sig if (s[2] is not None and s[2] < 0.05) or (s[3] is not None and np.isfinite(s[3]) and s[3] < 0.05)]
    sig.sort(key=lambda s: abs(XOF[s[1]] - XOF[s[0]]))
    step = 0.15 * span
    ax.set_ylim(lo - 0.04 * span, hi + (len(sig) + 0.35) * step + 0.03 * span)
    yb = hi + 0.45 * step
    for a, b, p1, p2 in sig:
        x0, x1 = XOF[a], XOF[b]
        ax.plot([x0, x0, x1, x1], [yb - 0.22 * step, yb, yb, yb - 0.22 * step], color=F.INK, lw=0.6, clip_on=False,
                solid_capstyle="butt")
        ax.text((x0 + x1) / 2, yb + 0.03 * step, "%s (%s)" % (stars(p1) or "n.s.", stars(p2) or "n.s."), ha="center", va="bottom",
                fontsize=6.0, color=F.INK)
        yb += step
    ax.set_xticks(range(3))
    ax.set_xticklabels(["%s\n%s %s" % (g, "{:,}".format(int((df.geno == g).sum())), label_n) for g in GORD], fontsize=6.0)
    for tl, g in zip(ax.get_xticklabels(), GORD):
        tl.set_color(G.GCOL[g])
    ax.tick_params(axis="x", length=0)
    ax.set_xlim(-0.6, 2.6)
    ax.set_ylabel(ylabel)
    return po, mi


def mixed_words(mi):
    kind = "Mixed model" if mi.get("model") == "mixed" else "Mixed model (GEE where it did not converge)"
    if mi.get("log"):
        kind += ", on the log"
    return "%s: WT–Het P %s, WT–Hom P %s, Het–Hom P %s; gene dose P %s" % (
        kind, pq(mi.get("WT_Het")), pq(mi.get("WT_Hom")), pq(mi.get("Het_Hom")), pq(mi.get("dose")))


def ecdf_groups(ax, per_mouse, grid, xlabel, ylabel="Share of the mouse's DS below x", note=True):
    """PTEN's whole-distribution view: a thin line per mouse, a thick line per genotype (mice weighted equally) with its 95%
    band from drawing the genotype's mice again with replacement."""
    rng = np.random.RandomState(2)
    for g in GORD:
        C = []
        for l in TESTED:
            if GENO[l] != g:
                continue
            x = np.asarray(per_mouse.get(l, []), float)
            x = x[np.isfinite(x)]
            if x.size < 10:
                continue
            C.append(np.searchsorted(np.sort(x), grid, side="right") / x.size)
            ax.plot(grid, C[-1], color=G.GCOL[g], lw=0.45, alpha=0.6, zorder=2)
        C = np.array(C)
        if len(C) > 1:
            boots = np.array([C[rng.randint(0, len(C), len(C))].mean(axis=0) for _ in range(1000)])
            ax.fill_between(grid, np.percentile(boots, 2.5, axis=0), np.percentile(boots, 97.5, axis=0), color=G.GCOL[g], alpha=0.16,
                            lw=0, zorder=1)
        ax.plot(grid, C.mean(axis=0), color=G.GCOL[g], lw=1.8, zorder=3, label="%s (%d)" % (g, len(C)))
    if note:
        ax.text(0.98, 0.05, "thick: genotype mean\n(band: 95%, mice drawn again)\nthin: single mice", transform=ax.transAxes,
                fontsize=5.3, color=F.SOFT, ha="right", va="bottom", linespacing=1.25)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_ylim(0, 1.01)
    ax.set_xlim(grid[0], grid[-1])


# ============================================================================================== data
_C = {}


def path(name):
    return os.path.join(DATA, name)


def rc_events(which="round3"):
    if ("rc", which) not in _C:
        p = os.path.join(HERE, "..", "prelude", "prelude.pkl") if which == "round3" else path("prelude_B.pkl")
        rc = pickle.load(open(p, "rb"))["rc"]
        d = {k: np.asarray(rc[k]) for k in ("wf", "lab", "cls", "amp", "hf", "hw")}
        d["kind"] = np.array([KIND.get(str(c), "outside") for c in d["cls"]])
        d["wf"], d["lab"] = d["wf"].astype(str), d["lab"].astype(str)
        _C[("rc", which)] = d
    return _C[("rc", which)]


def rc_med(f, wf="halo", kind="DS", which="round3", labs=LABS10):
    d = rc_events(which)
    out = {}
    for l in labs:
        v = d[f][(d["wf"] == wf) & (d["lab"] == l) & (d["kind"] == kind)].astype(float)
        if v.size:
            out[l] = float(np.nanmedian(v))
    return out


def spill(es="v6", which="round3"):
    k = ("spill", es, which)
    if k not in _C:
        _C[k] = SS.table(path({"round3": "spill_round3.npz", "B": "spill_B.npz", "round2": "spill_round2.npz"}[which]), es)
    return _C[k]


def around(which="round3"):
    if ("around", which) not in _C:
        _C[("around", which)] = pickle.load(open(path("around_%s.pkl" % which), "rb"))["measures"]
    return _C[("around", which)]


def avals(name, es="v6", which="round3"):
    m = around(which).get("around|%s|%s||all" % (name, es))
    if m is None:
        return None
    v = m["values"]
    if isinstance(v, str):
        v = ast.literal_eval(v.replace("nan", "None"))
    return {l: (np.nan if v.get(l) is None else float(v[l])) for l in TESTED}


def evar(which="round3"):
    if ("evar", which) not in _C:
        _C[("evar", which)] = np.load(path("evar7_round3.npz" if which == "round3" else "evar_B.npz"))
    return _C[("evar", which)]


# ============================================================================================== story 1: the outer layer
def page_oml(num):
    T, V = spill("v6")
    Ts, _ = spill("v8")
    Tb, _ = spill("v6", "B")
    T2, _ = spill("v9", "round2")
    share = {l: 100 * T[l]["share_sink_at_1.4"] for l in TESTED}
    fig, y = head_page(num, "STORY 1 · PLACE · WHERE THE DENTATE SPIKE'S CURRENT LANDS",
                       "With KCNT1 gene dose, the dentate spike's sink spills past the middle molecular layer into the outer "
                       "molecular layer, the layer hilar SST cells guard", m531=False)
    # a: the mean profile, depth on the vertical axis
    F.letter(fig, 0.4, y + 0.08, "a", "Every mutant's mean DS sink runs farther out than either WT's", width=2.45)
    a = F.axes_in(fig, 1.0, y + 0.5, 1.3, 1.95)
    a.axhspan(1.3, 2.2, color=OML_SHADE, zorder=0, lw=0)
    a.axhspan(0.7, 1.3, color=MML_SHADE, zorder=0, lw=0)
    a.axvline(0, color=F.FAINT, lw=0.5, zorder=1)
    for g in GORD:
        P_ = np.array([T[l]["mean_profile"] for l in TESTED if GENO[l] == g])
        m = np.nanmean(P_, axis=0)
        se = np.nanstd(P_, axis=0) / np.sqrt(len(P_))
        a.fill_betweenx(V, m - se, m + se, color=G.GCOL[g], alpha=0.18, lw=0, zorder=2)
        a.plot(m, V, color=G.GCOL[g], lw=1.5, zorder=3 + GORD.index(g), label="%s (%d)" % (g, len(P_)))
    a.set_ylim(-0.45, 2.2)
    a.set_xlim(-1.12, 0.9)
    a.set_yticks([0, 1, 2])
    a.set_xticks([-1, 0, 0.5])
    a.set_xticklabels(["−1", "0", "0.5"])
    a.set_xlabel("CSD at the DS peak (main sink = −1)")
    a.set_ylabel("Folded blade axis v\n(0 cell-layer source, 1 main sink)")
    a.text(0.02, 1.01, "sink", transform=a.transAxes, fontsize=5.8, color="#2171B5", weight="bold", va="bottom")
    a.text(0.98, 1.01, "source", transform=a.transAxes, fontsize=5.8, color="#CB181D", weight="bold", va="bottom", ha="right")
    for v_, t_, col in ((1.75, "outer\nlayer", OML_INK), (1.0, "middle\nlayer", F.SOFT), (0.3, "inner\nlayer", F.SOFT)):
        a.text(1.03, v_, t_, transform=a.get_yaxis_transform(), fontsize=5.4, color=col, va="center", ha="left",
               weight="bold" if col == OML_INK else "normal")
    a.legend(loc="lower left", fontsize=5.5, handlelength=1.1, frameon=False, title="mice", title_fontsize=5.5, borderaxespad=0.2)
    # b: the share of DS whose sink reaches v 1.4, on three event sets
    F.letter(fig, 2.95, y + 0.08, "b", "The share of DS whose sink reaches the outer layer, on three event sets", width=2.7)
    sets = (("Halo set (main)", share), ("Strict set", {l: 100 * Ts[l]["share_sink_at_1.4"] for l in TESTED if l in Ts}),
            ("Variant B border", {l: 100 * Tb[l]["share_sink_at_1.4"] for l in TESTED if l in Tb}))
    tb, axb = [], []
    for k, (ttl, vals) in enumerate(sets):
        ax_, t_ = mouse_panel(fig, 3.3 + k * 0.92, y + 0.62, 0.72, 1.6, vals, "DS whose sink reaches v 1.4 (%)" if k == 0 else "",
                              title=ttl, hollow=(), dose=False, names=(k == 0))
        r_, p_ = exact_under(ax_, vals)
        tb.append((t_, r_, p_))
        axb.append(ax_)
    F.link_y(*axb)
    # c: every DS, cumulative, PTEN style
    yc = y + 3.05
    F.letter(fig, 0.4, yc + 0.08, "c", "Whole distributions move, not just medians: every Het and Hom mouse's DS reach farther",
             width=2.95)
    c = F.axes_in(fig, 0.8, yc + 0.45, 2.2, 1.4)
    c.axvspan(1.3, 2.0, color=OML_SHADE, zorder=0, lw=0)
    ecdf_groups(c, {l: T[l]["reach_all"] for l in TESTED}, np.linspace(1.0, 2.0, 201), "Where each DS's sink ends (v)",
                ylabel="Share of the mouse's DS\nending below v")
    c.text(1.32, 0.97, "outer layer", fontsize=5.6, color=OML_INK, va="top", weight="bold")
    # d: spike-level tests
    F.letter(fig, 3.35, yc + 0.08, "d", "Spike by spike: Hom sinks end farther out than WT, with the mouse as a random effect too",
             width=2.35)
    d = F.axes_in(fig, 3.8, yc + 0.45, 1.75, 1.4)
    po, mi = spike_panel(d, {l: T[l]["reach_all"] for l in TESTED}, "Where the sink ends (v)", clip=(1.0, 2.0))
    d.axhspan(1.3, 2.0, color=OML_SHADE, zorder=0, lw=0)
    F.put(fig, 3.42, yc + 2.17, mixed_words(mi), 2.3, size=5.5, color=F.SOFT)
    # e: blade by blade; f: not a change in the mix of DS types
    ye = yc + 2.72
    F.letter(fig, 0.4, ye + 0.08, "e", "Blade by blade: the lower blade's sink reaches farther in all seven mutants, the upper "
             "blade's in six", width=2.95)
    rl = {l: T[l]["reach_lower"] for l in TESTED}
    ru = {l: T[l]["reach_upper"] for l in TESTED}
    e1, te1 = mouse_panel(fig, 0.95, ye + 0.62, 0.95, 1.3, rl, "Median reach (v)", title="Lower blade", hollow=())
    e2, te2 = mouse_panel(fig, 2.3, ye + 0.62, 0.95, 1.3, ru, "", title="Upper blade", hollow=())
    F.link_y(e1, e2)
    F.letter(fig, 3.35, ye + 0.08, "f", "Not a change in the mix of DS types: medial-path DS2 spill out in 5 of 6 typed mutants",
             width=2.35)
    ds2 = {}
    for l in TESTED:
        m_ = T[l]["types"] == 2
        a_ = T[l]["at14"][m_]
        a_ = a_[np.isfinite(a_)]
        if a_.size >= 20:
            ds2[l] = 100 * float(np.mean(a_ < 0))
    f1 = F.axes_in(fig, 3.8, ye + 0.62, 1.75, 1.3)
    tf2 = mtests(ds2)
    G.geno_dots(f1, ds2, t=tf2, ylabel="DS2 whose sink\nreaches v 1.4 (%)", hollow=())
    G.dose_line(f1, tf2, y=-0.1, size=5.4)
    # the text column
    t0, r0, p0 = tb[0]
    _ts, rs_, ps_ = tb[1]
    _tb, rb_, pb_ = tb[2]
    r2_, p2_ = exact_rho({l: 100 * T2[l]["share_sink_at_1.4"] for l in TESTED})
    wt = sorted(share[l] for l in TESTED if GENO[l] == "WT")
    het = sorted(share[l] for l in TESTED if GENO[l] == "Het")
    hom = sorted(share[l] for l in TESTED if GENO[l] == "Hom")
    textcol(fig, y + 0.0, [
        ("The claim", "In WT mice a dentate spike's current sink stops just past its peak, in the middle molecular layer. In every "
                      "Het and Hom mouse it runs on into the outer molecular layer, where the lateral perforant path lands and "
                      "where hilar SST (HIPP) cells inhibit the granule cells' dendrites."),
        ("How to read it", "Depth is each recording's own: each blade folded onto one axis v from its granule-layer current "
                           "source (0) to its DS main sink (1); the outer layer is v 1.3 and up (amber). A DS's sink 'reaches' "
                           "v where its current first turns to zero or above on the outer side. b repeats the per-mouse share "
                           "on the Strict set and on variant B's own run; under each, ρ with its exact P over all 1,260 "
                           "relabelings of the nine mice. f: DS2 only, in the mice with a DS1/DS2 split (20 DS2 or more)."),
        ("What it shows", "DS whose sink reaches v 1.4: WT %s%%; Het %s%%; Hom %s%% (%s DS). Gene dose ρ %+.2f, exact P %s "
                          "(menu's test P %s); WT against Hom P %s. Strict set ρ %+.2f (P %s), variant B ρ %+.2f (P %s), round 2 "
                          "ρ %+.2f (P %s). %s. Inside DS2 alone the shift remains (f)."
                          % (" and ".join("%.0f" % v for v in wt), ", ".join("%.0f" % v for v in het),
                             ", ".join("%.0f" % v for v in hom), "{:,}".format(sum(T[l]["n"] for l in TESTED)), r0, pq(p0),
                             pq(t0["dose"]["p"]), pq(t0["WT_Hom"]["p"]), rs_, pq(ps_), rb_, pq(pb_), r2_, pq(p2_),
                             mixed_words(mi).replace("Mixed model", "Spike by spike, mixed model"))),
        ("Why it matters", "The outer molecular layer is the layer hilar SST cells gate, and KCNT1 gain of function quiets SST "
                           "interneurons. A dentate spike whose current spills into that layer is what a weaker SST shield would "
                           "let through: the poster's 'hilar inhibition gives way first', in the field."),
        ("Caveats", "Nine mice, two WT (m531, 10 DS, left out). The shift is a few tens of microns (under two contacts of the "
                    "H3), on each recording's own axis. Only one WT mouse has a DS1/DS2 split (m526), so f has no WT test."),
        ("To replicate", "The share of DS reaching v 1.4, per mouse. " + power_words(t0) + "."),
    ])
    F.save(fig, OUT, "%02d_story1_outer_layer" % num)
    return {"share": share, "t": t0, "rho": r0, "p": p0, "strict": (rs_, ps_), "B": (rb_, pb_), "round2": (r2_, p2_), "mixed": mi,
            "pooled": po, "ds2": ds2, "t_ds2": tf2}


def head_page(num, kicker, title, m531=True, key=True):
    G._PAGE[0] = num - 1
    fig, y = G.page(kicker, title)
    if not key:
        return fig, y + 0.1
    legend_mice(fig, 0.55, y, m531=m531)
    key_note(fig, 0.62, y + 0.2)
    return fig, y + 0.66


# ============================================================================================== story 2: power around the DS
def page_power(num):
    z = np.load(path("tf_round3.npz"))
    FR, TB = z["freqs"], z["tb"]
    E = evar()
    per = {b: {l: E["%s|%s_near" % (l, b)] for l in TESTED} for b, _k, _w in BANDS7}
    med = {b: {l: float(np.nanmedian(per[b][l])) for l in TESTED} for b, _k, _w in BANDS7}
    fig, y = head_page(num, "STORY 2 · POWER · THE DENTATE'S ANSWER TO EACH DENTATE SPIKE",
                       "After each dentate spike, WT and Het dentate gyri answer with a rise of fast activity (15–250 Hz); "
                       "in every Hom mouse the answer is gone", m531=False)
    # a: time-frequency maps
    F.letter(fig, 0.4, y + 0.08, "a", "Power around the DS against the 100 ms before it: a gamma burst follows each WT DS; none "
             "follows a Hom DS", width=5.2)
    keep = FR >= 20
    B_ = (TB >= -150) & (TB <= -50)
    maps = {}
    for g in GORD:
        Ms = []
        for l in TESTED:
            if GENO[l] == g:
                m = z[l + "|map"]
                Ms.append(m - m[:, B_].mean(axis=1, keepdims=True))
        Ms = np.array(Ms)
        maps[g] = np.median(Ms, axis=0) if len(Ms) > 2 else Ms.mean(axis=0)
    axs = []
    for k, g in enumerate(GORD):
        ax = F.axes_in(fig, 0.95 + k * 1.45, y + 0.5, 1.27, 1.05)
        im = ax.pcolormesh(TB, FR[keep], maps[g][keep], cmap="RdBu_r", vmin=-0.6, vmax=0.6, shading="nearest", rasterized=True)
        ax.add_patch(Rectangle((-50, FR[keep][0] * 0.95), 100, 300, color="#d9dce2", zorder=3, lw=0))
        ax.text(0, 160, "DS", ha="center", va="center", fontsize=5.6, color=F.SOFT, zorder=4)
        ax.set_yscale("log")
        ax.set_ylim(FR[keep][0] * 0.97, 255)
        ax.set_yticks([25, 50, 100, 200])
        ax.set_yticklabels(["25", "50", "100", "200"] if k == 0 else [])
        ax.minorticks_off()
        ax.set_xticks([-200, 0, 200])
        ax.set_xlabel("ms from the DS peak", fontsize=6.2)
        if k == 0:
            ax.set_ylabel("Frequency (Hz)")
        ax.set_title("%s (%d mice)" % (g, sum(GENO[l] == g for l in TESTED)), fontsize=6.5, color=G.GCOL[g], loc="left", pad=3,
                     weight="bold")
        for x0, x1 in ((-150, -50), (50, 150)):
            ax.plot([x0, x1], [FR[keep][0] * 1.0] * 2, color=F.INK, lw=2.0, solid_capstyle="butt", zorder=5, clip_on=False)
        axs.append(ax)
    cax = F.axes_in(fig, 5.32, y + 0.62, 0.07, 0.85)
    cb = fig.colorbar(im, cax=cax, ticks=[-0.5, 0, 0.5])
    cb.ax.set_yticklabels(["−0.5", "0", "+0.5"], fontsize=5.4)
    cb.outline.set_linewidth(0.4)
    cax.set_title("log2,\nover\nbefore", fontsize=5.2, color=F.SOFT, pad=3, loc="left")
    # b: band by band, every mouse
    yb = y + 1.95
    F.letter(fig, 0.4, yb + 0.08, "b", "Band by band (50–150 ms after over 150–50 ms before): only the fast bands fall with gene "
             "dose", width=5.2)
    bx = F.axes_in(fig, 0.95, yb + 0.48, 2.75, 1.25)
    bx.axhline(0, color=F.FAINT, lw=0.6)
    bands_p = []
    for i, (b, _k, wd) in enumerate(BANDS7):
        vals = med[b]
        r_, p_ = exact_rho(vals)
        bands_p.append((b, r_, p_))
        for g, off in zip(GORD, (-0.2, 0.0, 0.2)):
            ys = [vals[l] for l in TESTED if GENO[l] == g]
            bx.scatter(np.full(len(ys), i + off), ys, s=9, color=G.GCOL[g], edgecolor="white", lw=0.3, zorder=3)
        if p_ < 0.05:
            bx.text(i, 1.0, stars(p_), transform=bx.get_xaxis_transform(), ha="center", va="top", fontsize=6.6, color=F.INK)
    for g, off in zip(GORD, (-0.2, 0.0, 0.2)):
        mm = [np.mean([med[b][l] for l in TESTED if GENO[l] == g]) for b, _k, _w in BANDS7]
        bx.plot(np.arange(7) + off, mm, color=G.GCOL[g], lw=1.2, zorder=2)
    bx.set_xticks(range(7))
    bx.set_xticklabels([w for _b, _k, w in BANDS7], fontsize=5.9)
    bx.set_xlabel("Band (Hz; MUA 300–3000 Hz)")
    bx.set_ylabel("Power after over before\n(log2, each mouse's median DS)")
    bx.set_xlim(-0.5, 6.5)
    bx.set_title("stars: gene dose, exact P over the 1,260 relabelings", fontsize=5.3, color=F.SOFT, loc="right", pad=8)
    c1, tc1 = mouse_panel(fig, 4.25, yb + 0.6, 0.62, 1.13, med["b15"], "After over before (log2)", title="15–30 Hz", hollow=(),
                          names=False, ref=0.0, short=True)
    c2, tc2 = mouse_panel(fig, 5.05, yb + 0.6, 0.62, 1.13, med["g30"], "", title="30–60 Hz", hollow=(), names=False, ref=0.0,
                          short=True)
    for a_ in (c1, c2):
        a_.set_xticklabels(["WT", "Het", "Hom"], fontsize=5.3)
        for tl, g in zip(a_.get_xticklabels(), GORD):
            tl.set_color(G.GCOL[g])
        a_.texts[-1].set_y(-0.16)
    F.link_y(c1, c2)
    # c: spike-level, 30-60 Hz; a table of every band's mixed model
    yc = yb + 2.2
    F.letter(fig, 0.4, yc + 0.08, "c", "Spike by spike: the 30–60 Hz rise after each Hom DS is gone, with the mouse as a random "
             "effect too", width=2.95)
    cc = F.axes_in(fig, 0.95, yc + 0.5, 1.85, 1.25)
    po, mi = spike_panel(cc, per["g30"], "30–60 Hz after over before\n(log2, each DS)", clip=(-1.5, 1.5))
    cc.axhline(0, color=F.FAINT, lw=0.6, zorder=0)
    F.put(fig, 0.62, yc + 2.08, mixed_words(mi), 2.6, size=5.5, color=F.SOFT)
    F.put(fig, 3.35, yc + 0.42, "Every band, spike by spike (mixed model, mouse as a random effect)", 2.3, size=6.3, weight="bold")
    tab_y = yc + 0.72
    F.put(fig, 3.38, tab_y, "band", 0.7, size=5.7, color=F.SOFT, weight="bold")
    for j, hd in enumerate(("WT–Hom", "Het–Hom", "dose")):
        F.put(fig, 4.05 + j * 0.55, tab_y, hd, 0.6, size=5.7, color=F.SOFT, weight="bold")
    mix_all = {}
    for i, (b, _k, wd) in enumerate(BANDS7):
        mb = ES.mixed_number(ES.frame(per[b]))
        mix_all[b] = mb
        yy = tab_y + 0.17 * (i + 1)
        F.put(fig, 3.38, yy, wd + (" Hz" if b != "mua" else ""), 0.75, size=5.8)
        for j, kk in enumerate(("WT_Hom", "Het_Hom", "dose")):
            p_ = mb.get(kk, np.nan)
            F.put(fig, 4.05 + j * 0.55, yy, "%s %s" % (pq(p_), stars(p_)), 0.6, size=5.8,
                  weight="bold" if (p_ is not None and np.isfinite(p_) and p_ < 0.05) else "normal")
    # d: at every depth (the battery's family)
    yd = yc + 2.45
    F.letter(fig, 0.4, yd + 0.08, "d", "At every depth of the shank the after-over-before change leans down with gene dose in the "
             "fast bands", width=5.2)
    deps = [("shank", "whole shank"), ("u-1.5_-1.0", "u −1.5 to −1 (toward CA1)"), ("u-1.0_-0.5", "u −1 to −0.5"),
            ("u-0.5_+0.0", "u −0.5 to 0"), ("u+0.0_+0.5", "u 0 to 0.5"), ("u+0.5_+1.0", "u 0.5 to 1"),
            ("u+1.0_+1.5", "u 1 to 1.5")]
    RHO = np.full((len(deps), 7), np.nan)
    PP = np.full((len(deps), 7), np.nan)
    rows_all = []
    for i, (dk, _w) in enumerate(deps):
        for j, (_b, bk, _w2) in enumerate(BANDS7):
            v = avals("prepost_%s_near_%s" % (bk, dk))
            if v is None:
                continue
            x = np.array([v[l] for l in TESTED])
            if not np.isfinite(x).all():
                continue
            r_, p_, _n = exact_rows(x[None])
            RHO[i, j], PP[i, j] = r_[0], p_[0]
            rows_all.append((j, x))
    hx = F.axes_in(fig, 1.75, yd + 0.42, 2.1, 1.25)
    im2 = hx.imshow(RHO, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
    for i in range(RHO.shape[0]):
        for j in range(7):
            if np.isfinite(PP[i, j]) and PP[i, j] < 0.05:
                hx.text(j, i, "•", ha="center", va="center", fontsize=7, color="white")
    hx.set_xticks(range(7))
    hx.set_xticklabels([w for _b, _k, w in BANDS7], fontsize=5.5, rotation=0)
    hx.set_yticks(range(len(deps)))
    hx.set_yticklabels([w for _d, w in deps], fontsize=5.5)
    hx.tick_params(length=0)
    for s_ in hx.spines.values():
        s_.set_visible(False)
    cax2 = F.axes_in(fig, 3.95, yd + 0.55, 0.07, 0.95)
    cb2 = fig.colorbar(im2, cax=cax2, ticks=[-1, 0, 1])
    cb2.set_label("gene-dose ρ", fontsize=5.5)
    cb2.ax.tick_params(labelsize=5.5)
    cb2.outline.set_linewidth(0.4)
    fast = np.array([x for j, x in rows_all if j in (2, 3, 4, 5, 6)])
    slow = np.array([x for j, x in rows_all if j in (0, 1)])
    fm, fp, fneg, fn, _o, _p = family(fast)
    sm, sp, sneg, sn, _o2, _p2 = family(slow)
    F.put(fig, 4.35, yd + 0.5, "Fast bands (15–250 Hz and MUA): %d of %d negative, mean ρ %+.2f, family P %s (exact, the "
          "same relabelings for every measure).\n\nSlow bands (1–12 Hz): %d of %d negative, mean ρ %+.2f, family P %s.\n\nWhite dot: "
          "P < 0.05 at that depth and band. u: 0 upper-blade sink, 1 lower-blade sink." % (fneg, fn, fm, pq(fp), sneg, sn, sm, pq(sp)),
          1.45, size=5.6, color=F.INK)
    # the battery's own whole-shank measure, on the other sets
    bat = {}
    for bk in ("30-60", "15-30"):
        bat[bk] = [exact_rho(avals("prepost_%s_near_shank" % bk, es, wh)) for es, wh in
                   (("v6", "round3"), ("v8", "round3"), ("v6", "B"), ("v6", "round2"))]
    # the text column
    t30 = tc2
    g30v = med["g30"]
    textcol(fig, y + 0.0, [
        ("The claim", "In WT mice each dentate spike is followed, 50 to 150 ms later, by a rise of fast activity in the dentate: "
                      "beta, gamma and ripple-band power climb over the moments just before it. Het mice keep the rise; in "
                      "every Hom mouse it is gone, and fast power falls after the DS instead. Slow rhythms (1–12 Hz) do not "
                      "change."),
        ("How to read it", "Power analysis of the current (CSD) of every contact around every DS. a: time-frequency power "
                           "(Morlet wavelets, 20–250 Hz), each mouse against its own 150–50 ms before the DS, then the median "
                           "of the genotype's mice; gray: the DS itself; black bars: the before and after windows. b–c: the "
                           "battery's bands (Hilbert envelopes, whole shank), after over before for each DS, each mouse's "
                           "median; brackets, the menu's tests. d: the battery's own measure at each depth (u: 0 upper-blade "
                           "sink, 1 lower-blade sink)."),
        ("What it shows", "30–60 Hz after over before (log2): WT %s; Het %s; Hom %s. Gene dose ρ %+.2f, exact P %s; 15–30 Hz "
                          "ρ %+.2f, P %s; every Hom mouse is below every WT and Het mouse in both. Spike by spike (30–60 Hz), "
                          "%s. Across depths, the fast-band family P %s."
                          % (", ".join("%+.2f" % g30v[l] for l in TESTED if GENO[l] == "WT"),
                             ", ".join("%+.2f" % g30v[l] for l in TESTED if GENO[l] == "Het"),
                             ", ".join("%+.2f" % g30v[l] for l in TESTED if GENO[l] == "Hom"),
                             bands_p[3][1], pq(bands_p[3][2]), bands_p[2][1], pq(bands_p[2][2]),
                             mixed_words(mi).replace("Mixed model", "mixed model").replace("mixed model:", "mixed model"), pq(fp))),
        ("Why it matters", "Fast rhythms in the dentate are paced by inhibitory interneurons, PV basket cells first. A dentate "
                           "spike drives them; the burst of fast activity after it is their answer. KCNT1 gain of function "
                           "quiets interneurons: a Hom dentate that no longer answers its own dentate spikes is that, in the "
                           "field, and with Story 1 it is the poster's 'hilar inhibition gives way first'."),
        ("Caveats", "Two WT mice; Het sits with WT, so the step is at Hom. The battery's own whole-shank measure (log ratio "
                    "on each contact, then averaged) agrees for 30–60 Hz (ρ %+.2f, P %s; Strict %+.2f; variant B %+.2f) but is "
                    "weaker for 15–30 Hz (ρ %+.2f, P %s). In round 2, before the hand-sorted IEDs left the pool, m1603 rose "
                    "like a WT (ρ %+.2f, P %s). The 1–12 Hz rows of a are blurred by the DS itself and are not drawn."
                    % (bat["30-60"][0][0], pq(bat["30-60"][0][1]), bat["30-60"][1][0], bat["30-60"][2][0], bat["15-30"][0][0],
                       pq(bat["15-30"][0][1]), bat["30-60"][3][0], pq(bat["30-60"][3][1]))),
        ("To replicate", "30–60 Hz after over before, per mouse. " + power_words(t30) + "."),
    ])
    F.save(fig, OUT, "%02d_story2_power" % num)
    return {"bands": bands_p, "t_b15": tc1, "t_g30": tc2, "mixed_g30": mi, "pooled_g30": po, "mix_all": mix_all,
            "fast_family": (fm, fp, fneg, fn), "slow_family": (sm, sp, sneg, sn), "med": med, "battery": bat}


# ============================================================================================== story 3: PTEN's Root Canal numbers
def page_shape(num):
    d = rc_events()
    per = {f: {l: d[f][(d["wf"] == "halo") & (d["lab"] == l) & (d["kind"] == "DS")].astype(float) for l in LABS10}
           for f in ("hw", "hf", "amp")}
    med = {f: {l: float(np.nanmedian(v)) for l, v in per[f].items() if v.size} for f in per}
    fig, y = head_page(num, "STORY 3 · SHAPE · PTEN'S THREE ROOT CANAL NUMBERS",
                       "On the main event set KCNT1 dentate spikes get briefer with gene dose; PTEN's signal, fast power, does "
                       "not move; and as in PTEN, borderline events carry IED-like fast power")
    hw_checks = [exact_rho(hw_med(wh, wf)) for wh, wf in (("round3", "strict"), ("B", "halo"), ("round2", "halo"))]
    F.letter(fig, 0.4, y + 0.08, "a", "Half-width falls with gene dose; amplitude and fast power do not move", width=5.2)
    _a1, th = mouse_panel(fig, 0.95, y + 0.45, 1.15, 1.15, med["hw"], "DS half-width (ms)", title="Half-width")
    _a2, ta = mouse_panel(fig, 2.7, y + 0.45, 1.15, 1.15, med["amp"], "DS amplitude (µV)", title="Amplitude")
    _a3, tf = mouse_panel(fig, 4.4, y + 0.45, 1.15, 1.15, med["hf"], "Fast power at the DS\n(240–420 Hz, dB)",
                          title="Fast power (PTEN's signal)")
    yb = y + 2.07
    F.letter(fig, 0.4, yb + 0.08, "b", "The whole Hom distribution is briefer, not a few short events", width=2.9)
    b = F.axes_in(fig, 0.8, yb + 0.42, 2.2, 1.2)
    ecdf_groups(b, {l: per["hw"][l] for l in TESTED}, np.linspace(3, 18, 241), "DS half-width (ms)")
    F.letter(fig, 3.35, yb + 0.08, "c", "Spike by spike: Hom DS are briefer than WT and Het DS", width=2.4)
    c = F.axes_in(fig, 3.8, yb + 0.42, 1.75, 1.2)
    po, mi = spike_panel(c, {l: per["hw"][l] for l in TESTED}, "DS half-width (ms)", clip=(3, 18), logmodel=True)
    F.put(fig, 3.42, yb + 1.98, mixed_words(mi), 2.3, size=5.5, color=F.SOFT)
    # d: BT and IED-class events against the same mouse's DS (PTEN story 6)
    yd = yb + 2.4
    F.letter(fig, 0.4, yd + 0.08, "d", "As in PTEN: BTs carry 8 to 14 dB more fast power than the same mouse's DS, near its "
             "IED-class events", width=2.95)
    dd = F.axes_in(fig, 0.95, yd + 0.45, 1.9, 1.1)
    rows = []
    for l in TESTED:
        v = {k: d["hf"][(d["wf"] == "halo") & (d["lab"] == l) & (d["kind"] == k)].astype(float) for k in ("DS", "BT", "IED")}
        if v["BT"].size < 4:
            continue
        ys = [np.median(v["DS"]), np.median(v["BT"]), np.median(v["IED"]) if v["IED"].size else np.nan]
        rows.append((l, ys, v["BT"].size))
        dd.plot([0, 1], ys[:2], color=G.GCOL[GENO[l]], lw=0.9, zorder=2)
        if np.isfinite(ys[2]):
            dd.plot([1, 2], ys[1:], color=G.GCOL[GENO[l]], lw=0.9, ls=(0, (2, 1.5)), zorder=2)
        for k_, yv in enumerate(ys):
            if np.isfinite(yv):
                dd.scatter([k_], [yv], s=16, color=G.GCOL[GENO[l]], edgecolor="white", lw=0.4, zorder=3)
    dd.set_xticks([0, 1, 2])
    dd.set_xticklabels(["DS", "BT", "IED class"])
    for tl, col in zip(dd.get_xticklabels(), (G.KCOL["DS"], G.KCOL["BT"], G.KCOL["IED"])):
        tl.set_color(col)
    dd.set_xlim(-0.35, 2.3)
    dd.set_ylabel("Fast power, median\n(240–420 Hz, dB)")
    dd.tick_params(axis="x", length=0)
    gaps = [ys[1] - ys[0] for _l, ys, _n in rows]
    w_p = st.wilcoxon(gaps).pvalue if len(gaps) >= 5 else np.nan
    dd.text(0.0, -0.17, "BT − DS: %+.1f to %+.1f dB, %d of %d mice (paired Wilcoxon P %s)" % (
        min(gaps), max(gaps), sum(g_ > 0 for g_ in gaps), len(gaps), pq(w_p)), transform=dd.transAxes, fontsize=5.3, va="top")
    # e: outside the WT envelope and variant B's ladder
    F.letter(fig, 3.35, yd + 0.08, "e", "More Hom events fall outside the WT envelope, at any border", width=2.4)
    out_share = {}
    for l in TESTED:
        m = (d["wf"] == "strict") & (d["lab"] == l)
        out_share[l] = 100 * float(np.mean(d["kind"][m] != "DS"))
    e1, te = mouse_panel(fig, 3.75, yd + 0.45, 0.8, 1.1, out_share, "Events outside the WT\nDS border, Strict (%)", hollow=(),
                         dose=False)
    r_e, p_e = exact_under(e1, out_share, y=-0.17)
    for tl in e1.get_xticklabels():
        tl.set_fontsize(5.6)
    SW = json.load(open(path("sweep_B.json")))
    e2 = F.axes_in(fig, 4.95, yd + 0.45, 0.85, 1.1)
    ks = [r_["k"] for r_ in SW["rows"]]
    for g in GORD:
        e2.plot(ks, [100 * r_["geno"][g]["bt_share"] for r_ in SW["rows"]], color=G.GCOL[g], lw=1.3)
    e2.axvline(SW["chosen_k"], color=F.FAINT, lw=0.6, ls=":")
    e2.set_xlabel("IEDs in the border")
    e2.set_ylabel("BT share, pooled (%)")
    e2.set_xlim(max(ks), min(ks))
    # f: side by side with PTEN
    yf = yd + 2.08
    F.letter(fig, 0.4, yf + 0.08, "f", "Side by side with PTEN (same Root Canal numbers): PTEN's IED+ DS gain fast power, KCNT1's "
             "Hom DS lose width", width=5.2)
    import csv
    pt = list(csv.DictReader(open(os.path.join(ROOT, "..", "PTEN POSTER", "Menus, etc", "DS_Story_Menu_112326", "tables",
                                               "BT_IED_and_fast_power_per_mouse.csv"))))
    PG = (("CTL", "PTEN\ncontrol", F.C_CTL), ("IED-", "PTEN\nIED−", F.C_NEG), ("IED+", "PTEN\nIED+", F.C_POS))
    for k, (col_k, col_p, lab_y) in enumerate((("hf", "DS_fast_power_median_dB", "Fast power at the DS (dB)"),
                                               ("hw", "DS_half_width_median_ms", "DS half-width (ms)"))):
        ax = F.axes_in(fig, 0.95 + k * 2.45, yf + 0.35, 2.0, 0.95)
        rng = np.random.RandomState(5)
        xt, xl = [], []
        for i, (gk, word, colr) in enumerate(PG):
            v = [float(r_[col_p]) for r_ in pt if r_["group"] == gk and r_["mouse"] != "m7"]
            ax.scatter(i + (rng.rand(len(v)) - 0.5) * 0.3, v, s=14, color=colr, edgecolor="white", lw=0.4, zorder=3)
            ax.plot([i - 0.25, i + 0.25], [np.median(v)] * 2, color=F.INK, lw=1.1, zorder=2)
            xt.append(i)
            xl.append(word)
        for i, g in enumerate(GORD):
            v = [med[col_k][l] for l in TESTED if GENO[l] == g]
            ax.scatter(3.6 + i + (rng.rand(len(v)) - 0.5) * 0.3, v, s=14, color=G.GCOL[g], edgecolor="white", lw=0.4, zorder=3)
            ax.plot([3.6 + i - 0.25, 3.6 + i + 0.25], [np.median(v)] * 2, color=F.INK, lw=1.1, zorder=2)
            xt.append(3.6 + i)
            xl.append("KCNT1\n" + g)
        ax.axvline(3.05, color=F.GRID, lw=0.8)
        ax.set_xticks(xt)
        ax.set_xticklabels(xl, fontsize=5.4)
        ax.tick_params(axis="x", length=0)
        ax.set_ylabel(lab_y)
        ax.set_xlim(-0.5, 6.1)
    textcol(fig, y + 0.0, [
        ("The claim", "PTEN's three Root Canal numbers, on KCNT1: the dentate spike gets briefer with gene dose (Hom about "
                      "%.1f ms, WT %.1f), while its size and its fast power, the number that split PTEN's IED+ and IED− "
                      "mice, stay where WT's are. The events between DS and IED behave as in PTEN."
                      % (np.nanmedian([med["hw"][l] for l in TESTED if GENO[l] == "Hom"]),
                         np.nanmedian([med["hw"][l] for l in TESTED if GENO[l] == "WT"]))),
        ("How to read it", "Root Canal's numbers for every DS of the Halo workflow (round 3: PTEN's borders, the 87 hand-sorted "
                           "Hom IEDs out of the pool): half-width (ms), amplitude (10–150 Hz, µV), fast power (240–420 Hz in "
                           "the 33 ms around the event, dB over the same contact 150 ms earlier). m531 is drawn open. d: each "
                           "class's median in each mouse with 4 BTs or more. e: all events outside the WT DS border (Strict), "
                           "and variant B's sweep (pooled BT share as the border is drawn from fewer hand-sorted IEDs; "
                           "dotted: the 45 used). f: PTEN's numbers from its DS story menu (m7 left out)."),
        ("What it shows", "Half-width: gene dose ρ %+.2f, P %s; Het against Hom P %s; WT against Hom P %s. %s. Amplitude "
                          "(smallest P %s) and fast power (%s) do not follow genotype. BTs carry more fast power than the "
                          "same mouse's DS in %d of %d mice. Outside the WT envelope: ρ %+.2f, exact P %s."
                          % (th["dose"]["rho"], pq(th["dose"]["p"]), pq(th["Het_Hom"]["p"]), pq(th["WT_Hom"]["p"]),
                             mixed_words(mi).replace("Mixed model", "Spike by spike, mixed model"),
                             pq(min(ta[k]["p"] for k in ("dose", "WT_Hom", "Het_Hom", "WT_Het"))),
                             pq(min(tf[k]["p"] for k in ("dose", "WT_Hom", "Het_Hom", "WT_Het"))),
                             sum(g_ > 0 for g_ in gaps), len(gaps), r_e, pq(p_e))),
        ("Why it matters", "KCNT1 gain of function adds a sodium-activated potassium current that speeds repolarization; a "
                           "briefer field event is its expected trace. The contrast with PTEN is a finding of its own: PTEN's "
                           "DS gained fast power with IEDs; KCNT1's change shape and place (Story 1) instead."),
        ("Caveats", "A lead, not yet a result: on the Strict set, variant B and round 2 the trend leans the same way (ρ %+.2f, "
                    "%+.2f, %+.2f) but misses P 0.05. m531 (WT, left out for its 10 DS) has the briefest median DS of all "
                    "(%.1f ms). BT counts are small in WT (1 and 9). PTEN and KCNT1 are different cohorts and years."
                    % (hw_checks[0][0], hw_checks[1][0], hw_checks[2][0], med["hw"]["m531"])),
        ("To replicate", "DS half-width per mouse. " + power_words(th, "Het_Hom") + "."),
    ])
    F.save(fig, OUT, "%02d_story3_shape" % num)
    return {"hw": th, "amp": ta, "hf": tf, "mixed_hw": mi, "pooled_hw": po, "bt_gaps": gaps, "bt_p": w_p, "out": (r_e, p_e, te),
            "med": med, "hw_checks": hw_checks}


# ============================================================================================== how sure: checks and power analysis
def hw_med(which, wf="halo"):
    if which == "round2":
        if ("rc", "round2") not in _C:
            rc = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude_round2.pkl"), "rb"))["rc"]
            d = {k: np.asarray(rc[k]) for k in ("wf", "lab", "cls", "amp", "hf", "hw")}
            d["kind"] = np.array([KIND.get(str(c), "outside") for c in d["cls"]])
            d["wf"], d["lab"] = d["wf"].astype(str), d["lab"].astype(str)
            _C[("rc", "round2")] = d
    return rc_med("hw", wf=wf, which=which, labs=TESTED)


def out_share(which="round3"):
    if which == "round2":
        hw_med("round2")
    d = rc_events(which) if which != "round2" else _C[("rc", "round2")]
    return {l: 100 * float(np.mean(d["kind"][(d["wf"] == "strict") & (d["lab"] == l)] != "DS")) for l in TESTED}


FAST_DEPTHS = ["shank", "u-1.5_-1.0", "u-1.0_-0.5", "u-0.5_+0.0", "u+0.0_+0.5", "u+0.5_+1.0", "u+1.0_+1.5"]


def fast_family(es="v6", which="round3"):
    """The battery's fast-band family (15-30, 30-60, 60-100, 100-250 Hz and MUA, after over before, 50-150 ms, at the whole
    shank and six depths): mean rho, exact family P, how many negative."""
    X = []
    for bk in ("15-30", "30-60", "60-100", "100-250", "MUA"):
        for dk in FAST_DEPTHS:
            v = avals("prepost_%s_near_%s" % (bk, dk), es, which)
            if v is None:
                continue
            x = np.array([v[l] for l in TESTED])
            if np.isfinite(x).all():
                X.append(x)
    m, p, neg, n, _o, _p = family(np.array(X))
    return m, p, neg, n


def g30_spike_median(which="round3"):
    E = evar(which)
    return {l: float(np.nanmedian(E["%s|g30_near" % l])) for l in TESTED}


def page_sure(num, R):
    T3, _ = spill("v6")
    Ts, _ = spill("v8")
    Tb, _ = spill("v6", "B")
    T2, _ = spill("v9", "round2")
    o, p, s = R["oml"], R["power"], R["shape"]
    n_half = {"outer": n_for_power(g=o["t"]["WT_Hom"]["g"] / 2), "g30": n_for_power(g=p["t_g30"]["WT_Hom"]["g"] / 2),
              "hw": n_for_power(g=s["hw"]["Het_Hom"]["g"] / 2)}
    fig, y = head_page(num, "HOW SURE · THE CHECKS, AND A POWER ANALYSIS FOR THE NEXT BATCH",
                       "Story 1 holds on every event set, Story 2 on every set of round 3, Story 3 on the main set only; "
                       "%d mice a genotype would confirm all three at half this round's effect" % max(n_half.values()), m531=False,
                       key=False)
    # the checks: one row per story measure, one column per event set
    rows = [
        ("1 · Outer layer", "DS whose sink reaches v 1.4", [
            {l: T3[l]["share_sink_at_1.4"] for l in TESTED}, {l: Ts[l]["share_sink_at_1.4"] for l in TESTED},
            {l: Tb[l]["share_sink_at_1.4"] for l in TESTED}, {l: T2[l]["share_sink_at_1.4"] for l in TESTED}],
         o["mixed"], "rho"),
        ("2 · Power", "30–60 Hz after over before, the battery's measure", [
            avals("prepost_30-60_near_shank", "v6"), avals("prepost_30-60_near_shank", "v8"),
            avals("prepost_30-60_near_shank", "v6", "B"), avals("prepost_30-60_near_shank", "v6", "round2")],
         p["mixed_g30"], "rho"),
        ("2 · Power", "30–60 Hz after over before, each DS's (page 3)", [g30_spike_median("round3"), None, g30_spike_median("B"), None],
         p["mixed_g30"], "rho"),
        ("2 · Power", "Fast-band family, every depth (battery)", [("v6", "round3"), ("v8", "round3"), ("v6", "B"), ("v6", "round2")],
         None, "family"),
        ("3 · Shape", "DS half-width", [hw_med("round3"), hw_med("round3", "strict"), hw_med("B"), hw_med("round2")],
         s["mixed_hw"], "rho"),
        ("3 · Shape", "Events outside the WT DS border (Strict)", [out_share("round3"), None, None, out_share("round2")], None, "rho"),
    ]
    F.letter(fig, 0.4, y + 0.08, "a", "Every story's gene-dose trend on the four event sets, and spike by spike", width=5.2)
    cols = ("Halo set\n(main)", "Strict set", "Variant B\nborder", "Round 2\n(11-28)", "Spike level,\nmixed model")
    x0, xw = 1.9, 0.72
    ty = y + 0.45
    F.put(fig, 0.45, ty, "Story", 0.6, size=6.0, weight="bold", color=F.SOFT)
    F.put(fig, 1.0, ty, "Measure", 0.9, size=6.0, weight="bold", color=F.SOFT)
    for j, cn in enumerate(cols):
        F.put(fig, x0 + j * xw, ty, cn, xw - 0.04, size=6.0, weight="bold", color=F.SOFT)
    sure_rows = []
    for i, (story, meas, sets, mi, kind) in enumerate(rows):
        yy = ty + 0.36 + i * 0.36
        F.put(fig, 0.45, yy, story, 0.6, size=6.1, weight="bold")
        F.put(fig, 1.0, yy, meas, 0.88, size=5.8)
        got = []
        for j, v in enumerate(sets):
            if v is None:
                F.put(fig, x0 + j * xw, yy, "—", xw, size=6.0, color=F.FAINT)
                got.append((np.nan, np.nan))
                continue
            if kind == "family":
                m_, p_, neg, n_ = fast_family(*v)
                txt = "%d of %d neg.\nP %s %s" % (neg, n_, pq(p_), stars(p_))
                r_ = m_
            else:
                r_, p_ = exact_rho(v)
                txt = "ρ %+.2f\nP %s %s" % (r_, pq(p_), stars(p_))
            got.append((r_, p_))
            col = "#2171B5" if p_ < 0.05 else F.INK
            F.put(fig, x0 + j * xw, yy, txt, xw, size=5.9, color=col, weight="bold" if p_ < 0.05 else "normal", line=1.15)
        if mi:
            F.put(fig, x0 + 4 * xw, yy, "WT–Hom %s\ndose %s" % (pq(mi.get("WT_Hom")), pq(mi.get("dose"))), xw + 0.2, size=5.9,
                  color="#2171B5" if (mi.get("dose") or 1) < 0.05 else F.INK, line=1.15)
        else:
            F.put(fig, x0 + 4 * xw, yy, "—", xw, size=6.0, color=F.FAINT)
        sure_rows.append((story, meas, got, mi))
    F.put(fig, 0.45, ty + 0.36 * 7 + 0.02, "ρ: Spearman with gene dose over the nine mice, exact P over all 1,260 relabelings "
          "(blue: P < 0.05); family: 35 fast-band measures against the same relabelings. Strict = the Strict workflow's events; "
          "variant B = its own run, the border drawn from 45 of the hand-sorted IEDs (chosen on WT alone); round 2 = the 11-28 "
          "run (the 87 IEDs still in the pool, the earlier borders). Spike level: every DS, the mouse as a random effect.", 5.2,
          size=5.6, color=F.SOFT)
    # b: power curves
    yb = y + 3.4
    F.letter(fig, 0.4, yb + 0.08, "b", "Statistical power for the next batch: WT against Hom, at this round's effect and at "
             "half of it", width=5.2)
    ax = F.axes_in(fig, 0.95, yb + 0.48, 2.4, 1.55)
    ns = np.arange(3, 21)
    curves = [("Outer layer share", R["oml"]["t"]["WT_Hom"]["g"], "#a0522d"),
              ("30–60 Hz after / before", R["power"]["t_g30"]["WT_Hom"]["g"], "#2171B5"),
              ("DS half-width (Het–Hom)", R["shape"]["hw"]["Het_Hom"]["g"], "#6a3d9a")]
    ptab = []
    for nm, g, colr in curves:
        ax.plot(ns, power_curve(g / 2, ns), color=colr, lw=1.6, label="%s, g %+.1f" % (nm, g))
        ax.plot(ns, power_curve(g, ns), color=colr, lw=0.8, ls=(0, (2, 1.6)))
        ptab.append((nm, g, n_for_power(g=g), n_for_power(g=g / 2)))
    ax.axhline(0.8, color=F.FAINT, lw=0.7, ls=":")
    ax.text(20.3, 0.8, "80%", fontsize=5.5, color=F.SOFT, va="center")
    ax.set_xlim(3, 20)
    ax.set_ylim(0, 1.02)
    ax.set_xticks([4, 6, 8, 10, 12, 15, 20])
    ax.set_xlabel("Mice a genotype")
    ax.set_ylabel("Power (two-sided P < 0.05)")
    ax.legend(loc="lower right", fontsize=5.2, frameon=False, handlelength=1.4)
    ax.text(0.97, 0.3, "solid: half this round's effect\ndashed: this round's effect", transform=ax.transAxes, fontsize=5.3,
            color=F.SOFT, va="bottom", ha="right")
    tx = 3.75
    F.put(fig, tx, yb + 0.48, "Mice a genotype for 80% power", 1.9, size=6.3, weight="bold")
    F.put(fig, tx, yb + 0.72, "measure", 1.0, size=5.7, color=F.SOFT, weight="bold")
    F.put(fig, tx + 1.12, yb + 0.72, "this round", 0.5, size=5.7, color=F.SOFT, weight="bold")
    F.put(fig, tx + 1.62, yb + 0.72, "half", 0.4, size=5.7, color=F.SOFT, weight="bold")
    for i, (nm, g, n1, n2) in enumerate(ptab):
        yy = yb + 0.92 + i * 0.3
        F.put(fig, tx, yy, nm, 1.08, size=5.8)
        F.put(fig, tx + 1.12, yy, "%s" % n1, 0.45, size=5.9, weight="bold")
        F.put(fig, tx + 1.62, yy, "%s" % n2, 0.4, size=5.9, weight="bold")
    F.put(fig, tx, yb + 1.95, "Gene-dose trend (Spearman), mice in all at half the effect: outer layer %d, 30–60 Hz %d, "
          "half-width %d." % (n_for_power(rho=R["oml"]["t"]["dose"]["rho"] / 2), n_for_power(rho=R["power"]["t_g30"]["dose"]["rho"] / 2),
                              n_for_power(rho=R["shape"]["hw"]["dose"]["rho"] / 2)), 1.95, size=5.7, color=F.INK)
    # c: what did not hold, one line each
    yc = yb + 2.55
    F.letter(fig, 0.4, yc + 0.08, "c", "What did not hold (one line each)", width=5.2)
    sh = R["shape"]
    nulls = [
        "Fast power at the DS, PTEN's signal: WT 14.1 and 16.3 dB, Het 12.7 to 16.6, Hom 13.3 to 15.8 (smallest P %s)."
        % pq(min(sh["hf"][k]["p"] for k in ("dose", "WT_Hom", "Het_Hom", "WT_Het"))),
        "DS amplitude (smallest P %s), DS rate, and fast power for a standard sink (PTEN's 'output per input'): no genotype "
        "trend." % pq(min(sh["amp"][k]["p"] for k in ("dose", "WT_Hom", "Het_Hom", "WT_Het"))),
        "Slow rhythms around the DS (1–4 and 4–12 Hz after over before): no trend (family P %s)." % pq(R["power"]["slow_family"][1]),
        "Multi-unit firing after the DS: leans down with dose (ρ %+.2f, exact P %s) but not spike by spike (mixed model dose P %s)."
        % (R["power"]["bands"][6][1], pq(R["power"]["bands"][6][2]), pq(R["power"]["mix_all"]["mua"].get("dose"))),
        "The machine-learning battery did not tell genotypes apart beyond shuffled labels (round 2; not rerun for round 3).",
    ]
    yy = yc + 0.4
    for s_ in nulls:
        yy += F.put(fig, 0.6, yy, "·  " + s_, 5.0, size=6.2) + 0.06
    r2g = avals("prepost_30-60_near_shank", "v6", "round2")
    textcol(fig, y + 0.0, [
        ("How the checks were made", "Every story was found on round 3's Halo set and then read, unchanged, on the Strict "
                                     "set, on variant B's own run and on round 2. No border, window or measure was tuned on "
                                     "the outcome. Spike-level models put every DS in with its mouse as a random effect, so a "
                                     "busy mouse cannot carry a genotype alone."),
        ("What the checks say", "Story 1 holds everywhere (round 2 P 0.052). Story 2 holds on all three sets of round 3; in "
                                "round 2, before the hand-sorted IEDs left the pool, m1603 (Hom) rose like a WT mouse (%+.2f "
                                "against %+.2f this round). Story 3 leans the same way on every set (ρ −0.47 to −0.60) but "
                                "reaches P < 0.05 only on the main set and spike by spike: a lead, not yet a result."
                                % (r2g["m1603"], avals("prepost_30-60_near_shank")["m1603"])),
        ("Power, plainly", "With two WT mice, any WT effect size is uncertain and likely too large; plan on the half-effect "
                           "column. Rank tests need at least 4 mice a genotype to reach P < 0.05 at all."),
        ("A plan for the next batch", "One planned test a story, each by genotype in this round's direction: the share of DS "
                                      "reaching v 1.4 (Story 1), 30–60 Hz after over before (Story 2), DS half-width (Story "
                                      "3). At half this round's effect that needs %d, %d and %d mice a genotype; %d WT, %d Het "
                                      "and %d Hom cover all three." % (n_half["outer"], n_half["g30"], n_half["hw"],
                                                                        max(n_half.values()), max(n_half.values()),
                                                                        max(n_half.values()))),
        ("Caveats", "Power here uses the t test's normal model and one round's numbers; the true effect, the spread between "
                    "mice and new recordings' quality will all move it."),
    ])
    F.save(fig, OUT, "%02d_how_sure" % num)
    return {"rows": sure_rows, "power": ptab}


# ============================================================================================== page 1: the menu
def page_menu(num, R):
    G._PAGE[0] = num - 1
    fig, y = G.page("KCNT1 DS STORY MENU · ROUND 3 · 2026-11-29",
                    "KCNT1 dentate spikes: where the spike's current lands, what follows it, and its shape all change with "
                    "gene dose")
    o, p, s = R["oml"], R["power"], R["shape"]
    para = ("In KCNT1 (Y796H) gain-of-function mice the dentate spike changes with gene dose. Its current sink spills past the "
            "middle molecular layer into the outer molecular layer, the layer hilar SST cells guard (Story 1). The rise of fast "
            "activity that follows each spike in WT and Het dentate gyri, the interneurons' answer, is gone in Hom (Story 2, the "
            "power analysis). And on the main event set the spike gets briefer, while PTEN's signal, fast power at the DS, does "
            "not move (Story 3, a lead). Read together: the dentate's inhibitory shield gives way, the poster's conclusion, seen "
            "in the dentate spike itself.")
    y += F.put(fig, 0.5, y, para, 7.4, size=8.0) + 0.2
    menu = [
        ("2", "Story 1 · Place", "The sink spills into the outer molecular layer",
         "DS whose sink reaches v 1.4: WT 32–40%%, Het 61–91%%, Hom 82–96%%; gene dose ρ %+.2f, exact P %s; spike level P %s."
         % (o["rho"], pq(o["p"]), pq(o["mixed"].get("dose")))),
        ("3", "Story 2 · Power", "The fast answer to each DS is gone in Hom",
         "30–60 Hz after over before: every Hom mouse below every WT and Het mouse; ρ %+.2f, exact P %s; spike level P %s; "
         "fast-band family P %s." % (p["bands"][3][1], pq(p["bands"][3][2]), pq(p["mixed_g30"].get("dose")), pq(p["fast_family"][1]))),
        ("4", "Story 3 · Shape (a lead)", "Briefer DS on the main set; fast power unchanged; BTs as in PTEN",
         "Half-width Hom 7.5–8.9 ms against WT 9.2–10.5; ρ %+.2f, P %s; spike level P %s; the other event sets lean the same "
         "way but miss P 0.05. BTs carry 8–14 dB more fast power than DS in %d of %d mice."
         % (s["hw"]["dose"]["rho"], pq(s["hw"]["dose"]["p"]), pq(s["mixed_hw"].get("dose")), sum(g_ > 0 for g_ in s["bt_gaps"]),
            len(s["bt_gaps"]))),
        ("5", "How sure", "Checks on four event sets; a power analysis for the next batch",
         "Story 1 holds on all four event sets, Story 2 on all three of round 3, Story 3 on the main set only. At half this "
         "round's effect, about %d mice a genotype would confirm all three." % max(
             n_for_power(g=o["t"]["WT_Hom"]["g"] / 2), n_for_power(g=p["t_g30"]["WT_Hom"]["g"] / 2),
             n_for_power(g=s["hw"]["Het_Hom"]["g"] / 2))),
    ]
    F.put(fig, 0.5, y, "The menu", 7.4, size=9.5, weight="bold")
    y += 0.3
    for pg, kick, ttl, body in menu:
        F.put(fig, 0.5, y, pg, 0.3, size=9, weight="bold", color=G.GCOL["Hom"])
        F.put(fig, 0.85, y, kick.upper(), 2.0, size=6.5, weight="bold", color=G.GCOL["Hom"])
        y += 0.17
        y += F.put(fig, 0.85, y, ttl, 6.9, size=8.6, weight="bold") + 0.02
        y += F.put(fig, 0.85, y, body, 6.9, size=7.0, color=F.INK) + 0.16
    # at a glance: the three headline numbers, mouse by mouse
    y += 0.05
    F.put(fig, 0.5, y, "At a glance: one number a story, one dot a mouse", 7.4, size=9.5, weight="bold")
    legend_mice(fig, 0.55, y + 0.25, m531=False)
    yy = y + 0.85
    _a1, _t1 = mouse_panel(fig, 1.0, yy, 1.5, 1.45, o["share"], "DS whose sink reaches\nv 1.4 (%)", title="Story 1 · outer layer",
                           hollow=())
    _a2, _t2 = mouse_panel(fig, 3.55, yy, 1.5, 1.45, p["med"]["g30"], "30–60 Hz after over\nbefore (log2)",
                           title="Story 2 · the fast answer", hollow=(), ref=0.0)
    _a3, _t3 = mouse_panel(fig, 6.1, yy, 1.5, 1.45, {l: s["med"]["hw"][l] for l in TESTED}, "DS half-width (ms)",
                           title="Story 3 · shape", hollow=())
    y = yy + 2.0
    F.put(fig, 0.5, y, "How things were done", 7.4, size=9.5, weight="bold")
    y += 0.28
    how = [
        ("Mice", "10 KCNT1 Y796H mice, one baseline recording each: WT m1619, m526, m531; Het m1609, m576, m1606, m530; Hom "
                 "m1603, m306, m1604. m531 (10 DS) is left out of every test, so tests run on 2 WT, 4 Het and 3 Hom."),
        ("Events", "Round 3: Lock events through Root Canal with PTEN's borders (Halo and Strict workflows; WT BTs about 1%, as in "
                   "PTEN), the 87 hand-sorted Hom IEDs out of the pool, contacts 42 and 43 rebuilt from their neighbors, PTEN's "
                   "tight layers. The Halo set's DS are the main set; Strict, variant B (a KCNT1 border from 45 of the hand-sorted "
                   "IEDs, chosen on WT alone) and round 2 are the checks."),
        ("Depth", "Each recording's own: each blade folded onto v from its granule-layer source (0) to its DS main sink (1); "
                  "on the shank, u from the upper-blade sink (0) to the lower-blade sink (1)."),
        ("Power", "CSD band power around each DS (Hilbert envelopes in the battery's bands; Morlet wavelets from 20 to 250 Hz for "
                  "the maps), 50–150 ms after over 150–50 ms before the same DS."),
        ("Stats", "Mouse level: the menu's tests (the smallest P of Mann-Whitney exact, Welch t and Student t for pairs; Spearman "
                  "exact, Kendall and Pearson for gene dose), and Spearman with its exact P over all 1,260 relabelings of the "
                  "nine mice. Spike level: all spikes pooled (Mann-Whitney) and a mixed model with the mouse as a random effect. "
                  "No correction; effect sizes given. Exploratory."),
    ]
    for hd, body in how:
        F.put(fig, 0.5, y, hd, 0.8, size=7.0, weight="bold")
        y += F.put(fig, 1.3, y, body, 6.6, size=6.8) + 0.1
    F.save(fig, OUT, "%02d_menu" % num)


def merge():
    import glob
    import pymupdf
    out = pymupdf.open()
    for f_ in sorted(glob.glob(os.path.join(OUT, "0*.pdf"))):
        with pymupdf.open(f_) as d_:
            out.insert_pdf(d_)
    out.set_metadata({"title": "KCNT1 dentate spikes, round 3: a menu of stories", "subject": "KCNT1 DS story menu, 2026-11-29",
                      "author": "Barry Lab"})
    dest = os.path.join(ROOT, "story", "KCNT1_DS_Story_Menu_112926.pdf")
    out.save(dest, garbage=3, deflate=True)
    print(out.page_count, "pages ->", dest)


# ============================================================================================== main
if __name__ == "__main__":
    want = sys.argv[1:] or ["oml", "power", "shape", "sure", "menu", "merge"]
    os.makedirs(OUT, exist_ok=True)
    res = {}
    rp = os.path.join(OUT, "results.pkl")
    if os.path.isfile(rp):
        res.update(pickle.load(open(rp, "rb")))
    if "oml" in want:
        res["oml"] = page_oml(2)
    if "power" in want:
        res["power"] = page_power(3)
    if "shape" in want:
        res["shape"] = page_shape(4)
    if "sure" in want:
        res["sure"] = page_sure(5, res)
    pickle.dump(res, open(rp, "wb"))
    if "menu" in want:
        page_menu(1, res)
    if "merge" in want:
        merge()
    print({k: list(v.keys()) for k, v in res.items()})
