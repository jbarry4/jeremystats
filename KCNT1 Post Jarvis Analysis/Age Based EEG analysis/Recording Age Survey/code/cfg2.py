"""Second pass: the config in force when each recording started (last user .cfg loaded at or before the folder's start time)."""
import json, os, re, datetime as dt
from collections import Counter
recs = json.load(open('recs.json'))
PAT = re.compile(r'^-\*\s*\w+\s*\*-\s+(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}) - ConfigFileProcessor::ProcessScript\(\) - Started Processing Filename: (.+?\.cfg)\s*$', re.M)
TS = re.compile(r'(\d{4}-\d{2}-\d{2})_(\d{2})-(\d{2})-(\d{2})')
SKIP = {'CheetahSystemConfiguration.cfg', 'VideoTracker.cfg'}
for r in recs:
    m = TS.search(r['folder'])
    r['folder_time'] = dt.datetime.strptime('%s %s:%s:%s' % m.groups(), '%Y-%m-%d %H:%M:%S').isoformat() if m else None
    p = os.path.join(r['path'], 'CheetahLogFile.txt')
    r['cfg_at_start'] = None; r['cfg_loads'] = []
    if not os.path.exists(p):
        continue
    txt = open(p, 'r', errors='replace').read()
    loads = [(dt.datetime.strptime(t, '%Y/%m/%d %H:%M:%S'), os.path.basename(c.replace('\\', '/'))) for t, c in PAT.findall(txt)]
    loads = [(t, c) for t, c in loads if c not in SKIP]
    r['cfg_loads'] = [(t.isoformat(), c) for t, c in loads]
    if r['folder_time']:
        ft = dt.datetime.fromisoformat(r['folder_time'])
        before = [c for t, c in loads if t <= ft + dt.timedelta(seconds=5)]
        # a CheetahLastConfiguration load inherits whatever explicit cfg came before it
        explicit = [c for c in before if c != 'CheetahLastConfiguration.cfg']
        if before:
            r['cfg_at_start'] = before[-1] if before[-1] != 'CheetahLastConfiguration.cfg' else (
                'Last<-' + explicit[-1] if explicit else 'CheetahLastConfiguration.cfg')
json.dump(recs, open('recs2.json', 'w'), indent=1)
print(Counter(r['cfg_at_start'] for r in recs).most_common())
