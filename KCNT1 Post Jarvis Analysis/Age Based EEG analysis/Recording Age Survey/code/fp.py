"""Channel-map fingerprint: the AD channel of CSC1..CSC8 from each recording's NCS headers."""
import json, os, re
from concurrent.futures import ThreadPoolExecutor
J = json.load(open('joined.json'))
def fp(o):
    if not o['has_data']:
        return None
    ads = []
    for i in range(1, 9):
        p = os.path.join(o['path'], 'CSC%d.ncs' % i)
        try:
            with open(p, 'rb') as f:
                h = f.read(16384).decode('latin-1', 'replace')
            m = re.search(r'-ADChannel\s+(\d+)', h)
            ads.append(int(m.group(1)) if m else None)
        except Exception:
            ads.append(None)
    return ads
with ThreadPoolExecutor(12) as ex:
    res = list(ex.map(fp, J))
for o, f in zip(J, res):
    o['ad_fp'] = f
json.dump(J, open('joined.json', 'w'), indent=1)
from collections import Counter, defaultdict
g = defaultdict(Counter)
for o in J:
    if o['ad_fp']:
        g[tuple(o['ad_fp'])][o['cfg_at_start']] += 1
for k, v in sorted(g.items(), key=lambda kv: -sum(kv[1].values())):
    print(k, dict(v))
