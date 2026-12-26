"""Fetch IBL's stored expert alignments (all of them, not only the resolved one) for the IBL probes v5 uses.

Public read-only login documented by IBL (the same one v3 sources/ibl.py uses). Writes one JSON under E:."""
import json, os, sys, time
from one.api import ONE
R = r'C:\Users\Z390\Desktop\jeremystats\Tool development\Sexton BroadBand\v5\results'
OUT = r'E:\Sexton Data\raw\ibl\alignments_v5.json'
pids = sorted({p['unit'] for p in json.load(open(R + r'\frames\frames5.json'))['probes'] if p['source'] == 'ibl'})
one = ONE(base_url='https://openalyx.internationalbrainlab.org', username='intbrainlab', password='international',
          silent=True, cache_dir=r'E:\Sexton Data\_one_cache')
out = json.load(open(OUT)) if os.path.exists(OUT) else {}
t0 = time.time()
for i, pid in enumerate(pids):
    if pid in out:
        continue
    try:
        tr = one.alyx.rest('trajectories', 'list', probe_insertion=pid, provenance='Ephys aligned histology track')
        out[pid] = [dict(json=t.get('json'), x=t.get('x'), y=t.get('y'), z=t.get('z'), depth=t.get('depth'),
                         theta=t.get('theta'), phi=t.get('phi')) for t in tr]
    except Exception as e:
        out[pid] = {'error': repr(e)[:300]}
    if i % 25 == 0:
        print(i, len(pids), round(time.time() - t0), flush=True)
        json.dump(out, open(OUT + '.tmp', 'w')); os.replace(OUT + '.tmp', OUT)
json.dump(out, open(OUT + '.tmp', 'w')); os.replace(OUT + '.tmp', OUT)
print('done', len(out), 'errors', sum(1 for v in out.values() if isinstance(v, dict)))
