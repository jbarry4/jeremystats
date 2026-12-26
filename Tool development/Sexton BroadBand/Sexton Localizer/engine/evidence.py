# -*- coding: utf-8 -*-
"""The evidence a person checks a localization against, computed from the recording itself.

Depth curves (walking = the 40% of windows with the most theta relative to delta; still = the 40% with the least):
  theta power (walking), slow / mid / fast gamma (walking), ripple power (still), 200-400 Hz power (a spiking proxy),
  multiunit (600-6,000 Hz envelope) where the recording has a spike band, theta phase and coherence against the
  CA1 pyramidal guess.
Maps (CSD = minus the second difference along depth over the true spacing, uV/mm^2, sinks negative; bad contacts
interpolated; contacts whose own CSD swamps the rest left out, as on the theta review pages):
  theta CSD     4-12 Hz, averaged on the theta troughs of the strongest-theta contact, every walking window
  sharp-wave    the LFP below 50 Hz averaged on ripple peaks of the strongest-ripple contact (still windows), and
                its CSD
Landmarks: the physiological markers Sexton's anchors use (sexton/anchors.py), and how far each sits from where the
localization puts the layer it marks, against the literature spread ("agrees" within one spread).
"""
import json
import os

import numpy as np
from scipy import signal
from scipy.ndimage import gaussian_filter1d, label, uniform_filter1d

FS = 1250.0
BANDS = {'delta': (1.0, 4.0), 'theta': (6.0, 10.0), 'slow_gamma': (25.0, 45.0), 'mid_gamma': (60.0, 100.0),
         'fast_gamma': (100.0, 150.0), 'ripple': (120.0, 200.0), 'hf': (200.0, 400.0)}
LM_TEXT = {'rip': 'ripple power peak', 'spw_sink': 'sharp-wave sink', 'theta_rev': 'theta phase reversal',
           'theta_max': 'theta power peak', 'hilus': 'hilus marker (dentate spike source)', 'ds_rev': 'dentate spike reversal',
           'spw_rev': 'sharp-wave reversal', 'units_sp': 'unit density peak (CA1)', 'units_gcl': 'unit density peak (dentate)',
           'sgam_max': 'slow gamma peak', 'mgam_max': 'mid gamma peak', 'ds1_up': 'DS1 sink', 'ds2_up': 'DS2 sink'}
WHAT = {'centre': 'centre of the %s', 'border': 'border between the %s and the %s'}


def interp_bad(X, bad):
    X = np.array(X, float)
    good = np.flatnonzero(~bad)
    if len(good) < 2 or not bad.any():
        return X
    for b in np.flatnonzero(bad):
        lo, hi = good[good < b], good[good > b]
        if len(lo) and len(hi):
            a, c = lo[-1], hi[0]
            w = (b - a) / float(c - a)
            X[b] = (1 - w) * X[a] + w * X[c]
        else:
            X[b] = X[lo[-1]] if len(lo) else X[hi[0]]
    return X


def csd_map(V, depth_um, bad, smooth_rows=1.0):
    V = interp_bad(V, np.asarray(bad, bool))
    d = np.asarray(depth_um, float) * 1e-3
    C = np.full(V.shape, np.nan)
    for i in range(1, len(d) - 1):
        d1, d2 = max(1e-3, d[i] - d[i - 1]), max(1e-3, d[i + 1] - d[i])
        a, b, c = 2 / (d1 * (d1 + d2)), -2 / (d1 * d2), 2 / (d2 * (d1 + d2))
        C[i] = -(a * V[i - 1] + b * V[i] + c * V[i + 1])
    if smooth_rows and len(d) > 4:
        C[1:-1] = gaussian_filter1d(C[1:-1], smooth_rows, axis=0, mode='nearest')
    return C


def csd_outliers(A, depth_um, bad, max_frac=0.10):
    """Contacts with their own gain (or a poor contact) leave a tell-tale mark in the CSD: an isolated spike at the
    contact, with its two neighbours carrying about half of it with the opposite sign (the CSD of a gain error eps
    on contact j is -2 eps A_j at j and +eps A_j at j-1 and j+1). A real sink or source spreads over several contacts
    with neighbours of the same sign. So a contact is set aside only when its CSD time course runs opposite to both
    neighbours' (correlation below -0.5), is at least 1.5 times either neighbour's, and at least twice the median
    contact's. Worst first, then checked again without it; at most max_frac of the contacts. CSD maps only."""
    A = np.asarray(A, float)
    out = np.asarray(bad, bool).copy()
    n = len(A)
    found = []
    for _ in range(max(1, int(max_frac * n))):
        C = csd_map(A, depth_um, out, smooth_rows=0)
        nrm = np.sqrt(np.nansum(C ** 2, axis=1))
        med = float(np.nanmedian(nrm[np.isfinite(nrm) & (nrm > 0)])) if (nrm > 0).any() else 0.0
        best, best_v = None, 0.0
        for j in range(2, n - 2):
            if out[j] or out[j - 1] or out[j + 1] or not np.isfinite(C[j]).all():
                continue
            cj = C[j] - C[j].mean()
            ok = True
            for k in (j - 1, j + 1):
                ck = C[k] - C[k].mean()
                den = np.linalg.norm(cj) * np.linalg.norm(ck)
                if den <= 0 or (cj @ ck) / den > -0.5 or nrm[j] < 1.5 * nrm[k]:
                    ok = False
                    break
            if ok and nrm[j] > 2 * med and nrm[j] > best_v:
                best, best_v = j, nrm[j]
        if best is None:
            break
        out[best] = True
        found.append(int(best))
    return found

def band_powers(W):
    f, p = signal.welch(W, fs=FS, nperseg=int(FS), axis=-1)
    return {b: p[..., (f >= lo) & (f < hi)].mean(-1) for b, (lo, hi) in BANDS.items()}


def theta_cross(W, ref):
    f, _t, Z = signal.stft(W, fs=FS, nperseg=int(FS), noverlap=int(FS) // 2, axis=-1)
    m = (f >= 6.0) & (f < 10.0)
    Z = Z[:, :, m, :]
    zr = Z[:, ref][:, None]
    S = (Z * np.conj(zr)).sum(axis=(0, 2, 3))
    P = (np.abs(Z) ** 2).sum(axis=(0, 2, 3))
    coh = np.abs(S) ** 2 / (P * P[ref] + 1e-30)
    return np.degrees(np.angle(S)), np.sqrt(np.clip(coh, 0, 1))


def theta_cycle(W, trig, half_s=0.25, band=(4.0, 12.0), edge_s=0.3):
    sos = signal.butter(3, band, btype='bandpass', fs=FS, output='sos')
    Xt = signal.sosfiltfilt(sos, W, axis=-1)
    T = W.shape[-1]
    h, e = int(round(half_s * FS)), int(round(edge_s * FS))
    acc = np.zeros((W.shape[1], 2 * h + 1))
    n = 0
    for i in range(len(W)):
        x = Xt[i, trig]
        pk, _ = signal.find_peaks(-x, distance=int(FS / 12.0))
        if not len(pk):
            continue
        dep = -x[pk]
        for p in pk[dep >= 0.5 * np.median(dep)]:
            if e <= p - h and p + h < T - e:
                acc += Xt[i, :, p - h:p + h + 1]
                n += 1
    if not n:
        return None, None, 0
    return (acc / n)[:, ::5], (np.arange(-h, h + 1) / FS)[::5], n


def sharp_wave(W, good, half_s=0.15):
    """Ripple-triggered average of the LFP below 50 Hz (still windows), on the strongest-ripple contact."""
    N, R, T = W.shape
    sos_r = signal.butter(3, (140.0, 230.0), btype='bandpass', fs=FS, output='sos')
    Rb = signal.sosfiltfilt(sos_r, W, axis=-1)
    pw = (Rb ** 2).mean(axis=(0, 2))
    rr = int(np.argmax(np.where(good, pw, -np.inf)))
    env = uniform_filter1d(np.abs(signal.hilbert(Rb[:, rr, :], axis=-1)), max(1, int(0.008 * FS)), axis=-1)
    med = float(np.median(env))
    mad = float(np.median(np.abs(env - med))) * 1.4826 + 1e-12
    z = (env - med) / mad
    half = int(half_s * FS)
    ev = []
    for i in range(N):
        pk, _ = signal.find_peaks(z[i], height=5.0, distance=half)
        if not len(pk):
            continue
        lab, _ = label(z[i] > 2.0)
        pk = pk[np.bincount(lab.ravel())[lab[pk]] >= int(0.015 * FS)]
        ev += [(i, int(p)) for p in pk if half <= p < T - half]
    if len(ev) < 5:
        return None, None, len(ev), rr
    sos_l = signal.butter(3, 50.0, btype='lowpass', fs=FS, output='sos')
    L = {i: signal.sosfiltfilt(sos_l, W[i], axis=-1) for i in sorted({i for i, _ in ev})}
    A = np.zeros((R, 2 * half + 1))
    for i, p in ev:
        seg = L[i][:, p - half:p + half + 1]
        A += seg - seg[:, :int(0.03 * FS)].mean(1, keepdims=True)
    A /= len(ev)
    return A[:, ::5], (np.arange(-half, half + 1) / FS)[::5], len(ev), rr


def compute(shard_dir, unit=None, depth=None):
    """Everything the evidence panels draw, as plain lists (JSON-ready)."""
    from sexton import cfg
    W = np.load(os.path.join(shard_dir, 'win_lfp.npy'), mmap_mode='r')
    rz = np.load(os.path.join(shard_dir, 'rows.npz'))
    depth = np.asarray(rz['depth_um'], float) if depth is None else depth
    bad = np.asarray(rz['bad'], bool)
    good = ~bad
    wz = np.load(os.path.join(shard_dir, 'windows.npz'))
    td = np.asarray(wz['theta_delta'], float)
    hi = np.flatnonzero(td >= np.quantile(td, 0.6))
    lo = np.flatnonzero(td <= np.quantile(td, 0.4))
    hi = hi[np.linspace(0, len(hi) - 1, min(len(hi), 64)).round().astype(int)]
    lo = lo[np.linspace(0, len(lo) - 1, min(len(lo), 64)).round().astype(int)]
    s = cfg.LFP_SCALE * 1e6
    Wh = np.asarray(W[hi], np.float32) * s
    Wl = np.asarray(W[lo], np.float32) * s
    out = {'depth_um': depth.tolist(), 'bad': bad.tolist(), 'n_walking': int(len(hi)), 'n_still': int(len(lo))}
    bh, bl = band_powers(Wh), band_powers(Wl)
    curves = {k: bh[k].mean(0) for k in ('theta', 'slow_gamma', 'mid_gamma', 'fast_gamma', 'hf')}
    curves['ripple'] = bl['ripple'].mean(0)
    curves['hf_still'] = bl['hf'].mean(0)
    fp = os.path.join(shard_dir, 'win_fast.npy')
    if os.path.exists(fp):
        F = np.load(fp, mmap_mode='r')
        curves['mua'] = np.asarray(F[:, 1], np.float32).mean(axis=(0, 2))
    th = np.where(good, curves['theta'], np.nan)
    rip = np.where(good, curves['ripple'], np.nan)
    i_th = int(np.nanargmax(th))
    ref = int(np.nanargmax(rip[:i_th])) if i_th >= 3 and np.isfinite(rip[:i_th]).any() else int(np.nanargmax(rip))
    ph, coh = theta_cross(Wh, ref)
    ok = np.isfinite(ph)
    ph_u = ph.copy()
    ph_u[ok] = np.degrees(np.unwrap(np.radians(ph[ok])))
    curves['theta_phase'] = ph_u
    curves['theta_coherence'] = coh
    for k, v in curves.items():
        v = np.asarray(v, float)
        if k in ('theta', 'slow_gamma', 'mid_gamma', 'fast_gamma', 'ripple', 'hf', 'hf_still', 'mua'):
            v = np.sqrt(np.maximum(v, 0))  # amplitude, as the theta review pages draw it
        v[bad] = np.nan
        curves[k] = [None if not np.isfinite(x) else round(float(x), 5) for x in v]
    out['curves'] = curves
    out['ref_row'] = ref
    out['theta_row'] = i_th
    pitch = float(np.median(np.diff(depth))) if len(depth) > 1 else 20.0
    sm = max(1.0, 40.0 / pitch)
    A, lags, n_tr = theta_cycle(Wh, i_th)
    excl = []
    if A is not None:
        excl = csd_outliers(A, depth, bad)
        cb = bad.copy()
        cb[excl] = True
        C = csd_map(A, depth, cb, smooth_rows=sm)
        out['theta_csd'] = {'lags_ms': (lags * 1e3).round(1).tolist(), 'csd': _round(C), 'lfp': _round(interp_bad(A, cb)),
                            'n_troughs': int(n_tr), 'trigger_row': i_th, 'excluded_rows': [int(x) for x in excl],
                            'scale': float(np.nanpercentile(np.abs(C), 99)) if np.isfinite(C).any() else 1.0}
    S, slags, n_ev, rr = sharp_wave(Wl, good) if len(Wl) >= 5 else (None, None, 0, None)
    if S is not None:
        cb = bad.copy()
        cb[excl] = True
        C = csd_map(S, depth, cb, smooth_rows=sm)
        out['sharp_wave'] = {'lags_ms': (slags * 1e3).round(1).tolist(), 'csd': _round(C), 'lfp': _round(interp_bad(S, cb)),
                             'n_events': int(n_ev), 'ripple_row': int(rr),
                             'scale': float(np.nanpercentile(np.abs(C), 99)) if np.isfinite(C).any() else 1.0}
    if unit is not None:
        out['landmarks'] = [{'key': k, 'text': LM_TEXT.get(k, k), 'row': int(r), 'depth_um': float(unit.depth[r])}
                            for k, r in sorted(unit.lm.items(), key=lambda kv: kv[1])]
    return out


def agreement(unit, P, depth, C):
    """Each physiological marker against the localization: where the marker says the layer feature is (marker depth +
    the literature offset), where the localization puts it (soft centre or soft border of the classes), the
    difference in units of the literature spread."""
    from sexton import anchors as A
    CI = {c: i for i, c in enumerate(C)}
    out = []
    for aid in A.ORDER:
        if aid not in getattr(unit, 'anchors', {}):
            continue
        key, kind, up, lo, off, sd = A.SPECS[aid]
        lm, w = unit.anchors[aid]
        upi = [CI[c] for c in up]
        pu = P[:, upi].sum(1)
        if kind == 'centre':
            if pu.sum() < 0.5:
                continue
            val = float((pu * depth).sum() / pu.sum())
            what = WHAT['centre'] % ' / '.join(_name(c) for c in up)
        else:
            pl = P[:, [CI[c] for c in lo]].sum(1)
            wgt = pu[:-1] * pl[1:]
            if wgt.sum() < 0.05:
                continue
            mid = 0.5 * (depth[:-1] + depth[1:])
            val = float((wgt * mid).sum() / wgt.sum())
            what = WHAT['border'] % (' / '.join(_name(c) for c in up), ' / '.join(_name(c) for c in lo))
        expect = lm + off
        z = (val - expect) / sd
        verdict = 'agrees' if abs(z) <= 1 else ('close' if abs(z) <= 2 else 'disagrees')
        out.append({'anchor': aid, 'marker': LM_TEXT.get(key, key), 'marker_um': round(float(lm), 1),
                    'offset_um': off, 'spread_um': sd, 'expected_um': round(float(expect), 1), 'what': what,
                    'model_um': round(val, 1), 'diff_um': round(val - expect, 1), 'z': round(float(z), 2),
                    'verdict': verdict, 'weight': round(float(w), 2),
                    'in_training_loss': aid in ('A01', 'A03', 'A04')})
    return out


def _name(c):
    from .localize import CLASS_LONG
    return CLASS_LONG.get(c, c)


def _round(M, nd=4):
    M = np.asarray(M, float)
    return [[None if not np.isfinite(x) else round(float(x), nd) for x in row] for row in M]


def ds_reading(shard_dir, depth, bad):
    """Dentate spikes read window by window (v3/sexton/dsblades.py, the lab's curated DS1/DS2 work automated): the
    DS-triggered CSD, whether the probe reached the lower blade, DS1/DS2 counts, and the rows it claims."""
    from sexton import dsblades as DSB
    with open(os.path.join(shard_dir, 'meta.json')) as f:
        meta = json.load(f)
    lfp = np.load(os.path.join(shard_dir, 'win_lfp.npy'), mmap_mode='r')
    scale = float(meta.get('lfp_scale_v', 2.5e-7)) * 1e6
    fp = os.path.join(shard_dir, 'win_fast.npy')
    fast = np.load(fp, mmap_mode='r') if os.path.exists(fp) else None
    w = np.load(os.path.join(shard_dir, 'windows.npz'))
    fmap = {int(x): j for j, x in enumerate(w['fast_index'])} if fast is not None else {}
    acc = DSB.DSAccumulator(depth, bad)
    for i in range(lfp.shape[0]):
        acc.add(lfp[i].astype(float) * scale, fast[fmap[i], 1].astype(float) if i in fmap else None,
                t0=float(w['t_source_s'][i]) if 't_source_s' in w.files else None)
    s = acc.summary()
    pitch = float(np.median(np.diff(depth))) if len(depth) > 1 else 20.0
    s['zones'] = DSB.zones(s, len(depth), pitch)
    return s


def ds_text(s, rows):
    """One plain sentence on the dentate-spike reading."""
    if not s.get('ok'):
        return 'Dentate spikes: %s (%.0f s read).' % (s.get('why') or 'none found', s.get('seconds', 0))
    ch = lambda i: rows[i]['channel'] if i is not None and 0 <= i < len(rows) else None  # noqa: E731
    # the DS1/DS2 split is left out of the sentence: on the 7 PTEN controls it does not reproduce the curated split
    # (v3/LAB_TRACK.md); the panel shows it as tentative
    t = '%d dentate-spike-shaped events in %.0f s' % (s['n_events'], s['seconds'])
    if s.get('two_blades'):
        t += ('. Their CSD has a sink above the source and one below it (contacts %s and %s), as when the probe goes '
              'through the dentate and out the lower blade. Not yet a proof of a lower blade: on our 24 curated WT this '
              'reading said "both" on every recording it read, including 10 that Sextant stops above the lower blade'
              % (ch(s['sink_up']), ch(s['sink_lo'])))
    elif s.get('sink_up') is not None:
        t += '. One sink, above the source (contact %s): the upper blade only' % ch(s['sink_up'])
    else:
        t += '. Only a sink below the source: read as no claim'
    return t + '.'
