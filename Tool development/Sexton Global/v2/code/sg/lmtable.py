# -*- coding: utf-8 -*-
"""How each landmark behaves in each division of the public data (VACC CPU; development mice only).

    python -m sg.lmtable            -> <store>/runs/lm_table.json

For every landmark and division (published labels, 40 um bins): the median, the quartiles, the number of bins
with a value, and the one-versus-rest AUC (how well the landmark alone separates that division's bins from all
others: 0.5 is chance; below 0.5 means the division sits low). Coverage: shanks with LF and unit landmarks.
"""
import json
import os

import numpy as np
from scipy.stats import rankdata

from . import cfg, dataset as D, onto
from .featset import FNAMES, N_V1
from .landmarks import LM_LF
from .train import ALL_SOURCES


def auc(pos, neg, cap=20000, seed=0):
    rng = np.random.default_rng(seed)
    if len(pos) > cap:
        pos = rng.choice(pos, cap, replace=False)
    if len(neg) > cap:
        neg = rng.choice(neg, cap, replace=False)
    if len(pos) < 20 or len(neg) < 20:
        return None
    x = np.concatenate([pos, neg])
    r = rankdata(x)   # average ranks: many landmarks are 0 in most bins, and ties must count one half
    return float((r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def main():
    srcs = [s for s in ALL_SOURCES.split(',') if os.path.isdir(os.path.join(cfg.FEATS, s))] \
        if isinstance(ALL_SOURCES, str) else [s for s in ALL_SOURCES if os.path.isdir(os.path.join(cfg.FEATS, s))]
    sh = [s for s in D.load_all(srcs, frame='published') if not D.is_test(s.mouse)]
    names = FNAMES[N_V1:]
    X = np.concatenate([s.F[:, N_V1:] for s in sh], 0)
    lab = np.concatenate([onto.levels(s.atlas_pub)[0] for s in sh], 0)
    fam = np.concatenate([[s.family] * len(s.y) for s in sh], 0)
    nlf = len(LM_LF)
    cov = {'shanks': len(sh),
           'with_lf_landmarks': int(sum(np.isfinite(s.F[:, N_V1:N_V1 + nlf]).any() for s in sh)),
           'with_unit_landmarks': int(sum(np.isfinite(s.F[:, N_V1 + nlf + 1:]).any() for s in sh))}
    out = {'coverage': cov, 'names': names, 'divisions': {}}
    for d, dn in enumerate(onto.DIV_NAMES):
        k = lab == d
        if k.sum() < 50:
            continue
        row = {'bins': int(k.sum())}
        for j, n in enumerate(names):
            v = X[k, j]
            v = v[np.isfinite(v)]
            o = X[~k & (lab >= 0), j]
            o = o[np.isfinite(o)]
            row[n] = {'n': int(len(v)), 'median': float(np.median(v)) if len(v) else None,
                      'q1': float(np.percentile(v, 25)) if len(v) else None,
                      'q3': float(np.percentile(v, 75)) if len(v) else None, 'auc': auc(v, o)}
        out['divisions'][dn] = row
        print(dn, row['bins'], ' '.join('%s %.2f' % (n[3:], row[n]['auc']) for n in names
                                         if row[n]['auc'] is not None and abs(row[n]['auc'] - 0.5) > 0.15), flush=True)
    # the same within each family (sorters and labs differ)
    for f in ('ibl', 'allen'):
        out['family_' + f] = {}
        for d, dn in enumerate(onto.DIV_NAMES):
            k = (lab == d) & (fam == f)
            if k.sum() < 50:
                continue
            out['family_' + f][dn] = {n: auc(X[k, j][np.isfinite(X[k, j])],
                                             X[~k & (lab >= 0) & (fam == f), j][np.isfinite(X[~k & (lab >= 0) & (fam == f), j])])
                                      for j, n in enumerate(names)}
    cfg.atomic_json(os.path.join(cfg.RUNS, 'lm_table.json'), out)
    print('coverage', cov, flush=True)


if __name__ == '__main__':
    main()
