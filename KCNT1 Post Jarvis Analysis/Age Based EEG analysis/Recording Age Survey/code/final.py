"""Decide probe per unique recording, attach DOB/age, write table rows to final.json."""
import json, re, datetime as dt, collections
import openpyxl

J = json.load(open('joined.json'))
M = json.load(open('meta.json'))
sheet, arch, vos = M['sheet'], M['arch'], M['vos']
ROOT = '\\\\netfiles03.uvm.edu\\bigdata_jbarry\\Jeremy3\\KCNT1\\'
MONTHS = r'(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)'

def D(s):
    if not s or s == 'None': return None
    try: return dt.date.fromisoformat(str(s)[:10])
    except ValueError: return None

def mouse_from(segs):
    for seg in segs:
        if re.match(r'^\d{4}-\d{2}-\d{2}_', seg): continue
        m = re.search(r'(?i)(?:^|[_\s])m0*(\d{2,4})(?=_|$|\s)', seg) or re.search(r'(?i)[_]M(\d{2,4})_', seg)
        if m: return m.group(1).lstrip('0')
        s = re.sub(r'(?i)kcnt1|knct1|kcbt1|kcnt', '_', seg)
        s = re.sub(r'(?i)s\d+[a-z]*\d*', '_', s)
        nums = re.findall(r'(?<!\d)(\d{3,4})(?!\d)', s)
        nums = [n.lstrip('0') for n in nums if not re.match(r'^[01]\d[0-3]\d2[0-6]$', n)]
        if nums: return nums[0]
    return None

def sess_from(seg):
    m = re.search(r'(?i)s0*(\d+)(b?)(?=_|$|' + MONTHS + r'|[^a-z0-9])', seg)
    return ('s%d%s' % (int(m.group(1)), m.group(2).lower())) if m else None

FP_H3 = [84, 86, 87, 93, 92, 79, 81, 83]
FP_H10 = ([84, 104, 95, 106, 105, 91, 86, 107], [64, 87, 69, 85, 86, 67, 66, 84])
def probe_map(o):
    c = (o['cfg_at_start'] or '').replace('Last<-', '').upper()
    if 'H3' in c: return 'H3', 'config name'
    if 'H10' in c or 'H1-D' in c: return 'H10', 'config name'
    fp = o.get('ad_fp')
    if fp == FP_H3: return 'H3', 'channel map (H3 layout)'
    if fp in FP_H10: return 'H10', 'channel map (H10 layout)'
    return None, None

# notebook + binder: (mouse, session) -> [(date, modality)]
wb = openpyxl.load_workbook('labops.xlsx', read_only=True, data_only=True)
nb = collections.defaultdict(list)
for r in list(wb['Lab Notebook Import'].iter_rows(values_only=True))[1:]:
    if r[3] and r[4] and r[7]:
        nb[(str(int(r[3])), str(r[4]).lower())].append((r[2].date() if isinstance(r[2], dt.datetime) else None, r[7], 'Lab Notebook'))
for r in list(wb['Recording Binder Import'].iter_rows(values_only=True))[1:]:
    if r[2] and r[4] and r[10]:
        try: mid = str(int(float(r[2])))
        except Exception: continue
        nb[(mid, str(r[4]).lower())].append((r[0].date() if isinstance(r[0], dt.datetime) else None, r[10], 'Recording Binder'))

def mod(x):
    x = str(x).upper()
    return 'H3' if 'H3' in x else 'H10' if 'H10' in x else None

def probe_sheet(mid, sess, day):
    if not mid: return None, None, None
    base = re.sub(r'b$', '', sess or '')
    for (k, s), lst in nb.items():
        pass
    for d_, m_, src in nb.get((mid, sess or ''), []) + (nb.get((mid, base), []) if base != sess else []):
        if d_ is None or d_ == day:
            return mod(m_), src + ' (session %s)' % sess, None
    sh = sheet.get(mid)
    if sh:
        hits = []
        for name, b in sh['probes'].items():
            ss = [x.strip().lower() for x in re.split(r'[,\s]+', str(b['sessions'] or '')) if x.strip()]
            ss = ['s%d%s' % (int(m.group(1)), m.group(2)) for m in (re.match(r's0*(\d+)(b?)', x) for x in ss) if m]
            if sess and sess in ss:
                bd = D(b['date'])
                if bd is None or bd == day or abs((bd - day).days) <= 2:
                    hits.append(name)
        if len(set(mod(h) for h in hits)) == 1:
            return mod(hits[0]), 'Lab Ops "%s" Sessions list' % hits[0], hits[0]
        dated = [name for name, b in sh['probes'].items() if D(b['date']) == day]
        kinds = set(mod(n) for n in dated)
        if len(kinds) == 1:
            return kinds.pop(), 'Lab Ops "%s" date' % dated[0], dated[0]
        if len(kinds) > 1:
            return None, 'Lab Ops: both H3 and H10 dated %s' % day, None
    a = arch.get(mid)
    if a:
        for col in ('h3', 'h10'):
            if D(a[col]) == day:
                return col.upper(), 'KCNT1 Archive "%s probe" date' % col.upper(), None
    return None, None, None

# ---- dedup by (mouse, start) -----------------------------------------------------
groups = collections.OrderedDict()
for o in J:
    rel = o['path'][len(ROOT):] if o['path'].startswith(ROOT) else o['path']
    parts = rel.split('\\')
    o['mouse'] = mouse_from(parts[1:-1]) or (o['mouse_jarvis'] if o['mouse_jarvis'] not in ('None', None) else None)
    o['session'] = sess_from(parts[-2]) if len(parts) >= 3 else None
    key = (o['mouse'], o['folder_time'])
    groups.setdefault(key, []).append(o)

rows = []
for (mid, ft), copies in groups.items():
    real = [c for c in copies if c['has_data']]
    best = sorted(real or copies, key=lambda c: ('EarlyRecs' in c['path'], 'WTunknown' in c['path'] or 'NOT_SURE' in c['path'], c['jarvis_gid'] is None, len(c['path'])))[0]
    day = D(ft)
    pm, pm_how = probe_map(best)
    ps, ps_how, block = probe_sheet(mid, best['session'], day)
    if pm and ps and pm != ps: verdict = 'CONFLICT'
    elif pm and ps: verdict = 'agree'
    elif pm: verdict = 'recording only'
    elif ps: verdict = 'sheet only'
    else: verdict = 'unknown'
    probe = pm or ps
    v = (vos.get(mid) or [{}])[0] if mid else {}
    sh = sheet.get(mid, {}) if mid else {}
    ar = arch.get(mid, {}) if mid else {}
    dob_v, dob_s, dob_a = D(v.get('dob')), D(sh.get('dob')), D(ar.get('dob'))
    dob = dob_v or dob_s or dob_a
    dob_src = 'VOS cage card' if dob_v else 'Lab Ops sheet' if dob_s else 'KCNT1 Archive' if dob_a else None
    others = [x for x in (dob_s, dob_a) if x]
    dob_check = ('' if not dob_v else 'sheet agrees' if all(x == dob_v for x in others) and others else
                 ('sheet says %s' % ', '.join(sorted(set(str(x) for x in others if x != dob_v))) if others else 'VOS only'))
    age_d = (day - dob).days if dob and day else None
    blk = sh.get('probes', {}).get(block) if block else None
    if blk is None and sh:
        for name, b in sh.get('probes', {}).items():
            if D(b['date']) == day and mod(name) == probe:
                blk, block = b, name; break
    geno = sh.get('yh') or ar.get('yh')
    geno = {'wt': 'WT', 'het': 'Het', 'hom': 'Hom'}.get(str(geno).strip().lower(), geno)
    rows.append(dict(
        mouse=mid, session=best['session'], recording_folder=best['rec_folder'],
        recorded_at=ft, recorded_date=str(day) if day else None, recorded_time=ft[11:16] if ft else None,
        probe=probe, probe_from_recording=pm, recording_basis=pm_how, probe_from_sheet=ps, sheet_basis=ps_how, probe_check=verdict,
        cheetah_config=best['cfg_at_start'],
        sheet_block=block, sheet_block_date=str(D(blk['date'])) if blk and D(blk['date']) else (str(blk['raw']) if blk and blk['raw'] not in (None, False) else None),
        sheet_block_time=str(blk['time']) if blk and blk['time'] else None,
        date_check=(None if not blk or not D(blk['date']) else 'same day' if D(blk['date']) == day else '%+d d vs sheet' % (day - D(blk['date'])).days),
        dob=str(dob) if dob else None, dob_source=dob_src, dob_vos=str(dob_v) if dob_v else None, dob_sheet=str(dob_s) if dob_s else None,
        dob_check=dob_check, age_days=age_d, age_weeks=round(age_d / 7, 1) if age_d is not None else None,
        genotype=geno, sex_vos=v.get('sex'), sex_sheet=sh.get('sex') or ar.get('sex'), cage_vos=v.get('cage'), strain_vos=v.get('strain'),
        has_data=best['has_data'], ncs_gb=best['ncs_gb'], n_csc=best['n_ncs'], n_copies=len(copies),
        jarvis_gid=best['jarvis_gid'], jarvis_retired=best['jarvis_retired'], season=best['season'],
        path=best['path'], other_copies=' | '.join(c['path'][len(ROOT):] for c in copies if c is not best)))
rows.sort(key=lambda r: (int(r['mouse']) if r['mouse'] and r['mouse'].isdigit() else 99999, r['recorded_at'] or ''))
json.dump(rows, open('final.json', 'w'), indent=1, default=str)
c = collections.Counter((r['probe'], r['probe_check'], r['has_data']) for r in rows)
for k, v in sorted(c.items(), key=str): print(k, v)
print('--- conflicts / unknown with data')
for r in rows:
    if r['has_data'] and r['probe_check'] in ('CONFLICT', 'unknown'):
        print(r['mouse'], r['session'], r['recorded_at'], r['probe_from_recording'], r['recording_basis'], r['probe_from_sheet'], r['sheet_basis'], (r['cheetah_config'] or '')[:40])
print('--- H3 real by mouse')
h3 = [r for r in rows if r['probe'] == 'H3' and r['has_data']]
bym = collections.defaultdict(list)
for r in h3: bym[r['mouse']].append(r)
for m, rs in bym.items():
    print(m, rs[0]['genotype'], rs[0]['dob'], rs[0]['dob_source'], rs[0]['dob_check'], len(rs), sorted(set(r['recorded_date'] for r in rs)), [r['age_days'] for r in rs][:3], set(r['probe_check'] for r in rs), set(r['date_check'] for r in rs))
