# -*- coding: utf-8 -*-
"""Signal steps shared by both models, with the training recipes' constants.

to_fs        anti-aliased rational resampling (Sexton v3 prep.to_fs)
notch_mains  50 and 60 Hz with harmonics 1-3, Q 30, zero phase (Sexton v3 prep.notch_mains)
find_bad     a conservative bad-contact screen: flat, very noisy, or uncorrelated with its neighbours
"""
from fractions import Fraction

import numpy as np
from scipy import signal

MAINS = (50.0, 60.0)


def ratio(fs_in, fs_out):
    fr = Fraction(fs_out / fs_in).limit_denominator(2000)
    return fr.numerator, fr.denominator


def to_fs(X, fs_in, fs_out):
    if abs(fs_in - fs_out) < 1e-6:
        return np.asarray(X, np.float64)
    up, down = ratio(fs_in, fs_out)
    return signal.resample_poly(np.asarray(X, np.float64), up, down, axis=-1)


_NOTCH = {}


def notch_mains(X, fs, freqs=MAINS, harmonics=3, q=30.0):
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
        return np.asarray(X, np.float64)
    return signal.sosfiltfilt(sos, np.asarray(X, np.float64), axis=-1)


def read_at(rec, t0_s, dur_s, fs_out, channels, pad_s=0.5, chunk=64):
    """Seconds [t0, t0 + dur) of the given channels at fs_out (volts), resampled with pad_s of context on each side
    so the filter edges fall outside the window. Channels are processed in chunks to bound memory."""
    fs = rec.fs
    a = int(round((t0_s - pad_s) * fs))
    b = int(round((t0_s + dur_s + pad_s) * fs))
    lead = max(0, -a)
    a = max(0, a)
    n_out = int(round(dur_s * fs_out))
    out = np.zeros((len(channels), n_out))
    for c0 in range(0, len(channels), chunk):
        ch = channels[c0:c0 + chunk]
        X = rec.read(a, b, ch)
        if lead:
            X = np.pad(X, ((0, 0), (lead, 0)), mode='edge')
        Y = to_fs(X, fs, fs_out)
        s = int(round(pad_s * fs_out))
        seg = Y[:, s:s + n_out]
        out[c0:c0 + len(ch), :seg.shape[1]] = seg
    return out


def find_bad(rec, probe, shank, n_win=6, win_s=4.0, fs_out=1250.0):
    """{channel: reason} for one shank. Flat: 1-100 Hz power under 1/1000 of the shank median. Noisy: log power more
    than 5 robust SDs above the shank median. Uncorrelated: 1-40 Hz correlation under 0.2 with the median of the
    contacts within 60 um (when at least two exist). Conservative by design; the lab's own list adds to it."""
    k = np.flatnonzero(probe.shank == shank)
    chans = probe.channel[k].tolist()
    ys = probe.y[k]
    dur = rec.duration_s
    if dur < win_s + 1:
        return {}
    starts = np.linspace(min(60.0, dur * 0.1), max(0.0, dur - win_s - min(30.0, dur * 0.05)), n_win)
    sos = signal.butter(3, [1.0, 40.0], btype='band', fs=fs_out, output='sos')
    P, C = [], []
    for t0 in starts:
        X = read_at(rec, float(t0), win_s, fs_out, chans)
        f, p = signal.welch(X, fs=fs_out, nperseg=1024, axis=-1)
        P.append(np.log10(np.maximum(p[:, (f >= 1) & (f <= 100)].mean(1), 1e-30)))
        Z = signal.sosfiltfilt(sos, X, axis=-1)
        cc = np.full(len(chans), np.nan)
        for i in range(len(chans)):
            nb = np.flatnonzero((np.abs(ys - ys[i]) <= 60.0) & (np.arange(len(chans)) != i))
            if len(nb) >= 2:
                cc[i] = np.corrcoef(Z[i], np.median(Z[nb], 0))[0, 1]
        C.append(cc)
    P = np.median(P, 0)
    C = np.nanmedian(np.array(C), 0) if np.isfinite(np.array(C)).any() else np.full(len(chans), np.nan)
    med = np.median(P)
    mad = np.median(np.abs(P - med)) * 1.4826 + 1e-6
    out = {}
    for i, c in enumerate(chans):
        if P[i] < med - 3.0:
            out[c] = 'flat'
        elif (P[i] - med) / mad > 5.0:
            out[c] = 'noisy'
        elif np.isfinite(C[i]) and C[i] < 0.2:
            out[c] = 'uncorrelated with neighbours (r %.2f)' % C[i]
    return out
