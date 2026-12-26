# -*- coding: utf-8 -*-
"""Held-out H3-like readings from a finished v3 run, for calibrating the PTEN probability maps.

    python -I tools/v3_oof.py --run <run> [--ckpt best.pt] [--windows 12]

For every development unit of the run's fold (mice the run never trained on) that has atlas coordinates
per row and a 20 um row pitch, one 64-row window like ours (it crosses CA1 pyramidale and the granule
layer) is read by the model exactly as a PTEN baseline is: only those 64 rows. Saved per window: the
per-row layer probabilities, the landmarks the recording's own v2 features found in it, the rows' atlas
coordinates and labels. Writes runs/<run>/oof_h3.pkl, which tools/pten_map.py calibrate --oof reads.
"""
import argparse
import json
import os
import pickle
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import numpy as np  # noqa: E402

from sexton import cfg, data as D, runload  # noqa: E402
from sexton.train import predict_unit  # noqa: E402


class RowView:
    """A unit seen through rows a..b only (the model is given nothing outside them)."""

    def __init__(self, u, a, b):
        self.__dict__.update({k: v for k, v in u.__dict__.items() if not k.startswith('_')})
        sl = slice(a, b)
        for k in ('depth', 'bad', 'layer', 'sub', 'reg', 'grid_row', 'soft', 'soft_w'):
            setattr(self, k, getattr(u, k)[sl])
        self.feat = None if u.feat is None else u.feat[sl]
        self.lm = {k: r - a for k, r in u.lm.items() if a <= r < b}
        self.claim_sub = -1
        self._u, self._a, self._b = u, a, b

    @property
    def lfp(self):
        x = self._u.lfp
        return None if x is None else x[:, self._a:self._b]

    @property
    def fast(self):
        x = self._u.fast
        return None if x is None else x[:, :, self._a:self._b]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--ckpt', default='best.pt')
    ap.add_argument('--windows', type=int, default=12)
    a = ap.parse_args()
    if cfg.V1 not in sys.path:
        sys.path.insert(0, cfg.V1)
    import common as C
    R_ = runload.load(a.run, a.ckpt)
    model, norm, n_feat, args, rdir, dev = R_['model'], R_['norm'], R_['n_feat'], R_['args'], R_['rdir'], R_['dev']
    uj = json.load(open(os.path.join(rdir, 'units.json')))
    keep = set(uj['all'])
    fold = int(uj.get('fold', args.get('fold', 0)))
    loso = args.get('loso') or ''
    idx = [r for r in D.build_index() if not r['test'] and '%s/%s' % (r['source'], r['unit']) in keep and
           not r.get('pretrain_only') and ((r['source'] == loso) if loso else (r['fold'] == fold))]
    out = {}
    for r in idx:
        if r['tier'] not in ('B', 'C'):  # atlas coordinates per row
            continue
        u = D.Unit(r)
        ccf = np.asarray(np.load(os.path.join(r['dir'], 'rows.npz'))['ccf'], float)
        R = len(u.depth)
        if R < 64 or not np.isfinite(ccf).all():
            continue
        pitch = float(np.median(np.diff(u.depth)))
        if abs(pitch - 20.0) > 3.0:
            continue
        sp = np.flatnonzero(u.layer == C.CI['ca1sp'])
        g = np.flatnonzero(u.layer == C.CI['gcl'])
        if not len(sp) or not len(g):
            continue
        a0 = int(np.clip(min(sp.min(), g.min()) - 6, 0, R - 64))
        if not (np.any((sp >= a0) & (sp < a0 + 64)) and np.any((g >= a0) & (g < a0 + 64))):
            continue
        v = RowView(u, a0, a0 + 64)
        P = predict_unit(model, v, norm, n_feat, dev, n_windows=a.windows,
                         no_raw=args.get('no_raw', False))
        key = '%s/%s' % (r['source'], r['unit'])
        out[key] = {'P': P.astype(np.float32), 'lm': {k: int(x) for k, x in v.lm.items()},
                    'ccf': ccf[a0:a0 + 64], 'dataset': r['source'], 'r0': a0, 'layer': u.layer[a0:a0 + 64].copy()}
        if len(out) % 25 == 0:
            print(len(out), 'windows', flush=True)
    p = os.path.join(rdir, 'oof_h3.pkl')
    pickle.dump(out, open(p + '.tmp', 'wb'))
    os.replace(p + '.tmp', p)
    print('wrote', len(out), 'windows to', p, flush=True)


if __name__ == '__main__':
    main()
