# -*- coding: utf-8 -*-
"""Round 6, offline track: ensembles, test-time views and decoding on the main test, without training anything.

    python -I tools/offline_study.py [--tag main] [--out <root>/offline_study.md]

Reads tools/dump_probs.py's per-probe probabilities (<root>/probs/<run>__<tag>.pkl: the five-fold development
probes of the main-test sets, probes like ours, last weights; views plain / car / lp). Every combination is scored on
the same probes, pooled over the five folds, the way tools/main_test.py scores a run: within one contact and
cell-layer rows against the published labels, the same in the physiology frame, and with one best shift per probe.
Combinations:
  single     each arm alone (plain view), per-contact call and the anatomical-order (Viterbi) path
  views      each arm, probabilities averaged over the three views (test-time augmentation)
  ensembles  arms averaged (their fold models for the same held-out fold): sizes, with and without the anchors
"""
import argparse
import itertools
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from sexton import cfg, decode as DEC  # noqa: E402
import compare_runs as CR  # noqa: E402

ARMS = [('S', 'r1c_both_f'), ('S+anc', 'trk_anc_reduced_f'), ('L', 'r4_L_both_f'), ('L+anc', 'r4_LancRed_f'),
        ('XL', 'r4_XL_both_f')]
FULL = ('ibl', 'allen_vc_raw')


def load(tag, only=None):
    out = {}
    for name, stem in ARMS:
        if only and name not in only:
            continue
        per = {}
        for k in range(5):
            p = os.path.join(cfg.ROOT, 'probs', '%s%d__%s.pkl' % (stem, k, tag))
            if not os.path.exists(p):
                continue
            d = pickle.load(open(p, 'rb'))
            trans = np.load(os.path.join(cfg.ROOT, 'runs', '%s%d' % (stem, k), 'transitions.npy'))
            for u, r in d['units'].items():
                r = dict(r)
                r['trans'] = trans
                per[u] = r
        if per:
            out[name] = per
    return out


def score(P, r, trans, offs, C, viterbi=True):
    t = np.asarray(r['truth']).astype(int)
    depth = np.asarray(r['depth'], float)
    pitch = float(np.median(np.diff(depth))) if len(depth) > 1 else 20.0
    pred = DEC.viterbi(P, DEC.for_spacing(trans, pitch)) if viterbi else P.argmax(1)
    s = CR.unit_scores(pred, t, pitch, C)
    s.update(CR.shift_scores(pred, t, pitch))
    o = float((offs.get(r['source']) or {}).get('apply_ca1_um') or 0.0)
    tc = CR.moved(t, int(round(o / max(pitch, 1.0)))) if o else t
    s.update({'c_' + k: v for k, v in CR.unit_scores(pred, tc, pitch, C).items()})
    return s


def pooled(rows, keys=('tol1', 'cell_tol1', 'c_tol1', 'shift_tol1')):
    out = {'probes': len(rows)}
    for k in keys:
        v = [r[k] for r in rows if r.get(k) is not None]
        out[k] = float(np.mean(v)) if v else None
    v = sorted(r['tol1'] for r in rows)
    out['worst10'] = float(np.mean(v[:max(1, len(v) // 10)])) if v else None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', default='main')
    ap.add_argument('--out', default=os.path.join(cfg.ROOT, 'offline_study.md'))
    ap.add_argument('--arms', default='', help='comma list of arm names to use (default: every arm with dumps)')
    a = ap.parse_args()
    C = CR.common()
    op = os.path.join(cfg.ROOT, 'atlas_offsets.json')
    offs = json.load(open(op if os.path.exists(op) else os.path.join(cfg.V3, 'atlas_offsets.json')))['sources']
    D = load(a.tag, set(a.arms.split(',')) if a.arms else None)
    names = list(D)
    common = sorted(set.intersection(*[set(D[n]) for n in names])) if names else []
    print('arms', names, 'probes in common', len(common), flush=True)
    res = {}

    def run(label, members, views=('plain',), viterbi=True):
        rows_f, rows_l = [], []
        for u in common:
            Ps = [np.mean([D[m][u]['P'][v] for v in views], 0) for m in members]
            P = np.mean(Ps, 0)
            trans = np.mean([D[m][u]['trans'] for m in members], 0)
            s = score(P, D[members[0]][u], trans, offs, C, viterbi)
            (rows_f if D[members[0]][u]['source'] in FULL else rows_l).append(s)
        res[label] = {'full': pooled(rows_f), 'lfp': pooled(rows_l)}
        f, l_ = res[label]['full'], res[label]['lfp']
        print('%-40s full %s | lfp %s' % (label, json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in f.items()}),
                                         json.dumps({k: (round(v, 3) if isinstance(v, float) else v) for k, v in l_.items()})), flush=True)
    for n in names:
        run('%s, each contact alone' % n, [n], viterbi=False)
        run('%s, anatomical order' % n, [n])
        run('%s, 3 views averaged' % n, [n], views=('plain', 'car', 'lp'))
    plain = [n for n in names if 'anc' not in n]
    for k in range(2, len(plain) + 1):
        for combo in itertools.combinations(plain, k):
            run('ensemble %s' % ' + '.join(combo), list(combo))
    if len(names) > 1:
        run('ensemble of every arm', names)
        run('ensemble of every arm, 3 views', names, views=('plain', 'car', 'lp'))
    lines = ['# Offline study: ensembles, views and decoding on the main test (five folds, probes like ours)', '',
             'Within one contact / cell rows / physiology frame / best shift / worst tenth of probes.', '',
             '| Combination | Full band (IBL, Allen VC) | LFP only (VBN, OpenScope, SHIELD) |', '|---|---|---|']
    f = lambda d: '%d: %s / %s / %s / %s / %s' % (d['probes'], *['-' if d.get(k) is None else '%.1f' % (100 * d[k])  # noqa: E731
                                                                for k in ('tol1', 'cell_tol1', 'c_tol1', 'shift_tol1', 'worst10')])
    for k, v in res.items():
        lines.append('| %s | %s | %s |' % (k, f(v['full']), f(v['lfp'])))
    open(a.out, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    json.dump(res, open(a.out.replace('.md', '.json'), 'w'), indent=1)
    print('wrote', a.out)


if __name__ == '__main__':
    main()
