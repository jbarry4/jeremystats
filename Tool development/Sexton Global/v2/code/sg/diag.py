# -*- coding: utf-8 -*-
"""Where the per-bin calls go wrong (small CPU job or login-node check).

    python -m sg.diag --tag g1 --split fold0_s0 [--level div|cosmos|beryl] [--family ibl]

Prints, per true class: bins, recall, and the three classes it is most often called instead; then recall by
depth below the brain surface, by distance to the nearest boundary of the true class, and by source.
"""
import argparse
import json
import os
from collections import Counter, defaultdict

import numpy as np

from . import cfg, dataset as D, onto


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', required=True)
    ap.add_argument('--split', required=True)
    ap.add_argument('--level', default='div')
    ap.add_argument('--family', default='')
    ap.add_argument('--top', type=int, default=25)
    a = ap.parse_args()
    run = os.path.join(cfg.RUNS, a.tag, a.split)
    z = np.load(os.path.join(run, 'preds.npz'))
    keys = list(z['keys'])
    frame = json.load(open(os.path.join(run, 'metrics.json')))['args'].get('frame', 'published')
    sh = {s.key: s for s in D.load_all(sorted({k.split('/')[0] for k in keys}), frame=frame)}
    names = {'div': lambda i: onto.DIV_NAMES[i],
             'cosmos': lambda i: onto.acronym(int(onto.cosmos_classes()[i])),
             'beryl': lambda i: onto.acronym(int(onto.beryl_classes()[i]))}[a.level]
    tot = Counter()
    hit = Counter()
    conf = defaultdict(Counter)
    by_depth = defaultdict(lambda: [0, 0])
    by_edge = defaultdict(lambda: [0, 0])
    by_src = defaultdict(lambda: [0, 0])
    by_tier = defaultdict(lambda: [0, 0])
    by_lab = defaultdict(lambda: [0, 0])
    by_shank = []
    for i, k in enumerate(keys):
        s = sh.get(k)
        if s is None or (a.family and s.family != a.family):
            continue
        lab = getattr(s, a.level)
        pr = z['%s_%d' % (a.level, i)].astype(np.float32).argmax(1)
        inb = np.flatnonzero(s.div > 0)
        top = inb.min() if len(inb) else 0  # first in-brain bin from the top (bins are dorsal first)
        for j in np.flatnonzero(lab >= 0):
            t, p = int(lab[j]), int(pr[j])
            tot[t] += 1
            ok = t == p
            hit[t] += ok
            if not ok:
                conf[t][p] += 1
            dd = max(0, j - top) * cfg.BIN_UM
            by_depth[int(dd // 1000)][0] += ok
            by_depth[int(dd // 1000)][1] += 1
            # distance (bins) to the nearest bin with another label
            other = np.flatnonzero((lab != t) & (lab >= 0))
            e = int(np.min(np.abs(other - j))) if len(other) else 99
            eb = 0 if e <= 1 else 1 if e <= 3 else 2 if e <= 8 else 3
            by_edge[eb][0] += ok
            by_edge[eb][1] += 1
            by_src[s.source][0] += ok
            by_src[s.source][1] += 1
            tier = '%s/%s' % (s.source, s.meta.get('precision') or s.tier)
            by_tier[tier][0] += ok
            by_tier[tier][1] += 1
            lab_name = s.meta.get('lab') or s.source
            by_lab[lab_name][0] += ok
            by_lab[lab_name][1] += 1
        m = lab >= 0
        if m.any():
            by_shank.append(float((pr[m] == lab[m]).mean()))
    print('level', a.level, 'family', a.family or 'all', 'bins', sum(tot.values()),
          'accuracy %.3f' % (sum(hit.values()) / max(1, sum(tot.values()))))
    for t, n in tot.most_common(a.top):
        c = ', '.join('%s %.0f%%' % (names(p), 100 * m / n) for p, m in conf[t].most_common(3))
        print('  %-14s bins %6d recall %5.1f%%   called instead: %s' % (names(t), n, 100 * hit[t] / n, c))
    print('by depth below the brain surface (mm):',
          {k: '%.1f%% of %d' % (100 * v[0] / v[1], v[1]) for k, v in sorted(by_depth.items())})
    print('by distance to a boundary (0: <=40 um, 1: <=120, 2: <=320, 3: farther):',
          {k: '%.1f%% of %d' % (100 * v[0] / v[1], v[1]) for k, v in sorted(by_edge.items())})
    print('by source:', {k: '%.1f%% of %d' % (100 * v[0] / v[1], v[1]) for k, v in sorted(by_src.items())})
    print('by source and histology precision:',
          {k: '%.1f%% of %d' % (100 * v[0] / v[1], v[1]) for k, v in sorted(by_tier.items())})
    print('by lab:', {k: '%.1f%% of %d' % (100 * v[0] / v[1], v[1]) for k, v in sorted(by_lab.items())})
    if by_shank:
        q = np.percentile(by_shank, [10, 25, 50, 75, 90])
        print('per-shank accuracy percentiles 10/25/50/75/90: %s; shanks under 30%%: %d of %d' % (
            ' '.join('%.1f' % (100 * v) for v in q), sum(1 for v in by_shank if v < 0.3), len(by_shank)))


if __name__ == '__main__':
    main()
