"""Merge GUI_logs/sessions shards per gid: each key from the shard that wrote it last."""
import collections, glob, json, os, sys
logs = sys.argv[1]
by = collections.defaultdict(dict)
stamp = collections.defaultdict(dict)
for f in glob.glob(os.path.join(logs, 'sessions', '*.json')):
    try:
        d = json.load(open(f, encoding='utf-8'))
    except Exception:
        continue
    g = d['gid']
    at = d.get('_at') or {}
    upd = str((d.get('_shard') or {}).get('at') or '')
    for k, v in d.items():
        if k.startswith('_'):
            continue
        t = str(at.get(k) or upd)
        if k == 'paths':
            cur = by[g].setdefault('paths', [])
            for p in v or []:
                if p not in cur:
                    cur.append(p)
            continue
        if v in (None, '', [], {}) and k != 'retired':
            if k not in by[g]:
                by[g][k] = v
                stamp[g][k] = ''
            continue
        if k not in stamp[g] or t >= stamp[g][k]:
            by[g][k] = v
            stamp[g][k] = t
json.dump(by, open(sys.argv[2], 'w'), default=str)
print(len(by), sum(1 for m in by.values() if m.get('retired')))
