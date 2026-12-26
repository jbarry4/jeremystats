# -*- coding: utf-8 -*-
"""Leadline package vs the research code on the 77 lab-check recordings (outputs of review/regress_lab.py).

    python review/compare_regression.py <leadline_regress folder> <labread L3 folder> <v5 lab check v5pspl folder>

Brain: per-bin division and region against sg.labread (Global L3, same frozen networks), matched by bin height;
the planned track tip. Hippocampus: per-contact layer against the v5 lab check (pspl, same 50 networks) and the
placement sentence. Writes review/results/regression.json.
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from leadline.hippocampus.readout import placement  # noqa: E402

LL, L3, V5 = sys.argv[1:4]
rows = []
for key in sorted(os.listdir(LL)):
    p = os.path.join(LL, key, 'leadline_result.json')
    if not os.path.exists(p):
        continue
    R = json.load(open(p, encoding='utf-8'))
    S = R['shanks'][0]
    r = {'key': key}
    g = os.path.join(L3, key + '.json')
    if os.path.exists(g) and S.get('brain'):
        G = json.load(open(g))
        gb = {round(b['height_um']): b for b in G['bins_top_down']}
        lb = {round(b['height_um']): b for b in S['brain']['bins']}
        common = sorted(set(gb) & set(lb))
        r['bins_ll'], r['bins_research'], r['bins_common'] = len(lb), len(gb), len(common)
        # the research reading (sg.labread) reports the networks' own calls; the package keeps them beside its
        # fused call (division_network, region_top3[0]), so the implementation check compares like with like
        net = lambda b: b.get('division_network', b['division'])
        top = lambda b: b['region_top3'][0][0] if b.get('region_top3') else b['region']
        r['division_agree'] = float(np.mean([gb[h]['division'] == net(lb[h]) for h in common]))
        r['region_agree'] = float(np.mean([gb[h]['beryl'] == top(lb[h]) for h in common]))
        r['p_division_maxdiff'] = float(max(abs(gb[h]['p_division'] - lb[h].get('p_division_network',
                                                                                lb[h]['p_division']))
                                            for h in common))
        r['fused_changed'] = float(np.mean([lb[h]['division'] != net(lb[h]) for h in common]))
        # bins with no usable contact: the package keeps them as missing rows (review round 3), the research
        # reading dropped them, so the networks see different context on these recordings only
        r['gap_bins'] = int(S['brain'].get('gap_bins', 0))
        if S['brain'].get('tracks') and G.get('tracks_planned'):
            a = np.array(S['brain']['tracks'][0]['tip_ccf_um'])
            b = np.array(G['tracks_planned'][0]['tip_ccf_um'])
            r['planned_tip_diff_um'] = float(np.linalg.norm(a - b))
    v = os.path.join(V5, key + '.json')
    h = S.get('hippocampus') or {}
    if os.path.exists(v) and h.get('layers'):
        V = json.load(open(v))
        lv = V['layers'] if isinstance(V['layers'], list) else json.loads(V['layers'])
        ll = h['layers']
        n = min(len(lv), len(ll))
        r['hpc_rows'] = len(ll)
        r['layer_agree'] = float(np.mean([a == b for a, b in zip(lv[:n], ll[:n])]))
        r['placement_ll'] = h.get('placement')
        r['placement_v5'] = placement(lv)
        r['windows_same'] = None
        ws = V.get('window_starts_s')
        if ws is not None and h.get('window_starts_s') is not None:
            ws = ws if isinstance(ws, list) else json.loads(ws)
            r['windows_same'] = bool(len(ws) == len(h.get('window_starts_s', [])) and
                                     np.allclose(ws, h.get('window_starts_s', []), atol=1e-3))
    rows.append(r)


def summ_sel(k, keep):
    v = [r[k] for r in rows if r.get(k) is not None and keep(r)]
    return {'n': len(v), 'mean': float(np.mean(v)) if v else None, 'min': float(np.min(v)) if v else None,
            'max': float(np.max(v)) if v else None}


def summ(k):
    v = [r[k] for r in rows if r.get(k) is not None]
    return {'n': len(v), 'mean': float(np.mean(v)) if v else None, 'min': float(np.min(v)) if v else None,
            'median': float(np.median(v)) if v else None}


out = {'n_recordings': len(rows), 'division_agree': summ('division_agree'), 'region_agree': summ('region_agree'),
       'fused_changed': summ('fused_changed'),
       'division_agree_no_gaps': summ_sel('division_agree', lambda r: not r.get('gap_bins')),
       'division_agree_with_gaps': summ_sel('division_agree', lambda r: r.get('gap_bins')),
       'p_division_maxdiff_no_gaps': summ_sel('p_division_maxdiff', lambda r: not r.get('gap_bins')),
       'recordings_with_gaps': sum(bool(r.get('gap_bins')) for r in rows),
       'p_division_maxdiff': summ('p_division_maxdiff'), 'planned_tip_diff_um': summ('planned_tip_diff_um'),
       'layer_agree': summ('layer_agree'),
       'placement_same': sum(r.get('placement_ll') == r.get('placement_v5') for r in rows if 'placement_v5' in r),
       'placement_n': sum('placement_v5' in r for r in rows),
       'windows_same': sum(bool(r.get('windows_same')) for r in rows),
       'windows_checked': sum(r.get('windows_same') is not None for r in rows),
       'rows': rows}
os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results'), exist_ok=True)
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results', 'regression.json'), 'w') as f:
    json.dump(out, f, indent=1)
print(json.dumps({k: v for k, v in out.items() if k != 'rows'}, indent=1))
# recording keys can carry a genotype: print row numbers and numbers only, never the key
for i, r in enumerate(rows):
    if (r.get('division_agree') or 1) < 0.99 or (r.get('layer_agree') or 1) < 0.95:
        print('row', i, {k: v for k, v in r.items() if k != 'key'})
