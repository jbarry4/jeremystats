"""THE DENTATE'S FIRING BEFORE THE EVENT, POOLED (12-22). Page 4c a of What sets up an IED, analyzed with every event
pooled (no per-mouse summaries): WT DSs, IED+ DSs, and IED+ IEDs (version 1) or IEDs + BTs (version 2).

  python ki13_pooled_compute.py -> IED Forms/data/ki_pooled.json, %LOCALAPPDATA%/Jarvis/ki/pooled_curves.npz

Data: ki1_extract's cells_dg traces, all dentate units of a recording pooled, 25 ms bins from -3 to +0.5 s around the
event's peak, as the bin's rate over the session's rate. The plotted value is log2(x + 0.25), as on page 4c a; the bins'
spike counts are recovered exactly (the smallest non-zero value of a recording is one spike).
Two event sets, as page 4c a: all events, and only those with both sinks above the mouse's median DS.

1  TIME COURSE. Pooled mean +- SE per group (each event one sample). Where the groups differ in time: a cluster
   permutation test on the 200 ms-smoothed traces, -3 to -0.05 s. Welch t at every bin; runs of |t| > 2 with one sign
   are clusters, scored by their summed t; the group labels of the pooled events are shuffled 2,000 times and each
   cluster is compared with the largest cluster of every shuffle (this controls for having looked at every bin).
2  SHAPE. Per event, the mean log2 rate in three windows: early -3 to -2 s, middle -2 to -0.8 s, late -0.8 to -0.15 s.
   The early bump = early - middle; the late rise = late - middle. Groups compared by Welch's t-test on the events.
   Onset of the late rise: a hinge fitted to the group's pooled mean (flat, then a straight rise from t0 to -0.15 s;
   t0 searched -1.8 to -0.3 s); 95% interval and group differences by resampling events (2,000).
3  VARIABILITY OR RHYTHM, -2 to -0.8 s (48 bins of 25 ms). Per event:
   Fano factor (log2) and CV of the bin counts: how uneven the firing is.
   Spectrum of the counts (Hann taper), divided by the Poisson level (1 = firing with no structure at that frequency);
   the share of the event's structured power in 1-3, 3-6, 6-10 and 10-20 Hz. A rhythm shows as a peak at one
   frequency; plain variability raises the low frequencies without a peak.
   Autocorrelation of the bin counts, lags 25-500 ms: a rhythm gives a second peak; plain variability decays.
   Rhythm index: the autocorrelation at 125-175 ms minus at 75-100 ms (the second peak over the dip before it).
   Across events: phase consistency (ITC) at each frequency. A rhythm locked to the event lines up across events.
   SAMPLING: is the pooled mean's wiggle (the 200 ms-smoothed mean minus the 600 ms-smoothed mean, its SD over -2 to
   -0.8 s) bigger than a mean of as many IED+ DSs would show? 2,000 draws of DSs, as many from each mouse as the
   target group has (so the mice mix the same). The same draws give the ITC's sampling level.
Nothing is corrected for the number of tests (exploratory). Events are pooled, so a mouse with more events weighs more.
"""
import json
import os

import numpy as np
import pandas as pd
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
TRD = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ki")
IEDP = ["m13", "m28", "m3", "m5", "m34"]
CTL = ["m2", "m21", "m22", "m26", "m59", "m60", "m61"]
rng = np.random.default_rng(22)
NCL, NPM, NBS, NDR = 2000, 20000, 2000, 2000

E = pd.read_csv(os.path.join(DATA, "ki_events_final.csv"))
E = E.assign(pos=E.groupby("lab").cumcount().to_numpy())
TR = {lab: np.load(os.path.join(TRD, "%s_traces.npz" % lab))["cells_dg"].astype(float) for lab in IEDP + CTL}
T = np.load(os.path.join(TRD, "m13_traces.npz"))["t"]
UNIT = {lab: float(v[v > 0].min()) for lab, v in TR.items()}
med = E[E.kind == "DS"].groupby("lab")[["up_in", "lo_in"]].median()
E["big"] = (E.up_in > E.lab.map(med.up_in)) & (E.lo_in > E.lab.map(med.lo_in))
KEEP = T <= -0.05 + 1e-9
TK = T[KEEP]
K8 = np.ones(8) / 8
WIN = (T >= -2.0 - 1e-9) & (T <= -0.825 + 1e-9)
assert WIN.sum() == 48
FS = 40.0
FR = np.fft.rfftfreq(48, 1 / FS)
HANN = np.hanning(48)
BANDS = {"1-3 Hz": (0.8, 3.0), "3-6 Hz": (3.0, 6.0), "6-10 Hz": (6.0, 10.0), "10-20 Hz": (10.0, 20.01)}
FSEL = FR >= 0.8


def smooth_rows(X, k=K8):
    return np.array([np.convolve(r, k, mode="same") for r in X])


def events(q):
    raw = np.array([TR[l][p] for l, p in zip(q.lab, q.pos)])
    cnt = np.round(np.array([TR[l][p] / UNIT[l] for l, p in zip(q.lab, q.pos)]))
    return raw, cnt, q.lab.to_numpy()


def per_event(raw, cnt):
    L = np.log2(raw + 0.25)
    out = {"L": L[:, KEEP], "Ls": smooth_rows(L)[:, KEEP]}
    w = lambda a, b: L[:, (T >= a - 1e-9) & (T <= b + 1e-9)].mean(axis=1)          # noqa: E731
    out["early"], out["middle"], out["late"] = w(-3.0, -2.0), w(-2.0, -0.8), w(-0.8, -0.15)
    out["bump"] = out["early"] - out["middle"]
    out["rise"] = out["late"] - out["middle"]
    c = cnt[:, WIN]
    m = c.mean(axis=1)
    ok = m > 0
    out["fano"] = np.where(ok, np.log2(np.maximum(c.var(axis=1, ddof=1), 1e-9) / np.where(ok, m, 1)), np.nan)
    out["cv"] = np.where(ok, c.std(axis=1, ddof=1) / np.where(ok, m, 1), np.nan)
    F = np.fft.rfft((c - m[:, None]) * HANN, axis=1)
    pois = np.where(ok, m, np.nan)[:, None] * np.sum(HANN ** 2)
    out["spec"] = (np.abs(F) ** 2) / pois                        # 1 = Poisson
    exc = np.clip(out["spec"][:, FSEL] - 1.0, 0, None)
    tot = exc.sum(axis=1)
    for b, (a_, b_) in BANDS.items():
        sel = (FR[FSEL] >= a_) & (FR[FSEL] < b_)
        out["share " + b] = np.where(tot > 0, exc[:, sel].sum(axis=1) / np.where(tot > 0, tot, 1), np.nan)
    out["phase"] = np.where(np.abs(F) > 0, F / np.maximum(np.abs(F), 1e-12), 0)
    z = c - m[:, None]
    ac = []
    for lag in range(1, 21):
        num = (z[:, :-lag] * z[:, lag:]).mean(axis=1)
        den = (z * z).mean(axis=1)
        ac.append(np.where(den > 0, num / np.where(den > 0, den, 1), np.nan))
    out["acf"] = np.array(ac).T
    # rhythm index: the autocorrelation's second peak (125-175 ms) above its dip (75-100 ms); 0 = no rhythm
    out["rhythm"] = out["acf"][:, 4:7].mean(axis=1) - out["acf"][:, 2:4].mean(axis=1)
    return out


def cluster_test(A, B, thr=2.0):
    """A, B: events x bins. Returns observed t, clusters with permutation P."""
    X = np.vstack([A, B])
    na, n = len(A), len(A) + len(B)

    def tstat(mask):
        s1, s2 = mask @ X, (1.0 - mask) @ X
        q1, q2 = mask @ (X ** 2), (1.0 - mask) @ (X ** 2)
        n1, n2 = mask.sum(axis=1)[:, None], (1.0 - mask).sum(axis=1)[:, None]
        m1, m2 = s1 / n1, s2 / n2
        v1, v2 = (q1 - n1 * m1 ** 2) / (n1 - 1), (q2 - n2 * m2 ** 2) / (n2 - 1)
        return (m1 - m2) / np.sqrt(v1 / n1 + v2 / n2)

    def clusters(t):
        out, i = [], 0
        while i < len(t):
            if abs(t[i]) > thr:
                j, sg = i, np.sign(t[i])
                while j + 1 < len(t) and abs(t[j + 1]) > thr and np.sign(t[j + 1]) == sg:
                    j += 1
                out.append((i, j, float(t[i:j + 1].sum())))
                i = j + 1
            else:
                i += 1
        return out

    m0 = np.zeros((1, n), bool)
    m0[0, :na] = True
    t_obs = tstat(m0.astype(float))[0]
    null = []
    for c0 in range(0, NCL, 250):
        M = np.zeros((min(250, NCL - c0), n))
        for r in range(len(M)):
            M[r, rng.permutation(n)[:na]] = 1.0
        TT = tstat(M)
        null += [max([abs(c[2]) for c in clusters(tt)] + [0.0]) for tt in TT]
    null = np.array(null)
    cl = [{"from": float(TK[i] - 0.0125), "to": float(TK[j] + 0.0125), "sign": int(np.sign(s)), "mass": s,
           "p": float((np.sum(null >= abs(s)) + 1) / (NCL + 1))} for i, j, s in clusters(t_obs)]
    return t_obs, cl


def perm_diff(a, b):
    """Welch t-test on the pooled events (hundreds to thousands per group)."""
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    obs = a.mean() - b.mean()
    return {"diff": float(obs), "p": float(st.ttest_ind(a, b, equal_var=False).pvalue), "a": float(a.mean()), "b": float(b.mean()),
            "se_a": float(a.std(ddof=1) / np.sqrt(len(a))), "se_b": float(b.std(ddof=1) / np.sqrt(len(b)))}


MM = ("early", "middle", "late", "bump", "rise", "fano", "cv", "rhythm", "share 1-3 Hz", "share 3-6 Hz",
      "share 6-10 Hz", "share 10-20 Hz")
HSEL = (TK >= -2.0 - 1e-9) & (TK <= -0.15 + 1e-9)
T0S = np.arange(-1.8, -0.3 + 1e-9, 0.025)


_HX = [np.column_stack([np.ones(HSEL.sum()), np.clip(TK[HSEL] - t0, 0, None)]) for t0 in T0S]
_HP = [np.linalg.pinv(X) for X in _HX]


def hinge(Y):
    """Y: curves x bins (or one curve). The t0 of the best flat-then-rising fit, per curve."""
    Y = np.atleast_2d(Y)[:, HSEL].T
    sse = np.full((len(T0S), Y.shape[1]), np.inf)
    for k, (X, Pi) in enumerate(zip(_HX, _HP)):
        B = Pi @ Y
        e = np.sum((Y - X @ B) ** 2, axis=0)
        sse[k] = np.where(B[1] > 0, e, np.inf)
    return T0S[np.argmin(sse, axis=0)]


def wiggle(meancurve):
    s2 = np.convolve(meancurve, K8, mode="same")
    s6 = np.convolve(meancurve, np.ones(24) / 24, mode="same")
    sel = (TK >= -2.0 - 1e-9) & (TK <= -0.8 + 1e-9)
    return float(np.std((s2 - s6)[sel]))


OUT, CUR = {}, {"t": TK, "fr": FR}
for ver, kinds in (("v1", ["IED"]), ("v2", ["IED", "BT"])):
    for setname in ("all", "big"):
        S = E[E.big] if setname == "big" else E
        G = {"wt": S[(S.grp == "ctl") & (S.kind == "DS")], "ds": S[(S.grp == "ied") & (S.kind == "DS")],
             "tg": S[(S.grp == "ied") & S.kind.isin(kinds)]}
        P, LAB = {}, {}
        for g, q in G.items():
            raw, cnt, labs = events(q)
            P[g], LAB[g] = per_event(raw, cnt), labs
        key = "%s|%s" % (ver, setname)
        res = {"n": {g: int(len(q)) for g, q in G.items()},
               "n_by_mouse": {g: q.lab.value_counts().to_dict() for g, q in G.items()}}
        for g in G:
            Ls, L = P[g]["Ls"], P[g]["L"]
            CUR["%s|mean|%s" % (key, g)] = Ls.mean(axis=0)
            CUR["%s|se|%s" % (key, g)] = Ls.std(axis=0, ddof=1) / np.sqrt(len(Ls))
            CUR["%s|spec|%s" % (key, g)] = np.nanmean(P[g]["spec"], axis=0)
            CUR["%s|specse|%s" % (key, g)] = np.nanstd(P[g]["spec"], axis=0, ddof=1) / np.sqrt(len(Ls))
            CUR["%s|acf|%s" % (key, g)] = np.nanmean(P[g]["acf"], axis=0)
            CUR["%s|acfse|%s" % (key, g)] = np.nanstd(P[g]["acf"], axis=0, ddof=1) / np.sqrt(len(Ls))
            CUR["%s|itc|%s" % (key, g)] = np.abs(P[g]["phase"].mean(axis=0))
        # 1 time course
        res["clusters"] = {}
        for a, b in (("tg", "ds"), ("ds", "wt"), ("tg", "wt")):
            t_obs, cl = cluster_test(P[a]["Ls"], P[b]["Ls"])
            CUR["%s|t|%s-%s" % (key, a, b)] = t_obs
            res["clusters"]["%s-%s" % (a, b)] = cl
        # 2 shape
        res["shape"] = {}
        for m in ("early", "middle", "late", "bump", "rise", "fano", "cv", "rhythm") + tuple("share " + b for b in BANDS):
            res["shape"][m] = {"%s-%s" % (a, b): perm_diff(P[a][m], P[b][m])
                               for a, b in (("tg", "ds"), ("ds", "wt"), ("tg", "wt"))}
            res["shape"][m]["mean"] = {g: float(np.nanmean(P[g][m])) for g in G}
        # onset of the late rise
        on, boot = {}, {}
        for g in G:
            L = P[g]["L"]
            on[g] = float(hinge(L.mean(axis=0))[0])
            boot[g] = hinge(np.array([L[rng.integers(0, len(L), len(L))].mean(axis=0) for _ in range(NBS)]))
        res["onset"] = {g: {"t0": float(on[g]), "lo": float(np.nanpercentile(boot[g], 2.5)),
                            "hi": float(np.nanpercentile(boot[g], 97.5))} for g in G}
        res["onset_diff"] = {}
        for a, b in (("tg", "ds"), ("ds", "wt"), ("tg", "wt")):
            d = boot[a] - boot[b]
            p = 2 * min(np.mean(d <= 0), np.mean(d >= 0))
            res["onset_diff"]["%s-%s" % (a, b)] = {"diff": float(on[a] - on[b]), "lo": float(np.nanpercentile(d, 2.5)),
                                                   "hi": float(np.nanpercentile(d, 97.5)), "p": float(max(p, 1 / NBS))}
        # 3 sampling: draws of IED+ DSs with the target's mix of mice
        need = pd.Series(LAB["tg"]).value_counts()
        dsl = LAB["ds"]
        pools = {l: np.where(dsl == l)[0] for l in need.index}
        wig_null, itc_null, curves, mm = [], [], [], {m: [] for m in MM}
        for _ in range(NDR):
            ix = np.concatenate([rng.choice(pools[l], int(k), replace=len(pools[l]) < k) for l, k in need.items()])
            mc = P["ds"]["L"][ix].mean(axis=0)
            curves.append(mc)
            wig_null.append(wiggle(mc))
            itc_null.append(np.abs(P["ds"]["phase"][ix].mean(axis=0)))
            for m in MM:
                mm[m].append(np.nanmean(P["ds"][m][ix]))
        wig_null, itc_null, curves = np.array(wig_null), np.array(itc_null), np.array(curves)
        # the target against IED+ DSs with the same mix of mice (sampling and the mice's mix both held)
        res["matched"] = {}
        for m in MM:
            d = np.array(mm[m])
            o = float(np.nanmean(P["tg"][m]))
            res["matched"][m] = {"tg": o, "ds_matched": float(np.mean(d)), "lo": float(np.percentile(d, 2.5)),
                                 "hi": float(np.percentile(d, 97.5)),
                                 "p": float(min(1.0, 2 * min((np.sum(d >= o) + 1) / (NDR + 1),
                                                             (np.sum(d <= o) + 1) / (NDR + 1))))}
        t0n = hinge(curves)
        res["matched"]["onset"] = {"tg": on["tg"], "ds_matched": float(np.median(t0n)),
                                   "lo": float(np.percentile(t0n, 2.5)), "hi": float(np.percentile(t0n, 97.5)),
                                   "p": float(min(1.0, 2 * min((np.sum(t0n <= on["tg"]) + 1) / (NDR + 1),
                                                               (np.sum(t0n >= on["tg"]) + 1) / (NDR + 1))))}
        Cs = smooth_rows(curves)[:, :]
        CUR["%s|matched_mean" % key] = np.convolve(curves.mean(axis=0), K8, mode="same")
        CUR["%s|matched_lo" % key] = np.percentile(Cs, 2.5, axis=0)
        CUR["%s|matched_hi" % key] = np.percentile(Cs, 97.5, axis=0)
        res["wiggle"] = {g: wiggle(P[g]["L"].mean(axis=0)) for g in G}
        res["wiggle_null"] = {"median": float(np.median(wig_null)), "p95": float(np.percentile(wig_null, 95)),
                              "p": float((np.sum(wig_null >= res["wiggle"]["tg"]) + 1) / (NDR + 1))}
        itc_t = CUR["%s|itc|tg" % key]
        res["itc"] = {"p_by_freq": [float((np.sum(itc_null[:, k] >= itc_t[k]) + 1) / (NDR + 1)) for k in range(len(FR))],
                      "p_max_2_10": float((np.sum(itc_null[:, (FR >= 1.6) & (FR <= 10)].max(axis=1) >=
                                                  itc_t[(FR >= 1.6) & (FR <= 10)].max()) + 1) / (NDR + 1))}
        CUR["%s|itc_null95" % key] = np.percentile(itc_null, 95, axis=0)
        CUR["%s|itc_nullmed" % key] = np.median(itc_null, axis=0)
        CUR["%s|wig_null" % key] = wig_null
        # the mean curves of as many DSs (the mice mixed alike): 5 examples, for the page
        CUR["%s|draws" % key] = np.array([P["ds"]["L"][np.concatenate([rng.choice(pools[l], int(k), replace=False)
                                                                       for l, k in need.items()])].mean(axis=0)
                                          for _ in range(5)])
        OUT[key] = res
        print("== %s n %s" % (key, res["n"]))
        for pr, cl in res["clusters"].items():
            print("   clusters %s: %s" % (pr, ["%.2f..%.2f %+d P %.3f" % (c["from"], c["to"], c["sign"], c["p"])
                                               for c in cl if c["p"] < 0.2]))
        for m in ("fano", "cv", "rhythm", "share 3-6 Hz", "share 6-10 Hz"):
            v = res["shape"][m]
            print("   %-15s means %s | tg-ds %+.3f P %.4f | ds-wt %+.3f P %.4f | tg-wt %+.3f P %.4f" % (
                m, {g: round(x, 3) for g, x in v["mean"].items()}, v["tg-ds"]["diff"], v["tg-ds"]["p"],
                v["ds-wt"]["diff"], v["ds-wt"]["p"], v["tg-wt"]["diff"], v["tg-wt"]["p"]))
        print("   onset", {g: "%.3f (%.3f..%.3f)" % (v["t0"], v["lo"], v["hi"]) for g, v in res["onset"].items()},
              {k: "%+.3f P %.3f" % (v["diff"], v["p"]) for k, v in res["onset_diff"].items()})
        print("   matched", {m: "%.3f vs %.3f P %.3f" % (v["tg"], v["ds_matched"], v["p"]) for m, v in res["matched"].items()})
        print("   wiggle", {g: round(v, 4) for g, v in res["wiggle"].items()}, res["wiggle_null"])
        print("   itc p_max 2-10 Hz %.3f" % res["itc"]["p_max_2_10"],
              ["%.1f Hz %.3f" % (f, p) for f, p in zip(FR, res["itc"]["p_by_freq"]) if p < 0.1])
json.dump(OUT, open(os.path.join(DATA, "ki_pooled.json"), "w"), indent=1)
np.savez_compressed(os.path.join(TRD, "pooled_curves.npz"), **CUR)
print("written")
