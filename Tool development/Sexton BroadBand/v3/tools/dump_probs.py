# -*- coding: utf-8 -*-
"""Round 6, offline track: per-row layer probabilities of finished runs on their own development probes, so
ensembles, test-time views and decoders can be compared without training anything.

    python -I tools/dump_probs.py --runs r4_L_both_f0,r4_L_both_f1 [--ckpt last.pt] [--views plain,car,lp]
                                  [--tiers A] [--windows 12] [--out <root>/probs]

For each run: its development probes (the held-out fold's mice, or the held-out lab with --loso runs), never a
test mouse; tier A by default (hand labels). The last weights (last.pt), not best.pt, which was picked on these
same probes. Views (test-time augmentation), each over the same windows:
  plain  as scored in training (sexton/train.py predict_unit)
  car    common-average re-referenced (good rows)
  lp     the 400 Hz low-pass (the model's 1 kHz training view)
  nofast the spike-band envelopes hidden
Writes <out>/<run>.pkl: {unit: {source, tier, fold, depth, truth, bad, P: {view: (R, 16)}}}.
"""
import argparse
import json
import os
import pickle
import sys
import time

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg, data as D, runload  # noqa: E402
from sexton.train import to_dev  # noqa: E402


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


@torch.no_grad()
def predict_views(model, u, norm, n_feat, dev, views, n_windows=12, no_raw=False):
    """predict_unit (sexton/train.py) with test-time views applied to the same samples."""
    R = len(u.depth)
    K = model.h_layer.out_features
    out = {v: np.zeros((R, K)) for v in views}
    cnt = np.zeros(R)
    nw = u.lfp.shape[0] if u.lfp is not None else u.fast.shape[0]
    wins = np.unique(np.linspace(0, nw - 1, min(n_windows, nw)).round().astype(int))
    starts = [0] if R <= D.R_MAX else list(range(0, R - D.R_MAX + 1, D.R_MAX // 2)) + [R - D.R_MAX]
    rng = np.random.default_rng(0)
    for a in sorted(set(starts)):
        for w in wins:
            s0 = D.make_sample(u, int(w), rng, train=False, n_feat=n_feat, norm=norm, views=False, r_max=R,
                               no_raw=no_raw)
            for k in ('lfp', 'fast', 'feat', 'fmask', 'depth', 'bad', 'soft', 'soft_w', 'layer', 'sub', 'reg'):
                s0[k] = s0[k][a:a + D.R_MAX]
            s0['depth'] = s0['depth'] - s0['depth'][0]
            s0['n'] = len(s0['depth'])
            n = s0['n']
            for v in views:
                s = dict(s0)
                if v == 'car' and s['meta'][0] > 0:
                    good = s['bad'] < 0.5
                    X = s['lfp'].copy()
                    if good.any():
                        X[good] = X[good] - X[good].mean(0, keepdims=True)
                    s['lfp'] = X
                elif v == 'lp' and s['meta'][0] > 0:
                    s['lfp'] = D.lowpass_1k(s['lfp'])
                    s['meta'] = s['meta'].copy()
                    s['meta'][2] = min(s['meta'][2], 500.0 / 625.0)
                elif v == 'nofast':
                    s['fast'] = np.zeros_like(s['fast'])
                    s['meta'] = s['meta'].copy()
                    s['meta'][1] = 0.0
                b = to_dev(D.collate([s]), dev)
                with torch.autocast(device_type=dev.type, dtype=torch.bfloat16, enabled=dev.type == 'cuda'):
                    o = model(b)
                out[v][a:a + n] += torch.softmax(o['layer'].float(), -1)[0, :n].cpu().numpy()
            cnt[a:a + n] += 1
    return {v: (P / np.maximum(cnt, 1)[:, None]).astype(np.float32) for v, P in out.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--runs', required=True)
    ap.add_argument('--ckpt', default='last.pt')
    ap.add_argument('--views', default='plain,car,lp')
    ap.add_argument('--tiers', default='A')
    ap.add_argument('--windows', type=int, default=12)
    ap.add_argument('--threads', type=int, default=0)
    ap.add_argument('--out', default=os.path.join(cfg.ROOT, 'probs'))
    ap.add_argument('--all-pitch', action='store_true', help='also probes coarser than 55 um (four-shank 000165)')
    ap.add_argument('--sources', default='', help='only these sources (e.g. the main-test sets)')
    ap.add_argument('--like-ours', action='store_true', help='only probes labelled with both CA1 pyramidale and the '
                                                            'granule layer')
    ap.add_argument('--tag', default='', help='suffix for the output file (several dumps of one run)')
    a = ap.parse_args()
    if a.threads:
        torch.set_num_threads(a.threads)
    os.makedirs(a.out, exist_ok=True)
    views = a.views.split(',')
    tiers = set(a.tiers.split(','))
    for run in a.runs.split(','):
        op = os.path.join(a.out, run + (('__' + a.tag) if a.tag else '') + '.pkl')
        if os.path.exists(op):
            log(run, 'done already')
            continue
        R_ = runload.load(run, a.ckpt, dev=torch.device('cpu'))
        args = R_['args']
        keep = set(json.load(open(os.path.join(R_['rdir'], 'units.json')))['all'])
        idx = [r for r in D.build_index() if not r['test'] and '%s/%s' % (r['source'], r['unit']) in keep
               and not r.get('pretrain_only') and r['tier'] in tiers]
        if args.get('loso'):
            lo = set(args['loso'].split(','))
            dv = [r for r in idx if r['source'] in lo]
        else:
            dv = [r for r in idx if r['fold'] == int(args.get('fold', 0))]
        res = {}
        t0 = time.time()
        if a.sources:
            dv = [r for r in dv if r['source'] in a.sources.split(',')]
        for r in dv:
            u = D.Unit(r)
            if not (u.layer >= 0).any():
                continue
            if not a.all_pitch and len(u.depth) > 1 and float(np.median(np.diff(u.depth))) > 55:
                continue
            if a.like_ours:
                sys.path.insert(0, cfg.V1) if cfg.V1 not in sys.path else None
                import common as C
                if not ((u.layer == C.CI['ca1sp']).any() and (u.layer == C.CI['gcl']).any()):
                    continue
            P = predict_views(R_['model'], u, R_['norm'], R_['n_feat'], R_['dev'], views, a.windows,
                              no_raw=args.get('no_raw', False))
            res[r['unit']] = {'source': r['source'], 'tier': r['tier'], 'fold': r['fold'], 'subject': r['subject'],
                              'depth': np.asarray(u.depth, np.float32), 'truth': np.asarray(u.layer, np.int16),
                              'bad': np.asarray(u.bad, bool), 'P': P}
        tmp = op + '.tmp'
        with open(tmp, 'wb') as f:
            pickle.dump({'run': run, 'ckpt': a.ckpt, 'step': R_['step'], 'args': args, 'views': views,
                         'units': res}, f)
        os.replace(tmp, op)
        log(run, 'step', R_['step'], len(res), 'probes in %.0f s' % (time.time() - t0))


if __name__ == '__main__':
    main()
