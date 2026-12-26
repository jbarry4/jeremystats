# -*- coding: utf-8 -*-
"""Numbers for the Leadline summary deck, read from the same result files as the paper (released network L3s).

    python deck/deck_data.py        writes deck/deck_data.json, then: node deck/build_deck.js

No recording key is read or written here: lab results are group tables only, and no genotype field is used.
"""
import json
import os
import sys

os.environ.setdefault('LEADLINE_RELEASE', 'L3s')
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'paper', 'code'))
import paper_numbers as P  # noqa: E402

N = P.collect()
PAPER = P.PAPER
LABRES = P.LABRES


def f(k):
    v = N.get(k)
    return None if v in (None, P.PENDING) else v


def load(*p):
    path = os.path.join(*p)
    return json.load(open(path, encoding='utf-8')) if os.path.exists(path) else None


D = {'release': N['release']}
keys = ['folds1to4.planned_fused', 'folds1to4.planned_fused.ci', 'folds1to4.planned_fused.mice', 'labs.planned_fused',
        'labs.planned_fused.ci', 'labs.planned_fused.mice', 'ucl.planned_fused', 'ucl.planned_fused.ci',
        'ucl.planned_fused.mice', 'folds1to4.planned_plan', 'folds1to4.blind_fused', 'labs.blind_fused',
        'folds1to4.planned_fused.macro', 'net.tau0', 'net.tau0.macro', 'folds1to4.recall_min12',
        'folds1to4.planned.ece_raw', 'folds1to4.planned.ece_scaled', 'folds1to4.planned.near200',
        'folds1to4.planned.absent', 'folds1to4.track.planned.tip_um', 'folds1to4.track.blind.tip_um',
        'folds1to4.track.blind_over_1mm', 'folds1to4.track.beats_plan', 'coverage.n_shanks', 'coverage.n_mice',
        'coverage.span_median', 'gbm.gbm_ctx2_tau0', 'timing.median_s', 'timing.range_s', 'tests.n',
        'emu.L3.span640', 'emu.L3s.span640', 'emu.L3.pitch100', 'emu.L3.pitch100g', 'emu.L3s.pitch100g',
        'emu.L3.lfonly_span640', 'emu.L3s.lfonly_span640', 'emu.L3.full', 'emu.L3s.full',
        'emu.L3.span640_fullref']
D['n'] = {k: f(k) for k in keys}
D['n']['tests.n'] = str(sum(1 for ln in open(os.path.join(ROOT, 'tests', 'test_leadline.py'), encoding='utf-8')
                            if ln.lstrip().startswith('def test_')))

# plan quality (released network)
pl = load(PAPER, 'plans_%s.json' % N['release'])
D['plans'] = [{'tip': x, 'plan': round(pl['variants'][v]['plan']['accuracy'] * 100, 1),
               'fused': round(pl['variants'][v]['fused']['accuracy'] * 100, 1),
               'search_tip': round(pl['variants'][v]['tracks']['tip_um']['median'])}
              for v, x in (('p0', 0), ('p250', 250), ('fuse', 500), ('p1000', 1000))]

# lab check: group tables only (no keys, no genotype)
GROUPS = ['KCNT1 2026', 'PTEN 2023-25', 'KCNT1 2023-25', 'all']
lead = load(LABRES, 'lab_compare_leadline_%s.json' % N['release'])['table']
res = load(LABRES, 'lab_compare_%s_pspl.json' % N['release'])['table']
D['lab'] = {g: {'n': res[g]['n'], 'hits': res[g]['hits'], 'misses': res[g]['misses'],
                'brain': lead[g]['global_dg_both'], 'network': res[g]['global_dg_both'],
                'track': res[g]['track_dg_both'], 'hpc': res[g]['v5_both_blades'], 'v3': res[g]['v3_both_blades'],
                'agree': round(lead[g]['agree_v5_median'] * 100)} for g in GROUPS}

# package against research code
rg = load(ROOT, 'review', 'results', 'regression.json')
D['reg'] = {'no_gaps_n': rg['division_agree_no_gaps']['n'], 'no_gaps_mean': rg['division_agree_no_gaps']['mean'],
            'gaps_n': rg['recordings_with_gaps'], 'gaps_mean': round(rg['division_agree_with_gaps']['mean'] * 100, 1),
            'pmax': round(rg['p_division_maxdiff_no_gaps']['max'], 4), 'layers': rg['layer_agree']['mean'],
            'n': rg['n_recordings']}

# release files
REL = r'E:\Sexton Data\Leadline\release_1.1.0'
D['release_files'] = []
for fn in ('leadline-1.1.0-py3-none-any.whl', 'leadline-models-1.1.0.tar.gz'):
    p = os.path.join(REL, fn)
    D['release_files'].append({'name': fn, 'mb': round(os.path.getsize(p) / 1e6, 1)})
for fn in ('wheel.sha256', 'leadline-models-1.1.0.tar.gz.sha256'):
    for line in open(os.path.join(REL, fn), encoding='utf-8'):
        h, name = line.split()
        for r in D['release_files']:
            if r['name'] == name:
                r['sha256'] = h

json.dump(D, open(os.path.join(HERE, 'deck_data.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(json.dumps(D, indent=1, ensure_ascii=False)[:3000])
