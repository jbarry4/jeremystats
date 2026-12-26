# -*- coding: utf-8 -*-
"""Signal preparation shared by every source (SEXTON_V3_PLAN.md 2.2).

All arrays are rows x samples, float32 volts.
  to_fs        anti-aliased rational resampling to 1,250 Hz (or any rate)
  notch_mains  50 and 60 Hz with two harmonics each, zero phase
  envelopes    the fast block from raw or AP-band data: HF 300-600 Hz and MUA 600-6,000 Hz envelopes at
               1,250 Hz; wideband sources first get a single-pole 300 Hz high-pass (the NP 1.0 AP-band
               hardware filter), so every source is put through the same recipe as MAP's spike band
  theta_delta  per-window theta/delta power ratio on one row (state tag for window choice)
"""
from fractions import Fraction

import numpy as np
from scipy import signal

from . import cfg


def _ratio(fs_in, fs_out):
    fr = Fraction(fs_out / fs_in).limit_denominator(2000)
    return fr.numerator, fr.denominator


def to_fs(X, fs_in, fs_out=cfg.FS):
    if abs(fs_in - fs_out) < 1e-6:
        return np.asarray(X, np.float32)
    up, down = _ratio(fs_in, fs_out)
    return signal.resample_poly(np.asarray(X, np.float32), up, down, axis=-1).astype(np.float32)


_NOTCH = {}


def notch_mains(X, fs, freqs=cfg.MAINS, harmonics=3, q=30.0):
    key = (fs, tuple(freqs), harmonics, q)
    if key not in _NOTCH:
        sos = []
        for f0 in freqs:
            for k in range(1, harmonics + 1):
                f = f0 * k
                if f < fs / 2 * 0.95:
                    b, a = signal.iirnotch(f, q, fs)
                    sos.append(signal.tf2sos(b, a))
        _NOTCH[key] = np.concatenate(sos, axis=0) if sos else None
    sos = _NOTCH[key]
    if sos is None:
        return np.asarray(X, np.float32)
    return signal.sosfiltfilt(sos, np.asarray(X, np.float64), axis=-1).astype(np.float32)


_SOS = {}


def _sos(kind, f, fs, order):
    key = (kind, f if np.isscalar(f) else tuple(f), fs, order)
    if key not in _SOS:
        _SOS[key] = signal.butter(order, f, btype=kind, fs=fs, output='sos')
    return _SOS[key]


def envelopes(R, fs, is_ap_band=False, fs_out=cfg.FAST_FS):
    """(2, rows, n_out) float32 envelopes (volts) at fs_out: HF 300-600 Hz and MUA 600-6,000 Hz."""
    X = np.asarray(R, np.float64)
    if not is_ap_band:
        X = signal.sosfilt(_sos('highpass', 300.0, fs, 1), X, axis=-1)  # the NP 1.0 single pole
    out = []
    for lo, hi in ((300.0, 600.0), (600.0, min(6000.0, fs * 0.45))):
        B = signal.sosfiltfilt(_sos('bandpass', (lo, hi), fs, 3), X, axis=-1)
        E = np.abs(B)
        E = signal.sosfiltfilt(_sos('lowpass', 100.0, fs, 4), E, axis=-1)
        out.append(to_fs(E.astype(np.float32), fs, fs_out))
    n = min(o.shape[-1] for o in out)
    return np.stack([o[..., :n] for o in out], 0)


def band_power(x, fs, lo, hi):
    f, p = signal.welch(x, fs=fs, nperseg=min(len(x), int(fs)), axis=-1)
    m = (f >= lo) & (f < hi)
    return p[..., m].mean(axis=-1)


def theta_delta(x, fs):
    """theta (5-10 Hz) over delta (1-4 Hz) power of one row's window."""
    return float(band_power(x, fs, 5.0, 10.0) / (band_power(x, fs, 1.0, 4.0) + 1e-30))


def awake_runs(chunks_int16, scale, fs=cfg.FS, win_s=2.0, min_run_s=10.0):
    """Awake stretches when a recording has no behavior and no lab scoring (our KCNT1 and PTEN days).

    In the spirit of the Buzsaki lab's SleepScoreMaster: per 2 s window, delta power (1-4 Hz), the
    theta/delta ratio, and an EMG proxy (the correlation of 300-600 Hz activity between the top and the
    bottom quarter of the probe; muscle activity reaches every contact). Within the session:
      NREM-like = delta in its top 40% and EMG below its median;
      REM-like  = theta/delta in its top 30% and EMG in its bottom 30%;
      awake     = everything else.
    Returns, per chunk, a list of (a, b) sample ranges that are awake runs of at least min_run_s."""
    w = int(win_s * fs)
    sos_hf = signal.butter(3, (300.0, min(600.0, fs * 0.45)), btype='bandpass', fs=fs, output='sos')
    feats = []
    for ci, C in enumerate(chunks_int16):
        X = C.astype(np.float32) * scale
        R, n = X.shape
        q = max(1, R // 4)
        top, bot = X[:q].mean(0), X[-q:].mean(0)
        hf_t = signal.sosfiltfilt(sos_hf, top)
        hf_b = signal.sosfiltfilt(sos_hf, bot)
        mid = X.mean(0)
        for k in range(n // w):
            s = slice(k * w, (k + 1) * w)
            f, p = signal.welch(mid[s], fs=fs, nperseg=min(w, int(fs)))
            dlt = p[(f >= 1) & (f < 4)].mean()
            tht = p[(f >= 5) & (f < 10)].mean()
            a, b = hf_t[s], hf_b[s]
            emg = float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else 0.0
            feats.append((ci, k, np.log(dlt + 1e-30), np.log(tht / (dlt + 1e-30)), emg))
    if not feats:
        return [[] for _ in chunks_int16]
    F = np.array([x[2:] for x in feats])
    d_hi = F[:, 0] > np.percentile(F[:, 0], 60)
    td_hi = F[:, 1] > np.percentile(F[:, 1], 70)
    emg_med = F[:, 2] < np.percentile(F[:, 2], 50)
    emg_lo = F[:, 2] < np.percentile(F[:, 2], 30)
    asleep = (d_hi & emg_med) | (td_hi & emg_lo)
    runs = [[] for _ in chunks_int16]
    cur = {}
    for (ci, k, *_), sl in zip(feats, asleep):
        if not sl:
            if ci in cur and cur[ci][1] == k * w:
                cur[ci] = (cur[ci][0], (k + 1) * w)
            else:
                if ci in cur:
                    runs[ci].append(cur[ci])
                cur[ci] = (k * w, (k + 1) * w)
        elif ci in cur:
            runs[ci].append(cur.pop(ci))
    for ci, r in cur.items():
        runs[ci].append(r)
    return [[(a, b) for a, b in rr if (b - a) >= min_run_s * fs] for rr in runs]


def pick_windows(seg_bounds, n_total, win_n, n_want, scores=None, seed=0):
    """Choose window starts inside segments (no window crosses a segment boundary).

    seg_bounds: list of (a, b) sample ranges inside the stored stream.
    scores: optional function start -> float (theta/delta); half the windows are taken from the highest
    scores and half from the lowest (movement and stillness), the rest spread evenly.
    """
    rng = np.random.default_rng(seed)
    cands = []
    for a, b in seg_bounds:
        s = a
        while s + win_n <= b:
            cands.append(s)
            s += win_n // 2
    cands = np.array(cands, int)
    if len(cands) == 0:
        return cands
    if len(cands) <= n_want:
        return np.sort(cands)
    if scores is None:
        idx = np.linspace(0, len(cands) - 1, n_want).round().astype(int)
        return np.sort(np.unique(cands[idx]))
    sc = np.array([scores(s) for s in cands])
    order = np.argsort(sc)
    half = n_want // 2
    hi = order[-half:]
    lo = order[:n_want - half]
    pick = np.unique(np.concatenate([hi, lo]))
    # windows that overlap a chosen one are allowed (they start a half window apart), so no thinning
    return np.sort(cands[pick])
