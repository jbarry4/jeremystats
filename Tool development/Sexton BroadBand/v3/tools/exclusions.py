# -*- coding: utf-8 -*-
"""Build v3/EXCLUDED_MUTANTS.csv, the single source of truth for recordings no model may learn from.

    python -I tools/exclusions.py [--public public_exclusions.csv]

HARD RULE (user, 2026-12-14): no exposure of mutant or manipulated mice in ANY part of training or model
selection (supervised heads, no-label pretraining, normalization and scaling statistics, filterbank or
tokenizer fitting, anchor and convention fitting, candidate-track tuning, hyperparameter search, early
stopping, checkpoint or ablation selection, haze calibration).

status column:
  excluded      mutant or manipulated: never read for training or selection (quarantined shards)
  pending       our own recordings that may be normal, held until the user confirms each group
  pretrain_ok   our own WT recordings the user confirmed: no-label pretraining only (never labels or scores)
  score_only    the 12 PTEN WT baselines: read only to score the PTEN pages, never for training or tuning
Rows come from our own unit lists (KCNT1 genotype per mouse; PTEN group and day from the folder and the PTEN
cohort) plus public_exclusions.csv (public recordings with a manipulation, from the source audit).
"""
import argparse
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
UNITS = os.environ.get('SEXTON3_UNITS') or r'E:\Sexton Data\v3\units'
FIELDS = ['status', 'source', 'unit', 'mouse', 'genotype', 'group', 'condition', 'session', 'raw_path', 'vacc_path',
          'reason']
# groups of our WT recordings the user has confirmed for no-label pretraining (HARD RULE step 5), with the date
CONFIRMED = {'KCNT1 WT': '2026-12-14 ("Use all of them": all 17 mice, every session)'}


def load(name):
    p = os.path.join(UNITS, name + '.jsonl')
    return [json.loads(ln) for ln in open(p, encoding='utf-8')] if os.path.exists(p) else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--public', default=os.path.join(V3, 'public_exclusions.csv'))
    a = ap.parse_args()
    rows = []
    for u in load('barry_kcnt1'):
        g = u.get('genotype') or 'unknown'
        mut = g.lower() in ('hom', 'het')
        confirmed = (not mut) and 'KCNT1 WT' in CONFIRMED
        rows.append({'status': 'excluded' if mut else ('pretrain_ok' if confirmed else 'pending'),
                     'source': 'barry_kcnt1', 'unit': u['unit'],
                     'mouse': u['mouse'], 'genotype': g, 'group': 'KCNT1', 'condition': 'awake H3 session',
                     'session': u.get('session', u['unit']), 'raw_path': u.get('raw_dir', ''),
                     'vacc_path': u.get('vacc_path', ''),
                     'reason': ('KCNT1 %s (mutant)' % g) if mut else
                     ('KCNT1 WT: confirmed by the user %s for no-label pretraining only' % CONFIRMED['KCNT1 WT']
                      if confirmed else 'KCNT1 WT: held until the user confirms this group')})
    for u in load('barry_pten_other'):
        path = u.get('raw_dir', '')
        grp = u.get('group') or ''
        low = path.lower()
        geno = 'PTEN DKO' if '\\pten_dko\\' in low else ('PTEN KO' if grp == 'PTEN' else 'WT (CTL)')
        if grp == 'CTL':
            # every CTL mouse on record has a baseline and CNO day(s) only (model/pten_ctl_cohort.json); the
            # baselines are pten_baselines, so these non-baseline CTL days are the CNO days
            cond, reason = 'CNO day', 'PTEN WT CNO day (manipulated)'
        else:
            cond = 'CNO day' if 'cno' in low else 'baseline or CNO (mutant either way)'
            reason = '%s (mutant)' % geno
        rows.append({'status': 'excluded', 'source': 'barry_pten_other', 'unit': u['unit'], 'mouse': u['mouse'],
                     'genotype': geno, 'group': grp, 'condition': cond, 'session': u.get('session', u['unit']),
                     'raw_path': path, 'vacc_path': '', 'reason': reason})
    for u in load('pten_baselines'):
        rows.append({'status': 'score_only', 'source': 'pten_baselines', 'unit': u['unit'], 'mouse': u.get('mouse', ''),
                     'genotype': 'WT (CTL)', 'group': 'CTL', 'condition': 'baseline', 'session': u['unit'],
                     'raw_path': u.get('raw_dir', ''), 'vacc_path': '',
                     'reason': 'PTEN WT baseline: scored for the PTEN pages only; never training, tuning or calibration'})
    if os.path.exists(a.public):
        for r in csv.DictReader(open(a.public, encoding='utf-8')):
            rows.append({k: r.get(k, '') for k in FIELDS})
    seen = set()
    out = []
    for r in rows:
        k = (r['source'], r['unit'])
        if k in seen:
            continue
        seen.add(k)
        out.append(r)
    p = os.path.join(V3, 'EXCLUDED_MUTANTS.csv')
    with open(p + '.tmp', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(out)
    os.replace(p + '.tmp', p)
    from collections import Counter
    print('wrote', p, len(out), 'rows:', dict(Counter((r['status'], r['source']) for r in out)))


if __name__ == '__main__':
    main()
