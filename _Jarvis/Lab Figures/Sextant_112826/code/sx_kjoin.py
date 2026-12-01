"""Join Jarvis's KCNT1 (non-urethane) recordings to the sheet's probe columns."""
import collections, datetime as dt, json, re, sys
by = json.load(open(sys.argv[1]))
sheet = json.load(open(sys.argv[2]))
BS = chr(92)


def canon(p):
    p = p.replace('/', BS)
    i = p.lower().find('bigdata_jbarry' + BS)
    if i >= 0:
        return p[i + 15:]
    if re.match(r'^[Yy]:', p):
        return p[3:]
    return None


def pdate(s):
    s = s.strip()
    for f in ('%m/%d/%Y', '%m/%d/%y'):
        try:
            return dt.datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


rows = [m for m in by.values() if m.get('project') == 'KCNT1' and not m.get('retired')]
groups = collections.defaultdict(list)
for m in rows:
    ps = [canon(p) for p in m.get('paths') or []]
    ps = [p for p in ps if p]
    if not ps:
        continue
    groups[ps[0].lower()].append((m, ps[0]))
recs = []
for k, ms in groups.items():
    m, net = max(ms, key=lambda x: (x[0].get('n_channels') is not None, x[0].get('duration_s') or 0, len(x[0])))
    mo, se = m.get('mouse'), m.get('session')
    parts = net.split(BS)
    if mo is None and len(parts) >= 2:
        mm = re.search(r'(?:kcnt1|knct1|kcbt1)[_ ]?(?:m|hom|het|wt|not_sure_)?_?0*(\d{3,4})', parts[-2], re.I) or              re.search(r'(?:kcnt1|knct1)[_ ]?(?:m|hom|het|not_sure_)?_?0*(\d{3,4})', parts[-3] if len(parts) > 2 else '', re.I)
        if mm:
            mo = int(mm.group(1))
    if se is None and len(parts) >= 2:
        ss = re.search(r'(?<![a-z])s0*(\d{1,2})(?!\d)', parts[-2].lower().replace('kcnt1', '').replace('knct1', ''))
        if ss:
            se = int(ss.group(1))
    recs.append(dict(gid=m['gid'], gids=[x[0]['gid'] for x in ms], mouse=str(mo), session=se,
                     start=m.get('start'), n_ch=m.get('n_channels'), dur=m.get('duration_s'), net=net,
                     probe_j=m.get('probe'), hem=m.get('hemisphere'), label=m.get('label')))

seen = {}
for r in recs:
    ts = r['net'].split(BS)[-1]
    k = (r['mouse'], ts)
    if k in seen:
        o = seen[k]
        keep = o if (o['n_ch'] or 0, o['dur'] or 0) >= (r['n_ch'] or 0, r['dur'] or 0) else r
        drop = r if keep is o else o
        keep.setdefault('dupes', []).append(drop['gid'])
        seen[k] = keep
    else:
        seen[k] = r
recs = list(seen.values())
out = []
for r in sorted(recs, key=lambda r: (r['mouse'], str(r['start']))):
    s = sheet.get(r['mouse'])
    d = None
    if r['start']:
        d = dt.date.fromisoformat(str(r['start'])[:10])
    probe, why, side = None, '', None
    if r['probe_j']:
        probe, why = r['probe_j'].upper(), 'Jarvis'
    if s:
        hits = []
        for p in s['probes']:
            pd = pdate(p['date'])
            kind = 'H3' if p['col'].startswith('H3') else 'H10'
            sd = p['col'][-2]
            near = pd is not None and d is not None and abs((d - pd).days) <= 1
            if r['session'] in p['nums'] and (pd is None or near):
                hits.append((3, kind, sd, p['col']))
            elif r['session'] in p['nums']:
                hits.append((2, kind, sd, p['col']))     # session listed, date off
            elif near and not p['nums']:
                hits.append((1.5 if pd == d else 1, kind, sd, p['col']))
        if hits:
            top = max(h[0] for h in hits)
            kinds = {h[1] for h in hits if h[0] == top}
            if len(kinds) == 1:
                probe = kinds.pop()
                why = 'sheet ' + ', '.join(h[3] for h in hits if h[0] == top) + {3: ' (session+date)', 2: ' (session; date differs)', 1.5: ' (date only)', 1: ' (date only, +-1 day)'}[top]
                sides = {h[2] for h in hits if h[0] == top}
                side = sides.pop() if len(sides) == 1 else None
            else:
                why = 'sheet ambiguous ' + str(hits)
    r.update(probe=probe, why=why, sheet_side=side, geno=(s or {}).get('geno'))
    out.append(r)
json.dump(out, open(sys.argv[3], 'w'), indent=1)
for r in out:
    print("%-5s s%-3s %s %4s ch %5.0fs %-4s %-3s %-4s %s | %s" % (r['mouse'], r['session'], str(r['start'])[:10], r['n_ch'], r['dur'] or 0,
          r['probe'], r['sheet_side'], r['geno'], r['why'][:60], r['net'][-70:]))
