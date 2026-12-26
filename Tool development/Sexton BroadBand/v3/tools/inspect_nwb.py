# -*- coding: utf-8 -*-
"""Print the layout of one DANDI NWB file without downloading it.

    python -I inspect_nwb.py <dandiset> <path substring> [--depth 3] [--attrs]

Lists groups and datasets (shape, dtype, chunks, compression) to a given depth, the text fields under
/general that are short, and the first rows of the electrodes table's numeric columns. String columns of
large files are read only for the first 64 rows (their heaps are spread across the file).
"""
import argparse
import os
import sys

import h5py
import numpy as np
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton.httpfile import HttpFile  # noqa: E402

API = 'https://api.dandiarchive.org/api'


def s(v):
    return v.decode('utf-8', 'replace') if isinstance(v, bytes) else str(v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('dandiset')
    ap.add_argument('sub')
    ap.add_argument('--depth', type=int, default=3)
    ap.add_argument('--attrs', action='store_true')
    ap.add_argument('--skip', default='acquisition/.*video|stimulus|intervals/trials')
    a = ap.parse_args()
    S = requests.Session()
    S.headers['User-Agent'] = 'sexton-broadband/0.3 (research)'
    url = f'{API}/dandisets/{a.dandiset}/versions/draft/assets/?page_size=1000'
    al = []
    while url:
        r = S.get(url, timeout=60).json()
        al += r['results']
        url = r.get('next')
    hits = sorted([x for x in al if a.sub in x['path'] and x['path'].endswith('.nwb')], key=lambda x: x['size'])
    print(len(hits), 'matching files; using', hits[0]['path'], round(hits[0]['size'] / 1e9, 2), 'GB')
    f = HttpFile(f'{API}/assets/{hits[0]["asset_id"]}/download/')
    h = h5py.File(f, 'r')
    import re
    skip = re.compile(a.skip)

    def walk(g, path, d):
        for k in g.keys():
            p = f'{path}/{k}' if path else k
            if skip.search(p):
                continue
            o = g[k]
            if isinstance(o, h5py.Dataset):
                extra = ''
                if o.shape == () or (o.ndim == 1 and o.shape[0] <= 3 and o.dtype.kind in 'OSU'):
                    try:
                        extra = ' = ' + s(o[()])[:160]
                    except Exception:  # noqa: BLE001
                        pass
                print('  ' * d + f'{k}  {o.shape} {o.dtype} chunks={o.chunks} comp={o.compression}{extra}')
            else:
                nt = s(o.attrs.get('neurodata_type', ''))
                line = '  ' * d + f'{k}/  [{nt}]'
                if a.attrs:
                    line += ' ' + str({kk: s(vv)[:60] for kk, vv in o.attrs.items() if kk not in ('namespace', 'object_id')})
                print(line)
                if d < a.depth:
                    walk(o, p, d + 1)
    walk(h, '', 0)
    el = h.get('general/extracellular_ephys/electrodes')
    if el is not None:
        print('--- electrodes first rows')
        for k in el.keys():
            ds = el[k]
            if not isinstance(ds, h5py.Dataset) or ds.ndim != 1:
                continue
            try:
                if ds.dtype.kind in 'fiub':
                    v = ds[:12]
                elif hits[0]['size'] < 5e9 or ds.shape[0] <= 64:
                    v = [s(x) for x in ds[:12]]
                else:
                    v = '(strings skipped: large file)'
                print(f'  {k}: {v}')
            except Exception as e:  # noqa: BLE001
                print(f'  {k}: unreadable {e}')
    print('HTTP MB %.1f in %d requests' % (f.n_bytes / 1e6, f.n_requests))


if __name__ == '__main__':
    main()
