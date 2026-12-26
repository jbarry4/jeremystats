# -*- coding: utf-8 -*-
"""Per-row argmax against the anatomical-order decoders on a finished run's development units.

    python -I tools/decode_check.py --run <run> [--ckpt best.pt] [--windows 12] [--out <file>]

Each development unit is read once (sexton/train.predict_unit); its path is then decoded three ways: per-row
argmax, Viterbi with the posteriors as emissions (what evaluate() reports as v_*), and Viterbi with scaled
likelihoods (posteriors over the chain's own layer frequencies, decode.stationary). Scored as in training
(exact, within one contact, cell layers, band centres for CA1 pyramidale and the granule layer), pooled over all
units, the H3-like ones, tier A, tier A at fine pitch (<= 55 um rows) and tier B.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg, data as D, decode as DEC, runload  # noqa: E402
from sexton.train import _scores, predict_unit  # noqa: E402

SETS = (('all', lambda r: True), ('like_ours', lambda r: r['like_ours']), ('tierA', lambda r: r['tier'] == 'A'),
        ('tierA_fine', lambda r: r['tier'] == 'A' and r['pitch_um'] <= 55), ('tierB', lambda r: r['tier'] == 'B'))
KEYS = ('exact', 'tol1', 'cell_tol1', 'sp_center', 'gcl_center')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--ckpt', default='best.pt')
    ap.add_argument('--windows', type=int, default=12)
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    if cfg.V1 not in sys.path:
        sys.path.insert(0, cfg.V1)
    import common as C
    R_ = runload.load(a.run, a.ckpt)
    model, norm, n_feat, args, rdir, dev = R_['model'], R_['norm'], R_['n_feat'], R_['args'], R_['rdir'], R_['dev']
    T = np.load(os.path.join(rdir, 'transitions.npy'))
    prior = DEC.stationary(T)
    uj = json.load(open(os.path.join(rdir, 'units.json')))
    keep = set(uj['all'])
    fold = int(uj.get('fold', args.get('fold', 0)))
    loso = args.get('loso') or ''
    idx = [r for r in D.build_index() if not r['test'] and '%s/%s' % (r['source'], r['unit']) in keep and
           not r.get('pretrain_only') and ((r['source'] == loso) if loso else (r['fold'] == fold))]
    rec = []
    for r in idx:
        u = D.Unit(r)
        t = u.layer
        if not (t >= 0).any():
            continue
        P = predict_unit(model, u, norm, n_feat, dev, n_windows=a.windows, no_raw=args.get('no_raw', False))
        depth = np.asarray(u.depth, float)
        pitch = float(np.median(np.diff(np.sort(depth)))) if len(depth) > 1 else DEC.GRID_UM
        Tk = DEC.for_spacing(T, pitch)
        paths = {'argmax': P.argmax(1), 'viterbi': DEC.viterbi(P, Tk), 'viterbi_scaled': DEC.viterbi(P, Tk, prior=prior)}
        x = {'unit': r['unit'], 'source': r['source'], 'tier': r['tier'], 'pitch_um': pitch,
             'like_ours': bool((t == C.CI['ca1sp']).any() and (t == C.CI['gcl']).any())}
        for name, p in paths.items():
            x[name] = _scores(p, t, depth, pitch, C)
        rec.append(x)
        if len(rec) % 50 == 0:
            print(len(rec), 'units', flush=True)
    out = {}
    for sname, sel in SETS:
        rr = [x for x in rec if sel(x)]
        if not rr:
            continue
        out[sname] = {'units': len(rr)}
        for name in ('argmax', 'viterbi', 'viterbi_scaled'):
            out[sname][name] = {}
            for k in KEYS:
                v = [x[name][k] for x in rr if x[name].get(k) is not None]
                out[sname][name][k] = float(np.mean(v)) if v else None
    print('%-11s %5s  %-15s %6s %6s %6s %6s %6s' % ('set', 'units', 'decoder', 'exact', 'w1', 'cell', 'sp', 'gcl'))
    for sname, e in out.items():
        for name in ('argmax', 'viterbi', 'viterbi_scaled'):
            v = e[name]
            print('%-11s %5d  %-15s %s' % (sname, e['units'], name, ' '.join(
                '%6.1f' % (100 * v[k]) if v[k] is not None else '     -' for k in KEYS)))
    p = a.out or os.path.join(rdir, 'decode_check.json')
    json.dump({'run': a.run, 'ckpt': a.ckpt, 'prior': prior.tolist(), 'sets': out, 'units': rec}, open(p, 'w'), indent=1)
    print('wrote', p)


if __name__ == '__main__':
    main()
