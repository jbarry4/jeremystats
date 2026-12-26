# -*- coding: utf-8 -*-
"""Replay benchmark for live localization (v3/SELF_DRIVING_IDEAS.md principle 7): how good the call is after 30 s,
1 min, 2 min, 4 min and all of a recording, on the main test's development probes (probes like ours), each read by
the fold model that never saw that mouse.

    python -I tools/live_bench.py --stem r1c_both_f [--folds 0,1,2,3,4] [--max-probes 60] [--out <root>/live_bench]

The stored windows of each probe arrive in time order (2.048 s each); after k windows the per-contact probabilities
are averaged (as the live localizer fuses them while the probe is held) and decoded in anatomical order. Two
brackets, because the live localizer recomputes the summary markers on the data received so far and these shards
keep only windows: "markers from the whole recording" (optimistic) and "no summary markers" (pessimistic).
Scored like tools/main_test.py (within one contact and cell-layer rows against the published labels; physiology
frame). Only development mice; never the frozen test set.
"""
import argparse
import json
import os
import sys

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from sexton import cfg, data as D, decode as DEC, runload  # noqa: E402
from sexton.train import to_dev  # noqa: E402
import compare_runs as CR  # noqa: E402

MAIN = ('ibl', 'allen_vc_raw', 'allen_vbn', 'openscope_dandi', 'shield_001051')
STEPS = (15, 30, 60, 120, 160)  # windows: about 30 s, 1 min, 2 min, 4 min, all


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stem', default='r1c_both_f')
    ap.add_argument('--folds', default='0,1,2,3,4')
    ap.add_argument('--max-probes', type=int, default=60)
    ap.add_argument('--threads', type=int, default=16)
    ap.add_argument('--out', default=os.path.join(cfg.ROOT, 'live_bench'))
    a = ap.parse_args()
    torch.set_num_threads(a.threads)
    os.makedirs(a.out, exist_ok=True)
    C = CR.common()
    op = os.path.join(cfg.ROOT, 'atlas_offsets.json')
    offs = json.load(open(op if os.path.exists(op) else os.path.join(cfg.V3, 'atlas_offsets.json')))['sources']
    rows = []
    for k in [int(x) for x in a.folds.split(',')]:
        run = '%s%d' % (a.stem, k)
        R = runload.load(run, 'last.pt', dev=torch.device('cpu'))
        keep = set(json.load(open(os.path.join(R['rdir'], 'units.json')))['all'])
        idx = [r for r in D.build_index() if not r['test'] and r['fold'] == k and r['source'] in MAIN
               and '%s/%s' % (r['source'], r['unit']) in keep and r['lfp']]
        trans = np.load(os.path.join(R['rdir'], 'transitions.npy'))
        n = 0
        for r in idx:
            if n >= a.max_probes:
                break
            u = D.Unit(r)
            if not ((u.layer == C.CI['ca1sp']).any() and (u.layer == C.CI['gcl']).any()):
                continue
            if len(u.depth) > D.R_MAX:  # one crop of R_MAX rows centred on the labelled hippocampus
                lab = np.flatnonzero(u.layer >= 0)
                c = int(np.clip(lab.mean() - D.R_MAX // 2, 0, len(u.depth) - D.R_MAX))
                sl = slice(c, c + D.R_MAX)
            else:
                sl = slice(0, len(u.depth))
            n += 1
            order = np.argsort(np.asarray(np.load(os.path.join(r['dir'], 'windows.npz'))['t_source_s'], float))
            Pw = {'markers': [], 'none': []}
            rng = np.random.default_rng(0)
            for wi in order:
                s = D.make_sample(u, int(wi), rng, train=False, n_feat=R['n_feat'], norm=R['norm'], views=False,
                                  r_max=len(u.depth))
                for key in ('lfp', 'fast', 'feat', 'fmask', 'depth', 'bad', 'soft', 'soft_w', 'layer', 'sub', 'reg'):
                    s[key] = s[key][sl]
                s['depth'] = s['depth'] - s['depth'][0]
                s['n'] = len(s['depth'])
                for cond in ('markers', 'none'):
                    ss = dict(s)
                    if cond == 'none':
                        ss['feat'] = np.zeros_like(s['feat'])
                        ss['fmask'] = np.zeros_like(s['fmask'])
                    b = to_dev(D.collate([ss], r_max=max(ss['n'], 1)), R['dev'])
                    with torch.no_grad():
                        o = R['model'](b)
                    Pw[cond].append(torch.softmax(o['layer'].float(), -1)[0, :ss['n']].numpy())
            t = u.layer[sl]
            depth = np.asarray(u.depth, float)[sl]
            pitch = float(np.median(np.diff(depth)))
            o_ = float((offs.get(r['source']) or {}).get('apply_ca1_um') or 0.0)
            tc = CR.moved(t, int(round(o_ / max(pitch, 1.0)))) if o_ else t
            for cond in ('markers', 'none'):
                P = np.stack(Pw[cond], 0)
                for kk in STEPS:
                    m = min(kk, len(P))
                    vp = DEC.viterbi(P[:m].mean(0), DEC.for_spacing(trans, pitch))
                    sc = CR.unit_scores(vp, t, pitch, C)
                    scc = CR.unit_scores(vp, tc, pitch, C)
                    rows.append({'run': run, 'unit': r['unit'], 'source': r['source'], 'cond': cond, 'windows': m,
                                 'seconds': round(m * 2.048, 1), 'tol1': sc['tol1'], 'cell_tol1': sc['cell_tol1'],
                                 'c_tol1': scc['tol1']})
        print(run, n, 'probes', flush=True)
    json.dump(rows, open(os.path.join(a.out, a.stem + '.json'), 'w'))
    lines = ['# Live replay benchmark: %s (main-test development probes like ours)' % a.stem, '',
             '| Data received | markers: within 1 / cell rows / physiology frame | no markers: within 1 / cell rows |',
             '|---|---|---|']
    for kk in STEPS:
        def pool(cond, key):
            v = [x[key] for x in rows if x['cond'] == cond and x['windows'] == min(kk, 160) and x[key] is not None]
            return '-' if not v else '%.1f' % (100 * np.mean(v))
        lines.append('| %d windows (%.0f s) | %s / %s / %s | %s / %s |' % (kk, kk * 2.048, pool('markers', 'tol1'),
                     pool('markers', 'cell_tol1'), pool('markers', 'c_tol1'), pool('none', 'tol1'),
                     pool('none', 'cell_tol1')))
    open(os.path.join(a.out, a.stem + '.md'), 'w').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
