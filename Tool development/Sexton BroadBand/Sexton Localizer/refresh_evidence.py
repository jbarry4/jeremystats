# -*- coding: utf-8 -*-
"""Recompute the evidence panels of saved localizations with the current evidence code (the calls are kept).

    python refresh_evidence.py [--ids a,b] [--all]

Used after a change to engine/evidence.py (2026-12-15: the CSD's odd-contact check was tightened, so a real theta
sink is no longer mistaken for a bad contact). Reads each localization's built shard from the workspace.
"""
import argparse
import os
import sys

import numpy as np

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
    from engine import evidence, guard, jobs, localize
    from sexton import data as D
    ids = [x for x in a.ids.split(',') if x] or [x['id'] for x in jobs.library(cfg)]
    for rid in ids:
        L = jobs.load(cfg, rid)
        d = L.get('shard')
        if not d or not os.path.isdir(d):
            print(rid, 'no shard; skipped')
            continue
        u = D.Unit(localize.shard_rec(d), purpose='score')
        depth = np.array([r['depth_um'] for r in L['probe']['rows']], float)
        ev = evidence.compute(d, unit=u, depth=depth)
        P = np.asarray(L['result']['P'], float)
        agr = evidence.agreement(u, P, depth, L['result']['classes'])
        anchored = bool((L.get('model') or {}).get('anchored'))
        for x in agr:
            x['in_training_loss'] = bool(anchored and x['anchor'] in ('A01', 'A03', 'A04'))
        L['evidence'], L['agreement'] = ev, agr
        if L.get('source_path') and not str(L.get('kind', '')).startswith('live'):
            ok = (L.get('guard') or {}).get('goahead')  # a listed mutant read with the user's go-ahead keeps the record
            L['guard'] = guard.check(L['source_path'], cfg['exclusions_csv'])
            if ok and L['guard'].get('status') == 'listed-mutant':
                L['guard'] = dict(L['guard'], goahead=ok, text=L['guard']['text'] + ' Read anyway, for scoring only: ' + ok)
        if (L.get('ds') or {}).get('ok') is not None:
            from engine import misscheck
            try:
                L['ds']['miss_check'] = misscheck.check(d, L['ds'])
            except Exception as e:  # noqa: BLE001
                L['ds']['miss_check'] = {'verdict': None, 'why': 'the check failed: %s' % e}
        jobs.save(cfg, L)
        print(rid, 'refreshed; CSD left out:', (ev.get('theta_csd') or {}).get('excluded_rows'))


if __name__ == '__main__':
    main()
