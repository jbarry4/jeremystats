# -*- coding: utf-8 -*-
"""Hold-out-anchor check (TRACK_ANCHORED.md 5b): how far the detected landmark sits from where the model places
its layer feature, in um, per anchor and source: the main histology-free accuracy measure.

    python -I tools/anchor_check.py <run> [<run> ...] [--step N] [--out <file>]

From a run's development evaluation (dev_<step>.json: the predicted layer of every row of every development
unit), per unit and anchor: the predicted feature (the centre of the predicted class's longest run, or the
border between the predicted upper and lower classes) against the landmark that the recording's own v2
features found plus the anchor's literature offset (sexton/anchors.py). Anchors in the run's loss
(runs/<run>/anchors.json) are reported apart and never count as its validation.
"""
import argparse
import json
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import anchors as A, cfg, data as D  # noqa: E402
from sexton.labels import common  # noqa: E402


def runs_of(mask):
    idx = np.flatnonzero(mask)
    return np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1) if len(idx) else []


def predicted(pred, depth, aid, CI):
    _, kind, up, lo, _, _ = A.SPECS[aid]
    if kind == 'centre':
        rr = runs_of(np.isin(pred, [CI[c] for c in up]))
        return float(depth[max(rr, key=len)].mean()) if rr else None
    upm = np.isin(pred, [CI[c] for c in up])
    lom = np.isin(pred, [CI[c] for c in lo])
    for r in range(len(pred) - 1):  # the first place an upper row sits directly above a lower row
        if upm[r] and lom[r + 1]:
            return 0.5 * float(depth[r] + depth[r + 1])
    return None


def check_run(run, index, CI, step=0, cache=None):
    """One run's hold-out-anchor report from its evaluation at step (0: the last), or None without one."""
    cache = {} if cache is None else cache
    rdir = os.path.join(cfg.ROOT, 'runs', run)
    fs = sorted(f for f in os.listdir(rdir) if f.startswith('dev_')) if os.path.isdir(rdir) else []
    if not fs:
        return None
    f = ('dev_%06d.json' % step) if step else fs[-1]
    d = json.load(open(os.path.join(rdir, f)))
    aj = os.path.join(rdir, 'anchors.json')
    used = json.load(open(aj)) if os.path.exists(aj) else {}
    # anchors that shaped the run (its loss, or its candidate priors) never count as its validation
    in_loss = set(used.get('in_loss', [])) | set(used.get('dv_guess', []))
    dist = defaultdict(list)
    for u in d['units']:
        rec = index.get((u['source'], u['unit']))
        if rec is None or 'pred' not in u:
            continue
        if rec['dir'] not in cache:
            if not os.path.exists(os.path.join(rec['dir'], 'features.npz')):  # spike-band-only sources: no LFP
                cache[rec['dir']] = (None, {})
                continue
            rows = np.load(os.path.join(rec['dir'], 'rows.npz'))
            cache[rec['dir']] = (np.asarray(rows['depth_um'], float), A.anchors_for_dir(rec['dir']))
        depth, anc = cache[rec['dir']]
        pred = np.asarray(u['pred'])
        if depth is None or len(pred) != len(depth):
            continue
        for aid, (lm, _w) in anc.items():
            v = predicted(pred, depth, aid, CI)
            if v is None:
                continue
            dist[(aid, u['source'])].append(v - (lm + A.SPECS[aid][4]))
    rows = []
    for (aid, src), v in sorted(dist.items()):
        v = np.abs(np.array(v, float))
        rows.append({'anchor': aid, 'source': src, 'n': int(len(v)), 'median_um': float(np.median(v)),
                     'p90_um': float(np.percentile(v, 90)), 'spread_um': A.SPECS[aid][5],
                     'within_spread': float(np.mean(v <= A.SPECS[aid][5])),
                     'role': 'IN LOSS (not a check)' if aid in in_loss else 'held out'})
    allp = defaultdict(list)
    for (aid, src), v in dist.items():
        allp[aid] += list(np.abs(v))
    pooled = {aid: {'n': len(v), 'median_um': float(np.median(v)), 'p90_um': float(np.percentile(v, 90)),
                    'role': 'IN LOSS' if aid in in_loss else 'held out'} for aid, v in sorted(allp.items())}
    return {'eval': f, 'step': d.get('step'), 'in_loss': sorted(in_loss), 'pooled': pooled, 'by_source': rows}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('runs', nargs='+')
    ap.add_argument('--step', type=int, default=0, help='evaluation step (default: the last)')
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    CI = common().CI
    index = {(r['source'], r['unit']): r for r in D.build_index()}
    report = {}
    cache = {}
    for run in a.runs:
        rep = check_run(run, index, CI, a.step, cache)
        if rep is None:
            print(run, 'no evaluation yet')
            continue
        report[run] = rep
        print('%s (%s): anchors that shaped it %s' % (run, rep['eval'], rep['in_loss'] or 'none'))
        for aid, v in rep['pooled'].items():
            print('   %s %-9s n %4d  median %5.0f um  90th %5.0f um  (literature spread %3.0f)  %s' % (
                aid, A.SPECS[aid][0], v['n'], v['median_um'], v['p90_um'], A.SPECS[aid][5], v['role']))
    if a.out:
        json.dump(report, open(a.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
