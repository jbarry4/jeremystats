# -*- coding: utf-8 -*-
"""Read a sweep's metrics and apply the recipe rule declared in STATUS.md (VACC, light).

    python -m sg.sweep gA gB gC gD gE gF [--seed 0] [--splits fold0,...,holdout_allen]

Rule (declared 12-25 00:50, before any sweep result): the kept recipe has the highest mean, over the 7 splits,
of Beryl exact accuracy per bin against the published labels (scores_published if present, else scores); a tie
within 0.5 points goes to the simpler recipe (the order given on the command line, simplest first).
Writes <store>/runs/sweep_<tags>.json and prints one table.
"""
import argparse
import json
import os

import numpy as np

from . import cfg

SPLITS = 'fold0,fold1,fold2,fold3,fold4,holdout_ibl,holdout_allen'


def read(tag, split, seed):
    p = os.path.join(cfg.RUNS, tag, '%s_s%d' % (split, seed), 'metrics.json')
    if not os.path.exists(p):
        return None
    return json.load(open(p))


def pub(m):
    return m.get('scores_published') or m['scores']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('tags', nargs='+')
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--splits', default=SPLITS)
    a = ap.parse_args()
    splits = a.splits.split(',')
    rows = {}
    for tag in a.tags:
        r = {'splits': {}, 'missing': []}
        for sp in splits:
            m = read(tag, sp, a.seed)
            if m is None:
                r['missing'].append(sp)
                continue
            P, S = pub(m), m['scores']
            r['splits'][sp] = {
                'beryl_pub': P['beryl']['exact'], 'div_pub': P['div']['exact'], 'cosmos_pub': P['cosmos']['exact'],
                'layer_pub': P['layer']['exact'], 'beryl_k1_pub': P['beryl']['k1'], 'div_k1_pub': P['div']['k1'],
                'beryl_frame': S['beryl']['exact'], 'div_frame': S['div']['exact'],
                'beryl_bal_pub': P['beryl']['balanced'], 'div_bal_pub': P['div']['balanced'],
                'by_family_beryl_pub': {f: v['exact'] for f, v in P['beryl']['by_family'].items()},
                'by_family_div_pub': {f: v['exact'] for f, v in P['div']['by_family'].items()},
                'by_source_div_pub': P['div']['by_source'], 'by_source_beryl_pub': P['beryl']['by_source'],
                'n_train': m['n_train'], 'n_valid': m['n_valid'], 'seconds': m['seconds'], 'args': m['args']}
        got = list(r['splits'].values())
        if got:
            for k in ('beryl_pub', 'div_pub', 'cosmos_pub', 'layer_pub', 'beryl_k1_pub', 'div_k1_pub',
                      'beryl_frame', 'div_frame', 'beryl_bal_pub', 'div_bal_pub'):
                r['mean_' + k] = float(np.mean([g[k] for g in got]))
            for lev in ('beryl', 'div'):
                fam = {}
                for g in got:
                    for f, v in g['by_family_%s_pub' % lev].items():
                        fam.setdefault(f, []).append(v)
                r['mean_by_family_%s_pub' % lev] = {f: float(np.mean(v)) for f, v in fam.items()}
        rows[tag] = r
    complete = [t for t in a.tags if not rows[t]['missing']]
    pick = None
    if complete:
        best = max(rows[t]['mean_beryl_pub'] for t in complete)
        pick = next(t for t in a.tags if t in complete and rows[t]['mean_beryl_pub'] >= best - 0.005)
    out = {'rule': 'max mean Beryl exact (published labels) over %s, seed %d; ties within 0.5 points -> simpler '
                   '(command-line order)' % (a.splits, a.seed),
           'order': a.tags, 'complete': complete, 'pick': pick, 'recipes': rows}
    cfg.atomic_json(os.path.join(cfg.RUNS, 'sweep_%s.json' % '_'.join(a.tags)), out)
    hdr = '%-5s %6s %6s %6s %6s %6s | %s' % ('tag', 'beryl', 'div', 'cosmos', 'layer', 'b_frm', 'per split beryl (pub)')
    print(hdr)
    for t in a.tags:
        r = rows[t]
        if not r['splits']:
            print('%-5s missing all' % t)
            continue
        per = ' '.join('%s=%.1f' % (sp.replace('holdout_', 'h_'), 100 * r['splits'][sp]['beryl_pub'])
                       for sp in splits if sp in r['splits'])
        print('%-5s %6.1f %6.1f %6.1f %6.1f %6.1f | %s%s' % (
            t, 100 * r['mean_beryl_pub'], 100 * r['mean_div_pub'], 100 * r['mean_cosmos_pub'],
            100 * r['mean_layer_pub'], 100 * r['mean_beryl_frame'], per,
            ('  MISSING ' + ','.join(r['missing'])) if r['missing'] else ''))
    for t in a.tags:
        if rows[t]['splits']:
            print(t, 'family div', {f: round(100 * v, 1) for f, v in rows[t]['mean_by_family_div_pub'].items()},
                  'family beryl', {f: round(100 * v, 1) for f, v in rows[t]['mean_by_family_beryl_pub'].items()})
    print('pick:', pick)


if __name__ == '__main__':
    main()
