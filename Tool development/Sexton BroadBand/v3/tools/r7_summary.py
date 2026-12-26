# -*- coding: utf-8 -*-
"""Round 7 table: size L plain, + reduced anchors, + anchors and DANN, on IBL and the Allen pipeline held out; the
anchors + DANN five folds on the main test; and the seed check at size S.

    python -I tools/r7_summary.py [--out <root>/r7_summary.md]

Same scoring as tools/r6_summary.py (probes like ours, mean of the last three evaluations) and tools/main_test.py
(five folds pooled). Writes the table and r7_summary.json (the deck's round 7 slide reads it).
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from sexton import cfg  # noqa: E402
import compare_runs as CR  # noqa: E402
import main_test as MT  # noqa: E402
import r6_summary as R6  # noqa: E402

ARMS = [('L', 'r7_L', 'r4_L_both_f'), ('L + reduced anchors', 'r7_Lanc', 'r4_LancRed_f'),
        ('L + reduced anchors + DANN', 'r7_LancDann', 'r7_LancDann_f')]
SEEDS = [('S base, seed 0', 'r6_base'), ('S base, seed 1', 'r7_base_s1'), ('S + DANN, seed 0', 'r6_dann'),
         ('S + DANN, seed 1', 'r7_dann_s1')]


def five_fold(stem, offs, C):
    rows, n_f = [], 0
    for k in range(5):
        last, _ = CR.last_eval(os.path.join(cfg.ROOT, 'runs', '%s%d' % (stem, k)))
        if last is None:
            continue
        n_f += 1
        rows += MT.unit_rows(last, offs, C)
    if not rows:
        return None
    return {'folds': n_f, 'full': MT.pool([r for r in rows if r['source'] in MT.FULL]),
            'lfp': MT.pool([r for r in rows if r['source'] in MT.LFP_ONLY])}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(cfg.ROOT, 'r7_summary.md'))
    a = ap.parse_args()
    C = CR.common()
    op = os.path.join(cfg.ROOT, 'atlas_offsets.json')
    offs = json.load(open(op if os.path.exists(op) else os.path.join(cfg.V3, 'atlas_offsets.json')))['sources']
    f = lambda v: '-' if v is None else '%.1f' % (100 * v)  # noqa: E731
    lines = ['# Round 7 (size L) and the seed check', '',
             '| Arm | IBL held out: within 1 / cell rows (step) | Allen held out | Mean | Five folds: full band within 1 / cell rows; LFP only |',
             '|---|---|---|---|---|']
    out = {'rows': [], 'seeds': []}
    for title, stem, ff in ARMS:
        si = R6.summarize(os.path.join(cfg.ROOT, 'runs', stem + '_loso_ibl'), offs, C)
        sa = R6.summarize(os.path.join(cfg.ROOT, 'runs', stem + '_loso_allen'), offs, C)
        fv = five_fold(ff, offs, C)
        ibl = '-' if si is None else '%s / %s (%d)' % (f(si['mean3']['tol1']), f(si['mean3']['cell_tol1']), si['step'])
        aln = '-' if sa is None else '%s / %s (%d)' % (f(sa['mean3']['tol1']), f(sa['mean3']['cell_tol1']), sa['step'])
        mean = '-' if (si is None or sa is None) else '%.1f' % (50 * (si['mean3']['tol1'] + sa['mean3']['tol1']))
        folds = '-' if fv is None else '%s / %s; %s (%d folds)' % (f(fv['full']['tol1']), f(fv['full']['cell_tol1']),
                                                                    f(fv['lfp']['tol1']), fv['folds'])
        lines.append('| %s | %s | %s | %s | %s |' % (title, ibl, aln, mean, folds))
        out['rows'].append({'arm': title, 'ibl': ibl, 'allen': aln, 'mean': mean, 'folds': folds,
                            'raw': {'ibl': si, 'allen': sa, 'five_fold': fv}})
    lines += ['', '| Seed check (size S) | IBL held out | Allen held out | Mean |', '|---|---|---|---|']
    for title, stem in SEEDS:
        si = R6.summarize(os.path.join(cfg.ROOT, 'runs', stem + '_loso_ibl'), offs, C)
        sa = R6.summarize(os.path.join(cfg.ROOT, 'runs', stem + '_loso_allen'), offs, C)
        if si is None or sa is None:
            continue
        lines.append('| %s | %s | %s | %.1f |' % (title, f(si['mean3']['tol1']), f(sa['mean3']['tol1']),
                                                  50 * (si['mean3']['tol1'] + sa['mean3']['tol1'])))
        out['seeds'].append({'arm': title, 'ibl': si['mean3']['tol1'], 'allen': sa['mean3']['tol1']})
    open(a.out, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    json.dump(out, open(a.out.replace('.md', '.json'), 'w'), indent=1, default=str)
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
