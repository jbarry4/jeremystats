# -*- coding: utf-8 -*-
"""Measure what it costs to read an Allen-style probe LFP NWB's electrode table and one minute of LFP.

    python -I probe_cost.py <dandiset> <path substring>
"""
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton.nwb import NWB, asset_url, dandi_assets  # noqa: E402


def main():
    did, sub = sys.argv[1], sys.argv[2]
    a = sorted([x for x in dandi_assets(did) if sub in x['path']], key=lambda x: x['size'])[0]
    print(a['path'], round(a['size'] / 1e9, 2), 'GB')
    t = time.time()
    nwb = NWB(asset_url(a['asset_id']))
    print('open: MB %.1f %.1f s' % (nwb.n_bytes / 1e6, time.time() - t))
    e = nwb.electrodes()
    print('electrode columns:', list(e.keys()))
    t = time.time()
    cols = {}
    for c in ('x', 'y', 'z', 'probe_vertical_position', 'probe_horizontal_position', 'rel_x', 'rel_y', 'valid_data',
              'local_index', 'probe_channel_number', 'id'):
        v = nwb.el_numeric(c)
        if v is not None:
            cols[c] = v
    print('numeric: MB %.1f %.1f s; n=%d' % (nwb.n_bytes / 1e6, time.time() - t, len(next(iter(cols.values())))))
    t = time.time()
    loc = nwb.el_text('location')
    print('location strings: MB %.1f %.1f s; first %s' % (nwb.n_bytes / 1e6, time.time() - t, list(loc[:5])))
    t = time.time()
    try:
        grp = nwb.el_groups()
        print('groups: MB %.1f %.1f s; %s' % (nwb.n_bytes / 1e6, time.time() - t, sorted(set(grp))[:8]))
    except Exception as ex:  # noqa: BLE001
        print('groups failed', ex)
    # find LFP arrays without walking everything
    paths = []
    if 'acquisition' in nwb.h:
        for k in nwb.h['acquisition'].keys():
            if 'lfp' in k.lower():
                g = nwb.h['acquisition'][k]
                for k2 in g.keys():
                    if isinstance(g[k2], type(g)) and 'data' in g[k2]:
                        paths.append('acquisition/%s/%s' % (k, k2))
                if 'data' in g:
                    paths.append('acquisition/' + k)
    if 'processing/ecephys/LFP' in nwb.h:
        for k in nwb.h['processing/ecephys/LFP'].keys():
            paths.append('processing/ecephys/LFP/' + k)
    print('lfp arrays:', paths)
    for p in paths[:1]:
        g = nwb.h[p]
        d = g['data']
        print(p, d.shape, d.dtype, 'chunks', d.chunks, 'comp', d.compression, 'attrs', dict(d.attrs))
        if 'timestamps' in g:
            ts = g['timestamps'][:20000]
            print('  timestamps first', ts[:3], 'median step', np.median(np.diff(ts)))
        if 'starting_time' in g:
            print('  rate', g['starting_time'].attrs.get('rate'))
        t = time.time()
        b0 = nwb.n_bytes
        n = d.shape[0]
        X = d[n // 2:n // 2 + 75000, :]
        print('  60 s read: MB %.1f in %.1f s; shape %s' % ((nwb.n_bytes - b0) / 1e6, time.time() - t, X.shape))
    nwb.close()


if __name__ == '__main__':
    main()
