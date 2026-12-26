# -*- coding: utf-8 -*-
"""Our lab, scored honestly (12-16): every curated WT recording (v3/lab_labels.json) read by a model that never saw
that mouse, then the same calls with a small per-row combiner learned on the OTHER folds' mice (leave-mice-out):
  plain       the model alone (argmax and Viterbi)
  recal       + a combiner on the model's own log-probabilities (what our lab's labels teach after the fact)
  recal+DS    + the automated DS / two-blade reading (sexton/dsblades.py; store/lab/ds_blades.json)

    python -I tools/lab_combine.py --arm base   --runs r4_LancRed_f0          (one public model for every fold)
    python -I tools/lab_combine.py --arm onlyFT --runs lab_B_onlyFT_k{k}      (fold k's mice by run k)

Writes <root>/lab/combine_<arm>.json and prints the pooled table.
"""
import argparse
import json
import os
import pickle
import sys

import numpy as np
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg, data as D, decode as DEC, dsblades as B, runload  # noqa: E402
from sexton.train import predict_unit  # noqa: E402

DG = ('ml_up', 'gcl', 'hil', 'ml_lo')


def ds_desc(f, G, pitch):
    """Per-row DS descriptors (NaN where there is no reading)."""
    X = np.full((G, 7), np.nan)
    if not f or not f.get('ok'):
        return X
    r = np.arange(G)
    if f.get('sink_up') is not None:
        X[:, 0] = (r - f['sink_up']) * pitch
    if f.get('sink_lo') is not None:
        X[:, 1] = (r - f['sink_lo']) * pitch
    if f.get('source') is not None:
        X[:, 2] = (r - f['source']) * pitch
    if f.get('profile'):
        X[:, 3] = np.asarray(f['profile'][:G], float)
    X[:, 4] = 1.0 if f.get('two_blades') else 0.0
    if f.get('mua_profile'):
        m = np.asarray(f['mua_profile'][:G], float)
        X[:, 5] = m / (np.median(m) + 1e-9)
    X[:, 6] = np.log1p(f.get('n_events') or 0)
    return X


def metrics(pred, T, C):
    ok = [i for i in range(len(T)) if T[i] >= 0]
    ex = np.mean([pred[i] == T[i] for i in ok])
    t1 = np.mean([pred[i] in T[max(0, i - 1):i + 2] for i in ok])
    hil_fp = int(sum(1 for i in ok if pred[i] == C.CI['hil'] and T[i] != C.CI['hil']))
    lo_t = [i for i in ok if T[i] == C.CI['ml_lo']]
    lo_rec = float(np.mean([pred[i] == C.CI['ml_lo'] for i in lo_t])) if lo_t else None
    dg = [i for i in ok if C.CLASSES[T[i]] in DG]
    dg_ex = float(np.mean([pred[i] == T[i] for i in dg])) if dg else None
    return {'exact': float(ex), 'tol1': float(t1), 'hil_false_rows': hil_fp, 'ml_lo_recall': lo_rec, 'dg_exact': dg_ex}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--arm', required=True)
    ap.add_argument('--runs', required=True, help="one run, or a pattern with {k} for the lab fold's run")
    ap.add_argument('--ckpt', default='last.pt')
    a = ap.parse_args()
    sys.path.insert(0, cfg.V1)
    import common as C
    dsj = {r['unit']: r.get('final') for r in json.load(open(os.path.join(cfg.ROOT, 'lab', 'ds_blades.json')))}
    recs = D.lab_index()
    dev = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    loaded, rows = {}, []
    for rec in recs:
        run = a.runs.format(k=rec['fold'])
        if run not in loaded:
            loaded[run] = runload.load(run, a.ckpt, dev=dev)
            loaded[run]['trans'] = np.load(os.path.join(loaded[run]['rdir'], 'transitions.npy'))
            sp = os.path.join(loaded[run]['rdir'], 'lab_split.json')
            loaded[run]['dev_mice'] = set(json.load(open(sp))['dev']) if os.path.exists(sp) else None
        R_ = loaded[run]
        # every scored mouse must be one this run held out (a lab run), or the run never read our lab (12-16 review)
        if R_['dev_mice'] is not None and rec['mouse'] not in R_['dev_mice']:
            raise SystemExit('%s did not hold out %s (its held-out mice: %s)' % (run, rec['mouse'], sorted(R_['dev_mice'])))
        if R_['dev_mice'] is None and R_['args'].get('lab'):
            raise SystemExit('%s trained on our lab but has no lab_split.json' % run)
        if 'fams' not in R_:
            R_['fams'] = runload.trained_families(R_['rdir'] if os.path.isabs(run) else run)
        rec = dict(rec)
        # the probe family the weights know (the Localizer does the same): an H3 reads as H3 only for a run that
        # trained on our lab; the public model reads it as its nearest trained family
        rec['family'] = runload.family_for(rec['family'], R_['fams'])
        u = D.Unit(rec, purpose='lab')
        with torch.no_grad():
            P = predict_unit(R_['model'], u, R_['norm'], R_['n_feat'], R_['dev'])
        pitch = float(np.median(np.diff(u.depth)))
        rows.append({'family': int(rec['family']), 'unit': rec['unit'], 'mouse': rec['mouse'], 'fold': rec['fold'], 'project': rec['project'],
                     'P': P, 'T': u.layer.copy(), 'trans': DEC.for_spacing(R_['trans'], pitch),
                     'X': ds_desc(dsj.get(rec['unit']), len(u.layer), pitch), 'ds': dsj.get(rec['unit']) or {},
                     'pitch': pitch})
        print('read', rec['unit'], flush=True)
    K = rows[0]['P'].shape[1]
    from sklearn.ensemble import HistGradientBoostingClassifier as HGB

    def feats(r, with_ds):
        L = np.log(np.maximum(r['P'], 1e-6))
        return np.hstack([L, r['X']]) if with_ds else L
    out = {'arm': a.arm, 'runs': a.runs, 'units': []}
    # A model that trained on some of our folds (the per-fold lab arms) gives the OTHER folds' rows probabilities
    # shaped by fold k's labels, so anything fitted on those rows for fold k is not nested (12-16 review). For those
    # arms the prior strength is the one chosen for fold k on the public model (combine_base.json, which saw none of
    # our mice) and the after-the-fact combiners are not fitted.
    nested = '{k}' not in a.runs
    preds = {k: {} for k in (('plain', 'plain_v', 'prior_v', 'recal_v', 'recalDS_v') if nested else
                             ('plain', 'plain_v', 'prior_v'))}
    betas = [0.0, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0]
    base_beta = None
    if not nested:
        bp = os.path.join(cfg.ROOT, 'lab', 'combine_base.json')
        if not os.path.exists(bp):
            raise SystemExit('score the base arm first (its prior strengths are reused): --arm base --runs r4_LancRed_f0')
        base_beta = {int(k): float(v) for k, v in json.load(open(bp))['beta_by_fold'].items()}
    # the one anatomical constant of the zones (sink to granule layer), measured on the OTHER mice only
    def meas(r):
        f, g = r['ds'] or {}, [i for i, t in enumerate(r['T']) if t == C.CI['gcl']]
        v = []
        if f.get('ok') and f.get('sink_up') is not None and g:
            v.append(g[0] - f['sink_up'])
            if f.get('two_blades') and f.get('sink_lo') is not None:
                v.append(f['sink_lo'] - g[-1])
        return v
    for r in rows:
        others = [x for q in rows if q['mouse'] != r['mouse'] for x in meas(q)]
        r['zone'] = {'off_um': float(np.median(others)) * r['pitch']} if others else None
    out['off_um_by_mouse'] = {r['mouse']: (r['zone'] or {}).get('off_um') for r in rows}

    def with_prior(r, beta):
        L = B.prior(r['ds'], len(r['T']), C.CI, r['pitch'], beta=beta, zone=r['zone'], below_penalty=beta * 0.75)
        Q = r['P'] * np.exp(L)
        return DEC.viterbi(Q / Q.sum(1, keepdims=True), r['trans'])
    out['beta_by_fold'] = {}
    for k in sorted({r['fold'] for r in rows}):
        tr = [r for r in rows if r['fold'] != k]
        te = [r for r in rows if r['fold'] == k]
        if nested:
            sc = {b: np.mean([metrics(list(with_prior(r, b)), list(r['T']), C)['exact'] for r in tr]) for b in betas}
            bk = max(betas, key=lambda b: sc[b])
        else:
            bk = base_beta[int(k)]
        out['beta_by_fold'][int(k)] = bk
        for r in te:
            preds['prior_v'][r['unit']] = with_prior(r, bk)
        if not nested:
            continue
        for name, with_ds in (('recal_v', False), ('recalDS_v', True)):
            Xtr = np.vstack([feats(r, with_ds) for r in tr])
            ytr = np.concatenate([r['T'] for r in tr])
            m = ytr >= 0
            clf = HGB(max_iter=200, learning_rate=0.05, max_leaf_nodes=15, l2_regularization=1.0, random_state=0)
            clf.fit(Xtr[m], ytr[m])
            for r in te:
                Q = np.full((len(r['T']), K), 1e-6)
                Q[:, clf.classes_] = clf.predict_proba(feats(r, with_ds))
                Q /= Q.sum(1, keepdims=True)
                preds[name][r['unit']] = DEC.viterbi(Q, r['trans'])
    for r in rows:
        preds['plain'][r['unit']] = r['P'].argmax(1)
        preds['plain_v'][r['unit']] = DEC.viterbi(r['P'], r['trans'])
        e = {'unit': r['unit'], 'mouse': r['mouse'], 'fold': r['fold'], 'project': r['project'],
             'truth': [C.CLASSES[t] if t >= 0 else None for t in r['T']]}
        for name in preds:
            p = preds[name][r['unit']]
            e[name] = metrics(list(p), list(r['T']), C)
            e[name + '_path'] = [C.CLASSES[int(x)] for x in p]
        out['units'].append(e)
    lines = ['%-10s %-8s %7s %7s %9s %10s %8s' % ('arm', 'decoder', 'exact', 'tol1', 'DG exact', 'ml_lo rec', 'hil FP')]
    out['pooled'] = {}
    for name in preds:
        M = [u[name] for u in out['units']]
        pool = {k: float(np.nanmean([m[k] for m in M if m[k] is not None])) for k in ('exact', 'tol1', 'dg_exact', 'ml_lo_recall')}
        pool['hil_false_rows'] = int(sum(m['hil_false_rows'] for m in M))
        out['pooled'][name] = pool
        lines.append('%-10s %-8s %7.3f %7.3f %9.3f %10.3f %8d' % (a.arm, name, pool['exact'], pool['tol1'],
                                                                   pool['dg_exact'], pool['ml_lo_recall'],
                                                                   pool['hil_false_rows']))
    print('\n'.join(lines))
    os.makedirs(os.path.join(cfg.ROOT, 'lab'), exist_ok=True)
    json.dump(out, open(os.path.join(cfg.ROOT, 'lab', 'combine_%s.json' % a.arm), 'w'), indent=1)
    pickle.dump({r['unit']: {'P': r['P'], 'T': r['T']} for r in rows},
                open(os.path.join(cfg.ROOT, 'lab', 'probs_%s.pkl' % a.arm), 'wb'))


if __name__ == '__main__':
    main()
