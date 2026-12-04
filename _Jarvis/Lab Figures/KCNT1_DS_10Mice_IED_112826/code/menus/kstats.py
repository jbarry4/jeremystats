"""The KCNT1 menu's tests, one number per mouse (the rules of the PTEN menus: exploratory, the smallest P of the
applicable tests, effect sizes, no correction).

  dose        gene dose (WT 0, Het 1, Hom 2): Spearman (exact over every ordering up to 9 mice, else 200,000 random
              orderings), Kendall tau-b, Pearson
  pairs       WT against Het, WT against Hom, Het against Hom, WT against mutant (Het and Hom): Mann-Whitney (exact),
              Welch t and Student t (the t tests only when both groups vary); effect: Hedges g and the ratio of means
  three       WT, Het, Hom: one-way ANOVA and Kruskal-Wallis (the ordered trend WT < Het < Hom is the dose test's Kendall)
  female      gene dose within the female mice only (Spearman exact)

Every P is two-sided. A group needs 2 mice with a value for a pair test, and the dose test needs 4.
"""
import itertools
import math

import numpy as np
from scipy import stats as st

PAIRS = (("WT", "Het"), ("WT", "Hom"), ("Het", "Hom"), ("WT", "mutant"))
_PERM = {}


def perms(n):
    if n not in _PERM:
        _PERM[n] = np.array(list(itertools.permutations(range(n))), dtype=np.int8)
    return _PERM[n]


def spearman_perm(x, y, n_mc=200000, seed=0):
    x, y = np.asarray(x, float), np.asarray(y, float)
    rx, ry = st.rankdata(x), st.rankdata(y)
    cx, cy = rx - rx.mean(), ry - ry.mean()
    den = math.sqrt(float((cx ** 2).sum() * (cy ** 2).sum()))
    if den == 0:
        return np.nan, np.nan
    rho = float(cx @ cy / den)
    n = len(y)
    if n <= 9:
        null = (cy[perms(n)] @ cx) / den
    else:
        rng = np.random.default_rng(seed)
        idx = np.argsort(rng.random((n_mc, n)), axis=1)
        null = (cy[idx] @ cx) / den
    return rho, float((np.abs(null) >= abs(rho) - 1e-12).mean())


def jt_exact(groups):
    """Jonckheere-Terpstra for an ordered alternative (two-sided), by permutation of the labels."""
    vals = np.concatenate(groups)
    lab = np.concatenate([np.full(len(g), i) for i, g in enumerate(groups)])

    def stat(lb):
        s = 0.0
        for i in range(len(groups)):
            for j in range(i + 1, len(groups)):
                a, b = vals[lb == i], vals[lb == j]
                s += float(((b[None, :] > a[:, None]).sum() + 0.5 * (b[None, :] == a[:, None]).sum()))
        return s
    obs = stat(lab)
    n = vals.size
    if n <= 9:
        P = perms(n)
        null = np.array([stat(lab[p]) for p in P])
    else:
        rng = np.random.default_rng(1)
        null = np.array([stat(rng.permutation(lab)) for _ in range(20000)])
    mu = null.mean()
    return obs, float((np.abs(null - mu) >= abs(obs - mu) - 1e-9).mean())


def hedges(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    na, nb = a.size, b.size
    if na < 2 or nb < 2:
        return np.nan
    sp = math.sqrt(((na - 1) * a.var(ddof=1) + (nb - 1) * b.var(ddof=1)) / (na + nb - 2))
    if sp == 0:
        return np.nan
    g = (b.mean() - a.mean()) / sp
    return g * (1 - 3.0 / (4 * (na + nb) - 9))


def two(a, b):
    """b against a."""
    a, b = [x for x in a if np.isfinite(x)], [x for x in b if np.isfinite(x)]
    if len(a) < 2 or len(b) < 2 or np.ptp(a + b) == 0:
        return None
    ps = {"Mann-Whitney": float(st.mannwhitneyu(b, a, alternative="two-sided", method="exact").pvalue)}
    if np.std(a) > 0 and np.std(b) > 0:
        ps["Welch t"] = float(st.ttest_ind(b, a, equal_var=False).pvalue)
        ps["Student t"] = float(st.ttest_ind(b, a, equal_var=True).pvalue)
    ps = {k: p for k, p in ps.items() if np.isfinite(p)}
    k = min(ps, key=ps.get)
    ma, mb = float(np.mean(a)), float(np.mean(b))
    return {"p": ps[k], "test": k, "p_all": ps, "g": hedges(a, b), "ratio": mb / ma if ma != 0 else np.nan, "diff": mb - ma,
            "mean_a": ma, "mean_b": mb, "n_a": len(a), "n_b": len(b)}


def run(values, geno, dose, sex):
    """values, geno, dose, sex: dicts keyed by mouse. Returns every test the numbers allow."""
    labs = [l for l in values if np.isfinite(values[l])]
    out = {"n": len(labs)}
    if len(labs) >= 4:
        x, y = [dose[l] for l in labs], [values[l] for l in labs]
        if np.ptp(y) > 0 and np.ptp(x) > 0:
            rho, p_s = spearman_perm(x, y)
            kt = st.kendalltau(x, y)
            try:
                p_p = float(st.pearsonr(x, y)[1])
            except Exception:  # noqa: BLE001
                p_p = np.nan
            ps = {"Spearman": p_s, "Kendall": float(kt.pvalue), "Pearson": p_p}
            ps = {k: p for k, p in ps.items() if np.isfinite(p)}
            k = min(ps, key=ps.get)
            out["dose"] = {"rho": rho, "tau": float(kt.correlation), "p": ps[k], "test": k, "p_all": ps}
    by = {g: [values[l] for l in labs if geno[l] == g] for g in ("WT", "Het", "Hom")}
    by["mutant"] = by["Het"] + by["Hom"]
    for a, b in PAIRS:
        r = two(by[a], by[b])
        if r is not None:
            out["%s_%s" % (a, b)] = r
    gs = [np.array(by[g]) for g in ("WT", "Het", "Hom")]
    if all(g.size >= 2 for g in gs) and np.ptp(np.concatenate(gs)) > 0:
        ps = {}
        try:
            ps["ANOVA"] = float(st.f_oneway(*gs).pvalue)
        except Exception:  # noqa: BLE001
            pass
        try:
            ps["Kruskal-Wallis"] = float(st.kruskal(*gs).pvalue)
        except Exception:  # noqa: BLE001
            pass
        ps = {k: p for k, p in ps.items() if np.isfinite(p)}
        if ps:
            k = min(ps, key=ps.get)
            out["three"] = {"p": ps[k], "test": k, "p_all": ps}
    fem = [l for l in labs if sex.get(l) == "F"]
    if len(fem) >= 4 and np.ptp([dose[l] for l in fem]) > 0 and np.ptp([values[l] for l in fem]) > 0:
        rho, p = spearman_perm([dose[l] for l in fem], [values[l] for l in fem])
        out["female"] = {"rho": rho, "p": p, "n": len(fem)}
    return out


def best(t):
    """The contrast with the smallest P: (name, P)."""
    cands = [(k, t[k]["p"]) for k in ("dose", "WT_Het", "WT_Hom", "Het_Hom", "WT_mutant", "three") if k in t]
    return min(cands, key=lambda c: c[1]) if cands else (None, np.nan)


def stars(p):
    return "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
