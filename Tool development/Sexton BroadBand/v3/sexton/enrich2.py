# -*- coding: utf-8 -*-
"""Round 6: more per-row markers from the literature, from a finished shard's windows (no new streaming).

    python sexton/enrich2.py [--source s1,s2] [--shard i/n] [--redo]

Written to extra2.npz; a run reads them only with train.py --extra2 (data.VIEW_OPTS), so every earlier run and its
feature normalisation are untouched. Five families, 26 numbers per row:
  theta CSD (thcsd_0..11): the theta-band (4-12 Hz) CSD in 12 bins of the reference row's theta phase, over the
      walking windows (the user, 2026-12-15: "A theta CSD please"). The sinks and sources of theta sit in
      lacunosum-moleculare and the molecular layers (Buzsaki 2002; Brankack et al. 1993; Montgomery et al. 2009).
      Scaled by the probe's largest value.
  gamma coherence (sg_/mg_ plv, cos, sin): phase locking of slow (25-50 Hz) and mid (55-100 Hz) gamma with the row
      where that band is strongest, and the mean phase lag. Slow gamma is coherent across radiatum (CA3 input),
      mid gamma across lacunosum-moleculare and the outer molecular layer (entorhinal input)
      (Colgin et al. 2009; Lasztoczi & Klausberger 2014; Fernandez-Ruiz et al. 2021).
  aperiodic slope (ap_lo_th, ap_hi_th, ap_lo_nth, ap_hi_nth): the slope of log power against log frequency,
      2-40 Hz (theta band left out) and 60-200 Hz, walking and still windows. Cell layers carry flatter
      high-frequency spectra from local spiking (Manning et al. 2009; Gao et al. 2017).
  theta shape (th_harm, th_asym): power at twice the theta peak over the theta peak, and the skew of the theta
      cycle (rise against fall), which differ between pyramidale, radiatum and the dentate (Buzsaki et al. 1985;
      Belluscio et al. 2012).
  high-frequency LFP (hf_pow_th, hf_pow_nth): 200-400 Hz power, log, relative to the probe's median row: a
      spiking proxy where a source has no spike band (Ray & Maunsell 2011; Schomburg et al. 2012).
Only for shards with LFP; NaN where a quantity cannot be computed (the model sees a missing-value mask).
"""
import argparse
import json
import os
import sys
import time

import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg  # noqa: E402
from sexton.enrich import _csd  # noqa: E402

N_PH = 12
NAMES = (['thcsd_%d' % i for i in range(N_PH)] +
         ['sg_plv', 'sg_cos', 'sg_sin', 'mg_plv', 'mg_cos', 'mg_sin'] +
         ['ap_lo_th', 'ap_hi_th', 'ap_lo_nth', 'ap_hi_nth'] +
         ['th_harm', 'th_asym', 'hf_pow_th', 'hf_pow_nth'])
VERSION = 'enrich2-1'


def theta_csd(Wh, ref, depth, good, fs=cfg.FS):
    """Theta-band CSD in N_PH bins of the reference row's theta phase. Wh: (N, R, T) uV, walking windows."""
    N, R, T = Wh.shape
    out = np.full((R, N_PH), np.nan, np.float32)
    if N < 5 or good.sum() < 5:
        return out
    sos = signal.butter(3, (4.0, 12.0), btype='bandpass', fs=fs, output='sos')
    B = signal.sosfiltfilt(sos, Wh, axis=-1)
    e = int(0.25 * fs)
    ph = np.angle(signal.hilbert(B[:, ref, :], axis=-1))[:, e:T - e]
    bins = np.clip(((ph + np.pi) / (2 * np.pi) * N_PH).astype(int), 0, N_PH - 1)
    gi = np.flatnonzero(good)
    acc = np.zeros((len(gi), N_PH))
    cnt = np.zeros(N_PH)
    for i in range(N):
        C = _csd(B[i][gi], depth[gi])[:, e:T - e]
        for k in range(N_PH):
            m = bins[i] == k
            if m.any():
                acc[:, k] += C[:, m].sum(1)
                cnt[k] += m.sum()
    if cnt.min() <= 0:
        return out
    A = acc / cnt[None, :]
    inner = np.ones(len(gi), bool)
    inner[[0, -1]] = False
    sc = float(np.max(np.abs(A[inner]))) if inner.any() else 0.0
    if sc > 0:
        out[gi] = (A / sc).astype(np.float32)
        out[gi[0]] = np.nan  # the end rows' CSD is a copy of their neighbour's
        out[gi[-1]] = np.nan
    return out


def gamma_plv(Wh, good, band, fs=cfg.FS, edge_rows=2):
    """Phase locking (PLV) and mean phase lag of every row with the row where the band is strongest."""
    N, R, T = Wh.shape
    out = np.full((R, 3), np.nan, np.float32)
    if N < 5 or good.sum() < 5:
        return out
    sos = signal.butter(3, band, btype='bandpass', fs=fs, output='sos')
    Z = signal.hilbert(signal.sosfiltfilt(sos, Wh, axis=-1), axis=-1)
    e = int(0.15 * fs)
    Z = Z[:, :, e:T - e]
    pw = (np.abs(Z) ** 2).mean(axis=(0, 2))
    cand = good.copy()
    cand[:edge_rows] = False
    cand[-edge_rows:] = False
    if not cand.any():
        cand = good
    ref = int(np.argmax(np.where(cand, pw, -np.inf)))
    U = Z / np.maximum(np.abs(Z), 1e-12)
    S = (U * np.conj(U[:, ref:ref + 1, :])).mean(axis=(0, 2))
    out[:, 0] = np.abs(S)
    out[:, 1] = np.cos(np.angle(S))
    out[:, 2] = np.sin(np.angle(S))
    out[~good] = np.nan
    return out


def _slope(f, P, lo, hi, skip=None):
    m = (f >= lo) & (f <= hi)
    if skip is not None:
        m &= ~((f >= skip[0]) & (f <= skip[1]))
    if m.sum() < 5:
        return np.full(P.shape[0], np.nan)
    x = np.log10(f[m])
    Y = np.log10(np.maximum(P[:, m], 1e-30))
    xc = x - x.mean()
    return ((Y - Y.mean(1, keepdims=True)) * xc[None]).sum(1) / (xc ** 2).sum()


def spectra(Wh, Wl, good, nyq, fs=cfg.FS):
    """Aperiodic slopes, theta harmonic ratio and 200-400 Hz power per row."""
    R = Wh.shape[1] if len(Wh) else Wl.shape[1]
    out = np.full((R, 6), np.nan, np.float32)  # ap_lo_th, ap_hi_th, ap_lo_nth, ap_hi_nth, th_harm, hf_th
    hf_nth = np.full(R, np.nan, np.float32)
    for j, W in enumerate((Wh, Wl)):
        if len(W) < 5:
            continue
        f, p = signal.welch(W, fs=fs, nperseg=int(fs), axis=-1)
        P = p.mean(0)  # (R, F)
        out[:, 2 * j] = _slope(f, P, 2.0, 40.0, skip=(5.0, 12.0))
        if nyq >= 220:
            out[:, 2 * j + 1] = _slope(f, P, 60.0, 200.0, skip=(115.0, 185.0) if j == 1 else None)
        if nyq >= 420:
            hp = np.log(np.maximum(P[:, (f >= 200) & (f <= 400)].mean(1), 1e-30))
            hp = hp - np.median(hp[good]) if good.any() else hp
            if j == 0:
                out[:, 5] = hp
            else:
                hf_nth[:] = hp
        if j == 0:
            th = (f >= 5.0) & (f <= 11.0)
            gref = P[good][:, th].mean(0) if good.any() else P[:, th].mean(0)
            f0 = float(f[th][np.argmax(gref)])
            a = P[:, (f >= f0 - 1) & (f <= f0 + 1)].mean(1)
            b = P[:, (f >= 2 * f0 - 1) & (f <= 2 * f0 + 1)].mean(1)
            out[:, 4] = np.log(np.maximum(b, 1e-30) / np.maximum(a, 1e-30))
    return out, hf_nth


def theta_asym(Wh, ref, good, fs=cfg.FS, nb=24):
    """Skew of each row's theta cycle (2-30 Hz LFP in nb bins of the reference row's theta phase): the phase
    distance from trough to peak over pi, minus one (0 = symmetric)."""
    N, R, T = Wh.shape
    out = np.full(R, np.nan, np.float32)
    if N < 5:
        return out
    sos_t = signal.butter(3, (6.0, 10.0), btype='bandpass', fs=fs, output='sos')
    sos_b = signal.butter(3, (2.0, 30.0), btype='bandpass', fs=fs, output='sos')
    e = int(0.15 * fs)
    ph = np.angle(signal.hilbert(signal.sosfiltfilt(sos_t, Wh[:, ref, :], axis=-1), axis=-1))[:, e:T - e]
    B = signal.sosfiltfilt(sos_b, Wh, axis=-1)[:, :, e:T - e]
    bins = np.clip(((ph + np.pi) / (2 * np.pi) * nb).astype(int), 0, nb - 1)
    TW = np.zeros((R, nb))
    for k in range(nb):
        m = (bins == k).astype(np.float64)
        if m.sum() > 0:
            TW[:, k] = np.einsum('nrt,nt->r', B, m) / m.sum()
    tr = TW.argmin(1)
    pk = TW.argmax(1)
    out[:] = ((pk - tr) % nb) / (nb / 2.0) - 1.0
    out[~good] = np.nan
    return out


def enrich2(d, redo=False):
    meta = json.load(open(os.path.join(d, 'meta.json')))
    if not meta.get('lfp', True) or not os.path.exists(os.path.join(d, 'win_lfp.npy')):
        return 'no lfp'
    outp = os.path.join(d, 'extra2.npz')
    if os.path.exists(outp) and not redo:
        return 'done'
    W = np.load(os.path.join(d, 'win_lfp.npy'), mmap_mode='r')
    r = np.load(os.path.join(d, 'rows.npz'))
    depth = np.asarray(r['depth_um'], float)
    good = ~np.asarray(r['bad'], bool)
    w = np.load(os.path.join(d, 'windows.npz'))
    td = np.asarray(w['theta_delta'], float)
    nyq = min(float(meta.get('nyquist_hz') or 625.0), 625.0)
    hi = np.flatnonzero(td >= np.quantile(td, 0.6))
    lo = np.flatnonzero(td <= np.quantile(td, 0.4))
    hi = hi[np.linspace(0, len(hi) - 1, min(len(hi), 48)).round().astype(int)] if len(hi) else hi
    lo = lo[np.linspace(0, len(lo) - 1, min(len(lo), 48)).round().astype(int)] if len(lo) else lo
    s = cfg.LFP_SCALE * 1e6
    Wh = np.asarray(W[hi], np.float32) * s if len(hi) else np.zeros((0,) + W.shape[1:], np.float32)
    Wl = np.asarray(W[lo], np.float32) * s if len(lo) else np.zeros((0,) + W.shape[1:], np.float32)
    R = W.shape[1]
    F = np.full((R, len(NAMES)), np.nan, np.float32)
    if len(Wh) >= 5:
        thp = np.full(R, -np.inf)
        sos = signal.butter(3, (6.0, 10.0), btype='bandpass', fs=cfg.FS, output='sos')
        pw = (signal.sosfiltfilt(sos, Wh, axis=-1) ** 2).mean(axis=(0, 2))
        thp[good] = pw[good]
        ref = int(np.argmax(thp))
        F[:, 0:N_PH] = theta_csd(Wh, ref, depth, good)
        F[:, N_PH:N_PH + 3] = gamma_plv(Wh, good, (25.0, 50.0))
        F[:, N_PH + 3:N_PH + 6] = gamma_plv(Wh, good, (55.0, 100.0))
        F[:, NAMES.index('th_asym')] = theta_asym(Wh, ref, good)
    sp, hf_nth = spectra(Wh, Wl, good, nyq)
    F[:, NAMES.index('ap_lo_th')] = sp[:, 0]
    F[:, NAMES.index('ap_hi_th')] = sp[:, 1]
    F[:, NAMES.index('ap_lo_nth')] = sp[:, 2]
    F[:, NAMES.index('ap_hi_nth')] = sp[:, 3]
    F[:, NAMES.index('th_harm')] = sp[:, 4]
    F[:, NAMES.index('hf_pow_th')] = sp[:, 5]
    F[:, NAMES.index('hf_pow_nth')] = hf_nth
    F[~good] = np.nan
    tmp = os.path.join(d, 'extra2.tmp.npz')
    np.savez(tmp, F=F, names=np.array(NAMES), version=VERSION)
    os.replace(tmp, outp)
    return 'ok'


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
        if not a.redo and os.path.exists(os.path.join(d, 'extra2.npz')):
            continue
        try:
            msg = enrich2(d, a.redo)
            done += msg.startswith('ok')
        except Exception as e:  # noqa: BLE001
            msg = 'FAILED %s: %s' % (type(e).__name__, e)
        if k % 25 == 0 or msg.startswith('FAILED'):
            print(time.strftime('%H:%M:%S'), '%d/%d' % (k + 1, len(dirs)), os.path.basename(d), msg, flush=True)
    print('enrich2: %d of %d in %.0f s' % (done, len(dirs), time.time() - t0), flush=True)


if __name__ == '__main__':
    main()
