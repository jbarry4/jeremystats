# -*- coding: utf-8 -*-
"""On the VACC: Allen probes from S3 straight to feature files.

    SEXTON_EROOT=$TMPDIR SEXTON_NETROOT=/netfiles/... SEXTON_FEATS=<temp>/sexton_feats \
        python vacc_allen.py --shard i/n [--only allen_vbn] [--min-hpf 30]

Per probe: download the LFP NWB to node-local scratch, build its pack there,
compute its features (written to SEXTON_FEATS/<dataset>/<rid>.npz), delete the
NWB and the pack. Only the feature files (a few MB each) leave the cluster.
"""
import argparse
import glob
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths as P  # noqa: E402
import stream_allen as SA  # noqa: E402
import features as FT  # noqa: E402
import packs  # noqa: E402


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--shard', default='0/1')
    ap.add_argument('--only', default='')
    ap.add_argument('--min-hpf', type=int, default=30)
    ap.add_argument('--skip-file', default='')
    a = ap.parse_args()
    i, n = (int(v) for v in a.shard.split('/'))
    js = SA.jobs(a.min_hpf, a.only)
    skip = set(open(a.skip_file).read().split()) if a.skip_file and os.path.exists(a.skip_file) else set()
    js = [j for j in js if j['rid'] not in skip][i::n]
    log('shard', a.shard, 'probes', len(js))
    for k, j in enumerate(js):
        od = os.path.join(P.FEATS, j['ds'])
        os.makedirs(od, exist_ok=True)
        op = os.path.join(od, j['rid'] + '.npz')
        if os.path.exists(op):
            continue
        msg = SA.run(j)
        if msg.startswith('ok'):
            npz, lfp = packs.out_paths(j['ds'], j['rid'])
            try:
                msg += ' | ' + FT.compute(npz, op)
            except Exception as e:  # noqa: BLE001
                msg += ' | FEATURES FAIL %s: %s' % (type(e).__name__, e)
            for f in (npz, lfp):
                if os.path.exists(f):
                    os.remove(f)
        log('%d/%d' % (k + 1, len(js)), j['ds'], j['rid'], msg)


if __name__ == '__main__':
    main()
