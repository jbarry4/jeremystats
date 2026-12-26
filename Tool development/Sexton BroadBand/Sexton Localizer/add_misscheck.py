# -*- coding: utf-8 -*-
"""Add the Hit-or-Miss check (engine/misscheck.py, 2026-12-17) to saved localizations that have a dentate-spike reading,
without recomputing anything else (refresh_evidence.py recomputes every evidence panel).

    python add_misscheck.py [--ids a,b] [--all]
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from engine import core  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--ids', default='')
    ap.add_argument('--all', action='store_true')
    a = ap.parse_args()
    cfg = core.load_config()
    core.setup(cfg)
    from engine import jobs, misscheck
    ids = [x for x in a.ids.split(',') if x] or [x['id'] for x in jobs.library(cfg)]
    for rid in ids:
        L = jobs.load(cfg, rid)
        ds, d = L.get('ds'), L.get('shard')
        if not ds or not d or not os.path.isdir(d):
            print(rid, 'no dentate-spike reading or no shard; skipped')
            continue
        try:
            ds['miss_check'] = misscheck.check(d, ds)
        except Exception as e:  # noqa: BLE001
            ds['miss_check'] = {'verdict': None, 'why': 'the check failed: %s' % e}
        jobs.save(cfg, L)
        print(rid, ds['miss_check'].get('verdict'))


if __name__ == '__main__':
    main()
