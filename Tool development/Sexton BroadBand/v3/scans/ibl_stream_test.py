"""Test: stream a few seconds of IBL raw AP band (.cbin, mtscomp) by HTTP range requests, no full download.

1. ONE (public login) gives the dataset records for one probe's raw_ephys_data collection.
2. The small .ch file (JSON chunk index) is fetched whole.
3. Only the byte ranges of the wanted 1 s chunks are requested from the .cbin and decompressed.
"""
import glob, json, os, sys, time, zlib
import numpy as np
import requests

sys.path.insert(0, r'c:\Users\Z390\Desktop\jeremystats\Tool development\Sexton BroadBand\code')
from httpfile import HttpFile  # noqa: E402

meta = json.load(open(sorted(glob.glob(r'E:\Sexton Data\raw\ibl_raw_lf\*.json'))[0]))
eid, pname = meta['eid'], meta['probe']
print('probe', meta['pid'], eid, pname)
from one.api import ONE  # noqa: E402
one = ONE(base_url='https://openalyx.internationalbrainlab.org', username='intbrainlab', password='international',
          silent=True, cache_dir=os.path.join(os.environ['TEMP'], 'one_cache_test'))
coll = 'raw_ephys_data/%s' % pname
recs = one.list_datasets(eid, collection=coll, details=True)
ap = recs[recs.rel_path.str.contains(r'\.ap\.')]
print(ap.rel_path.tolist())
dsets = one.alyx.rest('datasets', 'list', session=eid, collection=coll)
urls = {}
for d in dsets:
    if '.ap.' not in d['name']:
        continue
    for fr in d.get('file_records', []):
        if fr.get('data_url') and fr.get('exists', True):
            urls[d['name']] = fr['data_url']
            break
for k, v in urls.items():
    print(k, '->', v)


def first(v):
    return v if isinstance(v, str) else v[0]


ch_url = first([v for k, v in urls.items() if k.endswith('.ch')][0])
cb_url = first([v for k, v in urls.items() if k.endswith('.cbin')][0])
s = requests.Session()
s.headers['User-Agent'] = 'sexton-broadband/0.1 (research)'
r = s.get(ch_url, timeout=60)
print('.ch HTTP', r.status_code, len(r.content), 'bytes')
cmeta = r.json()
print('channels', cmeta['n_channels'], 'rate', cmeta['sample_rate'], 'chunks', len(cmeta['chunk_bounds']) - 1,
      'chunk samples', cmeta['chunk_bounds'][1] - cmeta['chunk_bounds'][0], 'dtype', cmeta['dtype'],
      'comp', cmeta.get('algorithm'), cmeta.get('comp_level'), 'do_diff', cmeta.get('do_time_diff'), cmeta.get('do_spatial_diff'))
import mtscomp  # noqa: E402
t0 = time.time()
f = HttpFile(cb_url, block=4 << 20)
rd = mtscomp.Reader()
rd.open(f, cmeta)
mid = rd.n_chunks // 2
x = rd[cmeta['chunk_bounds'][mid]:cmeta['chunk_bounds'][mid + 3], :]
print('read 3 chunks', x.shape, x.dtype, 'in %.1f s' % (time.time() - t0), 'HTTP MB %.1f of %.0f MB file' % (f.n_bytes / 1e6, f.size / 1e6))
print('first channel std', float(np.std(x[:, 10].astype(float))))
