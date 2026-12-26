# -*- coding: utf-8 -*-
"""Train the final model on every labelled public probe except the held-out 2%.

    python -I final.py --labels frame --anchors 1.0 --model trees [--temp T --stretch-sd S --alpha A]

Saves <RUNS>/final/model.pkl (the Models object: trees and/or network, prior),
config.json (settings, landmark calibration, each set's frame offset, the 3D
placement settings). The held-out
2% is scored separately with rounds.py --holdout-test using the same settings.
"""
import argparse
import json
import os
import pickle
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine as E  # noqa: E402
import paths as P  # noqa: E402
import rounds as R  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--labels', default='refined')
    ap.add_argument('--anchors', type=float, default=1.0)
    ap.add_argument('--model', default='trees')
    ap.add_argument('--drop-groups', default='')
    ap.add_argument('--trees', type=int, default=300)
    ap.add_argument('--epochs', type=int, default=40)
    ap.add_argument('--out', default=os.path.join(P.RUNS, 'final'))
    ap.add_argument('--pilot', action='store_true')
    ap.add_argument('--offs', default='')
    ap.add_argument('--pten-weight', type=float, default=1.0)
    ap.add_argument('--temp', type=float, default=1.0, help='3D placement: emission temperature')
    ap.add_argument('--stretch-sd', type=float, default=0.06, help='3D placement: stretch prior SD')
    ap.add_argument('--alpha', type=float, default=1.0, help='3D placement: emissions = log P - alpha log prior')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    t0 = time.time()
    probes = [pr for pr in E.load_all() if pr['dataset'] in E.LABELLED and pr.get('has_ccf')]
    frozen = os.path.join(P.RUNS, 'probe_list.json')
    if not a.pilot and os.path.exists(frozen):
        keep_keys = set(json.load(open(frozen))['keys'])
        probes = [pr for pr in probes if pr['key'] in keep_keys]
    hold = set() if a.pilot else R.holdout(probes)
    probes = [pr for pr in probes if pr['key'] not in hold]
    keep = R.base_keep(probes[0]['names'], [g for g in a.drop_groups.split(',') if g])
    cal = E.calibrate(probes, 'labels')
    lab_key = 'labels'
    shifts = {}
    frame = {}
    if a.labels in ('refined', 'frame'):
        shifts = {pr['key']: E.refine_by_landmarks(pr, cal) for pr in probes}
        if a.labels == 'frame':  # one shift per set (its frame offset), never per probe
            for ds in sorted({pr['dataset'] for pr in probes}):
                frame[ds] = float(np.median([shifts[pr['key']] for pr in probes if pr['dataset'] == ds]))
            for pr in probes:
                oi = int(np.argmin(np.abs(E.SHIFTS - frame[pr['dataset']])))
                pr['labels_ref'] = pr['stack'][oi].astype(int)
            print('frame offsets', {d: round(v) for d, v in frame.items()}, flush=True)
        cal = E.calibrate(probes, 'labels_ref')
        lab_key = 'labels_ref'
    M = R.Models(a.model, keep, a.trees, a.epochs, offs=[int(v) for v in a.offs.split(',')] if a.offs else None,
                 pten_weight=a.pten_weight)
    n = M.fit(probes, lab_key)
    if hasattr(M, 'm'):
        M.m.n_jobs = 4
    pickle.dump(M, open(os.path.join(a.out, 'model.pkl'), 'wb'))
    cfg = {'labels': a.labels, 'anchors': a.anchors, 'model': a.model, 'drop_groups': a.drop_groups,
           'trees': a.trees, 'epochs': a.epochs, 'n_probes': len(probes), 'n_rows': n, 'calibration': cal,
           'names': probes[0]['names'], 'keep': keep.tolist(), 'refine_shifts_um': shifts, 'frame_um': frame,
           'temp': a.temp, 'stretch_sd': a.stretch_sd, 'alpha': a.alpha, 'offs': M.offs, 'pten_weight': a.pten_weight,
           'made': time.strftime('%Y-%m-%d %H:%M'), 'minutes': (time.time() - t0) / 60}
    json.dump(cfg, open(os.path.join(a.out, 'config.json'), 'w'), indent=1, default=float)
    print('final model: %d probes, %d rows, %.0f min' % (len(probes), n, (time.time() - t0) / 60), flush=True)


if __name__ == '__main__':
    main()
