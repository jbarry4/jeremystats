# -*- coding: utf-8 -*-
"""Sexton's layer reading for every recording in the review, from readings that already exist (DS review, 12-18 night).

    python -I readings.py

  * the 80 Miss check recordings: their Lab-S-4fold localizations (the Localizer, 12-17);
  * our curated KCNT1 WT sessions: the lab track's own out-of-fold reading (store/lab/probs_A.pkl: the Lab-S fold model
    that never saw the mouse, scored with purpose 'lab'), decoded with that member's transitions;
  * other KCNT1 WT first sessions: the 12-15 Localizer batch (public L-plain-5fold);
  * the rest: none. The store marks those shards for no-label pretraining only and its guard refuses to score them;
    they get the DS figure and a starting probe copied from the same mouse (place.py), clearly marked, until the user
    decides whether the Localizer should read them.
Writes data/loc/<key>.json for the lab-track readings and data/list_full.json (call, call_source, loc_id).
"""
import json
import os
import pickle
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
V3 = os.path.dirname(ROOT)
sys.path.insert(0, V3)
from sexton import decode as DEC, labels  # noqa: E402

LOCS = os.path.join(os.path.dirname(V3), 'Sexton Localizer', 'localizations')
MODELS = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jeremy3\Sexton Localizer\models\Lab-S-4fold'


def main():
    C = list(labels.common().CLASSES)
    lst = json.load(open(os.path.join(ROOT, 'data', 'list.json'), encoding='utf-8'))
    probs = pickle.load(open(os.path.join(ROOT, 'data', 'probs_A.pkl'), 'rb'))
    man = json.load(open(os.path.join(MODELS, 'manifest.json')))
    held = {k: m['run'] for m in man['members_info'] for k in m['lab'].get('held_out_keys') or []}
    lplain = {}
    for d in os.listdir(LOCS):
        mm = re.match(r'KCNT1_WT_kcnt1_\d+_kcnt1_(m\d+)_([a-z0-9]+)_', d)
        if mm:
            lplain['kcnt1_wt_%s_%s' % (mm.group(1), mm.group(2))] = d
    os.makedirs(os.path.join(ROOT, 'data', 'loc'), exist_ok=True)
    n = {'Lab-S (Localizer)': 0, 'Lab-S (lab track)': 0, 'public L (Localizer)': 0, 'none': 0}
    for r in lst:
        if r['source'] == 'misscheck':
            r['call_source'] = 'Sexton, our-lab model (Lab-S-4fold, the member that never saw this mouse; Localizer 12-17)'
            n['Lab-S (Localizer)'] += 1
            continue
        unit = r['shard'].split('/', 1)[1]
        if unit in probs:
            P = np.asarray(probs[unit]['P'], float)
            run = held.get('KCNT1/%s' % r['mouse'][1:])
            trans = np.load(os.path.join(MODELS, run, 'transitions.npy'))
            vp = DEC.viterbi(P, DEC.for_spacing(trans, 20.0))
            bad = [False] * 64
            for c in r['lab_bad']:
                bad[c - 1] = True
            json.dump({'key': r['key'], 'shard': r['shard'], 'bundle': 'Lab-S-4fold', 'members': [run],
                       'classes': C, 'P': np.round(P, 4).tolist(), 'path': [int(x) for x in vp],
                       'call': [C[int(x)] for x in vp], 'bad': bad, 'pitch_um': 20.0,
                       'from': 'store/lab/probs_A.pkl (lab track, 12-16)'},
                      open(os.path.join(ROOT, 'data', 'loc', r['key'] + '.json'), 'w'))
            r['call'] = [C[int(x)] for x in vp]
            r['call_source'] = ('Sexton, our-lab model (Lab-S-4fold member %s, which never saw this mouse; the lab '
                                'track\'s own reading, 12-16)' % run)
            n['Lab-S (lab track)'] += 1
        elif r['key'] in lplain:
            J = json.load(open(os.path.join(LOCS, lplain[r['key']], 'localization.json'), encoding='utf-8'))
            r['loc_id'] = lplain[r['key']]
            r['call'] = [J['result']['classes'][int(x)] for x in J['result']['path']]
            r['call_source'] = 'Sexton, public model (L-plain-5fold; Localizer 12-15). Not read by the our-lab model yet.'
            n['public L (Localizer)'] += 1
        else:
            r['call'] = None
            r['call_source'] = None
            n['none'] += 1
    for r in lst:
        r['call_missing'] = r.get('call') is None
        if r['call'] is None:
            r['call'] = ['other'] * 64  # analyze.py and the figures need a strip; the page says there is no reading
    json.dump(lst, open(os.path.join(ROOT, 'data', 'list_full.json'), 'w', encoding='utf-8'), indent=1)
    print(n)
    print('no reading:', [r['key'] for r in lst if r['call_missing']])


if __name__ == '__main__':
    main()
