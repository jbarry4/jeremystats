"""Rank the DANDI sweep: hippocampal evidence from electrode locations / group attributes / names (not file paths)."""
import json, re, sys

HPC = re.compile(r'(?i)(\bCA[123]\b|\bCA[123][a-z]|\bDG\b|\bDG-|dentate|hippoc|\bHPC\b|\bHPF\b|\bHIP\b|subicul|\bProS\b|'
                 r'\bhil(us)?\b|stratum|\bSLM\b|granul|\bdCA1|vCA1|\bSUB\b)')
rows = [json.loads(l) for l in open(sys.argv[1], encoding='utf-8')]
print('dandisets swept', len(rows))
hits = []
for r in rows:
    ev_loc, ev_txt = set(), set()
    series, rates = [], set()
    for sc in r.get('scans', []):
        for k, v in sc.items():
            if k.startswith('loc_'):
                for name in v:
                    for m in HPC.finditer(name):
                        ev_loc.add(name[:40])
        for g, txt in (sc.get('groups') or {}).items():
            for m in HPC.finditer(txt):
                ev_loc.add('group:' + txt[:40])
        for s in sc.get('series') or []:
            series.append(s)
    for m in HPC.finditer((r.get('name') or '') + ' ' + (r.get('desc') or '')):
        ev_txt.add(m.group(0))
    if ev_loc or ev_txt:
        hits.append((len(ev_loc) > 0, r, sorted(ev_loc)[:8], sorted(ev_txt)[:6], series))
hits.sort(key=lambda x: (not x[0], -(x[1].get('subjects') or 0)))
for has_loc, r, el, et, series in hits:
    print('=' * 110)
    print(r['id'], '| subjects', r.get('subjects'), '| GB', r.get('gb'), '|', (r.get('name') or '')[:95])
    print('   electrode evidence:', el if el else 'none (text only: %s)' % et)
    ser = ['%s %s @%s' % (s[0].split('/')[-1][:28], s[1], s[2]) for s in series[:4]]
    print('   series:', ser if ser else 'none found')
    devs = set()
    for sc in r.get('scans', []):
        for d in (sc.get('devices') or {}).values():
            devs.add(d[:50])
        for k in sc:
            if k.startswith('coord_'):
                devs.add('%s=%s' % (k, sc[k][:2]))
    print('   devices/coords:', sorted(devs)[:6])
    print('   related:', r.get('related', [])[:2])
