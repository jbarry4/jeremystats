"""Join recording folders + Jarvis registry + Lab Ops sheet + VOS cards into one table."""
import json, re, os, datetime as dt, collections
import openpyxl

recs = json.load(open('recs2.json'))
sess = json.load(open('sess.json'))
vos = json.load(open('vos_all.json'))

# ---- Jarvis registry by folder tail ------------------------------------------
def tail(p):
    p = p.replace('/', '\\').rstrip('\\')
    return '\\'.join(p.split('\\')[-3:]).lower()
reg = {}
for s in sess:
    for p in s['paths']:
        reg.setdefault(tail(p), s)

# ---- VOS: tag -> (dob, sex, cage, strain) -------------------------------------
def iso(t):
    t = str(t or '').strip()
    for f in ('%m/%d/%y', '%m/%d/%Y', '%Y-%m-%d'):
        try: return dt.datetime.strptime(t, f).date()
        except ValueError: pass
    return None
vosd = collections.defaultdict(list)
for v in vos:
    tag = str(v.get('Extracted Sorting ID') or '').lstrip('0')
    if tag and tag != '0':
        vosd[tag].append(dict(dob=iso(v['DOB']), dob_raw=v['DOB'], sex=v['Sex'], cage=v['Cage Card'], strain=v.get('Strain')))

# ---- Lab Ops sheet ------------------------------------------------------------
wb = openpyxl.load_workbook('labops.xlsx', read_only=True, data_only=True)
rows = list(wb['KCNT1 Active 2.0'].iter_rows(values_only=True))
H = rows[0]
sheet = {}
def d(x): return x.date() if isinstance(x, dt.datetime) else None
for r in rows[1:]:
    if r[0] is None: continue
    mid = str(int(r[0])) if isinstance(r[0], float) else str(r[0]).strip()
    probes = {}
    for col, name in ((27, 'H3 probe (L)'), (31, 'H3 probe (R)'), (35, 'H10 probe (L)'), (39, 'H10 probe (R)'), (43, 'H10 opto (L)'), (47, 'H10 opto (R)')):
        probes[name] = dict(date=d(r[col]), raw=r[col], time=r[col + 1], sessions=r[col + 3])
    sheet[mid] = dict(sex=r[2], yh=r[3], sst=r[4], pv=r[5], dob=d(r[8]), dob_raw=r[8], probes=probes)
arch = {}
for r in list(wb['KCNT1 Archive'].iter_rows(values_only=True))[1:]:
    if r[2] is None: continue
    mid = str(int(r[2])) if isinstance(r[2], float) else str(r[2]).strip()
    arch[mid] = dict(sex=r[3], yh=r[4], dob=d(r[8]), h3=r[16], h10=r[17], opto=r[18])

# ---- per recording ------------------------------------------------------------
ROOT = '\\\\netfiles03.uvm.edu\\bigdata_jbarry\\Jeremy3\\KCNT1\\'
def mouse_from(parts):
    for seg in parts:
        if re.match(r'^\d{4}-\d{2}-\d{2}_', seg): continue
        s = re.sub(r'(?i)kcnt1|knct1|kcnt|cheetah|hf\d|h3|h10|s\d+[a-z]*\d*$', '_', seg)
        nums = re.findall(r'(?<!\d)(\d{2,4})(?!\d)', s)
        nums = [n.lstrip('0') for n in nums if not re.match(r'^(0?[1-9]|1[0-2])[0-3]\d2[0-6]$', n)]
        if len(nums) >= 1:
            return nums[0]
    return None
def sess_from(seg):
    m = re.search(r'(?i)_s(\d+)([a-z]?)(?:_|[A-Z][a-z]{2}|$)', seg) or re.search(r'(?i)s(\d+)([a-z]?)', seg)
    return ('s%d%s' % (int(m.group(1)), m.group(2).lower())) if m else None

def probe_from_cfg(c):
    if not c: return None
    u = c.upper()
    if 'H3' in u: return 'H3'
    if 'H10' in u: return 'H10'
    return None

out = []
for r in recs:
    rel = r['path'][len(ROOT):] if r['path'].startswith(ROOT) else r['path']
    parts = rel.split('\\')
    season = parts[0]
    mid_path = mouse_from(parts[1:-1]) if len(parts) > 2 else None
    sseg = parts[-2] if len(parts) >= 3 else ''
    j = reg.get(tail(r['path']))
    jm = str(j['mouse']) if j and j.get('mouse') not in (None, '') else None
    mid = jm or mid_path
    real = r['n_ncs'] > 0 and r['ncs_bytes'] > r['n_ncs'] * 16384 * 1.01
    cfg = r.get('cfg_at_start')
    cfg_clean = cfg.replace('Last<-', '') if cfg else None
    pc = probe_from_cfg(cfg_clean)
    out.append(dict(path=r['path'], season=season, mouse_folder=parts[1] if len(parts) > 2 else '',
                    session_folder=sseg, rec_folder=parts[-1], mouse_from_path=mid_path, mouse_jarvis=jm, mouse=mid,
                    session_path=sess_from(sseg), session_jarvis=('s%d' % j['session']) if j and isinstance(j.get('session'), int) else None,
                    jarvis_gid=j['gid'] if j else None, jarvis_retired=j.get('retired') if j else None,
                    jarvis_probe=j.get('probe') if j else None, jarvis_duration_s=j.get('dur') if j else None,
                    folder_time=r['folder_time'], n_ncs=r['n_ncs'], ncs_gb=round(r['ncs_bytes'] / 1e9, 3), has_data=real,
                    n_part_files=r['n_part'], cfg_at_start=cfg, cfg_loads=r.get('cfg_loads'), probe_cfg=pc))
json.dump(out, open('joined.json', 'w'), indent=1, default=str)
json.dump(dict(sheet=sheet, arch=arch, vos=vosd), open('meta.json', 'w'), indent=1, default=str)
c = collections.Counter((o['probe_cfg'], o['has_data']) for o in out); print(c)
for o in out:
    if o['probe_cfg'] is None and o['has_data']:
        print(o['mouse'], o['session_path'], o['folder_time'], (o['cfg_at_start'] or '')[:45], o['path'][len(ROOT):][:90])
