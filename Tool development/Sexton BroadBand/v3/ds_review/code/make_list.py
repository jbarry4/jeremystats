# -*- coding: utf-8 -*-
"""DS review (2026-12-18 night): every recording Sexton uses from our lab, in one list.

    python -I make_list.py

  * the 80 Miss check v2 recordings (60 PTEN on the DS sheet, WT/KO/DKO, baseline and CNO days; 20 KCNT1), already read
    whole on the VACC (misscheck2), with their Lab-S-4fold localizations;
  * every other lab shard Sexton holds (v3/lab_shards.txt: our WT, the lab track's training and pretraining set),
    which here means 36 more KCNT1 WT sessions. Their raw folders come from the shards' own specs (data/shard_meta.raw,
    dumped from the VACC store); bad contacts from the DS sheet's KCNT1 'Bad Channel' column, else the probe's usual 59,
    plus any the shard marks.

Writes data/list.json. Each entry: key, name, project, group, genotype, cond, mouse, session, vacc_path, lab_bad,
trainable (may train Sexton v4: our WT on a baseline day; never a mutant or a manipulated day), loc_id (a Localizer
localization, or None until the VACC reads it), shard (store shard, or None), source ('misscheck' or 'lab_shard').
Genotypes come from the existing lists (the Miss check list and the shards' own WT status); nothing reads YH here.
"""
import csv
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
V3 = os.path.dirname(ROOT)
MC = os.path.join(V3, 'miss_check')
OUT = os.path.join(ROOT, 'data')


def main():
    mc = json.load(open(os.path.join(MC, 'v2', 'data', 'list.json'), encoding='utf-8'))
    raw = open(os.path.join(OUT, 'shard_meta.raw'), encoding='utf-8').read()
    meta = json.loads(raw[:raw.index('\n')] if '\n' in raw else raw)
    lab = [ln.strip() for ln in open(os.path.join(V3, 'lab_shards.txt'), encoding='utf-8') if ln.strip()]
    kc_bad = {}
    for r in csv.DictReader(open(os.path.join(MC, 'data', 'kcnt1.csv'), encoding='utf-8')):
        try:
            k = (int(float(r['Mouse ID'])), int(float(r['Session'])))
        except (TypeError, ValueError):
            continue
        v = str(r.get('Bad Channel') or '').strip()
        if v and v.lower() not in ('nan', 'none'):
            kc_bad[k] = sorted(int(float(x)) for x in v.replace(' ', '').split(',') if x)
    out, seen = [], {}
    for r in mc:
        e = {k: r.get(k) for k in ('key', 'name', 'project', 'genotype', 'cond', 'mouse', 'session', 'vacc_path',
                                   'lab_bad', 'loc_id', 'sheet', 'sheet_note', 'listing', 'call')}
        e['group'] = ('PTEN ' + r['genotype'].replace('PTEN ', '')) if r['project'] == 'PTEN' else 'KCNT1 ' + r['genotype']
        e['trainable'] = bool(r['genotype'] in ('WT', 'PTEN WT') and r['cond'] in ('base', 'awake'))
        e['source'] = 'misscheck'
        e['shard'] = None
        out.append(e)
        if r['project'] == 'KCNT1':
            seen[(r['mouse'], r['session'])] = e
        else:
            seen[(r['mouse'], r['cond'])] = e
    n_new = 0
    for sh in lab:
        src, unit = sh.split('/', 1)
        m = meta.get(sh)
        if src == 'pten_baselines':
            mouse = unit.split('_')[0]
            e = seen.get((mouse, 'base'))
            if e is not None:
                e['shard'] = sh
            continue
        mm = re.match(r'kcnt1_(m\d+)_([a-z0-9]+)_(\d{4}-\d\d-\d\d_\d\d-\d\d-\d\d)$', unit)
        mouse, sess, when = mm.group(1), mm.group(2), mm.group(3)
        e = seen.get((mouse, mouse + sess))
        if e is not None:
            e['shard'] = sh
            continue
        num = int(mouse[1:])
        snum = re.match(r's(\d+)', sess)
        bad = kc_bad.get((num, int(snum.group(1)))) if snum else None
        bad = sorted(set((bad or [59]) + (m.get('bad') or [])))
        label = sess if sess != 'nan' else when[:10]
        out.append({'key': 'kcnt1_wt_%s_%s' % (mouse, sess), 'name': 'KCNT1 WT %s %s' % (mouse, label),
                    'project': 'KCNT1', 'genotype': 'WT', 'group': 'KCNT1 WT', 'cond': 'awake', 'mouse': mouse,
                    'session': mouse + sess, 'vacc_path': m['vacc_path'], 'lab_bad': bad, 'loc_id': None,
                    'sheet': None, 'sheet_note': '', 'listing': None, 'call': None, 'trainable': True,
                    'source': 'lab_shard', 'shard': sh, 'recorded': when})
        n_new += 1
    json.dump(out, open(os.path.join(OUT, 'list.json'), 'w', encoding='utf-8'), indent=1)
    print(len(out), 'recordings;', n_new, 'new lab-shard sessions;',
          sum(e['trainable'] for e in out), 'may train v4;',
          sum(1 for e in out if e['shard']), 'tied to a store shard')


if __name__ == '__main__':
    main()
