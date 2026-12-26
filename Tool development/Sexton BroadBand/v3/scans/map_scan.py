"""DANDI 000363 (Svoboda MAP): per session and probe (one ElectricalSeries each), CCF structure of every
channel from the electrodes x/y/z, hippocampal channel count, probe type and sample rate.

Reads only numeric columns plus one string per probe: the files are ~380 GB each, and their string
columns sit in heaps spread across the file, so reading them all costs ~1 MB of HTTP per string.
Writes map_files.csv and map_probes.csv next to this script; resumable (skips sessions already done).
"""
import os, sys, json, time
import numpy as np
import pandas as pd
import requests
import h5py

sys.path.insert(0, r'c:\Users\Z390\Desktop\jeremystats\Tool development\Sexton BroadBand\code')
from nwb_electrodes import open_remote  # noqa: E402
from atlas import Atlas  # noqa: E402

API = 'https://api.dandiarchive.org/api'
S = requests.Session()
S.headers['User-Agent'] = 'dandi-scan/0.1'
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'map_probes.csv')
LIMIT = int(sys.argv[1]) if len(sys.argv) > 1 else 10 ** 9

fp = os.path.join(HERE, 'map_files.csv')
if os.path.exists(fp):
    files = pd.read_csv(fp)
else:
    ds = S.get(f'{API}/dandisets/000363/', timeout=60).json()
    ver = (ds.get('most_recent_published_version') or ds.get('draft_version'))['version']
    url = f'{API}/dandisets/000363/versions/{ver}/assets/?page_size=1000'
    al = []
    while url:
        r = S.get(url, timeout=60).json()
        al += r['results']
        url = r.get('next')
    files = pd.DataFrame([{'path': a['path'], 'gb': a['size'] / 1e9, 'asset_id': a['asset_id']}
                          for a in al if a['path'].endswith('.nwb')])
    files['subject'] = files.path.str.split('/').str[0]
    files['session'] = files.path.str.extract(r'(ses-[^_]+)')[0]
    files.to_csv(fp, index=False)

A = Atlas()
hpc_ids = {A.by_acr[a] for a in ('CA1', 'CA2', 'CA3', 'DG')}
prev = pd.read_csv(OUT) if os.path.exists(OUT) else pd.DataFrame(columns=['path'])
done_paths = set(prev['path'])
rows = prev.to_dict('records')


def s(v):
    return v.decode() if isinstance(v, bytes) else str(v)


n = 0
t0 = time.time()
for a in files.itertuples():
    if a.path in done_paths:
        continue
    if n >= LIMIT:
        break
    try:
        h, f = open_remote(f'{API}/assets/{a.asset_id}/download/')
        g = h['general/extracellular_ephys/electrodes']
        x, y, z = (g[c][()].astype(float) for c in ('x', 'y', 'z'))
        devs = {k: s(o.attrs.get('description', '')) for k, o in h['general/devices'].items()}
        probes = []
        for k in [k for k in h['acquisition'].keys() if k.startswith('ElectricalSeries')]:  # skip the video arrays
            o = h['acquisition'][k]
            if isinstance(o, h5py.Group) and 'data' in o and 'electrodes' in o and o['data'].ndim == 2:
                probes.append((k, o['electrodes'][()].astype(int), o))
        if not probes:  # no voltage arrays in this file: split channels by electrode group
            refs = g['group'][()]
            names = np.array([h[r].name.split('/')[-1] for r in refs]) if len(refs) < 5000 else None
            for nm in pd.unique(names):
                probes.append(('group:' + nm, np.where(names == nm)[0], None))
        for k, idx, o in probes:
            loc = s(g['location'][idx[0]])
            try:
                tgt = json.loads(loc).get('brain_regions', loc)
            except Exception:  # noqa: BLE001
                tgt = loc[:60]
            # MAP axes: x = left-right, y = dorsal-ventral, z = anterior-posterior (CCF um)
            sid = A.ids_at(z[idx], y[idx], x[idx])
            hpc = np.array([any(i in A.s.get(int(q), {'path': []})['path'] for i in hpc_ids) for q in sid])
            acr = pd.Series([A.acronym(q) for q in sid]).value_counts().head(6)
            rate = o['starting_time'].attrs.get('rate') if o is not None and 'starting_time' in o else None
            filt = s(o.attrs.get('filtering', '')) if o is not None and 'filtering' in o.attrs else ''
            rows.append({'path': a.path, 'subject': a.subject, 'session': a.session, 'series': k,
                         'target': tgt, 'n_ch': len(idx), 'n_hpc': int(hpc.sum()),
                         'n_nan': int(np.isnan(z[idx]).sum()), 'top': '; '.join(f'{q}:{v}' for q, v in acr.items()),
                         'rate': rate, 'n_samples': o['data'].shape[0] if o is not None else 0,
                         'dtype': str(o['data'].dtype) if o is not None else '',
                         'desc': s(o.attrs.get('description', ''))[:120] if o is not None else '', 'filtering': filt[:80],
                         'devices': ' / '.join(f'{k2}: {v2}' for k2, v2 in devs.items())[:300],
                         'file_gb': round(a.gb, 1)})
        h.close()
        n += 1
        mine = [r for r in rows if r['path'] == a.path]
        print(n, a.subject, a.session, 'probes', len(mine), 'hpc', [r['target'] for r in mine if r['n_hpc'] >= 10],
              'MB', round(f.n_bytes / 1e6, 1), 'min', round((time.time() - t0) / 60, 1), flush=True)
    except Exception as ex:  # noqa: BLE001
        print('ERR', a.path, ex, flush=True)
    if n % 3 == 0:
        pd.DataFrame(rows).to_csv(OUT, index=False)
pd.DataFrame(rows).to_csv(OUT, index=False)
p = pd.DataFrame(rows)
hp = p[p.n_hpc >= 10]
print('TOTAL sessions', p.path.nunique(), 'probes', len(p), 'hippocampal (>=10 ch)', len(hp),
      'mice', hp.subject.nunique(), 'sessions', hp.session.nunique(), flush=True)
