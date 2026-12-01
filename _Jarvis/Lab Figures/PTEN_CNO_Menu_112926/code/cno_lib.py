"""Shared pieces of the PTEN CNO supplement (2026-11-29): the mice, the Root Canal events of both sessions, the
Jeremy menu's generous tests, the paired and per-mouse tests the CNO questions need, and the event-level models.

Read only. Everything the pages draw comes through here.
"""
import glob
import json
import math
import os
import warnings

import numpy as np
from scipy import stats as st

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(ROOT, "data")
SNAP = r"c:\Users\info\Desktop\JeremyStats\_Jarvis\app\GUI_logs\artifacts\snap"
CM = json.load(open(os.path.join(HERE, "cmice.json"), encoding="utf-8"))
MICE = {m["lab"]: m for m in CM["mice"]}
META = {m["lab"]: m for m in json.load(open(os.path.join(DATA, "pten_frozen", "battery", "meta.json"), encoding="utf-8"))}
# the 13 mice in every test, in the menu's order (controls, then IED-, then IED+, each by knockout)
LABS = [m["lab"] for m in CM["mice"] if m["test"]]
CTL = [l for l in LABS if MICE[l]["subgroup"] == "CTL"]
NEG = [l for l in LABS if MICE[l]["subgroup"] == "IED-"]
POS = [l for l in LABS if MICE[l]["subgroup"] == "IED+"]
PT = NEG + POS
KO = {l: float(META[l]["ko"]) for l in LABS}
LOW = [l for l in PT if KO[l] < 10]
HIGH = [l for l in PT if KO[l] >= 15]
# baseline minutes: the Jeremy menu's (the baseline recording's length); CNO minutes: the CNO recording's
BASE_MIN = {l: float(META[l]["dur_min"]) for l in LABS}
CNO_MIN = {m["lab"]: float(m["cno_dur_s"]) / 60.0 for m in CM["mice"]}
KIND = {"ds": "DS", "halo_ds": "DS", "both": "BT", "halo_amb": "BT", "pspike": "IED", "halo_pspike": "IED", "neither": "far"}
KIND_STRICT = {"ds": "DS", "both": "BT", "pspike": "IED", "neither": "far"}
# the Root Canal runs: baseline (the Jeremy menu's) and CNO (made 2026-11-29)
RUNS = {("base", "halo"): ("6fa7fef7b7a3", 5), ("base", "strict"): ("a7eee6a6ca9f", 4)}
C2 = json.load(open(os.path.join(DATA, "c2_ids.json")))
RUNS[("cno", "halo")] = (C2["halo"], C2["halo_run_v"])
RUNS[("cno", "strict")] = (C2["strict"], C2["strict_run_v"])
BASE_GID = {l: MICE[l]["base_gid"] for l in MICE}
CNO_GID = {l: MICE[l]["cno_gid"] for l in MICE}


def _f(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return float("nan")
    return x if math.isfinite(x) else float("nan")


# ------------------------------------------------------------------ Root Canal events
_EV = {}


def events(session, wf="halo"):
    """Every event of the run: dict of arrays (lab, t, amp, hf, hw, cls, kind), labs named as in cmice / the menu."""
    key = (session, wf)
    if key in _EV:
        return _EV[key]
    aid, v = RUNS[key]
    f = glob.glob(os.path.join(SNAP, aid, "v%d__*.json" % v))[0]
    run = json.load(open(f, encoding="utf-8"))["run"]
    cc = run["cols"]
    gids = cc["gids"]
    g = np.array([gids[k] for k in cc["g"]])
    lab_of = {}
    for lab, m in MICE.items():
        lab_of[m["base_gid" if session == "base" else "cno_gid"]] = lab
    if session == "base":
        # the baseline pool also holds m1, m3, m7, m6 and m51; name them from the menu's gid list
        lab_of.update({"s45bae70722f2": "m1", "s500a5aec223e": "m7", "sd0d0bded958b": "m3", "sd94396e874c7": "m51",
                       "s9eb56573e0b4": "m6"})
        lab_of["sd42a6992b76c"] = "m59"
    labs = np.array([lab_of.get(x, "?") for x in g])
    cls = np.array([str(x) for x in cc["cls"]])
    km = KIND if wf == "halo" else KIND_STRICT
    out = {"lab": labs, "gid": g, "t": np.asarray(cc["t"], float), "amp": np.asarray(cc["amp"], float),
           "hf": np.asarray(cc["hf"], float), "hw": np.asarray(cc["hw"], float), "cls": cls,
           "kind": np.array([km.get(x, "none") for x in cls]), "counts": run.get("counts")}
    _EV[key] = out
    return out


def counts(session, wf="halo"):
    """{lab: {DS, BT, IED, far, n}}"""
    e = events(session, wf)
    out = {}
    for lab in set(e["lab"]):
        sel = e["lab"] == lab
        k = e["kind"][sel]
        out[lab] = {c: int((k == c).sum()) for c in ("DS", "BT", "IED", "far")}
        out[lab]["n"] = int(sel.sum())
    return out


# ------------------------------------------------------------------ the menu's generous tests (stats_lib, unchanged)
def two(a, b):
    """b against a. Every applicable two-group test; generous = smallest P (Brunner-Munzel only from 10 a group)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    out = {"n_a": int(a.size), "n_b": int(b.size), "mean_a": float(a.mean()), "mean_b": float(b.mean())}
    ps = {}
    try:
        u = st.mannwhitneyu(b, a, alternative="two-sided", method="exact" if a.size + b.size <= 30 else "auto")
        ps["Mann-Whitney"] = float(u.pvalue)
    except Exception:  # noqa: BLE001
        pass
    for name, fn in (("Welch t", lambda: st.ttest_ind(b, a, equal_var=False).pvalue),
                     ("Student t", lambda: st.ttest_ind(b, a, equal_var=True).pvalue),
                     ("Brunner-Munzel", lambda: st.brunnermunzel(b, a).pvalue)):
        try:
            ps[name] = _f(fn())
        except Exception:  # noqa: BLE001
            ps[name] = float("nan")
    sp = math.sqrt(((a.size - 1) * a.var(ddof=1) + (b.size - 1) * b.var(ddof=1)) / max(a.size + b.size - 2, 1)) \
        if a.size > 1 and b.size > 1 else float("nan")
    d = (b.mean() - a.mean()) / sp if sp and math.isfinite(sp) and sp > 0 else float("nan")
    J = 1 - 3 / (4 * (a.size + b.size) - 9) if a.size + b.size > 3 else 1.0
    out["hedges_g"] = float(d * J) if math.isfinite(d) else float("nan")
    usable = {k: v for k, v in ps.items() if math.isfinite(v) and not (k == "Brunner-Munzel" and min(a.size, b.size) < 10)}
    if usable:
        k = min(usable, key=usable.get)
        out["p"], out["test"] = usable[k], k
    else:
        out["p"], out["test"] = float("nan"), ""
    out["effect"] = out["hedges_g"]
    out.update({"p_" + k: v for k, v in ps.items()})
    return out


def corr(x, y):
    """y against x. Spearman (exact over every permutation for n <= 9 without ties), Pearson, Kendall; smallest P."""
    import itertools
    x, y = np.asarray(x, float), np.asarray(y, float)
    n = x.size
    out = {"n": int(n)}
    rx, ry = st.rankdata(x), st.rankdata(y)
    rho = float(np.corrcoef(rx, ry)[0, 1]) if np.ptp(rx) > 0 and np.ptp(ry) > 0 else float("nan")
    ps = {}
    if math.isfinite(rho):
        if n <= 9 and np.unique(x).size == n and np.unique(y).size == n:
            cx, cy = rx - rx.mean(), ry - ry.mean()
            den = math.sqrt(float((cx ** 2).sum() * (cy ** 2).sum()))
            perms = np.array(list(itertools.permutations(range(n))), dtype=np.int16)
            null = (cx[perms] @ cy) / den
            ps["Spearman (exact)"] = float((np.abs(null) >= abs(rho) - 1e-12).mean())
        else:
            ps["Spearman"] = _f(st.spearmanr(x, y).pvalue)
    try:
        r, pp = st.pearsonr(x, y)
        ps["Pearson"] = _f(pp)
        out["pearson_r"] = float(r)
    except Exception:  # noqa: BLE001
        out["pearson_r"] = float("nan")
    try:
        ps["Kendall"] = _f(st.kendalltau(x, y).pvalue)
    except Exception:  # noqa: BLE001
        pass
    out["rho"] = rho
    fin = {k: v for k, v in ps.items() if math.isfinite(v)}
    if fin:
        k = min(fin, key=fin.get)
        out["p"], out["test"] = fin[k], k
    else:
        out["p"], out["test"] = float("nan"), ""
    out["effect"] = rho
    out.update({"p_" + k: v for k, v in ps.items()})
    return out


def paired(a, b):
    """b against a within mice (the same mice in the same order): paired t and Wilcoxon signed-rank (exact); smallest P.
    Fewer than 3 pairs: no test."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    ok = np.isfinite(a) & np.isfinite(b)
    out = {"n": int(ok.sum()), "mean_diff": float(np.mean(b[ok] - a[ok])) if ok.any() else float("nan"),
           "n_up": int((b[ok] > a[ok]).sum()), "n_down": int((b[ok] < a[ok]).sum())}
    if ok.sum() < 3 or np.ptp(b[ok] - a[ok]) == 0 and np.all(b[ok] - a[ok] == 0):
        out["p"], out["test"] = float("nan"), ""
        return out
    ps = {}
    try:
        ps["paired t"] = _f(st.ttest_rel(b[ok], a[ok]).pvalue)
    except Exception:  # noqa: BLE001
        pass
    try:
        ps["Wilcoxon"] = _f(st.wilcoxon(b[ok], a[ok]).pvalue)
    except Exception:  # noqa: BLE001
        pass
    d = b[ok] - a[ok]
    out["dz"] = float(d.mean() / d.std(ddof=1)) if d.std(ddof=1) > 0 else float("nan")
    fin = {k: v for k, v in ps.items() if math.isfinite(v)}
    if fin:
        k = min(fin, key=fin.get)
        out["p"], out["test"] = fin[k], k
    else:
        out["p"], out["test"] = float("nan"), ""
    out["effect"] = out.get("dz", float("nan"))
    out.update({"p_" + k: v for k, v in ps.items()})
    return out


def contrasts(vals):
    """The CNO menu's contrasts on one number per mouse (the menu's rule: two groups need 3 mice each).
    vals: {lab: number}. Returns {contrast id: test dict}."""
    v = {l: _f(vals.get(l)) for l in LABS}
    fin = {l: x for l, x in v.items() if math.isfinite(x)}
    out = {}

    def pick(labs):
        return np.array([fin[l] for l in labs if l in fin])
    ctl, neg, pos, pt = pick(CTL), pick(NEG), pick(POS), pick(PT)
    low, high = pick(LOW), pick(HIGH)
    for cid, a, b in (("IEDneg_vs_CTL", ctl, neg), ("IEDpos_vs_CTL", ctl, pos), ("IEDpos_vs_IEDneg", neg, pos),
                      ("lowKO_vs_CTL", ctl, low), ("highKO_vs_CTL", ctl, high), ("highKO_vs_lowKO", low, high),
                      ("PTEN_vs_CTL", ctl, pt)):
        if a.size >= 3 and b.size >= 3 and np.ptp(np.concatenate([a, b])) > 0:
            out[cid] = two(a, b)
    labs_all = [l for l in LABS if l in fin]
    if len(labs_all) >= 9 and np.ptp([fin[l] for l in labs_all]) > 0:
        out["KO_dose_all"] = corr([KO[l] for l in labs_all], [fin[l] for l in labs_all])
    lp = [l for l in PT if l in fin]
    if len(lp) >= 6 and np.ptp([fin[l] for l in lp]) > 0:
        out["KO_dose_PTEN"] = corr([KO[l] for l in lp], [fin[l] for l in lp])
    return out


def within(base, cno):
    """Paired baseline -> CNO within each group and over all mice: {group: paired()}"""
    out = {}
    for g, labs in (("CTL", CTL), ("IED-", NEG), ("IED+", POS), ("PTEN", PT), ("all", LABS)):
        ls = [l for l in labs if l in base and l in cno]
        out[g] = paired([base[l] for l in ls], [cno[l] for l in ls])
    return out


# ------------------------------------------------------------------ rates: per mouse, exact
def rate_test(n_base, t_base, n_cno, t_cno):
    """One mouse's CNO rate against its baseline rate: the exact conditional test (given the total, the CNO count is
    binomial with p = t_cno / (t_base + t_cno) when the rates are equal). Rate ratio with its exact 95% interval."""
    n = n_base + n_cno
    out = {"n_base": int(n_base), "n_cno": int(n_cno), "rate_base": n_base / t_base, "rate_cno": n_cno / t_cno}
    if n == 0:
        out.update(p=float("nan"), rr=float("nan"), lo=float("nan"), hi=float("nan"))
        return out
    p0 = t_cno / (t_base + t_cno)
    out["p"] = float(st.binomtest(int(n_cno), int(n), p0).pvalue)
    ci = st.binomtest(int(n_cno), int(n), p0).proportion_ci(0.95, method="exact")
    odds = lambda q: (q / (1 - q)) * (t_base / t_cno) if 0 < q < 1 else (0.0 if q <= 0 else float("inf"))
    out["rr"] = (n_cno / t_cno) / (n_base / t_base) if n_base > 0 else float("inf")
    out["lo"], out["hi"] = odds(ci.low), odds(ci.high)
    return out


def log2_ratio(n_base, t_base, n_cno, t_cno, k=0.5):
    """log2 of the CNO rate over the baseline rate, with k events added to each count so a zero is finite."""
    return float(np.log2(((n_cno + k) / t_cno) / ((n_base + k) / t_base)))


# ------------------------------------------------------------------ rates: every event, every mouse
def poisson_models(nb, tb, nc, tc, labs):
    """Event-level counts: log rate = mouse + CNO effect (by group), mouse as a fixed effect (each mouse its own baseline),
    quasi-Poisson scale from the Pearson chi-square. Returns the CNO rate ratio per group with P (t on the residual df),
    the group difference in the CNO effect, and the CNO effect's slope on % knockout (all mice)."""
    import statsmodels.api as sm
    rows = []
    for l in labs:
        for s, n, t in (("base", nb[l], tb[l]), ("cno", nc[l], tc[l])):
            rows.append({"lab": l, "cno": 1.0 if s == "cno" else 0.0, "n": n, "t": t,
                         "g": MICE[l]["subgroup"], "ko": KO[l]})
    labs_in = [l for l in labs if nb[l] + nc[l] > 0]       # a mouse with no event in either session says nothing
    rows = [r for r in rows if r["lab"] in labs_in]
    if len(labs_in) < 2:
        return {}
    y = np.array([r["n"] for r in rows], float)
    off = np.log(np.array([r["t"] for r in rows], float))
    mice = sorted(set(r["lab"] for r in rows))
    Xm = np.array([[1.0 if r["lab"] == m else 0.0 for m in mice] for r in rows])
    out = {"mice": labs_in}

    def fit(extra, names):
        """Each term's P is a quasi-likelihood ratio test (deviance dropped by the term over the scale, F on the residual
        df): a group whose mice had no event at baseline has no finite Wald estimate (m8 0 -> 10), but its likelihood
        ratio is finite. The rate ratio and its Wald interval are given where they are finite."""
        X = np.column_stack([Xm] + extra)
        res = sm.GLM(y, X, family=sm.families.Poisson(), offset=off).fit(scale="X2")
        full_dev = float(sm.GLM(y, X, family=sm.families.Poisson(), offset=off).fit().deviance)
        k = len(mice)
        dfr = max(int(res.df_resid), 1)
        scale = max(float(res.scale), 1.0)        # never less dispersed than Poisson
        r = {}
        for j, nm in enumerate(names):
            b, se = float(res.params[k + j]), float(res.bse[k + j])
            Xr = np.delete(X, k + j, axis=1)
            try:
                red_dev = float(sm.GLM(y, Xr, family=sm.families.Poisson(), offset=off).fit().deviance)
                Fst = max(red_dev - full_dev, 0.0) / scale
                p = float(st.f.sf(Fst, 1, dfr))
            except Exception:  # noqa: BLE001
                p = float("nan")
            finite = np.isfinite(se) and se > 0 and abs(b) < 15
            r[nm] = {"rr": float(np.exp(b)) if finite else (float("inf") if b > 0 else 0.0),
                     "lo": float(np.exp(b - st.t.ppf(0.975, dfr) * se)) if finite else float("nan"),
                     "hi": float(np.exp(b + st.t.ppf(0.975, dfr) * se)) if finite else float("nan"),
                     "p": p, "df": dfr, "scale": scale, "test": "quasi-likelihood ratio"}
        return r
    cno = np.array([r["cno"] for r in rows])
    gs = [g for g in ("CTL", "IED-", "IED+") if any(r["g"] == g and r["lab"] in labs_in for r in rows)]
    try:
        out["by_group"] = fit([cno * np.array([1.0 if r["g"] == g else 0.0 for r in rows]) for g in gs], gs)
    except Exception as exc:  # noqa: BLE001
        out["by_group_err"] = str(exc)
    # the difference in the CNO effect between groups (IED+ against control, IED- against control)
    try:
        ref = np.array([1.0 if r["g"] == "CTL" else 0.0 for r in rows])
        terms = [cno]
        names = ["CNO (control)"]
        for g in gs:
            if g == "CTL":
                continue
            terms.append(cno * np.array([1.0 if r["g"] == g else 0.0 for r in rows]))
            names.append("%s minus control" % g)
        if "CTL" in gs:
            out["vs_control"] = fit(terms, names)
        pt = np.array([1.0 if r["g"] != "CTL" else 0.0 for r in rows])
        out["pten_vs_control"] = fit([cno, cno * pt], ["CNO (control)", "PTEN minus control"])
    except Exception as exc:  # noqa: BLE001
        out["vs_control_err"] = str(exc)
    try:
        ko = np.array([r["ko"] for r in rows])
        out["ko_slope"] = fit([cno, cno * ko / 10.0], ["CNO at 0% KO", "per 10% KO"])
    except Exception as exc:  # noqa: BLE001
        out["ko_err"] = str(exc)
    return out


# ------------------------------------------------------------------ continuous measures: every event, every mouse
def mixed(per_event, labs, value="y"):
    """Event-level linear mixed model: y ~ CNO x group + (1 + CNO | mouse). The CNO effect per group and its difference
    from control, t tests with df = mice - fixed effects (the KCNT1 rule); best converged fit over four optimizers.
    per_event: {lab: (base values, cno values)}."""
    import pandas as pd
    import statsmodels.formula.api as smf
    rows = []
    for l in labs:
        b, c = per_event.get(l, (None, None))
        if b is None:
            continue
        for s, arr in ((0.0, b), (1.0, c)):
            for v in np.asarray(arr, float):
                if np.isfinite(v):
                    rows.append({"lab": l, "cno": s, "y": v, "g": MICE[l]["subgroup"], "ko": KO[l]})
    df = pd.DataFrame(rows)
    out = {}
    if df.empty:
        return out
    gs = [g for g in ("CTL", "IED-", "IED+") if (df.g == g).any()]
    for g in gs:
        df["c_" + g.replace("-", "n").replace("+", "p")] = df.cno * (df.g == g)
    df["g_neg"] = (df.g == "IED-").astype(float)
    df["g_pos"] = (df.g == "IED+").astype(float)
    df["pt"] = (df.g != "CTL").astype(float)
    nmice = df.lab.nunique()

    def best(formula, re="~cno"):
        fits = []
        for meth in ("lbfgs", "bfgs", "powell", "nm"):
            try:
                m = smf.mixedlm(formula, df, groups=df["lab"], re_formula=re).fit(method=meth, reml=True, maxiter=4000)
                if np.all(np.isfinite(m.bse.values[:len(m.fe_params)])):
                    fits.append(m)
            except Exception:  # noqa: BLE001
                pass
        if not fits:
            return None
        conv = [m for m in fits if m.converged] or fits
        return max(conv, key=lambda m: m.llf)

    def report(m, names):
        k = len(m.fe_params)
        dfr = max(nmice - k, 1)
        r = {}
        for nm in names:
            b, se = float(m.fe_params[nm]), float(m.bse[nm])
            tt = b / se if se > 0 else float("nan")
            r[nm] = {"b": b, "se": se, "p": float(2 * st.t.sf(abs(tt), dfr)), "df": dfr,
                     "lo": b - st.t.ppf(0.975, dfr) * se, "hi": b + st.t.ppf(0.975, dfr) * se}
        return r
    cg = " + ".join("c_" + g.replace("-", "n").replace("+", "p") for g in gs)
    gterms = " + ".join(t for t, g in (("g_neg", "IED-"), ("g_pos", "IED+")) if g in gs)
    m1 = best("y ~ %s%s" % (gterms + " + " if gterms else "", cg))
    if m1 is not None:
        out["by_group"] = report(m1, ["c_" + g.replace("-", "n").replace("+", "p") for g in gs])
    inter = " + ".join(t for t, g in (("cno:g_neg", "IED-"), ("cno:g_pos", "IED+")) if g in gs)
    m2 = best("y ~ cno + %s%s" % (gterms + " + " if gterms else "", inter))
    if m2 is not None:
        out["vs_control"] = report(m2, ["cno"] + [t for t, g in (("cno:g_neg", "IED-"), ("cno:g_pos", "IED+")) if g in gs])
    m3 = best("y ~ cno * pt")
    if m3 is not None:
        out["pten_vs_control"] = report(m3, ["cno", "cno:pt"])
    df["ko10"] = df.ko / 10.0
    m4 = best("y ~ cno * ko10")
    if m4 is not None:
        out["ko_slope"] = report(m4, ["cno", "cno:ko10"])
    return out


def pnum(p):
    if not np.isfinite(p):
        return "n/a"
    if p < 0.001:
        return "%.1g" % p
    if p < 0.01:
        return "%.3f" % p
    return "%.2g" % p if p < 0.1 else "%.2f" % p


def stars(p):
    if not np.isfinite(p):
        return ""
    return "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
