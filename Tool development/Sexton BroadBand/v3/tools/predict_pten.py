# -*- coding: utf-8 -*-
"""Localize the PTEN baselines (or any never-trained source) with a finished Sexton-T run.

    python -I tools/predict_pten.py --run <run> [--source pten_baselines] [--ckpt best.pt] [--out <dir>]

For every unit of the source: per-row layer probabilities (several windows, as in development scoring),
the per-row call, the anatomical-order (Viterbi) path with the run's own transition matrix, and the
depths where the path places the CA1 pyramidal layer, the hippocampal fissure (the last lacunosum-moleculare
row before the dentate molecular layer) and the granule layer. Writes <out>/<unit>.json and summary.csv.
The source's rows carry no labels here: these are predictions to compare with the lab's own landmark
calls, never a score the model was tuned on (Constitution 2.5).
"""
import argparse
import csv
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg, data as D, decode as DEC, runload  # noqa: E402
from sexton.train import predict_unit  # noqa: E402


def band(path, depth, cls):
    rows = np.flatnonzero(path == cls)
    if not len(rows):
        return None
    runs = np.split(rows, np.flatnonzero(np.diff(rows) > 1) + 1)
    r = max(runs, key=len)
    return float(depth[r].mean()), float(depth[r].min()), float(depth[r].max())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--source', default='pten_baselines')
    ap.add_argument('--ckpt', default='best.pt')
    ap.add_argument('--out', default='')
    ap.add_argument('--windows', type=int, default=40)
    a = ap.parse_args()
    sys.path.insert(0, cfg.V1)
    import common as C
    names = {v: k for k, v in C.CI.items()}
    R_ = runload.load(a.run, a.ckpt)
    model, norm, n_feat, args, rdir, dev = R_['model'], R_['norm'], R_['n_feat'], R_['args'], R_['rdir'], R_['dev']
    trans = np.load(os.path.join(rdir, 'transitions.npy'))
    out = a.out or os.path.join(rdir, 'predict_' + a.source)
    os.makedirs(out, exist_ok=True)
    index = D.build_index(include_never=True)
    recs = [r for r in index if r['source'] == a.source]
    # a probe family the run never trained on has a random embedding (12-14: every H3 reading of round 1 came
    # out as noise); read it as the nearest family the run did train on, and say so in the output
    trained = runload.trained_families(a.run, index)
    rows_out = []
    for r in recs:
        fam0 = r['family']
        r = dict(r, family=runload.family_for(fam0, trained))
        if r['family'] != fam0:
            print('%s: probe family %d never trained in %s; read as family %d' % (r['unit'], fam0, a.run, r['family']),
                  flush=True)
        u = D.Unit(r, purpose='score')  # score_only recordings: scored by a frozen model, never trained on
        P = predict_unit(model, u, norm, n_feat, dev, n_windows=a.windows,
                         no_raw=args.get('no_raw', False))
        depth = np.asarray(u.depth, float)
        pitch = float(np.median(np.diff(np.sort(depth)))) if len(depth) > 1 else DEC.GRID_UM
        pred = P.argmax(1)
        vp = DEC.viterbi(P, DEC.for_spacing(trans, pitch))
        sp, gcl = band(vp, depth, C.CI['ca1sp']), band(vp, depth, C.CI['gcl'])
        slm = np.flatnonzero(vp == C.CI['ca1slm'])
        fis = float(depth[slm[-1]]) if len(slm) else None
        json.dump({'unit': r['unit'], 'run': a.run, 'ckpt': a.ckpt, 'family': fam0, 'family_used': r['family'],
                   'depth_um': depth.tolist(),
                   'prob': np.round(P, 4).tolist(), 'classes': [names.get(i, str(i)) for i in range(P.shape[1])],
                   'call': [names.get(int(i), str(i)) for i in pred], 'path': [names.get(int(i), str(i)) for i in vp],
                   'ca1sp_um': sp, 'gcl_um': gcl, 'fissure_um': fis},
                  open(os.path.join(out, r['unit'] + '.json'), 'w'), indent=1)
        rows_out.append({'unit': r['unit'], 'rows': len(depth), 'pitch_um': pitch,
                         'ca1sp_center_um': None if sp is None else round(sp[0], 1),
                         'fissure_um': fis, 'gcl_center_um': None if gcl is None else round(gcl[0], 1),
                         'sp_to_gcl_um': None if (sp is None or gcl is None) else round(gcl[0] - sp[0], 1),
                         'path': ' '.join('%s' % names.get(int(i), i) for i in vp)})
        print(rows_out[-1]['unit'], rows_out[-1]['ca1sp_center_um'], rows_out[-1]['fissure_um'],
              rows_out[-1]['gcl_center_um'], flush=True)
    with open(os.path.join(out, 'summary.csv'), 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows_out[0].keys()) if rows_out else ['unit'])
        w.writeheader()
        w.writerows(rows_out)
    print('wrote', out)


if __name__ == '__main__':
    main()
