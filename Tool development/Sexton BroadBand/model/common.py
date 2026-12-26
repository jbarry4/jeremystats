# -*- coding: utf-8 -*-
"""Shared pieces of the Sexton BroadBand probe-placement model.

Layers
  The Seahorse laminae (tools/seahorse/volume.py: Allen CCFv3 2017 with the
  CA strata and dentate molecular-layer thirds derived, 10 um, right
  hemisphere, file hip10_labels.npy) inside the hippocampus, and the coarse
  Allen region outside it. Left-hemisphere points are mirrored about the
  midline (LR 5,700 um). The model's classes (CLASSES) group the laminae to
  what a 20 um linear probe can tell apart.

Signals
  Every recording enters the same way: rows of a single column 20 um apart,
  row 0 the most dorsal, 250 Hz, microvolts. Features are computed for a
  window of 64 rows (an H3's length) after a common-average reference inside
  that window, so a long Neuropixels shank and a 64-contact H3 are read
  alike. Almost every feature is second-order (band power, correlation,
  coherence, the theta wave's spatial profile, current source density), so
  it is computed once per shank as covariance matrices and every window is
  read from them exactly: re-referencing to the window mean is a linear
  projection, P C P.
"""
import json
import os
import sys

import numpy as np
from scipy import signal as sig

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.join(os.path.dirname(HERE), 'code')
sys.path.insert(0, CODE)
import atlas as atlasmod  # noqa: E402

ROOT = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data'
RAW = os.path.join(ROOT, 'raw')
OUT = os.path.join(ROOT, 'model')
FEAT = os.path.join(OUT, 'features')
SEAHORSE_RAW = atlasmod.RAW

FS = 250.0
WIN = 64          # rows per window (an H3)
PITCH = 20.0      # um between rows
STRIDE = 8        # rows between training windows

CLASSES = ['ctx', 'wm', 'alv', 'ca1so', 'ca1sp', 'ca1sr', 'ca1slm', 'ml_up', 'gcl', 'hil', 'ml_lo',
           'ca3', 'ca2', 'sub', 'th', 'other']
CLASS_NAME = {'ctx': 'neocortex', 'wm': 'white matter', 'alv': 'alveus', 'ca1so': 'CA1 oriens',
              'ca1sp': 'CA1 pyramidale', 'ca1sr': 'CA1 radiatum', 'ca1slm': 'CA1 lacunosum-moleculare',
              'ml_up': 'DG molecular, upper blade', 'gcl': 'DG granule layer', 'hil': 'DG hilus',
              'ml_lo': 'DG molecular, lower blade', 'ca3': 'CA3', 'ca2': 'CA2', 'sub': 'subiculum',
              'th': 'thalamus', 'other': 'other / outside'}
HIPPO = ['alv', 'ca1so', 'ca1sp', 'ca1sr', 'ca1slm', 'ml_up', 'gcl', 'hil', 'ml_lo', 'ca3', 'ca2', 'sub']
CI = {c: i for i, c in enumerate(CLASSES)}

# Seahorse lamina code -> model class
LAMINA_TO = {1: 'ml_up', 2: 'ml_up', 3: 'ml_up', 4: 'gcl', 5: 'hil', 6: 'gcl', 7: 'ml_lo', 8: 'ml_lo', 9: 'ml_lo',
             10: 'ca1so', 11: 'ca1sp', 12: 'ca1sr', 13: 'ca1slm', 14: 'ca2', 15: 'ca2', 16: 'ca2', 17: 'ca2',
             18: 'ca3', 19: 'ca3', 20: 'ca3', 21: 'ca3', 22: 'ca3', 23: 'sub', 24: 'sub', 25: 'other',
             26: 'other', 27: 'alv', 28: 'wm'}

BANDS = [('delta', 1, 4), ('theta', 5, 10), ('beta', 12, 30), ('sgam', 30, 50), ('mgam', 55, 95),
         ('hgam', 95, 120)]


# ------------------------------------------------------------------ atlas
class LabelAtlas:
    def __init__(self):
        self.A = atlasmod.Atlas()
        meta = json.load(open(os.path.join(SEAHORSE_RAW, 'hip10_meta.json')))
        self.h_origin = np.array(meta['origin_um'], float)
        self.H = np.load(os.path.join(SEAHORSE_RAW, 'hip10_labels.npy'), mmap_mode='r')
        lut = np.full(256, -1, int)
        for code, c in LAMINA_TO.items():
            lut[code] = CI[c]
        self.h_lut = lut
        # coarse class per Allen structure id
        A = self.A
        ids = np.unique(A.ann)
        self.ann_ids = ids
        coarse = np.full(len(ids), CI['other'], int)

        def under(acr):
            sid = A.by_acr.get(acr)
            return sid
        tags = [('ctx', ['Isocortex', 'OLF', 'CTXsp']), ('wm', ['fiber tracts']), ('th', ['TH'])]
        for i, s in enumerate(ids):
            path = A.s.get(int(s), {'path': []})['path']
            for cls, acrs in tags:
                if any(under(a) in path for a in acrs if under(a)):
                    coarse[i] = CI[cls]
            ci = A.cls_of.get(int(s), -1)
            if ci >= 0:  # inside the hippocampal formation but outside the 10 um laminae
                nm = A.cls_names[ci]
                coarse[i] = CI['ca3'] if nm == 'CA3' else CI['ca2'] if nm == 'CA2' else \
                    CI['sub'] if nm == 'SUB/ProS' else CI['other']
        self.coarse = coarse

    def classes_at(self, ap, dv, lr):
        shp = np.shape(ap)
        if len(shp) != 1:
            return self.classes_at(np.ravel(ap), np.ravel(dv), np.ravel(lr)).reshape(shp)
        ap, dv, lr = (np.asarray(v, float) for v in (ap, dv, lr))
        lr_r = np.where(lr < atlasmod.MIDLINE_LR, 2 * atlasmod.MIDLINE_LR - lr, lr)
        out = np.full(ap.shape, CI['other'], int)
        ok = np.isfinite(ap) & np.isfinite(dv) & np.isfinite(lr)
        # coarse first
        sid = self.A.ids_at(np.where(ok, ap, 0), np.where(ok, dv, 0), np.where(ok, lr, 0))
        j = np.searchsorted(self.ann_ids, sid)
        j = np.clip(j, 0, len(self.ann_ids) - 1)
        c = np.where(self.ann_ids[j] == sid, self.coarse[j], CI['other'])
        c[sid == 0] = CI['other']
        out[ok] = c[ok]
        # 10 um laminae where they exist
        idx = np.round((np.stack([ap, dv, lr_r], -1) - self.h_origin) / 10.0).astype(int)
        inb = ok & np.all((idx >= 0) & (idx < np.array(self.H.shape)), axis=-1)
        if inb.any():
            ii = idx[inb]
            code = np.asarray(self.H[ii[:, 0], ii[:, 1], ii[:, 2]])
            lam = self.h_lut[code]
            sel = np.flatnonzero(inb)
            have = lam >= 0
            out[sel[have]] = lam[have]
        return out


# ------------------------------------------------------------------ signals
def prep(X, fs_in, bad=None):
    """(T, R) -> (T', R) at 250 Hz: polyphase anti-alias + decimate, shank
    common-average reference, bad rows filled from neighbours. Mains, its
    harmonics and the slow drift are removed later, in the spectrum."""
    X = np.asarray(X, np.float32)
    if fs_in != FS:
        q = int(round(fs_in / FS))
        X = sig.resample_poly(X, 1, q, axis=0).astype(np.float32)
    X = X - X.mean(axis=1, keepdims=True)  # shank CAR (window CAR comes later, exactly)
    if bad is not None and np.any(bad) and np.sum(~bad) >= 2:
        # straight-line interpolation across rows, sample by sample
        good = np.flatnonzero(~bad)
        Xg = X[:, good]
        badi = np.flatnonzero(bad)
        lo = np.searchsorted(good, badi) - 1
        hi = lo + 1
        lo = np.clip(lo, 0, len(good) - 1)
        hi = np.clip(hi, 0, len(good) - 1)
        for k, r in enumerate(badi):
            a, b_ = good[lo[k]], good[hi[k]]
            w = 0.5 if a == b_ else (r - a) / (b_ - a)
            X[:, r] = (1 - w) * Xg[:, lo[k]] + w * Xg[:, hi[k]]
    return X.astype(np.float32)


def bad_rows_auto(X):
    """Rows that are flat or wildly louder than their neighbours."""
    s = np.std(X, axis=0)
    med = np.median(s[s > 0]) if np.any(s > 0) else 1.0
    return (s < 0.05 * med) | (s > 8 * med)


def band(X, lo, hi):
    sos = sig.butter(3, [lo, min(hi, FS / 2 - 1)], 'bandpass', fs=FS, output='sos')
    return sig.sosfiltfilt(sos, X, axis=0).astype(np.float32)


def _keep(f):
    """1 Hz high-pass and +/-1 Hz notches at 50, 60, 100 and 120 Hz."""
    k = f >= 1.0
    for f0 in (50.0, 60.0, 100.0, 120.0):
        k &= np.abs(f - f0) > 1.0
    return k


def shank_stats(X):
    """Everything a window needs, computed once for the whole shank, in the
    frequency domain: band covariances by Parseval (no filtering), analytic
    (complex) covariances for theta and slow gamma, and the 2-30 Hz signal
    for sharp events (zero-phase, by masking the spectrum)."""
    T, R = X.shape
    Xf = np.fft.rfft(X.astype(np.float32), axis=0).astype(np.complex64)
    f = np.fft.rfftfreq(T, 1.0 / FS)
    keep = _keep(f)
    st = {'R': R}

    def cov(m):
        Y = Xf[m]
        return 2.0 * np.real(Y.conj().T @ Y).astype(np.float64) / T ** 2

    st['C_bb'] = cov(keep & (f <= 120))
    for name, lo, hi in BANDS:
        m = keep & (f >= lo) & (f <= hi)
        if name in ('theta', 'sgam'):
            Y = Xf[m]
            st['S_' + name] = 4.0 * (Y.conj().T @ Y).astype(np.complex128) / T ** 2
            st['C_' + name] = np.real(st['S_' + name]) / 2.0
        else:
            st['C_' + name] = cov(m)
    # sharp events (dentate spikes, sharp waves): 2-30 Hz, cosine edges
    w = np.clip((f - 1.0) / 1.0, 0, 1) * np.clip((32.0 - f) / 2.0, 0, 1)
    w = 0.5 - 0.5 * np.cos(np.pi * w)
    # kept at FS/3 (the band ends at 32 Hz, below the new 41.7 Hz Nyquist)
    st['E'] = np.fft.irfft(Xf * w[:, None], n=T, axis=0)[::3].astype(np.float32)
    return st


def _center(C):
    n = C.shape[0]
    P = np.eye(n) - np.ones((n, n)) / n
    return P @ C @ P


def _d2(n, step=2):
    """Second spatial difference over +/-step rows (edges dropped)."""
    D = np.zeros((n, n))
    for i in range(step, n - step):
        D[i, i - step] += 1
        D[i, i] -= 2
        D[i, i + step] += 1
    return D


def _rel_log(p):
    lp = np.log10(np.maximum(p, 1e-30))
    return lp - np.nanmedian(lp)


def _rank(v):
    v = np.asarray(v, float)
    out = np.full(v.shape, np.nan)
    ok = np.isfinite(v)
    if ok.sum() > 1:
        r = np.argsort(np.argsort(v[ok]))
        out[ok] = r / (ok.sum() - 1)
    return out


def _corr(C, i, j):
    n = C.shape[0]
    if j < 0 or j >= n:
        return np.nan
    return C[i, j] / np.sqrt(max(C[i, i] * C[j, j], 1e-30))


FEATURES = ([('p_' + b[0]) for b in BANDS] + [('c_' + b[0]) for b in BANDS] +
            ['td_ratio', 'cbb_m1', 'cbb_p1', 'cbb_m5', 'cbb_p5', 'thcoh_m5', 'thcoh_p5',
             'th_amp', 'th_cos', 'th_sin', 'th_csd_re', 'th_csd_im', 'sg_amp', 'sgcoh_m2', 'sgcoh_p2',
             'ev_kurt', 'ev_prof', 'ev_csd', 'mua', 'pos'])


def window_features(st, r0, mua=None, n=WIN, event_cache=None):
    """(n, F) features for rows r0..r0+n-1 of a shank."""
    sl = slice(r0, r0 + n)
    F = np.full((n, len(FEATURES)), np.nan, np.float32)
    col = {f: i for i, f in enumerate(FEATURES)}
    D = _d2(n)
    edge = np.zeros(n, bool)
    edge[:2] = edge[-2:] = True
    Cs = {}
    for name, _lo, _hi in BANDS:
        C = _center(st['C_' + name][sl, sl])
        Cs[name] = C
        F[:, col['p_' + name]] = _rel_log(np.diag(C))
        Cd = D @ C @ D.T
        pc = np.diag(Cd).copy()
        pc[edge] = np.nan
        F[:, col['c_' + name]] = _rel_log(pc)
    F[:, col['td_ratio']] = np.log10(np.maximum(np.diag(Cs['theta']), 1e-30)) - \
        np.log10(np.maximum(np.diag(Cs['delta']), 1e-30))
    Cb = _center(st['C_bb'][sl, sl])
    for i in range(n):
        F[i, col['cbb_m1']] = _corr(Cb, i, i - 1)
        F[i, col['cbb_p1']] = _corr(Cb, i, i + 1)
        F[i, col['cbb_m5']] = _corr(Cb, i, i - 5)
        F[i, col['cbb_p5']] = _corr(Cb, i, i + 5)
    # theta: coherence and the leading spatial mode
    for name, pre, offs in (('theta', 'th', 5), ('sgam', 'sg', 2)):
        S = _center(st['S_' + name][sl, sl])
        d = np.real(np.diag(S))
        for i in range(n):
            for sgn, key in ((-1, 'coh_m'), (1, 'coh_p')):
                j = i + sgn * offs
                if 0 <= j < n:
                    F[i, col['%s%s%d' % (pre, key, offs)]] = np.abs(S[i, j]) / np.sqrt(max(d[i] * d[j], 1e-30))
        w, V = np.linalg.eigh(S)
        v = V[:, -1] * np.sqrt(max(w[-1], 0.0))
        k = int(np.argmax(np.abs(v)))
        v = v * np.exp(-1j * np.angle(v[k]))
        amp = np.abs(v) / max(np.abs(v).max(), 1e-30)
        F[:, col[pre + '_amp']] = amp
        if pre == 'th':
            F[:, col['th_cos']] = np.cos(np.angle(v))
            F[:, col['th_sin']] = np.sin(np.angle(v))
            cv = D @ v
            cv[edge] = np.nan
            m = np.nanmax(np.abs(cv)) or 1.0
            F[:, col['th_csd_re']] = np.real(cv) / m
            F[:, col['th_csd_im']] = np.imag(cv) / m
    # sharp events: CSD kurtosis per row, and the profile triggered on the
    # row whose 2-30 Hz signal is the most heavy-tailed
    E = st['E'][:, sl]
    Ec = E - E.mean(axis=1, keepdims=True)
    from scipy.stats import kurtosis
    cs = Ec[:, :-4] - 2 * Ec[:, 2:-2] + Ec[:, 4:]
    kc = np.full(n, np.nan)
    kc[2:-2] = kurtosis(cs, axis=0)
    F[:, col['ev_kurt']] = _rank(kc)
    kr = kurtosis(Ec, axis=0)
    trig = int(np.nanargmax(kr))
    y = Ec[:, trig]
    sgn = 1.0 if np.mean(y ** 3) >= 0 else -1.0
    z = sgn * y
    thr = 5.0 * np.median(np.abs(z)) / 0.6745
    pk, _ = sig.find_peaks(z, height=thr, distance=int(0.1 * FS / 3))
    if len(pk) >= 10:
        prof = Ec[pk, :].mean(axis=0) * sgn
        F[:, col['ev_prof']] = prof / max(np.abs(prof).max(), 1e-30)
        pc = D @ prof
        pc[edge] = np.nan
        F[:, col['ev_csd']] = pc / max(np.nanmax(np.abs(pc)), 1e-30)
    if mua is not None:
        F[:, col['mua']] = _rank(np.asarray(mua, float)[sl])
    F[:, col['pos']] = np.arange(n) / (n - 1)
    return F


CTX_OFFS = [-12, -6, -3, 3, 6, 12]

LANDMARKS = ['d_thmax', 'd_threv', 'd_threv2', 'd_evmax', 'd_evmin', 'd_hgmax', 'd_sgmax', 'd_ptmax', 'd_cthmax',
             'd_muamax']


def _cross(v, up=True, start=0, stop=None):
    """First row (from `start`) where v changes sign (- to + if up)."""
    stop = len(v) if stop is None else stop
    for k in range(max(start, 1), stop):
        a, b = v[k - 1], v[k]
        if np.isfinite(a) and np.isfinite(b) and ((a < 0 <= b) if up else (a >= 0 > b)):
            return k
    return None


def landmarks(F):
    """Each row's distance (rows, + = below) to the window's physiological
    landmarks: the theta amplitude peak, where theta's phase flips (and flips
    back), the sharp-event profile's peak and trough, the peaks of high and
    slow gamma, of theta power, of theta current density and of unit density.
    Layers sit at stereotyped distances from these, wherever the window is."""
    n = F.shape[0]
    col = {f: i for i, f in enumerate(FEATURES)}
    idx = np.arange(n, dtype=float)

    def am(name, fn=np.nanargmax):
        v = F[:, col[name]]
        return float(fn(v)) if np.isfinite(v).any() else np.nan
    thmax = am('th_amp')
    thc = F[:, col['th_cos']].astype(float)
    thc_s = np.convolve(np.nan_to_num(thc), np.ones(3) / 3, mode='same')
    rev = _cross(thc_s, up=True)
    rev2 = _cross(thc_s, up=False, start=(rev or 0) + 1) if rev is not None else None
    L = [thmax, np.nan if rev is None else float(rev), np.nan if rev2 is None else float(rev2),
         am('ev_prof'), am('ev_prof', np.nanargmin), am('p_hgam'), am('sg_amp'), am('p_theta'), am('c_theta'),
         am('mua')]
    return np.stack([idx - l for l in L], axis=1).astype(np.float32)


def model_X(F, nan=-9.0):
    """What the classifier reads for one window: each row's markers, its
    neighbours' markers, and its distance to the window's landmarks."""
    X = np.concatenate([with_context(F), landmarks(F)], axis=1)
    return np.where(np.isnan(X), nan, X)


def with_context(F):
    """Append each row's neighbours' features (offsets in rows) -> (n, F*7)."""
    n, f = F.shape
    out = [F]
    for o in CTX_OFFS:
        G = np.full_like(F, np.nan)
        if o < 0:
            G[-o:] = F[:o]
        else:
            G[:-o] = F[o:]
        out.append(G)
    return np.concatenate(out, axis=1)


def context_names():
    names = list(FEATURES)
    for o in CTX_OFFS:
        names += ['%s@%+d' % (f, o) for f in FEATURES]
    return names


# ------------------------------------------------------------------ anatomy order
def viterbi(logp, logT, log_prior=None):
    """Most likely class sequence down a shank: emissions logp (n, K),
    transitions logT (K, K) row->next row."""
    n, K = logp.shape
    d = logp[0] + (log_prior if log_prior is not None else 0)
    back = np.zeros((n, K), int)
    for i in range(1, n):
        s = d[:, None] + logT
        back[i] = np.argmax(s, axis=0)
        d = s[back[i], np.arange(K)] + logp[i]
    path = np.zeros(n, int)
    path[-1] = int(np.argmax(d))
    for i in range(n - 1, 0, -1):
        path[i - 1] = back[i, path[i]]
    return path
