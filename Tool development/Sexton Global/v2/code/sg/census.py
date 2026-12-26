# -*- coding: utf-8 -*-
"""What the featurized public data covers: regions, mice and probe orientations (VACC job, small outputs).

    python -m sg.census        # -> <store>/census/{coverage.json, orientations.json, summary.json}

coverage: for every Beryl region and division, the labelled bins, shanks, mice and sources that pass through it
(published labels). orientations: for every shank with a histology track, the least-squares track's angle from
vertical (theta), azimuth (phi: 0 = tip toward posterior... as traj.angles_of), entry and tip points, length
in the brain and stretch, so the angles the model has seen can be compared with what a lab plans.
"""
import json
import os
from collections import Counter, defaultdict

import numpy as np

from . import cfg, dataset as D, onto
from .traj import angles_of, truth_line

SOURCES = ['ibl', 'allen_vc', 'allen_vbn', 'openscope', 'shield', 'steinmetz', 'pfcmap']


def main():
    out_dir = os.path.join(cfg.ROOT, 'census')
    os.makedirs(out_dir, exist_ok=True)
    srcs = [s for s in SOURCES if os.path.isdir(os.path.join(cfg.FEATS, s))]
    shanks = D.load_all(srcs, min_bins=1)
    bcls = onto.beryl_classes()
    acr = onto.acronym
    reg = defaultdict(lambda: {'bins': 0, 'shanks': set(), 'mice': set(), 'sources': Counter()})
    div = defaultdict(lambda: {'bins': 0, 'shanks': set(), 'mice': set(), 'sources': Counter()})
    ori = []
    per_src = defaultdict(lambda: {'shanks': 0, 'mice': set(), 'bins': 0, 'labelled_bins': 0, 'with_ap': 0,
                                   'with_track': 0, 'no_track': 0})
    for s in shanks:
        ps = per_src[s.source]
        ps['shanks'] += 1
        ps['mice'].add(s.mouse)
        ps['bins'] += len(s.y)
        ps['labelled_bins'] += int((s.div >= 0).sum())
        ps['with_ap'] += int(np.isfinite(s.F[:, -4:]).any())
        for b in np.unique(s.beryl[s.beryl >= 0]):
            r = reg[int(b)]
            r['bins'] += int((s.beryl == b).sum())
            r['shanks'].add(s.key)
            r['mice'].add(s.mouse)
            r['sources'][s.source] += 1
        for d in np.unique(s.div[s.div >= 0]):
            r = div[int(d)]
            r['bins'] += int((s.div == d).sum())
            r['shanks'].add(s.key)
            r['mice'].add(s.mouse)
            r['sources'][s.source] += 1
        tr = truth_line(s.ccf, s.y)
        if tr is None:
            ps['no_track'] += 1
            continue
        ps['with_track'] += 1
        tip, u, st = tr
        th, ph = angles_of(u)
        inb = s.div > 0
        path = []  # divisions met from the top of the shank down, in order
        for d in s.div:
            if d > 0 and (not path or path[-1] != onto.DIV_NAMES[int(d)]):
                path.append(onto.DIV_NAMES[int(d)])
        ori.append({'key': s.key, 'source': s.source, 'family': s.family, 'mouse': s.mouse,
                    'theta_deg': round(th, 2), 'phi_deg': round(ph, 2), 'stretch': round(float(st), 3),
                    'tip_ccf_um': [round(float(v)) for v in tip],
                    'top_ccf_um': [round(float(v)) for v in tip + st * float(np.max(s.y)) * u],
                    'span_um': float(np.ptp(s.y)), 'in_brain_um': float(inb.sum() * cfg.BIN_UM),
                    # where the top of the shank leans, relative to its tip (CCF: +AP posterior, +DV ventral)
                    'top_leans_ap': 'posterior' if u[0] > 0 else 'anterior',
                    'top_leans_ml': 'lateral' if u[2] * (tip[2] - 5700.0) > 0 else 'medial',
                    'ap_tilt_deg': round(float(np.degrees(np.arctan2(abs(u[0]), -u[1]))), 2),
                    'ml_tilt_deg': round(float(np.degrees(np.arctan2(abs(u[2]), -u[1]))), 2),
                    'path': path})
    cov = []
    for b, r in sorted(reg.items(), key=lambda kv: -kv[1]['bins']):
        aid = int(bcls[b])
        cov.append({'beryl_id': aid, 'acronym': acr(aid), 'division': onto.DIV_NAMES[int(onto.levels([aid])[0][0])]
                    if onto.levels([aid])[0][0] >= 0 else None, 'bins': r['bins'], 'shanks': len(r['shanks']),
                    'mice': len(r['mice']), 'sources': dict(r['sources'])})
    dcov = [{'division': onto.DIV_NAMES[d], 'bins': r['bins'], 'shanks': len(r['shanks']), 'mice': len(r['mice']),
             'sources': dict(r['sources'])} for d, r in sorted(div.items())]
    th = np.array([o['theta_deg'] for o in ori])
    summ = {'sources': {k: {**{kk: vv for kk, vv in v.items() if kk != 'mice'}, 'mice': len(v['mice'])}
                        for k, v in per_src.items()},
            'shanks': len(shanks), 'mice': len({s.mouse for s in shanks}),
            'beryl_regions_seen': len(cov), 'beryl_regions_with_5_mice': sum(1 for c in cov if c['mice'] >= 5),
            'beryl_classes': int(len(bcls)),
            'theta_deg_quantiles': {q: float(np.percentile(th, q)) for q in (5, 25, 50, 75, 95)} if len(th) else {},
            'theta_by_source': {sname: {q: float(np.percentile([o['theta_deg'] for o in ori if o['source'] == sname], q))
                                        for q in (5, 50, 95)}
                                for sname in sorted({o['source'] for o in ori})}}
    cfg.atomic_json(os.path.join(out_dir, 'coverage.json'), {'beryl': cov, 'division': dcov})
    cfg.atomic_json(os.path.join(out_dir, 'orientations.json'), ori)
    cfg.atomic_json(os.path.join(out_dir, 'summary.json'), summ)
    print(json.dumps(summ, indent=1), flush=True)


if __name__ == '__main__':
    main()
