# -*- coding: utf-8 -*-
"""Gather the model's stages for the 3D map: <Sexton Data>/model/map_stages.json

    python -I model_stages.py

  training   the Absolute shanks the model learned from (hippocampal part)
  refined    the same shanks after the overlap refinement (moved along
             their own tracks), with how far each moved
  heldout    every public shank scored while its lab was held out, with its
             layer accuracy on hippocampal rows
  pten       the PTEN-project WT recordings, placed by the frozen model,
             each contact with its predicted layer
heatmap.py embeds this file when it exists.
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402
from train_eval import load_all, shank_axis  # noqa: E402

# held-out accuracy of a shank = its hippocampal rows' layer accuracy (placement decoding)


def seg(co, rows):
    c = co[rows]
    c = c[np.isfinite(c).all(axis=1)]
    if len(c) < 2:
        return None
    return [round(float(v)) for v in list(c[0]) + list(c[-1])]


def main():
    shanks = load_all()
    res = json.load(open(os.path.join(C.OUT, 'results.json')))
    ref = pd.read_csv(os.path.join(C.OUT, 'refine.csv')) if os.path.exists(os.path.join(C.OUT, 'refine.csv')) else None
    last = res['rounds'][-1]['round']
    per = pd.read_csv(os.path.join(C.OUT, 'per_shank_round%d.csv' % last))
    acc = dict(zip(per['key'], per['fit_exact']))
    shift = {}
    if ref is not None and len(ref):
        r0 = ref[ref['round'] == ref['round'].max()]
        shift = {k: (s, st) for k, s, st in zip(r0['key'], r0['shift_um'], r0['stretch'])}
    hip_i = [C.CI[c] for c in C.HIPPO]
    out = {'training': [], 'refined': [], 'heldout': [], 'pten': [], 'classes': C.CLASSES,
           'class_names': [C.CLASS_NAME[c] for c in C.CLASSES]}
    for s in shanks:
        lab = s['labels']
        hip = np.flatnonzero(np.isin(lab, hip_i))
        if len(hip) < 2:
            continue
        lo, hi = max(0, hip.min() - 8), min(len(lab) - 1, hip.max() + 8)
        rows = np.arange(lo, hi + 1)
        sg = seg(s['coords'], rows)
        if sg is None:
            continue
        ds = 0 if s['meta']['dataset'] == 'ibl' else 1
        if s['meta']['precision'] == 'Absolute':
            out['training'].append(sg + [ds])
            if s['key'] in shift:
                d, st = shift[s['key']]
                co = s['coords']
                _, u = shank_axis(co)
                c0 = co[hip].mean(axis=0)
                nc = c0 + st * (co - c0) + d * u
                sg2 = seg(nc, rows)
                if sg2:
                    out['refined'].append(sg2 + [float(d)])
        if s['key'] in acc and np.isfinite(acc[s['key']]):
            out['heldout'].append(sg + [float(acc[s['key']]), 1 if s['meta']['precision'] == 'Absolute' else 0])
    hem = {}
    sess = os.path.normpath(os.path.join(HERE, '..', '..', '..', '_Jarvis', 'app', 'GUI_logs', 'sessions'))
    for f in glob.glob(os.path.join(sess, '*.json')):
        try:
            d = json.load(open(f, encoding='utf-8'))
        except Exception:  # noqa: BLE001
            continue
        if d.get('hemisphere') in ('L', 'R'):
            hem[d.get('gid')] = d['hemisphere']
    for p in sorted(glob.glob(os.path.join(C.OUT, 'pten', '*.json'))):
        d = json.load(open(p))
        pts = np.array(d['contacts_ccf_um'], float)
        side = hem.get(d['gid'], 'R')
        if side == 'L':
            pts[:, 2] = 2 * 5700.0 - pts[:, 2]
        pm = d['placement']
        out['pten'].append({'mouse': d['mouse'], 'gid': d['gid'], 'condition': d.get('condition'), 'side': side,
                            'pts': pts[:, :].round(0).astype(int).tolist(),
                            'layers': [C.CI[c] for c in d['layers_at_placement']],
                            'read': [C.CI[c] for c in d['layers_predicted']],
                            'quality': d.get('quality'),
                            'gcl': None if d.get('gcl_contact') is None else d['gcl_contact'] + 1,
                            'fissure': None if d.get('fissure_contact') is None else d['fissure_contact'] + 1,
                            'theta_peak': None if d.get('theta_max_contact') is None else d['theta_max_contact'] + 1,
                            'sd': [round(pm['sd_ap_um']), round(pm['sd_ml_um']), round(pm['sd_dv_um'])],
                            'ap': round(pm['ap_mm'], 2), 'ml': round(pm['ml_mm'], 2),
                            'agree': round(d['path_vs_placement_agreement'], 3),
                            'sextant_um': d.get('sextant_median_distance_um')})
    rd = res['rounds']
    out['summary'] = {
        'rounds': [{'round': r['round'], 'labels': r['training_labels'], 'exact': r['ibl_absolute']['fit'],
                    'tol1': r['ibl_absolute']['fit_tol1'], 'tol2': r['ibl_absolute']['fit_tol2'],
                    'depth_median_um': r['ibl_absolute']['depth_median_abs_um'],
                    'within100': r['ibl_absolute']['depth_within_100um'],
                    'accurate': r['ibl_accurate']['fit'], 'steinmetz_raw': r['steinmetz_raw']['fit'],
                    'steinmetz_offset_um': r['steinmetz_offset_um'],
                    'steinmetz_after_offset': r['steinmetz_after_offset']['fit'],
                    'implied_model_error_um': r['implied_model_error_um'],
                    'implied_total_error_um': r['implied_total_error_um']} for r in rd],
        'ceiling': res.get('ceiling'), 'labs': res.get('labs'), 'n_ibl_absolute': res.get('n_ibl_absolute'),
        'n_steinmetz': res.get('n_steinmetz'), 'pten_like': res.get('pten_like_windows'),
        'placement_test': res.get('placement_validation')}
    json.dump(out, open(os.path.join(C.OUT, 'map_stages.json'), 'w'))
    print('training', len(out['training']), 'refined', len(out['refined']), 'heldout', len(out['heldout']),
          'pten', len(out['pten']))


if __name__ == '__main__':
    main()
