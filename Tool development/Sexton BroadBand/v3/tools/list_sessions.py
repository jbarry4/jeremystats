# -*- coding: utf-8 -*-
"""List a DANDI set's NWB files with a few short /general fields (reads metadata only).

    python -I list_sessions.py <dandiset> [--sub SUBSTRING] [--fields general/pharmacology,general/virus,session_description]
"""
import argparse
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import h5py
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
    ap.add_argument('--sub', default='')
    ap.add_argument('--fields', default='general/session_id,general/pharmacology,general/virus,session_description')
    ap.add_argument('--workers', type=int, default=8)
    a = ap.parse_args()
    S = requests.Session()
    S.headers['User-Agent'] = 'sexton-broadband/0.3 (research)'
    url = f'{API}/dandisets/{a.dandiset}/versions/draft/assets/?page_size=1000'
    al = []
    while url:
        r = S.get(url, timeout=60).json()
        al += r['results']
        url = r.get('next')
    al = sorted([x for x in al if a.sub in x['path'] and x['path'].endswith('.nwb')], key=lambda x: x['path'])
    fields = a.fields.split(',')

    def one(x):
        try:
            f = HttpFile(f'{API}/assets/{x["asset_id"]}/download/')
            h = h5py.File(f, 'r')
            vals = []
            for p in fields:
                try:
                    vals.append(s(h[p][()])[:70])
                except Exception:  # noqa: BLE001
                    vals.append('-')
            h.close()
            return x['path'], round(x['size'] / 1e9, 2), vals
        except Exception as e:  # noqa: BLE001
            return x['path'], round(x['size'] / 1e9, 2), ['ERR %s' % e]
    with ThreadPoolExecutor(a.workers) as ex:
        for path, gb, vals in ex.map(one, al):
            print(path.split('/')[-1][:60], gb, ' | '.join(vals), flush=True)


if __name__ == '__main__':
    main()
