"""PTEN CNO supplement, question B, parts 2 and 3: fast power read the way the Jeremy menu read it on questions 1 and 4.

Part 2 (the menu's question 1): each DS's Root Canal fast power fitted against its sink within each mouse (Theil-Sen on
log2 of the sink over the control average), read at the control average: the fast power a standard synaptic current
produces. The sink (the deepest dentate sink at the DS peak, +-3 ms) comes from the menu's battery numbers; CNO and
baseline are on ONE scale, the baseline controls' average deepest sink (the menu's own reference).

Part 3 (the menu's question 4): from the 2 kHz reads, the power each DS adds over the moment before it (event +-25 ms
over -100 to -50 ms), in each blade's MML and OML (tight layers, found again in each CNO recording from its own DS
types): the centre of the added power between 100 and 500 Hz and the mean gain from 250 to 500 Hz.

Baseline: the menu's frozen files (tight-layer edition). CNO: the same scripts run on the CNO recordings (VACC).
Writes data/q_sink_layers.json.
"""
import json
import os
import pickle

import numpy as np
from scipy import stats as st

import cno_lib as L

FROZ = os.path.join(L.DATA, "pten_frozen", "menu")
VM = os.path.join(L.DATA, "vacc_menu")
OUT = os.path.join(L.DATA, "q_sink_layers.json")
BB = pickle.load(open(os.path.join(FROZ, "jeremy_battery_tight.pkl"), "rb"))
BC = pickle.load(open(os.path.join(VM, "jeremy_battery_tight.pkl"), "rb"))
FB = pickle.load(open(os.path.join(FROZ, "jeremy_freq_tight.pkl"), "rb"))
FC = pickle.load(open(os.path.join(VM, "jeremy_freq_tight.pkl"), "rb"))
REF = float(BB["ref"]["v6"])          # the baseline controls' average deepest DS sink: one scale for both sessions


def es_fit(B, lab, sel=None):
    """The menu's es_fit: Theil-Sen of fast power on log2(sink / REF); the intercept is the fast power for a standard
    sink, the slope dB per doubling."""
    e = B["events_v6"].get(lab)
    if e is None:
        return np.nan, np.nan, 0
    x = np.log2(np.asarray(e["sink"], float) / REF)
    y = np.asarray(e["hf"], float)
    ok = np.isfinite(x) & np.isfinite(y) & (np.asarray(e["sink"], float) > 0)
    if sel is not None:
        ok &= sel
    if ok.sum() < 8:
        return np.nan, np.nan, int(ok.sum())
    sl, ic, _a, _b = st.theilslopes(y[ok], x[ok])
    return float(ic), float(sl), int(ok.sum())


res = {"ref": REF, "ref_cno_controls": float(BC["ref"]["v6"]), "measures": {}}
labs_b = [l for l in L.LABS if l in BB["per"]["v6"]]
labs_c = [l for l in L.LABS if l in BC["per"]["v6"]]
print("baseline mice", labs_b, "\nCNO mice", labs_c)


def add(name, base, cno, words):
    d = {l: cno[l] - base[l] for l in L.LABS if l in base and l in cno and np.isfinite(base[l]) and np.isfinite(cno[l])}
    res["measures"][name] = {"words": words, "base": base, "cno": cno, "diff": d, "within": L.within(base, cno),
                             "diff_tests": L.contrasts(d), "base_tests": L.contrasts(base), "cno_tests": L.contrasts(cno)}


# ---------------------------------------------------------------- part 2: sink and fast power for a standard sink
sink_b = {l: BB["per"]["v6"][l]["all"]["sink"] / REF for l in labs_b}
sink_c = {l: BC["per"]["v6"][l]["all"]["sink"] / REF for l in labs_c}
add("sink", sink_b, sink_c, "DS sink at its peak (baseline control average = 1)")
slope_b = {l: BB["per"]["v6"][l]["all"]["slope"] / REF for l in labs_b}
slope_c = {l: BC["per"]["v6"][l]["all"]["slope"] / REF for l in labs_c}
add("rise_slope", slope_b, slope_c, "10-90% rise slope of the main sink (baseline control average sink = 1)")
fb, fc, kb, kc = {}, {}, {}, {}
for l in L.LABS:
    if l in labs_b:
        fb[l], kb[l], _n = es_fit(BB, l)
    if l in labs_c:
        fc[l], kc[l], _n = es_fit(BC, l)
add("fast_std", fb, fc, "fast power for a standard sink (dB)")
add("fast_slope", kb, kc, "dB per doubling of the sink")
for t in (1, 2):
    xb = {l: es_fit(BB, l, np.asarray(BB["events_v6"][l]["types"]) == t)[0] for l in labs_b}
    xc = {l: es_fit(BC, l, np.asarray(BC["events_v6"][l]["types"]) == t)[0] for l in labs_c}
    add("fast_std_ds%d" % t, {l: v for l, v in xb.items() if np.isfinite(v)}, {l: v for l, v in xc.items() if np.isfinite(v)},
        "fast power for a standard sink, DS%d (dB)" % t)
# event level: fast power ~ log2(sink) + CNO x group, each mouse its own level and CNO change
per_ev, cov = {}, {}
for l in L.LABS:
    if l in labs_b and l in labs_c:
        eb, ec = BB["events_v6"][l], BC["events_v6"][l]
        xb, xc = np.log2(np.asarray(eb["sink"], float) / REF), np.log2(np.asarray(ec["sink"], float) / REF)
        yb, yc = np.asarray(eb["hf"], float), np.asarray(ec["hf"], float)
        okb = np.isfinite(xb) & np.isfinite(yb) & (np.asarray(eb["sink"], float) > 0)
        okc = np.isfinite(xc) & np.isfinite(yc) & (np.asarray(ec["sink"], float) > 0)
        per_ev[l] = (yb[okb], yc[okc], xb[okb], xc[okc])


def mixed_cov(per_event, labs):
    import pandas as pd
    import statsmodels.formula.api as smf
    rows = []
    for l in labs:
        yb, yc, xb, xc = per_event[l]
        for s, ys, xs in ((0.0, yb, xb), (1.0, yc, xc)):
            for y_, x_ in zip(ys, xs):
                rows.append({"lab": l, "cno": s, "y": y_, "x": x_, "g": L.MICE[l]["subgroup"], "ko": L.KO[l]})
    df = pd.DataFrame(rows)
    df["c_CTL"] = df.cno * (df.g == "CTL")
    df["c_IEDn"] = df.cno * (df.g == "IED-")
    df["c_IEDp"] = df.cno * (df.g == "IED+")
    df["g_neg"] = (df.g == "IED-").astype(float)
    df["g_pos"] = (df.g == "IED+").astype(float)
    nm = df.lab.nunique()
    out = {}

    def best(formula):
        fits = []
        for meth in ("lbfgs", "bfgs", "powell", "nm"):
            try:
                m = smf.mixedlm(formula, df, groups=df["lab"], re_formula="~cno").fit(method=meth, reml=True, maxiter=4000)
                if np.all(np.isfinite(m.bse.values[:len(m.fe_params)])):
                    fits.append(m)
            except Exception:  # noqa: BLE001
                pass
        conv = [m for m in fits if m.converged] or fits
        return max(conv, key=lambda m: m.llf) if conv else None

    for key, formula, names in (("by_group", "y ~ x + g_neg + g_pos + c_CTL + c_IEDn + c_IEDp", ["c_CTL", "c_IEDn", "c_IEDp"]),
                                ("vs_control", "y ~ x + cno + g_neg + g_pos + cno:g_neg + cno:g_pos", ["cno", "cno:g_neg", "cno:g_pos"])):
        m = best(formula)
        if m is None:
            continue
        dfr = max(nm - len(m.fe_params), 1)
        out[key] = {}
        for n_ in names:
            b, se = float(m.fe_params[n_]), float(m.bse[n_])
            out[key][n_] = {"b": b, "se": se, "p": float(2 * st.t.sf(abs(b / se), dfr)) if se > 0 else float("nan"),
                            "df": dfr}
    return out


res["fast_std_events"] = mixed_cov(per_ev, sorted(per_ev))
# the menu's question 1c curves: mean fast power in bins of log2(sink), per group, baseline and CNO
bins = np.arange(-2.5, 2.01, 0.5)
mids = (bins[:-1] + bins[1:]) / 2
curves = {}
for sess, B in (("base", BB), ("cno", BC)):
    for g, labs in (("CTL", L.CTL), ("IED-", L.NEG), ("IED+", L.POS)):
        rows = []
        for l in labs:
            e = B["events_v6"].get(l)
            if e is None:
                continue
            x = np.log2(np.asarray(e["sink"], float) / REF)
            y = np.asarray(e["hf"], float)
            rows.append([float(np.nanmean(y[(x >= lo) & (x < hi)])) if ((x >= lo) & (x < hi)).sum() >= 5 else np.nan
                         for lo, hi in zip(bins[:-1], bins[1:])])
        C = np.array(rows, float)
        n = np.sum(np.isfinite(C), axis=0)
        curves["%s|%s" % (sess, g)] = {"mean": np.where(n >= 2, np.nanmean(C, axis=0), np.nan).tolist(),
                                       "se": np.where(n >= 2, np.nanstd(C, axis=0, ddof=1) / np.sqrt(np.maximum(n, 1)), np.nan).tolist(),
                                       "n": n.tolist()}
res["curves"] = {"mids": mids.tolist(), "curves": curves}

# ---------------------------------------------------------------- part 3: fast power in each blade and layer
FREQS = np.asarray(FB["mice"]["m2"]["freqs"], float)


def fast_metrics(db, lo=100, hi=500, glo=250):
    m = (FREQS >= lo) & (FREQS <= hi)
    ex = np.clip(10 ** (np.asarray(db, float)[m] / 10.0) - 1, 0, None)
    cen = float((ex * FREQS[m]).sum() / ex.sum()) if ex.sum() > 0 else np.nan
    g = (FREQS >= glo) & (FREQS <= hi)
    return cen, float(np.mean(np.asarray(db, float)[g]))


def layer_val(Fq, lab, blade, layer, which, cls="DS", sig="csd"):
    spec = Fq["mice"].get(lab, {}).get("bands", {}).get("notch", {}).get("fast_spec", {}).get((cls, blade, layer, sig))
    if spec is None:
        return np.nan
    return fast_metrics(spec)[which]


res["layers"] = {}
for blade in ("upper", "lower"):
    for layer in ("MML", "OML"):
        for which, wname in ((0, "center"), (1, "gain")):
            b = {l: layer_val(FB, l, blade, layer, which) for l in L.LABS}
            c = {l: layer_val(FC, l, blade, layer, which) for l in L.LABS}
            b = {l: v for l, v in b.items() if np.isfinite(v)}
            c = {l: v for l, v in c.items() if np.isfinite(v)}
            key = "%s %s %s" % (blade, layer, wname)
            add(key, b, c, "%s blade %s, fast-power %s" % (blade, layer, "center (Hz)" if wname == "center" else "gain (dB)"))
            res["layers"][key] = key
        # the mean spectra for the figure (DS, CSD), each mouse
        res.setdefault("spectra", {})["%s %s" % (blade, layer)] = {
            sess: {l: np.asarray(Fq["mice"][l]["bands"]["notch"]["fast_spec"][("DS", blade, layer, "csd")], float).tolist()
                   for l in L.LABS if l in Fq["mice"] and ("DS", blade, layer, "csd") in Fq["mice"][l]["bands"]["notch"]["fast_spec"]}
            for sess, Fq in (("base", FB), ("cno", FC))}
res["freqs"] = FREQS.tolist()
# the deepest sink from the 2 kHz reads (the menu's check on the battery's sink), both sessions
db_ = {l: FB["mice"][l]["bands"]["notch"]["deep"].get("DS", np.nan) for l in L.LABS if l in FB["mice"]}
dc_ = {l: FC["mice"][l]["bands"]["notch"]["deep"].get("DS", np.nan) for l in L.LABS if l in FC["mice"]}
refr = float(np.mean([db_[l] for l in L.CTL if l in db_]))
add("sink_reads", {l: v / refr for l, v in db_.items()}, {l: v / refr for l, v in dc_.items()},
    "deepest DS sink from the 2 kHz reads (baseline control average = 1)")
json.dump(res, open(OUT, "w"), indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else float(o))

for k, M in res["measures"].items():
    w = M["within"]
    dt = M["diff_tests"]
    print("%-24s within all %s (%d up %d down)  PTEN %s  CTL %s | change: IED+ vs CTL %s, KO all %s, KO PTEN %s" % (
        k, L.pnum(w["all"]["p"]), w["all"]["n_up"], w["all"]["n_down"], L.pnum(w["PTEN"]["p"]), L.pnum(w["CTL"]["p"]),
        L.pnum(dt.get("IEDpos_vs_CTL", {}).get("p", np.nan)), L.pnum(dt.get("KO_dose_all", {}).get("p", np.nan)),
        L.pnum(dt.get("KO_dose_PTEN", {}).get("p", np.nan))))
print("fast_std events:", res["fast_std_events"])
