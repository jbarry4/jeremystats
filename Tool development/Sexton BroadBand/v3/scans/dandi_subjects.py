"""One NWB per subject: electrode count, groups, labels, subject fields, LFP series shape. Writes CSV."""
import sys, csv
import requests

sys.path.insert(0, r'c:\Users\Z390\Desktop\jeremystats\Tool development\Sexton BroadBand\code')
from nwb_electrodes import electrodes, lfp_series, open_remote  # noqa: E402

API = 'https://api.dandiarchive.org/api'
S = requests.Session()
S.headers['User-Agent'] = 'dandi-scan/0.1'
did, out = sys.argv[1], sys.argv[2]
ds = S.get(f'{API}/dandisets/{did}/', timeout=60).json()
ver = (ds.get('most_recent_published_version') or ds.get('draft_version'))['version']
url = f'{API}/dandisets/{did}/versions/{ver}/assets/?page_size=1000'
al = []
while url:
    r = S.get(url, timeout=60).json()
    al += r['results']
    url = r.get('next')
al = [a for a in al if a['path'].endswith('.nwb')]
by = {}
for a in al:
    by.setdefault(a['path'].split('/')[0], []).append(a)


def txt(h, p):
    try:
        v = h[p][()]
        return v.decode() if isinstance(v, bytes) else str(v)
    except Exception:  # noqa: BLE001
        return ''


rows = []
for sub, files in sorted(by.items()):
    files.sort(key=lambda a: a['size'])
    a = files[len(files) // 2]
    row = {'subject': sub, 'n_files': len(files), 'gb': round(sum(f['size'] for f in files) / 1e9, 1), 'file': a['path']}
    try:
        h, f = open_remote(f'{API}/assets/{a["asset_id"]}/download/')
        e = electrodes(h)
        row['n_el'] = len(e)
        row['groups'] = e['group_name'].nunique() if 'group_name' in e else ''
        if 'location' in e:
            vc = e['location'].value_counts()
            row['locations'] = '; '.join(f'{k}:{v}' for k, v in vc.items())
        for p in ('general/subject/genotype', 'general/subject/description', 'general/subject/age', 'general/subject/sex',
                  'general/subject/strain', 'general/session_description', 'general/pharmacology', 'general/virus'):
            row[p.split('/')[-1]] = txt(h, p)[:200]
        row['series'] = '; '.join(f"{s['path']} {s['shape']} {s['rate']}" for s in lfp_series(h)[:4])
    except Exception as ex:  # noqa: BLE001
        row['err'] = str(ex)[:200]
    rows.append(row)
    print(sub, row.get('n_el'), row.get('groups'), row.get('genotype', ''), '|', row.get('description', '')[:80], flush=True)

keys = sorted({k for r in rows for k in r})
with open(out, 'w', newline='', encoding='utf-8') as fh:
    w = csv.DictWriter(fh, fieldnames=keys)
    w.writeheader()
    w.writerows(rows)
