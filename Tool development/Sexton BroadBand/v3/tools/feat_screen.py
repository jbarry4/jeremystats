# -*- coding: utf-8 -*-
"""Round 6 signal screen (CPU): do new per-row markers carry layer information the existing ones do not?

    python -I tools/feat_screen.py --set base|all2|thcsd|other2 [--units-from r1c_both_f0] [--n-atlas 300]

A gradient-boosted tree model (sklearn HistGradientBoosting) on each row's summary features plus the same features
40 um above and below (nearest row), trained on every hand-labelled probe of the training pool except the held-out
group and a fixed sample of atlas-labelled probes; test mice (test_set.json) never enter. Scored like the
transformer (sexton/train.py: within one contact, cell-layer rows within one contact) in three settings:
  loso_shuman   Shuman's 000638 held out (an unseen lab)
  loso_aery     Aery Jones's 000165 fine-pitch probes held out (the four-shank ones stay out of training too)
  folds         five folds by mouse over the hand-labelled probes (within a lab)
Scored on the main test only (the user, 2026-12-15): the dense wide-band sets like ours (IBL held out, Allen held
out, five folds on their probes holding CA1 pyramidale and the granule layer); the two hand-labelled labs train only.
A screen, not a verdict: trees and the transformer use features differently, so a family that helps here is
promoted to a transformer arm (train.py --extra2) before anything is concluded. Writes <root>/screens/<set>.json.
"""
import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg, data as D  # noqa: E402

SETS = {'base': None, 'all2': 'all', 'thcsd': ('thcsd_',), 'other2': ('sg_', 'mg_', 'ap_', 'th_harm', 'th_asym',
                                                                      'hf_pow')}


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def tol_hits(pred, true, tol=1):
    n = len(true)
    ok = np.zeros(n, bool)
    for d in range(-tol, tol + 1):
        ok |= pred == true[np.clip(np.arange(n) + d, 0, n - 1)]
    return ok


def rows_matrix(u, cols, ctx_um=40.0):
    F = u.feat[:, cols]
    d = u.depth.astype(float)
    out = [F]
    for o in (-ctx_um, ctx_um):
        j = np.clip(np.searchsorted(d, d + o), 0, len(d) - 1)
        j2 = np.clip(j - 1, 0, len(d) - 1)
        j = np.where(np.abs(d[j2] - (d + o)) < np.abs(d[j] - (d + o)), j2, j)
        far = np.abs(d[j] - (d + o)) > 0.75 * max(ctx_um, float(np.median(np.diff(d))) if len(d) > 1 else 20.0)
        G = F[j].copy()
        G[far] = np.nan
        out.append(G)
    return np.concatenate(out, axis=1)


def fit_score(train_units, test_units, cols, seed=0):
    from sklearn.ensemble import HistGradientBoostingClassifier
    X, y = [], []
    for u in train_units:
        ok = u.layer >= 0
        if ok.any():
            X.append(rows_matrix(u, cols)[ok])
            y.append(u.layer[ok])
    X, y = np.concatenate(X), np.concatenate(y)
    # columns that are empty or constant in the training rows go (sklearn 1.9's binning fails on an all-NaN column)
    keep = ~np.isnan(X).all(0)
    keep[keep] = np.nanstd(X[:, keep], axis=0) > 0
    X = X[:, keep]
    clf = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.08, max_leaf_nodes=31, max_bins=128,
                                         l2_regularization=1.0, early_stopping=True, validation_fraction=0.1,
                                         random_state=seed)
    clf.fit(X, y)
    sys.path.insert(0, cfg.V1) if cfg.V1 not in sys.path else None
    import common as C
    res = []
    for u in test_units:
        ok = u.layer >= 0
        if not ok.any():
            continue
        P = clf.predict_proba(rows_matrix(u, cols)[:, keep])
        pred = clf.classes_[P.argmax(1)]
        t = u.layer
        cell = np.isin(t, [C.CI['ca1sp'], C.CI['gcl']])
        res.append({'unit': u.rec['unit'], 'source': u.rec['source'], 'n': int(ok.sum()),
                    'tol1': float(np.mean(tol_hits(pred, t)[ok])),
                    'cell_tol1': float(np.mean(tol_hits(pred, t)[cell])) if cell.any() else None})
    return res, len(y)


def pooled(res):
    t = [r['tol1'] for r in res]
    c = [r['cell_tol1'] for r in res if r['cell_tol1'] is not None]
    return {'probes': len(res), 'tol1': float(np.mean(t)) if t else None, 'cell_tol1': float(np.mean(c)) if c else None}


MAIN = ('ibl', 'allen_vc_raw', 'allen_vbn', 'openscope_dandi', 'shield_001051')
ALLEN = ('allen_vc_raw', 'allen_vbn', 'openscope_dandi', 'shield_001051')


def main():
    """The main test (the user, 2026-12-15): scored only on the dense wide-band sets like ours, probes holding CA1
    pyramidale and the granule layer; the two hand-labelled labs train and are never scored."""
    ap = argparse.ArgumentParser()
    ap.add_argument('--set', default='base', choices=sorted(SETS))
    ap.add_argument('--units-from', default='r1c_both_f0')
    ap.add_argument('--n-atlas', type=int, default=300, help='other atlas probes added to training')
    ap.add_argument('--max-main', type=int, default=700, help='main-test probes loaded (like ours)')
    ap.add_argument('--seed', type=int, default=0)
    a = ap.parse_args()
    D.VIEW_OPTS['extra2'] = SETS[a.set] is not None
    keep = set(json.load(open(os.path.join(cfg.ROOT, 'runs', a.units_from, 'units.json')))['all'])
    idx = [r for r in D.build_index() if not r['test'] and '%s/%s' % (r['source'], r['unit']) in keep
           and r['lfp'] and not r.get('pretrain_only')]
    rng = np.random.default_rng(a.seed)
    tierA = [r for r in idx if r['tier'] == 'A']
    main_b = [r for r in idx if r['tier'] == 'B' and r['source'] in MAIN]
    main_b = [main_b[i] for i in sorted(rng.permutation(len(main_b))[:a.max_main * 2])]
    other_b = [r for r in idx if r['tier'] == 'B' and r['source'] not in MAIN]
    other_b = [other_b[i] for i in sorted(rng.permutation(len(other_b))[:a.n_atlas])]
    U = {}
    sys.path.insert(0, cfg.V1) if cfg.V1 not in sys.path else None
    import common as C
    n_like = 0
    for r in tierA + main_b + other_b:
        try:
            u = D.Unit(r)
        except Exception as e:  # noqa: BLE001
            log('skip', r['unit'], e)
            continue
        if u.feat is None:
            continue
        u.like = bool((u.layer == C.CI['ca1sp']).any() and (u.layer == C.CI['gcl']).any())
        if r['source'] in MAIN and r['tier'] == 'B':
            if u.like:
                if n_like >= a.max_main:
                    continue
                n_like += 1
        U[(r['source'], r['unit'])] = u
    log('units: %d hand-labelled, %d main-test atlas (%d like ours), %d other atlas' % (
        len(tierA), sum(1 for u in U.values() if u.rec['source'] in MAIN), n_like, len(other_b)))
    names = next(iter(U.values())).feat_names
    from sexton.enrich2 import NAMES as E2
    if SETS[a.set] is None:
        cols = [i for i, n in enumerate(names) if n not in E2]
    elif SETS[a.set] == 'all':
        cols = list(range(len(names)))
    else:
        cols = [i for i, n in enumerate(names) if n not in E2 or n.startswith(SETS[a.set])]
    log('feature set %s: %d columns per row (x3 with context)' % (a.set, len(cols)))
    allu = list(U.values())
    test_ok = lambda u: u.rec['source'] in MAIN and u.like  # noqa: E731
    out = {'set': a.set, 'columns': len(cols), 'settings': {}}
    for name, held in (('loso_ibl', ('ibl', 'ibl_agg')), ('loso_allen', ALLEN)):
        tr = [u for u in allu if u.rec['source'] not in held]
        te = [u for u in allu if u.rec['source'] in held and test_ok(u)][:300]
        res, ny = fit_score(tr, te, cols, a.seed)
        out['settings'][name] = {'pooled': pooled(res), 'train_rows': ny, 'units': res}
        log(name, json.dumps(pooled(res)))
    allres = []
    for k in range(5):
        tr = [u for u in allu if u.rec['fold'] != k]
        te = [u for u in allu if u.rec['fold'] == k and test_ok(u)]
        res, _ = fit_score(tr, te, cols, a.seed)
        allres += res
        log('fold', k, json.dumps(pooled(res)))
    out['settings']['folds_main'] = {'pooled': pooled(allres), 'units': allres}
    full = [r for r in allres if r['source'] in ('ibl', 'allen_vc_raw')]
    out['settings']['folds_main_full_band'] = {'pooled': pooled(full)}
    log('main-test folds pooled', json.dumps(pooled(allres)), 'full band', json.dumps(pooled(full)))
    od = os.path.join(cfg.ROOT, 'screens')
    os.makedirs(od, exist_ok=True)
    json.dump(out, open(os.path.join(od, 'feat_main_%s.json' % a.set), 'w'), indent=1)


if __name__ == '__main__':
    main()
