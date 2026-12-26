# -*- coding: utf-8 -*-
"""Move the shards of every excluded or pending recording (v3/EXCLUDED_MUTANTS.csv) out of the training store.

    python -I tools/quarantine.py [--dry]

<store>/shards/<source>/<unit>  ->  <store>/quarantine/<source>/<unit>   (a rename on the same disk; nothing is
deleted: these recordings are the Aim 3 data). Training reads only <store>/shards, and data.Unit refuses the
listed recordings anyway. Writes <store>/quarantine/MOVED.csv (appends) with what moved and when.
"""
import argparse
import csv
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--release', action='store_true',
                    help='move back the shards of recordings the user has since confirmed (status pretrain_ok)')
    a = ap.parse_args()
    q = os.path.join(cfg.ROOT, 'quarantine')
    moved, missing = 0, 0
    log = []
    for r in csv.DictReader(open(os.path.join(cfg.V3, 'EXCLUDED_MUTANTS.csv'), encoding='utf-8')):
        if a.release:
            if r['status'] != 'pretrain_ok':
                continue
            src = os.path.join(q, r['source'], r['unit'])
            dst = os.path.join(cfg.SHARDS, r['source'], r['unit'])
        else:
            if r['status'] not in ('excluded', 'pending'):
                continue
            src = os.path.join(cfg.SHARDS, r['source'], r['unit'])
            dst = os.path.join(q, r['source'], r['unit'])
        if not os.path.isdir(src):
            missing += 1
            continue
        if not a.dry:
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.exists(dst):
                dst = dst + '.dup_%d' % int(time.time())
            os.replace(src, dst)
        moved += 1
        log.append([time.strftime('%Y-%m-%d %H:%M:%S'), r['status'], r['source'], r['unit'], src, dst, r['reason']])
    if log and not a.dry:
        os.makedirs(q, exist_ok=True)
        p = os.path.join(q, 'MOVED.csv')
        new = not os.path.exists(p)
        with open(p, 'a', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            if new:
                w.writerow(['when', 'status', 'source', 'unit', 'from', 'to', 'reason'])
            w.writerows(log)
    print('%s %d shard folders to %s (%d listed recordings had no shard here)' % (
        'would move' if a.dry else 'moved', moved, q, missing))


if __name__ == '__main__':
    main()
