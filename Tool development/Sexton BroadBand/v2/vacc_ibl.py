# -*- coding: utf-8 -*-
"""On the VACC: IBL raw LF for one shard of probes, then its pack and features.

    SEXTON_EROOT=<temp>/sexton_ibl  SEXTON_PACKS=$TMPDIR/packs  SEXTON_FEATS=<temp>/sexton_v2/feats \
        python vacc_ibl.py --shard i/n --skip-file skip.txt

The raw LF (.npy/.json) lands in $SEXTON_EROOT/raw/ibl_raw_lf, where the
puller on the lab PC copies it to E: and deletes it; the feature file lands in
SEXTON_FEATS/ibl (small, copied by pull_feats.py).
"""
import argparse
import os
import sys
import time

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths as P  # noqa: E402
import packs  # noqa: E402
import features as FT  # noqa: E402
import fetch_ibl_raw as FR  # noqa: E402


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--shard', default='0/1')
    ap.add_argument('--skip-file', default='')
    ap.add_argument('--features-only', action='store_true',
                    help='raw LF stays node-local and is deleted after the features are made')
    a = ap.parse_args()
    FR.OUT = P.IBL_RAW
    FR.CACHE = os.path.join(os.environ.get('TMPDIR', '/tmp'), 'one_cache')
    FR.CAT = P.CAT
    os.makedirs(FR.OUT, exist_ok=True)
    os.makedirs(FR.CACHE, exist_ok=True)
    skip = set(open(a.skip_file).read().split()) if a.skip_file and os.path.exists(a.skip_file) else set()
    jobs = [j for j in FR.plan()[::-1] if j['pid'] not in skip]
    i, n = (int(v) for v in a.shard.split('/'))
    jobs = jobs[i::n]
    ins = pd.read_csv(os.path.join(P.CAT, 'insertions.csv')).set_index('insertion')
    one = FR.one_api()
    log('shard', a.shard, 'probes', len(jobs))
    for k, j in enumerate(jobs):
        pid = j['pid']
        if os.path.exists(os.path.join(P.FEATS, 'ibl', pid + '.npz')):
            continue
        msg = ''
        for attempt in range(3):
            try:
                msg = FR.fetch_probe(one, j)
                break
            except Exception as e:  # noqa: BLE001
                msg = 'FAIL fetch %s: %s' % (type(e).__name__, e)
                time.sleep(20)
        if msg.startswith('ok') or msg == 'skip':
            try:
                r = ins.loc[pid].copy()
                r['insertion'] = pid
                packs.build_ibl(r)
                npz, _ = packs.out_paths('ibl', pid)
                od = os.path.join(P.FEATS, 'ibl')
                os.makedirs(od, exist_ok=True)
                msg += ' | ' + FT.compute(npz, os.path.join(od, pid + '.npz'))
                os.remove(npz)
            except Exception as e:  # noqa: BLE001
                msg += ' | FEATURES FAIL %s: %s' % (type(e).__name__, e)
        if a.features_only:
            for ext in ('.npy', '.json'):
                f = os.path.join(FR.OUT, pid + ext)
                if os.path.exists(f):
                    os.remove(f)
        log('%d/%d' % (k + 1, len(jobs)), pid, msg)


if __name__ == '__main__':
    main()
