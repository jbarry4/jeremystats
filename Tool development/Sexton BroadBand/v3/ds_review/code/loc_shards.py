# -*- coding: utf-8 -*-
"""On the VACC: Sexton's layer reading (the Lab-S-4fold bundle, exactly what the Localizer runs) for lab shards that
have no Localizer localization yet (DS review, 2026-12-18). Reads the store shards the lab track was built on, so no
raw file is re-read. Scoring only: nothing trains.

    python loc_shards.py <list.json> <out_dir> [<bundle_dir>]

For each list entry with a shard and no loc_id: the member(s) of the bundle that never saw the mouse (a curated mouse
is read only by the fold model that held it out; a mouse no fold holds out is read by all four), the ensemble mean,
the anatomical-order (Viterbi) path. Writes <out_dir>/<key>.json: classes, P (rows x 16), path, depth_um, bad, members.
"""
import json
import os
import re
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = '/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/code/v3'
STORE = '/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/store'
sys.path.insert(0, CODE)
sys.path.insert(0, os.path.join(HERE, 'locengine'))
import localize  # noqa: E402  (a copy of Sexton Localizer/engine/localize.py)
# NOTE (12-18): data.Unit refuses these store shards for scoring (EXCLUDED_MUTANTS.csv: pretrain_ok = no-label
# pretraining only), so this script stops at the guard. It is kept unchanged; the guard is not worked around.


def mouse_key(project, mouse):
    nums = re.findall(r'\d+', str(mouse or ''))
    return '%s/%s' % (project, nums[-1]) if nums else None


def main():
    lst = json.load(open(sys.argv[1]))
    out = sys.argv[2]
    bdir = sys.argv[3] if len(sys.argv) > 3 else os.path.join(STORE, 'bundles', 'Lab-S-4fold')
    os.makedirs(out, exist_ok=True)
    bundle = json.load(open(os.path.join(bdir, 'manifest.json')))
    bundle['path'] = bdir
    infos = [m for m in bundle.get('members_info', []) if m.get('lab')]
    for r in lst:
        if not r.get('shard') or r.get('loc_id'):
            continue
        dst = os.path.join(out, r['key'] + '.json')
        if os.path.exists(dst):
            continue
        t0 = time.time()
        sd = os.path.join(STORE, 'shards', r['shard'])
        key = mouse_key(r['project'], r['mouse'])
        held = [m['run'] for m in infos if key in (m['lab'].get('held_out_keys') or [])]
        members = held or list(bundle['members'])
        Pm, used, fam = localize.predict(sd, bundle, n_windows=24, members=members)
        rz = np.load(os.path.join(sd, 'rows.npz'))
        depth = np.asarray(rz['depth_um'], float)
        bad = np.asarray(rz['bad'], bool)
        dec = localize.decode(Pm, dict(bundle, members=used), depth)
        C = localize.classes()
        json.dump({'key': r['key'], 'shard': r['shard'], 'bundle': bundle['name'], 'members': used,
                   'mouse_key': key, 'held_out': bool(held), 'family_note': fam, 'classes': C,
                   'P': np.round(dec['P'], 4).tolist(), 'path': [int(x) for x in dec['path']],
                   'call': [C[int(x)] for x in dec['path']], 'agree': np.round(dec['agree'], 3).tolist(),
                   'depth_um': depth.tolist(), 'bad': bad.tolist(), 'pitch_um': float(dec['pitch']),
                   'bands': dec['bands'], 'borders': dec['borders']}, open(dst, 'w'))
        print('done', r['key'], 'members', used, '%.0f s' % (time.time() - t0), flush=True)


if __name__ == '__main__':
    main()
