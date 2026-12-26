"""Print device and electrode-group descriptions, and full per-shank location order, for one DANDI asset."""
import sys
import requests

sys.path.insert(0, r'c:\Users\Z390\Desktop\jeremystats\Tool development\Sexton BroadBand\code')
from nwb_electrodes import electrodes, open_remote  # noqa: E402

API = 'https://api.dandiarchive.org/api'
did, sub = sys.argv[1], sys.argv[2]
S = requests.Session()
S.headers['User-Agent'] = 'dandi-scan/0.1'
url = f'{API}/dandisets/{did}/versions/draft/assets/?page_size=1000'
al = []
while url:
    r = S.get(url, timeout=60).json()
    al += r['results']
    url = r.get('next')
a = sorted([x for x in al if sub in x['path'] and x['path'].endswith('.nwb')], key=lambda x: x['size'])[0]
print(a['path'], round(a['size'] / 1e9, 2), 'GB')
h, f = open_remote(f'{API}/assets/{a["asset_id"]}/download/')


def attrs(g):
    out = {}
    for k, v in g.attrs.items():
        out[k] = v.decode() if isinstance(v, bytes) else v
    return out


for k in h['general/devices'].keys():
    print('device', k, attrs(h['general/devices'][k]))
eg = h['general/extracellular_ephys']
for k in eg.keys():
    if k != 'electrodes':
        print('group', k, attrs(eg[k]))
e = electrodes(h)
print(e.columns.tolist())
for g, d in e.groupby('group_name'):
    print(g, len(d), ' > '.join(f"{loc}x{n}" for loc, n in
                                 [(k, sum(1 for _ in grp)) for k, grp in __import__('itertools').groupby(d['location'])]))
