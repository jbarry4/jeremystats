# -*- coding: utf-8 -*-
"""Read the electrodes table (and a little probe/LFP metadata) from an NWB
file, local or remote, with plain h5py -- no pynwb.

    python -I nwb_electrodes.py <dandiset> <asset path substring> [...]
"""
import json
import sys

import h5py
import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit('\\', 1)[0])
from httpfile import HttpFile  # noqa: E402


def _col(ds):
    v = ds[()]
    if v.dtype.kind == 'O':
        v = np.array([x.decode('utf-8', 'replace') if isinstance(x, bytes) else str(x) for x in v])
    elif v.dtype.kind == 'S':
        v = v.astype(str)
    return v


def electrodes(h):
    g = h['general/extracellular_ephys/electrodes']
    cols = {}
    n = None
    for k in g.keys():
        ds = g[k]
        if not isinstance(ds, h5py.Dataset) or k.endswith('_index'):
            continue
        if ds.dtype.kind == 'O' and ds.dtype.metadata and 'ref' in str(ds.dtype.metadata):
            # object references (group column): resolve to the group name
            try:
                cols[k] = np.array([h[r].name.split('/')[-1] for r in ds[()]])
            except Exception:  # noqa: BLE001
                continue
            continue
        if ds.ndim != 1:
            continue
        try:
            cols[k] = _col(ds)
        except Exception:  # noqa: BLE001
            continue
        n = len(cols[k]) if n is None else n
    cols = {k: v for k, v in cols.items() if len(v) == n}
    return pd.DataFrame(cols)


def lfp_series(h):
    """(path, shape, rate, conversion) of every ElectricalSeries named like LFP."""
    out = []

    def visit(name, o):
        if isinstance(o, h5py.Group) and o.attrs.get('neurodata_type', b'') in (b'ElectricalSeries', 'ElectricalSeries'):
            d = o.get('data')
            rate = None
            if 'starting_time' in o:
                rate = o['starting_time'].attrs.get('rate')
            out.append({'path': name, 'shape': list(d.shape) if d is not None else None,
                        'rate': float(rate) if rate is not None else None,
                        'conversion': float(d.attrs.get('conversion', 1.0)) if d is not None else None})
    h.visititems(visit)
    return out


def open_remote(url):
    f = HttpFile(url, block=1 << 20)
    return h5py.File(f, 'r'), f


if __name__ == '__main__':
    import requests
    did = sys.argv[1]
    subs = sys.argv[2:]
    s = requests.Session()
    url = 'https://api.dandiarchive.org/api/dandisets/%s/versions/draft/assets/?page_size=1000' % did
    assets = []
    while url:
        r = s.get(url, timeout=60).json()
        assets += r['results']
        url = r.get('next')
    for sub in subs:
        a = [x for x in assets if sub in x['path']][0]
        h, f = open_remote('https://api.dandiarchive.org/api/assets/%s/download/' % a['asset_id'])
        e = electrodes(h)
        print(a['path'], e.shape, e.columns.tolist())
        print(e.head(3).T.to_string())
        if 'location' in e:
            print(e['location'].value_counts().head(20).to_string())
        print('requests', f.n_requests, 'MB', f.n_bytes / 1e6)
