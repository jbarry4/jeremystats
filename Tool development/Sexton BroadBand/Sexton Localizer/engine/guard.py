# -*- coding: utf-8 -*-
"""The HARD RULE at the door (the user, 2026-12-14): mutant and manipulated mice are read only after the model is
frozen and with the user's go-ahead. The lab's list (v3/EXCLUDED_MUTANTS.csv) names every such recording with its raw
folder; a recording dropped into the localizer is checked against it by folder, so a copy on another drive is caught
too (the last two folder names must match).

    status: 'listed-mutant'  on the list as excluded or pending: refused unless localizer.json allows listed mutants
            'wt-score-only'  our PTEN WT baselines: may be localized (never trained on)
            'wt'             our WT recordings confirmed for no-label pretraining: may be localized
            'unlisted'       not on the list: localized, with a reminder that the list is the lab's record
"""
import csv
import json
import os
import re

_CACHE = {}


def _norm(p):
    p = str(p or '').replace('/', '\\').rstrip('\\').lower()
    p = re.sub(r'^\\\\netfiles03\.uvm\.edu\\bigdata_jbarry', 'netfiles', p)
    p = re.sub(r'^\\netfiles\\bigdata_jbarry', 'netfiles', p)  # the VACC's /netfiles/bigdata_jbarry, after the swap
    return p


def _tail(p, k=2):
    parts = [x for x in _norm(p).split('\\') if x]
    return '\\'.join(parts[-k:])


def load(csv_path):
    if csv_path in _CACHE:
        return _CACHE[csv_path]
    full, tails = {}, {}
    if os.path.exists(csv_path):
        for r in csv.DictReader(open(csv_path, encoding='utf-8')):
            for key in ('raw_path', 'vacc_path'):
                if r.get(key):
                    full[_norm(r[key])] = r
                    # one entry per recording: a row's raw and VACC paths end in the same two folders (12-16 review:
                    # counted twice, every KCNT1 copy opened through another drive came back 'unlisted')
                    tails.setdefault(_tail(r[key]), {})[(r.get('source'), r.get('unit'))] = r
    _CACHE[csv_path] = (full, tails)
    return full, tails


def mouse_key(source_or_project, mouse):
    """'PTEN/2', 'KCNT1/416': one name for a mouse whatever the source spells it ('m2', 'kcnt1_416', 'm416')."""
    sp = str(source_or_project or '').lower()
    proj = 'KCNT1' if 'kcnt1' in sp else 'PTEN' if ('pten' in sp or sp == 'ctl') else sp.upper()
    nums = re.findall(r'\d+', str(mouse or '').lower().replace('kcnt1', ''))
    return '%s/%s' % (proj, nums[-1]) if nums else None


def identity(row):
    """The mouse a list row belongs to (mouse_key), or None."""
    if not row:
        return None
    return mouse_key(row.get('source') or row.get('group'), row.get('mouse'))


def check(path, csv_path):
    full, tails = load(csv_path)
    if not full:
        return {'status': 'no-list', 'text': 'The lab list of mutant and manipulated recordings (EXCLUDED_MUTANTS.csv) '
                                             'was not found, so this recording could not be checked against it.'}
    r = full.get(_norm(path))
    if r is None:
        hits = list((tails.get(_tail(path)) or {}).values())
        if len(hits) == 1:
            r = hits[0]
        elif len(hits) > 1:
            bad = [h for h in hits if h.get('status') in ('excluded', 'pending')]
            if bad:  # an ambiguous folder name that a listed mutant shares is refused, never waved through
                h = bad[0]
                return {'status': 'listed-mutant', 'row': h,
                        'text': 'This folder name matches %d recordings on the lab list, %d of them mutant or manipulated '
                                '(e.g. %s, %s). Mutant and manipulated recordings are read only after the model is frozen, '
                                'with the go-ahead.' % (len(hits), len(bad), h.get('mouse') or '?', h.get('genotype') or '?')}
            mice = {identity(h) for h in hits}
            if len(mice) == 1:
                r = hits[0]
            else:
                return {'status': 'unlisted', 'text': 'This folder name matches %d WT recordings of different mice on the '
                                                      'lab list; open it from its own folder to say which.' % len(hits)}
    if r is None:
        return {'status': 'unlisted', 'text': 'Not on the lab list of mutant and manipulated recordings.'}
    return verdict(r)


def verdict(r):
    st = r.get('status')
    gt = r.get('genotype') or '?'
    grp = r.get('group') or r.get('source') or ''
    who = '%s, %s' % (r.get('mouse') or '?', gt) + ('' if grp and grp in gt else ' (%s)' % grp)
    if st in ('excluded', 'pending'):
        return {'status': 'listed-mutant', 'row': r,
                'text': 'On the lab list as %s: %s. Reason: %s. Mutant and manipulated recordings are read only after '
                        'the model is frozen, with the go-ahead.' % (st, who, r.get('reason') or '')}
    if st == 'score_only':
        return {'status': 'wt-score-only', 'row': r, 'text': 'A WT baseline (%s): localized only, never trained on.' % who}
    if st == 'pretrain_ok':
        return {'status': 'wt', 'row': r, 'text': 'A WT recording (%s).' % who}
    return {'status': 'unlisted', 'row': r, 'text': 'On the list with status %s.' % st}


def by_unit(csv_path):
    """(source, unit) -> list row."""
    k = ('units', csv_path)
    if k not in _CACHE:
        _CACHE[k] = {}
        if os.path.exists(csv_path):
            for r in csv.DictReader(open(csv_path, encoding='utf-8')):
                _CACHE[k][(r.get('source'), r.get('unit'))] = r
    return _CACHE[k]


def resolve(path, csv_path):
    """The guard's verdict on what a path really holds (12-16 review): a raw recording (by its folder), a shard the
    Localizer built (by the raw folder it was built from, meta.json spec.origin), or a v3 store shard (by its own
    source and unit on the list). A shard re-read or replayed is judged as the recording it came from."""
    g = check(path, csv_path)
    mp = os.path.join(str(path), 'meta.json')
    if os.path.isdir(str(path)) and os.path.exists(mp):
        try:
            m = json.load(open(mp))
        except (OSError, ValueError):
            return g
        origin = (m.get('spec') or {}).get('origin')
        if origin and _norm(origin) != _norm(path):
            g2 = check(origin, csv_path)
            if g2.get('row') is not None or g2['status'] == 'listed-mutant':
                g = g2
        row = by_unit(csv_path).get((m.get('source'), m.get('unit')))
        if row is not None:
            g = verdict(row)
    return g
