# -*- coding: utf-8 -*-
"""Fill the data part of rounds_manifest.json from the frozen probe list and the features.

    python -I manifest_data.py
"""
import glob
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths as P  # noqa: E402

NAMES = {'ibl': 'IBL Brain-wide Map', 'allen_vbn': 'Allen Visual Behavior', 'allen_vc': 'Allen Visual Coding',
         'openscope': 'OpenScope (DANDI 000690)', 'steinmetz': 'Steinmetz et al. 2019', 'dvorak': 'Dvorak et al. 2021',
         'huszar': 'Huszar et al. 2022 (Buzsaki Lab)', 'pten': 'Our PTEN controls'}
LABEL = {'ibl': 'histology aligned to physiology (75 um) or registration only (150 um)',
         'allen_vbn': 'optical tomography to CCF (~125 um)', 'allen_vc': 'optical tomography to CCF (~125 um)',
         'openscope': 'optical tomography to CCF (~125 um)', 'steinmetz': 'SHARP-Track histology (88.7 um)',
         'dvorak': 'none (32-site linear, 50 um)', 'huszar': 'none (shanks of 300 um)', 'pten': 'none'}
ROLE = {'ibl': 'training and test', 'allen_vbn': 'training and test', 'allen_vc': 'training and test',
        'openscope': 'training and test', 'steinmetz': 'training and test',
        'dvorak': 'landmark and DS1/DS2 checks (no positions)', 'huszar': 'short shanks; ripple checks only',
        'pten': 'placed only, never trains'}


def main():
    keys = set(json.load(open(os.path.join(P.RUNS, 'probe_list.json')))['keys'])
    hold = set(json.load(open(os.path.join(P.RUNS, 'holdout.json')))['keys'])
    rows = []
    for f in glob.glob(os.path.join(P.FEATS, '*', '*.npz')):
        z = np.load(f)
        info = json.loads(str(z['info']))
        m = info['meta']
        key = '%s/%s' % (m['dataset'], m['rid'])
        rows.append({'ds': m['dataset'], 'key': key, 'subject': m.get('subject'), 'fs': float(m.get('source_fs') or 0),
                     'in': key in keys or key in hold or m['dataset'] not in ('ibl', 'allen_vbn', 'allen_vc',
                                                                                'openscope', 'steinmetz'),
                     'held': key in hold, 'prec': m.get('precision')})
    d = pd.DataFrame(rows)
    d = d[d['in']]
    man = json.load(open(os.path.join(P.RUNS, 'rounds_manifest.json')))
    ds = []
    for k in ['ibl', 'allen_vbn', 'allen_vc', 'openscope', 'steinmetz', 'dvorak', 'huszar', 'pten']:
        x = d[d.ds == k]
        if not len(x):
            continue
        rate = 'raw 2.5 kHz -> 1,250 Hz' if k in ('ibl', 'steinmetz') else '1,250 Hz' if k != 'dvorak' else \
            '2 kHz -> 1,250 Hz'
        if k == 'ibl':
            na = int((x.fs < 600).sum())
            rate += '; %d probes only as the 250 Hz aggregate' % na
        ds.append({'name': NAMES[k], 'probes': str(len(x)) + (' (%d held out)' % x.held.sum() if x.held.any() else ''),
                   'mice': str(x.subject.nunique()), 'labels': LABEL[k], 'rate': rate, 'role': ROLE[k]})
    man['datasets'] = ds
    lab = d[d.ds.isin(['ibl', 'allen_vbn', 'allen_vc', 'openscope', 'steinmetz'])]
    man['n_mice'] = int(lab.subject.nunique())
    man['n_labelled_probes'] = int(len(lab))
    json.dump(man, open(os.path.join(P.RUNS, 'rounds_manifest.json'), 'w'), indent=1)
    print(pd.DataFrame(ds).to_string())


if __name__ == '__main__':
    main()
