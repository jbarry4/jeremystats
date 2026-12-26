# -*- coding: utf-8 -*-
"""Place the PTEN-project wild-type (CTL) recordings with the frozen model.

    python -I pten_place.py

Nothing here trains anything: the model in <Sexton Data>/model/model_final.pkl
was fitted on public data only, and these recordings are only read.

Per recording (an H3, 64 contacts, 20 um):
  1. eight minutes from the middle of the recording, 1,250 Hz copy from the
     StrataScope scan (GUI_logs/.cache/strata/<gid>), decimated to 250 Hz;
  2. the same features as the public data, the layer probabilities for
     every contact, and the most likely layer sequence (anatomy order);
  3. the probe placed as a straight line in the laminar atlas: AP, ML,
     depth and two tilts searched coarse-to-fine, scored by how well the
     atlas layers along the line match the contact probabilities, with the
     craniotomy (AP -2.2, ML 1.4 mm from bregma, SD 0.5 mm) as a loose prior.
     The spread of good lines gives the uncertainty.
Writes <Sexton Data>/model/pten/<gid>.json and pten_placements.csv.
"""
import json
import os
import pickle
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402

APP = os.path.normpath(os.path.join(HERE, '..', '..', '..', '_Jarvis', 'app'))
STRATA = os.path.join(APP, 'GUI_logs', '.cache', 'strata')
SEXTANT = os.path.join(APP, 'web', 'seahorse', 'sextant')
COHORT = os.path.join(HERE, 'pten_ctl_cohort.json')
OUTD = os.path.join(C.OUT, 'pten')
BREGMA = {'lr': 5739.0, 'ap': 5400.0, 'dv': 332.0}
GRID = {'ap': (5600, 9400), 'dv': (0, 4400), 'lr': (5700, 9300), 'um': 20.0}
SECONDS = 480
TAU = 8.0  # rows are correlated: temper the log-likelihood for the cloud


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def atlas_grid():
    p = os.path.join(C.OUT, 'atlas_grid20.npz')
    if os.path.exists(p):
        z = np.load(p)
        return z['L']
    A = C.LabelAtlas()
    g = GRID
    ap = np.arange(g['ap'][0], g['ap'][1], g['um'])
    dv = np.arange(g['dv'][0], g['dv'][1], g['um'])
    lr = np.arange(g['lr'][0], g['lr'][1], g['um'])
    L = np.zeros((len(ap), len(dv), len(lr)), np.int8)
    for i, a in enumerate(ap):
        D, R = np.meshgrid(dv, lr, indexing='ij')
        L[i] = A.classes_at(np.full(D.shape, a), D, R)
    np.savez_compressed(p, L=L)
    return L


def load_recording(gid, bad_extra=()):
    d = os.path.join(STRATA, gid)
    meta = json.load(open(os.path.join(d, 'meta.json')))
    z = np.load(os.path.join(d, 'bins.npz'))
    mm = np.load(os.path.join(d, 'lfp.npy'), mmap_mode='r')
    chans = [int(c) for c in meta['channels']]
    row = {c: i for i, c in enumerate(chans)}
    fs = float(meta['lfp_fs'])
    n = mm.shape[1]
    a = int(max(0, n / 2 - SECONDS * fs / 2))
    b = int(min(n, a + SECONDS * fs))
    X = np.zeros((b - a, C.WIN), np.float32)
    bad = np.zeros(C.WIN, bool)
    mua = np.full(C.WIN, np.nan)
    theta = np.full(C.WIN, np.nan)  # theta power as recorded (scan reference, no common average)
    skipped = set(int(s) for s in meta.get('skipped') or []) | set(int(s) for s in bad_extra)
    t0, t1 = a / fs, b / fs
    tb = z['bin_t']
    inb = (tb >= t0) & (tb < t1)
    ti = [k for k, bd in enumerate(meta['bands']) if bd[0] == 'theta'][0]
    okb = inb & z['valid'].astype(bool)
    for k in range(C.WIN):
        ch = k + 1
        r = row.get(ch)
        if r is None or ch in skipped:
            bad[k] = True
            continue
        X[:, k] = np.asarray(mm[r, a:b], np.float32) * float(z['lfp_scale'][r])
        mua[k] = float(np.nanmean(z['mua'][r, inb]))
        theta[k] = float(np.nanmedian(z['power'][r, okb, ti]))
    bad |= C.bad_rows_auto(X) if (~bad).sum() > 4 else bad
    theta[bad] = np.nan
    return X, fs, bad, mua, {'seconds': [t0, t1], 'duration_s': n / fs, 'theta_raw': theta}


def line_points(top, tilt_ap, tilt_ml, stretch=1.0):
    u = np.array([np.tan(np.deg2rad(tilt_ap)), 1.0, np.tan(np.deg2rad(tilt_ml))])
    u /= np.linalg.norm(u)
    k = np.arange(C.WIN) * C.PITCH * stretch
    return top[None, :] + k[:, None] * u[None, :]


def score_lines(L, emis, tops, tilts):
    """emis (64, K) log scaled likelihoods; tops (N, 3) CCF um; tilts (N, 2).
    Returns (N,) scores."""
    g = GRID
    out = np.empty(len(tops))
    shape = np.array(L.shape)
    org = np.array([g['ap'][0], g['dv'][0], g['lr'][0]], float)
    k = np.arange(C.WIN) * C.PITCH
    u = np.stack([np.tan(np.deg2rad(tilts[:, 0])), np.ones(len(tilts)), np.tan(np.deg2rad(tilts[:, 1]))], 1)
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    for s in range(0, len(tops), 20000):
        T = tops[s:s + 20000]
        U = u[s:s + 20000]
        P = T[:, None, :] + k[None, :, None] * U[:, None, :]
        idx = np.round((P - org) / g['um']).astype(int)
        ok = np.all((idx >= 0) & (idx < shape), axis=-1)
        idx = np.clip(idx, 0, shape - 1)
        cls = L[idx[..., 0], idx[..., 1], idx[..., 2]].astype(int)
        cls[~ok] = C.CI['other']
        e = emis[np.arange(C.WIN)[None, :], cls]
        out[s:s + 20000] = e.sum(axis=1)
    return out


def prior_logp(tops, tilts, ap0, ml0, sd_mm=0.5, sd_tilt=7.0):
    ap_b = -(tops[:, 0] - BREGMA['ap']) / 1000.0
    ml_b = (tops[:, 2] - BREGMA['lr']) / 1000.0
    return (-0.5 * ((ap_b - ap0) / sd_mm) ** 2 - 0.5 * ((ml_b - ml0) / sd_mm) ** 2
            - 0.5 * (tilts[:, 0] / sd_tilt) ** 2 - 0.5 * (tilts[:, 1] / sd_tilt) ** 2)


def search(L, emis, ap0=-2.2, ml0=1.4):
    """Coarse grid, then a finer grid around the best coarse lines."""
    def grid(ap_r, ml_r, dv_r, til):
        A, M, Dv, Ta, Tm = np.meshgrid(ap_r, ml_r, dv_r, til, til, indexing='ij')
        tops = np.stack([BREGMA['ap'] - A.ravel() * 1000.0, Dv.ravel(), BREGMA['lr'] + M.ravel() * 1000.0], 1)
        tilts = np.stack([Ta.ravel(), Tm.ravel()], 1)
        return tops, tilts
    tops, tilts = grid(np.arange(-1.2, -3.61, -0.1), np.arange(0.4, 2.81, 0.1), np.arange(600, 2801, 40),
                       np.array([-10.0, 0.0, 10.0]))
    s = score_lines(L, emis, tops, tilts) + prior_logp(tops, tilts, ap0, ml0)
    best = np.argsort(s)[-20:]
    cand_t, cand_a, cand_s = [tops], [tilts], [s]
    for b in best:
        ap_b = -(tops[b, 0] - BREGMA['ap']) / 1000.0
        ml_b = (tops[b, 2] - BREGMA['lr']) / 1000.0
        t2, a2 = grid(ap_b + np.arange(-0.1, 0.101, 0.05), ml_b + np.arange(-0.1, 0.101, 0.05),
                      tops[b, 1] + np.arange(-40, 41, 20.0), np.array([-5.0, 0.0, 5.0]))
        a2 = np.clip(a2 + tilts[b][None, :], -15, 15)  # tilts searched around the coarse best
        ss = score_lines(L, emis, t2, a2) + prior_logp(t2, a2, ap0, ml0)
        cand_t.append(t2)
        cand_a.append(a2)
        cand_s.append(ss)
    T = np.concatenate(cand_t)
    Ta = np.concatenate(cand_a)
    S = np.concatenate(cand_s)
    return T, Ta, S


def summarize(T, Ta, S):
    i = int(np.argmax(S))
    w = np.exp((S - S.max()) / TAU)
    w /= w.sum()
    ap_b = -(T[:, 0] - BREGMA['ap']) / 1000.0
    ml_b = (T[:, 2] - BREGMA['lr']) / 1000.0

    def wsd(v):
        m = np.sum(w * v)
        return float(np.sqrt(np.sum(w * (v - m) ** 2)))
    return {'top_ccf_um': T[i].tolist(), 'tilt_ap_deg': float(Ta[i, 0]), 'tilt_ml_deg': float(Ta[i, 1]),
            'ap_mm': float(ap_b[i]), 'ml_mm': float(ml_b[i]), 'top_dv_um': float(T[i, 1]),
            'sd_ap_um': wsd(ap_b) * 1000, 'sd_ml_um': wsd(ml_b) * 1000, 'sd_dv_um': wsd(T[:, 1]),
            'n_lines': int(len(S)), 'eff_lines': float(1.0 / np.sum(w ** 2))}


def sextant_line(gid):
    p = os.path.join(SEXTANT, gid + '.json')
    if not os.path.exists(p):
        return None
    d = json.load(open(p))
    line = (d.get('answer') or {}).get('line')
    return np.array(line, float) if line else None


def main():
    os.makedirs(OUTD, exist_ok=True)
    M = pickle.load(open(os.path.join(C.OUT, 'model_final.pkl'), 'rb'))
    model, logT, prior = M['model'], M['logT'], M['prior']
    L = atlas_grid()
    cohort = json.load(open(COHORT))['recordings']
    rows = []
    for r in cohort:
        gid = r['gid']
        if not os.path.exists(os.path.join(STRATA, gid, 'lfp.npy')):
            log(r['mouse'], gid, 'no scan yet, skipped')
            continue
        X, fs, bad, mua, info = load_recording(gid)
        Xp = C.prep(X, fs, bad=bad)
        st = C.shank_stats(Xp)
        F = C.window_features(st, 0, mua=mua)
        P = np.full((C.WIN, len(C.CLASSES)), 1e-6)
        Xw = C.with_context(F)
        P[:, model.classes_] = model.predict_proba(np.where(np.isnan(Xw), M.get('nan', -9.0), Xw))
        P /= P.sum(axis=1, keepdims=True)
        emis = np.log(np.maximum(P, 1e-9)) - np.log(np.maximum(prior, 1e-9))
        path = C.viterbi(emis, logT, np.log(np.maximum(prior, 1e-9)))
        T, Ta, S = search(L, emis)
        sm = summarize(T, Ta, S)
        pts = line_points(np.array(sm['top_ccf_um']), sm['tilt_ap_deg'], sm['tilt_ml_deg'])
        g = GRID
        idx = np.clip(np.round((pts - [g['ap'][0], g['dv'][0], g['lr'][0]]) / g['um']).astype(int), 0,
                      np.array(L.shape) - 1)
        at_line = L[idx[:, 0], idx[:, 1], idx[:, 2]].astype(int)
        agree = float(np.mean(at_line == path))
        sx = sextant_line(gid)
        d_sx = None
        if sx is not None:
            sx_pts = sx[0][None, :] + np.linspace(0, 1, C.WIN)[:, None] * (sx[1] - sx[0])[None, :]
            d_sx = float(np.median(np.linalg.norm(sx_pts - pts, axis=1)))
        # Theta power as recorded (the scan's own reference, before any common average): in intact
        # hippocampus it peaks at or just below the fissure. The model only sees common-averaged
        # signals, so this is an outside check on where the placement puts the fissure.
        th = info['theta_raw']
        th_max = int(np.nanargmax(th)) if np.isfinite(th).any() else None
        # physiology landmark vs the placement: theta peaks near the fissure (CA1 slm over DG molecular)
        labs_p = [C.CLASSES[c] for c in path]
        labs_a = [C.CLASSES[c] for c in at_line]
        fiss = [k for k in range(1, C.WIN) if labs_a[k - 1] == 'ca1slm' and labs_a[k] in ('ml_up', 'gcl', 'hil')]
        fissure_contact = fiss[0] if fiss else None
        gcl_contact = next((k for k, l in enumerate(labs_a) if l == 'gcl'), None)
        sp_contact = next((k for k, l in enumerate(labs_a) if l == 'ca1sp'), None)
        # A full reading: the contacts read as both CA1 and the dentate, and that reading and the
        # placement agree on most contacts. Otherwise the placement leans on the prior more.
        full = (any(l in ('ca1sp', 'ca1sr', 'ca1so') for l in labs_p) and 'gcl' in labs_p and agree >= 0.7)
        quality = 'full' if full else 'partial'
        rec = {'mouse': r['mouse'], 'gid': gid, 'condition': r.get('condition'), 'placement': sm,
               'contacts_ccf_um': pts.round(1).tolist(), 'layers_predicted': [C.CLASSES[c] for c in path],
               'layers_at_placement': [C.CLASSES[c] for c in at_line], 'path_vs_placement_agreement': agree,
               'probabilities': np.round(P, 4).tolist(), 'bad_contacts': np.flatnonzero(bad).tolist(),
               'theta_max_contact': th_max, 'fissure_contact': fissure_contact, 'gcl_contact': gcl_contact,
               'ca1sp_contact': sp_contact, 'quality': quality,
               'mean_top_probability': float(P.max(axis=1).mean()),
               'theta_peak_to_fissure_um': (None if th_max is None or fissure_contact is None
                                            else float((th_max - fissure_contact) * C.PITCH)),
               'sextant_median_distance_um': d_sx, 'window_s': info['seconds']}
        json.dump(rec, open(os.path.join(OUTD, gid + '.json'), 'w'))
        rows.append({'mouse': r['mouse'], 'gid': gid, 'condition': r.get('condition'), 'ap_mm': sm['ap_mm'],
                     'ml_mm': sm['ml_mm'], 'top_dv_um': sm['top_dv_um'], 'tilt_ap': sm['tilt_ap_deg'],
                     'tilt_ml': sm['tilt_ml_deg'], 'sd_ap_um': sm['sd_ap_um'], 'sd_ml_um': sm['sd_ml_um'],
                     'sd_dv_um': sm['sd_dv_um'], 'agreement': agree, 'sextant_dist_um': d_sx,
                     'theta_peak_to_fissure_um': rec['theta_peak_to_fissure_um'], 'quality': quality,
                     'gcl_contact': None if gcl_contact is None else gcl_contact + 1,
                     'fissure_contact': None if fissure_contact is None else fissure_contact + 1,
                     'ca1sp_contact': None if sp_contact is None else sp_contact + 1,
                     'layers': ' '.join(dict.fromkeys(C.CLASSES[c] for c in path)), 'n_bad': int(bad.sum())})
        log(r['mouse'], gid, r.get('condition'), quality,
            'AP %.2f ML %.2f top DV %.0f (sd %.0f/%.0f/%.0f um), path/atlas %.2f%s' % (
                sm['ap_mm'], sm['ml_mm'], sm['top_dv_um'], sm['sd_ap_um'], sm['sd_ml_um'], sm['sd_dv_um'], agree,
                '' if d_sx is None else ', Sextant %.0f um away' % d_sx),
            'gcl %s fissure %s theta peak %s' % (rows[-1]['gcl_contact'], rows[-1]['fissure_contact'],
                                                 None if th_max is None else th_max + 1), rows[-1]['layers'])
    pd.DataFrame(rows).to_csv(os.path.join(C.OUT, 'pten_placements.csv'), index=False)
    log('done', len(rows))


if __name__ == '__main__':
    main()
