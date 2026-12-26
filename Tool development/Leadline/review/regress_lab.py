# -*- coding: utf-8 -*-
"""Regression of the Leadline package against the research code, on the 77 lab-check recordings (VACC).

The user's go-ahead of 2026-12-25 covers reading these recordings with the frozen models; nothing trains here.
Each recording is read the way a user would read it (generic .npy reader, the built-in cambridge-h3 probe wired
top-first, the lab's bad contacts given, the automatic screen off so the bad contacts match the research runs,
hippocampus read over the whole shank, the same planned tip as sg.labread). The outputs are compared afterwards
(review/compare_regression.py) with sg.labread (Global L3) and the v5 lab check (pspl).

    python review/regress_lab.py <labread_recordings.json> <Jarvis_temp root> <labread L3 folder> <out> <bundle>
                                 [--part k --parts n] [--device cpu]
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import leadline  # noqa: E402

ap = argparse.ArgumentParser()
for k in ('list', 'root', 'labread', 'out', 'bundle'):
    ap.add_argument(k)
ap.add_argument('--part', type=int, default=0)
ap.add_argument('--parts', type=int, default=1)
ap.add_argument('--device', default='cpu')
a = ap.parse_args()
recs = json.load(open(a.list, encoding='utf-8'))[a.part::a.parts]
os.makedirs(a.out, exist_ok=True)
for r in recs:
    out = os.path.join(a.out, r['key'])
    if os.path.exists(os.path.join(out, 'leadline_result.json')):
        print('done before', r['key'], flush=True)
        continue
    L = json.load(open(os.path.join(a.labread, r['key'] + '.json')))
    tip = L['plan']['tip_ccf_um']
    t0 = time.time()
    try:
        res = leadline.read(os.path.join(a.root, r['data_dir']), probe='cambridge-h3', channel_order='top-first',
                            bad=[c - 1 for c in L['bad_contacts']], auto_bad=False,
                            plan={'ccf_tip_um': tip, 'ccf_entry_um': [tip[0], tip[1] - 2000.0, tip[2]]},
                            hippocampus='always', notch='off', out=out, device=a.device, bundle=a.bundle,
                            fs=1250.0, scale_uv=0.25, log=lambda *x: None)
        print('read', r['key'], '%.0f s' % (time.time() - t0), res['shanks'][0].get('hippocampus', {}).get('placement'),
              flush=True)
    except Exception as e:  # noqa: BLE001
        print('FAILED', r['key'], type(e).__name__, e, flush=True)
