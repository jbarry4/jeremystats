# -*- coding: utf-8 -*-
"""Theta review, step 1 (on the VACC): for each lab, a few development probes with about 15 s of walking theta,
the depth curves StrataScope's proposals read, and Sexton's held-out calls (2026-12-15, the user's comment on
the overnight deck: "for each lab find representative instances of 15 secs of theta ... see how StrataScope's
AI assistance would label the layers ... run em by me").

    python -I tools/theta_review_extract.py [--per-lab 3] [--out <store>/theta_review]

Only mice that are development mice of a five-fold run (so never a frozen test mouse, and Sexton's call on
them is held out: the fold's model never trained on that mouse). No behavior is read: walking theta is guessed
from the theta/delta ratio of each 2 s window, as the shards were built (the user: "its okay if u guess").
Each probe also gets theta-cycle averages (4-12 Hz and 2-30 Hz) on the troughs of its strongest-theta row, over
every high-theta window, for the theta CSD the user asked for (12-15: "not the raw theta traces. A theta CSD").
Writes one .npz per probe and index.json; tools/theta_review_figs.py draws them on the PC.
"""
import argparse
import json
import os
import sys

import numpy as np
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from sexton import cfg, data as D  # noqa: E402
import compare_runs as CR  # noqa: E402

LABS = ['shuman_000638', 'aeryjones2021_000165', 'allen_vc_raw', 'ibl']
RUNS = {'cand': 'r4_LancRed_f', 'plain': 'r4_L_both_f'}
# StrataScope's bands (_Jarvis/app/backend/stratasteps.py BANDS)
BANDS = {'delta': (1.0, 4.0), 'theta': (6.0, 10.0), 'slow_gamma': (25.0, 45.0), 'mid_gamma': (60.0, 100.0),
         'fast_gamma': (100.0, 150.0), 'ripple': (120.0, 180.0)}
SHOW_S = 15.0
FS = cfg.FS


def dev_calls():
    """{(source, unit): {'fold': k, 'cand': pred, 'plain': pred}} from each fold's last evaluation."""
    out = {}
    for key, stem in RUNS.items():
        for k in range(5):
            last, _ = CR.last_eval(os.path.join(cfg.ROOT, 'runs', '%s%d' % (stem, k)))
            if last is None:
                continue
            for r in last.get('units', []):
                d = out.setdefault((r['source'], r['unit']), {'fold': k})
                d[key] = r['pred']
                d['like_ours'] = r.get('like_ours')
                d['pitch_um'] = r.get('pitch_um')
    return out


def band_powers(W):
    """W: (n_win, R, T) volts -> {band: (n_win, R)} Welch power."""
    f, p = signal.welch(W, fs=FS, nperseg=int(FS), axis=-1)
    return {b: p[..., (f >= lo) & (f < hi)].mean(-1) for b, (lo, hi) in BANDS.items()}


def theta_cross(W, ref):
    """Theta-band cross spectrum of every row with the reference row, over windows: phase (deg) and coherence."""
    f, _t, Z = signal.stft(W, fs=FS, nperseg=int(FS), noverlap=int(FS) // 2, axis=-1)
    m = (f >= BANDS['theta'][0]) & (f < BANDS['theta'][1])
    Z = Z[:, :, m, :]                                  # (n_win, R, F, frames)
    zr = Z[:, ref][:, None]
    S = (Z * np.conj(zr)).sum(axis=(0, 2, 3))
    P = (np.abs(Z) ** 2).sum(axis=(0, 2, 3))
    coh = np.abs(S) ** 2 / (P * P[ref] + 1e-30)
    return np.degrees(np.angle(S)), np.sqrt(np.clip(coh, 0, 1))


def theta_cycle_average(W, trig_row, half_s=0.25, band=(4.0, 12.0), bb=(2.0, 30.0), edge_s=0.3):
    """Theta-cycle averages for the theta CSD (the user, 2026-12-15: "not the raw theta traces. A theta CSD
    please"): every row's LFP averaged on the theta troughs of trig_row, over windows W (n_win, R, T) in uV.
    Two versions on the same troughs: the 4-12 Hz band (Jarvis's theta CSD band) and 2-30 Hz (keeps the
    theta wave's shape). Troughs within edge_s of a window's ends are skipped (filter edges), and so are
    shallow ones (less than half the window's median trough depth). Returns (avg_band (R, L), avg_bb (R, L),
    lags_s (L,), n_troughs), sampled at FS / 5 = 250 Hz."""
    sos = signal.butter(3, band, btype='bandpass', fs=FS, output='sos')
    sos_bb = signal.butter(3, bb, btype='bandpass', fs=FS, output='sos')
    Xt = signal.sosfiltfilt(sos, W, axis=-1)
    Xb = signal.sosfiltfilt(sos_bb, W, axis=-1)
    T = W.shape[-1]
    h = int(round(half_s * FS))
    e = int(round(edge_s * FS))
    acc = np.zeros((W.shape[1], 2 * h + 1))
    acc_bb = np.zeros_like(acc)
    n = 0
    for i in range(len(W)):
        x = Xt[i, trig_row]
        pk, pr = signal.find_peaks(-x, distance=int(FS / 12.0))
        if not len(pk):
            continue
        depth_ = -x[pk]
        ok = depth_ >= 0.5 * np.median(depth_)
        for p in pk[ok]:
            if p - h < e or p + h >= T - e:
                continue
            acc += Xt[i, :, p - h:p + h + 1]
            acc_bb += Xb[i, :, p - h:p + h + 1]
            n += 1
    if n == 0:
        return None, None, None, 0
    lags = np.arange(-h, h + 1) / FS
    return (acc / n)[:, ::5].astype(np.float32), (acc_bb / n)[:, ::5].astype(np.float32), lags[::5], n


def chains(starts, seg_t):
    """Runs of windows whose starts are at most one window apart (stitchable into one trace)."""
    out, cur = [], [0]
    for i in range(1, len(starts)):
        if starts[i] - starts[cur[-1]] <= cfg.WIN_N and abs((seg_t[i] - seg_t[cur[-1]]) -
                                                           (starts[i] - starts[cur[-1]]) / FS) < 0.05:
            cur.append(i)
        else:
            out.append(cur)
            cur = [i]
    out.append(cur)
    return out


def stitch(Wv, starts, idx):
    """One continuous trace (R, n) from overlapping windows idx (sorted)."""
    a = starts[idx[0]]
    n = starts[idx[-1]] + cfg.WIN_N - a
    X = np.zeros((Wv.shape[1], n), np.float32)
    for i in idx:
        o = starts[i] - a
        X[:, o:o + cfg.WIN_N] = Wv[i]
    return X


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--per-lab', type=int, default=3)
    ap.add_argument('--out', default=os.path.join(cfg.ROOT, 'theta_review'))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    calls = dev_calls()
    index = {(r['source'], r['unit']): r for r in D.build_index()}
    picked = []
    for lab in LABS:
        cands = []
        for (src, unit), c in calls.items():
            if src != lab or 'cand' not in c or (src, unit) not in index:
                continue
            if not c.get('like_ours') or (c.get('pitch_um') or 99) > 55:
                continue  # probes that hold both CA1 pyramidale and the granule layer, fine pitch
            rec = index[(src, unit)]
            if not rec.get('lfp'):
                continue
            try:
                w = np.load(os.path.join(rec['dir'], 'windows.npz'))
            except OSError:
                continue
            td = np.asarray(w['theta_delta'], float)
            cands.append((float(np.sort(td)[-20:].mean()), unit, rec))
        cands.sort(key=lambda t: -t[0])
        mice = set()
        n = 0
        for score, unit, rec in cands:
            mouse = str(rec.get('subject') or rec.get('mouse') or unit.split('_')[0])
            if mouse in mice:
                continue
            mice.add(mouse)
            picked.append((lab, unit, rec, mouse))
            n += 1
            if n == a.per_lab:
                break
        print(lab, 'candidates', len(cands), 'picked', n, flush=True)
    summary = []
    for lab, unit, rec, mouse in picked:
        u = D.Unit(rec, purpose='score')
        d = rec['dir']
        w = np.load(os.path.join(d, 'windows.npz'))
        starts = np.asarray(w['start_pack'], np.int64)
        tsrc = np.asarray(w['t_source_s'], float)
        td = np.asarray(w['theta_delta'], float)
        Wv = np.asarray(u.lfp, np.float32) * cfg.LFP_SCALE * 1e6    # microvolts
        R = Wv.shape[1]
        bad = np.asarray(u.bad, bool)
        hi = td >= np.quantile(td, 0.6)
        lo = td <= np.quantile(td, 0.4)
        bp_hi = band_powers(Wv[hi])
        bp_lo = band_powers(Wv[lo])
        curves = {k: bp_hi[k].mean(0) for k in ('theta', 'slow_gamma', 'mid_gamma', 'fast_gamma')}
        curves['ripple'] = bp_lo['ripple'].mean(0)
        # multiunit: the 600-6,000 Hz envelope where the source has a fast band, else the shard's row value
        mua = np.full(R, np.nan)
        if u.fast is not None:
            mua = np.asarray(u.fast[:, 1], np.float32).mean(axis=(0, 2))
        else:
            rz = np.load(os.path.join(d, 'rows.npz'))
            mua = np.asarray(rz['mua'], float) if 'mua' in rz.files else mua
        curves['mua'] = mua
        # theta phase against the CA1 pyramidale guess (ripple maximum above the theta maximum, as StrataScope)
        rip = np.where(bad, np.nan, curves['ripple'])
        th = np.where(bad, np.nan, curves['theta'])
        i_th = int(np.nanargmax(th))
        ref = int(np.nanargmax(rip[:i_th])) if i_th >= 3 and np.isfinite(rip[:i_th]).any() else int(np.nanargmax(rip))
        ph, coh = theta_cross(Wv[hi], ref)
        curves['theta_phase'] = ph
        curves['theta_coherence'] = coh
        # the theta CSD: cycle averages on the troughs of the strongest-theta row (best signal; near the fissure)
        tavg, tavg_bb, tlags, n_tr = theta_cycle_average(Wv[hi], i_th)
        extra = {}
        if tavg is not None:
            extra = {'theta_avg': tavg, 'theta_avg_bb': tavg_bb, 'theta_avg_lags_s': tlags.astype(np.float32),
                     'theta_avg_n': n_tr, 'theta_trig_row': i_th, 'theta_avg_windows': int(hi.sum())}
        # the display: the stitchable run of windows with the most theta, at least 15 s where one exists
        order = np.argsort(starts)
        st, ts, tdd = starts[order], tsrc[order], td[order]
        best, best_s = None, -1.0
        for ch in chains(st, ts):
            span = (st[ch[-1]] + cfg.WIN_N - st[ch[0]]) / FS
            if span < SHOW_S:
                continue
            # slide a 15 s piece along the run; score = mean theta/delta of the windows inside it
            for j in range(len(ch)):
                k = j
                while k < len(ch) and (st[ch[k]] + cfg.WIN_N - st[ch[j]]) / FS < SHOW_S:
                    k += 1
                if k >= len(ch):
                    break
                s = float(tdd[ch[j:k + 1]].mean())
                if s > best_s:
                    best, best_s = ch[j:k + 1], s
        contiguous = best is not None
        if contiguous:
            X = stitch(Wv[order], st, best)[:, :int(SHOW_S * FS)]
            t0 = float(ts[best[0]])
            seg_note = 'continuous, from %.1f s' % t0
        else:
            top = np.sort(np.argsort(td)[-8:])
            X = np.concatenate([Wv[i] for i in top], axis=1)[:, :int(SHOW_S * FS)]
            t0 = float(tsrc[top[0]])
            seg_note = 'not continuous: the 8 windows with the most theta, joined'
        # 312.5 Hz for drawing (theta and slow gamma survive)
        Xd = signal.decimate(X, 4, axis=-1, zero_phase=True).astype(np.float32)
        c = calls[(lab, unit)]
        name = '%s__%s' % (lab, unit)
        np.savez_compressed(os.path.join(a.out, name + '.npz'), depth=np.asarray(u.depth, np.float32), bad=bad,
                            layer=np.asarray(u.layer, int), label_text=np.load(os.path.join(d, 'rows.npz'))['label_text'],
                            pred_cand=np.asarray(c['cand'], int), pred_plain=np.asarray(c.get('plain', c['cand']), int),
                            traces=Xd, fs_traces=FS / 4, ref_row=ref,
                            lm_keys=np.array(sorted(u.lm)), lm_rows=np.array([u.lm[k] for k in sorted(u.lm)], int),
                            **extra, **{'curve_' + k: np.asarray(v, np.float32) for k, v in curves.items()})
        summary.append({'name': name, 'source': lab, 'unit': unit, 'mouse': mouse, 'fold': c['fold'],
                        'rows': int(R), 'pitch_um': c.get('pitch_um'), 'segment': seg_note,
                        'theta_delta_shown': best_s if contiguous else float(np.sort(td)[-8:].mean()),
                        'theta_delta_median': float(np.median(td)), 'has_fast': u.fast is not None})
        print(name, seg_note, flush=True)
    json.dump({'runs': RUNS, 'probes': summary}, open(os.path.join(a.out, 'index.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
