"""KCNT1 DS story menu on the TIGHT KCNT1 IED BORDER (2026-11-29), in the PTEN DS story menu's page style (figlib / kfig): a claim
for a title, panel headings that state the finding (worded from the numbers, so a heading never says more than its panel), axes
that read on their own, a text column, and on every story mouse-level brackets and the spike-level test.

The events (the user's rules, 2026-11-29): every event of the pool read with contacts 42 and 43 rebuilt, Root Canal's numbers
included; no IED taken out of the pool. The Tight border: an IED border (Snap hull, 5% grace) around the 30 hand-sorted Hom IEDs
farthest from the WT DS, applied to every event with the Halo rule; its DS are the main set. The other three borders (Direct PTEN,
Curated KCNT1 from all 87, Optimized search) are the checks. The layers are set once per recording (on the Direct PTEN border's DS)
and held for every border.

Spike level is the main test (the user: "because of the limited sample size, spike level is the main story, and if the mouse level
holds up that's an added bonus"): every DS with its mouse as a random effect. Mouse level: the menu's tests and Spearman with gene
dose, exact P over all 1,260 relabelings of the nine tested mice.

Light: reads small files made on the VACC (story/data/b4, through code/b4/b4data.py).

  python kstory_tight.py [pages: menu oml power shape sure merge]   -> story/menu_tight/<nn>_<name>.png / .pdf and
                                                                       story/KCNT1_DS_Story_Menu_Tight_112926.pdf
"""
import csv
import math
import os
import pickle
import re
import sys
import warnings

import matplotlib.axes
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Rectangle
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(HERE, "..", "menus"))
sys.path.insert(0, os.path.join(HERE, "..", "vacc"))
sys.path.insert(0, os.path.join(HERE, "..", "b4"))
sys.path.insert(0, HERE)
os.environ.setdefault("KBAT", os.path.join(HERE, "..", "battery"))
os.environ.setdefault("KMICE", os.path.join(HERE, "..", "kmice.json"))
import figlib as F  # noqa: E402
import kfig as G  # noqa: E402
import kstats as K  # noqa: E402
import evstats as ES  # noqa: E402
import b4data as BD  # noqa: E402

# the bars-fixed edition (2026-11-29, evening): every bar a comparison interval of its own panel's test; the earlier edition
# (95% CIs, menu_tight/ and KCNT1_DS_Story_Menu_Tight_112926.pdf) is kept as it was
OUT = os.environ.get("KSTORY_OUT", os.path.join(ROOT, "story", "menu_tight_bars_fixed"))
PDF = os.path.join(ROOT, "story", "KCNT1_DS_Story_Menu_Tight_bars_fixed_112926.pdf")
MAIN = "tight"
CHECKS = ("pten", "curated", "optimized")
SHORT = {"tight": "Tight KCNT1", "pten": "Direct PTEN", "curated": "Curated KCNT1", "optimized": "Optimized search"}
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
G.FOOT = ("KCNT1 dentate spikes · preliminary exploration · 9 mice (2 WT, 4 Het, 3 Hom) · Tight KCNT1 IED border · "
          "P values uncorrected · 2026-11-29")
DEPTH = "Depth (0 = granule cell layer,\n1 = the DS's main sink)"
BANDS7 = [("d14", "1–4"), ("th", "4–12"), ("b15", "15–30"), ("g30", "30–60"), ("g60", "60–100"), ("rip", "100–250"), ("mua", "MUA")]
warnings.filterwarnings("ignore")

# A true minus sign in every number the pages write (a hyphen before a digit, not inside a word or a date)
_MINUS = re.compile(r"(?<![\w.])-(?=\d)")


def um(s):
    return _MINUS.sub("−", s) if isinstance(s, str) else s


_put0, _letter0, _text0 = F.put, F.letter, matplotlib.axes.Axes.text
F.put = lambda fig, x, y, text, *a, **k: _put0(fig, x, y, um(text), *a, **k)
matplotlib.axes.Axes.text = lambda self, x, y, s, *a, **k: _text0(self, x, y, um(s), *a, **k)


def _letter_top(fig, x, y, s, title="", width=5.15, size=7.5):
    """figlib's panel heading, anchored at its TOP (figlib grows extra lines upward, into whatever sits above): y is where the
    first line starts, so a heading never runs into the panel or the key above it, whatever its length."""
    n = len(F.wrap_measured(um(title), (width - 0.16) * 72.0, size)) if title else 1
    return _letter0(fig, x, y + n * size * 1.22 / 72.0, s, um(title), width=width, size=size)


F.letter = _letter_top

# BREATHING ROOM (2026-11-29, the user: "a lot of them are squished"): the page is 15% taller and every position below the
# header is spread by the same 15%, while panels keep their sizes, so every gap between headings, panels and notes grows.
PAGE_H, Y0, KSP = 12.65, 1.6, 1.15


def SY(y):
    return y if y <= Y0 else Y0 + (y - Y0) * KSP


_axes_in0, _put1, _letter1 = F.axes_in, F.put, F.letter
F.axes_in = lambda fig, x, y, w, h, **kw: _axes_in0(fig, x, SY(y), w, h, **kw)
F.put = lambda fig, x, y, text, *a, **k: _put1(fig, x, SY(y), text, *a, **k)
F.letter = lambda fig, x, y, s, title="", *a, **k: _letter1(fig, x, SY(y), s, title, *a, **k)


def _page_tall(kicker, title=None, asked=None, results=None):
    fig = F.plt.figure(figsize=(8.5, PAGE_H))
    G._PAGE[0] += 1
    _put1(fig, 0.5, 0.42, kicker, 7.5, size=7, color=G.GCOL["Hom"], weight="bold")
    y = 0.62
    if title:
        y += _put1(fig, 0.5, y, title, 7.5, size=12.5, weight="bold") + 0.04
    fig.text(1 - 0.5 / 8.5, 0.28 / PAGE_H, "%d" % G._PAGE[0], fontsize=6.5, color=F.FAINT, ha="right", va="bottom")
    fig.text(0.5 / 8.5, 0.28 / PAGE_H, G.FOOT, fontsize=6.5, color=F.FAINT, ha="left", va="bottom")
    return fig, y + 0.16


G.page = _page_tall


# ============================================================================================== statistics helpers
def mtests(values):
    """The menu's tests on one number per mouse (m531 out): the smallest P of the applicable tests (kstats)."""
    v = {l: float(values[l]) for l in TESTED if l in values and np.isfinite(values[l])}
    return K.run(v, GENO, {l: ES.DOSE[GENO[l]] for l in v}, SEX)


_DR = None


def _dr():
    global _DR
    if _DR is None:
        import perm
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
    x = np.array([values.get(l, np.nan) for l in TESTED], float)
    if not np.isfinite(x).all():
        return np.nan, np.nan
    r, p, _n = exact_rows(x[None])
    return float(r[0]), float(p[0])


def family(X):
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


def _mixed_fit(df, f):
    """A random intercept per mouse (REML). statsmodels' default optimizer can stop on the boundary (the mice's variance at 0,
    every P near 1); so each of four optimizers is tried and the converged fit with the highest likelihood and a mouse variance
    above zero is kept. Only if none converges is a Gaussian GEE (exchangeable within mouse) used, and that is said."""
    import statsmodels.api as sm
    import statsmodels.formula.api as smf
    best = None
    for method in ("lbfgs", "bfgs", "powell", "nm"):
        try:
            m = smf.mixedlm(f, df, groups=df["mouse"]).fit(reml=True, method=method, maxiter=4000)
        except Exception:                                  # noqa: BLE001
            continue
        ok = m.converged and np.all(np.isfinite(m.pvalues.values[:-1])) and float(m.cov_re.iloc[0, 0]) > 1e-10
        if ok and (best is None or m.llf > best.llf):
            best = m
    if best is not None:
        return best, "mixed"
    g = smf.gee(f, "mouse", df, family=sm.families.Gaussian(), cov_struct=sm.cov_struct.Exchangeable()).fit()
    return g, "gee"


def tp(z, df_):
    """Two-sided P of a Wald statistic against t with the between-mouse degrees of freedom. Genotype is a property of the
    mouse, so its tests have (mice - fixed effects) degrees of freedom, not thousands: 6 for the three genotypes over nine
    mice, 7 for the dose slope. statsmodels' normal-z P values are far too small with nine mice."""
    return float(2 * st.t.sf(abs(z), max(1, df_)))


def pair_tests(b, V, df_):
    """The three genotype pairs from ONE fit's genotype means b (WT, Het, Hom) and their covariance V: Wald t with df_."""
    out = {}
    for a, c in ES.PAIRS:
        ia, ic = GORD.index(a), GORD.index(c)
        se = float(np.sqrt(V[ia, ia] + V[ic, ic] - 2.0 * V[ia, ic]))
        out[a + "_" + c] = tp((b[ic] - b[ia]) / se, df_)
    return out


def comparison_intervals(b, V, df_):
    """COMPARISON INTERVALS (the bars of every genotype panel; Goldstein & Healy 1995; Afshartous & Preston 2010 for dependent
    estimates): each genotype's mean +- q * w_g, with q the t quantile of the pair tests and the w chosen so that w_a + w_b
    equals the standard error of the a-b difference for all three pairs at once (three pairs, three unknowns: solved exactly).
    So two bars fail to overlap exactly when that pair's test gives P < 0.05: the bars and the brackets can never disagree.
    They are narrower than 95% intervals of each mean, which can overlap even when two means differ. Returns {g: (lo, hi)} on
    the model's scale and whether the exact solution held (it fails only if one pair's SE exceeds the other two's sum)."""
    q = st.t.ppf(0.975, max(1, df_))
    se = {}
    for a, c in ES.PAIRS:
        ia, ic = GORD.index(a), GORD.index(c)
        se[(a, c)] = float(np.sqrt(V[ia, ia] + V[ic, ic] - 2.0 * V[ia, ic]))
    s_wh, s_wo, s_ho = se[("WT", "Het")], se[("WT", "Hom")], se[("Het", "Hom")]
    w = {"WT": (s_wh + s_wo - s_ho) / 2.0, "Het": (s_wh + s_ho - s_wo) / 2.0, "Hom": (s_wo + s_ho - s_wh) / 2.0}
    exact = all(v > 0 for v in w.values())
    if not exact:                                         # never seen here; a safe fallback, flagged in the audit
        w = {g: float(np.sqrt(V[i, i]) / np.sqrt(2.0)) for i, g in enumerate(GORD)}
    return {g: (b[i] - q * w[g], b[i] + q * w[g]) for i, g in enumerate(GORD)}, exact


def mixed_number(df):
    """The spike-level tests. ONE fit of the genotype means (value ~ 0 + genotype, a random intercept per mouse) gives all
    three pair tests and the bars (comparison_intervals), so they come from the same numbers; a second fit gives the gene-dose
    slope. Degrees of freedom: mice minus fixed effects (tp)."""
    out = {}
    nm_ = df["mouse"].nunique()
    try:
        m, k1 = _mixed_fit(df, "value ~ 0 + C(geno)")
        nms = [[n for n in m.params.index if "[%s]" % g in n][0] for g in GORD]
        b = np.array([float(m.params[n]) for n in nms])
        V = np.asarray(m.cov_params().loc[nms, nms], float)
        out.update(pair_tests(b, V, nm_ - 3))
        out["_cell"] = {"b": b, "V": V, "df": nm_ - 3}
        d, k3 = _mixed_fit(df, "value ~ dose")
        nm = [n for n in d.params.index if n == "dose"][0]
        out["dose"] = tp(float(d.params[nm]) / float(d.bse[nm]), nm_ - 2)
        out["model"] = "/".join(sorted({k1, k3}))
    except Exception as exc:                               # noqa: BLE001
        out["error"] = str(exc)
    return out


def mixed_number_tc(df):
    """The previous version's pair tests (two treatment-coded fits), kept ONLY for the audit that shows no star moved."""
    out = {}
    nm_ = df["mouse"].nunique()

    def pv(m, key, k):
        nm = [n for n in m.params.index if key in n][0]
        return tp(float(m.params[nm]) / float(m.bse[nm]), nm_ - k)
    m, _k1 = _mixed_fit(df, "value ~ C(geno, Treatment('WT'))")
    out["WT_Het"], out["WT_Hom"] = pv(m, "T.Het", 3), pv(m, "T.Hom", 3)
    m2, _k2 = _mixed_fit(df, "value ~ C(geno, Treatment('Het'))")
    out["Het_Hom"] = pv(m2, "T.Hom", 3)
    return out


def mixed(per_mouse, log=False):
    df = ES.frame(per_mouse)
    if log:
        df = df[df.value > 0].copy()
        df["value"] = np.log(df["value"])
    mi = mixed_number(df)
    mi["log"] = log
    return mi


def gee_used(mi):
    return "gee" in str(mi.get("model", ""))


def mixed_words(mi, lead="Mixed model (mouse as a random effect)"):
    w = lead + (", on the log" if mi.get("log") else "") + (" †" if gee_used(mi) else "")
    return "%s: gene dose P %s; WT–Het P %s, WT–Hom P %s, Het–Hom P %s" % (
        w, pq(mi.get("dose")), pq(mi.get("WT_Het")), pq(mi.get("WT_Hom")), pq(mi.get("Het_Hom")))


def pairs_words(mi, what):
    """A heading's clause from the mixed model's pairs, worded as the data say."""
    P = {k: mi.get(k, np.nan) for k in ("WT_Het", "WT_Hom", "Het_Hom")}
    s = {k: (P[k] is not None and np.isfinite(P[k]) and P[k] < 0.05) for k in P}
    if s["WT_Het"] and s["WT_Hom"]:
        a = "WT differs from Het (P %s) and from Hom (P %s)" % (pq(P["WT_Het"]), pq(P["WT_Hom"]))
    elif s["WT_Hom"]:
        a = "WT differs from Hom (P %s), not from Het (P %s)" % (pq(P["WT_Hom"]), pq(P["WT_Het"]))
    elif s["WT_Het"]:
        a = "WT differs from Het (P %s), not from Hom (P %s)" % (pq(P["WT_Het"]), pq(P["WT_Hom"]))
    else:
        a = "WT differs from neither mutant (P %s, %s)" % (pq(P["WT_Het"]), pq(P["WT_Hom"]))
    b = ("Het differs from Hom (P %s)" if s["Het_Hom"] else "Het and Hom do not differ (P %s)") % pq(P["Het_Hom"])
    return "%s %s; %s" % (what, a, b)


_BS = {}


def border_stats(b):
    """Every story's two tests on border b, computed here the same way as on the main pages."""
    if b in _BS:
        return _BS[b]
    T, _V = BD.spill(b)
    E = BD.evar(b)
    d = BD.rc(b)
    out = {}
    share = {l: 100 * T[l]["share_sink_at_1.4"] for l in TESTED}
    r_, p_ = exact_rho(share)
    out["s1"] = {"rho": r_, "p": p_, "mixed": mixed({l: T[l]["reach_all"] for l in TESTED})}
    for k, band in (("s2", "g30"), ("s2_b15", "b15")):
        per = {l: E["%s|%s_near" % (l, band)] for l in TESTED}
        r_, p_ = exact_rho({l: float(np.nanmedian(v)) for l, v in per.items()})
        out[k] = {"rho": r_, "p": p_, "mixed": mixed(per)}
    per = {l: d["hw"][(d["lab"] == l) & (d["kind"] == "DS")] for l in TESTED}
    r_, p_ = exact_rho({l: float(np.nanmedian(v)) for l, v in per.items()})
    out["s3"] = {"rho": r_, "p": p_, "mixed": mixed(per, log=True)}
    cl = BD.borders()["borders"][BD.KEYS[b]]["tally"]["geno"]
    out["classes"] = {g: {"bt": 100 * cl[g]["bt_share"], "ied": 100 * cl[g]["ied_share"]} for g in GORD}
    _BS[b] = out
    return out


def check_words(k):
    """'Direct PTEN ρ +0.75 (spike P 0.0008), ...' for one story measure on the three check borders."""
    out = []
    for b in CHECKS:
        s = border_stats(b)[k]
        out.append("%s ρ %+.2f (spike P %s)" % (SHORT[b], s["rho"], pq(s["mixed"].get("dose"))))
    return "; ".join(out)


# ============================================================================================== drawing helpers
def textcol(fig, y, blocks, x=TX, w=TW, size=6.45):
    for head, body in blocks:
        if head:
            y += F.put(fig, x, y, head, w, size=7.2, weight="bold") + 0.03
        y += F.put(fig, x, y, body, w, size=size, color=F.INK) + 0.12
    return y


def legend_mice(fig, x, y, m531=False):
    W, H = fig.get_size_inches()
    hs = [Line2D([], [], ls="", marker="o", ms=4.6, mfc=G.GCOL[g], mec="white",
                 label={"WT": "WT (2 mice)", "Het": "Het (4 mice)", "Hom": "Hom (3 mice)"}[g]) for g in GORD]
    hs.append(Line2D([], [], ls="", marker="D", ms=3.8, mfc=F.SOFT, mec="white", label="genotype mean, comparison interval"))
    fig.legend(handles=hs, loc="upper left", bbox_to_anchor=(x / W, 1 - SY(y) / H), ncol=len(hs), frameon=False, fontsize=6.3,
               handletextpad=0.3, columnspacing=1.1)


def key_note(fig, x, y):
    F.put(fig, x, y, "KCNT1 Y796H mice: WT, Het (one copy), Hom (two). Dots: one per mouse. Diamond: the genotype's mean from a "
                     "mixed model of every DS with the mouse as a random effect, the main test; whiskers: its comparison "
                     "intervals, which do not overlap exactly when the bracket's test gives P < 0.05 (* < 0.05, ** < 0.01, "
                     "*** < 0.001). Under each panel, the gene-dose trend: 'spikes P' from that model, 'mice ρ' Spearman over "
                     "the nine mice with its exact P.", 5.4, size=5.8, color=F.SOFT)


def mouse_panel(fig, x, y, w, h, values, ylabel, title=None, hollow=("m531",), log=False, dose=True, names=True, ref=None,
                short=False):
    """kfig's genotype dots with the menu's pair brackets; under it, the gene-dose trend as Spearman ρ with its exact P over all
    1,260 relabelings (the one gene-dose test every page uses)."""
    ax = F.axes_in(fig, x, y, w, h)
    t = mtests(values)
    G.geno_dots(ax, {l: v for l, v in values.items() if np.isfinite(v)}, t=t, ylabel=ylabel, hollow=hollow, log=log, names=names,
                ref=ref)
    if dose:
        r_, p_ = exact_rho(values)
        ax.text(0.0, -0.1 if short else -0.13, ("ρ %+.2f, P %s" if short else "gene dose ρ %+.2f, exact P %s") % (r_, pq(p_)),
                transform=ax.transAxes, fontsize=5.3, va="top")
    if title:
        ax.set_title(title, fontsize=6.3, loc="left", color=F.INK, pad=4)
    return ax, t


def exact_under(ax, values, y=-0.1):
    r_, p_ = exact_rho(values)
    ax.text(0.0, y, "ρ %+.2f, P %s exact" % (r_, pq(p_)), transform=ax.transAxes, fontsize=5.3, va="top")
    return r_, p_


AUDIT = []
CUR = {"page": ""}


def audit_bars(name, est, mi, old=None, groups=GORD, pairs=None):
    """One line of the bar audit: for every pair, do the two bars overlap, is the pair's P < 0.05, and do the two agree (they
    must: no overlap exactly when P < 0.05); and the star the previous version gave the same pair (it must not move)."""
    pairs = pairs or [(a + "_" + b, a, b) for a, b in ES.PAIRS]
    rows = []
    for key, a, b in pairs:
        p = mi.get(key)
        sep = est[a][2] < est[b][1] or est[b][2] < est[a][1]
        sig = p is not None and np.isfinite(p) and p < 0.05
        po = None if old is None else old.get(key)
        rows.append({"pair": key, "P": p, "separate": bool(sep), "agree": bool(sep == sig), "P_before": po,
                     "star": stars(p) if sig else "", "star_before": (stars(po) if po is not None and po < 0.05 else "")
                     if po is not None else None})
    AUDIT.append({"page": CUR["page"], "panel": name, "exact": bool(mi.get("_exact", True)), "rows": rows,
                  "bars": {g: [round(float(v), 4) for v in est[g]] for g in groups}})


def write_audit(path):
    lines, bad, moved = [], 0, 0
    for a in AUDIT:
        lines.append("%s | %s%s" % (a["page"], a["panel"], "" if a["exact"] else "   [fallback bars, not exact]"))
        lines.append("    bars (mean, low, high): " + "; ".join("%s %s" % (g, v) for g, v in a["bars"].items()))
        for r in a["rows"]:
            mv = r["star_before"] is not None and r["star_before"] != r["star"]
            bad += not r["agree"]
            moved += mv
            lines.append("    %-12s P %-9s %-4s bars %-9s %s%s" % (
                r["pair"], pq(r["P"]), r["star"] or "n.s.", "apart" if r["separate"] else "overlap",
                "OK" if r["agree"] else "DISAGREE",
                ("   (star before: %s, P %s)" % (r["star_before"] or "n.s.", pq(r["P_before"]))) if mv else ""))
    head = ("BAR AUDIT: %d panels, %d pairs; bars and brackets disagree on %d; stars that moved since the last version: %d"
            % (len(AUDIT), sum(len(a["rows"]) for a in AUDIT), bad, moved))
    open(path, "w", encoding="utf-8").write(head + "\n\n" + "\n".join(lines) + "\n")
    print(head)
    return bad, moved


def cell_bars(mi, back=None, scale=1.0):
    """{g: (mean, lo, hi)} on the display scale: the genotype means and their comparison intervals from a model's one fit
    (mi["_cell"]); back maps the model's scale to the display's (np.exp for a model on the log, the logistic for a binomial)."""
    c = mi["_cell"]
    iv, exact = comparison_intervals(c["b"], c["V"], c["df"])
    f = back if back is not None else (lambda v: v)
    out = {g: (scale * float(f(c["b"][i])), scale * float(f(iv[g][0])), scale * float(f(iv[g][1]))) for i, g in enumerate(GORD)}
    mi["_exact"] = exact
    return out


_XG, _WG = np.polynomial.hermite_e.hermegauss(40)
_WG = _WG / _WG.sum()


def glmm_binom(per_mouse):
    """A binomial mixed model for a yes / no per DS (logit link, a random intercept per mouse; the likelihood integrated over the
    mouse effect by ADAPTIVE 40-point Gauss-Hermite quadrature, each mouse's nodes centred and scaled on its own posterior, as a
    mouse with hundreds of DS has a needle-sharp likelihood that fixed nodes miss; Wald tests from the numerical Hessian, t
    with mice - 3 degrees of freedom). Returns the genotype estimates (% for a typical mouse, with comparison intervals made on
    the logit scale, so always inside 0-100) and P values in mixed_number's shape."""
    from scipy import optimize
    labs = [l for l in TESTED if l in per_mouse and len(per_mouse[l])]
    k = np.array([float(np.sum(per_mouse[l])) for l in labs])
    n = np.array([float(len(per_mouse[l])) for l in labs])
    gi = np.array([GORD.index(GENO[l]) for l in labs])
    dose = np.array([ES.DOSE[GENO[l]] for l in labs], float)
    ph = (k + 0.5) / (n + 1.0)
    info = n * ph * (1 - ph)
    lg = np.log(ph / (1 - ph))

    def nll(th, X):
        eta = X @ th[:-1]
        s = np.exp(th[-1])
        prec = info + 1.0 / s ** 2
        mu = (info * lg + eta / s ** 2) / prec
        tau = 1.0 / np.sqrt(prec)
        u = mu[:, None] + tau[:, None] * _XG[None, :]
        ll = (-k[:, None] * np.logaddexp(0, -u) - (n - k)[:, None] * np.logaddexp(0, u) - 0.5 * ((u - eta[:, None]) / s) ** 2
              - np.log(s) + 0.5 * _XG[None, :] ** 2 + np.log(tau)[:, None])
        m = ll.max(axis=1, keepdims=True)
        return -float(np.sum(m[:, 0] + np.log((np.exp(ll - m) * _WG[None, :]).sum(axis=1))))

    def fit(X):
        x0 = np.zeros(X.shape[1] + 1)
        x0[-1] = np.log(0.5)
        r = optimize.minimize(nll, x0, args=(X,), method="BFGS", options={"gtol": 1e-7, "maxiter": 2000})
        r = optimize.minimize(nll, r.x, args=(X,), method="Nelder-Mead", options={"xatol": 1e-8, "fatol": 1e-10, "maxiter": 20000})
        th, p_ = r.x, r.x.size
        h = 1e-4
        H = np.zeros((p_, p_))
        for a in range(p_):
            for b in range(a, p_):
                ea, eb = np.eye(p_)[a] * h, np.eye(p_)[b] * h
                H[a, b] = H[b, a] = (nll(th + ea + eb, X) - nll(th + ea - eb, X) - nll(th - ea + eb, X) + nll(th - ea - eb, X)) / (4 * h * h)
        return th, np.linalg.inv(H)

    X3 = np.eye(3)[gi]
    th, cov = fit(X3)
    mi = {"model": "glmm"}
    b, V = th[:3].copy(), cov[:3, :3].copy()
    mi.update(pair_tests(b, V, len(labs) - 3))
    mi["_cell"] = {"b": b, "V": V, "df": len(labs) - 3}
    thd, covd = fit(np.column_stack([np.ones(len(labs)), dose]))
    mi["dose"] = tp(thd[1] / np.sqrt(covd[1, 1]), len(labs) - 2)
    est = cell_bars(mi, back=lambda x: 1.0 / (1.0 + np.exp(-x)), scale=100.0)
    return est, mi


def _bracket_rows(ax, items, lo, hi, fs=6.6, bottom_pad=0.06):
    """Pair brackets above the data, items = [(x0, x1, P)], drawn only where P < 0.05. Laid out in PHYSICAL units so they can
    never touch: each row is as tall as its stars plus a gap whatever the data range, and the y limits are set here to make the
    room. Rows are assigned greedily, shortest span lowest: a bracket shares a row only with brackets it does not overlap
    sideways; brackets in lower rows are inset at their ends, so two ticks never share a line."""
    sig = sorted([(min(a, b), max(a, b), p) for a, b, p in items if p is not None and np.isfinite(p) and p < 0.05],
                 key=lambda s: s[1] - s[0])
    rows, assign = [], []
    for x0, x1, _p in sig:
        r = 0
        while r < len(rows) and not all(x1 + 0.12 < a0 or x0 - 0.12 > a1 for a0, a1 in rows[r]):
            r += 1
        if r == len(rows):
            rows.append([])
        rows[r].append((x0, x1))
        assign.append(r)
    H = ax.get_position().height * ax.figure.get_size_inches()[1]          # the axes' height, inches
    row = (fs * 1.05 + 5.0) / 72.0                                        # one bracket row: stars, tick and a gap
    gap = 0.07                                                            # from the data to the first bracket
    head = 0.04                                                           # above the last row
    span = (hi - lo) or abs(hi) or 1.0
    ymin = lo - bottom_pad * span
    need = (len(rows) * row + gap + head) if rows else 0.08
    D = (hi - ymin) / max(0.3, 1.0 - need / H)
    per_in = D / H
    y_first = hi + (gap + 2.5 / 72.0) * per_in
    tick = 2.5 / 72.0 * per_in
    for (x0, x1, p), r in zip(sig, assign):
        ins = 0.07 * (len(rows) - 1 - r)
        x0, x1 = x0 + ins, x1 - ins
        yb = y_first + r * row * per_in
        ax.plot([x0, x0, x1, x1], [yb - tick, yb, yb, yb - tick], color=F.INK, lw=0.6, clip_on=False, solid_capstyle="butt")
        ax.text((x0 + x1) / 2, yb + 0.8 / 72.0 * per_in, stars(p), ha="center", va="bottom", fontsize=fs, color=F.INK)
    ax.set_ylim(ymin, ymin + D)


def _brackets(ax, mi, lo, hi, fs=6.6, bottom_pad=0.06):
    """The mixed model's three genotype pairs as brackets (see _bracket_rows)."""
    _bracket_rows(ax, [(XOF[a], XOF[b], mi.get(a + "_" + b)) for a, b in ES.PAIRS], lo, hi, fs=fs, bottom_pad=bottom_pad)


def _ci(ax, x, est, color, ms=4.2):
    e, lo, hi = est
    return ax.errorbar([x], [e], yerr=[[e - lo], [hi - e]], fmt="D", ms=ms, color=color, mec="white", mew=0.5, ecolor=F.INK,
                       elinewidth=1.0, capsize=2.4, capthick=1.0, zorder=6)


DOT_PT = 4.8            # a mouse dot's diameter (points)
CAP_PT = 2.4            # half the width of an error bar's cap (points)
CI_OFF_PT = 4.2         # the error bar sits this far right of the genotype's tick (points)


def _place_dots(ax):
    """Mouse dots set in PHYSICAL units against the current y limits, so a dot never touches the error bar or another dot:
    the dots stand left of the error bar with a clear gap (dot radius + cap + 2.4 pt), and a dot that would overlap one already
    placed moves further left (a one-sided swarm). Called again whenever the y limits change (share_y)."""
    for art in getattr(ax, "_dot_art", []):
        art.remove()
    ax._dot_art = []
    W_in = ax.get_position().width * ax.figure.get_size_inches()[0]
    H_in = ax.get_position().height * ax.figure.get_size_inches()[1]
    x0, x1 = ax.get_xlim()
    y0, y1 = ax.get_ylim()
    pt_x = (x1 - x0) / (W_in * 72.0)                    # data units per point, x and y
    pt_y = (y1 - y0) / (H_in * 72.0)
    base = CI_OFF_PT - (DOT_PT / 2 + CAP_PT + 2.4)
    step = 0.62 * DOT_PT
    room = 0.44 / pt_x - abs(base) - DOT_PT / 2          # how far left a dot may go and stay in its own genotype's column
    kmax = max(0, int(room // step))
    for xg, ys, color in ax._dots:
        placed = []
        xs = np.zeros(len(ys))
        for i in np.argsort(ys):
            best, best_d = 0, -1.0
            for k in range(kmax + 1):
                xo = base - k * step
                d_ = min([np.hypot(xo - px, (ys[i] - py) / pt_y) for px, py in placed] or [1e9])
                if d_ >= 0.9 * DOT_PT:
                    best = k
                    break
                if d_ > best_d:
                    best, best_d = k, d_
            xo = base - best * step
            placed.append((xo, ys[i]))
            xs[i] = xo
        ax._dot_art.append(ax.scatter(xg + xs * pt_x, ys, s=DOT_PT ** 2, color=color, edgecolor="white", lw=0.5, zorder=4))
    for xg, est, color in getattr(ax, "_cis", []):
        for art in getattr(ax, "_ci_art", {}).get(xg, []):
            art.remove()
        ax._ci_art = getattr(ax, "_ci_art", {})
        cont = _ci(ax, xg + CI_OFF_PT * pt_x, est, color)
        ax._ci_art[xg] = [cont.lines[0]] + list(cont.lines[1]) + list(cont.lines[2])


def geno_panel(fig, x, y, w, h, per_event, ylabel, title=None, how="median", log=False, scale=1.0, ref=None, dose=True,
               short=False):
    """One panel, one statistical framework: dots = each mouse (its median DS, or its % of DS); diamond and whiskers = the
    genotype's mean and comparison interval from the mixed model (every DS, mouse as a random effect), beside the dots so they never
    overlap; brackets = that model's pair tests; under it, the model's gene-dose P and, as a bonus, Spearman over the nine
    mice with its exact P."""
    ax = F.axes_in(fig, x, y, w, h)
    per = {l: np.asarray(per_event[l], float) for l in TESTED if l in per_event}
    per = {l: v[np.isfinite(v)] for l, v in per.items()}
    vals = {l: (float(np.median(v)) if how == "median" else 100.0 * float(np.mean(v))) for l, v in per.items() if v.size}
    if how == "share":
        est, mi = glmm_binom(per)
        old = {k_: mi[k_] for k_ in ("WT_Het", "WT_Hom", "Het_Hom")}        # the binomial model's pairs were one fit before too
    else:
        mi = mixed(per, log=log)
        est = cell_bars(mi, back=np.exp if log else None, scale=scale)
        dfo = ES.frame(per)
        if log:
            dfo = dfo[dfo.value > 0].copy()
            dfo["value"] = np.log(dfo["value"])
        old = mixed_number_tc(dfo)
    audit_bars((title or ylabel).replace("\n", " "), est, mi, old)
    ys = list(vals.values()) + [v for g in GORD for v in est[g][1:]]
    lo, hi = min(ys), max(ys)
    ax.set_xlim(-0.5, 2.5)
    _brackets(ax, mi, lo, hi, bottom_pad=0.1)
    ax._dots = [(XOF[g], np.array([vals[l] for l in TESTED if GENO[l] == g and l in vals]), G.GCOL[g]) for g in GORD]
    ax._cis = [(XOF[g], est[g], G.GCOL[g]) for g in GORD]
    _place_dots(ax)
    if ref is not None:
        ax.axhline(ref, color=F.FAINT, lw=0.6, zorder=0)
    ax.set_xticks(range(3))
    ax.set_xticklabels(GORD, fontsize=6.2)
    color_ticks(ax)
    ax.tick_params(axis="x", length=0)
    ax.set_xlim(-0.5, 2.5)
    ax.set_ylabel(ylabel)
    if title:
        ax.set_title(title, fontsize=6.3, loc="left", color=F.INK, pad=4)
    r_, p_ = exact_rho(vals)
    if dose:
        txt = (("spikes P %s\nmice ρ %+.2f, P %s" if short else "gene dose: spike P %s; mice ρ %+.2f, P %s")
               % (pq(mi.get("dose")), r_, pq(p_)))
        tick_h = 6.2 * 1.6 / 72.0 / h                    # the tick labels' height in axes units
        ax.text(0.0, -tick_h - 0.03, txt + (" †" if gee_used(mi) else ""), transform=ax.transAxes, fontsize=5.1 if short else 5.3,
                va="top", linespacing=1.15)
    # numbers only where the data are: no ticks in the bracket strip (and never past 100% on a share)
    top_t = hi + 0.06 * ((hi - lo) or 1.0)
    if how == "share":
        top_t = min(top_t, 100.0)
    import matplotlib.ticker as mticker
    y0 = ax.get_ylim()[0]
    tk = mticker.MaxNLocator(nbins=4, steps=[1, 2, 2.5, 5, 10]).tick_values(y0, top_t)
    ax.set_yticks([t_ for t_ in tk if y0 <= t_ <= top_t + 1e-9])
    ax._data_top = top_t
    return ax, mi, vals, (r_, p_), est


def spike_panel(ax, per_mouse, ylabel, clip=None, label_n="DS", logmodel=False):
    """Every DS of each genotype as a violin (IQR bar, median dot); brackets from the mixed model's pair tests (random intercept
    per mouse; on the log when logmodel), the main test. The violins show the spread, so no error bars here."""
    mi = mixed(per_mouse, log=logmodel)
    df = ES.frame(per_mouse)
    data = [df.value[df.geno == g].values for g in GORD]
    if clip:
        data = [np.clip(d, clip[0], clip[1]) for d in data]
    vp = ax.violinplot(data, positions=range(3), widths=0.78, showextrema=False)
    for b, g in zip(vp["bodies"], GORD):
        b.set_facecolor(G.GCOL[g])
        b.set_edgecolor("none")
        b.set_alpha(0.42)
    for i, d in enumerate(data):
        q1, q2, q3 = np.percentile(d, [25, 50, 75])
        ax.plot([i, i], [q1, q3], color=F.INK, lw=2.0, solid_capstyle="butt", zorder=4)
        ax.scatter([i], [q2], s=12, color="white", edgecolor=F.INK, lw=0.7, zorder=5)
    lo = min(np.min(d) for d in data)
    hi = max(np.max(d) for d in data)
    _brackets(ax, mi, lo, hi, bottom_pad=0.03)
    ax.set_xticks(range(3))
    ax.set_xticklabels(["%s\n%s %s" % (g, "{:,}".format(int((df.geno == g).sum())), label_n) for g in GORD], fontsize=6.0)
    for tl, g in zip(ax.get_xticklabels(), GORD):
        tl.set_color(G.GCOL[g])
    ax.tick_params(axis="x", length=0)
    ax.set_xlim(-0.6, 2.6)
    ax.set_ylabel(ylabel)
    return mi


def ecdf_groups(ax, per_mouse, grid, xlabel, ylabel, note=True):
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
        ax.plot(grid, C.mean(axis=0), color=G.GCOL[g], lw=1.8, zorder=3, label="%s (%d mice)" % (g, len(C)))
    if note:
        ax.text(0.98, 0.05, "thick: genotype mean (band: 95%)\nthin: one mouse each", transform=ax.transAxes,
                fontsize=5.3, color=F.SOFT, ha="right", va="bottom", linespacing=1.25)
    ax.set_xlabel(xlabel)
    ax.set_ylabel(ylabel)
    ax.set_ylim(0, 1.01)
    ax.set_xlim(grid[0], grid[-1])


def head_page(num, kicker, title, m531=False, key=True):
    G._PAGE[0] = num - 1
    CUR["page"] = "page %d" % num
    fig, y = G.page("PRELIMINARY · " + kicker, title)
    if not key:
        return fig, y + 0.1
    legend_mice(fig, 0.55, y)
    key_note(fig, 0.62, y + 0.2)
    return fig, y + 0.68


def share_y(axes, hide=True):
    """One y scale for panels side by side (the union of their ranges, so every bracket keeps at least its room); the
    followers' tick labels hidden so a neighbour's numbers never crowd the panel to its left."""
    import matplotlib.ticker as mticker
    lo = min(a.get_ylim()[0] for a in axes)
    hi = max(a.get_ylim()[1] for a in axes)
    top = max(getattr(a, "_data_top", hi) for a in axes)
    tk = [t_ for t_ in mticker.MaxNLocator(nbins=4, steps=[1, 2, 2.5, 5, 10]).tick_values(lo, top) if lo <= t_ <= top + 1e-9]
    for k, a in enumerate(axes):
        a.set_ylim(lo, hi)
        a.set_yticks(tk)
        if hasattr(a, "_dots"):
            _place_dots(a)
        if hide and k:
            a.tick_params(axis="y", labelleft=False)


def color_ticks(ax):
    for tl, g in zip(ax.get_xticklabels(), GORD):
        tl.set_color(G.GCOL[g])


def rng_txt(vals, g, fmt="%.0f"):
    v = sorted(vals[l] for l in TESTED if GENO[l] == g and np.isfinite(vals.get(l, np.nan)))
    if not v:
        return "n/a"
    return (fmt % v[0]) if len(v) == 1 or fmt % v[0] == fmt % v[-1] else (fmt + "–" + fmt) % (v[0], v[-1])


def all_beyond(vals, up=True):
    """Every Het and Hom mouse beyond both WT (above when up)."""
    wt = [vals[l] for l in TESTED if GENO[l] == "WT"]
    mu = [vals[l] for l in TESTED if GENO[l] != "WT"]
    return (min(mu) > max(wt)) if up else (max(mu) < min(wt))


def n_beyond(vals, up=True):
    wt = [vals[l] for l in TESTED if GENO[l] == "WT"]
    return sum((vals[l] > max(wt)) if up else (vals[l] < min(wt)) for l in TESTED if GENO[l] != "WT"), \
        sum(1 for l in TESTED if GENO[l] != "WT")


def per_ds(arr_by_lab, labs=TESTED):
    return {l: np.asarray(arr_by_lab[l], float) for l in labs if l in arr_by_lab}


# ============================================================================================== story 1: the outer layer
def zero_cross(prof, V):
    i1 = int(np.argmin(np.abs(V - 1.0)))
    row = prof[i1:]
    ok = np.where(np.isfinite(row) & (row >= 0))[0]
    if not ok.size or ok[0] == 0:
        return np.nan
    j = ok[0]
    a, b = row[j - 1], row[j]
    return V[i1 + j - 1] + (V[i1 + j] - V[i1 + j - 1]) * (0.0 - a) / (b - a)


def page_oml(num):
    CUR["page"] = "page %d" % num
    T, V = BD.spill(MAIN)
    TS = {b: BD.spill(b)[0] for b in CHECKS}
    upu, upu_lo, upu_hi = BD.um_per_unit()
    fig, y = head_page(num, "STORY 1 · PLACE · WHERE THE DENTATE SPIKE'S CURRENT LANDS",
                       "With KCNT1 gene dose, more dentate spikes push their current sink past the middle molecular layer into "
                       "the outer molecular layer, the layer hilar SST cells guard")
    # a: the genotype mean profiles
    ends = {}
    for g in GORD:
        P_ = np.array([T[l]["mean_profile"] for l in TESTED if GENO[l] == g])
        ends[g] = zero_cross(np.nanmean(P_, axis=0), V)
    F.letter(fig, 0.4, y + 0.08, "a", "In WT the average DS sink stops at the edge of the outer molecular layer; in Het and Hom it "
             "runs further into it", width=2.45)
    a = F.axes_in(fig, 1.0, y + 0.62, 1.3, 1.8)
    a.axhspan(1.3, 2.2, color=OML_SHADE, zorder=0, lw=0)
    a.axhspan(0.7, 1.3, color=MML_SHADE, zorder=0, lw=0)
    a.axvline(0, color=F.FAINT, lw=0.5, zorder=1)
    for g in GORD:
        P_ = np.array([T[l]["mean_profile"] for l in TESTED if GENO[l] == g])
        m = np.nanmean(P_, axis=0)
        se = np.nanstd(P_, axis=0) / np.sqrt(len(P_))
        a.fill_betweenx(V, m - se, m + se, color=G.GCOL[g], alpha=0.18, lw=0, zorder=2)
        a.plot(m, V, color=G.GCOL[g], lw=1.5, zorder=3 + GORD.index(g), label=g)
        a.plot([0.0], [ends[g]], marker="<", ms=4.5, color=G.GCOL[g], zorder=7, clip_on=False)
    a.set_ylim(-0.45, 2.2)
    a.set_xlim(-1.12, 0.9)
    a.set_yticks([0, 1, 2])
    a.set_xticks([-1, 0, 0.5])
    a.set_xticklabels(["−1", "0", "0.5"])
    a.set_xlabel("Current (CSD) at the DS peak; main sink = −1")
    a.set_ylabel(DEPTH)
    a.text(0.02, 1.01, "← sink", transform=a.transAxes, fontsize=5.8, color="#2171B5", weight="bold", va="bottom")
    a.text(0.98, 1.01, "source →", transform=a.transAxes, fontsize=5.8, color="#CB181D", weight="bold", va="bottom", ha="right")
    for v_, t_, col in ((1.75, "outer\nmolecular\nlayer", OML_INK), (1.0, "middle\nmolecular\nlayer", F.SOFT),
                        (0.3, "inner\nmolecular\nlayer", F.SOFT)):
        a.text(1.03, v_, t_, transform=a.get_yaxis_transform(), fontsize=5.2, color=col, va="center", ha="left",
               weight="bold" if col == OML_INK else "normal", linespacing=1.1)
    a.legend(loc="lower left", fontsize=5.5, handlelength=1.1, frameon=False, borderaxespad=0.2,
             title="mean ± SE of mice;\n◄ where the sink ends", title_fontsize=5.0)
    # b: the share reaching the outer layer, on three borders (every DS a yes / no)
    def reach_yes(Tb):
        return {l: (Tb[l]["at14"][np.isfinite(Tb[l]["at14"])] < 0).astype(float) for l in TESTED}
    sets = [("Tight KCNT1 border (main)", reach_yes(T)), ("Direct PTEN border", reach_yes(TS["pten"])),
            ("Curated KCNT1 border", reach_yes(TS["curated"]))]
    pans = []
    for k, (ttl, per) in enumerate(sets):
        ax_, mi_, vals_, rp_, est_ = geno_panel(fig, 3.3 + k * 0.88, y + 0.72, 0.7, 1.55, per,
                                                "DS whose sink reaches the\nouter molecular layer (%)" if k == 0 else "",
                                                title=ttl.replace(" border", "\nborder"), how="share", dose=True, short=True)
        pans.append((ax_, mi_, vals_, rp_))
    every = all(all_beyond(v) for _a, _m, v, _r in pans)
    F.letter(fig, 2.95, y + 0.08, "b", ("On all three borders every Het and Hom mouse has more outer-layer DS than either WT "
                                        "(spike level P %s)" % ", ".join(pq(m_.get("dose")) for _a, m_, _v, _r in pans)) if every else
             "The share of outer-layer DS rises with gene dose on all three borders", width=2.75)
    share_y([p[0] for p in pans])
    share = pans[0][2]
    mi_b = pans[0][1]
    # c: every DS, cumulative
    yc = y + 3.08
    med_reach = {l: T[l]["reach_med"] for l in TESTED}
    F.letter(fig, 0.4, yc + 0.08, "c", ("Whole distributions move: every Het and Hom mouse's DS sinks end deeper than both WT "
                                        "mice's (medians %s in WT, %s in mutants)" % (rng_txt(med_reach, "WT", "%.2f"),
                                                                                    "%.2f–%.2f" % (min(med_reach[l] for l in TESTED if GENO[l] != "WT"),
                                                                                                   max(med_reach[l] for l in TESTED if GENO[l] != "WT"))))
             if all_beyond(med_reach) else "Whole distributions move, not just medians", width=2.85)
    c = F.axes_in(fig, 0.85, yc + 0.6, 2.15, 1.25)
    c.axvspan(1.3, 2.0, color=OML_SHADE, zorder=0, lw=0)
    ecdf_groups(c, {l: T[l]["reach_all"] for l in TESTED}, np.linspace(1.0, 2.0, 201),
                "Where each DS's sink ends (depth; 1 = main sink)", "Share of the mouse's DS\nwhose sink ends shallower")
    c.text(1.32, 0.97, "outer molecular layer", fontsize=5.6, color=OML_INK, va="top", weight="bold")
    # d: spike level
    mi = mixed({l: T[l]["reach_all"] for l in TESTED})
    F.letter(fig, 3.35, yc + 0.08, "d", pairs_words(mi, "Spike by spike, in where the sink ends,"), width=2.35)
    d = F.axes_in(fig, 3.85, yc + 0.6, 1.7, 1.25)
    spike_panel(d, {l: T[l]["reach_all"] for l in TESTED}, "Where the DS's sink ends\n(depth; 1 = main sink)", clip=(1.0, 2.0))
    d.axhspan(1.3, 2.0, color=OML_SHADE, zorder=0, lw=0)
    F.put(fig, 3.42, yc + 2.2, mixed_words(mi), 2.3, size=5.4, color=F.SOFT)
    # e: blade by blade, every DS
    ye = yc + 2.65
    eb = {}
    for k, (blade, key) in enumerate((("Lower blade", "reach_lower_all"), ("Upper blade", "reach_upper_all"))):
        eb[blade] = geno_panel(fig, 0.95 + k * 1.4, ye + 0.62, 1.0, 1.25, {l: T[l][key] for l in TESTED},
                               "Where the sink ends\n(depth; 1 = main sink)" if k == 0 else "", title=blade, short=True)
    share_y([eb["Lower blade"][0], eb["Upper blade"][0]])
    pl, pu = eb["Lower blade"][1].get("dose"), eb["Upper blade"][1].get("dose")
    both = (pl or 1) < 0.05 and (pu or 1) < 0.05
    if both:
        e_head = "On both blades the sink ends deeper with gene dose (spike level P %s lower, %s upper)" % (pq(pl), pq(pu))
    elif (pl or 1) < 0.05 or (pu or 1) < 0.05:
        strong, weak = (("lower", "upper"), (pl, pu)) if (pl or 1) < (pu or 1) else (("upper", "lower"), (pu, pl))
        e_head = ("The deeper sink is clearest on the %s blade (spike level P %s); the %s blade leans the same way (P %s)"
                  % (strong[0], pq(weak[0]), strong[1], pq(weak[1])))
    else:
        e_head = "Blade by blade, the shift leans the same way on both (spike level P %s lower, %s upper)" % (pq(pl), pq(pu))
    F.letter(fig, 0.4, ye + 0.08, "e", e_head, width=2.95)
    # f: DS2 alone
    ds2 = {}
    for l in TESTED:
        m_ = T[l]["types"] == 2
        a_ = T[l]["at14"][m_]
        a_ = a_[np.isfinite(a_)]
        if a_.size >= 20:
            ds2[l] = (a_ < 0).astype(float)
    ax_f, mi_f, v2, rp2, _e2 = geno_panel(fig, 3.85, ye + 0.62, 1.7, 1.25, ds2, "DS2 whose sink reaches the\nouter molecular "
                                          "layer (%)", how="share", dose=False)
    wt2 = [v2[l] for l in v2 if GENO[l] == "WT"]
    mut2 = [l for l in v2 if GENO[l] != "WT"]
    above = sum(v2[l] > max(wt2) for l in mut2) if wt2 else 0
    ax_f.text(0.0, -0.13, "%d of 9 mice have 20 DS2 or more (one WT); spike P %s" % (len(v2), pq(mi_f.get("dose"))),
              transform=ax_f.transAxes, fontsize=5.3, va="top")
    F.letter(fig, 3.35, ye + 0.08, "f", ("Within the DS2 type alone the shift is weaker: %d of %d typed mutants spill more than "
                                         "the one typed WT (spike level P %s)" % (above, len(mut2), pq(mi_f.get("dose"))))
             if (mi_f.get("dose") or 1) >= 0.05 else
             ("The shift holds within the DS2 type alone (spike level P %s)" % pq(mi_f.get("dose"))), width=2.35)
    # text
    t0 = mtests(share)
    r0, p0 = pans[0][3]
    textcol(fig, y + 0.0, [
        ("The claim", "In WT mice a dentate spike's current sink stops at the edge of the outer molecular layer. In every Het and "
                      "Hom mouse more of them run on into it: the layer where the lateral perforant path lands and where hilar "
                      "SST (HIPP) cells inhibit the granule cells' dendrites."),
        ("How to read it", "Depth is each recording's own: each blade of the dentate gyrus scaled from its granule cell layer "
                           "(0) to the DS's main sink (1); one unit is about %d µm (%d–%d µm across mice). Past 1.3 is the outer "
                           "molecular layer (amber); a DS 'reaches' it when it is still a sink at 1.4. Events: the DS of the "
                           "Tight KCNT1 border (every event read with contacts 42 and 43 rebuilt, none taken out). b repeats "
                           "the share on PTEN's border and the widest KCNT1 border. f: the DS2 type only, in mice with 20 DS2 "
                           "or more." % (round(upu, -1), round(upu_lo, -1), round(upu_hi, -1))),
        ("What it shows", "DS reaching the outer molecular layer: WT %s%%; Het %s%%; Hom %s%% (%s DS); binomial mixed model, gene "
                          "dose P %s. The average sink ends at depth %.2f in WT, %.2f in Het and %.2f in Hom, about %d µm further "
                          "out in Hom. %s. Mouse level: ρ %+.2f, exact P %s. Other borders: %s."
                          % (rng_txt(share, "WT"), rng_txt(share, "Het"), rng_txt(share, "Hom"),
                             "{:,}".format(sum(T[l]["n"] for l in TESTED)), pq(mi_b.get("dose")), ends["WT"], ends["Het"],
                             ends["Hom"], round((ends["Hom"] - ends["WT"]) * upu),
                             mixed_words(mi, "Where the sink ends, mixed model"), r0, pq(p0), check_words("s1"))),
        ("Why it matters", "The outer molecular layer is the layer hilar SST cells gate, and KCNT1 gain of function quiets SST "
                           "interneurons. A dentate spike whose current spills into that layer is what a weaker SST shield would "
                           "let through: the poster's 'hilar inhibition gives way first', in the field."),
        ("Caveats", "Nine mice, two WT (a tenth, WT, had only 10 DS and is not analyzed). The shift is a few tens of microns "
                    "(about two contacts of the probe). The big step is WT against both mutants: in where the sink ends, Het "
                    "and Hom do not differ (P %s); in the share reaching the outer layer they just do (P %s). Only one WT mouse "
                    "has enough DS2 (m526), so f has no real WT group." % (pq(mi.get("Het_Hom")), pq(mi_b.get("Het_Hom")))),
        ("To replicate", "The share of DS reaching the outer molecular layer, per mouse. " + power_words(t0) + "."),
    ])
    F.save(fig, OUT, "%02d_story1_outer_layer" % num)
    return {"share": share, "t": t0, "rho": r0, "p": p0, "mixed": mi, "mixed_share": mi_b, "ds2": v2, "ends": ends,
            "per_share": sets[0][1], "um_per_unit": upu}


# ============================================================================================== story 2: power around the DS
def page_power(num):
    CUR["page"] = "page %d" % num
    z = BD.tf()
    FR, TB = z["freqs"], z["tb"]
    E = BD.evar(MAIN)
    per = {b: {l: E["%s|%s_near" % (l, b)] for l in TESTED} for b, _w in BANDS7}
    med = {b: {l: float(np.nanmedian(per[b][l])) for l in TESTED} for b, _w in BANDS7}
    bands_p = [(b,) + exact_rho(med[b]) for b, _w in BANDS7]
    mix_all = {b: mixed(per[b]) for b, _w in BANDS7}
    est_all = {b: cell_bars(mix_all[b]) for b, _w in BANDS7}
    for b, w_ in BANDS7:
        audit_bars("2b band %s Hz" % w_, est_all[b], mix_all[b], mixed_number_tc(ES.frame(per[b])))
    sig_b = [w for b, w in BANDS7 if (mix_all[b].get("dose") or 1) < 0.05]
    slow_ns = all((mix_all[b].get("dose") or 1) >= 0.05 for b in ("d14", "th"))
    fig, y = head_page(num, "STORY 2 · POWER · THE DENTATE'S ANSWER TO EACH DENTATE SPIKE",
                       "After each dentate spike, WT and Het dentate gyri answer with a rise of fast activity (15–250 Hz); "
                       "in Hom mice the answer is gone")
    # a: time-frequency maps
    keep = FR >= 20
    B_ = (TB >= -150) & (TB <= -50)
    A_ = (TB >= 50) & (TB <= 150)
    gm = (FR >= 30) & (FR <= 60)
    maps, after = {}, {}
    for g in GORD:
        Ms = []
        for l in TESTED:
            if GENO[l] == g and l + "|map" in z.files:
                m = z[l + "|map"]
                Ms.append(m - m[:, B_].mean(axis=1, keepdims=True))
        Ms = np.array(Ms)
        maps[g] = np.median(Ms, axis=0) if len(Ms) > 2 else Ms.mean(axis=0)
        after[g] = float(maps[g][np.ix_(gm, A_)].mean())
    F.letter(fig, 0.4, y + 0.08, "a", "A burst of fast power follows the WT and Het DS (30–60 Hz: %+.2f and %+.2f log2); none "
             "follows the Hom DS (%+.2f)" % (after["WT"], after["Het"], after["Hom"]), width=5.2)
    f0 = FR[keep][0]
    for k, g in enumerate(GORD):
        ax = F.axes_in(fig, 0.95 + k * 1.45, y + 0.72, 1.27, 0.92)
        im = ax.pcolormesh(TB, FR[keep], maps[g][keep], cmap="RdBu_r", vmin=-0.6, vmax=0.6, shading="nearest", rasterized=True)
        # the DS itself: drawn, but grayed out under a stripe (its own power, not the answer to it)
        ax.add_patch(Rectangle((-60, f0 * 0.9), 120, 400, facecolor="#dcdfe5", alpha=0.72, lw=0, zorder=3))
        ax.add_patch(Rectangle((-60, f0 * 0.9), 120, 400, facecolor="none", edgecolor="#8f96a3", hatch="////", lw=0, alpha=0.55,
                               zorder=3))
        ax.axvline(0, color=F.INK, lw=0.7, ls=(0, (2, 1.5)), zorder=4)
        ax.set_yscale("log")
        ax.set_ylim(f0 * 0.97, 255)
        ax.set_yticks([25, 50, 100, 200])
        ax.set_yticklabels(["25", "50", "100", "200"] if k == 0 else [])
        ax.minorticks_off()
        ax.set_xticks([-200, 0, 200])
        ax.set_xlabel("Time from the DS peak (ms)", fontsize=6.0)
        if k == 0:
            ax.set_ylabel("Frequency (Hz)")
        # the windows, drawn above the map: before | DS | after
        tr = ax.get_xaxis_transform()
        for x0, x1, lab, col in ((-150, -50, "before", F.INK), (-50, 50, "DS", F.SOFT), (50, 150, "after", F.INK)):
            ax.plot([x0 + 4, x1 - 4], [1.035, 1.035], transform=tr, color=col, lw=2.2 if lab != "DS" else 1.0,
                    solid_capstyle="butt", clip_on=False)
            ax.text((x0 + x1) / 2, 1.07, lab, transform=tr, ha="center", va="bottom", fontsize=5.4, color=col,
                    weight="bold" if lab != "DS" else "normal", clip_on=False)
        ax.text(-300, 1.27, "%s (%d mice)" % (g, sum(GENO[l] == g for l in TESTED)), transform=tr, fontsize=6.5,
                color=G.GCOL[g], weight="bold", va="bottom", ha="left", clip_on=False)
    cax = F.axes_in(fig, 5.32, y + 0.8, 0.07, 0.75)
    cb = fig.colorbar(im, cax=cax, ticks=[-0.5, 0, 0.5])
    cb.ax.set_yticklabels(["−0.5", "0", "+0.5"], fontsize=5.4)
    cb.outline.set_linewidth(0.4)
    cax.set_title("Power vs\nbefore\n(log2)", fontsize=5.0, color=F.SOFT, pad=3, loc="left")
    # b: band by band, the genotypes' means and comparison intervals from the mixed model
    yb = y + 2.05
    fast4 = all(w in sig_b for w in ("15–30", "30–60", "60–100", "100–250"))
    F.letter(fig, 0.4, yb + 0.08, "b", ("Band by band: every fast band (15–250 Hz) falls with gene dose; the slow bands (1–12 Hz) "
                                        "do not" if fast4 else "Band by band: the bands that fall with gene dose: %s Hz"
                                        % ", ".join(sig_b)) if slow_ns else "Band by band", width=3.25)
    bx = F.axes_in(fig, 0.95, yb + 0.62, 2.75, 1.02)
    bx.axhline(0, color=F.FAINT, lw=0.6)
    offs = {"WT": -0.24, "Het": 0.0, "Hom": 0.24}
    for g in GORD:
        xs = np.arange(7) + offs[g]
        es = np.array([est_all[b][g] for b, _w in BANDS7])
        bx.plot(xs, es[:, 0], color=G.GCOL[g], lw=0.9, zorder=2, alpha=0.8)
        bx.errorbar(xs, es[:, 0], yerr=[es[:, 0] - es[:, 1], es[:, 2] - es[:, 0]], fmt="D", ms=3.4, color=G.GCOL[g], mec="white",
                    mew=0.4, ecolor=G.GCOL[g], elinewidth=1.0, capsize=1.8, capthick=0.9, zorder=4, label=g)
    for i, (b, _w) in enumerate(BANDS7):
        p_ = mix_all[b].get("dose")
        if p_ is not None and p_ < 0.05:                  # in a strip above the frame, clear of every line and whisker
            bx.text(i, 1.015, stars(p_), transform=bx.get_xaxis_transform(), ha="center", va="bottom", fontsize=6.6, color=F.INK,
                    clip_on=False)
        if i:
            bx.axvline(i - 0.5, color=F.GRID, lw=0.5, zorder=0)
    bx.set_xticks(range(7))
    bx.set_xticklabels([w for _b, w in BANDS7], fontsize=5.9)
    bx.set_xlabel("Frequency band (Hz; MUA: multi-unit activity)")
    bx.set_ylabel("Power after ÷ before\nthe DS (log2)")
    bx.set_xlim(-0.5, 6.5)
    bx.set_title("genotype mean, comparison interval (no overlap: genotypes differ, P < 0.05); stars: gene dose", fontsize=5.0,
                 color=F.SOFT, loc="right",
                 pad=13)
    c1 = geno_panel(fig, 4.25, yb + 0.66, 0.66, 0.96, per["b15"], "Power after ÷ before\nthe DS (log2)", title="15–30 Hz", ref=0.0,
                    short=True)
    c2 = geno_panel(fig, 5.08, yb + 0.66, 0.66, 0.96, per["g30"], "", title="30–60 Hz", ref=0.0, short=True)
    share_y([c1[0], c2[0]])
    tc1, tc2 = mtests(c1[2]), mtests(c2[2])
    # c: spike level
    yc = yb + 2.12
    mi = mix_all["g30"]
    F.letter(fig, 0.4, yc + 0.08, "c", pairs_words(mi, "Spike by spike, in the 30–60 Hz answer to each DS,"), width=2.95)
    cc = F.axes_in(fig, 0.95, yc + 0.6, 1.85, 1.08)
    spike_panel(cc, per["g30"], "30–60 Hz power after ÷\nbefore each DS (log2)", clip=(-1.5, 1.5))
    cc.axhline(0, color=F.FAINT, lw=0.6, zorder=0)
    F.put(fig, 0.62, yc + 2.0, mixed_words(mi), 2.6, size=5.4, color=F.SOFT)
    F.put(fig, 3.35, yc + 0.5, "Every band, spike by spike (mixed model, mouse as a random effect)", 2.3, size=6.3, weight="bold")
    tab_y = yc + 0.8
    F.put(fig, 3.38, tab_y, "band (Hz)", 0.7, size=5.7, color=F.SOFT, weight="bold")
    for j, hd in enumerate(("WT–Hom", "Het–Hom", "dose")):
        F.put(fig, 4.05 + j * 0.55, tab_y, hd, 0.6, size=5.7, color=F.SOFT, weight="bold")
    for i, (b, wd) in enumerate(BANDS7):
        mb = mix_all[b]
        yy = tab_y + 0.16 * (i + 1)
        F.put(fig, 3.38, yy, wd + (" †" if gee_used(mb) else ""), 0.75, size=5.8)
        for j, kk in enumerate(("WT_Hom", "Het_Hom", "dose")):
            p_ = mb.get(kk, np.nan)
            F.put(fig, 4.05 + j * 0.55, yy, "%s %s" % (pq(p_), stars(p_)), 0.6, size=5.8,
                  weight="bold" if (p_ is not None and np.isfinite(p_) and p_ < 0.05) else "normal")
    if any(gee_used(mb) for mb in mix_all.values()):
        F.put(fig, 3.38, tab_y + 0.16 * 8 + 0.02, "†: the mixed model did not converge; a GEE was fitted, whose P is too small "
              "with 9 mice: direction only.", 2.25, size=5.2, color=F.SOFT)
    # d: in each anatomical depth band
    yd = yc + 2.32
    D = BD.depth2(MAIN)
    RG = BD.REGIONS
    RHO = np.full((len(RG), 7), np.nan)
    PP = np.full((len(RG), 7), np.nan)
    rows_all = []
    for i, (rk, _w) in enumerate(RG):
        for j, (b, _w2) in enumerate(BANDS7):
            v = D.get((b, rk))
            if not v:
                continue
            x = np.array([v.get(l, np.nan) for l in TESTED])
            if not np.isfinite(x).all():
                continue
            r_, p_, _n = exact_rows(x[None])
            RHO[i, j], PP[i, j] = r_[0], p_[0]
            rows_all.append((j, x))
    fast = np.array([x for j, x in rows_all if j in (2, 3, 4, 5, 6)])
    slow = np.array([x for j, x in rows_all if j in (0, 1)])
    fm, fp, fneg, fn, _o, _p = family(fast)
    sm, sp, sneg, sn, _o2, _p2 = family(slow)
    F.letter(fig, 0.4, yd + 0.08, "d", "In every layer of the dentate, the fast bands' answer falls with gene dose (%d of %d "
             "negative, family P %s); the slow bands' does not (P %s)" % (fneg, fn, pq(fp), pq(sp)), width=5.2)
    hx = F.axes_in(fig, 2.05, yd + 0.55, 1.85, 0.95)
    im2 = hx.imshow(RHO, cmap="RdBu_r", vmin=-1, vmax=1, aspect="auto")
    for i in range(RHO.shape[0]):
        for j in range(7):
            if np.isfinite(PP[i, j]) and PP[i, j] < 0.05:
                hx.text(j, i, "•", ha="center", va="center", fontsize=7, color="white")
    hx.set_xticks(range(7))
    hx.set_xticklabels([w for _b, w in BANDS7], fontsize=5.5)
    hx.set_xlabel("Frequency band (Hz)", fontsize=6.0)
    hx.set_yticks(range(len(RG)))
    hx.set_yticklabels([w for _k, w in RG], fontsize=5.4)
    hx.tick_params(length=0)
    for s_ in hx.spines.values():
        s_.set_visible(False)
    cax2 = F.axes_in(fig, 4.0, yd + 0.6, 0.07, 0.85)
    cb2 = fig.colorbar(im2, cax=cax2, ticks=[-1, 0, 1])
    cb2.set_label("Gene-dose ρ of the\nafter ÷ before change", fontsize=5.3)
    cb2.ax.tick_params(labelsize=5.5)
    cb2.outline.set_linewidth(0.4)
    F.put(fig, 4.6, yd + 0.55, "Each cell: power after ÷ before the DS in one layer and band, each mouse's median, then Spearman "
          "with gene dose over the nine mice. Layers are each recording's own, from its DS sinks and granule cell layers.\n\n"
          "White dot: exact P < 0.05. Family P: the mean ρ of a family against the same 1,260 relabelings of the mice.",
          1.3, size=5.3, color=F.INK)
    # text
    g30v = med["g30"]
    cur = border_stats("curated")["s2"]
    textcol(fig, y + 0.0, [
        ("The claim", "In WT mice each dentate spike is followed, 50 to 150 ms later, by a rise of fast activity in the dentate: "
                      "beta, gamma and ripple-band power climb over the moments just before it. Het mice keep the rise; in "
                      "Hom mice it is gone, and fast power falls after the DS instead. Slow rhythms (1–12 Hz) do not change."),
        ("How to read it", "Power of the current (CSD) on every contact around every DS. a: time-frequency power (Morlet "
                           "wavelets, 20–250 Hz), each mouse against its own 150–50 ms before the DS, then the median of the "
                           "genotype's mice; striped gray: the DS itself (its own power, grayed out); bars on top: the before and after windows. b–c: "
                           "band power (whole shank), after ÷ before for each DS. d: the same change in each layer."),
        ("What it shows", "30–60 Hz after ÷ before (log2), mouse medians: WT %s; Het %s; Hom %s. %s. Mouse level: ρ %+.2f, exact "
                          "P %s. Other borders (30–60 Hz): %s."
                          % (", ".join("%+.2f" % g30v[l] for l in TESTED if GENO[l] == "WT"),
                             ", ".join("%+.2f" % g30v[l] for l in TESTED if GENO[l] == "Het"),
                             ", ".join("%+.2f" % g30v[l] for l in TESTED if GENO[l] == "Hom"),
                             mixed_words(mi, "Spike level"), bands_p[3][1], pq(bands_p[3][2]), check_words("s2"))),
        ("Why it matters", "Fast rhythms in the dentate are paced by inhibitory interneurons, PV basket cells first. A dentate "
                           "spike drives them; the burst of fast activity after it is their answer. KCNT1 gain of function "
                           "quiets interneurons: a Hom dentate that no longer answers its own dentate spikes is that, in the "
                           "field, and with Story 1 it is the poster's 'hilar inhibition gives way first'."),
        ("Caveats", "Two WT mice; Het sits with WT, so the step is at Hom. On the widest border (Curated, about 30%% of every "
                    "genotype's events lost as BT) the trend weakens (ρ %+.2f, exact P %s) but holds spike by spike (P %s). The "
                    "1–12 Hz rows of a are blurred by the DS itself and are not drawn."
                    % (cur["rho"], pq(cur["p"]), pq(cur["mixed"].get("dose")))),
        ("To replicate", "30–60 Hz after ÷ before, per mouse. " + power_words(tc2) + "."),
    ])
    F.save(fig, OUT, "%02d_story2_power" % num)
    return {"bands": bands_p, "t_b15": tc1, "t_g30": tc2, "mixed_g30": mi, "mix_all": mix_all, "fast_family": (fm, fp, fneg, fn),
            "slow_family": (sm, sp, sneg, sn), "med": med, "after": after, "est": est_all, "per_g30": per["g30"]}


# ============================================================================================== story 3: PTEN's Root Canal numbers
def page_shape(num):
    CUR["page"] = "page %d" % num
    d = BD.rc(MAIN)
    drawn = np.zeros(d["lab"].size, bool)
    drawn[np.array(BD.borders()["borders"][BD.KEYS[MAIN]]["drawn_from"], int)] = True
    per = {f: {l: d[f][(d["lab"] == l) & (d["kind"] == "DS")] for l in LABS10} for f in ("hw", "hf", "amp")}
    med = {f: {l: float(np.nanmedian(v)) for l, v in per[f].items() if v.size} for f in per}
    th = mtests(med["hw"])
    fig, y = head_page(num, "STORY 3 · SHAPE · PTEN'S THREE ROOT CANAL NUMBERS",
                       "KCNT1 dentate spikes get briefer with gene dose, while PTEN's signal, fast power at the DS, does not "
                       "move")
    pa_ = geno_panel(fig, 0.95, y + 0.82, 1.15, 0.95, {l: per["hw"][l] for l in TESTED}, "DS half-width (ms)", title="Half-width",
                     log=True, short=True)
    pb_ = geno_panel(fig, 2.7, y + 0.82, 1.15, 0.95, {l: per["amp"][l] for l in TESTED}, "DS amplitude (µV)", title="Amplitude",
                     short=True)
    pc_ = geno_panel(fig, 4.4, y + 0.82, 1.15, 0.95, {l: per["hf"][l] for l in TESTED}, "Fast power at the DS\n(240–420 Hz, dB)",
                     title="Fast power (PTEN's signal)", short=True)
    rh, ph = pa_[3]
    F.letter(fig, 0.4, y + 0.08, "a", "Half-width falls with gene dose (spike level P %s; mice ρ %+.2f, P %s); amplitude (P %s) "
             "and fast power (P %s) do not" % (pq(pa_[1].get("dose")), rh, pq(ph), pq(pb_[1].get("dose")), pq(pc_[1].get("dose"))),
             width=5.2)
    yb = y + 2.2
    hom_hi = max(med["hw"][l] for l in TESTED if GENO[l] == "Hom")
    wt_lo = min(med["hw"][l] for l in TESTED if GENO[l] == "WT")
    F.letter(fig, 0.4, yb + 0.08, "b", ("The whole distribution moves: every Hom mouse's DS are briefer than both WT mice's "
                                        "(medians: Hom %s ms, WT %s)" % (rng_txt(med["hw"], "Hom", "%.1f"),
                                                                          rng_txt(med["hw"], "WT", "%.1f")))
             if hom_hi < wt_lo else "The Hom distribution sits briefer, not just its median", width=2.9)
    b = F.axes_in(fig, 0.85, yb + 0.6, 2.15, 1.05)
    ecdf_groups(b, {l: per["hw"][l] for l in TESTED}, np.linspace(3, 18, 241), "DS half-width (ms)",
                "Share of the mouse's DS\nbriefer than x")
    mi = mixed({l: per["hw"][l] for l in TESTED}, log=True)
    F.letter(fig, 3.35, yb + 0.08, "c", pairs_words(mi, "Spike by spike, in half-width,"), width=2.4)
    c = F.axes_in(fig, 3.85, yb + 0.6, 1.7, 1.05)
    spike_panel(c, {l: per["hw"][l] for l in TESTED}, "DS half-width (ms)", clip=(3, 18), logmodel=True)
    F.put(fig, 3.42, yb + 1.98, mixed_words(mi), 2.3, size=5.4, color=F.SOFT)
    # d: BT and IED-class events against the same mouse's DS (PTEN story 6); the border's own 30 IEDs not counted
    yd = yb + 2.42
    rows, none_bt = [], []
    for l in TESTED:
        v = {k: d["hf"][(d["lab"] == l) & (d["kind"] == k) & ~drawn] for k in ("DS", "BT", "IED")}
        if not v["BT"].size:
            none_bt.append(l)
            continue
        ys = [np.median(v["DS"]), np.median(v["BT"]), np.median(v["IED"]) if v["IED"].size >= 3 else np.nan]
        rows.append((l, ys, v["BT"].size))
    gaps = [ys[1] - ys[0] for _l, ys, n_ in rows]
    w_p = st.wilcoxon(gaps).pvalue if len(gaps) >= 5 else np.nan
    npos = sum(g_ > 0 for g_ in gaps)
    F.letter(fig, 0.4, yd + 0.08, "d", ("As in PTEN, borderline events (BT) carry more fast power than the same mouse's DS: %d of "
                                        "%d mice, median %+.1f dB (paired P %s)" if w_p < 0.05 else
                                        "As in PTEN, borderline events (BT) lean toward more fast power than the mouse's DS: %d "
                                        "of %d mice, median %+.1f dB (paired P %s)") % (npos, len(gaps), np.median(gaps), pq(w_p)),
             width=2.95)
    dd = F.axes_in(fig, 0.95, yd + 0.72, 1.9, 0.95)
    wt_lab = []
    for l, ys, n_ in rows:
        ok = [k_ for k_ in range(3) if np.isfinite(ys[k_])]
        few = False                                        # every mouse with a BT is drawn and tested (the user, 11-29)
        dd.plot(ok, [ys[k_] for k_ in ok], color=G.GCOL[GENO[l]], lw=0.6 if few else 0.9, alpha=0.55 if few else 1.0, zorder=2)
        dd.scatter(ok, [ys[k_] for k_ in ok], s=16, facecolor="white" if few else G.GCOL[GENO[l]], edgecolor=G.GCOL[GENO[l]],
                   lw=0.9 if few else 0.4, zorder=3)
        if GENO[l] == "WT":
            wt_lab.append([ys[1], "%s (%d BT%s)" % (l, n_, "" if n_ == 1 else "s")])
    nfew = sum(n_ < 4 for _l, _y, n_ in rows)
    wt_lab.sort(key=lambda t: t[0])
    for i_ in range(1, len(wt_lab)):                       # keep the WT labels apart (at least 1.4 dB)
        wt_lab[i_][0] = max(wt_lab[i_][0], wt_lab[i_ - 1][0] + 1.4)
    for yv, txt in wt_lab:
        dd.text(1.08, yv - 0.5, txt, fontsize=4.8, color=G.GCOL["WT"], va="center")
    dd.set_xticks([0, 1, 2])
    dd.set_xticklabels(["DS", "BT\n(borderline)", "IED"])
    for tl, col in zip(dd.get_xticklabels(), (G.KCOL["DS"], G.KCOL["BT"], G.KCOL["IED"])):
        tl.set_color(col)
    dd.set_xlim(-0.35, 2.3)
    dd.set_ylabel("Fast power at the event,\nmouse median (dB)")
    dd.tick_params(axis="x", length=0)
    dd.set_title("one line a mouse; every mouse with a BT is in the test", fontsize=5.2, color=F.SOFT, loc="left", pad=3)
    nb_words = ", ".join("%d %s" % (sum(GENO[l] == g for l in none_bt), g) for g in GORD if any(GENO[l] == g for l in none_bt))
    dd.text(0.0, -0.42, ("No BT at all under this border: %s mice. " % nb_words if none_bt else "") +
            "IED drawn where a mouse has 3 or more.", transform=dd.transAxes, fontsize=5.0, color=F.SOFT, va="top")
    # e: BT and IED shares under the Tight border, every event; the 30 IEDs it is drawn from not counted
    bt_e = {l: (d["kind"][(d["lab"] == l) & ~drawn] == "BT").astype(float) for l in TESTED}
    ied_e = {l: (d["kind"][(d["lab"] == l) & ~drawn] == "IED").astype(float) for l in TESTED}
    e1 = geno_panel(fig, 3.85, yd + 0.72, 0.75, 0.95, bt_e, "Share of the\nmouse's events (%)", title="Called BT", how="share",
                    short=True)
    e2 = geno_panel(fig, 4.95, yd + 0.72, 0.75, 0.95, ied_e, "", title="Called IED", how="share", short=True)
    for a_ in (e1[0], e2[0]):
        a_.texts[-1].set_fontsize(4.9)
    pbt, pied = e1[1].get("dose"), e2[1].get("dose")
    F.letter(fig, 3.35, yd + 0.08, "e", ("Chosen on WT alone, the border still calls more Hom events borderline (spike P %s) and "
                                         "IED (P %s)" % (pq(pbt), pq(pied))) if (pbt or 1) < 0.05 and (pied or 1) < 0.05 else
             ("The WT-chosen border calls more Hom events borderline and IED (spike level P %s and %s)" % (pq(pbt), pq(pied))),
             width=2.4)
    # f: side by side with PTEN
    yf = yd + 2.05
    pt = list(csv.DictReader(open(os.path.join(ROOT, "..", "PTEN POSTER", "Menus, etc", "DS_Story_Menu_112326", "tables",
                                               "BT_IED_and_fast_power_per_mouse.csv"))))
    PG = (("CTL", "PTEN\ncontrol", F.C_CTL), ("IED-", "PTEN\nIED−", F.C_NEG), ("IED+", "PTEN\nIED+", F.C_POS))
    pten_hf = {k: np.median([float(r_["DS_fast_power_median_dB"]) for r_ in pt if r_["group"] == k and r_["mouse"] != "m7"])
               for k, _w, _c in PG}
    kc_hf = {g: np.median([med["hf"][l] for l in TESTED if GENO[l] == g]) for g in GORD}
    F.letter(fig, 0.4, yf + 0.08, "f", "Side by side with PTEN: PTEN's IED+ mice gain fast power at the DS (%.1f against %.1f dB "
             "in controls); KCNT1 Hom do not (%.1f against WT %.1f) but lose width" % (pten_hf["IED+"], pten_hf["CTL"],
                                                                                   kc_hf["Hom"], kc_hf["WT"]), width=5.2)
    for k, (col_k, col_p, lab_y) in enumerate((("hf", "DS_fast_power_median_dB", "Fast power at the DS,\nmouse median (dB)"),
                                               ("hw", "DS_half_width_median_ms", "DS half-width,\nmouse median (ms)"))):
        ax = F.axes_in(fig, 0.95 + k * 2.6, yf + 0.48, 1.95, 1.08)
        xt, xl = [], []
        groups = [(word, colr, [float(r_[col_p]) for r_ in pt if r_["group"] == gk and r_["mouse"] != "m7"]) for gk, word, colr in PG]
        groups += [("KCNT1\n" + g, G.GCOL[g], [med[col_k][l] for l in TESTED if GENO[l] == g]) for g in GORD]
        ax._dots, ax._cis = [], []
        allv, items = [], []
        for c0 in (0, 3):                                  # each cohort on its own: one-way model on the mice, pooled SD
            coh = groups[c0:c0 + 3]
            xs_ = [i if i < 3 else 0.6 + i for i in range(c0, c0 + 3)]
            nn = np.array([len(v) for _w, _c, v in coh], float)
            mu = np.array([np.mean(v) for _w, _c, v in coh])
            dfw = int(nn.sum() - 3)
            s2 = sum(float(((np.asarray(v) - np.mean(v)) ** 2).sum()) for _w, _c, v in coh) / dfw
            Vc = np.diag(s2 / nn)
            mi_c = pair_tests(mu, Vc, dfw)                 # positions 0, 1, 2 under the WT / Het / Hom keys
            iv, exact = comparison_intervals(mu, Vc, dfw)
            names = [w_.replace("\n", " ") for w_, _c, _v in coh]
            est_c = {names[j]: (float(mu[j]), float(iv[GORD[j]][0]), float(iv[GORD[j]][1])) for j in range(3)}
            keymap = [("WT_Het", 0, 1), ("WT_Hom", 0, 2), ("Het_Hom", 1, 2)]
            audit_bars("3f %s, %s (t test on the mice, df %d)" % ("fast power" if k == 0 else "half-width",
                                                                  "PTEN" if c0 == 0 else "KCNT1", dfw), est_c,
                       dict({"%s_%s" % (names[i_], names[j_]): mi_c[kk] for kk, i_, j_ in keymap}, _exact=exact),
                       groups=names, pairs=[("%s_%s" % (names[i_], names[j_]), names[i_], names[j_]) for _kk, i_, j_ in keymap])
            for j, (word, colr, v) in enumerate(coh):
                ax._dots.append((xs_[j], np.array(v, float), colr))
                ax._cis.append((xs_[j], est_c[names[j]], colr))
                allv += list(v) + list(est_c[names[j]][1:])
                xt.append(xs_[j])
                xl.append(word)
            items += [(xs_[i_], xs_[j_], mi_c[kk]) for kk, i_, j_ in keymap]
        lo_, hi_ = min(allv), max(allv)
        ax.set_xlim(-0.5, 6.1)
        _bracket_rows(ax, items, lo_, hi_, bottom_pad=0.08)
        _place_dots(ax)
        # numbers only where the data are (none in the bracket strip), whole numbers where they fit
        import matplotlib.ticker as mticker
        y0_ = ax.get_ylim()[0]
        top_t = hi_ + 0.06 * (hi_ - lo_)
        tk = mticker.MaxNLocator(nbins=4, steps=[1, 2, 5, 10]).tick_values(y0_, top_t)
        ax.set_yticks([t_ for t_ in tk if y0_ <= t_ <= top_t + 1e-9])
        ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda v, _p: "%g" % v))
        ax.axvline(3.05, color=F.GRID, lw=0.8)
        ax.set_xticks(xt)
        ax.set_xticklabels(xl, fontsize=5.4)
        ax.tick_params(axis="x", length=0)
        ax.set_ylabel(lab_y)
        if k == 0:
            ax.set_title("dots: mice; bars: comparison intervals (t test on the mice, each cohort)", fontsize=5.2,
                         color=F.SOFT, loc="left", pad=3)
    cur = border_stats("curated")["s3"]
    hw31 = float(np.nanmedian(d["hw"][(d["lab"] == "m531") & (d["kind"] == "DS")]))
    textcol(fig, y + 0.0, [
        ("The claim", "PTEN's three Root Canal numbers, on KCNT1: the dentate spike gets briefer with gene dose (Hom median "
                      "%.1f ms, WT %.1f), while its size and its fast power, the number that split PTEN's IED+ and IED− mice, "
                      "stay where WT's are. The borderline events between DS and IED lean the way PTEN's did."
                      % (np.nanmedian([med["hw"][l] for l in TESTED if GENO[l] == "Hom"]),
                         np.nanmedian([med["hw"][l] for l in TESTED if GENO[l] == "WT"]))),
        ("How to read it", "Root Canal's numbers for every DS of the Tight border, read with contacts 42 and 43 rebuilt: "
                           "half-width (ms), amplitude (10–150 Hz, µV), fast power (240–420 Hz in the 33 ms around the event, dB "
                           "over the same contact 150 ms earlier). Half-width's model is on the log (diamond: geometric mean). d: "
                           "each class's median per mouse (m1619's BT median rests on 2 events). d and e leave out the 30 hand-sorted IEDs the "
                           "border is drawn from. f: PTEN's numbers from its DS story menu."),
        ("What it shows", "Half-width: %s. Mouse level: ρ %+.2f, exact P %s. Amplitude (spike P %s) and fast power (P %s) do not "
                          "follow genotype. Other borders: %s."
                          % (mixed_words(mi, "spike level"), rh, pq(ph), pq(pb_[1].get("dose")), pq(pc_[1].get("dose")),
                             check_words("s3"))),
        ("Why it matters", "KCNT1 gain of function adds a sodium-activated potassium current that speeds repolarization; a "
                           "briefer field event is its expected trace. The contrast with PTEN is a finding of its own: PTEN's "
                           "DS gained fast power with IEDs; KCNT1's change shape and place (Story 1) instead."),
        ("Caveats", "Half-width is one of the three numbers the borders sort on, so the border and this story are not independent: "
                    "on the Curated border, which turns about 30%% of every genotype's events, the most IED-like, into BT, the "
                    "trend is gone (ρ %+.2f, spike P %s). A tenth mouse (WT, only 10 DS, not analyzed) has the briefest DS of all "
                    "(%.1f ms). Few BTs under this border (d: %d mice with any, one WT on 2). PTEN and KCNT1 are different cohorts and years."
                    % (cur["rho"], pq(cur["mixed"].get("dose")), hw31, len(gaps))),
        ("To replicate", "DS half-width per mouse. " + power_words(th, "Het_Hom") + "."),
    ])
    F.save(fig, OUT, "%02d_story3_shape" % num)
    return {"hw": th, "hw_exact": (rh, ph), "mixed_hw": mi, "amp_p": pb_[1].get("dose"), "hf_p": pc_[1].get("dose"),
            "bt_gaps": gaps, "bt_p": w_p, "bt_share": (pbt, e1[2]), "ied_share": (pied, e2[2]), "med": med, "pten_hf": pten_hf,
            "kc_hf": kc_hf, "per_hw": {l: per["hw"][l] for l in TESTED}}


# ============================================================================================== how sure: the four borders, power
def page_sure(num, R):
    o, p, s = R["oml"], R["power"], R["shape"]
    n_half = {"outer": n_for_power(g=o["t"]["WT_Hom"]["g"] / 2), "g30": n_for_power(g=p["t_g30"]["WT_Hom"]["g"] / 2),
              "hw": n_for_power(g=s["hw"]["Het_Hom"]["g"] / 2)}
    BS = {b: border_stats(b) for b in ("tight", "pten", "optimized", "curated")}
    order = ("tight", "pten", "optimized", "curated")
    rows = [("1 · Outer layer", "Where the sink ends (spikes); outer-layer share (mice)", "s1"),
            ("2 · Power", "30–60 Hz after ÷ before the DS", "s2"),
            ("2 · Power", "15–30 Hz after ÷ before the DS", "s2_b15"),
            ("3 · Shape", "DS half-width", "s3")]
    held = {k: [b for b in order if (BS[b][k]["mixed"].get("dose") or 1) < 0.05] for _s, _w, k in rows}
    s1_all = len(held["s1"]) == 4
    s2_all = len(held["s2"]) == 4
    s3_n = len(held["s3"])
    fig, y = head_page(num, "HOW SURE · THE FOUR BORDERS, AND A POWER ANALYSIS FOR THE NEXT BATCH",
                       "Spike by spike, Stories 1 and 2 hold on all four IED borders and Story 3 on %d of 4; %d mice a "
                       "genotype would confirm all three at half this round's effect" % (s3_n, max(n_half.values()))
                       if s1_all and s2_all else "How each story fares on the four IED borders", m531=False, key=False)
    F.letter(fig, 0.4, y + 0.08, "a", "Every story on the four borders: the spike-level test (mixed model, gene dose) and the "
             "mouse-level one (Spearman ρ, exact P)", width=5.2)
    cols = [("Tight KCNT1\n(main)", "30 hand-sorted IEDs,\nchosen on WT alone"), ("Direct PTEN", "PTEN's border,\nunchanged"),
            ("Optimized search", "66 IEDs, chosen on\nall genotypes' counts"), ("Curated KCNT1", "all 87 hand-sorted\nIEDs")]
    x0, xw = 2.0, 0.95
    ty = y + 0.45
    F.put(fig, 0.45, ty, "Story", 0.6, size=6.0, weight="bold", color=F.SOFT)
    F.put(fig, 1.0, ty, "Measure", 0.9, size=6.0, weight="bold", color=F.SOFT)
    for j, (cn, sub) in enumerate(cols):
        F.put(fig, x0 + j * xw, ty, cn, xw - 0.05, size=6.0, weight="bold", color=F.INK)
        F.put(fig, x0 + j * xw, ty + 0.25, sub, xw - 0.05, size=5.1, color=F.SOFT)
    ry = ty + 0.62
    F.put(fig, 0.45, ry, "BT / IED in WT, Het, Hom (%)", 1.5, size=5.6, color=F.SOFT)
    for j, b in enumerate(order):
        cl = BS[b]["classes"]
        F.put(fig, x0 + j * xw, ry, "\n".join("%s %.1f / %.1f" % (g, cl[g]["bt"], cl[g]["ied"]) for g in GORD), xw - 0.05, size=5.4,
              color=F.SOFT, line=1.15)
    sure_rows = []
    for i, (story, meas, k) in enumerate(rows):
        yy = ry + 0.55 + i * 0.4
        F.put(fig, 0.45, yy, story, 0.6, size=6.1, weight="bold")
        F.put(fig, 1.0, yy, meas, 0.95, size=5.7)
        got = []
        for j, b in enumerate(order):
            r_ = BS[b][k]
            md = r_["mixed"]
            ps, rho, pm = md.get("dose"), r_["rho"], r_["p"]
            dag = " †" if gee_used(md) else ""
            ok = ps is not None and ps < 0.05
            F.put(fig, x0 + j * xw, yy, "spike P %s %s%s\nρ %+.2f, P %s %s" % (pq(ps), stars(ps), dag, rho, pq(pm), stars(pm)),
                  xw - 0.05, size=5.8, color="#2171B5" if ok else F.INK, weight="bold" if ok else "normal", line=1.15)
            got.append((b, ps, rho, pm))
        sure_rows.append((story, meas, got))
    anyg = any(gee_used(BS[b][k]["mixed"]) for b in order for _s, _w, k in rows)
    F.put(fig, 0.45, ry + 0.55 + 4 * 0.4 + 0.02, "Blue: spike-level P < 0.05, the main test (every DS, the mouse as a random "
          "effect, gene dose as a linear term; half-width on the log). Mouse level: Spearman with gene dose, exact P over all 1,260 "
          "relabelings of the nine mice. The Optimized border was chosen by looking at Het and Hom counts, so its BT / IED rates "
          "are not a finding." + (" †: GEE where the mixed model did not converge (P too small with 9 mice)." if anyg else ""),
          5.25, size=5.5, color=F.SOFT)
    # b: power curves
    yb = y + 3.95
    F.letter(fig, 0.4, yb + 0.08, "b", "Statistical power for the next batch: WT against Hom (Het against Hom for half-width), "
             "at this round's effect and at half of it", width=5.2)
    ax = F.axes_in(fig, 0.95, yb + 0.55, 2.4, 1.5)
    ns = np.arange(3, 21)
    curves = [("Outer-layer share", o["t"]["WT_Hom"]["g"], "#a0522d"),
              ("30–60 Hz after ÷ before", p["t_g30"]["WT_Hom"]["g"], "#2171B5"),
              ("Half-width (Het–Hom)", s["hw"]["Het_Hom"]["g"], "#6a3d9a")]
    ptab = []
    for nm, g, colr in curves:
        ax.plot(ns, power_curve(g / 2, ns), color=colr, lw=1.6, label=um("%s, Hedges g %+.1f" % (nm, g)))
        ax.plot(ns, power_curve(g, ns), color=colr, lw=0.8, ls=(0, (2, 1.6)))
        ptab.append((nm, g, n_for_power(g=g), n_for_power(g=g / 2)))
    ax.axhline(0.8, color=F.FAINT, lw=0.7, ls=":")
    ax.text(20.3, 0.8, "80%", fontsize=5.5, color=F.SOFT, va="center")
    ax.set_xlim(3, 20)
    ax.set_ylim(0, 1.02)
    ax.set_xticks([4, 6, 8, 10, 12, 15, 20])
    ax.set_xlabel("Mice per genotype")
    ax.set_ylabel("Chance of P < 0.05\n(power, two-sided)")
    ax.legend(loc="lower right", fontsize=5.2, frameon=False, handlelength=1.4)
    ax.text(0.97, 0.32, "solid: half this round's effect\ndashed: this round's effect", transform=ax.transAxes, fontsize=5.3,
            color=F.SOFT, va="bottom", ha="right")
    tx = 3.75
    F.put(fig, tx, yb + 0.55, "Mice per genotype for 80% power", 1.9, size=6.3, weight="bold")
    F.put(fig, tx, yb + 0.79, "measure", 1.0, size=5.7, color=F.SOFT, weight="bold")
    F.put(fig, tx + 1.12, yb + 0.79, "this round", 0.5, size=5.7, color=F.SOFT, weight="bold")
    F.put(fig, tx + 1.62, yb + 0.79, "half", 0.4, size=5.7, color=F.SOFT, weight="bold")
    for i, (nm, g, n1, n2) in enumerate(ptab):
        yy = yb + 0.99 + i * 0.3
        F.put(fig, tx, yy, nm, 1.08, size=5.8)
        F.put(fig, tx + 1.12, yy, "%s" % n1, 0.45, size=5.9, weight="bold")
        F.put(fig, tx + 1.62, yy, "%s" % n2, 0.4, size=5.9, weight="bold")
    F.put(fig, tx, yb + 2.0, "Gene-dose trend (Spearman), mice in all at half the effect: outer layer %d, 30–60 Hz %d, "
          "half-width %d." % (n_for_power(rho=o["t"]["dose"]["rho"] / 2), n_for_power(rho=p["t_g30"]["dose"]["rho"] / 2),
                              n_for_power(rho=s["hw"]["dose"]["rho"] / 2)), 1.95, size=5.7, color=F.INK)
    # c: what did not hold
    yc = yb + 2.6
    F.letter(fig, 0.4, yc + 0.08, "c", "What did not hold (one line each)", width=5.2)
    mua = p["mix_all"]["mua"]
    nulls = [
        "Fast power at the DS, PTEN's signal: WT %s dB, Het %s, Hom %s (gene dose, spike level P %s)."
        % (rng_txt(s["med"]["hf"], "WT", "%.1f"), rng_txt(s["med"]["hf"], "Het", "%.1f"), rng_txt(s["med"]["hf"], "Hom", "%.1f"),
           pq(s["hf_p"])),
        "DS amplitude: no genotype trend (gene dose, spike level P %s)." % pq(s["amp_p"]),
        "Slow rhythms around the DS (1–4 and 4–12 Hz after over before): no trend at any depth (family P %s)."
        % pq(p["slow_family"][1]),
        "Multi-unit firing after the DS: ρ %+.2f, exact P %s; spike level P %s%s." % (
            p["bands"][6][1], pq(p["bands"][6][2]), pq(mua.get("dose")), " (GEE, direction only)" if gee_used(mua) else ""),
        "Het against Hom in Story 1: where the sink ends P %s, the outer-layer share P %s; the big step is WT against both mutants."
        % (pq(o["mixed"].get("Het_Hom")), pq(o["mixed_share"].get("Het_Hom"))),
    ]
    yy = yc + 0.42
    for s_ in nulls:
        yy += F.put(fig, 0.6, yy, "·  " + s_, 5.0, size=6.2) + 0.06
    textcol(fig, y + 0.0, [
        ("How the checks were made", "Every story was found on round 3's events, then read without change on four IED borders "
                                     "applied to the same events: every event read once with contacts 42 and 43 rebuilt, none "
                                     "taken out of the pool; each border only decides which events count as DS. The layers are "
                                     "held fixed per recording across borders."),
        ("Why the Tight border is the main one", "It is chosen by a rule that never looks at Het or Hom (the 30 hand-sorted "
                                                 "IEDs farthest from the WT DS), and it keeps WT's BT share near PTEN's (0.8% "
                                                 "against 1.0%). The Optimized border was tuned on all genotypes' counts; the "
                                                 "Curated border turns about 30% of WT events into BT."),
        ("What the checks say", "Stories 1 and 2 hold spike by spike on every border. Story 3 holds on %s and fails on %s: "
                                "half-width is one of the numbers the borders sort on, so it moves with the border."
                                % (", ".join(SHORT[b] for b in held["s3"]) or "none",
                                   ", ".join(SHORT[b] for b in order if b not in held["s3"]) or "none")),
        ("Power, plainly", "With two WT mice, any WT effect size is uncertain and likely too large; plan on the half-effect "
                           "column. Rank tests need at least 4 mice a genotype to reach P < 0.05 at all."),
        ("A plan for the next batch", "One planned test a story, each by genotype in this round's direction: the share of DS "
                                      "reaching the outer molecular layer (Story 1), 30–60 Hz after ÷ before (Story 2), DS half-width (Story "
                                      "3). At half this round's effect that needs %d, %d and %d mice a genotype."
                                      % (n_half["outer"], n_half["g30"], n_half["hw"])),
    ])
    F.save(fig, OUT, "%02d_how_sure" % num)
    return {"rows": sure_rows, "power": ptab, "held": held, "n_half": n_half}


# ============================================================================================== page 1: the menu
def page_menu(num, R):
    G._PAGE[0] = num - 1
    CUR["page"] = "page %d" % num
    o, p, s, h = R["oml"], R["power"], R["shape"], R["sure"]
    fig, y = G.page("KCNT1 DS STORY MENU · TIGHT KCNT1 IED BORDER · 2026-11-29",
                    "KCNT1 dentate spikes: where the spike's current lands, what follows it, and its shape all change with "
                    "gene dose")
    para = ("In KCNT1 (Y796H) gain-of-function mice the dentate spike changes with gene dose. Its current sink spills past the "
            "middle molecular layer into the outer molecular layer, the layer hilar SST cells guard (Story 1). The rise of fast "
            "activity that follows each spike in WT and Het dentate gyri, the interneurons' answer, is gone in Hom (Story 2, the "
            "power analysis). And the spike gets briefer, while PTEN's signal, fast power at the DS, does not move (Story 3). "
            "Read together: the dentate's inhibitory shield gives way, the poster's conclusion, seen in the dentate spike itself.")
    y += F.put(fig, 0.5, y, para, 7.4, size=8.0) + 0.2
    menu = [
        ("2", "Story 1 · Place", "The sink spills into the outer molecular layer",
         "DS whose sink reaches the outer layer: WT %s%%, Het %s%%, Hom %s%%. Spike level: the share P %s, where the sink ends P "
         "%s; mouse level ρ %+.2f, exact P %s."
         % (rng_txt(o["share"], "WT"), rng_txt(o["share"], "Het"), rng_txt(o["share"], "Hom"), pq(o["mixed_share"].get("dose")),
            pq(o["mixed"].get("dose")), o["rho"], pq(o["p"]))),
        ("3", "Story 2 · Power", "The fast answer to each DS is gone in Hom",
         "30–60 Hz after over before: spike level P %s; mouse level ρ %+.2f, exact P %s; at every depth, fast-band family P %s."
         % (pq(p["mixed_g30"].get("dose")), p["bands"][3][1], pq(p["bands"][3][2]), pq(p["fast_family"][1]))),
        ("4", "Story 3 · Shape", "Briefer DS; PTEN's signal, fast power, unchanged",
         "Half-width Hom %s ms against WT %s; spike level P %s; mouse level ρ %+.2f, exact P %s. Fast power at the DS does not "
         "follow genotype. Half-width is one of the numbers the borders sort on, so this story moves with the border (page 5)."
         % (rng_txt(s["med"]["hw"], "Hom", "%.1f"), rng_txt(s["med"]["hw"], "WT", "%.1f"), pq(s["mixed_hw"].get("dose")),
            s["hw_exact"][0], pq(s["hw_exact"][1]))),
        ("5", "How sure", "The four IED borders; a power analysis for the next batch",
         "Spike by spike, Story 1 holds on %d of 4 borders, Story 2 on %d of 4 and Story 3 on %d of 4%s. At half this round's "
         "effect, %d mice a genotype would confirm all three."
         % (len(h["held"]["s1"]), len(h["held"]["s2"]), len(h["held"]["s3"]),
            "" if len(h["held"]["s3"]) == 4 else " (not on %s)" % ", ".join(SHORT[b] for b in ("tight", "pten", "optimized", "curated")
                                                                          if b not in h["held"]["s3"]),
            max(h["n_half"].values()))),
    ]
    F.put(fig, 0.5, y, "The menu", 7.4, size=9.5, weight="bold")
    y += 0.3
    for pg, kick, ttl, body in menu:
        F.put(fig, 0.5, y, pg, 0.3, size=9, weight="bold", color=G.GCOL["Hom"])
        F.put(fig, 0.85, y, kick.upper(), 2.0, size=6.5, weight="bold", color=G.GCOL["Hom"])
        y += 0.17
        y += F.put(fig, 0.85, y, ttl, 6.9, size=8.6, weight="bold") + 0.02
        y += F.put(fig, 0.85, y, body, 6.9, size=7.0, color=F.INK) + 0.16
    y += 0.05
    F.put(fig, 0.5, y, "At a glance: one number a story, one dot a mouse", 7.4, size=9.5, weight="bold")
    legend_mice(fig, 0.55, y + 0.25)
    yy = y + 0.85
    geno_panel(fig, 1.0, yy, 1.5, 1.45, o["per_share"], "DS whose sink reaches the\nouter molecular layer (%)",
               title="Story 1 · outer layer", how="share")
    geno_panel(fig, 3.55, yy, 1.5, 1.45, p["per_g30"], "30–60 Hz power after ÷\nbefore the DS (log2)",
               title="Story 2 · the fast answer", ref=0.0)
    geno_panel(fig, 6.1, yy, 1.5, 1.45, s["per_hw"], "DS half-width (ms)", title="Story 3 · shape", log=True)
    y = yy + 2.0
    F.put(fig, 0.5, y, "How things were done", 7.4, size=9.5, weight="bold")
    y += 0.28
    how = [
        ("Mice", "9 KCNT1 Y796H mice, one baseline recording each: 2 WT, 4 Het (one copy of the variant) and 3 Hom (two "
                 "copies). A tenth (WT) had only 10 DS and is not analyzed."),
        ("Events", "All 4,708 Lock events, every one read with contacts 42 and 43 rebuilt from their neighbors (Root Canal's "
                   "amplitude, fast power and half-width included); none taken out of the pool. Each event is DS, BT, IED or "
                   "outside by two borders: the WT DS border (a hull around every WT event, 5% grace) and the Tight KCNT1 IED "
                   "border (a hull around the 30 hand-sorted Hom IEDs farthest from the WT DS, 5% grace), with the Halo rule. "
                   "WT BT 0.8%, Het 1.2%, Hom 2.8%."),
        ("Depth", "Each recording's own layers, from its DS: each blade of the dentate gyrus scaled from its granule cell layer "
                  "(0) to the DS's main sink (1), about %d µm; past 1.3 is the outer molecular layer. The shank is cut into "
                  "named layers (beyond each blade's sink, each blade, the hilus). Set once and held for every border."
                  % round(o.get("um_per_unit", 127), -1)),
        ("Power", "CSD band power around each DS (Hilbert envelopes; Morlet wavelets from 20 to 250 Hz for the maps), 50–150 "
                  "ms after over 150–50 ms before the same DS."),
        ("Stats", "Spike level, the main test: every DS, a linear mixed model with the mouse as a random effect (REML; the "
                  "converged fit with the highest likelihood over four optimizers); error bars are comparison "
                  "intervals from that same fit, built so two do not overlap exactly when the pair's test gives P < 0.05 (narrower "
                  "than 95% intervals of each mean, which can overlap even when two genotypes differ). Mouse level: gene dose as Spearman ρ with its "
                  "exact P over all 1,260 relabelings of the nine mice; pairs by the menu's tests (the smallest P of "
                  "Mann-Whitney exact, Welch t and Student t). No correction; effect sizes given. Exploratory."),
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
    out.set_metadata({"title": "KCNT1 dentate spikes on the Tight KCNT1 IED border: a menu of stories",
                      "subject": "KCNT1 DS story menu, Tight border, 2026-11-29", "author": "Barry Lab"})
    out.save(PDF, garbage=3, deflate=True)
    print(out.page_count, "pages ->", PDF)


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
    write_audit(os.path.join(OUT, "bars_audit.txt"))
    print({k: list(v.keys()) for k, v in res.items()})
