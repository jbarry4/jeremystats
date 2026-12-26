"""List DANDI dandisets that mention hippocampus + probes, with key metadata."""
import json, sys, urllib.request, urllib.parse

API = 'https://api.dandiarchive.org/api'
UA = {'User-Agent': 'dandi-scan/0.1'}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.loads(r.read().decode())

seen = {}
for q in sys.argv[1:]:
    url = f'{API}/dandisets/?search={urllib.parse.quote(q)}&page_size=100&draft=true&empty=false&embargoed=false'
    while url:
        d = get(url)
        for ds in d['results']:
            seen[ds['identifier']] = ds
        url = d.get('next')

rows = []
for ident, ds in sorted(seen.items()):
    v = ds.get('most_recent_published_version') or ds.get('draft_version')
    ver = v['version']
    try:
        meta = get(f'{API}/dandisets/{ident}/versions/{ver}/')
    except Exception as e:
        print(ident, 'ERR', e); continue
    summ = meta.get('assetsSummary', {})
    species = [s.get('name') for s in summ.get('species', [])]
    approach = [s.get('name') for s in summ.get('approach', [])]
    tech = [s.get('name') for s in summ.get('measurementTechnique', [])]
    rows.append(dict(id=ident, ver=ver, name=meta.get('name'), subjects=summ.get('numberOfSubjects'),
                     files=summ.get('numberOfFiles'), gb=round((summ.get('numberOfBytes') or 0) / 1e9, 1),
                     species=species, approach=approach, tech=tech,
                     desc=(meta.get('description') or '').replace('\n', ' ')))
json.dump(rows, open(sys.stdout.fileno(), 'w', encoding='utf-8', closefd=False), indent=1)
