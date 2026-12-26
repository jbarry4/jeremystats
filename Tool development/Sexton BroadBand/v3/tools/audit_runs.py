# -*- coding: utf-8 -*-
"""Contamination audit: for every run in <store>/runs, which recordings on EXCLUDED_MUTANTS.csv it read.

    python -I tools/audit_runs.py [--root <store>/runs] [--out audit_runs.json]

A run's units.json lists every unit its index held (training and development; for --pretrain runs, the
pretraining units too); its feature normalisation, transition matrix, checkpoint choice and development
scores all come from those units, so any listed excluded/pending/score_only unit means the run was exposed.
Runs with no units.json are reported as unknown.
"""
import argparse
import csv
import json
import os
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--root', default=os.path.join(cfg.ROOT, 'runs'))
    ap.add_argument('--csv', default=os.path.join(cfg.V3, 'EXCLUDED_MUTANTS.csv'))
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    ex = {}
    for r in csv.DictReader(open(a.csv, encoding='utf-8')):
        ex['%s/%s' % (r['source'], r['unit'])] = r
    res = {}
    for run in sorted(os.listdir(a.root)):
        up = os.path.join(a.root, run, 'units.json')
        if not os.path.exists(up):
            res[run] = {'state': 'unknown (no units.json)'}
            continue
        uj = json.load(open(up))
        hit = [u for u in uj.get('all', []) if u in ex]
        by = Counter((ex[u]['status'], ex[u]['source']) for u in hit)
        why = defaultdict(int)
        for u in hit:
            why[ex[u]['reason'][:80]] += 1
        args = {}
        ap_ = os.path.join(a.root, run, 'args.json')
        if os.path.exists(ap_):
            args = json.load(open(ap_))
        res[run] = {'state': 'CONTAMINATED' if hit else 'clean', 'units': len(uj.get('all', [])),
                    'excluded_units_read': len(hit), 'by_status_source': {'%s %s' % k: v for k, v in by.items()},
                    'reasons': dict(why), 'pretrain': bool(args.get('pretrain')),
                    'units_from': args.get('units_from', '')}
        print('%-22s %-12s units %5d  excluded read %4d  %s' % (run, res[run]['state'], res[run]['units'],
                                                             len(hit), dict(by)), flush=True)
    if a.out:
        json.dump(res, open(a.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
