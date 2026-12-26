# -*- coding: utf-8 -*-
"""Extra per-row features computed from a finished shard's windows (no new streaming).

    python sexton/enrich.py [--source s1,s2] [--shard i/n] [--redo]

Two marker families from the literature, added to the v2 summary features as extra.npz:
  theta-nested gamma (Lasztoczi & Klausberger 2014, 2016; Schomburg et al. 2014; Lopes-dos-Santos et al. 2025):
      slow (25-50 Hz), mid (55-100 Hz) and fast (100-150 Hz) gamma envelopes per row, binned by the phase of
      theta (6-10 Hz) at the strongest-theta row: per band, log mean power (relative to the probe's median
      row), modulation index (Tort's KL measure) and preferred phase (cos, sin). Slow gamma marks radiatum,
      mid gamma lacunosum-moleculare and the molecular layer, fast gamma pyramidale.
  ICA generators (Korovaichuk et al. 2010; Fernandez-Ruiz et al. 2012; Herreras lab): FastICA on the CSD of
      all windows (8 components); per row, each component's |loading| (normalised to its own maximum),
      components ordered by the power they carry. Pathway generators (Schaffer collaterals, perforant path)
      have layer-restricted loadings.
  waveforms (Lopes-dos-Santos et al. 2025, Cell Reports: per-channel sharp-wave and theta waveforms alone
      separate pyramidale, radiatum, mid-molecular and granule layers across mice), written to wave.npz:
      the sharp-wave average (LFP below 50 Hz, -80 to +80 ms around ripple peaks on the strongest-ripple
      row, quiet windows) and its CSD, each scaled by the probe's largest value; the theta-cycle average
      (2-30 Hz LFP in 12 bins of the reference row's theta phase, theta windows), scaled the same way; and
      two probe-level numbers, ripple events per minute and the ripple row's power over the median row.
Only for shards with LFP; NaN where a quantity cannot be computed (the model sees a missing-value mask).
"""
import argparse
import json
import os
import sys
import time

import numpy as np
from scipy import signal
from scipy.ndimage import label, uniform_filter1d

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg  # noqa: E402

GAMMA = [('sg', 25.0, 50.0), ('mg', 55.0, 100.0), ('fg', 100.0, 150.0)]
N_ICA = 8
NAMES = (['tng_%s_%s' % (b, k) for b, _, _ in GAMMA for k in ('pow', 'mi', 'cos', 'sin')] +
         ['ica_%d' % i for i in range(N_ICA)])
WAVE_T = np.arange(-80, 81, 20)  # ms around the ripple peak
N_TH = 12  # theta phase bins
WAVE_NAMES = (['sw_lfp_%d' % i for i in range(len(WAVE_T))] + ['sw_csd_%d' % i for i in range(len(WAVE_T))] +
              ['thw_%d' % i for i in range(N_TH)] + ['sw_rate', 'sw_contrast'])


def _csd(V, depth):
    R = V.shape[0]
    if R < 3:
        return np.zeros_like(V)
    C = np.zeros_like(V)
    for i in range(1, R - 1):
        d1 = max(1.0, depth[i] - depth[i - 1])
        d2 = max(1.0, depth[i + 1] - depth[i])
        a, b, c = 2 / (d1 * (d1 + d2)), -2 / (d1 * d2), 2 / (d2 * (d1 + d2))
        C[i] = -(a * V[i - 1] + b * V[i] + c * V[i + 1])
    C[0], C[-1] = C[1], C[-2]
    return C


def theta_gamma(W, ref, fs=cfg.FS, nbins=12):
    """W: (N, R, T) float32 microvolts. Returns (R, 12) features."""
    N, R, T = W.shape
    sos_t = signal.butter(3, (6.0, 10.0), btype='bandpass', fs=fs, output='sos')
    ph = np.angle(signal.hilbert(signal.sosfiltfilt(sos_t, W[:, ref, :], axis=-1), axis=-1))
    edge = int(0.15 * fs)
    ph = ph[:, edge:T - edge]
    bins = np.clip(((ph + np.pi) / (2 * np.pi) * nbins).astype(int), 0, nbins - 1)
    out = np.full((R, 4 * len(GAMMA)), np.nan, np.float32)
    for gi, (_, lo, hi) in enumerate(GAMMA):
        sos = signal.butter(3, (lo, hi), btype='bandpass', fs=fs, output='sos')
        env = np.abs(signal.hilbert(signal.sosfiltfilt(sos, W, axis=-1), axis=-1))[:, :, edge:T - edge]  # (N,R,T')
        P = np.zeros((R, nbins))
        for k in range(nbins):
            m = bins == k
            if m.any():
                P[:, k] = (env * m[:, None, :]).sum(axis=(0, 2)) / m.sum()
        mean = P.mean(1)
        p = P / np.maximum(P.sum(1, keepdims=True), 1e-30)
        mi = (np.log(nbins) + (p * np.log(np.maximum(p, 1e-30))).sum(1)) / np.log(nbins)
        cen = (np.arange(nbins) + 0.5) / nbins * 2 * np.pi - np.pi
        z = (P * np.exp(1j * cen)[None, :]).sum(1)
        lp = np.log(np.maximum(mean, 1e-12))
        out[:, gi * 4 + 0] = lp - np.median(lp)
        out[:, gi * 4 + 1] = mi
        out[:, gi * 4 + 2] = np.cos(np.angle(z))
        out[:, gi * 4 + 3] = np.sin(np.angle(z))
    return out


def ica_loadings(W, depth, bad, n=N_ICA, max_samples=200000, seed=0):
    from sklearn.decomposition import FastICA
    N, R, T = W.shape
    good = np.flatnonzero(~bad)
    out = np.full((R, n), np.nan, np.float32)
    if len(good) < n + 2:
        return out
    X = np.concatenate([_csd(W[i][good], depth[good]) for i in range(N)], axis=1)  # (Rg, N*T)
    if X.shape[1] > max_samples:
        X = X[:, np.linspace(0, X.shape[1] - 1, max_samples).astype(int)]
    X = X - X.mean(1, keepdims=True)
    try:
        ica = FastICA(n_components=n, random_state=seed, max_iter=400, tol=1e-3, whiten='unit-variance')
        S = ica.fit_transform(X.T)  # (samples, n)
    except Exception:  # noqa: BLE001
        return out
    A = ica.mixing_  # (Rg, n)
    power = (A ** 2).sum(0) * S.var(0)
    order = np.argsort(-power)
    A = np.abs(A[:, order])
    A = A / np.maximum(A.max(0, keepdims=True), 1e-12)
    out[good] = A.astype(np.float32)
    return out


def waves(W, td, ref, depth, bad, nyq, fs=cfg.FS):
    """W: (N, R, T) float32 microvolts, every window; td: theta/delta per window. Returns (R, 32)."""
    N, R, T = W.shape
    nt = len(WAVE_T)
    out = np.full((R, len(WAVE_NAMES)), np.nan, np.float32)
    good = ~np.asarray(bad, bool)
    if good.sum() < 3 or N < 10:
        return out
    lo_w = td <= np.median(td)
    hi_w = ~lo_w
    half = int(round(0.1 * fs))
    # sharp-wave ripples, from the quiet half of the windows
    if nyq >= 240 and lo_w.sum() >= 5:
        Wl = W[lo_w]
        sos_r = signal.butter(3, (140.0, 230.0), btype='bandpass', fs=fs, output='sos')
        Rb = signal.sosfiltfilt(sos_r, Wl, axis=-1)
        pw = (Rb ** 2).mean(axis=(0, 2))
        rr = int(np.argmax(np.where(good, pw, -np.inf)))
        env = uniform_filter1d(np.abs(signal.hilbert(Rb[:, rr, :], axis=-1)), max(1, int(0.008 * fs)), axis=-1)
        del Rb
        med = float(np.median(env))
        mad = float(np.median(np.abs(env - med))) * 1.4826 + 1e-12
        z = (env - med) / mad
        ev = []
        min_len = int(0.015 * fs)  # a ripple: peak above 5 robust SD, at least 15 ms above 2 SD
        for i in range(len(Wl)):
            pk, _ = signal.find_peaks(z[i], height=5.0, distance=half)
            if not len(pk):
                continue
            lab, _ = label(z[i] > 2.0)
            pk = pk[np.bincount(lab.ravel())[lab[pk]] >= min_len]
            ev += [(i, int(p)) for p in pk if half <= p < T - half]
        out[:, -2] = len(ev) / (len(Wl) * T / fs / 60.0)
        mg = float(np.median(pw[good]))
        out[:, -1] = np.log(pw[rr] / mg) if mg > 0 else np.nan
        if len(ev) >= 10:
            sos_l = signal.butter(3, 50.0, btype='lowpass', fs=fs, output='sos')
            off = np.round(WAVE_T * fs / 1000.0).astype(int)
            nb = max(1, int(round(0.02 * fs)))
            Ll = {i: signal.sosfiltfilt(sos_l, Wl[i], axis=-1) for i in sorted({i for i, _ in ev})}
            A = np.zeros((R, nt))
            for i, p in ev:
                x = Ll[i]
                base = 0.5 * (x[:, p - half:p - half + nb].mean(1) + x[:, p + half - nb:p + half].mean(1))
                A += x[:, p + off] - base[:, None]
            A /= len(ev)
            C = _csd(A, np.asarray(depth, float))
            inner = good.copy()
            inner[[0, -1]] = False
            sa = float(np.max(np.abs(A[good])))
            sc = float(np.max(np.abs(C[inner]))) if inner.any() else 0.0
            if sa > 0:
                out[:, :nt] = A / sa
            if sc > 0:
                out[:, nt:2 * nt] = C / sc
    # theta-cycle average, from the theta half of the windows
    if hi_w.sum() >= 5:
        Wh = W[hi_w]
        sos_t = signal.butter(3, (6.0, 10.0), btype='bandpass', fs=fs, output='sos')
        ph = np.angle(signal.hilbert(signal.sosfiltfilt(sos_t, Wh[:, ref, :], axis=-1), axis=-1))
        sos_b = signal.butter(3, (2.0, 30.0), btype='bandpass', fs=fs, output='sos')
        B = signal.sosfiltfilt(sos_b, Wh, axis=-1)
        e = int(0.15 * fs)
        ph, B = ph[:, e:T - e], B[:, :, e:T - e]
        bins = np.clip(((ph + np.pi) / (2 * np.pi) * N_TH).astype(int), 0, N_TH - 1)
        TW = np.zeros((R, N_TH))
        for k in range(N_TH):
            m = (bins == k).astype(np.float64)
            if m.sum() > 0:
                TW[:, k] = np.einsum('nrt,nt->r', B, m) / m.sum()
        TW -= TW.mean(1, keepdims=True)
        st = float(np.max(np.abs(TW[good])))
        if st > 0:
            out[:, 2 * nt:2 * nt + N_TH] = TW / st
    out[~good] = np.nan
    return out


def enrich(d, redo=False):
    meta = json.load(open(os.path.join(d, 'meta.json')))
    if not meta.get('lfp', True) or not os.path.exists(os.path.join(d, 'win_lfp.npy')):
        return 'no lfp'
    need_x = redo or not os.path.exists(os.path.join(d, 'extra.npz'))
    need_w = redo or not os.path.exists(os.path.join(d, 'wave.npz'))
    if not (need_x or need_w):
        return 'done'
    W = np.load(os.path.join(d, 'win_lfp.npy'), mmap_mode='r')
    r = np.load(os.path.join(d, 'rows.npz'))
    depth = np.asarray(r['depth_um'], float)
    bad = np.asarray(r['bad'], bool)
    w = np.load(os.path.join(d, 'windows.npz'))
    nyq = float(meta.get('nyquist_hz') or 625.0)
    k = min(len(W), 80)
    idx = np.linspace(0, len(W) - 1, k).round().astype(int)
    Wf = np.asarray(W[idx], np.float32) * (cfg.LFP_SCALE * 1e6)
    ref = int(w['ref_row']) if int(w['ref_row']) >= 0 else int(np.argmax(Wf.std(axis=(0, 2))))
    done = []
    if need_x:
        tg = theta_gamma(Wf, ref)
        if nyq < 160:  # a 250 Hz source has no fast gamma
            tg[:, 8:] = np.nan
        ic = ica_loadings(Wf, depth, bad)
        F = np.concatenate([tg, ic], axis=1)
        tmp = os.path.join(d, 'extra.tmp.npz')
        np.savez(tmp, F=F, names=np.array(NAMES), version='enrich-1')
        os.replace(tmp, os.path.join(d, 'extra.npz'))
        done.append('extra')
    if need_w:
        del Wf
        Wa = np.asarray(W, np.float32) * (cfg.LFP_SCALE * 1e6)
        td = np.asarray(w['theta_delta'], float)
        Fw = waves(Wa, td, ref, depth, bad, nyq)
        tmp = os.path.join(d, 'wave.tmp.npz')
        np.savez(tmp, F=Fw, names=np.array(WAVE_NAMES), version='wave-1')
        os.replace(tmp, os.path.join(d, 'wave.npz'))
        done.append('wave')
    return 'ok ' + '+'.join(done)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--source', default='')
    ap.add_argument('--shard', default='0/1')
    ap.add_argument('--redo', action='store_true')
    a = ap.parse_args()
    i, n = (int(v) for v in a.shard.split('/'))
    srcs = a.source.split(',') if a.source else sorted(os.listdir(cfg.SHARDS))
    dirs = []
    for s in srcs:
        sd = os.path.join(cfg.SHARDS, s)
        if os.path.isdir(sd):
            dirs += [os.path.join(sd, u) for u in sorted(os.listdir(sd)) if not u.endswith('.partial')]
    dirs = dirs[i::n]
    t0 = time.time()
    done = 0
    for k, d in enumerate(dirs):
        if not a.redo and all(os.path.exists(os.path.join(d, f)) for f in ('extra.npz', 'wave.npz')):
            continue
        try:
            msg = enrich(d, a.redo)
            done += msg.startswith('ok')
        except Exception as e:  # noqa: BLE001
            msg = 'FAILED %s: %s' % (type(e).__name__, e)
        if k % 25 == 0 or msg.startswith('FAILED'):
            print(time.strftime('%H:%M:%S'), '%d/%d' % (k + 1, len(dirs)), os.path.basename(d), msg, flush=True)
    print('enriched %d of %d in %.0f s' % (done, len(dirs), time.time() - t0), flush=True)


if __name__ == '__main__':
    main()
