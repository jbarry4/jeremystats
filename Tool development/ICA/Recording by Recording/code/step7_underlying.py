"""STEP 7. What do I have to take out of an IED to get the DS underneath it?

  python step7_underlying.py m28
  python step7_underlying.py m1604

Idea: "a DS" is anything this mouse's own DSs can look like. Learn that from half of the DSs (all types), as the set of
depth x time patterns they span (+-50 ms, every contact, 1-400 Hz). Each IED is then split into
    underlying DS  = the closest pattern a DS could make (its projection onto the DS patterns, best shift within +-5 ms)
    taken out      = IED - underlying DS  (the least that has to be removed for the rest to be a DS)
The other half of the DSs goes through exactly the same split: what is taken out of a real DS is the floor (noise).

How many DS patterns: those that hold more of a held-out DS than of a quiet moment (a pattern that fits background as
well as it fits DSs is not a DS pattern). Uses the windows cached by step 5. P values are raw and exploratory.
"""
import json
import os
import sys
import warnings

warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
from scipy import stats  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "data")
CACHE = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ica_cache")
H = 150
HW = 50                 # ms, the pattern window
SH = 5                  # ms, shifts allowed
EW = 20                 # ms, the energy window
KMAX = 60
lab = sys.argv[1]
rng = np.random.default_rng(0)

R = np.load(os.path.join(D, lab + "_remainder.npz"), allow_pickle=True)
C = np.load(os.path.join(CACHE, lab + "_rem_windows.npz"))
WL, WH = C["WL"].astype(np.float32), C["WH"].astype(np.float32)
role = np.array([{"DS2fit": "DS2", "basefit": "base"}.get(r, r) for r in R["role"]])
hip, good, layers = R["hip"], R["good"], list(R["layers"])
tt = R["tt"]
c0 = int(np.where(tt == 0)[0][0])
print(lab, {k: int((role == k).sum()) for k in sorted(set(role))})


def csd(V, axis=-2):
    V = np.moveaxis(np.asarray(V, float), axis, 0)
    out = np.full_like(V, np.nan)
    out[1:-1] = -(V[:-2] - 2.0 * V[1:-1] + V[2:])
    out[0], out[-1] = out[1], out[-2]
    return np.moveaxis(out, 0, axis)


def cut(V, sh):                         # V: 64 x 301 -> 64 x 101 around the event shifted by sh ms
    return V[:, c0 + sh - HW:c0 + sh + HW + 1]


# ------------------------------------------------------------------ DS halves (stratified by type)
ds_all = np.where(np.isin(role, ["DS1", "DS2", "DS3"]))[0]
fitset, held = [], []
for k in ("DS1", "DS2", "DS3"):
    s = rng.permutation(np.where(role == k)[0])
    fitset += list(s[: s.size // 2]); held += list(s[s.size // 2:])
fitset, held = np.sort(fitset), np.sort(held)
base = np.where(role == "base")[0]
ied, bt = np.where(role == "IED")[0], np.where(role == "BT")[0]

VB = WL + WH                                            # 1-400 Hz
X_fit = np.stack([cut(VB[i], 0).ravel() for i in fitset]).astype(float)
U, s_, _ = np.linalg.svd(X_fit.T, full_matrices=False)  # uncentered: a scaled DS stays a DS
U = U[:, :KMAX]


def captured(idx):
    Xh = np.stack([cut(VB[i], 0).ravel() for i in idx]).astype(float)
    return ((Xh @ U) ** 2).mean(axis=0), (Xh ** 2).sum(axis=1).mean()


(cap_ds, tot_ds), (cap_base, tot_base) = captured(held), captured(base)
# how many DS patterns: as many as come back the same from two independent halves of the fit DSs (every principal
# angle between the two halves' pattern sets with cosine >= 0.8); noise patterns do not replicate
cosmin = []
for rep in range(10):
    rr = np.random.default_rng(100 + rep)
    pa = rr.permutation(fitset.size)
    A_, B_ = X_fit[pa[: pa.size // 2]], X_fit[pa[pa.size // 2:]]
    UA = np.linalg.svd(A_.T, full_matrices=False)[0][:, :30]
    UB = np.linalg.svd(B_.T, full_matrices=False)[0][:, :30]
    cosmin.append([np.linalg.svd(UA[:, :j].T @ UB[:, :j], compute_uv=False).min() for j in range(1, 31)])
cosmin = np.median(np.array(cosmin), axis=0)
ok_k = cosmin >= 0.8
k = int(np.argmax(~ok_k)) if (~ok_k).any() else 30
k = max(k, 1)
Uk = U[:, :k]
print("split-half agreement (min cosine) for 1..12 patterns:", np.round(cosmin[:12], 2))
print("held-out DS / quiet energy per pattern:", np.round(cap_ds[:12] / cap_base[:12], 2))
print("DS patterns kept:", k, "they hold %.0f%% of a held-out DS, %.0f%% of a quiet moment"
      % (100 * cap_ds[:k].sum() / tot_ds, 100 * cap_base[:k].sum() / tot_base))
cap_ds, cap_base = cap_ds / tot_ds, cap_base / tot_base


# ------------------------------------------------------------------ split every event
def split(i):
    best = None
    for sh in range(-SH, SH + 1):
        x = cut(VB[i], sh).ravel().astype(float)
        c = Uk.T @ x
        e = ((x - Uk @ c) ** 2).sum()
        if best is None or e < best[0]:
            best = (e, sh, c)
    _, sh, c = best
    xl, xh = cut(WL[i], sh).ravel().astype(float), cut(WH[i], sh).ravel().astype(float)
    ul, uh = Uk @ (Uk.T @ xl), Uk @ (Uk.T @ xh)
    return sh, c, xl.reshape(64, -1), ul.reshape(64, -1), xh.reshape(64, -1), uh.reshape(64, -1)


ev = np.r_[held, bt, ied, base]
out = {i: split(i) for i in ev}
t2 = np.arange(-HW, HW + 1)
ew = np.abs(t2) <= EW
pk = np.abs(t2) <= 3


def cen(V):                                             # CSD energy on hippocampal rows, +-20 ms
    return float((csd(V)[hip][:, ew] ** 2).sum())


def fpow(V):
    return float((V[hip][:, ew] ** 2).mean())


rows = []
for i in ev:
    sh, c, xl, ul, xh, uh = out[i]
    tl, th = xl - ul, xh - uh
    rows.append(dict(i=int(i), role=role[i], shift=sh, e_all=cen(xl), e_und=cen(ul), e_take=cen(tl),
                     f_all=fpow(xh), f_und=fpow(uh), f_take=fpow(th), cnorm=float(np.linalg.norm(c))))
M = {k_: np.array([r[k_] for r in rows]) for k_ in rows[0] if k_ != "role"}
M["role"] = np.array([r["role"] for r in rows])
f_base = np.median(M["f_all"][M["role"] == "base"])
take_frac = M["e_take"] / M["e_all"]
fast_take_frac = M["f_take"] / M["f_all"]
cls_ds = np.isin(M["role"], ["DS1", "DS2", "DS3"])
G = {"DS": cls_ds, "BT": M["role"] == "BT", "IED": M["role"] == "IED", "base": M["role"] == "base"}
# size control: the largest quarter of the held-out DSs by their own size
G["DSbig"] = cls_ds & (M["cnorm"] >= np.percentile(M["cnorm"][cls_ds], 75))

# how big is the underlying DS against real DSs (pattern weight); and its type
ds_c = M["cnorm"][cls_ds]
und_pct = {g: float(np.median([stats.percentileofscore(ds_c, v) for v in M["cnorm"][G[g]]])) for g in ("BT", "IED")}
und_ratio = {g: float(np.median(M["cnorm"][G[g]]) / np.median(ds_c)) for g in ("BT", "IED", "DSbig")}
n_beyond = {g: int((M["cnorm"][G[g]] > ds_c.max()).sum()) for g in ("BT", "IED")}

prof = {k_: csd(np.mean([cut(WL[i], 0) for i in fitset if role[i] == k_], axis=0))[:, pk].mean(axis=1)
        for k_ in ("DS1", "DS2")}


def rc(a, b):
    m = hip & np.isfinite(a) & np.isfinite(b)
    return float(np.corrcoef(a[m], b[m])[0, 1])


typ = []
for i in ev:
    _, _, xl, ul, _, _ = out[i]
    p_ = csd(ul)[:, pk].mean(axis=1)
    typ.append((rc(p_, prof["DS1"]), rc(p_, prof["DS2"])))
typ = np.array(typ)
und_type = {g: dict(r_DS1=float(np.median(typ[G[g], 0])), r_DS2=float(np.median(typ[G[g], 1])),
                    n_DS2_like=int((typ[G[g], 1] > typ[G[g], 0]).sum()), n=int(G[g].sum())) for g in ("DS", "BT", "IED")}

# what is taken out: the mean pattern, where and when, and is it the same in every IED
TL = {g: np.stack([out[i][2] - out[i][3] for i in ev[G[g]]]) for g in ("DS", "BT", "IED")}
XL = {g: np.stack([out[i][2] for i in ev[G[g]]]) for g in ("DS", "BT", "IED")}
UL = {g: np.stack([out[i][3] for i in ev[G[g]]]) for g in ("DS", "BT", "IED")}
CT = {g: csd(TL[g]) for g in TL}
pw = np.abs(t2) <= 30


def loo(P):
    P = P[:, hip][:, :, pw].reshape(P.shape[0], -1)
    tot = P.sum(axis=0)
    return np.array([np.corrcoef(P[j], (tot - P[j]) / (P.shape[0] - 1))[0, 1] for j in range(P.shape[0])])


cons = {g: loo(CT[g]) for g in CT}
take_prof = {g: CT[g].mean(axis=0)[:, pk].mean(axis=1) for g in CT}
r_take = {g: {h: rc(take_prof[g], prof[h]) for h in prof} for g in take_prof}
# when: energy of the taken-out part over time, relative to the IED's own energy over time
tcourse = {g: (CT[g][:, hip] ** 2).sum(axis=1).mean(axis=0) for g in CT}
xcourse = {g: (csd(XL[g])[:, hip] ** 2).sum(axis=1).mean(axis=0) for g in XL}

# the fast part to take out, depth x time: mean power (5 ms smoothing), relative to quiet moments
from scipy.ndimage import uniform_filter1d  # noqa: E402
fq = np.median([((out[i][4]) ** 2)[hip].mean() for i in ev[G["base"]]])
FP = {}
for g in ("DS", "DSbig", "BT", "IED"):
    P_ = np.stack([(out[i][4] - out[i][5]) ** 2 for i in ev[G[g]]]).mean(axis=0)
    FP[g] = uniform_filter1d(P_, 5, axis=1) / fq

tests = {}
for g in ("BT", "IED"):
    tests["fast_taken_%s_vs_largest_DS" % g] = float(stats.mannwhitneyu(M["f_take"][G[g]], M["f_take"][G["DSbig"]]).pvalue)
    tests["take_frac_%s_vs_DS" % g] = float(stats.mannwhitneyu(take_frac[G[g]], take_frac[G["DS"]]).pvalue)
    tests["take_frac_%s_vs_largest_DS" % g] = float(stats.mannwhitneyu(take_frac[G[g]], take_frac[G["DSbig"]]).pvalue)
    tests["consistency_%s_vs_DS" % g] = float(stats.mannwhitneyu(cons[g], cons["DS"]).pvalue)
    tests["fast_taken_%s_vs_DS" % g] = float(stats.mannwhitneyu(M["f_take"][G[g]], M["f_take"][G["DS"]]).pvalue)
    tests["fast_taken_frac_%s_vs_DS" % g] = float(stats.mannwhitneyu(fast_take_frac[G[g]], fast_take_frac[G["DS"]]).pvalue)
# the floor: how many IEDs need more taken out than 95% of held-out DSs
floor95 = float(np.percentile(take_frac[G["DS"]], 95))

summary = dict(lab=lab, k=k, cap_ds=float(cap_ds[:k].sum()), cap_base=float(cap_base[:k].sum()),
               counts={g: int(G[g].sum()) for g in G}, n_fit=int(fitset.size),
               take_frac_median={g: float(np.median(take_frac[G[g]])) for g in G},
               n_above_DS_floor={g: int((take_frac[G[g]] > floor95).sum()) for g in ("BT", "IED")}, floor95=floor95,
               underlying_size_ratio=und_ratio, underlying_size_percentile=und_pct, n_beyond_largest_DS=n_beyond,
               underlying_type=und_type, taken_vs_profiles=r_take,
               consistency_median={g: float(np.median(v)) for g, v in cons.items()},
               n_consistent={g: int((v > 0.3).sum()) for g, v in cons.items()},
               fast_taken_median={g: float(np.median(M["f_take"][G[g]] / f_base)) for g in G},
               fast_all_median={g: float(np.median(M["f_all"][G[g]] / f_base)) for g in G},
               fast_taken_frac_median={g: float(np.median(fast_take_frac[G[g]])) for g in G},
               shift_median={g: float(np.median(np.abs(M["shift"][G[g]]))) for g in G}, tests=tests)
json.dump(summary, open(os.path.join(D, lab + "_underlying.json"), "w"), indent=1)
np.savez_compressed(os.path.join(D, lab + "_underlying.npz"), t2=t2, hip=hip, layers=np.array(layers),
                    role=M["role"], take_frac=take_frac, fast_take_frac=fast_take_frac, cnorm=M["cnorm"],
                    f_take=M["f_take"] / f_base, f_all=M["f_all"] / f_base, typ=typ, dsbig=G["DSbig"],
                    cap_ds=cap_ds, cap_base=cap_base, k=k,
                    X_mean=np.stack([csd(XL[g].mean(axis=0)) for g in ("DS", "BT", "IED")]),
                    U_mean=np.stack([csd(UL[g].mean(axis=0)) for g in ("DS", "BT", "IED")]),
                    T_mean=np.stack([CT[g].mean(axis=0) for g in ("DS", "BT", "IED")]),
                    ied_X=csd(XL["IED"]), ied_U=csd(UL["IED"]), ied_T=CT["IED"],
                    cons_DS=cons["DS"], cons_BT=cons["BT"], cons_IED=cons["IED"],
                    tcourse=np.stack([tcourse[g] for g in ("DS", "BT", "IED")]),
                    xcourse=np.stack([xcourse[g] for g in ("DS", "BT", "IED")]),
                    take_prof=np.stack([take_prof[g] for g in ("DS", "BT", "IED")]),
                    prof=np.stack([prof["DS1"], prof["DS2"]]), cosmin=cosmin,
                    FP=np.stack([FP[g] for g in ("DS", "DSbig", "BT", "IED")]),
                    Xbig=csd(np.stack([out[i][2] for i in ev[G["DSbig"]]]).mean(axis=0)),
                    Ubig=csd(np.stack([out[i][3] for i in ev[G["DSbig"]]]).mean(axis=0)),
                    Tbig=csd(np.stack([out[i][2] - out[i][3] for i in ev[G["DSbig"]]]).mean(axis=0)))
print(json.dumps(summary, indent=1))
