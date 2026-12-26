# -*- coding: utf-8 -*-
"""Physiological landmarks per 40 um bin (Sexton Global v2).

v1 learned regions from generic spectra, correlations and spike-band power. v2 adds detectors for the events and
cell types that experimenters use to tell where a probe is (literature/LANDMARKS.md lists each landmark with its
references). Two groups, both on v1's bin grid (same rows, same bin centres):

LF landmarks (from 6 windows of 30 s of the LF band; events seen on most of the shank at once are artifacts and
are dropped; rates are per minute, as log10(1 + rate)):
  lm_rip_rate   ripples: 130-230 Hz envelope of the local signal > 6 robust SD (edges 2.5), 20-250 ms
                                                                                         (CA1 pyramidale)
  lm_rip_kurt   kurtosis of that envelope (brief bursts, not a steady hum)               (CA1; low in CB, whose
                fast oscillation is sustained)
  lm_sw_trig    1-30 Hz LFP at each bin at the ripples of the shank's best ripple bin, in SD     (sharp wave:
                negative in radiatum, the reversal marks pyramidale)
  lm_sw_csd     the same in CSD, in SD of each bin's own CSD                                     (radiatum sink)
  lm_pos_rate   large brief positive LFP transients (1-100 Hz, > 5 robust SD, half width 3-30 ms)  (dentate spikes,
                hilus)
  lm_neg_rate   the same, negative                                         (DS seen from the molecular layer)
  lm_ds_trig    1-100 Hz LFP at each bin at the positive transients of the best bin, in SD     (DS reversal)
  lm_ds_csd     the same in CSD                                            (DS1 sink in the OML, DS2 in the MML)
  lm_spin_rate  9-16 Hz bursts of the local signal (0.4-3 s, > 4 robust SD, edges 2)    (thalamus, reticular
                nucleus, cortex)
  lm_pac_theta  theta (5-10 Hz) phase to 30-90 Hz amplitude coupling, log10 Tort modulation index (HPF, EC, BLA)
  lm_pac_resp   1-4 Hz phase to 40-90 Hz amplitude coupling                          (olfactory bulb, piriform;
                breathing)
  lm_gam_kurt   kurtosis of the 40-95 Hz envelope of the local signal                (gamma bursts: OLF, BLA)
  lm_beta_kurt  kurtosis of the 15-35 Hz envelope                                    (OLF beta, STR beta)
  lm_skew_raw   skewness of the 1-40 Hz LFP (raw); lm_skew_loc of the local signal    (DS +, sharp waves -)
  lm_lowpk_f    frequency of the largest f x P(f) peak, 1.5-12 Hz, local signal      (breathing 2-5 Hz, theta 6-9)
  lm_lowpk_q    its prominence, log10(peak / median of f x P(f) over 1-20 Hz)
Unit landmarks (from each source's published spike sort, units within 60 um of the bin centre; good units only;
spike times from 300 to 1,200 s of the session):
  lm_u_n        log(1 + number of good units)                                    (cell layers vs tracts, VS)
  lm_u_rate     median log10 firing rate                     (PAL, SNr, CB nuclei and Purkinje high; STR low)
  lm_u_fast     share above 20 Hz;  lm_u_slow share below 1 Hz
  lm_u_width    median trough-to-peak (ms);  lm_u_narrow share under 0.4 ms (fast-spiking interneurons, Purkinje)
  lm_u_amp      median log10 amplitude (uV)
  lm_u_cv2      median CV2 (local irregularity; regular pacemakers low: SNr, VN, DA, LC, Purkinje)
  lm_u_burst    median share of ISIs under 6 ms (CA pyramidal complex spikes, thalamic bursts)
  lm_u_lts      median low-threshold burst index: spikes opening a burst (ISI <= 4 ms after >= 100 ms of
                silence) per spike, log10(1e-3 + x)                              (thalamus, Lu et al. 1992)
  lm_u_theta    median theta rhythmicity of the autocorrelogram (peak 100-150 ms vs trough 50-80 ms)
                                                                       (medial septum, HPF interneurons, SuM, MM)
  lm_u_regfast  share of units above 20 Hz with CV2 under 0.5                (GPe, SNr, vestibular nuclei, DCN)
  lm_u_resp     median slow rhythmicity of the autocorrelogram (peak 200-400 ms vs trough 80-150 ms: 2.5-5 Hz,
                breathing in head-fixed mice)                    (breathing-locked brainstem and olfactory units)
Missing values are NaN (no LF band, no sort, or no units near the bin for the per-unit medians).
"""
from fractions import Fraction

import numpy as np
from scipy import signal, stats
from scipy.fft import next_fast_len
from scipy.ndimage import uniform_filter1d

from .feats import _neighbour_mats, window_starts

LM_LF = ['lm_rip_rate', 'lm_rip_kurt', 'lm_sw_trig', 'lm_sw_csd', 'lm_pos_rate', 'lm_neg_rate', 'lm_ds_trig',
         'lm_ds_csd', 'lm_spin_rate', 'lm_pac_theta', 'lm_pac_resp', 'lm_gam_kurt', 'lm_beta_kurt', 'lm_skew_raw',
         'lm_skew_loc', 'lm_lowpk_f', 'lm_lowpk_q']
LM_U = ['lm_u_n', 'lm_u_rate', 'lm_u_fast', 'lm_u_slow', 'lm_u_width', 'lm_u_narrow', 'lm_u_amp', 'lm_u_cv2',
        'lm_u_burst', 'lm_u_lts', 'lm_u_theta', 'lm_u_regfast', 'lm_u_resp']
LM_NAMES = LM_LF + LM_U
LM_K = 6            # LF windows
LM_WIN_S = 30.0     # seconds each
FS_LO = 500.0       # rate for everything under 100 Hz
UNIT_T0, UNIT_DUR = 300.0, 900.0
UNIT_NEAR_UM = 60.0


# ------------------------------------------------------------------ helpers
def _sos(fs, lo, hi, order=3):
    hi = min(hi, 0.45 * fs)
    if hi <= lo * 1.1:
        return None
    return signal.butter(order, [lo, hi], btype='band', fs=fs, output='sos')


def _band(X, fs, lo, hi):
    s = _sos(fs, lo, hi)
    return None if s is None else signal.sosfiltfilt(s, X, axis=1)


def _env(Y, fs, smooth_ms):
    n = Y.shape[1]
    E = np.abs(signal.hilbert(Y, N=next_fast_len(n), axis=1)[:, :n])
    k = max(1, int(round(smooth_ms * 1e-3 * fs)))
    return uniform_filter1d(E, k, axis=1) if k > 1 else E


def _rz(E):
    """Robust z-score per row (median, MAD)."""
    med = np.median(E, 1, keepdims=True)
    mad = np.median(np.abs(E - med), 1, keepdims=True) / 0.6745
    return (E - med) / np.maximum(mad, 1e-12)


def _runs(above):
    """(start, stop) index pairs of True runs in a 1-D boolean array."""
    d = np.diff(np.concatenate([[0], above.astype(np.int8), [0]]))
    return np.flatnonzero(d == 1), np.flatnonzero(d == -1)


def _events(Z, fs, lo_z, hi_z, min_s, max_s):
    """Per row: peak sample of each run above lo_z that reaches hi_z and lasts min_s to max_s."""
    out = []
    for r in range(Z.shape[0]):
        a, b = _runs(Z[r] > lo_z)
        dur = (b - a) / fs
        ev = []
        for s0, s1, d in zip(a, b, dur):
            if d < min_s or d > max_s:
                continue
            seg = Z[r, s0:s1]
            k = int(np.argmax(seg))
            if seg[k] >= hi_z:
                ev.append(s0 + k)
        out.append(np.array(ev, np.int64))
    return out


def _drop_global(ev, n_samp, fs, frac=0.5, min_rows=20, tol_s=0.010):
    """Remove events that occur on more than max(min_rows, frac x rows) rows within +-tol_s (artifacts, licks,
    chewing, movement: a real ripple or dentate spike is local to a few hundred um)."""
    n = len(ev)
    if n == 0:
        return ev
    step = max(1, int(round(tol_s * fs)))
    nslot = n_samp // step + 2
    cnt = np.zeros(nslot, np.int32)
    for e in ev:
        if len(e):
            s = np.unique(e // step)
            cnt[s] += 1
    c3 = cnt + np.concatenate([[0], cnt[:-1]]) + np.concatenate([cnt[1:], [0]])
    lim = max(min_rows, int(frac * n))
    return [e[c3[e // step] <= lim] if len(e) else e for e in ev]


def _peaks(Z, fs, height, wmin_s, wmax_s, dist_s):
    out = []
    for r in range(Z.shape[0]):
        p, _ = signal.find_peaks(Z[r], height=height, width=(wmin_s * fs, wmax_s * fs), rel_height=0.5,
                                 distance=max(1, int(dist_s * fs)))
        out.append(p.astype(np.int64))
    return out


def _tort_mi(phase, amp, nb=18):
    """Tort et al. 2010 modulation index per row."""
    edges = np.linspace(-np.pi, np.pi, nb + 1)
    idx = np.clip(np.digitize(phase, edges) - 1, 0, nb - 1)
    R = phase.shape[0]
    M = np.zeros((R, nb))
    for k in range(nb):
        m = idx == k
        s = (amp * m).sum(1)
        c = m.sum(1)
        M[:, k] = s / np.maximum(c, 1)
    P = M / np.maximum(M.sum(1, keepdims=True), 1e-30)
    H = -(P * np.log(np.maximum(P, 1e-30))).sum(1)
    return (np.log(nb) - H) / np.log(nb)


def _to_lo(X, fs):
    """Resample rows to ~500 Hz (polyphase; anti-aliased)."""
    fr = Fraction(int(round(FS_LO)), int(round(fs))).limit_denominator(64)
    if fr.numerator == fr.denominator:
        return X, fs
    Y = signal.resample_poly(X, fr.numerator, fr.denominator, axis=1)
    return Y, fs * fr.numerator / fr.denominator


def _trig(X, ev_t, fs, half_s, sd):
    """Mean of X (rows x samples) over +-half_s around each event sample, per row, divided by sd per row."""
    h = max(1, int(round(half_s * fs)))
    n = X.shape[1]
    acc = np.zeros(X.shape[0])
    k = 0
    for t in ev_t:
        if t - h < 0 or t + h + 1 > n:
            continue
        acc += X[:, t - h:t + h + 1].mean(1)
        k += 1
    if k == 0:
        return None
    return acc / k / np.maximum(sd, 1e-20)


# ------------------------------------------------------------------ LF landmarks
def lf_landmarks(reader, unit, centre, members, log=print, k=LM_K, win_s=LM_WIN_S):
    fs = float(reader.fs)
    n = len(centre)
    out = np.full((n, len(LM_LF)), np.nan, np.float32)
    starts = window_starts(int(reader.n_samples), fs, unit.get('usable', [0, 1]), unit.get('edge_s', 0.0), k, win_s)
    if not starts:
        return out, {}
    L, loc_ok, C, csd_ok, _ = _neighbour_mats(centre)
    tot_min = 0.0
    n_rip = np.zeros(n)
    n_pos = np.zeros(n)
    n_neg = np.zeros(n)
    n_spin = np.zeros(n)
    acc = {nm: [] for nm in ('rip_kurt', 'pac_theta', 'pac_resp', 'gam_kurt', 'beta_kurt', 'skew_raw', 'skew_loc')}
    keep = []          # per window: raw 1-30 Hz, raw 1-100 Hz (low rate), events, for the triggered profiles
    Psum, f_w = None, None
    nw = 0
    for s0 in starts:
        try:
            R = np.asarray(reader.read(s0, s0 + int(win_s * fs)), np.float64)
        except Exception as e:  # noqa: BLE001
            log('LF landmark window failed', s0, type(e).__name__, str(e)[:200])
            continue
        if R.shape[1] < int(5 * fs):
            continue
        Xb = np.stack([R[m].mean(0) for m in members], 0)
        Xb -= Xb.mean(1, keepdims=True)
        Xl = L @ Xb
        T = Xb.shape[1]
        mins = T / fs / 60.0
        # ripples on the local signal at the native rate
        if fs >= 2.2 * 230:
            Yr = _band(Xl, fs, 130.0, 230.0)
            Er = _env(Yr, fs, 4.0)
            ev = _events(_rz(Er), fs, 2.5, 6.0, 0.020, 0.25)
            ev = _drop_global(ev, T, fs)
            ev = [e if loc_ok[i] else np.zeros(0, np.int64) for i, e in enumerate(ev)]
            n_rip += np.array([len(e) for e in ev])
            kr = stats.kurtosis(Er, axis=1)
            kr[~loc_ok] = np.nan
            acc['rip_kurt'].append(kr)
            rip_ev = ev
        else:
            rip_ev = None
        # everything else at ~500 Hz
        Xlo, fl = _to_lo(Xb, fs)
        Xllo = L @ Xlo
        X30 = _band(Xlo, fl, 1.0, 30.0)
        X100 = _band(Xlo, fl, 1.0, 100.0)
        Z = _rz(X100)
        pos = _drop_global(_peaks(Z, fl, 5.0, 0.003, 0.030, 0.10), Z.shape[1], fl)
        neg = _drop_global(_peaks(-Z, fl, 5.0, 0.003, 0.030, 0.10), Z.shape[1], fl)
        n_pos += np.array([len(e) for e in pos])
        n_neg += np.array([len(e) for e in neg])
        Ys = _band(Xllo, fl, 9.0, 16.0)
        Es = _env(Ys, fl, 100.0)
        sp = _events(_rz(Es), fl, 2.0, 4.0, 0.4, 3.0)
        n_spin += np.array([len(e) if loc_ok[i] else 0 for i, e in enumerate(sp)])
        th = _band(Xllo, fl, 5.0, 10.0)
        ga = _band(Xllo, fl, 30.0, 90.0)
        rs = _band(Xllo, fl, 1.0, 4.0)
        gb = _band(Xllo, fl, 40.0, 90.0)
        ph_t = np.angle(signal.hilbert(th, axis=1))
        am_g = np.abs(signal.hilbert(ga, axis=1))
        ph_r = np.angle(signal.hilbert(rs, axis=1))
        am_b = np.abs(signal.hilbert(gb, axis=1))
        v = np.log10(_tort_mi(ph_t, am_g) + 1e-6)
        v[~loc_ok] = np.nan
        acc['pac_theta'].append(v)
        v = np.log10(_tort_mi(ph_r, am_b) + 1e-6)
        v[~loc_ok] = np.nan
        acc['pac_resp'].append(v)
        v = stats.kurtosis(_env(_band(Xllo, fl, 40.0, 95.0), fl, 10.0), axis=1)
        v[~loc_ok] = np.nan
        acc['gam_kurt'].append(v)
        v = stats.kurtosis(_env(_band(Xllo, fl, 15.0, 35.0), fl, 25.0), axis=1)
        v[~loc_ok] = np.nan
        acc['beta_kurt'].append(v)
        x40 = _band(Xlo, fl, 1.0, 40.0)
        acc['skew_raw'].append(stats.skew(x40, axis=1))
        v = stats.skew(L @ x40, axis=1)
        v[~loc_ok] = np.nan
        acc['skew_loc'].append(v)
        f_w, p = signal.welch(Xllo, fs=fl, nperseg=int(4 * fl), noverlap=int(2 * fl), axis=1)
        Psum = p if Psum is None else Psum + p
        # what the triggered profiles need (events mapped to the low rate)
        ratio = fl / fs
        keep.append({'x30': X30, 'x100': X100, 'fl': fl,
                     'rip': None if rip_ev is None else [np.round(e * ratio).astype(np.int64) for e in rip_ev],
                     'pos': pos})
        tot_min += mins
        nw += 1
    if not nw:
        return out, {}
    info = {'lm_windows': nw, 'lm_minutes': round(tot_min, 2)}
    col = {nm: i for i, nm in enumerate(LM_LF)}
    if keep[0]['rip'] is not None:
        out[:, col['lm_rip_rate']] = np.where(loc_ok, np.log10(1.0 + n_rip / tot_min), np.nan)
        out[:, col['lm_rip_kurt']] = np.nanmean(np.stack(acc['rip_kurt']), 0)
    out[:, col['lm_pos_rate']] = np.log10(1.0 + n_pos / tot_min)
    out[:, col['lm_neg_rate']] = np.log10(1.0 + n_neg / tot_min)
    out[:, col['lm_spin_rate']] = np.where(loc_ok, np.log10(1.0 + n_spin / tot_min), np.nan)
    for nm in ('pac_theta', 'pac_resp', 'gam_kurt', 'beta_kurt', 'skew_raw', 'skew_loc'):
        out[:, col['lm_' + nm]] = np.nanmean(np.stack(acc[nm]), 0)
    if Psum is not None:
        fP = (Psum / nw) * f_w[None, :]
        m = (f_w >= 1.5) & (f_w <= 12.0)
        mb = (f_w >= 1.0) & (f_w <= 20.0)
        j = np.argmax(fP[:, m], 1)
        out[:, col['lm_lowpk_f']] = f_w[m][j]
        out[:, col['lm_lowpk_q']] = np.log10(np.maximum(fP[:, m].max(1), 1e-30) /
                                             np.maximum(np.median(fP[:, mb], 1), 1e-30))
        lp = ~loc_ok
        out[lp, col['lm_lowpk_f']] = np.nan
        out[lp, col['lm_lowpk_q']] = np.nan
    # triggered profiles at the best bin's events (sharp wave at ripples, DS reversal at positive transients)
    for kind, rate, sig_key, half, cn, cc in (('rip', n_rip, 'x30', 0.015, 'lm_sw_trig', 'lm_sw_csd'),
                                             ('pos', n_pos, 'x100', 0.005, 'lm_ds_trig', 'lm_ds_csd')):
        if kind == 'rip' and keep[0]['rip'] is None:
            continue
        b = int(np.argmax(rate))
        if rate[b] < max(10, tot_min * 2.0):     # at least 2 per minute and 10 events
            continue
        accp, accc, wts = np.zeros(n), np.zeros(n), 0
        for w in keep:
            X = w[sig_key]
            ev = w[kind][b]
            if not len(ev):
                continue
            sd = X.std(1)
            CX = C @ X
            sdc = CX.std(1)
            tp = _trig(X, ev, w['fl'], half, sd)
            tc = _trig(CX, ev, w['fl'], half, sdc)
            if tp is None:
                continue
            accp += tp * len(ev)
            accc += np.where(csd_ok, tc, 0.0) * len(ev)
            wts += len(ev)
        if wts:
            out[:, col[cn]] = accp / wts
            out[:, col[cc]] = np.where(csd_ok, accc / wts, np.nan)
            info['%s_best_bin' % kind] = b
            info['%s_events' % kind] = int(wts)
    return out, info


# ------------------------------------------------------------------ unit landmarks
def unit_stats(t):
    """ISI statistics of one spike train (seconds, sorted): cv2, burst share, LTS index, theta index, slow-rhythm
    index."""
    n = len(t)
    if n < 20:
        return np.nan, np.nan, np.nan, np.nan, np.nan
    isi = np.diff(t)
    isi = isi[isi > 0]
    if len(isi) < 10:
        return np.nan, np.nan, np.nan, np.nan, np.nan
    cv2 = float(np.mean(2.0 * np.abs(np.diff(isi)) / (isi[1:] + isi[:-1])))
    burst = float(np.mean(isi < 0.006))
    lts = float(np.sum((isi[:-1] >= 0.100) & (isi[1:] <= 0.004)) / n)
    # autocorrelogram counts in 5 ms bins out to 400 ms, by sorted search (no pair loops)
    edges = np.arange(0.0, 0.4001, 0.005)
    tt = t[: min(n, 60000)]
    cum = np.array([np.sum(np.searchsorted(tt, tt + e, side='right') - np.arange(len(tt)) - 1) for e in edges],
                   float)
    acg = np.diff(cum)
    ctr = 0.5 * (edges[1:] + edges[:-1])
    pk = acg[(ctr >= 0.100) & (ctr <= 0.150)].mean()
    tr = acg[(ctr >= 0.050) & (ctr <= 0.080)].mean()
    theta = float((pk - tr) / (pk + tr)) if (pk + tr) > 0 and acg.sum() >= 50 else np.nan
    pk2 = acg[(ctr >= 0.200) & (ctr <= 0.400)].mean()
    tr2 = acg[(ctr >= 0.080) & (ctr <= 0.150)].mean()
    resp = float((pk2 - tr2) / (pk2 + tr2)) if (pk2 + tr2) > 0 and acg.sum() >= 50 else np.nan
    return cv2, burst, lts, theta, resp


def unit_landmarks(U, centre):
    """U: dict with y (um, rows frame), good, rate, width_ms, amp_uv, trains (list per unit or None), dur."""
    n = len(centre)
    out = np.full((n, len(LM_U)), np.nan, np.float32)
    if U is None:
        return out, {}
    y = np.asarray(U['y'], float)
    good = np.asarray(U['good'], bool) & np.isfinite(y)
    rate = np.asarray(U['rate'], float)
    width = np.asarray(U['width_ms'], float)
    amp = np.asarray(U['amp_uv'], float)
    trains = U.get('trains')
    S = np.full((len(y), 5), np.nan)
    if trains is not None:
        for i in np.flatnonzero(good):
            if trains[i] is not None:
                S[i] = unit_stats(np.asarray(trains[i], float))
    col = {nm: i for i, nm in enumerate(LM_U)}
    gi = np.flatnonzero(good)
    for b in range(n):
        m = gi[np.abs(y[gi] - centre[b]) <= UNIT_NEAR_UM]
        out[b, col['lm_u_n']] = np.log1p(len(m))
        if not len(m):
            continue
        r = rate[m]
        rf = r[np.isfinite(r)]
        if len(rf):
            out[b, col['lm_u_rate']] = np.median(np.log10(np.maximum(rf, 1e-3)))
            out[b, col['lm_u_fast']] = np.mean(rf > 20.0)
            out[b, col['lm_u_slow']] = np.mean(rf < 1.0)
        w = width[m]
        w = w[np.isfinite(w)]
        if len(w):
            out[b, col['lm_u_width']] = np.median(w)
            out[b, col['lm_u_narrow']] = np.mean(w < 0.4)
        a = amp[m]
        a = a[np.isfinite(a) & (a > 0)]
        if len(a):
            out[b, col['lm_u_amp']] = np.median(np.log10(a))
        s = S[m]
        for j, nm in enumerate(('lm_u_cv2', 'lm_u_burst', 'lm_u_lts', 'lm_u_theta', 'lm_u_resp')):
            v = s[:, j]
            v = v[np.isfinite(v)]
            if len(v):
                out[b, col[nm]] = np.median(np.log10(1e-3 + v)) if nm == 'lm_u_lts' else np.median(v)
        ok = np.isfinite(s[:, 0]) & np.isfinite(r)
        if ok.any():
            out[b, col['lm_u_regfast']] = np.mean((r[ok] > 20.0) & (s[ok, 0] < 0.5))
    info = {'units_good': int(good.sum()), 'units_all': int(len(y)),
            'units_with_trains': int(np.isfinite(S[:, 0]).sum())}
    return out, info
