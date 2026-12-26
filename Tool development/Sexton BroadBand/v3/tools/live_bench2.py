# -*- coding: utf-8 -*-
"""Live replay benchmark, the honest version: the summary markers are recomputed on the data received so far, as the
live localizer does (engine/stream.py), instead of taken from the whole recording.

    python -I tools/live_bench2.py --stem r1c_both_f --fold 0 [--max-probes 40]

tools/live_bench.py bracketed the answer: with the whole recording's markers the call is settled by 30 s (89.6%
within one contact on its probes), with no markers it is 54.5%. Here, for each development probe of the main test (a
probe like ours, read by the fold model that never saw that mouse) and each amount of data k (15, 30, 60, 120 windows
of 2.048 s, in time order), the first k windows become a small shard of their own: v2's features on them (the windows
joined into one segment: v2 reads only segments of 10 s or more), the enrichment on them, then every one of the k windows
read with those markers and the probabilities averaged. Same probes, same scoring as live_bench.py.
"""
import argparse
import json
import os
import shutil
import sys
import time

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from sexton import cfg, data as D, decode as DEC, enrich, enrich2, runload, shard  # noqa: E402
from sexton.train import to_dev  # noqa: E402
import compare_runs as CR  # noqa: E402

MAIN = ('ibl', 'allen_vc_raw', 'allen_vbn', 'openscope_dandi', 'shield_001051')
STEPS = (15, 30, 60, 120)


def partial_shard(src, k, tmp):
    """A shard of the first k windows (time order) of src, with v2 features and the enrichment computed on them."""
    if os.path.isdir(tmp):
        shutil.rmtree(tmp)
    os.makedirs(tmp)
    w = np.load(os.path.join(src, 'windows.npz'))
    order = np.argsort(np.asarray(w['t_source_s'], float))[:k]
    W = np.load(os.path.join(src, 'win_lfp.npy'), mmap_mode='r')
    Wk = np.asarray(W[order])
    np.save(os.path.join(tmp, 'win_lfp.npy'), Wk)
    fi = np.asarray(w['fast_index'], int)
    fast_rows, new_fi = [], []
    fp = os.path.join(src, 'win_fast.npy')
    if os.path.exists(fp) and len(fi):
        F = np.load(fp, mmap_mode='r')
        for pos, wi in enumerate(order):
            j = np.flatnonzero(fi == wi)
            if len(j):
                fast_rows.append(np.asarray(F[int(j[0])]))
                new_fi.append(pos)
        if fast_rows:
            np.save(os.path.join(tmp, 'win_fast.npy'), np.stack(fast_rows, 0))
    shutil.copy2(os.path.join(src, 'rows.npz'), os.path.join(tmp, 'rows.npz'))
    meta = json.load(open(os.path.join(src, 'meta.json')))
    meta['n_windows'], meta['n_fast'] = int(k), int(len(new_fi))
    json.dump(meta, open(os.path.join(tmp, 'meta.json'), 'w'))
    np.savez(os.path.join(tmp, 'windows.npz'), start_pack=np.arange(k) * cfg.WIN_N,
             t_source_s=np.asarray(w['t_source_s'])[order], theta_delta=np.asarray(w['theta_delta'])[order],
             fast_index=np.asarray(new_fi, np.int32), ref_row=int(w['ref_row']))
    rz = np.load(os.path.join(src, 'rows.npz'))
    L = np.concatenate(list(Wk), axis=1)
    lpath = os.path.join(tmp, 'pack.lfp.npy')
    np.save(lpath, L)
    mv2 = {'dataset': meta['source'], 'rid': 'partial', 'subject': 'partial', 'session': 'partial', 'probe': 'probe',
           'insertion': 'partial', 'lab': meta['source'], 'precision': None, 'error_um': None, 'label_source': 'none',
           'probe_model': (meta.get('spec') or {}).get('probe_model'), 'state': 'awake',
           'source_fs': float(meta.get('source_fs') or 1250.0)}
    ppath = os.path.join(tmp, 'pack.npz')
    np.savez(ppath, meta=json.dumps(mv2), axial_um=rz['axial_um'], ccf=rz['ccf'], bad=rz['bad'], mua=rz['mua'],
             # one segment: v2 reads only segments of 10 s or more, and stored windows are 2 s each (the joins add a
             # little filter ringing, as in the live replay of a stored shard)
             segs=np.asarray([[0, k * cfg.WIN_N]], np.int64), fs=float(cfg.FS),
             scale=float(cfg.LFP_SCALE), lfp_file=lpath, truth=json.dumps({}))
    shard.v2_features().compute(ppath, os.path.join(tmp, 'features.npz'))
    enrich.enrich(tmp, redo=True)
    enrich2.enrich2(tmp, redo=True)
    return tmp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stem', default='r1c_both_f')
    ap.add_argument('--fold', type=int, default=0)
    ap.add_argument('--max-probes', type=int, default=40)
    ap.add_argument('--threads', type=int, default=8)
    ap.add_argument('--sources', default=','.join(MAIN), help='main-test sources to draw probes from')
    ap.add_argument('--tag', default='')
    ap.add_argument('--out', default=os.path.join(cfg.ROOT, 'live_bench'))
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    os.makedirs(a.out, exist_ok=True)
    C = CR.common()
    op = os.path.join(cfg.ROOT, 'atlas_offsets.json')
    offs = json.load(open(op if os.path.exists(op) else os.path.join(cfg.V3, 'atlas_offsets.json')))['sources']
    run = '%s%d' % (a.stem, a.fold)
    R = runload.load(run, 'last.pt', dev=torch.device('cpu'))
    keep = set(json.load(open(os.path.join(R['rdir'], 'units.json')))['all'])
    srcs = set(a.sources.split(','))
    idx = [r for r in D.build_index() if not r['test'] and r['fold'] == a.fold and r['source'] in srcs
           and '%s/%s' % (r['source'], r['unit']) in keep and r['lfp']]
    trans = np.load(os.path.join(R['rdir'], 'transitions.npy'))
    rows, n = [], 0
    t0 = time.time()
    for r in idx:
        if n >= a.max_probes:
            break
        u0 = D.Unit(r)
        if not ((u0.layer == C.CI['ca1sp']).any() and (u0.layer == C.CI['gcl']).any()):
            continue
        n += 1
        if len(u0.depth) > D.R_MAX:
            lab = np.flatnonzero(u0.layer >= 0)
            c = int(np.clip(lab.mean() - D.R_MAX // 2, 0, len(u0.depth) - D.R_MAX))
            sl = slice(c, c + D.R_MAX)
        else:
            sl = slice(0, len(u0.depth))
        t = u0.layer[sl]
        depth = np.asarray(u0.depth, float)[sl]
        pitch = float(np.median(np.diff(depth)))
        o_ = float((offs.get(r['source']) or {}).get('apply_ca1_um') or 0.0)
        tc = CR.moved(t, int(round(o_ / max(pitch, 1.0)))) if o_ else t
        for k in STEPS:
            tmp = os.path.join(cfg.TMP, 'lb2', run, str(n), str(k))
            try:
                d = partial_shard(r['dir'], min(k, r['n_windows']), tmp)
                rec = dict(r, dir=d, n_windows=min(k, r['n_windows']))
                u = D.Unit(rec)
                rng = np.random.default_rng(0)
                Ps = []
                for wi in range(min(k, r['n_windows'])):
                    s = D.make_sample(u, wi, rng, train=False, n_feat=R['n_feat'], norm=R['norm'], views=False,
                                      r_max=len(u.depth))
                    for key in ('lfp', 'fast', 'feat', 'fmask', 'depth', 'bad', 'soft', 'soft_w', 'layer', 'sub', 'reg'):
                        s[key] = s[key][sl]
                    s['depth'] = s['depth'] - s['depth'][0]
                    s['n'] = len(s['depth'])
                    b = to_dev(D.collate([s], r_max=max(s['n'], 1)), R['dev'])
                    with torch.no_grad():
                        o = R['model'](b)
                    Ps.append(torch.softmax(o['layer'].float(), -1)[0, :s['n']].numpy())
                vp = DEC.viterbi(np.mean(Ps, 0), DEC.for_spacing(trans, pitch))
                sc = CR.unit_scores(vp, t, pitch, C)
                rows.append({'run': run, 'unit': r['unit'], 'source': r['source'], 'windows': k, 'seconds': round(k * 2.048, 1),
                             'tol1': sc['tol1'], 'cell_tol1': sc['cell_tol1'], 'c_tol1': CR.unit_scores(vp, tc, pitch, C)['tol1']})
            except Exception as e:  # noqa: BLE001
                print('failed', r['unit'], k, type(e).__name__, e, flush=True)
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        print('%d probes, %.0f s' % (n, time.time() - t0), flush=True)
    json.dump(rows, open(os.path.join(a.out, '%s_partial%s_f%d.json' % (a.stem, ('_' + a.tag) if a.tag else '', a.fold)), 'w'))
    for k in STEPS:
        v = [x for x in rows if x['windows'] == k]
        if v:
            print('%3d windows (%.0f s): within 1 %.1f, cell rows %.1f, physiology frame %.1f (%d probes)' % (
                k, k * 2.048, 100 * np.mean([x['tol1'] for x in v]),
                100 * np.mean([x['cell_tol1'] for x in v if x['cell_tol1'] is not None]),
                100 * np.mean([x['c_tol1'] for x in v]), len(v)), flush=True)


if __name__ == '__main__':
    main()
