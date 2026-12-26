# -*- coding: utf-8 -*-
"""Our lab's own layer labels (12-16, the user's go-ahead: our WT may train, leave-one-mouse-out only).

Truth = Sextant's per-contact layers (_Jarvis/app/web/seahorse/sextant/<gid>.json, answer.layers), the placements the
curated DS1/DS2 work was drawn on. Mapped to Sexton's 16 classes; the dentate's two blades are kept apart
(molecular layer above the first granule run = ml_up, below it = ml_lo).

    python -I tools/lab_labels.py table            -> lab_labels.json (unit -> per-contact class names; WT only)
    python -I tools/lab_labels.py score <loc_dir>  -> score the Localizer's saved calls against it

Mutants and manipulated mice never enter: Sextant's group must be WT/CTL AND the recording must not be listed in
EXCLUDED_MUTANTS.csv as excluded.
"""
import csv
import glob
import json
import os
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
JS = os.path.normpath(os.path.join(V3, '..', '..', '..', '_Jarvis', 'app', 'web', 'seahorse', 'sextant'))
OUT = os.path.join(V3, 'lab_labels.json')

MAP = {'ctx': 'ctx', 'wm': 'wm', 'alv': 'alv', 'ca1so': 'ca1so', 'ca1sp': 'ca1sp', 'ca1sr': 'ca1sr',
       'ca1slm': 'ca1slm', 'hil': 'hil', 'sub': 'sub', 'pros': 'sub', 'th': 'th', 'mb': 'other', 'brain': 'other',
       'hpf': None}
CLASSES = ['ctx', 'wm', 'alv', 'ca1so', 'ca1sp', 'ca1sr', 'ca1slm', 'ml_up', 'gcl', 'hil', 'ml_lo', 'ca3', 'ca2',
           'sub', 'th', 'other']


def to_sexton(L):
    gcl = [i for i, l in enumerate(L) if l.startswith('gcl')]
    first_g = gcl[0] if gcl else None
    out = []
    for i, l in enumerate(L):
        m = re.match(r'(iml|mml|oml)(\d)', l)
        if m:
            lower = m.group(2) == '2' or (first_g is not None and i > first_g)
            out.append('ml_lo' if lower else 'ml_up')
        elif l.startswith('gcl'):
            out.append('gcl')
        elif l.startswith('ca3'):
            out.append('ca3')
        elif l.startswith('ca2'):
            out.append('ca2')
        else:
            out.append(MAP.get(l))
    return out


SHARDS_TXT = os.path.join(V3, 'lab_shards.txt')  # "<source>/<unit>" per line: the VACC store's pten_baselines and
# barry_kcnt1 shards (ssh ... 'ls <store>/shards/pten_baselines <store>/shards/barry_kcnt1' written as source/unit)


def excluded_units():
    """(source, unit) of every recording the list keeps out (excluded or pending)."""
    p = os.path.join(V3, 'EXCLUDED_MUTANTS.csv')
    return {(r['source'], r['unit']) for r in csv.DictReader(open(p, encoding='utf-8'))
            if r['status'] in ('excluded', 'pending')}


def table():
    """Sextant's WT placements, each attached to its shard (source, unit) on the VACC store; a placement whose shard is
    on the exclusion list (excluded or pending) is dropped, whatever Sextant's group says."""
    ex = excluded_units()
    shards = [l.strip() for l in open(SHARDS_TXT) if l.strip()] if os.path.exists(SHARDS_TXT) else []
    if not shards:
        raise SystemExit('lab_shards.txt is missing or empty: list the store shards first (see SHARDS_TXT)')
    units = [s.split('/', 1)[1] for s in shards]
    src_of = {s.split('/', 1)[1]: s.split('/', 1)[0] for s in shards}
    rows = {}
    for p in sorted(glob.glob(os.path.join(JS, 's*.json'))):
        d = json.load(open(p))
        L = (d.get('answer') or {}).get('layers')
        grp = str(d.get('group') or '')
        if not L or grp.upper() not in ('WT', 'CTL'):
            continue
        lab = d.get('label') or ''
        if d.get('project') == 'PTEN' and 'PTEN ' not in lab + ' ':
            continue
        mouse = str(d.get('mouse') or '')
        date = (re.search(r'(\d{4}-\d{2}-\d{2})', lab) or [None, None])[1]
        r = {'gid': d['gid'], 'project': d.get('project'), 'mouse': mouse, 'label': lab, 'date': date,
             'session': d.get('session'), 'bad': d.get('bad') or [], 'sextant': L, 'layers': to_sexton(L)}
        u = find_unit(r, units)
        r['unit'], r['source'] = u, (src_of.get(u) if u else None)
        if u and (r['source'], u) in ex:
            print('dropped (on the exclusion list):', r['source'], u)
            continue
        rows[d['gid']] = r
    return rows, ex


def find_unit(r, units):
    for u in units:
        if r['gid'] in u:
            return u
    m = re.sub(r'\D', '', r['mouse'])
    for u in units:
        if m and ('_m%s_' % m) in u and r['date'] and r['date'] in u:
            s = r.get('session')
            if s is None or ('_s%s_' % s) in u:
                return u
    return None


def score(loc_dir, rows):
    out = []
    for d in sorted(glob.glob(os.path.join(loc_dir, '*', 'calls.csv'))):
        name = os.path.basename(os.path.dirname(d))
        r = find_unit_rev(name, rows)
        if r is None:
            continue
        calls = [c['layer'] for c in csv.DictReader(open(d))]
        out.append(compare(name, r, calls))
    return out


def find_unit_rev(name, rows):
    for r in rows.values():
        if r['gid'] in name:
            return r
    for r in rows.values():
        m = re.sub(r'\D', '', r['mouse'])
        if m and ('_m%s_' % m) in name and r['date'] and r['date'] in name:
            s = r.get('session')
            if s is None or ('_s%s_' % s) in name:
                return r
    return None


def compare(name, r, calls):
    T = r['layers']
    n = min(len(T), len(calls))
    ok = [i for i in range(n) if T[i] is not None and (i + 1) not in set(r['bad'])]  # Sextant's bad list holds contact numbers (1-based)
    ex = np.mean([calls[i] == T[i] for i in ok])
    w1 = np.mean([calls[i] in T[max(0, i - 1):i + 2] for i in ok])
    def centre(lst, k):
        ii = [i for i in range(n) if lst[i] == k]
        return float(np.mean(ii)) if ii else None
    d = {}
    for k in ('ca1sp', 'gcl', 'hil', 'ml_lo'):
        a, b = centre(calls, k), centre(T, k)
        d[k] = None if a is None or b is None else 20.0 * (a - b)
    return {'name': name, 'gid': r['gid'], 'mouse': r['mouse'], 'project': r['project'], 'exact': ex, 'tol1': w1,
            'n': len(ok), 'centre_err_um': d, 'has_hil_true': 'hil' in T, 'has_hil_call': 'hil' in calls,
            'has_mllo_true': 'ml_lo' in T, 'has_mllo_call': 'ml_lo' in calls}


def main():
    rows, ex = table()
    if sys.argv[1] == 'table':
        json.dump(rows, open(OUT, 'w'), indent=1)
        print(len(rows), 'WT placements ->', OUT)
        from collections import Counter
        print(Counter(r['project'] for r in rows.values()))
        return
    res = score(sys.argv[2], rows)
    for x in res:
        print('%-45s exact %.2f  tol1 %.2f  hil true/call %s/%s  ml_lo true/call %s/%s  centres %s' % (
            x['name'][:45], x['exact'], x['tol1'], x['has_hil_true'], x['has_hil_call'], x['has_mllo_true'],
            x['has_mllo_call'], {k: (None if v is None else int(v)) for k, v in x['centre_err_um'].items()}))
    if res:
        print('MEAN exact %.3f tol1 %.3f over %d' % (np.mean([x['exact'] for x in res]),
                                                     np.mean([x['tol1'] for x in res]), len(res)))
    json.dump(res, open(os.path.join(V3, 'lab_baseline_score.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
