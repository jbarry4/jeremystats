# -*- coding: utf-8 -*-
"""Write v3/public_exclusions.csv: public recordings with a manipulation (constitution 2.7 and the user's
HARD RULE of 2026-12-14), found by the source audit (E:/Sexton Data/v3/audit_dandi.json and the Buzsaki
databank's project folders). tools/exclusions.py merges it into EXCLUDED_MUTANTS.csv.

    python -I tools/public_exclusions.py
"""
import csv
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
UNITS = os.environ.get('SEXTON3_UNITS') or r'E:\Sexton Data\v3\units'
FIELDS = ['status', 'source', 'unit', 'mouse', 'genotype', 'group', 'condition', 'session', 'raw_path', 'vacc_path',
          'reason']
RAT_ASSETS = {'sub-e14-2m3/sub-e14-2m3_ses-e14-2m3-201019_behavior+ecephys.nwb',
              'sub-e16-3m1/sub-e16-3m1_ses-e16-3m1-210111_behavior+ecephys.nwb'}


def load(name):
    return [json.loads(ln) for ln in open(os.path.join(UNITS, name + '.jsonl'), encoding='utf-8')]


def row(u, reason, genotype='', condition=''):
    return {'status': 'excluded', 'source': u['source'], 'unit': u['unit'],
            'mouse': str(u.get('subject', '')).split('/')[-1], 'genotype': genotype, 'group': 'public',
            'condition': condition, 'session': u.get('session', ''),
            'raw_path': u.get('path') or u.get('lfp_url') or '', 'vacc_path': '', 'reason': reason}


def main():
    out = []
    for u in load('buzsaki_globus'):
        proj = re.search(r'data.globus.org/([^/]+)/([^/]+)/', u.get('lfp_url', ''))
        proj = proj.group(2) if proj else '?'
        if 'IED' in proj:
            out.append(row(u, 'Buzsaki databank, SoulaM "IED Manuscript": interictal epileptiform discharges, so '
                              'epilepsy- or disease-model mice; no per-mouse genotype in our metadata', 'unknown',
                           'project ' + proj))
        else:
            out.append(row(u, 'Buzsaki databank, %s: PV/SST interneuron lines from a manipulation study; '
                              'no per-session condition in our metadata, held out until verified' % proj, 'Cre line',
                           'project ' + proj))
    for u in load('buzsaki_dandi'):
        if u.get('dandiset') == '000568':
            out.append(row(u, 'DANDI 000568: pulsed optogenetic stimulation in every session; CNO and injection '
                              'sessions', 'CamkII/Ai32 (ChR2)', 'optogenetic stimulation'))
        elif u.get('path') in RAT_ASSETS:
            out.append(row(u, 'DANDI 000552: subject strain recorded as Long Evans (rat); mouse-only', 'Long Evans',
                           'species'))
    for u in load('openscope_dandi'):
        if u.get('dandiset') == '000253':
            out.append(row(u, 'DANDI 000253 (OpenScope Global/Local Oddball): optogenetic silencing sessions',
                           'Sst/Pvalb-Cre;Ai32', 'optogenetic silencing'))
        elif u.get('dandiset') == '001417':
            out.append(row(u, 'DANDI 001417 (OpenScope Psycode): psilocybin given mid-session', 'Sst-Cre;Ai32',
                           'drug (psilocybin)'))
    p = os.path.join(V3, 'public_exclusions.csv')
    with open(p, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(out)
    from collections import Counter
    print('wrote', p, len(out), dict(Counter(r['source'] for r in out)))


if __name__ == '__main__':
    main()
