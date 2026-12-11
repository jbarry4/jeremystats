"""STEP 5. One question: what do DS2s and IEDs share, and once that is taken out of every IED, what is left?

  python step5_remainder.py m28
  python step5_remainder.py m1604

1. Bands, cut from the raw 1 kHz read around each event (+-1.5 s, then the middle +-150 ms kept):
     low  1-100 Hz (60 Hz notch) for maps and CSD;   hf  100-400 Hz (notches at 60 Hz harmonics) for fast activity.
   Bad contacts are filled from their neighbours in every window.
2. "What a normal DS2 is made of": ICA (PCA to 99% of the variance, capped at 12, then FastICA) fitted on HALF of the DS2s
   (+-100 ms) plus as many quiet baseline moments. IEDs and BTs never enter the fit.
3. "The shared part": the component(s) that carry DS2 (>= 15% of the DS2 energy within +-10 ms, largest first).
   Its stability: 30 refits on bootstrap resamples, |r| >= 0.9.
4. Removal: remainder = window - map x activation of the shared component(s). The same linear removal is applied to every
   event (held-out DS2s, BTs, IEDs, baseline) and to both bands.
5. Measures, per event: size of the shared part; remainder CSD energy (+-20 ms); fast power of the remainder and of the
   shared part (+-20 ms); the remainder's CSD pattern (-30..+30 ms) and how well it matches the other events of its class
   (leave-one-out r), against a null where the other events are shifted in time (200 shuffles).
6. A check without ICA: subtract the best-fitting scaled mean DS2 (shift +-5 ms) from each IED.
P values are raw and exploratory.
"""
import json
import os
import sys
import warnings

warnings.filterwarnings("ignore")
import numpy as np  # noqa: E402
from scipy import signal as sg  # noqa: E402
from scipy import stats  # noqa: E402
from sklearn.decomposition import PCA, FastICA  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
D = os.path.join(ROOT, "data")
CACHE = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ica_cache")
SEXT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\app\web\seahorse\sextant"
FS = 1000.0
H = 150                 # ms kept around each event
PAD = 1500              # ms read around each event for the filters
FITH = 100              # ms used in the fit
PEAK = 10               # ms, the share window
EW = 20                 # ms, the energy / fast-power window
PAT = 30                # ms, the pattern window
NBOOT, NSHUF = 30, 200
SEED = 0

lab = sys.argv[1]
rng = np.random.default_rng(SEED)
L = np.load(os.path.join(D, lab + "_labels.npz"), allow_pickle=True)
meta = json.load(open(os.path.join(CACHE, lab + "_lfp1k.json")))
X = np.load(os.path.join(CACHE, lab + "_lfp1k.npy"), mmap_mode="r")
n = X.shape[1]
prev = json.load(open(os.path.join(D, lab + "_ica.json")))
bad = list(prev["bad"])                          # the battery's bad contacts plus the data check of step 3
good = np.array([i for i in range(64) if (i + 1) not in bad])
gid = str(L["gid"])
layers = json.load(open(os.path.join(SEXT, gid + ".json")))["answer"]["layers"]
hip = np.array([l not in ("th", "wm", "alv", "out", "brain") for l in layers]) & np.isin(np.arange(64), good)
hip[[0, 63]] = False

# ------------------------------------------------------------------ events
t = np.asarray(L["t"], float)
cls = np.asarray(L["cls"]).astype(str)
dst = np.asarray(L["dstype"], int)
drawn = np.asarray(L["drawn"], bool)
t0 = float(meta["t0"] or 0.0)
idx = np.round((t - t0) * FS).astype(int)
ok = (idx - PAD - H >= 0) & (idx + PAD + H < n) & (cls != "outside") & ~drawn
evl = np.array(["DS%s" % ({1: "1", 2: "2", 3: "3"}.get(d, "x")) if c == "DS" else c for c, d in zip(cls, dst)])
NB = min(300, int(((cls == "DS") & (dst == 2)).sum()) // 2) + 300     # baseline: as many as the fit uses, plus 300 to test
cand = rng.uniform((PAD + H) / FS + 1, (n - PAD - H) / FS - 1, size=20 * NB)
cand = cand[np.min(np.abs(cand[:, None] - (t - t0)[None, :]), axis=1) >= 1.0][:NB]
ev_idx = np.r_[idx[ok], np.round(cand * FS).astype(int)]
ev_lab = np.r_[evl[ok], np.array(["base"] * cand.size)]
ev_t = np.r_[t[ok], cand + t0]
keep_cls = np.isin(ev_lab, ["DS1", "DS2", "DS3", "BT", "IED", "base"])
ev_idx, ev_lab, ev_t = ev_idx[keep_cls], ev_lab[keep_cls], ev_t[keep_cls]
print(lab, "events:", {k: int((ev_lab == k).sum()) for k in sorted(set(ev_lab))})

# ------------------------------------------------------------------ windows, two bands
notch_lo = [sg.iirnotch(60.0, 30.0, FS)]
notch_hf = [sg.iirnotch(f, 30.0, FS) for f in (60.0, 120.0, 180.0, 240.0, 300.0, 360.0)]
sos_lo = sg.butter(3, [1.0, 100.0], btype="band", fs=FS, output="sos")
sos_hf = sg.butter(4, [100.0, 400.0], btype="band", fs=FS, output="sos")
badi = np.array([b - 1 for b in bad if 0 < b <= 64], int)


def fill(V):
    for bi in badi:
        lo, hi = good[good < bi], good[good > bi]
        if lo.size and hi.size:
            a, b = lo[-1], hi[0]
            w = (bi - a) / (b - a)
            V[bi] = (1 - w) * V[a] + w * V[b]
        else:
            V[bi] = V[lo[-1] if lo.size else hi[0]]
    return V


cpath = os.path.join(CACHE, lab + "_rem_windows.npz")
if os.path.isfile(cpath) and np.load(cpath)["ev_idx"].shape == ev_idx.shape and (np.load(cpath)["ev_idx"] == ev_idx).all():
    Z = np.load(cpath)
    WL, WH = Z["WL"], Z["WH"]
else:
    WL = np.empty((ev_idx.size, 64, 2 * H + 1), np.float32)
    WH = np.empty_like(WL)
    for e, i in enumerate(ev_idx):
        blk = np.asarray(X[:, i - PAD - H:i + PAD + H + 1], float)
        blk = fill(blk - blk.mean(axis=1, keepdims=True))
        a = blk
        for b_, a_ in notch_lo:
            a = sg.filtfilt(b_, a_, a, axis=1)
        lo = sg.sosfiltfilt(sos_lo, a, axis=1)
        a = blk
        for b_, a_ in notch_hf:
            a = sg.filtfilt(b_, a_, a, axis=1)
        hf = sg.sosfiltfilt(sos_hf, a, axis=1)
        WL[e] = lo[:, PAD:PAD + 2 * H + 1]
        WH[e] = hf[:, PAD:PAD + 2 * H + 1]
        if e % 200 == 199:
            print("  windows", e + 1, "/", ev_idx.size, flush=True)
    np.savez(cpath, WL=WL, WH=WH, ev_idx=ev_idx)
tt = np.arange(-H, H + 1)
fitw = np.abs(tt) <= FITH


def csd(V, axis=-2):
    V = np.moveaxis(np.asarray(V, float), axis, 0)
    C = np.full_like(V, np.nan)
    C[1:-1] = -(V[:-2] - 2.0 * V[1:-1] + V[2:])
    C[0], C[-1] = C[1], C[-2]
    return np.moveaxis(C, 0, axis)


# ------------------------------------------------------------------ the fit: half the DS2s plus baseline
ds2 = np.where(ev_lab == "DS2")[0]
perm = rng.permutation(ds2)
nfit = min(300, ds2.size // 2)
ds2_fit, ds2_test = np.sort(perm[:nfit]), np.sort(perm[nfit:])
base = np.where(ev_lab == "base")[0]
base_fit = np.sort(rng.choice(base, min(base.size, nfit), replace=False))
base_test = np.setdiff1d(base, base_fit)
role = ev_lab.copy()
role[ds2_fit] = "DS2fit"
role[base_fit] = "basefit"


def fit(sel, seed):
    Zf = np.concatenate([WL[i][good][:, fitw] for i in sel], axis=1).T.astype(float)
    p = PCA().fit(Zf - Zf.mean(axis=0))
    k = int(np.clip(np.searchsorted(np.cumsum(p.explained_variance_ratio_), 0.99) + 1, 4, 12))
    ica = FastICA(n_components=k, whiten="unit-variance", max_iter=3000, tol=1e-5, random_state=seed).fit(Zf)
    return ica, k


fit_sel = np.r_[ds2_fit, base_fit]
ica, K = fit(fit_sel, SEED)
Wun = ica.components_                       # K x good
Amix = ica.mixing_                          # good x K
mu = ica.mean_


def act(V):                                 # V: ... x 64 x T -> ... x K x T
    return np.einsum("kc,...ct->...kt", Wun, V[..., good, :] - mu[:, None])


S = act(WL)                                 # ev x K x T
pkw = np.abs(tt) <= 3
sgn = np.sign(S[ds2_fit][:, :, pkw].mean(axis=(0, 2)))
sgn[sgn == 0] = 1
S *= sgn[None, :, None]
Wun = Wun * sgn[:, None]
Amix = Amix * sgn[None, :]

ew10 = np.abs(tt) <= PEAK
E = np.stack([((Amix[:, k][None, :, None] * S[:, k, None, :])[:, :, ew10] ** 2).sum(axis=(1, 2)) for k in range(K)], 1)
share = E / E.sum(axis=1, keepdims=True)
ds2_share = share[ds2_fit].mean(axis=0)
order = np.argsort(-ds2_share)
ks = [int(order[0])]          # the one component that carries most of DS2 (the same rule in every mouse)
print("K", K, "DS2 share by component", np.round(ds2_share, 3), "shared ->", ks)

# stability of the shared map(s)
hits = np.zeros(len(ks))
for b in range(NBOOT):
    rb = np.random.default_rng(1000 + b)
    selb = np.r_[rb.choice(ds2_fit, ds2_fit.size, replace=True), rb.choice(base_fit, base_fit.size, replace=True)]
    icab, kb = fit(selb, 1000 + b)
    Cc = np.abs(np.corrcoef(Amix[:, ks].T, icab.mixing_.T)[:len(ks), len(ks):])
    hits += Cc.max(axis=1) >= 0.9
stab = hits / NBOOT
print("shared stability", stab)


def full64(Ag):                             # good-contact map -> 64 rows, bad rows interpolated
    out = np.zeros(64)
    out[good] = Ag
    for bi in badi:
        out[bi] = np.interp(bi, good, Ag)
    return out


Ash = np.stack([full64(Amix[:, k]) for k in ks], 1)        # 64 x len(ks)


def split(V, Sv):
    """V: ev x 64 x T, Sv: ev x len(ks) x T -> shared, remainder (ev x 64 x T)."""
    sh = np.einsum("ck,ekt->ect", Ash, Sv)
    return sh, V - sh


SL = S[:, ks, :]
SH_L, RE_L = split(WL.astype(float), SL)
# fast band: orthogonal projection onto the shared map(s), so the remainder can never hold more power than the whole
# (the ICA unmixing, fitted on the slow band, is not a clean filter for fast, local activity)
Qm, _ = np.linalg.qr(Ash[good])
WHf = WH.astype(float)
SH_H = np.zeros_like(WHf)
SH_H[:, good, :] = np.einsum("ck,dk,edt->ect", Qm, Qm, WHf[:, good, :])
for bi in badi:
    SH_H[:, bi, :] = WHf[:, bi, :]                          # filled rows follow their neighbours: count them as shared
RE_H = WHf - SH_H

# ------------------------------------------------------------------ measures
eww = np.abs(tt) <= EW
CL, CS, CR = csd(WL), csd(SH_L), csd(RE_L)


def cen(C):
    return (C[:, hip][:, :, eww] ** 2).sum(axis=(1, 2))


e_tot, e_sh, e_rem = cen(CL), cen(CS), cen(CR)
hf_pow = lambda V: (V[:, hip][:, :, eww] ** 2).mean(axis=(1, 2))   # noqa: E731
f_tot, f_sh, f_rem = hf_pow(WH), hf_pow(SH_H), hf_pow(RE_H)
bt_ = role == "base"
f_base = np.median(f_tot[bt_])
e_base = np.median(e_tot[bt_])
size = SL[:, :, pkw].mean(axis=2)[:, 0] * np.linalg.norm(Ash[:, 0])   # shared activation at the peak, uV of map

# remainder CSD patterns
pw = np.abs(tt) <= PAT
P_all = CR[:, hip][:, :, pw]                 # ev x hiprows x 61


def loo(sel, shuffle=False, r=None):
    Pm = P_all[sel].reshape(sel.size, -1)
    out = np.zeros(sel.size)
    if shuffle:
        Q = np.stack([np.roll(CR[i][hip], r.integers(30, 120) * r.choice([-1, 1]), axis=1)[:, pw].ravel() for i in sel])
    else:
        Q = Pm
    tot = Q.sum(axis=0)
    for j in range(sel.size):
        m = (tot - Q[j]) / (sel.size - 1)
        out[j] = np.corrcoef(Pm[j], m)[0, 1]
    return out


groups = {"DS2": np.where(role == "DS2")[0], "BT": np.where(role == "BT")[0], "IED": np.where(role == "IED")[0],
          "base": np.where(role == "base")[0], "DS1": np.where(role == "DS1")[0], "DS3": np.where(role == "DS3")[0]}
cons = {}
for g in ("DS2", "BT", "IED"):
    sel = groups[g]
    if sel.size < 5:
        continue
    r_obs = loo(sel)
    rs = np.random.default_rng(7)
    null = np.stack([loo(sel, True, rs) for _ in range(NSHUF)])     # NSHUF x n
    p_each = (1 + (null >= r_obs[None, :]).sum(axis=0)) / (NSHUF + 1)
    p_group = (1 + (null.mean(axis=1) >= r_obs.mean()).sum()) / (NSHUF + 1)
    cons[g] = dict(r=r_obs.tolist(), r_median=float(np.median(r_obs)), null_median=float(np.median(null)),
                   n_match=int((p_each < 0.05).sum()), n=int(sel.size), p_group=float(p_group))
    print("consistency", g, "median r %.2f (shift null %.2f), %d/%d match, group P %.3g" %
          (np.median(r_obs), np.median(null), (p_each < 0.05).sum(), sel.size, p_group))

# PCA of remainder patterns: how much does one pattern explain (equal n per class)
pc1 = {}
nmin = min(groups["IED"].size, groups["DS2"].size)
for g in ("DS2", "IED", "BT"):
    sel = groups[g]
    if sel.size < 5:
        continue
    v = []
    for b in range(50):
        s_ = np.random.default_rng(b).choice(sel, min(nmin, sel.size), replace=False)
        M = P_all[s_].reshape(s_.size, -1)
        v.append(PCA(1).fit(M).explained_variance_ratio_[0])
    pc1[g] = float(np.median(v))

# is an IED's remainder its own pattern, or the same leftover a DS2 leaves? each event against its own class's
# leave-one-out mean and against the other class's mean (paired)
own_vs_other = {}
big = groups["DS2"][size[groups["DS2"]] >= np.percentile(size[groups["DS2"]], 75)]   # DS2s as large as IEDs
for g, h in (("IED", "DS2"), ("IED", "DS2big"), ("BT", "DS2"), ("DS2", "IED")):
    a, b = groups[g], (big if h == "DS2big" else groups[h])
    if a.size < 5 or b.size < 5:
        continue
    Pa = P_all[a].reshape(a.size, -1)
    mb = P_all[b].reshape(b.size, -1).mean(axis=0)
    tot = Pa.sum(axis=0)
    r_own = np.array([np.corrcoef(Pa[j], (tot - Pa[j]) / (a.size - 1))[0, 1] for j in range(a.size)])
    r_oth = np.array([np.corrcoef(Pa[j], mb)[0, 1] for j in range(a.size)])
    w = stats.wilcoxon(r_own, r_oth)
    own_vs_other[g + "_vs_" + h] = dict(r_own_median=float(np.median(r_own)), r_other_median=float(np.median(r_oth)),
                                        n_own_better=int((r_own > r_oth).sum()), n=int(a.size), p=float(w.pvalue),
                                        r_own=r_own.tolist(), r_other=r_oth.tolist())
    print("own vs other", g, h, "%.2f vs %.2f, %d/%d closer to own, P %.3g" %
          (np.median(r_own), np.median(r_oth), (r_own > r_oth).sum(), a.size, w.pvalue))
r_means = None
if groups["IED"].size and groups["DS2"].size:
    r_means = float(np.corrcoef(P_all[groups["IED"]].mean(axis=0).ravel(), P_all[groups["DS2"]].mean(axis=0).ravel())[0, 1])

# what each event's remainder looks like at the peak: its CSD profile against this mouse's DS1 and DS2 profiles
prof0 = {g: csd(WL[groups[g]].mean(axis=0))[:, pkw].mean(axis=1) for g in ("DS1", "DS2") if groups[g].size}
CRpk = CR[:, :, pkw].mean(axis=2)


def rc0(a, b):
    m = hip & np.isfinite(a) & np.isfinite(b)
    return float(np.corrcoef(a[m], b[m])[0, 1])


r_like = {h: np.array([rc0(CRpk[i], prof0[h]) for i in range(ev_idx.size)]) for h in prof0}
like = {}
for g in ("DS2", "DS3", "BT", "IED"):
    if groups[g].size:
        like[g] = {h: float(np.median(r_like[h][groups[g]])) for h in r_like}
for g in ("BT", "IED"):
    if groups[g].size >= 3 and "DS1" in r_like:
        like[g]["p_DS1_like_vs_DS2"] = float(stats.mannwhitneyu(r_like["DS1"][groups[g]],
                                                                r_like["DS1"][groups["DS2"]]).pvalue)
# size-matched: the DS2s as large as the IEDs
if big.size >= 3 and "DS1" in r_like:
    like["DS2_largest_quarter"] = {h: float(np.median(r_like[h][big])) for h in r_like}
    if groups["IED"].size >= 3:
        like["IED"]["p_DS1_like_vs_largest_DS2"] = float(stats.mannwhitneyu(r_like["DS1"][groups["IED"]],
                                                                            r_like["DS1"][big]).pvalue)
print("remainder looks like:", like)

# remainder against size: does an IED leave more than a DS2 of its size would?
lx = np.log10(np.maximum(size, 1e-6))
ly = np.log10(e_rem / e_base)
d2 = groups["DS2"]
d2 = d2[size[d2] > 0]
fitln = stats.linregress(lx[d2], ly[d2])
resid = ly - (fitln.intercept + fitln.slope * lx)
sd_res = float(np.std(resid[d2], ddof=2))
above = {}
for g in ("BT", "IED"):
    sel = groups[g][size[groups[g]] > 0]
    if sel.size >= 3:
        above[g] = dict(n_above_band=int((resid[sel] > 1.96 * sd_res).sum()), n=int(sel.size),
                        p_vs_DS2=float(stats.mannwhitneyu(resid[sel], resid[d2], alternative="greater").pvalue),
                        median_resid=float(np.median(resid[sel])))

# fast power against size: more fast activity than a DS2 of the same size?
lf = np.log10(f_tot / f_base)
fln = stats.linregress(lx[d2], lf[d2])
fres = lf - (fln.intercept + fln.slope * lx)
fsd = float(np.std(fres[d2], ddof=2))
for g in ("BT", "IED"):
    sel = groups[g][size[groups[g]] > 0]
    if sel.size >= 3:
        above[g].update(fast_n_above_band=int((fres[sel] > 1.96 * fsd).sum()), fast_median_resid=float(np.median(fres[sel])),
                        fast_p_vs_DS2=float(stats.mannwhitneyu(fres[sel], fres[d2], alternative="greater").pvalue))
fast_fit = dict(slope=float(fln.slope), intercept=float(fln.intercept), sd=fsd)


# fast power by class and part
def med(v, g):
    return float(np.median(v[groups[g]])) if groups[g].size else None


fast = {g: dict(total=med(f_tot / f_base, g), shared=med(f_sh / f_base, g), remainder=med(f_rem / f_base, g))
        for g in ("base", "DS1", "DS2", "DS3", "BT", "IED")}
ptests = {}
for g in ("BT", "IED"):
    if groups[g].size >= 3:
        ptests["remainder_fast_%s_vs_DS2" % g] = float(stats.mannwhitneyu(f_rem[groups[g]], f_rem[groups["DS2"]]).pvalue)
        ptests["remainder_frac_%s_vs_DS2" % g] = float(stats.mannwhitneyu((e_rem / e_tot)[groups[g]],
                                                                          (e_rem / e_tot)[groups["DS2"]]).pvalue)
        # where is an IED's fast activity: inside the shared generator or in the remainder?
        ptests["fast_share_in_remainder_%s_vs_DS2" % g] = float(stats.mannwhitneyu(
            (f_rem / (f_rem + f_sh))[groups[g]], (f_rem / (f_rem + f_sh))[groups["DS2"]]).pvalue)

# shape of the shared activation in time: width at half height
def fwhm(s):
    s = s - np.median(s[np.abs(tt) > 80])
    pk = int(np.argmax(np.where(np.abs(tt) <= 15, s, -np.inf)))
    h = s[pk] / 2
    if h <= 0:
        return np.nan
    a = pk
    while a > 0 and s[a] > h:
        a -= 1
    b = pk
    while b < tt.size - 1 and s[b] > h:
        b += 1
    return float(b - a)


width = np.array([fwhm(SL[i, 0]) for i in range(ev_idx.size)])
wid = {g: float(np.nanmedian(width[groups[g]])) for g in ("DS2", "BT", "IED") if groups[g].size}
if groups["IED"].size >= 3:
    wi, wd = width[groups["IED"]], width[groups["DS2"]]
    ptests["width_IED_vs_DS2"] = float(stats.mannwhitneyu(wi[np.isfinite(wi)], wd[np.isfinite(wd)]).pvalue)

# ------------------------------------------------------------------ check without ICA: subtract a scaled mean DS2
M = WL[ds2_fit].mean(axis=0).astype(float)
gh = good[hip[good]]


def tmpl_rem(V):
    best = None
    for sh in range(-5, 6):
        Ms = np.roll(M, sh, axis=1)
        a, b = Ms[gh][:, pw].ravel(), V[gh][:, pw].ravel()
        g_ = a @ b / (a @ a)
        r_ = V - g_ * Ms
        e_ = (r_[gh][:, pw] ** 2).sum()
        if best is None or e_ < best[0]:
            best = (e_, r_)
    return best[1]


RT = np.stack([tmpl_rem(WL[i].astype(float)) for i in range(ev_idx.size)])
CRT = csd(RT)
PT = CRT[:, hip][:, :, pw]
tcons = {}
groups["DS2_largest_quarter"] = big
for g in ("DS2", "DS2_largest_quarter", "DS3", "BT", "IED"):
    sel = groups[g]
    if sel.size >= 5:
        Pm = PT[sel].reshape(sel.size, -1)
        tot = Pm.sum(axis=0)
        r_ = [np.corrcoef(Pm[j], (tot - Pm[j]) / (sel.size - 1))[0, 1] for j in range(sel.size)]
        tcons[g] = float(np.median(r_))
del groups["DS2_largest_quarter"]
# do the two remainders agree? mean IED remainder pattern, ICA vs template; and the template remainder's look
agree = None
t_like = {}
if groups["IED"].size:
    agree = float(np.corrcoef(P_all[groups["IED"]].mean(axis=0).ravel(), PT[groups["IED"]].mean(axis=0).ravel())[0, 1])
    CRTpk = CRT[:, :, pkw].mean(axis=2)
    for g in ("BT", "IED"):
        if groups[g].size:
            t_like[g] = {h: rc0(CRTpk[groups[g]].mean(axis=0), prof0[h]) for h in prof0}

# the shared map against the DS1, DS2 and IED CSD profiles at the peak
prof = {g: csd(WL[groups[g]].mean(axis=0))[:, pkw].mean(axis=1) for g in ("DS1", "DS2", "BT", "IED") if groups[g].size}
Acsd = csd(Ash, axis=0)


def rc(a, b):
    m = hip & np.isfinite(a) & np.isfinite(b)
    return float(np.corrcoef(a[m], b[m])[0, 1])


rmap = {g: [rc(Acsd[:, j], prof[g]) for j in range(len(ks))] for g in prof}
rem_prof = {g: CR[groups[g]].mean(axis=0)[:, pkw].mean(axis=1) for g in ("DS2", "BT", "IED") if groups[g].size}
r_rem = {g: {h: rc(rem_prof[g], prof[h]) for h in prof} for g in rem_prof}
print("shared map vs class CSD:", rmap)
print("remainder at the peak vs class CSD:", r_rem)

summary = dict(lab=lab, proj=str(L["proj"]), gid=gid, K=K, shared=ks, shared_stability=stab.tolist(),
               ds2_share=ds2_share.tolist(), counts={g: int(v.size) for g, v in groups.items()},
               n_ds2_fit=int(ds2_fit.size), r_map=rmap, r_remainder_peak=r_rem,
               remainder_frac_median={g: med(e_rem / e_tot, g) for g in ("DS2", "BT", "IED", "DS1", "DS3")},
               shared_frac_median={g: med(e_sh / e_tot, g) for g in ("DS2", "BT", "IED", "DS1", "DS3")},
               size_median={g: med(size, g) for g in ("DS1", "DS2", "DS3", "BT", "IED")},
               consistency=cons, pc1=pc1, size_fit=dict(slope=float(fitln.slope), intercept=float(fitln.intercept),
                                                        sd=sd_res), fast_fit=fast_fit, above=above, fast=fast, width_ms=wid,
               tests=ptests, own_vs_other=own_vs_other, r_mean_remainders_IED_DS2=r_means, looks_like=like,
               template_check=dict(consistency=tcons, agree_with_ica=agree, mean_remainder_looks_like=t_like))
json.dump(summary, open(os.path.join(D, lab + "_remainder.json"), "w"), indent=1)
np.savez_compressed(os.path.join(D, lab + "_remainder.npz"), tt=tt, role=role, ev_t=ev_t, Ash=Ash, Acsd=Acsd,
                    hip=hip, good=good, layers=np.array(layers), size=size, e_tot=e_tot, e_sh=e_sh, e_rem=e_rem,
                    e_base=e_base, f_tot=f_tot, f_sh=f_sh, f_rem=f_rem, f_base=f_base, width=width, resid=resid,
                    S_shared=SL[:, 0],
                    CL_mean=np.stack([CL[groups[g]].mean(axis=0) if groups[g].size else np.zeros((64, tt.size))
                                      for g in ("DS2", "BT", "IED")]),
                    CS_mean=np.stack([CS[groups[g]].mean(axis=0) if groups[g].size else np.zeros((64, tt.size))
                                      for g in ("DS2", "BT", "IED")]),
                    CR_mean=np.stack([CR[groups[g]].mean(axis=0) if groups[g].size else np.zeros((64, tt.size))
                                      for g in ("DS2", "BT", "IED")]),
                    CR_peak=CRpk, P_ied=P_all[groups["IED"]], P_ds2=P_all[groups["DS2"]],
                    r_like_DS1=r_like.get("DS1", np.zeros(ev_idx.size)), r_like_DS2=r_like.get("DS2", np.zeros(ev_idx.size)),
                    CRT_mean=np.stack([CRT[groups[g]].mean(axis=0) if groups[g].size else np.zeros((64, tt.size))
                                       for g in ("DS2", "BT", "IED")]),
                    prof=np.stack([prof.get(g, np.zeros(64)) for g in ("DS1", "DS2", "BT", "IED")]),
                    rem_prof=np.stack([rem_prof.get(g, np.zeros(64)) for g in ("DS2", "BT", "IED")]))
print(json.dumps({k: v for k, v in summary.items() if k not in ("consistency",)}, indent=1)[:4000])
