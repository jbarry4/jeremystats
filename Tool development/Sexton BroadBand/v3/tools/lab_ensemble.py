# -*- coding: utf-8 -*-
"""Our lab: two arms averaged (12-16). Reads tools/lab_combine.py's per-recording probabilities (<root>/lab/probs_<arm>.pkl;
each recording read by its own held-out fold's model in both arms), averages them, decodes with the two arms' transition
matrices averaged, and scores like lab_combine, with and without the dentate-spike prior.

    python -I tools/lab_ensemble.py --arms A,C --runs lab_A_scratchS_k{k},lab_C_mixFT_k{k}

Nothing is fitted here on our labels: the prior strength for fold k is the one lab_combine chose for fold k on the public
model (combine_base.json), and the zones' one constant is combine_base.json's per-mouse held-out value.
"""
import argparse
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from sexton import cfg, data as D, decode as DEC, dsblades as B  # noqa: E402
import lab_combine as LC  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--arms', default='A,C')
    ap.add_argument('--runs', default='lab_A_scratchS_k{k},lab_C_mixFT_k{k}')
    a = ap.parse_args()
    sys.path.insert(0, cfg.V1)
    import common as C
    arms = a.arms.split(',')
    runs = a.runs.split(',')
    P = [pickle.load(open(os.path.join(cfg.ROOT, 'lab', 'probs_%s.pkl' % arm), 'rb')) for arm in arms]
    base = json.load(open(os.path.join(cfg.ROOT, 'lab', 'combine_base.json')))
    beta = {int(k): float(v) for k, v in base['beta_by_fold'].items()}
    off = base.get('off_um_by_mouse') or {}
    dsj = {r['unit']: r.get('final') for r in json.load(open(os.path.join(cfg.ROOT, 'lab', 'ds_blades.json')))}
    recs = {r['unit']: r for r in D.lab_index()}
    out = {'arms': arms, 'runs': runs, 'beta_by_fold': beta, 'units': []}
    M = {'ens_v': [], 'ens_prior_v': []}
    for u, r in recs.items():
        if not all(u in p for p in P):
            continue
        for rr in runs:  # each member run must have held this mouse out (or never read our lab)
            sp = os.path.join(cfg.ROOT, 'runs', rr.format(k=r['fold']), 'lab_split.json')
            if os.path.exists(sp) and r['mouse'] not in json.load(open(sp))['dev']:
                raise SystemExit('%s did not hold out %s' % (rr.format(k=r['fold']), r['mouse']))
        Pm = np.mean([p[u]['P'] for p in P], axis=0)
        T = P[0][u]['T']
        trans = np.mean([np.load(os.path.join(cfg.ROOT, 'runs', rr.format(k=r['fold']), 'transitions.npy')) for rr in runs], axis=0)
        trans = DEC.for_spacing(trans, 20.0)
        vp = DEC.viterbi(Pm, trans)
        bk = beta[int(r['fold'])]
        zone = {'off_um': off[r['mouse']]} if off.get(r['mouse']) else None
        L = B.prior(dsj.get(u) or {}, len(T), C.CI, 20.0, beta=bk, zone=zone, below_penalty=0.75 * bk)
        Q = Pm * np.exp(L)
        vq = DEC.viterbi(Q / Q.sum(1, keepdims=True), trans)
        e = {'unit': u, 'mouse': r['mouse'], 'project': r['project'], 'ens_v': LC.metrics(list(vp), list(T), C),
             'ens_prior_v': LC.metrics(list(vq), list(T), C)}
        out['units'].append(e)
        for k in M:
            M[k].append(e[k])
    out['pooled'] = {}
    for k, rows in M.items():
        pool = {m: float(np.nanmean([x[m] for x in rows if x[m] is not None])) for m in ('exact', 'tol1', 'dg_exact', 'ml_lo_recall')}
        pool['hil_false_rows'] = int(sum(x['hil_false_rows'] for x in rows))
        out['pooled'][k] = pool
        print('%-12s exact %.3f tol1 %.3f DG %.3f ml_lo %.3f hilFP %d (n=%d)' % (k, pool['exact'], pool['tol1'], pool['dg_exact'],
                                                                             pool['ml_lo_recall'], pool['hil_false_rows'], len(rows)))
    json.dump(out, open(os.path.join(cfg.ROOT, 'lab', 'ensemble_%s.json' % ''.join(arms)), 'w'), indent=1)


if __name__ == '__main__':
    main()
