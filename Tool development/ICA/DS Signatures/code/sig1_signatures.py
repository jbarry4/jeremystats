"""SIG 1. The signature of a DS1 and of a DS2, learned by ICA from the two perfectly separated controls (m26, m61),
then used to separate DS1 from DS2 in the other controls (m2, m21, m22, m59, m60). Read only.

  python sig1_signatures.py

Data: the frozen battery (DS_PTEN_figures_2026-11-16/battery, dsdata v6): every DS's LFP and CSD, 5-100 Hz, +-50 ms, 64
contacts (H3, 20 um apart), and the battery's winner types (DS3 = |score| <= 0.5) as the "old" separation.

1. ICA per template mouse: PCA to 99% of the variance (capped at 12), FastICA, on the DS1 and DS2 windows (LFP, good
   contacts). Stability: 30 bootstrap refits, |r| >= 0.9 in 80%. For each component, its activation at the peak (+-3 ms)
   in DS1 against DS2 (AUC). The DS1 signature is the stable component that most marks DS1 (AUC far above 0.5) and
   carries real energy in DS1; the DS2 signature likewise. Each signature is the component's CSD map.
2. Two depth alignments, each folding the probe at the granule cell layer into an "upper side" and a "lower side", with
   position measured outward from the granule layer:
     sextant   Sextant's layers: granule layer edge 0, inner molecular 0-1, middle 1-2, outer 2-3, beyond 3.
     sinks     the battery's own landmarks: the granule-layer source 0, the blade's main DS sink 1 (dsdata r.v).
   The two mice's signatures are averaged on each axis (after scaling each to its deepest sink) and mapped back onto
   every target mouse's contacts.
3. Scoring an event: its CSD at the peak is fitted as a x DS1 signature + b x DS2 signature (a, b >= 0) on the dentate
   contacts of both sides; score = (a - b) / (a + b): +1 a pure DS1, -1 a pure DS2. DS1 if score > 0.25, DS2 if
   < -0.25, DS3 between.
4. De-blurring in depth: before the fit, the event and both signatures are multiplied, side by side, by a taper centered
   on the event's own deepest sink on that side, flat near the peak and falling ever faster away from it:
   w = exp(-(d / s)^4), s = 40, 60 or 100 um. A broad sink then no longer leans on the other type's layer.
5. Check on the templates themselves: m26 scored with m61's signatures alone, and m61 with m26's.
Writes ../data/signatures.npz and ../data/scores.json.
"""
import json
import os
import sys
import warnings

warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
from scipy.optimize import nnls  # noqa: E402
from sklearn.decomposition import PCA, FastICA  # noqa: E402

BAT = r"C:\Users\Z390\Desktop\DS_PTEN_figures_2026-11-16\battery"
sys.path.insert(0, BAT)
import dsdata  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUTD = os.path.join(ROOT, "data")
os.makedirs(OUTD, exist_ok=True)
SX = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\app\web\seahorse\sextant"
PITCH = 20.0
TEMPL = ["m26", "m61"]
TARGETS = ["m2", "m21", "m22", "m59", "m60"]
TAPERS = [None, 40.0, 60.0, 100.0]
CUT = 0.25
GRID = {"sextant": np.round(np.arange(-1.0, 4.01, 0.05), 3), "sinks": np.round(np.arange(-0.5, 2.51, 0.03), 3)}
FITX = {"sextant": (-1.0, 3.6), "sinks": (-0.5, 2.3)}

R = dsdata.by_lab(dsdata.load("v6"))


def old_clf(r):
    """The battery's winner; for a recording without one (m21: too few events per type for the quality check), the
    classifier with the highest separation index."""
    if r.winner is not None:
        return "winner"
    ks = [k for k in dsdata.CLASSIFIERS if r.has(k) and r.si(k) is not None]
    return max(ks, key=r.si)


def old_types(r):
    c = old_clf(r)
    t = np.asarray(r.types(c), int)
    s = (r.ds3w.get(c) or {}).get("score")
    if s is not None:
        s = np.asarray(s, float)
        t = np.where(np.isfinite(s) & (np.abs(s) <= 0.5), 3, t)
    return t


def csd_rows(V):
    V = np.asarray(V, float)
    C = np.full_like(V, np.nan)
    C[1:-1] = -(V[:-2] - 2.0 * V[1:-1] + V[2:])
    C[0], C[-1] = C[1], C[-2]
    return C


# ------------------------------------------------------------------ alignment: position of every contact on each side
def sextant_x(r):
    L = json.load(open(os.path.join(SX, str(r.gid) + ".json")))["answer"]["layers"]
    n = len(L)
    runs, s = [], 0
    for i in range(1, n + 1):
        if i == n or L[i] != L[s]:
            runs.append([s, i - 1, L[s]]); s = i
    g = [k for k, (a, b, l) in enumerate(runs) if l.startswith("gcl")]
    gu, gl = g[0], g[-1]
    xs = {"upper": np.full(n, np.nan), "lower": np.full(n, np.nan)}
    order = {"iml": 0, "mml": 1, "oml": 2}
    for side, gk, step in (("upper", gu, -1), ("lower", gl, 1)):
        a, b, _ = runs[gk]
        # inside the granule layer: 0 at the edge facing this side, -1 at the far edge
        for i in range(a, b + 1):
            f = (i - a + 0.5) / (b - a + 1)
            xs[side][i] = -(1 - f) if side == "upper" else -f
        k = gk + step
        last = 0.0
        scale = []
        while 0 <= k < len(runs):
            a, b, l = runs[k]
            key = l[:3]
            if key not in order:
                break
            base = order[key]
            for i in (range(b, a - 1, -1) if side == "upper" else range(a, b + 1)):
                j = (b - i) if side == "upper" else (i - a)
                xs[side][i] = base + (j + 0.5) / (b - a + 1)
            scale.append(b - a + 1)
            last = base + 1
            if key == "oml":
                k += step
                break
            k += step
        # beyond the molecular layer: extend at the side's mean contacts per layer, up to 1 layer
        per = np.mean(scale) if scale else 3.0
        edge = (min(i for i in range(n) if np.isfinite(xs[side][i])) if side == "upper"
                else max(i for i in range(n) if np.isfinite(xs[side][i])))
        for j in range(1, int(round(per)) + 1):
            i = edge - j if side == "upper" else edge + j
            if 0 <= i < n and not np.isfinite(xs["upper"][i]) and not np.isfinite(xs["lower"][i]):
                xs[side][i] = last + j / per
    return xs


def sinks_x(r):
    n = len(r.contacts)
    rows = np.arange(n)
    k = r.landmarks
    xs = {"upper": np.full(n, np.nan), "lower": np.full(n, np.nan)}
    vu, vl = r.v(rows, "upper"), r.v(rows, "lower")
    mid = (k["GU"] + k["GL"]) / 2.0
    xs["upper"] = np.where((rows <= mid + 2) & (vu >= -0.5) & (vu <= 2.6), vu, np.nan)
    xs["lower"] = np.where((rows >= mid - 2) & (vl >= -0.5) & (vl <= 2.6), vl, np.nan)
    if k["GU"] == k["GL"]:              # one source (the crest): the two sides share the granule layer only
        xs["upper"] = np.where(rows <= k["GU"] + 1, xs["upper"], np.nan)
        xs["lower"] = np.where(rows >= k["GL"] - 1, xs["lower"], np.nan)
    return xs


ALIGN = {"sextant": sextant_x, "sinks": sinks_x}


def to_grid(prof, xs, grid):
    out = {}
    for side in ("upper", "lower"):
        m = np.isfinite(xs[side]) & np.isfinite(prof)
        x, y = xs[side][m], prof[m]
        o = np.argsort(x)
        out[side] = np.interp(grid, x[o], y[o], left=np.nan, right=np.nan) if m.sum() >= 3 else np.full(grid.size, np.nan)
    return np.r_[out["upper"], out["lower"]]


def from_grid(sig, xs, grid):
    n = xs["upper"].size
    out = {}
    for j, side in enumerate(("upper", "lower")):
        g = sig[j * grid.size:(j + 1) * grid.size]
        ok = np.isfinite(g)
        out[side] = np.interp(xs[side], grid[ok], g[ok], left=np.nan, right=np.nan)
    return out


# ------------------------------------------------------------------ 1. ICA per template mouse
def ica_mouse(r, seed=0):
    t = old_types(r)
    keep = np.where((t == 1) | (t == 2))[0]
    bad = list(r.bad_rows)
    lfp = dsdata.fill_bad(np.asarray(r.lfp, float), bad)          # n x 64 x 101
    good = np.array([i for i in range(64) if i not in bad])
    pk = np.abs(np.asarray(r.t_ms)) <= 3

    def fit(sel, sd):
        Z = np.concatenate([lfp[i][good] for i in sel], axis=1).T
        p = PCA().fit(Z - Z.mean(axis=0))
        k = int(np.clip(np.searchsorted(np.cumsum(p.explained_variance_ratio_), 0.99) + 1, 4, 12))
        return FastICA(n_components=k, whiten="unit-variance", max_iter=3000, tol=1e-5, random_state=sd).fit(Z)

    ica = fit(keep, seed)
    K = ica.mixing_.shape[1]
    A = np.zeros((64, K)); A[good] = ica.mixing_
    for b in bad:
        A[b] = [np.interp(b, good, A[good, j]) for j in range(K)]
    S = np.stack([ica.transform(lfp[i][good].T).T for i in range(r.n)])     # n x K x 101
    act = S[:, :, pk].mean(axis=2)
    # sign: positive activation where the component is used most (its larger |mean| type)
    m1, m2 = act[t == 1].mean(axis=0), act[t == 2].mean(axis=0)
    sgn = np.sign(np.where(np.abs(m1) > np.abs(m2), m1, m2)); sgn[sgn == 0] = 1
    act *= sgn; S *= sgn[None, :, None]; A *= sgn[None, :]
    # energy share at the peak per type
    E = np.stack([((A[good, k][None, :, None] * S[:, k, None, :][:, :, pk]) ** 2).sum(axis=(1, 2)) for k in range(K)], 1)
    share = E / E.sum(axis=1, keepdims=True)
    from sklearn.metrics import roc_auc_score
    y = (t[keep] == 1).astype(int)
    auc = np.array([roc_auc_score(y, act[keep, k]) for k in range(K)])
    # stability
    hits = np.zeros(K)
    for b in range(30):
        rb = np.random.default_rng(500 + b)
        ib = fit(rb.choice(keep, keep.size, replace=True), 500 + b)
        Cc = np.abs(np.corrcoef(A[good].T, ib.mixing_.T)[:K, K:])
        hits += Cc.max(axis=1) >= 0.9
    stab = hits / 30
    sh1, sh2 = share[t == 1].mean(axis=0), share[t == 2].mean(axis=0)
    ok = stab >= 0.8
    c1 = [k for k in np.argsort(-auc) if ok[k] and sh1[k] >= 0.1]
    c2 = [k for k in np.argsort(auc) if ok[k] and sh2[k] >= 0.1]
    k1 = int(c1[0]) if c1 else int(np.argmax(auc))
    k2 = int(c2[0]) if c2 else int(np.argmin(auc))
    Acsd = csd_rows(A)
    # orient so the component's sink is negative where it is largest (CSD sign follows the activation sign already)
    return dict(K=K, auc=auc, stab=stab, share1=sh1, share2=sh2, k1=k1, k2=k2, A=A, Acsd=Acsd, act=act, t=t,
                mean1=dsdata.fill_bad(np.asarray(r.csd_peak, float), bad)[t == 1].mean(axis=0),
                mean2=dsdata.fill_bad(np.asarray(r.csd_peak, float), bad)[t == 2].mean(axis=0))


tmpl = {lab: ica_mouse(R[lab]) for lab in TEMPL}
for lab, T in tmpl.items():
    print(lab, "K", T["K"], "stab", np.round(T["stab"], 2), "AUC(DS1>DS2)", np.round(T["auc"], 2),
          "share DS1", np.round(T["share1"], 2), "share DS2", np.round(T["share2"], 2), "-> DS1 comp", T["k1"],
          "DS2 comp", T["k2"])


def norm_sink(v):
    v = np.asarray(v, float)
    return v / np.nanmax(-v) if np.nanmax(-v) > 0 else v


# signatures on each axis, per mouse and averaged
sig = {}
for al, fx in ALIGN.items():
    grid = GRID[al]
    per = {}
    for lab, T in tmpl.items():
        xs = fx(R[lab])
        per[lab] = dict(s1=norm_sink(to_grid(T["Acsd"][:, T["k1"]], xs, grid)),
                        s2=norm_sink(to_grid(T["Acsd"][:, T["k2"]], xs, grid)),
                        m1=norm_sink(to_grid(T["mean1"], xs, grid)), m2=norm_sink(to_grid(T["mean2"], xs, grid)))
    avg = {k: np.nanmean(np.stack([per[l][k] for l in TEMPL]), axis=0) for k in ("s1", "s2", "m1", "m2")}
    rr = {}
    for k in ("s1", "s2", "m1", "m2"):
        a, b = per["m26"][k], per["m61"][k]
        m = np.isfinite(a) & np.isfinite(b)
        rr[k] = float(np.corrcoef(a[m], b[m])[0, 1])
    sig[al] = dict(per=per, avg=avg, r_between_mice=rr)
    print(al, "m26 vs m61 map r:", {k: round(v, 2) for k, v in rr.items()})


# ------------------------------------------------------------------ 3-4. scoring
def score_mouse(r, s1g, s2g, al, taper):
    xs = ALIGN[al](r)
    lo, hi = FITX[al]
    t1, t2 = from_grid(s1g, xs, GRID[al]), from_grid(s2g, xs, GRID[al])
    prof = dsdata.fill_bad(np.asarray(r.csd_peak, float), list(r.bad_rows))
    rows = {s: np.where(np.isfinite(xs[s]) & (xs[s] >= lo) & (xs[s] <= hi) & np.isfinite(t1[s]) & np.isfinite(t2[s]))[0]
            for s in ("upper", "lower")}
    sc = np.full(r.n, np.nan)
    ab = np.full((r.n, 2), np.nan)
    resid = np.full(r.n, np.nan)
    for e in range(r.n):
        y, X1, X2 = [], [], []
        for s in ("upper", "lower"):
            rw = rows[s]
            if rw.size < 3:
                continue
            p = prof[e, rw]
            w = np.ones(rw.size)
            if taper:
                pk = rw[int(np.argmin(np.where(xs[s][rw] >= 0, p, np.inf)))]   # deepest sink on this side, outside the gcl
                d = np.abs(rw - pk) * PITCH
                w = np.exp(-(d / taper) ** 4)
            y.append(p * w); X1.append(t1[s][rw] * w); X2.append(t2[s][rw] * w)
        y, X = np.concatenate(y), np.c_[np.concatenate(X1), np.concatenate(X2)]
        coef, res = nnls(X, y)
        ab[e] = coef
        sc[e] = (coef[0] - coef[1]) / (coef.sum()) if coef.sum() > 0 else 0.0
        resid[e] = res ** 2 / max((y ** 2).sum(), 1e-12)
    typ = np.where(sc > CUT, 1, np.where(sc < -CUT, 2, 3))
    return dict(score=sc, ab=ab, types=typ, resid=resid, rows={s: rows[s].tolist() for s in rows})


def si_of(r, typ):
    return r._si_without(np.asarray(typ, int))


results = {}
for al in ALIGN:
    for tp in TAPERS:
        key = "%s|%s" % (al, "none" if tp is None else int(tp))
        res = {}
        # templates checked on each other (leave one mouse out)
        for lab, other in (("m26", "m61"), ("m61", "m26")):
            P = sig[al]["per"][other]
            res[lab] = score_mouse(R[lab], P["s1"], P["s2"], al, tp)
        for lab in TARGETS:
            res[lab] = score_mouse(R[lab], sig[al]["avg"]["s1"], sig[al]["avg"]["s2"], al, tp)
        results[key] = res

summary = {}
for key, res in results.items():
    summary[key] = {}
    for lab, v in res.items():
        r = R[lab]
        old = old_types(r)
        new = v["types"]
        both = (old != 3) & (new != 3)
        agree = float((old[both] == new[both]).mean()) if both.any() else None
        summary[key][lab] = dict(n=int(r.n), old={k: int((old == k).sum()) for k in (1, 2, 3)},
                                 new={k: int((new == k).sum()) for k in (1, 2, 3)}, agree_where_both_typed=agree,
                                 si_old=si_of(r, old), si_new=si_of(r, new),
                                 fit_resid_median=float(np.nanmedian(v["resid"])))
    print(key, {lab: (s["new"], None if s["si_new"] is None else round(s["si_new"], 2),
                      None if s["agree_where_both_typed"] is None else round(s["agree_where_both_typed"], 2))
                for lab, s in summary[key].items()})
for lab in TEMPL + TARGETS:
    r = R[lab]
    print(lab, "old", {k: int((old_types(r) == k).sum()) for k in (1, 2, 3)}, "SI old",
          None if r.winner_si is None else round(r.winner_si, 2))

json.dump(dict(templates={lab: dict(K=T["K"], auc=T["auc"].tolist(), stab=T["stab"].tolist(), share1=T["share1"].tolist(),
                                    share2=T["share2"].tolist(), k1=T["k1"], k2=T["k2"]) for lab, T in tmpl.items()},
               r_between_mice={al: sig[al]["r_between_mice"] for al in sig}, summary=summary, cut=CUT, tapers=TAPERS),
          open(os.path.join(OUTD, "scores.json"), "w"), indent=1)
save = {}
for al in sig:
    save["grid_" + al] = GRID[al]
    for k, v in sig[al]["avg"].items():
        save["avg_%s_%s" % (al, k)] = v
    for lab in TEMPL:
        for k, v in sig[al]["per"][lab].items():
            save["per_%s_%s_%s" % (al, lab, k)] = v
for lab, T in tmpl.items():
    save["A_" + lab], save["Acsd_" + lab], save["act_" + lab], save["t_" + lab] = T["A"], T["Acsd"], T["act"], T["t"]
for key, res in results.items():
    for lab, v in res.items():
        save["score|%s|%s" % (key, lab)] = v["score"]
        save["types|%s|%s" % (key, lab)] = v["types"]
np.savez_compressed(os.path.join(OUTD, "signatures.npz"), **save)
print("wrote", OUTD)
