"""STEP 3. Spatial ICA on one recording's events, and what it says about IEDs. Read only (writes only to data/ and out/).

  python step3_ica.py m28
  python step3_ica.py m1604

The model: every contact's LFP is a weighted sum of a few sources, each with a fixed depth profile (its "map"). ICA finds the
maps and each source's time course ("activation"). If an IED is a dentate spike riding on something pathological, then an
IED should be the DS component(s) plus a component the ordinary DS does not use.

1. Filter: 60/120/180 Hz notch, then 1-250 Hz (zero phase, Butterworth order 3). Bad contacts filled from their neighbours.
2. Windows of +-100 ms around every event, and as many random baseline moments (at least 1 s from any event).
3. Fit (FastICA after PCA to the dimensions holding 99% of the variance, capped at 12) on a balanced set: every IED and BT,
   DS sampled to 3x the IEDs (or all of them if fewer), and as many baseline windows as DS.
4. Stability: 40 refits on bootstrap resamples; a component is kept when its map comes back (|r| >= 0.9) in 80% of them.
5. Per component and class: its share of each event's energy within +-10 ms of the peak, and its activation at the peak.
6. The test: remove the components that IEDs use far more than DS; does what is left of each IED look like this mouse's DS?
P values are raw and exploratory (no correction).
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
HALF = 100              # ms, the fit window
PLOT_HALF = 150         # ms, the drawn window
PEAK = 10               # ms, the energy window
NBOOT = 40
SEED = 0
EXTRA_BAD = {"m1604": [42, 43]}     # KCNT1: contacts 42 and 43 rebuilt, as in the KCNT1 poster's reads (gain fault)

lab = sys.argv[1]
rng = np.random.default_rng(SEED)
L = np.load(os.path.join(D, lab + "_labels.npz"), allow_pickle=True)
meta = json.load(open(os.path.join(CACHE, lab + "_lfp1k.json")))
X = np.load(os.path.join(CACHE, lab + "_lfp1k.npy"), mmap_mode="r")
gid = str(L["gid"])
sx = json.load(open(os.path.join(SEXT, gid + ".json")))
layers = sx["answer"]["layers"]

# ------------------------------------------------------------------ bad contacts: the battery's, plus a data check
bad = sorted(set(int(b) for b in L["bad"]) | set(EXTRA_BAD.get(lab, [])))
seg = np.asarray(X[:, 600_000:660_000], float)          # one minute, for the check
seg = seg - seg.mean(axis=1, keepdims=True)
sd = seg.std(axis=1)
nb_r = np.full(64, np.nan)
for i in range(64):
    nbr = [j for j in (i - 1, i + 1) if 0 <= j < 64 and (j + 1) not in bad]
    if nbr:
        nb_r[i] = np.mean([np.corrcoef(seg[i], seg[j])[0, 1] for j in nbr])
flag = [i + 1 for i in range(64) if (i + 1) not in bad and (sd[i] < 0.2 * np.median(sd) or nb_r[i] < 0.5)]
bad = sorted(set(bad) | set(flag))
good = np.array([i for i in range(64) if (i + 1) not in bad])
print(lab, "bad contacts (1-based):", bad, "data-flagged:", flag)


def fill_fast(V):
    out = V.copy()
    badi = np.array([b - 1 for b in bad])
    if badi.size:
        for k0 in range(0, V.shape[1], 20000):
            blk = V[good, k0:k0 + 20000]
            for bi in badi:
                lo = good[good < bi]
                hi = good[good > bi]
                if lo.size and hi.size:
                    a, b = lo[-1], hi[0]
                    w = (bi - a) / (b - a)
                    out[bi, k0:k0 + 20000] = (1 - w) * V[a, k0:k0 + 20000] + w * V[b, k0:k0 + 20000]
                else:
                    out[bi, k0:k0 + 20000] = V[(lo[-1] if lo.size else hi[0]), k0:k0 + 20000]
    return out


def csd(V, axis=0):
    """Second difference down the shank, sink negative (the battery's csd_rows); edge rows copy their neighbour."""
    V = np.moveaxis(np.asarray(V, float), axis, 0)
    C = np.full_like(V, np.nan)
    C[1:-1] = -(V[:-2] - 2.0 * V[1:-1] + V[2:])
    C[0], C[-1] = C[1], C[-2]
    return np.moveaxis(C, 0, axis)


# ------------------------------------------------------------------ filter (in pieces, with margin)
def filt_all(X):
    sos = sg.butter(3, [1.0, 250.0], btype="band", fs=FS, output="sos")
    notches = [sg.iirnotch(f, 30.0, FS) for f in (60.0, 120.0, 180.0)]
    n = X.shape[1]
    Y = np.empty(X.shape, np.float32)
    P, M = 300_000, 5_000
    for a in range(0, n, P):
        lo, hi = max(0, a - M), min(n, a + P + M)
        blk = np.asarray(X[:, lo:hi], float)
        for b_, a_ in notches:
            blk = sg.filtfilt(b_, a_, blk, axis=1)
        blk = sg.sosfiltfilt(sos, blk, axis=1)
        Y[:, a:min(n, a + P)] = blk[:, a - lo:a - lo + min(P, n - a)]
    return Y


fpath = os.path.join(CACHE, lab + "_filt.npy")
if os.path.isfile(fpath):
    Y = np.load(fpath, mmap_mode="r")
else:
    Y = filt_all(X)
    Y = fill_fast(Y)
    np.save(fpath, Y)
    Y = np.load(fpath, mmap_mode="r")
n = Y.shape[1]

# ------------------------------------------------------------------ events and classes
t = np.asarray(L["t"], float)
cls = np.asarray(L["cls"]).astype(str)
dst = np.asarray(L["dstype"], int)
drawn = np.asarray(L["drawn"], bool)
t0 = float(meta["t0"] or 0.0)
idx = np.round((t - t0) * FS).astype(int)
ok = (idx - PLOT_HALF - 1 >= 0) & (idx + PLOT_HALF + 1 < n) & (cls != "outside")
# label for each event: DS1 / DS2 / DS3 / DSx (no type) / BT / IED
lab_ev = np.array(["DS%s" % ({1: "1", 2: "2", 3: "3"}.get(d, "x")) if c == "DS" else c for c, d in zip(cls, dst)])
# baseline: random moments at least 1 s from any event
nb = int((cls == "DS").sum())
cand = rng.uniform(5.0, n / FS - 5.0, size=nb * 20)
cand = cand[np.min(np.abs(cand[:, None] - (t - t0)[None, :]), axis=1) >= 1.0][:nb]
bidx = np.round(cand * FS).astype(int)

ev_idx = np.r_[idx[ok], bidx]
ev_lab = np.r_[lab_ev[ok], np.array(["base"] * bidx.size)]
ev_drawn = np.r_[drawn[ok], np.zeros(bidx.size, bool)]
W = np.stack([np.asarray(Y[:, i - PLOT_HALF:i + PLOT_HALF + 1], float) for i in ev_idx])   # ev x 64 x 301
tt = np.arange(-PLOT_HALF, PLOT_HALF + 1)
fitw = np.abs(tt) <= HALF
print("events:", {k: int((ev_lab == k).sum()) for k in sorted(set(ev_lab))})

# ------------------------------------------------------------------ reproduction check: my DS CSD against the battery's
ds_mask = np.isin(ev_lab, ["DS1", "DS2", "DS3", "DSx"])
my_ds_csd = csd(W[ds_mask].mean(axis=0))                     # 64 x 301
bat = np.asarray(L["csd_ds_mean"], float)                    # 64 x 101 (+-50 ms) battery (5-100 Hz)
bt_ms = np.asarray(L["t_ms"], float)
mine_on = my_ds_csd[:, np.searchsorted(tt, np.round(bt_ms).astype(int))]
gm = np.isfinite(bat).all(axis=1) & np.isfinite(mine_on).all(axis=1)
gm[[b - 1 for b in bad if 0 < b <= 64]] = False
r_check = float(np.corrcoef(bat[gm].ravel(), mine_on[gm].ravel())[0, 1])
pk_bat = np.asarray(L["mean_csd_peak"], float)
pk_mine = my_ds_csd[:, np.abs(tt) <= 3].mean(axis=1)
r_peak = float(np.corrcoef(pk_bat[gm], pk_mine[gm])[0, 1])
print("reproduction: mean DS CSD vs battery r = %.3f (whole +-50 ms), peak profile r = %.3f" % (r_check, r_peak))


# ------------------------------------------------------------------ the fit set
def fit_set(r):
    pick = []
    nI = int((ev_lab == "IED").sum())
    for k in ("IED", "BT"):
        pick += list(np.where(ev_lab == k)[0])
    dsi = np.where(ds_mask)[0]
    nds = min(dsi.size, max(3 * nI, 60))
    pick += list(r.choice(dsi, nds, replace=False))
    bi = np.where(ev_lab == "base")[0]
    pick += list(r.choice(bi, min(bi.size, nds), replace=False))
    return np.array(pick)


def concat(sel):
    return np.concatenate([W[i][:, fitw] for i in sel], axis=1)   # 64 x (n*201)


def fit(sel, seed):
    Z = concat(sel)[good]                     # only real contacts enter the fit
    mu = Z.mean(axis=1, keepdims=True)
    p = PCA().fit((Z - mu).T)
    k = int(np.clip(np.searchsorted(np.cumsum(p.explained_variance_ratio_), 0.99) + 1, 4, 12))
    k = int(os.environ.get("ICA_K", k))     # a check: force more components than 99% variance asks for
    ica = FastICA(n_components=k, whiten="unit-variance", max_iter=2000, tol=1e-5, random_state=seed)
    ica.fit((Z - mu).T)
    A = np.zeros((64, k))
    A[good] = ica.mixing_
    for i in range(64):                      # maps at bad contacts: filled as the data were
        if (i + 1) in bad:
            A[i] = [np.interp(i, good, A[good, j]) for j in range(k)]
    return ica, mu, A, k


sel0 = fit_set(np.random.default_rng(SEED))
ica0, mu0, A0, K = fit(sel0, SEED)
print("components:", K)

# stability
hits = np.zeros(K)
for b in range(NBOOT):
    rb = np.random.default_rng(1000 + b)
    sel = fit_set(rb)
    sel = rb.choice(sel, sel.size, replace=True)
    _, _, Ab, _ = fit(sel, 1000 + b)
    Cc = np.abs(np.corrcoef(A0[good].T, Ab[good].T)[:K, K:])
    hits += (Cc.max(axis=1) >= 0.9)
stab = hits / NBOOT
print("stability:", np.round(stab, 2))


# ------------------------------------------------------------------ activations on every event window
def activ(i):
    Z = W[i][good] - mu0
    return ica0.transform(Z.T).T            # K x 301


S = np.stack([activ(i) for i in range(len(ev_idx))])    # ev x K x 301
# sign: the mean activation over all non-baseline events at the peak is positive; the map carries the sign with it
pkw = np.abs(tt) <= 3
sgn = np.sign(S[ev_lab != "base"][:, :, pkw].mean(axis=(0, 2)))
sgn[sgn == 0] = 1
S *= sgn[None, :, None]
A0 = A0 * sgn[None, :]

# energy share within +-PEAK ms: component k's reconstruction energy over the sum over components
ew = np.abs(tt) <= PEAK
E = np.zeros((len(ev_idx), K))
for k in range(K):
    rec = A0[good, k][None, :, None] * S[:, k, None, :]          # ev x good x 301
    E[:, k] = (rec[:, :, ew] ** 2).sum(axis=(1, 2))
share = E / E.sum(axis=1, keepdims=True)
peak = S[:, :, pkw].mean(axis=2) * np.linalg.norm(A0[good], axis=0)[None, :]   # activation at the peak, in map units (uV)

CLASSES = ["base", "DS1", "DS2", "DS3", "BT", "IED"]
test_ok = ~ev_drawn
mshare = {c: share[(ev_lab == c) & test_ok].mean(axis=0) if ((ev_lab == c) & test_ok).any() else np.full(K, np.nan)
          for c in CLASSES}
ds_all = ds_mask & test_ok
ied = (ev_lab == "IED") & test_ok
btm = (ev_lab == "BT") & test_ok

# which components: DS components (largest share in DS) and IED-extra components (IED share >> DS share)
ds_share = share[ds_all].mean(axis=0)
ied_share = share[ied].mean(axis=0) if ied.any() else np.zeros(K)
ratio = (ied_share + 1e-3) / (ds_share + 1e-3)
order = np.argsort(-(ds_share + ied_share))
extra = [k for k in range(K) if stab[k] >= 0.8 and ratio[k] >= 2.0 and ied_share[k] >= 0.10]
dsc = [k for k in range(K) if stab[k] >= 0.8 and ds_share[k] >= 0.15 and k not in extra]


# DS1 vs DS2: correlation of each component's CSD map with the DS1 and DS2 mean CSD at the peak (my reads)
def pk_csd(mask):
    return csd(W[mask].mean(axis=0))[:, pkw].mean(axis=1) if mask.any() else np.full(64, np.nan)


prof = {c: pk_csd((ev_lab == c) & test_ok) for c in ("DS1", "DS2", "BT", "IED")}
prof["DS"] = pk_csd(ds_all)
Amap_csd = csd(A0, axis=0)
hip = np.array([l not in ("th", "wm", "alv", "out", "brain") for l in layers]) & np.isin(np.arange(64), good)
hip[[0, 63]] = False


def rcorr(a, b):
    m = hip & np.isfinite(a) & np.isfinite(b)
    return float(np.corrcoef(a[m], b[m])[0, 1]) if m.sum() > 3 else np.nan


comp = []
for k in range(K):
    d1, d2 = peak[(ev_lab == "DS1") & test_ok, k], peak[(ev_lab == "DS2") & test_ok, k]
    p12 = stats.mannwhitneyu(d1, d2).pvalue if d1.size >= 5 and d2.size >= 5 else np.nan
    ladder = [peak[(ev_lab == c) & test_ok, k] for c in ("DS1", "DS2", "BT", "IED")]
    xs = np.concatenate([np.full(v.size, j) for j, v in enumerate([np.r_[ladder[0], ladder[1]], ladder[2], ladder[3]])])
    ys = np.concatenate([np.r_[ladder[0], ladder[1]], ladder[2], ladder[3]])
    rho, prho = stats.spearmanr(xs, ys) if ys.size > 5 else (np.nan, np.nan)
    comp.append(dict(k=k, stab=float(stab[k]), share={c: float(mshare[c][k]) for c in CLASSES},
                     peak_med={c: float(np.median(peak[(ev_lab == c) & test_ok, k])) if ((ev_lab == c) & test_ok).any()
                               else None for c in CLASSES},
                     ds1_vs_ds2_p=float(p12), ladder_rho=float(rho), ladder_p=float(prho),
                     r_csd_DS1=rcorr(Amap_csd[:, k], prof["DS1"]), r_csd_DS2=rcorr(Amap_csd[:, k], prof["DS2"]),
                     r_csd_IED=rcorr(Amap_csd[:, k], prof["IED"]),
                     role="IED-extra" if k in extra else ("DS" if k in dsc else ("unstable" if stab[k] < 0.8 else "other"))))

# ------------------------------------------------------------------ the test: take the extra components out of each IED
def csd_peak_of(Wev):
    return csd(Wev)[:, pkw].mean(axis=1)


res = {}
if ied.any() and extra:
    keep = [k for k in range(K) if k not in extra]
    r_raw, r_clean, r_extra_only, f_ds = [], [], [], []
    for i in np.where(ied)[0]:
        full = A0[:, :] @ S[i] + 0.0
        clean = A0[:, keep] @ S[i, keep]
        r_raw.append(rcorr(csd_peak_of(W[i]), prof["DS"]))
        r_clean.append(rcorr(csd_peak_of(clean), prof["DS"]))
        r_extra_only.append(rcorr(csd_peak_of(A0[:, extra] @ S[i, extra]), prof["DS"]))
        f_ds.append(float(share[i, dsc].sum()) if dsc else np.nan)
    # the same for DS (should change little: they barely use the extra components)
    d_raw, d_clean = [], []
    for i in np.where(ds_all)[0]:
        clean = A0[:, keep] @ S[i, keep]
        d_raw.append(rcorr(csd_peak_of(W[i]), prof["DS"]))
        d_clean.append(rcorr(csd_peak_of(clean), prof["DS"]))
    r_raw, r_clean = np.array(r_raw), np.array(r_clean)
    w = stats.wilcoxon(r_clean, r_raw) if r_raw.size >= 5 else None
    res = dict(n_ied=int(ied.sum()), extra=extra, ds_components=dsc,
               ied_vs_DS_r_raw_median=float(np.nanmedian(r_raw)), ied_vs_DS_r_clean_median=float(np.nanmedian(r_clean)),
               ied_extra_only_r_median=float(np.nanmedian(r_extra_only)),
               wilcoxon_p=float(w.pvalue) if w else None,
               share_of_ied_energy_in_DS_components_median=float(np.nanmedian(f_ds)),
               share_of_ied_energy_in_extra_median=float(np.median(share[ied][:, extra].sum(axis=1))),
               share_of_DS_energy_in_extra_median=float(np.median(share[ds_all][:, extra].sum(axis=1))),
               share_of_BT_energy_in_extra_median=float(np.median(share[btm][:, extra].sum(axis=1))) if btm.any() else None,
               share_of_base_energy_in_extra_median=float(np.median(share[ev_lab == "base"][:, extra].sum(axis=1))),
               ds_vs_DS_r_raw_median=float(np.nanmedian(d_raw)), ds_vs_DS_r_clean_median=float(np.nanmedian(d_clean)),
               r_raw=r_raw.tolist(), r_clean=r_clean.tolist())
    # ladder on the extra components' summed energy share: DS < BT < IED
    groups = [share[ds_all][:, extra].sum(axis=1), share[btm][:, extra].sum(axis=1), share[ied][:, extra].sum(axis=1)]
    xs = np.concatenate([np.full(g.size, j) for j, g in enumerate(groups)])
    rho, p = stats.spearmanr(xs, np.concatenate(groups))
    res["extra_share_ladder_rho"], res["extra_share_ladder_p"] = float(rho), float(p)
    if btm.sum() >= 3:
        res["BT_vs_DS_extra_share_p"] = float(stats.mannwhitneyu(groups[1], groups[0]).pvalue)
        res["IED_vs_BT_extra_share_p"] = float(stats.mannwhitneyu(groups[2], groups[1]).pvalue)

summary = dict(lab=lab, proj=str(L["proj"]), gid=gid, bad=bad, data_flagged=flag, K=K, stability=stab.tolist(),
               repro_r_whole=r_check, repro_r_peak=r_peak, winner=str(L["winner"]), winner_si=float(L["winner_si"]),
               counts={c: int(((ev_lab == c) & test_ok).sum()) for c in CLASSES}, n_drawn_left_out=int(ev_drawn.sum()),
               components=comp, test=res)
TAG = lab + ("_k" + os.environ["ICA_K"] if os.environ.get("ICA_K") else "")
json.dump(summary, open(os.path.join(D, TAG + "_ica.json"), "w"), indent=1)
np.savez_compressed(os.path.join(D, TAG + "_ica.npz"), A=A0, Acsd=Amap_csd, S_mean=np.stack([S[(ev_lab == c) & test_ok].mean(axis=0) if ((ev_lab == c) & test_ok).any()
                                                    else np.zeros((K, tt.size)) for c in CLASSES]),
                    classes=np.array(CLASSES), tt=tt, share=share, ev_lab=ev_lab, ev_drawn=ev_drawn, peak=peak,
                    prof=np.stack([prof[c] for c in ("DS", "DS1", "DS2", "BT", "IED")]),
                    prof_names=np.array(["DS", "DS1", "DS2", "BT", "IED"]), layers=np.array(layers),
                    my_ds_csd=my_ds_csd, bat_csd=bat, bat_tms=bt_ms, hip=hip, good=good,
                    W_ied=W[ied] if ied.any() else np.zeros((0, 64, tt.size)), S_ied=S[ied] if ied.any() else np.zeros((0, K, tt.size)),
                    W_ds_mean=W[ds_all].mean(axis=0), W_bt_mean=W[btm].mean(axis=0) if btm.any() else np.zeros((64, tt.size)))
print(json.dumps({k: v for k, v in res.items() if k not in ("r_raw", "r_clean")}, indent=1))
for c in comp:
    print(c["k"], c["role"], "stab %.2f" % c["stab"], {k: round(v, 3) for k, v in c["share"].items()},
          "rDS1 %.2f rDS2 %.2f rIED %.2f" % (c["r_csd_DS1"], c["r_csd_DS2"], c["r_csd_IED"]), "DS1vDS2 p %.3g" % c["ds1_vs_ds2_p"],
          "ladder rho %.2f p %.3g" % (c["ladder_rho"], c["ladder_p"]))
