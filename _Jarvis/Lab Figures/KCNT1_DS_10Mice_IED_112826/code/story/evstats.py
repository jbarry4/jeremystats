"""Spike-level (event-level) statistics for the story figures, beside the mouse-level ones, as the PTEN menus did.

Two kinds, and both are reported, because they answer different questions:
  pooled   every event of a genotype together: Mann-Whitney (two-sided) for a number, Fisher's exact test for a yes / no.
           This is what the PTEN menus' event-level P values were (e.g. 'BT fast power P 9.3e-09'). It treats events as
           independent, so with thousands of events it reaches very small P easily.
  mixed    the same comparison with the mouse as a random effect (events nested in mice): a linear mixed model for a
           number (statsmodels MixedLM, random intercept per mouse), a GEE logistic model with exchangeable correlation
           within mouse for a yes / no. This asks whether the genotypes differ beyond how much mice differ from each other,
           so it is the honest event-level test; with 9 mice it is close to the mouse-level test.
Stars: * P < 0.05, ** P < 0.01, *** P < 0.001.
"""
import warnings

import numpy as np
import pandas as pd
from scipy import stats as st

warnings.filterwarnings("ignore")
GENO = {"m1619": "WT", "m526": "WT", "m531": "WT", "m1609": "Het", "m576": "Het", "m1606": "Het", "m530": "Het", "m1603": "Hom",
        "m306": "Hom", "m1604": "Hom"}
TESTED = ["m1619", "m526", "m1609", "m576", "m1606", "m530", "m1603", "m306", "m1604"]
PAIRS = (("WT", "Het"), ("WT", "Hom"), ("Het", "Hom"))
DOSE = {"WT": 0, "Het": 1, "Hom": 2}


def stars(p):
    return "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""


def pf(p):
    if p is None or not np.isfinite(p):
        return "n/a"
    if p < 0.001:
        return "%.1e" % p
    return "%.3f" % p if p < 0.01 else "%.2f" % p


def frame(per_mouse):
    """per_mouse: {lab: array of event values} -> long table (value, mouse, geno, dose), m531 left out (under 20 events)."""
    rows = []
    for l in TESTED:
        v = np.asarray(per_mouse.get(l, []), float)
        v = v[np.isfinite(v)]
        rows.append(pd.DataFrame({"value": v, "mouse": l, "geno": GENO[l], "dose": DOSE[GENO[l]]}))
    return pd.concat(rows, ignore_index=True)


def pooled_number(df):
    out = {}
    for a, b in PAIRS:
        x, y = df.value[df.geno == a], df.value[df.geno == b]
        out[a + "_" + b] = float(st.mannwhitneyu(x, y, alternative="two-sided").pvalue)
    out["dose"] = float(st.spearmanr(df.dose, df.value)[1])
    return out


def mixed_number(df):
    """Random intercept per mouse. P for each pair (a contrast of the fitted genotype means) and for a linear dose term."""
    import statsmodels.formula.api as smf
    out = {}
    import statsmodels.api as sm

    def fit(f):
        """The mixed model (random intercept per mouse); where it does not converge, a Gaussian GEE with exchangeable
        correlation within mouse (the same question, robust standard errors), and the model used is said."""
        try:
            m = smf.mixedlm(f, df, groups=df["mouse"]).fit(reml=True)
            if m.converged and np.all(np.isfinite(m.pvalues.values[:-1])):
                return m, "mixed"
        except Exception:                             # noqa: BLE001
            pass
        g = smf.gee(f, "mouse", df, family=sm.families.Gaussian(), cov_struct=sm.cov_struct.Exchangeable()).fit()
        return g, "gee"

    def pv(m, key):
        names = m.params.index
        return float(m.pvalues[[n for n in names if key in n][0]])
    try:
        m, k1 = fit("value ~ C(geno, Treatment('WT'))")
        out["WT_Het"], out["WT_Hom"] = pv(m, "T.Het"), pv(m, "T.Hom")
        m2, k2 = fit("value ~ C(geno, Treatment('Het'))")   # Het as the reference
        out["Het_Hom"] = pv(m2, "T.Hom")
        d, k3 = fit("value ~ dose")
        out["dose"] = float(d.pvalues["dose"])
        out["model"] = "/".join(sorted({k1, k2, k3}))
    except Exception as exc:                          # noqa: BLE001
        out["error"] = str(exc)
    return out


def pooled_binary(df):
    out = {}
    for a, b in PAIRS:
        x, y = df.value[df.geno == a], df.value[df.geno == b]
        tab = [[int(x.sum()), int((1 - x).sum())], [int(y.sum()), int((1 - y).sum())]]
        out[a + "_" + b] = float(st.fisher_exact(tab)[1])
    return out


def gee_binary(df):
    """Logistic GEE, exchangeable correlation within mouse: P for each pair and for a dose term."""
    import statsmodels.api as sm
    import statsmodels.formula.api as smf
    out = {}
    try:
        fam, cov = sm.families.Binomial(), sm.cov_struct.Exchangeable()
        m = smf.gee("value ~ C(geno, Treatment('WT'))", "mouse", df, family=fam, cov_struct=cov).fit()
        names = m.params.index
        het = [n for n in names if "Het" in n][0]
        hom = [n for n in names if "Hom" in n][0]
        out["WT_Het"] = float(m.pvalues[het])
        out["WT_Hom"] = float(m.pvalues[hom])
        m2 = smf.gee("value ~ C(geno, Treatment('Het'))", "mouse", df, family=fam, cov_struct=sm.cov_struct.Exchangeable()).fit()
        out["Het_Hom"] = float(m2.pvalues[[n for n in m2.params.index if "Hom" in n][0]])
        d = smf.gee("value ~ dose", "mouse", df, family=fam, cov_struct=sm.cov_struct.Exchangeable()).fit()
        out["dose"] = float(d.pvalues["dose"])
    except Exception as exc:                          # noqa: BLE001
        out["error"] = str(exc)
    return out


def brackets(ax, pairs, x_of, top, step, fs, color="#1E1E1E", lw=1.1):
    """Significance brackets above the data: pairs = [(a, b, p)], drawn only for P < 0.05, shortest span lowest; x_of: group
    -> x position; top: the data's top in y units; step: the gap between brackets in y units. Returns the new top."""
    sig = [t for t in pairs if t[2] is not None and np.isfinite(t[2]) and t[2] < 0.05]
    sig.sort(key=lambda t: abs(x_of[t[1]] - x_of[t[0]]))
    y = top + step * 0.6
    for t in sig:
        a, b, p = t[:3]
        second = t[3] if len(t) > 3 else None       # a second test's P, written in brackets after the first's stars
        lab = stars(p) if second is None else "%s (%s)" % (stars(p), stars(second) or "n.s.")
        x0, x1 = x_of[a], x_of[b]
        ax.plot([x0, x0, x1, x1], [y - step * 0.25, y, y, y - step * 0.25], color=color, lw=lw, clip_on=False, solid_capstyle="butt")
        ax.text((x0 + x1) / 2, y + step * 0.02, lab, ha="center", va="bottom", fontsize=fs, color=color, clip_on=False)
        y += step
    return y
