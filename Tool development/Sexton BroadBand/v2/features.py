# -*- coding: utf-8 -*-
"""Per-row features and classical landmarks for one pack.

    python -I features.py [--dataset D] [--workers N] [--limit N] [--redo]

Every pack is read the same way, whatever probe made it:
  * rows are put on a common 20 um grid along the shank (row 0 = top);
  * up to FEAT_SECONDS of awake LFP is cut into 2 s windows and each window
    is called theta (top 40% of theta/delta) or non-theta (bottom 40%);
  * spectra by FFT: band power per row for LFP and for current source
    density (CSD), in theta and non-theta windows, each relative to the
    probe's own median row;
  * theta coherence and phase of every row against the strongest-theta row;
  * sharp-wave ripples (Toothy's channel pick: most 120-200 Hz power where
    theta is weak), their ripple-power and sharp-wave (LFP and CSD) profiles;
  * dentate spikes by Toothy's method (Incisor's port): 5-100 Hz Butterworth,
    threshold max(4.5 SD, 300 uV), positive peaks 100 ms apart, hilus row =
    argmax of normalised amplitude x normalised count; their LFP and CSD
    profiles; DS1/DS2 split by where each event's sinks sit (two-cluster fit
    of sink distance from the granule source) and by event-wise ICA, keeping
    whichever separates better;
  * landmarks: ripple layer, sharp-wave sink, theta maximum, theta reversal,
    hilus, DS reversal, DS1 and DS2 sinks on both blades, gamma maxima; then
    each row's signed distance to every landmark.
Writes E:\\Sexton Data\\v2_features\\<dataset>\\<rid>.npz.
"""
import argparse
import glob
import json
import os
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths as P  # noqa: E402

FEAT_SECONDS = 1200.0
WIN_S = 2.0
BANDS = [('delta', 1, 4), ('theta', 5, 10), ('beta', 12, 30), ('sgam', 30, 50), ('mgam', 55, 95),
         ('fgam', 100, 140), ('ripple', 150, 250)]
LANDMARKS = ['rip', 'spw_sink', 'theta_max', 'theta_rev', 'hilus', 'ds_rev', 'ds1_up', 'ds2_up', 'ds1_lo',
             'ds2_lo', 'sgam_max', 'mgam_max']
VERSION = 'v2.2'


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


# ------------------------------------------------------------------ reading
def load_pack(path):
    z = np.load(path, allow_pickle=False)
    pk = {k: z[k] for k in z.files}
    pk['meta'] = json.loads(str(pk['meta']))
    pk['truth'] = json.loads(str(pk['truth']))
    pk['lfp_file'] = str(pk['lfp_file'])
    pk['fs'] = float(pk['fs'])
    pk['scale'] = float(pk['scale'])
    return pk


def pick_ranges(pk, seconds=FEAT_SECONDS):
    """Sample ranges (within the lfp file) totalling at most `seconds`, from the middle of each segment."""
    fs = pk['fs']
    segs = [(int(a), int(b)) for a, b in pk['segs'] if b - a > fs * 10]
    tot = sum(b - a for a, b in segs)
    want = int(seconds * fs)
    if tot <= want:
        return segs
    frac = want / tot
    out = []
    for a, b in segs:
        n = int((b - a) * frac)
        m = (a + b) // 2
        out.append((m - n // 2, m - n // 2 + n))
    return out


def grid_matrix(axial, bad):
    """Linear interpolation from good rows onto a 20 um grid (row 0 = top)."""
    depth = axial[0] - axial  # 0 at the top row, growing ventrally
    good = np.flatnonzero(~bad)
    g = np.arange(0.0, depth[good].max() + 1e-6, P.GRID_UM)
    W = np.zeros((len(g), len(axial)), np.float32)
    dg = depth[good]
    for i, x in enumerate(g):
        j = np.searchsorted(dg, x)
        if j <= 0:
            W[i, good[0]] = 1
        elif j >= len(dg):
            W[i, good[-1]] = 1
        else:
            a, b = dg[j - 1], dg[j]
            w = 0.0 if b == a else (x - a) / (b - a)
            W[i, good[j - 1]] += 1 - w
            W[i, good[j]] += w
    return g, W


def auto_bad(X):
    s = np.std(X, axis=1)
    med = np.median(s[s > 0]) if np.any(s > 0) else 1.0
    return (s < 0.05 * med) | (s > 8 * med) | ~np.isfinite(s)


def read_grid(pk, ranges):
    """(G, T) volts on the grid, segment boundaries, grid depths, grid ccf."""
    L = np.load(pk['lfp_file'], mmap_mode='r')
    rows = np.arange(L.shape[0])
    if 'row_index' in pk:
        rows = pk['row_index']
    parts = [np.asarray(L[rows, a:b], np.float32) * pk['scale'] for a, b in ranges]
    X = np.concatenate(parts, axis=1) if len(parts) > 1 else parts[0]
    bounds = np.cumsum([0] + [b - a for a, b in ranges])
    bad = np.asarray(pk['bad'], bool) | auto_bad(X[:, ::50])
    g, W = grid_matrix(np.asarray(pk['axial_um'], float), bad)
    Xg = W @ X
    del X
    ccf = np.asarray(pk['ccf'], float)
    okc = np.isfinite(ccf).all(axis=1) & ~bad
    ccf_g = np.full((len(g), 3), np.nan)
    if okc.sum() >= 2:
        depth = pk['axial_um'][0] - pk['axial_um']
        for k in range(3):
            ccf_g[:, k] = np.interp(g, depth[okc], ccf[okc, k], left=np.nan, right=np.nan)
        # extrapolate a few rows linearly at the ends (packs whose end rows have no coordinates)
        for k in range(3):
            v = ccf_g[:, k]
            fin = np.flatnonzero(np.isfinite(v))
            if len(fin) >= 2 and len(fin) < len(v):
                p = np.polyfit(g[fin], v[fin], 1)
                v[~np.isfinite(v)] = np.polyval(p, g[~np.isfinite(v)])
    mua = np.asarray(pk['mua'], float)
    mua_g = W @ np.nan_to_num(mua) if np.isfinite(mua).any() else np.full(len(g), np.nan)
    return Xg.astype(np.float32), bounds, g, ccf_g, mua_g, bad


# ------------------------------------------------------------------ helpers
def csd_of(V, h=P.GRID_UM):
    """-d2V/dz2 on the grid after a [1 2 1]/4 smoothing; ends copied (sinks negative)."""
    V = np.asarray(V)
    if V.shape[0] < 3:
        return np.zeros_like(V)
    S = V.copy()
    S[1:-1] = 0.25 * V[:-2] + 0.5 * V[1:-1] + 0.25 * V[2:]
    C = np.zeros_like(S)
    C[1:-1] = -(S[:-2] - 2 * S[1:-1] + S[2:]) / (h * 1e-3) ** 2
    C[0], C[-1] = C[1], C[-2]
    return C


def smooth1(v, k=3):
    v = np.asarray(v, float)
    if len(v) < k:
        return v
    w = np.ones(k) / k
    vp = np.pad(v, k // 2, mode='edge')
    return np.convolve(vp, w, mode='valid')


def norm_rows(v):
    v = np.asarray(v, float)
    return v - np.nanmedian(v)


def sosfilt_rows(X, lo, hi, fs, order=3):
    sos = signal.butter(order, [lo, min(hi, fs / 2 * 0.98)], btype='band', fs=fs, output='sos')
    return signal.sosfiltfilt(sos, X, axis=-1, padtype='odd').astype(np.float32)


# ------------------------------------------------------------------ spectra and states
def spectra(Xg, bounds, fs):
    """Per 2 s window: band power per row (LFP and CSD), theta cross-spectra, neighbour coherence."""
    G, T = Xg.shape
    n = int(WIN_S * fs)
    win = np.hanning(n).astype(np.float32)
    f = np.fft.rfftfreq(n, 1 / fs)
    keep = (f >= 1) & ~((np.abs(f - 60) < 1.5) | (np.abs(f - 120) < 1.5) | (np.abs(f - 180) < 1.5) |
                        (np.abs(f - 50) < 1.5) | (np.abs(f - 100) < 1.5) | (np.abs(f - 150) < 1.5))
    bm = [keep & (f >= lo) & (f <= hi) for _, lo, hi in BANDS]
    th = bm[1]
    starts = []
    for a, b in zip(bounds[:-1], bounds[1:]):
        starts += list(range(int(a), int(b) - n + 1, n))
    starts = np.array(starts)
    nw = len(starts)
    PL = np.zeros((nw, len(BANDS), G), np.float32)
    PC = np.zeros((nw, len(BANDS), G), np.float32)
    Sth = []  # theta cross-spectra kept per window as the mean over theta bins of X_i conj(X_ref) later
    Xth = np.zeros((nw, G), np.complex64)  # theta-band complex amplitude (mean over bins) per window
    Cth = np.zeros((nw, G), np.complex64)
    nb = np.zeros((nw, G), np.float32)  # neighbour coherence numerator proxy (broadband 1-120 Hz)
    bb = keep & (f <= 120)
    for k0 in range(0, nw, 64):
        idx = starts[k0:k0 + 64]
        seg = np.stack([Xg[:, s:s + n] for s in idx], 0)  # (w, G, n)
        seg -= seg.mean(axis=2, keepdims=True)
        F = np.fft.rfft(seg * win, axis=2).astype(np.complex64)  # (w, G, nf)
        CF = csd_of(np.moveaxis(F, 1, 0))  # (G, w, nf)
        CF = np.moveaxis(CF, 0, 1)
        A = np.abs(F) ** 2
        AC = np.abs(CF) ** 2
        for bi, m in enumerate(bm):
            PL[k0:k0 + len(idx), bi] = A[:, :, m].mean(axis=2)
            PC[k0:k0 + len(idx), bi] = AC[:, :, m].mean(axis=2)
        # theta: keep the full complex spectrum in band averaged with a phase-preserving sum across bins
        Xth[k0:k0 + len(idx)] = F[:, :, th].sum(axis=2)
        Cth[k0:k0 + len(idx)] = CF[:, :, th].sum(axis=2)
        # neighbour coherence (row with the row below), broadband
        Fb = F[:, :, bb]
        num = np.abs((Fb[:, :-1] * np.conj(Fb[:, 1:])).sum(axis=2))
        den = np.sqrt((np.abs(Fb[:, :-1]) ** 2).sum(axis=2) * (np.abs(Fb[:, 1:]) ** 2).sum(axis=2)) + 1e-30
        c = num / den
        nb[k0:k0 + len(idx), :-1] = c
        nb[k0:k0 + len(idx), -1] = c[:, -1]
    return {'PL': PL, 'PC': PC, 'Xth': Xth, 'Cth': Cth, 'nb': nb, 'starts': starts, 'n': n}


def states(S, sleep_check=False):
    """theta / non-theta windows from the median-row log(theta/delta)."""
    PL = S['PL']
    r = np.log(PL[:, 1] + 1e-30) - np.log(PL[:, 0] + 1e-30)
    score = np.median(r, axis=1)
    hi, lo = np.percentile(score, 60), np.percentile(score, 40)
    th = score >= hi
    nth = score <= lo
    sleepish = np.zeros_like(th)
    if sleep_check:
        # home-cage recordings: drop windows that look like NREM (much more delta than the
        # recording's own median, with little theta)
        dl = np.median(np.log(PL[:, 0] + 1e-30), axis=1)
        z = (dl - np.median(dl)) / (np.std(dl) + 1e-9)
        sleepish = (z > 1.0) & ~th
        nth &= ~sleepish
    return th, nth, sleepish, score


# ------------------------------------------------------------------ events
def ripple_row(PL, nth_mask, rows=None):
    """The ripple layer: most 150-250 Hz power in non-theta windows.

    Toothy's rule (ripple power over theta power, the strongest-theta rows
    dropped) was made for an H3 inside the hippocampus; on a long shank it
    lands in cortex, where theta is weak. So the search is limited to the rows
    above the theta reversal (CA1's oriens/pyramidale side) when there is one."""
    sw = np.median(PL[nth_mask, 6], axis=0) if nth_mask.any() else np.median(PL[:, 6], axis=0)
    v = smooth1(np.log(sw + 1e-30), 3)
    if rows is not None and len(rows):
        return int(rows[np.argmax(v[rows])])
    return int(np.argmax(v))


def ripple_events(Xg, bounds, fs, r):
    """Sharp-wave ripples detected on row r; (row, event samples)."""
    x = sosfilt_rows(Xg[r][None], 120.0, 200.0, fs)[0]
    env = np.abs(signal.hilbert(x)).astype(np.float32)
    k = int(0.01 * fs)
    env = np.convolve(env, np.ones(k) / k, mode='same')
    thr = np.mean(env) + 3 * np.std(env)
    above = env > thr
    # runs of at least 15 ms
    d = np.diff(np.r_[0, above.astype(np.int8), 0])
    on, off = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    ev = []
    for a, b in zip(on, off):
        if b - a >= int(0.015 * fs):
            ev.append(a + int(np.argmax(env[a:b])))
    ev = np.array(ev, int)
    if len(ev):
        keep = np.r_[True, np.diff(ev) > int(0.05 * fs)]
        ev = ev[keep]
    # stay clear of segment edges
    edge = int(0.3 * fs)
    ok = np.ones(len(ev), bool)
    for b in bounds:
        ok &= np.abs(ev - b) > edge
    return r, ev[ok][:1500]


def snippets(Xg, ev, half):
    T = Xg.shape[1]
    ev = ev[(ev - half >= 0) & (ev + half < T)]
    if not len(ev):
        return None, ev
    return np.stack([Xg[:, e - half:e + half] for e in ev], 0), ev  # (E, G, 2h)


def ds_events(Xg, bounds, fs, rows=None):
    """Toothy's dentate spike method on every row (or `rows`); hilus pick; events on the hilus row."""
    Y = sosfilt_rows(Xg, 5.0, 100.0, fs)
    G = Y.shape[0]
    dist = int(round(0.1 * fs))
    per = []
    allowed = np.ones(G, bool) if rows is None or not len(rows) else np.isin(np.arange(G), rows)
    for g in range(G):
        if not allowed[g]:
            per.append((0, 0.0, np.array([], int)))
            continue
        y = Y[g]
        thr = max(4.5 * float(np.std(y)), 300e-6)
        pk, _ = signal.find_peaks(y, height=thr, distance=dist)
        per.append((len(pk), float(np.mean(y[pk])) if len(pk) else 0.0, pk))
    n = np.array([p[0] for p in per], float)
    amp = np.array([p[1] for p in per], float)
    if n.max() <= 0:
        return Y, None, np.array([], int), n, amp
    nn = (n - n.min()) / (np.ptp(n) + 1e-12)
    na = (amp - amp.min()) / (np.ptp(amp) + 1e-12)
    h = int(np.argmax(nn * na))
    ev = per[h][2]
    edge = int(0.3 * fs)
    ok = np.ones(len(ev), bool)
    for b in bounds:
        ok &= np.abs(ev - b) > edge
    return Y, h, ev[ok][:3000], n, amp


def ds_types(Cpk, hil, depth):
    """DS1/DS2 from each event's CSD at its peak. Cpk: (E, G) CSD (sinks negative).

    Method A (sink position): per event, the deepest-going sink above the hilus
    (upper blade) and below it (lower blade), within 400 um; distance of the
    upper sink from the upper granule source; two-cluster Gaussian fit, DS1 =
    the farther cluster.
    Method B (event-wise ICA, as in Tool development/ICA/DS Signatures): ICA of
    the events' CSD profiles over the dentate rows; the component whose map has
    its sink farthest out above the hilus is DS1; events loading on it form
    DS1.
    The method with the larger separation index (gap between cluster means in
    pooled SD) is kept."""
    from sklearn.mixture import GaussianMixture
    E, G = Cpk.shape
    out = {'method': None, 'sep': 0.0}
    if E < 30 or hil is None:
        return out
    lo_r = max(0, hil - int(400 / P.GRID_UM))
    hi_r = min(G, hil + int(400 / P.GRID_UM) + 1)
    up = np.arange(lo_r, hil)
    dn = np.arange(hil + 1, hi_r)
    if len(up) < 4:
        return out
    # granule source above the hilus: most positive mean CSD in the upper rows nearest the hilus
    mean = Cpk.mean(axis=0)
    src_up = up[np.argmax(mean[up][-max(1, len(up) // 2):])] if len(up) else hil
    src_up = up[len(up) // 2 + np.argmax(mean[up][len(up) // 2:])] if len(up) >= 2 else hil
    rows_out = np.arange(lo_r, src_up)
    if len(rows_out) < 3:
        return out
    sink_up = rows_out[np.argmin(Cpk[:, rows_out], axis=1)]
    dist_up = (src_up - sink_up) * P.GRID_UM
    sink_lo = None
    if len(dn) >= 4:
        src_lo = dn[np.argmax(mean[dn][:max(1, len(dn) // 2)])]
        rows_lo = np.arange(src_lo + 1, hi_r)
        if len(rows_lo) >= 3:
            sink_lo = rows_lo[np.argmin(Cpk[:, rows_lo], axis=1)]
    res = {}
    # A: positions
    xa = dist_up.reshape(-1, 1).astype(float) + np.random.default_rng(0).normal(0, 1, (E, 1))
    gm = GaussianMixture(2, random_state=0).fit(xa)
    mu = gm.means_.ravel()
    sd = np.sqrt(gm.covariances_.ravel())
    lab = gm.predict(xa)
    far = int(np.argmax(mu))
    sepA = abs(mu[0] - mu[1]) / np.sqrt((sd[0] ** 2 + sd[1] ** 2) / 2)
    res['A'] = (sepA, lab == far)
    # B: event-wise ICA
    try:
        from sklearn.decomposition import FastICA
        rows = np.arange(lo_r, hi_r)
        Z = Cpk[:, rows] / (np.abs(Cpk[:, rows]).max(axis=1, keepdims=True) + 1e-12)
        k = 4 if E >= 80 else 3
        ica = FastICA(n_components=k, random_state=0, max_iter=800, whiten='unit-variance')
        S = ica.fit_transform(Z)
        Mx = ica.mixing_  # (rows, k)
        best, best_pos = None, None
        for c in range(k):
            m = Mx[:, c] * np.sign(np.median(S[:, c]) or 1)
            upi = np.flatnonzero(rows < src_up)
            if not len(upi):
                continue
            pos = rows[upi][np.argmin(m[upi])]
            if best is None or pos < best_pos:
                best, best_pos = c, pos
        if best is not None:
            s = S[:, best] * np.sign(np.median(S[:, best]) or 1)
            gm2 = GaussianMixture(2, random_state=0).fit(s.reshape(-1, 1))
            mu2 = gm2.means_.ravel()
            sd2 = np.sqrt(gm2.covariances_.ravel())
            l2 = gm2.predict(s.reshape(-1, 1))
            hiC = int(np.argmax(mu2))
            sepB = abs(mu2[0] - mu2[1]) / np.sqrt((sd2[0] ** 2 + sd2[1] ** 2) / 2)
            res['B'] = (sepB, l2 == hiC)
    except Exception:  # noqa: BLE001
        pass
    meth = max(res, key=lambda m: res[m][0])
    sep, is1 = res[meth]
    # DS1 must be the minority-or-farther type by position; check by mean upper sink distance
    if is1.any() and (~is1).any() and dist_up[is1].mean() < dist_up[~is1].mean():
        is1 = ~is1
    out = {'method': meth, 'sep': float(sep), 'sep_A': float(res['A'][0]),
           'sep_B': float(res['B'][0]) if 'B' in res else None,
           'n_ds1': int(is1.sum()), 'n_ds2': int((~is1).sum()), 'src_up': int(src_up), 'is_ds1': is1}
    for nm, sel in (('ds1', is1), ('ds2', ~is1)):
        if sel.sum() >= 5:
            mprof = Cpk[sel].mean(axis=0)
            out[nm + '_up'] = int(rows_out[np.argmin(mprof[rows_out])])
            if sink_lo is not None:
                rl = np.arange(hil + 1, hi_r)
                rl = rl[rl > hil + 1]
                if len(rl):
                    out[nm + '_lo'] = int(rl[np.argmin(mprof[rl])])
    return out


# ------------------------------------------------------------------ main per pack
def compute(pack_path, out_path):
    t0 = time.time()
    pk = load_pack(pack_path)
    fs = pk['fs']
    ranges = pick_ranges(pk)
    Xg, bounds, depth, ccf_g, mua_g, bad = read_grid(pk, ranges)
    G, T = Xg.shape
    sleep_check = pk['meta'].get('dataset') == 'dvorak'
    S = spectra(Xg, bounds, fs)
    th, nth, sleepish, score = states(S, sleep_check)
    PL, PC = S['PL'], S['PC']
    feats, names = [], []

    def add(v, nm):
        feats.append(np.asarray(v, float))
        names.append(nm)
    for bi, (bn, _, _) in enumerate(BANDS):
        for sname, m in (('th', th), ('nth', nth)):
            if m.sum() < 3:
                m = np.ones_like(m)
            add(norm_rows(np.log(np.median(PL[m, bi], axis=0) + 1e-30)), 'lfp_%s_%s' % (bn, sname))
            add(norm_rows(np.log(np.median(PC[m, bi], axis=0) + 1e-30)), 'csd_%s_%s' % (bn, sname))
    # ratios that matter for layers
    add(norm_rows(np.log(np.median(PL[th, 1], axis=0) + 1e-30) - np.log(np.median(PL[th, 0], axis=0) + 1e-30)),
        'theta_delta_th')
    add(norm_rows(np.log(np.median(PL[nth, 6], axis=0) + 1e-30) - np.log(np.median(PL[nth, 2], axis=0) + 1e-30)),
        'ripple_beta_nth')
    # theta coherence and phase against the strongest-theta row (as recorded)
    thp = np.median(PL[th, 1], axis=0)
    ref = int(np.argmax(smooth1(thp)))
    Xt = S['Xth'][th]
    Ct = S['Cth'][th]
    cross = (Xt * np.conj(Xt[:, [ref]])).mean(axis=0)
    coh = np.abs(cross) / np.sqrt((np.abs(Xt) ** 2).mean(axis=0) * (np.abs(Xt[:, ref]) ** 2).mean() + 1e-30)
    ph = np.angle(cross)
    crossc = (Ct * np.conj(Xt[:, [ref]])).mean(axis=0)
    phc = np.angle(crossc)
    add(coh, 'theta_coh_ref')
    add(np.cos(ph), 'theta_cos_ref')
    add(np.sin(ph), 'theta_sin_ref')
    add(np.cos(phc), 'theta_csd_cos_ref')
    add(np.sin(phc), 'theta_csd_sin_ref')
    add(np.median(S['nb'], axis=0), 'nb_coh')
    # theta reversal: the nearest row above the strongest-theta row whose theta is in antiphase
    cth = np.cos(ph)
    above = np.arange(ref - 1, -1, -1)
    anti = above[(cth[above] < 0) & (coh[above] > 0.3)]
    rev_row = int(anti[0]) if len(anti) else None
    # ripples and sharp waves: search the 300 um above the reversal when there is one
    rows_rip = None
    if rev_row is not None:
        # (the ripple layer itself is then taken from evoked ripple power within 160 um of this row,
        # so it can sit below the reversal)
        rows_rip = np.arange(max(0, rev_row - int(300 / P.GRID_UM)), rev_row + 1)
    rip_row = ripple_row(PL, nth, rows_rip)
    rip_row, rev = ripple_events(Xg, bounds, fs, rip_row)
    half = int(0.15 * fs)
    rip_prof = np.full(G, np.nan)
    spw = np.full(G, np.nan)
    spwc = np.full(G, np.nan)
    if rip_row is not None and len(rev) >= 10:
        sn, rev = snippets(Xg, rev, half)
        if sn is not None:
            n2 = sn.shape[2]
            fq = np.fft.rfftfreq(n2, 1 / fs)
            Fs = np.fft.rfft(sn, axis=2)
            mr = (fq >= 120) & (fq <= 200)
            mid = slice(half - int(0.025 * fs), half + int(0.025 * fs))
            rip_t = np.fft.irfft(Fs * mr, n=n2, axis=2)[:, :, mid]
            rp = (rip_t ** 2).mean(axis=(0, 2))
            base = np.median(PL[nth, 6], axis=0) if nth.any() else np.median(PL[:, 6], axis=0)
            rip_prof = np.log(rp + 1e-30) - np.log(base / (S['n'] * fs / 2) + 1e-30)
            ms = (fq >= 2) & (fq <= 30)
            lowt = np.fft.irfft(Fs * ms, n=n2, axis=2)
            pk_spw = lowt[:, :, half - int(0.01 * fs):half + int(0.01 * fs)].mean(axis=(0, 2))
            spw = pk_spw / (np.abs(pk_spw).max() + 1e-30)
            c = csd_of(pk_spw)
            spwc = c / (np.abs(c).max() + 1e-30)
    add(norm_rows(rip_prof) if np.isfinite(rip_prof).any() else rip_prof, 'ripple_evoked')
    add(spw, 'spw_lfp')
    add(spwc, 'spw_csd')
    # dentate spikes: below the theta reversal when there is one (the dentate lies under CA1)
    rows_ds = np.arange(rev_row + 1, G) if rev_row is not None else None
    Y, hil, dev, dsn, dsa = ds_events(Xg, bounds, fs, rows_ds)
    dsl = np.full(G, np.nan)
    dsc = np.full(G, np.nan)
    typ = {'method': None}
    if hil is not None and len(dev) >= 20:
        pkv = np.stack([Y[:, e - 2:e + 3].mean(axis=1) for e in dev if 2 <= e < T - 3], 0)  # (E, G)
        mprof = pkv.mean(axis=0)
        dsl = mprof / (np.abs(mprof[hil]) + 1e-30)
        c = csd_of(mprof)
        dsc = c / (np.abs(c).max() + 1e-30)
        Cpk = np.stack([csd_of(v) for v in pkv], 0)
        typ = ds_types(Cpk, hil, depth)
    add(dsl, 'ds_lfp')
    add(dsc, 'ds_csd')
    add(np.log1p(dsn), 'ds_count_row')
    # MUA (where the source has units), as a rank within the probe
    if np.isfinite(mua_g).any() and np.nanmax(mua_g) > 0:
        from scipy.stats import rankdata
        add(rankdata(mua_g) / len(mua_g), 'mua_rank')
    else:
        add(np.full(G, np.nan), 'mua_rank')
    # landmarks
    lm = {}
    conf = {}
    if rip_row is not None and len(rev) >= 10:
        # the ripple layer is where evoked ripple power peaks near the detection row
        win = np.arange(max(0, rip_row - 8), min(G, rip_row + 9))
        r = int(win[np.argmax(np.nan_to_num(smooth1(np.nan_to_num(rip_prof, nan=-9))[win], nan=-9))]) \
            if np.isfinite(rip_prof).any() else int(rip_row)
        lm['rip'] = r
        conf['rip'] = float(np.nanmax(rip_prof[win]) - np.nanmedian(rip_prof)) if np.isfinite(rip_prof).any() else 0.0
        below = np.arange(r + 1, min(G, r + int(400 / P.GRID_UM)))
        if len(below) >= 2 and np.isfinite(spwc[below]).any():
            lm['spw_sink'] = int(below[np.nanargmin(spwc[below])])
            conf['spw_sink'] = float(-np.nanmin(spwc[below]))
    if rev_row is not None:
        lm['theta_rev'] = int(rev_row)
        conf['theta_rev'] = float(-cth[rev_row] * coh[rev_row])
    lm['theta_max'] = int(ref)
    conf['theta_max'] = float(np.log(thp.max() / np.median(thp)))
    if hil is not None and len(dev) >= 20:
        lm['hilus'] = int(hil)
        conf['hilus'] = float(len(dev) / (T / fs))  # DS rate (Hz)
        abv = np.arange(hil - 1, -1, -1)
        cross0 = abv[dsl[abv] < 0]
        if len(cross0):
            lm['ds_rev'] = int(cross0[0])
            conf['ds_rev'] = float(-dsl[cross0[0]])
        for k in ('ds1_up', 'ds2_up', 'ds1_lo', 'ds2_lo'):
            if k in typ:
                lm[k] = int(typ[k])
                conf[k] = float(typ.get('sep', 0.0))
    # gamma maxima, searched only where they belong (v2.2: a whole-shank search found them in
    # cortex or thalamus on long probes): slow gamma between the ripple layer and the theta
    # maximum (radiatum), mid gamma within 150 um of the theta maximum (lacunosum-moleculare)
    for bn, k in (('sgam', 3), ('mgam', 4)):
        v = np.median(PC[th, k], axis=0) if th.any() else np.median(PC[:, k], axis=0)
        sv = smooth1(np.log(v + 1e-30))
        if bn == 'sgam':
            lo_ = lm.get('rip', rev_row if rev_row is not None else max(0, ref - int(400 / P.GRID_UM)))
            rows_g = np.arange(lo_, ref + 1)
        else:
            rows_g = np.arange(max(0, ref - int(150 / P.GRID_UM)), min(G, ref + int(150 / P.GRID_UM) + 1))
        if len(rows_g) >= 2:
            lm[bn + '_max'] = int(rows_g[np.argmax(sv[rows_g])])
            conf[bn + '_max'] = float(sv[rows_g].max() - np.median(sv))
    low_fs = float(pk['meta'].get('source_fs') or fs) < 600
    if low_fs:  # a 250 Hz source (IBL aggregate) has no ripple band: nothing ripple-made is kept
        for k in ('rip', 'spw_sink'):
            lm.pop(k, None)
            conf.pop(k, None)
    for k in LANDMARKS:
        add((np.arange(G) - lm[k]) * P.GRID_UM if k in lm else np.full(G, np.nan), 'd_' + k)
    F = np.stack(feats, 1).astype(np.float32)
    if low_fs:
        for j, nm in enumerate(names):
            if 'ripple' in nm or 'fgam' in nm or nm.startswith('spw_'):
                F[:, j] = np.nan
        rip_row = None
    typ_s = {k: v for k, v in typ.items() if k != 'is_ds1'}
    # kept so a shorter window of rows (an H3's 64) can be re-read exactly: theta cross-spectra
    # between every pair of rows, and the per-event DS CSD profiles
    S_th = (Xt.conj().T @ Xt / max(1, len(Xt))).astype(np.complex64)
    S_ct = (Ct.conj().T @ Xt / max(1, len(Xt))).astype(np.complex64)
    extra = {'S_th': S_th, 'S_ct': S_ct, 'ds_n_row': dsn.astype(np.float32), 'ds_amp_row': dsa.astype(np.float32),
             'theta_pow_th': np.median(PL[th, 1], axis=0).astype(np.float32),
             'ripple_pow_nth': (np.median(PL[nth, 6], axis=0) if nth.any() else np.median(PL[:, 6], axis=0)).astype(
                 np.float32)}
    if hil is not None and len(dev) >= 20:
        extra['ds_csd_events'] = Cpk.astype(np.float16)
        extra['ds_is1'] = typ.get('is_ds1', np.zeros(len(Cpk), bool))
    info = {'version': VERSION, 'meta': pk['meta'], 'seconds': float(T / fs), 'n_theta_windows': int(th.sum()),
            'n_nontheta_windows': int(nth.sum()), 'n_sleepish_windows': int(sleepish.sum()),
            'n_ripples': int(len(rev)), 'n_ds': int(len(dev)), 'ripple_row': rip_row, 'hilus_row': hil,
            'theta_ref_row': ref, 'landmarks': lm, 'landmark_conf': conf, 'ds_types': typ_s,
            'bad_rows': int(np.sum(bad)), 'seconds_to_make': time.time() - t0}
    tmp = out_path + '.tmp.npz'
    np.savez_compressed(tmp, F=F, names=np.array(names), depth=depth, ccf=ccf_g, info=json.dumps(info),
                        truth=json.dumps(pk['truth']), **extra)
    os.replace(tmp, out_path)
    return 'ok G=%d %.0fs rip=%d ds=%d sep=%.2f (%s) %.0fs' % (G, T / fs, len(rev), len(dev), typ.get('sep', 0) or 0,
                                                             typ.get('method'), time.time() - t0)


def _run(args):
    pp, op = args
    try:
        return compute(pp, op)
    except Exception as e:  # noqa: BLE001
        return 'FAIL %s: %s | %s' % (type(e).__name__, e, traceback.format_exc(limit=4).replace('\n', ' | ')[-700:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dataset', default='')
    ap.add_argument('--workers', type=int, default=3)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--redo', action='store_true')
    ap.add_argument('--rid', default='')
    a = ap.parse_args()
    jobs = []
    for pp in sorted(glob.glob(os.path.join(P.PACKS, '*', '*.npz'))):
        ds = os.path.basename(os.path.dirname(pp))
        if a.dataset and ds not in a.dataset.split(','):
            continue
        rid = os.path.basename(pp)[:-4]
        if a.rid and rid != a.rid:
            continue
        od = os.path.join(P.FEATS, ds)
        os.makedirs(od, exist_ok=True)
        op = os.path.join(od, rid + '.npz')
        if os.path.exists(op) and not a.redo:
            continue
        jobs.append((pp, op))
    if a.limit:
        jobs = jobs[:a.limit]
    log('packs to featurize', len(jobs))
    with ProcessPoolExecutor(a.workers) as ex:
        futs = {ex.submit(_run, j): j for j in jobs}
        for k, f in enumerate(as_completed(futs)):
            log('%d/%d' % (k + 1, len(jobs)), os.path.basename(futs[f][0]), f.result())


if __name__ == '__main__':
    main()
