# -*- coding: utf-8 -*-
"""Leadline results of the lab regression (review/regress_lab.py) in sg.labread's format, so the lab comparison of
Sexton Global v2 (v2/lab/compare.py) scores the package's own calls (fused division, region inside the division,
planned track) the same way.

    python review/to_labread_format.py <leadline_regress folder> <out folder>
"""
import json
import math
import os
import sys

BREGMA_AP, BREGMA_LR = 5400.0, 5700.0   # sg.labread's convention for tip_bregma_mm
src, dst = sys.argv[1:3]
os.makedirs(dst, exist_ok=True)
n = 0
for key in sorted(os.listdir(src)):
    p = os.path.join(src, key, 'leadline_result.json')
    if not os.path.exists(p):
        continue
    R = json.load(open(p, encoding='utf-8'))
    S = R['shanks'][0]
    B = S['brain']
    bins = []
    for b in B['bins']:
        h = b['height_um']
        # H3 wired top-first: contact k (0 = top) sits at (63 - k) x 20 um
        contacts = [k for k in range(64) if math.floor((63 - k) * 20.0 / 40.0 + 1e-6) == math.floor(h / 40.0)]
        bins.append({'height_um': h, 'contacts': contacts, 'division': b['division'], 'p_division': b['p_division'],
                     'p_hpf': b['division_probabilities'].get('HPF', 0.0), 'beryl': b['region']})

    def track(t):
        return {'tip_ccf_um': t['tip_ccf_um'], 'theta_deg': t['theta_deg'],
                'tip_bregma_mm': {'AP': round((BREGMA_AP - t['tip_ccf_um'][0]) / 1000.0, 2),
                                  'ML': round(abs(t['tip_ccf_um'][2] - BREGMA_LR) / 1000.0, 2)},
                'path_beryl_top_down': t['atlas_region_top_down'], 'path_division_top_down': t['atlas_division_top_down']}
    out = {'key': key, 'source': 'leadline %s' % R['leadline'], 'bins_top_down': bins,
           'tracks_planned': [track(t) for t in B.get('tracks', [])] if B.get('track_mode') == 'planned' else [],
           'tracks_blind': [track(t) for t in B.get('tracks', [])] if B.get('track_mode') == 'blind' else []}
    with open(os.path.join(dst, key + '.json'), 'w') as f:
        json.dump(out, f)
    n += 1
print('converted', n)
