# -*- coding: utf-8 -*-
"""On the VACC: the DS separation figure for one recording (DS review, 2026-12-18 night). Scoring only.

    python ds_sep.py <list.json> <index> <data_root> <results_root> <out_root>

Everything learned in the Miss check rounds, plus the DS1/DS2 split:
  * the whole recording, each DS minus its own baseline (50-80 ms away), bad contacts from the lab list plus the
    neighbour tests, artifact events dropped, the source chosen over every row (all from analyze.py's result.json);
  * DS1 vs DS2 by the signature the DS Signatures work found (Tool development/ICA/DS Signatures): DS1 sinks sit
    outward of the main DS sink on both blades at once. Each DS's sink position on each blade (the centroid of its
    sink's upper half, um from the source) over the recording's median: DS1 = 1.3x or more on both blades, DS2 = under
    1.15x on average, between = DS3 (kept apart, never averaged in). 4 or fewer DS1s = "DS2 only" (the lab's rule).
    On the PTEN controls this agrees with the curated split for m26, m61, m21, m2, m22 (DS1s present / DS2 only); it
    misses m60's DS1s (found there only by the event-wise ICA). A first pass to be judged by eye.
  * The separation index is the lab's (sinkpanel.index_of: Bhattacharyya overlap of the DS1 and DS2 sink profiles,
    1 = no overlap).
  * The Hit/Miss verdict is the final rule of the Miss check (30 clean DSs, both sinks >= 0.25 of the source, WT also
    balance >= 0.35).
Writes <out_root>/<key>/sep.json, sep.npz (small arrays for the review page) and sep.png.
"""
import json
import os
import sys
import time

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.stats import trim_mean

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze as A  # noqa: E402

DS1_RULE = 4
MAX_EV = 5000


def centroid(prof, rows, src):
    """um from the source to the centroid of the sink's upper half within rows (prof: CSD, sinks negative)."""
    if not len(rows):
        return np.nan
    p = np.maximum(-np.asarray(prof, float)[rows], 0.0)
    if p.max() <= 0:
        return np.nan
    i0 = int(np.argmax(p))
    h = p[i0] / 2
    lo = hi = i0
    while lo > 0 and p[lo - 1] > h and rows[lo - 1] == rows[lo] - 1:
        lo -= 1
    while hi < p.size - 1 and p[hi + 1] > h and rows[hi + 1] == rows[hi] + 1:
        hi += 1
    w = p[lo:hi + 1] - h
    if w.sum() <= 0:
        return float(abs(rows[i0] - src) * A.PITCH)
    return float(abs((w * rows[lo:hi + 1]).sum() / w.sum() - src) * A.PITCH)


def index_of(at0, typ, rows):
    """The lab's separation index (Tool development/ICA/DS Signatures/code/sinkpanel.py), DS3 out."""
    keep = np.where((typ == 1) | (typ == 2))[0]
    m = typ[keep] == 1
    na, nb = int(m.sum()), int((~m).sum())
    if na < 2 or nb < 2:
        return None
    S = np.maximum(-at0[keep][:, rows], 0.0)
    S = S / np.maximum(S.sum(axis=1, keepdims=True), 1e-12)
    q = np.sqrt(S)
    W0 = np.clip(q @ q.T, 0, 1)
    np.fill_diagonal(W0, 0.0)
    Wm = W0 @ m
    saa, sab = float(m @ Wm), float((~m) @ Wm)
    sbb = float(W0.sum()) - saa - 2.0 * sab
    return float(1.0 - (sab / (na * nb)) / ((saa / (na * (na - 1)) + sbb / (nb * (nb - 1))) / 2.0))


OUT1 = 1.3     # DS1: the sink at least 1.3x farther out than the recording's typical DS, on every blade at once
OUT2 = 1.15    # DS2: the mean outwardness below 1.15x; between the two = DS3 (kept apart, never averaged in)


def split(P, dims):
    """The DS1 signature (m26 / m61, Tool development/ICA/DS Signatures): DS1 sinks sit outward of the main DS sink on
    BOTH blades at once. Per DS: each blade's sink position over the recording's median (its outwardness). DS1 = at
    least OUT1 on every blade; DS2 = mean outwardness under OUT2; between = DS3. Needs both blades (with one blade an
    outward sink cannot be told from a shifted one). The lab's DS1 rule: 4 or fewer DS1s = DS2 only, those set aside.
    Returns types (1, 2, 3; 0 = no position), the mean outwardness, info."""
    n = len(P)
    typ = np.zeros(n, int)
    score = np.full(n, np.nan)
    X = P[:, dims]
    ok = np.isfinite(X).all(axis=1)
    info = {'dims': [('upper', 'lower')[d] for d in dims], 'n_positions': int(ok.sum()), 'out1': OUT1, 'out2': OUT2,
            'split': False}
    typ[ok] = 2
    if len(dims) < 2:
        info['why'] = ('one blade read: DS1 and DS2 are told apart by both blades at once, so not split' if dims else
                       'no blade sink to measure')
        return typ, score, info
    if ok.sum() < 20:
        info['why'] = 'too few DSs with both sink positions to split'
        return typ, score, info
    med = np.median(X[ok], axis=0)
    R = X[ok] / med
    sc = np.exp(np.log(R).mean(axis=1))
    t = np.where((R >= OUT1).all(axis=1), 1, np.where(sc < OUT2, 2, 3))
    n1 = int((t == 1).sum())
    score[ok] = sc
    info.update({'median_um': med.tolist(), 'n_ds1_raw': n1, 'n_between': int((t == 3).sum())})
    if n1 > DS1_RULE:
        typ[ok] = t
        c1 = np.median(X[ok][t == 1], axis=0)
        c2 = np.median(X[ok][t == 2], axis=0)
        info.update({'split': True, 'center_ds1_um': c1.tolist(), 'center_ds2_um': c2.tolist(),
                     'why': 'DS1 and DS2: DS1 sinks %s, DS2 %s um from the source (upper/lower)' % (
                         '/'.join('%.0f' % v for v in c1), '/'.join('%.0f' % v for v in c2))})
    else:
        typ[ok] = np.where(t == 1, 3, t)  # set aside, as the lab's rule says
        info['why'] = ('DS2 only: %d DS%s outward on both blades (4 or fewer is not a type; the lab rule)' %
                       (n1, '' if n1 == 1 else 's')) if n1 else 'DS2 only: no DS outward on both blades'
    return typ, score, info


def verdict(res, genotype):
    """evaluate2.final_rule + verdict (Miss check v2, 12-18)."""
    sink, balance, min_n = (0.25, 0.35, 30) if genotype == 'WT' else (0.25, 0.0, 30)
    g = res.get('geom') or {}
    sw = (res.get('shape') or {}).get('why') or ''
    if not res.get('found') or not g.get('ok'):
        return 'Miss', sw or res.get('why') or 'no DS reading'
    if sw:
        return 'Miss', sw
    n = res.get('n_clean', 0)
    up, lo = max(0.0, -float(g.get('depth_up') or 0.0)), max(0.0, -float(g.get('depth_lo') or 0.0))
    if n < min_n:
        return 'Miss', 'too few DSs (%d)' % n if n else 'no DSs'
    if up >= sink and lo >= sink:
        r = min(up, lo) / max(up, lo)
        if balance and r < balance:
            return 'Miss', 'both blades, but one much weaker (%.2f vs %.2f of the source)' % (up, lo)
        if r < 0.35:
            return 'Hit', 'both blades; %s blade dominant (%.2f vs %.2f of the source)' % (
                'top' if up > lo else 'bottom', up, lo)
        return 'Hit', 'both blades (%.2f and %.2f of the source)' % (up, lo)
    if up >= sink:
        return 'Miss', 'top blade only (bottom %.2f of the source)' % lo
    if lo >= sink:
        return 'Miss', 'bottom blade only (top %.2f of the source)' % up
    return 'Miss', 'no blade sink 60-500 um from the source'


def main():
    lst = json.load(open(sys.argv[1]))
    rec = lst[int(sys.argv[2])]
    data, results, out = sys.argv[3], sys.argv[4], os.path.join(sys.argv[5], rec['key'])
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    res = json.load(open(os.path.join(results, rec['key'], 'result.json')))
    arrays = dict(np.load(os.path.join(results, rec['key'], 'arrays.npz')))
    G = 64
    bad = np.asarray(arrays.get('bad', np.zeros(G, bool)), bool)
    geno = 'WT' if rec['genotype'] in ('WT', 'PTEN WT') else rec['genotype']
    vd, why = verdict(res, geno)
    g = res.get('geom') or {}
    S = {'key': rec['key'], 'name': rec['name'], 'verdict': vd, 'verdict_why': why, 'n_clean': res.get('n_clean', 0),
         'n_events': res.get('n_events', 0), 'minutes': res.get('seconds', 0) / 60.0, 'found': bool(res.get('found')),
         'geom': {k: g.get(k) for k in ('ok', 'source', 'sink_up', 'sink_lo', 'depth_up', 'depth_lo', 'dist_up_um',
                                        'dist_lo_um')},
         'lab_bad': rec.get('lab_bad') or [], 'auto_bad': [a['csc'] for a in res.get('auto_bad', [])],
         'rejected': res.get('rejected') or {}, 'shape_why': (res.get('shape') or {}).get('why')}
    Z = {'bad': bad}
    if res.get('found') and g.get('ok') and res.get('event_s'):
        info = json.load(open(os.path.join(data, rec['key'], 'info.json')))
        L = np.load(os.path.join(data, rec['key'], 'lfp.npy'), mmap_mode='r')
        M = np.load(os.path.join(data, rec['key'], 'mua.npy'), mmap_mode='r')
        scale = float(info['scale_uv'])
        samples = [int(round(t * A.FS)) for t in res['event_s']][:MAX_EV]
        mua_med = np.median(np.asarray(M[:, ::50], np.float32), axis=1) + 1e-6
        Cs, keep_all, MR = [], [], []
        for c0 in range(0, len(samples), 500):
            kk, X = A.snippets(L, scale, samples[c0:c0 + 500])
            if not len(kk):
                continue
            X = X - X[:, :, A.BASE].mean(2, keepdims=True)
            Cs.append(np.stack([A.csd_rows(x, bad) for x in X], 0).astype(np.float32))
            keep_all.append(kk)
            q = np.clip(np.round(kk / A.FS * info['mua_fs']).astype(int), 26, M.shape[1] - 8)
            MR.append(np.array([(np.asarray(M[:, a:a + 7], np.float32).mean(1) -
                                 np.asarray(M[:, a - 25:a - 12], np.float32).mean(1)) / mua_med for a in q]))
        C = np.concatenate(Cs, 0)
        kk = np.concatenate(keep_all)
        MR = np.concatenate(MR, 0).astype(np.float32)
        at0 = C[:, :, A.PEAK].mean(2)
        src = int(g['source'])
        sm = gaussian_filter1d(at0, 0.8, axis=1, mode='nearest')
        good = ~bad
        up_rows = np.array([r for r in range(max(2, src - A.REACH_ROWS), src - A.GAP_ROWS + 1) if good[r]], int)
        lo_rows = np.array([r for r in range(src + A.GAP_ROWS, min(G - 2, src + A.REACH_ROWS + 1)) if good[r]], int)
        P = np.array([[centroid(sm[e], up_rows, src), centroid(sm[e], lo_rows, src)] for e in range(len(C))])
        dims = [d for d, depth in ((0, g.get('depth_up')), (1, g.get('depth_lo')))
                if depth is not None and -float(depth) >= 0.25]
        rows = np.array([r for r in range(max(0, src - A.REACH_ROWS), min(G, src + A.REACH_ROWS + 1)) if good[r]], int)
        typ, p1, sinfo = split(P, dims)
        si = index_of(at0, typ, rows) if sinfo.get('split') else None
        n = {q: int((typ == q).sum()) for q in (1, 2, 3)}
        S.update({'split': bool(sinfo.get('split')), 'split_info': sinfo, 'n_ds1': n[1], 'n_ds2': n[2], 'n_ds3': n[3],
                  'separation_index': si, 'n_read': int(len(C))})
        T = np.arange(-A.HALF, A.HALF + 1) / A.FS * 1000.0
        tsel = np.arange(0, len(T), 2)  # 1.6 ms steps for the page
        Z['t_ms'] = T[tsel].astype(np.float32)
        Z['csd_all'] = trim_mean(C, 0.1, axis=0)[:, tsel].astype(np.float32)
        for q in (1, 2):
            if n[q] >= 3:
                Z['csd_ds%d' % q] = trim_mean(C[typ == q], 0.1, axis=0)[:, tsel].astype(np.float32)
                Z['mua_ds%d' % q] = np.nanmean(MR[typ == q], 0).astype(np.float32)
        Z['mua_all'] = np.nanmean(MR, 0).astype(np.float32)
        order = np.argsort(kk)
        pick = order if len(order) <= 400 else order[np.linspace(0, len(order) - 1, 400).round().astype(int)]
        Z['peaks'] = at0[pick].astype(np.float32)
        Z['peaks_type'] = typ[pick].astype(np.int8)
        Z['peaks_t_s'] = (kk[pick] / A.FS).astype(np.float32)
        Z['pos'] = P.astype(np.float32)
        Z['pos_type'] = typ.astype(np.int8)
        Z['p1'] = p1.astype(np.float32)
        S['mua_peak'] = {k: (int(np.nanargmax(np.where(bad, np.nan, Z[k]))) + 1 if k in Z else None)
                         for k in ('mua_all', 'mua_ds1', 'mua_ds2')}
    else:
        S.update({'split': False, 'split_info': {'why': 'no DS reading to split'}, 'n_ds1': 0, 'n_ds2': 0, 'n_ds3': 0,
                  'separation_index': None, 'n_read': 0})
        if 'csd_new' in arrays:
            Z['t_ms'] = (np.arange(-A.HALF, A.HALF + 1) / A.FS * 1000.0)[::2].astype(np.float32)
            Z['csd_all'] = arrays['csd_new'][:, ::2].astype(np.float32)
            if 'mua_resp' in arrays:
                Z['mua_all'] = arrays['mua_resp'].astype(np.float32)
    np.savez_compressed(os.path.join(out, 'sep.npz'), **Z)
    S['t_s'] = round(time.time() - t0, 1)
    json.dump(S, open(os.path.join(out, 'sep.json'), 'w'), indent=1, default=float)
    import sepfig
    sepfig.draw(rec, S, Z, os.path.join(out, 'sep.png'))
    print('done', rec['key'], vd, 'DS1/DS2/DS3', S['n_ds1'], S['n_ds2'], S['n_ds3'], 'SI', S['separation_index'],
          S['split_info'].get('why'), S['t_s'], 's', flush=True)


if __name__ == '__main__':
    main()
