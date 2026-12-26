# -*- coding: utf-8 -*-
"""Does training on our lab cost anything on the public recordings like ours? (12-16)

The lab runs (train.py --lab) start from r4_LancRed_f0 (size L + reduced anchors, public fold 0 held out) and never see
public fold 0's mice either, so they can all be scored on the same public development probes as r4_LancRed_f0: the
main-test sets (IBL, Allen VC raw, VBN, OpenScope, SHIELD), probes like ours, published atlas labels (tier B).

    python -I tools/lab_public_check.py --runs lab_B_onlyFT_k0,...,lab_C_mixFT_k3

Reads <root>/probs/<run>__main.pkl (tools/dump_probs.py --tiers B --like-ours --sources <main sets> --tag main
--views plain) and r4_LancRed_f0__main.pkl; scores each run on the probes it shares with r4_LancRed_f0, the way
tools/offline_study.py does (within one contact and cell-layer rows against the published labels, the same in the
physiology frame, and with one best shift per probe). Writes <root>/lab/public_check.json.
"""
import argparse
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from sexton import cfg  # noqa: E402
import offline_study as OS  # noqa: E402

FULL = ('ibl', 'allen_vc_raw')


def load(run):
    d = pickle.load(open(os.path.join(cfg.ROOT, 'probs', run + '__main.pkl'), 'rb'))
    trans = np.load(os.path.join(cfg.ROOT, 'runs', run, 'transitions.npy'))
    return d['units'], trans


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runs', required=True)
    ap.add_argument('--base', default='r4_LancRed_f0')
    a = ap.parse_args()
    sys.path.insert(0, cfg.V1)
    import common as C
    op = os.path.join(cfg.ROOT, 'atlas_offsets.json')
    offs = json.load(open(op if os.path.exists(op) else os.path.join(cfg.V3, 'atlas_offsets.json')))['sources']
    base_u, base_t = load(a.base)
    out = {'base': a.base, 'runs': {}}
    lines = ['| Run | probes | full band: within 1 / cell rows | LFP only: within 1 / cell rows | physiology frame within 1 | '
             'best shift within 1 |', '|---|---|---|---|---|---|']

    def table(name, units, trans, common):
        rows = []
        for u in common:
            r = units[u]
            s = OS.score(r['P']['plain'], r, trans, offs, C)
            s['source'] = r['source']
            rows.append(s)
        full = OS.pooled([r for r in rows if r['source'] in FULL])
        lfp = OS.pooled([r for r in rows if r['source'] not in FULL])
        allp = OS.pooled(rows)
        f = lambda v: '-' if v is None else '%.1f' % (100 * v)  # noqa: E731
        lines.append('| %s | %d | %s / %s | %s / %s | %s | %s |' % (name, len(rows), f(full['tol1']), f(full['cell_tol1']),
                                                                   f(lfp['tol1']), f(lfp['cell_tol1']),
                                                                   f(allp['c_tol1']), f(allp['shift_tol1'])))
        return {'full': full, 'lfp': lfp, 'all': allp}
    runs = [r for r in a.runs.split(',') if r and os.path.exists(os.path.join(cfg.ROOT, 'probs', r + '__main.pkl'))]
    common = set(base_u)
    loaded = {}
    for r in runs:
        loaded[r] = load(r)
        common &= set(loaded[r][0])
    common = sorted(common)
    out['probes'] = common
    out['runs'][a.base] = table(a.base + ' (public only)', base_u, base_t, common)
    for r in runs:
        out['runs'][r] = table(r, loaded[r][0], loaded[r][1], common)
    os.makedirs(os.path.join(cfg.ROOT, 'lab'), exist_ok=True)
    json.dump(out, open(os.path.join(cfg.ROOT, 'lab', 'public_check.json'), 'w'), indent=1, default=float)
    open(os.path.join(cfg.ROOT, 'lab', 'public_check.md'), 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
