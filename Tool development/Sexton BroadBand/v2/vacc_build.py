# -*- coding: utf-8 -*-
"""On the VACC: build packs of one dataset from the temp copy and compute features.

    SEXTON_NETROOT=<temp>/Sexton Data SEXTON_EROOT=$TMPDIR SEXTON_FEATS=<temp>/sexton_v2/feats \
        python vacc_build.py openscope [--shard i/n] [--redo]
"""
import argparse
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths as P  # noqa: E402
import packs  # noqa: E402
import features as FT  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('dataset')
    ap.add_argument('--shard', default='0/1')
    ap.add_argument('--redo', action='store_true')
    a = ap.parse_args()
    jobs_f, build = packs.BUILDERS[a.dataset]
    folder = {'ibl_agg': 'ibl'}.get(a.dataset, a.dataset)
    i, n = (int(v) for v in a.shard.split('/'))
    jobs = jobs_f()[i::n]
    od = os.path.join(P.FEATS, folder)
    os.makedirs(od, exist_ok=True)
    for k, j in enumerate(jobs):
        try:
            msg = build(j)
        except Exception as e:  # noqa: BLE001
            msg = 'FAIL %s: %s' % (type(e).__name__, e)
        for npz in __import__('glob').glob(os.path.join(P.PACKS, folder, '*.npz')):
            rid = os.path.basename(npz)[:-4]
            op = os.path.join(od, rid + '.npz')
            if os.path.exists(op) and not a.redo:
                continue
            try:
                msg += ' | ' + FT.compute(npz, op)
            except Exception as e:  # noqa: BLE001
                msg += ' | FEATURES FAIL %s: %s' % (type(e).__name__, e)
            for f in (npz, npz.replace('.npz', '.lfp.npy')):
                if os.path.exists(f):
                    os.remove(f)
        print(time.strftime('%H:%M:%S'), '%d/%d' % (k + 1, len(jobs)), msg, flush=True)


if __name__ == '__main__':
    main()
