"""Sextant's wide cohort (2026-11-28): every PTEN mouse, every KCNT1 non-urethane H3 mouse.

    python -I sx_cohort.py <scratch dir> <GUI_logs> -> cohort_local.json, cohort_vacc.json, cohort_notes.txt
"""
import glob, json, os, sys

S, LOGS = sys.argv[1], sys.argv[2]
BS = chr(92)
by = json.load(open(os.path.join(S, 'sess.json')))
kj = json.load(open(os.path.join(S, 'kjoin.json')))
braces = json.load(open(os.path.join(S, 'braces_gids.json')))
VNET = '/netfiles/bigdata_jbarry/'
VREC = '/gpfs2/scratch/sakhava1/sextant_112826/rec/'
PRELIM = '/gpfs2/scratch/sakhava1/kcnt1_prelim/rec/'
PRELIM_GIDS = {'sdcedca6715fb', 's44851809ecd5', 's69cf561a98cf', 'se0c7b6ba6d5a', 's6d234609d2c2', 's9a8f6138b49e',
               'sbe6942b19db2', 's655a06b22296', 's9619387fd35c', 's7581e004cecd'}
notes = []


def netrel(paths):
    for p in paths or []:
        q = p.replace('/', BS)
        i = q.lower().find('bigdata_jbarry' + BS)
        if i >= 0:
            return q[i + 15:].replace(BS, '/')
    for p in paths or []:
        if p[:2].upper() == 'Y:':
            return p[3:].replace(BS, '/')
    return None


def locked(gid, dupes=()):
    return any(c for g in (gid,) + tuple(dupes or ()) for c, _n in braces.get(g, []))


out = []
# ---- PTEN: the feeder sheet's baseline recording of every mouse with a mouse record (m6 out: standing rule)
mice = {}
for f in glob.glob(os.path.join(LOGS, 'mice', 'PTEN__m*.json')):
    d = json.load(open(f, encoding='utf-8'))
    mice[int(d['mouse'])] = d.get('attrs') or {}
for g, m in by.items():
    if m.get('project') != 'PTEN' or m.get('retired') or m.get('condition') != 'base':
        continue
    mo = int(m['mouse'])
    if mo == 6:
        notes.append('PTEN m6 left out (standing rule: exclude m6 from everything)')
        continue
    a = mice.get(mo)
    if not a:
        notes.append('PTEN m%d %s: baseline but no mouse record (no genotype); left out' % (mo, g))
        continue
    grp = a.get('group')
    out.append({'mouse': 'm%d' % mo, 'group': grp, 'gid': g, 'project': 'PTEN', 'section': 'pten',
                'session': m.get('session'), 'hemisphere': m.get('hemisphere'), 'label': m.get('label'),
                'subgroup': a.get('subgroup'), 'pspikes': a.get('subgroup') == 'IED+',
                'net': netrel(m.get('paths')), 'probe_why': 'PTEN pilot: every recording an H3 (Jarvis: %s)' % (m.get('probe') or 'not marked'),
                'lock': locked(g)})
# ---- KCNT1
geno = {'WT': 'WT', 'Het': 'Het', 'Hom': 'Hom'}
h3 = [r for r in kj if r['probe'] == 'H3' and r['mouse'] not in ('None',)]
bym = {}
for r in h3:
    bym.setdefault(r['mouse'], []).append(r)
for mo, rs in sorted(bym.items(), key=lambda x: int(x[0])):
    lk = [r for r in rs if locked(r['gid'], r.get('dupes'))]
    if lk:
        r, sec = lk[0], 'lock'
    else:
        ok = [r for r in rs if (r['dur'] or 0) >= 400]
        if not ok:
            notes.append('KCNT1 m%s: no H3 recording of 400 s or more; left out' % mo)
            continue
        r, sec = max(ok, key=lambda r: r['dur'] or 0), 'rest'
    m = by[r['gid']]
    g = geno.get(r.get('geno'))
    if not g:
        notes.append('KCNT1 m%s: genotype %r on the sheet' % (mo, r.get('geno')))
    others = ['s%s' % x['session'] for x in rs if x is not r]
    out.append({'mouse': 'm%s' % mo, 'group': g or '?', 'gid': r['gid'], 'project': 'KCNT1', 'section': sec,
                'session': r['session'], 'hemisphere': r.get('sheet_side') or m.get('hemisphere'),
                'label': m.get('label') or 'KCNT1 m%s s%s %s' % (mo, r['session'], str(r['start'])[:10]),
                'net': r['net'].replace(BS, '/'), 'probe_why': r['why'], 'lock': bool(lk),
                'duration_s': r['dur'], 'other_h3': others})
    if len(lk) > 1:
        notes.append('KCNT1 m%s: more than one Lock recording; used s%s' % (mo, r['session']))
# side/hemisphere unknown
for e in out:
    if e['hemisphere'] not in ('L', 'R'):
        notes.append('%s %s %s: side unknown (placed on the right; mirrored if it was left)' % (e['project'], e['mouse'], e['gid']))
loc = {'recordings': out}
json.dump(loc, open(os.path.join(S, 'cohort_local.json'), 'w'), indent=1)
vac = []
for e in out:
    v = dict(e)
    v['path'] = (PRELIM if e['gid'] in PRELIM_GIDS else VREC) + e['gid']
    v['netfiles'] = VNET + e['net'] if e['net'] else None
    vac.append(v)
json.dump({'recordings': vac}, open(os.path.join(S, 'cohort_vacc.json'), 'w'), indent=1)
open(os.path.join(S, 'cohort_notes.txt'), 'w').write('\n'.join(notes) + '\n')
import collections
print(collections.Counter((e['project'], e['section'], e['group']) for e in out))
print(len(out))
print('\n'.join(notes))
