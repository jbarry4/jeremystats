# -*- coding: utf-8 -*-
"""Vendored unchanged from Sexton Global v2 sg/feats.py (Leadline Brain); cfg is the package's own copy of the
fixed numbers.

Per-bin features of one probe shank, from streamed LF and AP windows (Sexton Global v1).

Every shank is put on one grid of 40 um bins along the shank (rows of contacts inside a bin are averaged for the
LF band; AP features are computed per row and averaged). Features are chosen so that a bin's value depends on
the bin and its neighbours only, never on how much of the shank was recorded (v5's flaw: features normalised
over the window collapse on short probes):

LF (if the source has an LF band; native rate, mains bins excluded):
  three signals per bin: raw (as recorded), local (minus the mean of bins 80-200 um away on both sides),
  csd (second difference across +-80 um);
  for each: log10 power in 11 bands (1-3, 3-6, 6-10, 10-15, 15-25, 25-40, 40-58, 62-95, 105-175, 185-295,
  305-495 Hz; bands above 0.8 x Nyquist are missing) and the 1-295 Hz total            -> 36
  aperiodic slope (30-95 Hz, raw and local), theta peak ratio (raw)                   -> 3
  zero-lag correlation with the bins 40, 80 and 160 um above and below, in 1-12, 25-95 and 150-295 Hz -> 18
  theta-band (4-10 Hz) correlation with the bins 400 um above and below (phase reversal)          -> 2
AP (if the source has a spike band; 300-6,000 Hz, local median reference +-160 um):
  log10 noise (robust SD, uV), log10(1 + threshold-crossing rate at -5 SD), log10 90th-percentile event
  amplitude (uV), log10 power ratio 300-1,000 / 1,000-5,000 Hz                         -> 4
Missing values are NaN (never zeros that look like data, constitution 7.4).
"""
import time

import numpy as np
from scipy import signal

from . import cfg

MAINS = sorted({50.0 * k for k in range(1, 11)} | {60.0 * k for k in range(1, 9)})
BANDS = [(1, 3), (3, 6), (6, 10), (10, 15), (15, 25), (25, 40), (40, 58), (62, 95), (105, 175), (185, 295),
         (305, 495)]
CORR_BANDS = [(1, 12), (25, 95), (150, 295)]
CORR_K = [1, 2, 4]
SIGS = ['raw', 'loc', 'csd']


def feature_names():
    n = []
    for s in SIGS:
        n += ['lf_%s_b%d_%d' % (s, a, b) for a, b in BANDS] + ['lf_%s_total' % s]
    n += ['lf_raw_slope', 'lf_loc_slope', 'lf_theta_peak']
    for a, b in CORR_BANDS:
        for k in CORR_K:
            n += ['lf_corr_%d_%d_up%d' % (a, b, k), 'lf_corr_%d_%d_dn%d' % (a, b, k)]
    n += ['lf_theta_rev_up', 'lf_theta_rev_dn']
    n += ['ap_noise', 'ap_rate', 'ap_amp90', 'ap_lohi']
    return n


FNAMES = feature_names()
N_LF = len(FNAMES) - 4


def _mask(f, lo, hi):
    m = (f >= lo) & (f < hi)
    for h in MAINS:
        m &= np.abs(f - h) > 2.5
    return m


def bins_of(rows):
    """Bin index per row and the bin table (dorsal first): centres (um), member rows, labels."""
    y = np.array([r['axial_um'] for r in rows], float)
    b = np.floor(y / cfg.BIN_UM + 1e-6).astype(int)
    ub = np.unique(b)[::-1]
    members = [np.flatnonzero(b == k) for k in ub]
    centre = (ub + 0.5) * cfg.BIN_UM
    atlas = []
    ccf = []
    nch = []
    for m in members:
        a = np.array([rows[i].get('atlas_id', -1) for i in m], int)
        w = np.array([rows[i].get('n_ch', len(rows[i].get('cols', [0]))) for i in m], float)
        good = a >= 0
        if good.any():
            vals = np.unique(a[good])
            atlas.append(int(vals[np.argmax([w[good][a[good] == v].sum() for v in vals])]))
        else:
            atlas.append(-1)
        c = np.array([rows[i].get('ccf', [np.nan] * 3) for i in m], float).reshape(-1, 3)
        ccf.append(np.nanmean(c, axis=0) if np.isfinite(c).any() else np.full(3, np.nan))
        nch.append(int(w.sum()))
    return ub, members, centre, np.array(atlas, np.int64), np.array(ccf, float), np.array(nch, int)


def _neighbour_mats(centre):
    """Local-reference matrix L (x - mean of bins 80-200 um away), CSD rows (+-80 um), and pair indices."""
    n = len(centre)
    d = np.abs(centre[:, None] - centre[None, :])
    ring = (d >= 79.0) & (d <= 201.0)
    L = np.eye(n)
    nring = ring.sum(1)
    for i in range(n):
        if nring[i]:
            L[i, ring[i]] -= 1.0 / nring[i]
    loc_ok = nring >= 4
    C = np.full((n, n), 0.0)
    csd_ok = np.zeros(n, bool)
    for i in range(n):
        up = np.flatnonzero(np.abs(centre - (centre[i] + 80.0)) < 1.0)
        dn = np.flatnonzero(np.abs(centre - (centre[i] - 80.0)) < 1.0)
        if len(up) and len(dn):
            C[i, up[0]] += 1.0
            C[i, dn[0]] += 1.0
            C[i, i] -= 2.0
            csd_ok[i] = True
    pairs = {}
    for k in CORR_K + [10]:
        for sgn, nm in ((1, 'up'), (-1, 'dn')):
            j = np.full(n, -1)
            for i in range(n):
                t = np.flatnonzero(np.abs(centre - (centre[i] + sgn * k * cfg.BIN_UM)) < 1.0)
                if len(t):
                    j[i] = t[0]
            pairs[(k, nm)] = j
    return L, loc_ok, C, csd_ok, pairs


def _zband(X, fs, lo, hi):
    hi = min(hi, 0.45 * fs)
    if hi <= lo * 1.2:
        return None
    sos = signal.butter(3, [lo, hi], btype='band', fs=fs, output='sos')
    Y = signal.sosfiltfilt(sos, X, axis=1)
    Y -= Y.mean(1, keepdims=True)
    sd = Y.std(1, keepdims=True)
    return Y / np.maximum(sd, 1e-20)


def window_starts(n_samples, fs, usable, edge_s, k, win_s):
    a = max(int(usable[0] * n_samples), int(edge_s * fs))
    b = min(int(usable[1] * n_samples), n_samples - int(edge_s * fs))
    w = int(win_s * fs)
    if b - a < w:
        a, b = 0, n_samples
    if b - a < w:
        return []
    return [int(v) for v in np.linspace(a, b - w, k).round()]


def lf_features(reader, unit, centre, members, log):
    fs = float(reader.fs)
    n = len(centre)
    out = np.full((n, N_LF), np.nan, np.float32)
    starts = window_starts(int(reader.n_samples), fs, unit.get('usable', [0, 1]), unit.get('edge_s', 0.0),
                           cfg.LF_K, cfg.LF_WIN_S)
    if not starts:
        return out, []
    L, loc_ok, C, csd_ok, pairs = _neighbour_mats(centre)
    nper = int(round(fs))
    Psum = None
    corr_sum = {}
    rev_sum = {}
    nw = 0
    for s0 in starts:
        R = reader.read(s0, s0 + int(cfg.LF_WIN_S * fs))
        R = np.asarray(R, np.float64)
        if R.shape[1] < nper * 4:
            continue
        Xb = np.stack([R[m].mean(0) for m in members], 0)
        Xb -= Xb.mean(1, keepdims=True)
        sigs = [Xb, L @ Xb, C @ Xb]
        P = []
        for S in sigs:
            f, p = signal.welch(S, fs=fs, nperseg=nper, noverlap=nper // 2, axis=1, detrend='constant')
            P.append(p)
        P = np.stack(P, 0)
        Psum = P if Psum is None else Psum + P
        for (a, b) in CORR_BANDS:
            Z = _zband(Xb, fs, a, b)
            if Z is None:
                continue
            for k in CORR_K:
                for nm in ('up', 'dn'):
                    j = pairs[(k, nm)]
                    v = np.full(n, np.nan)
                    ok = j >= 0
                    v[ok] = (Z[ok] * Z[j[ok]]).mean(1)
                    corr_sum.setdefault((a, b, k, nm), []).append(v)
        Z = _zband(Xb, fs, 4, 10)
        for nm in ('up', 'dn'):
            j = pairs[(10, nm)]
            v = np.full(n, np.nan)
            ok = j >= 0
            v[ok] = (Z[ok] * Z[j[ok]]).mean(1)
            rev_sum.setdefault(nm, []).append(v)
        nw += 1
    if not nw:
        return out, []
    P = Psum / nw
    nyq = fs / 2.0
    col = 0
    for si in range(3):
        ok_rows = np.ones(n, bool) if si == 0 else (loc_ok if si == 1 else csd_ok)
        for (a, b) in BANDS:
            if b > 0.8 * nyq:
                col += 1
                continue
            m = _mask(f, a, b)
            v = np.log10(np.maximum(P[si][:, m].mean(1), 1e-30))
            v[~ok_rows] = np.nan
            out[:, col] = v
            col += 1
        m = _mask(f, 1, min(295, 0.8 * nyq))
        v = np.log10(np.maximum(P[si][:, m].mean(1), 1e-30))
        v[~ok_rows] = np.nan
        out[:, col] = v
        col += 1
    ms = _mask(f, 30, min(95, 0.8 * nyq))
    lf = np.log10(f[ms])
    for si in (0, 1):
        lp = np.log10(np.maximum(P[si][:, ms], 1e-30))
        A = np.vstack([lf, np.ones_like(lf)]).T
        coef, *_ = np.linalg.lstsq(A, lp.T, rcond=None)
        v = coef[0]
        if si == 1:
            v = np.where(loc_ok, v, np.nan)
        out[:, col] = v
        col += 1
    th = P[0][:, (f >= 5) & (f <= 10)].max(1)
    base = P[0][:, ((f >= 2) & (f <= 4)) | ((f >= 12) & (f <= 16))].mean(1)
    out[:, col] = np.log10(np.maximum(th, 1e-30) / np.maximum(base, 1e-30))
    col += 1
    for (a, b) in CORR_BANDS:
        for k in CORR_K:
            for nm in ('up', 'dn'):
                v = corr_sum.get((a, b, k, nm))
                out[:, col] = np.nanmean(np.stack(v, 0), 0) if v else np.nan
                col += 1
    for nm in ('up', 'dn'):
        v = rev_sum.get(nm)
        out[:, col] = np.nanmean(np.stack(v, 0), 0) if v else np.nan
        col += 1
    assert col == N_LF, (col, N_LF)
    return out, [s / fs for s in starts]


def ap_features(reader, rows, members, t_starts, log):
    """Per-row AP features averaged into bins. Rows: the reader's rows (dorsal first)."""
    n = len(members)
    out = np.full((n, 4), np.nan, np.float32)
    if not getattr(reader, 'has_fast', False) or not t_starts:
        return out
    fs = float(reader.fast_fs)
    y = np.array([r['axial_um'] for r in rows], float)
    nr = len(rows)
    near = [np.flatnonzero((np.abs(y - y[i]) <= 160.0) & (np.arange(nr) != i)) for i in range(nr)]
    sos = signal.butter(3, [300.0, min(6000.0, 0.45 * fs)], btype='band', fs=fs, output='sos')
    noise = []
    cnt = np.zeros(nr)
    amps = [[] for _ in range(nr)]
    lohi = []
    dur = 0.0
    ts = t_starts[:cfg.AP_K]
    for t0 in ts:
        try:
            A = np.asarray(reader.read_fast(t0, t0 + cfg.AP_WIN_S), np.float64)
        except Exception as e:  # noqa: BLE001
            log('AP window failed', t0, type(e).__name__, e)
            continue
        if A.shape[1] < int(0.5 * fs):
            continue
        A = signal.sosfiltfilt(sos, A, axis=1)
        ref = np.stack([np.median(A[nb], 0) if len(nb) else np.zeros(A.shape[1]) for nb in near], 0)
        A = A - ref
        sd = np.median(np.abs(A), 1) / 0.6745
        noise.append(sd)
        thr = -5.0 * sd[:, None]
        below = A < thr
        # local minima below threshold, 1 ms dead time
        dead = int(0.001 * fs)
        for i in range(nr):
            idx = np.flatnonzero(below[i])
            if not len(idx):
                continue
            keep = [idx[0]]
            for v in idx[1:]:
                if v - keep[-1] > dead:
                    keep.append(v)
            pk = []
            for v in keep:
                a, b = max(0, v - dead // 2), min(A.shape[1], v + dead)
                pk.append(-A[i, a:b].min())
            cnt[i] += len(pk)
            amps[i].extend(pk)
        f, p = signal.welch(A, fs=fs, nperseg=1024, axis=1)
        lo = p[:, (f >= 300) & (f < 1000)].mean(1)
        hi = p[:, (f >= 1000) & (f < 5000)].mean(1)
        lohi.append(np.log10(np.maximum(lo, 1e-30) / np.maximum(hi, 1e-30)))
        dur += A.shape[1] / fs
    if not noise or dur <= 0:
        return out
    rn = np.log10(np.maximum(np.mean(noise, 0) * 1e6, 1e-3))
    rr = np.log10(1.0 + cnt / dur)
    ra = np.array([np.log10(np.percentile(a, 90) * 1e6) if len(a) >= 5 else np.nan for a in amps])
    rl = np.mean(lohi, 0)
    for k, m in enumerate(members):
        out[k] = [np.nanmean(rn[m]), np.nanmean(rr[m]), np.nanmean(ra[m]) if np.isfinite(ra[m]).any() else np.nan,
                  np.nanmean(rl[m])]
    return out


def extract(unit, reader, log=print):
    t = time.time()
    rows = reader.rows
    ub, members, centre, atlas, ccf, nch = bins_of(rows)
    F = np.full((len(centre), len(FNAMES)), np.nan, np.float32)
    t_starts = []
    has_lf = getattr(reader, 'fs', 0) and getattr(reader, 'n_samples', 0)
    if has_lf:
        F[:, :N_LF], t_starts = lf_features(reader, unit, centre, members, log)
    if getattr(reader, 'has_fast', False):
        if not t_starts:  # spike band only: windows spread over the fast stream
            n = int(getattr(reader, 'fast_n', 0) or 0)
            if n:
                t_starts = [s / reader.fast_fs for s in window_starts(
                    n, reader.fast_fs, unit.get('usable', [0, 1]), unit.get('edge_s', 0.0), cfg.AP_K, cfg.AP_WIN_S)]
        F[:, N_LF:] = ap_features(reader, rows, members, t_starts, log)
    meta = {'unit': unit['unit'], 'source': unit['source'], 'subject': unit.get('subject'),
            'session': unit.get('session'), 'lab': unit.get('lab'), 'family': unit.get('family'),
            'probe_model': unit.get('probe_model'), 'tier': unit.get('tier'), 'error_um': unit.get('error_um'),
            'precision': unit.get('precision'), 'fs': float(getattr(reader, 'fs', 0) or 0),
            'fast_fs': float(getattr(reader, 'fast_fs', 0) or 0) if getattr(reader, 'has_fast', False) else 0.0,
            'lf_windows_s': t_starts, 'bytes_read': int(getattr(reader, 'bytes_read', 0) or 0),
            'seconds': round(time.time() - t, 1), 'info': getattr(reader, 'info', {})}
    return {'y': centre.astype(np.float32), 'atlas': atlas, 'ccf': ccf.astype(np.float32), 'nch': nch,
            'F': F, 'fnames': np.array(FNAMES), 'meta': meta}
