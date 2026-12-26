# -*- coding: utf-8 -*-
"""Buzsaki Lab hippocampal mouse data from DANDI, LFP and metadata only.

    python -I buzsaki.py plan                      # survey every file (remote)
    python -I buzsaki.py extract --budget-gb 160   # pull the LFP extracts

The lab's own databank is behind Globus and a login; its public NWB copies
are on DANDI. The three mouse hippocampal sets are used here:

  000003  Senzai & Buzsaki 2017: dentate gyrus and hilus, 6-8 shank probes,
          LFP at 1,250 Hz, dentate spikes already detected (with the hilus
          channel per event) and a hilus_reference flag per electrode
  000552  Huszar et al. 2022: CA1, multi-shank, LFP and ripples
  000568  Valero et al. 2022: hippocampus, uLED probes, LFP

Most of each file's bytes are the 20 kHz raw signal or, for 000003, LFP.
Rather than download whole files (1.1 to 1.9 TB per set), extract copies
/processing (LFP, dentate spikes, ripples, behavior), /general (electrodes,
subject, devices), /units and /intervals into one small HDF5 per session,
reading only those byte ranges over HTTP. HDF5 copies the compressed LFP
chunks as they are, so nothing is decoded or re-encoded. Electrodes also go
to a CSV beside each extract.

Order: every mouse's first session across all three sets, then every
mouse's second session, and so on, 000003 first within each round, until
the budget is spent.

Used on 2026-12-11: `plan` only. The extract copy ran at ~8 MB/s per file
over range requests, and the files worth taking are already 85-100% LFP, so
queue_buzsaki.py downloads those whole files with fetch.py instead. `extract`
stays for files that are mostly 20 kHz raw signal.
"""
import argparse
import json
import multiprocessing as mp
import os
import sys
import time

import h5py
import numpy as np
import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from httpfile import HttpFile  # noqa: E402
from nwb_electrodes import electrodes  # noqa: E402

ROOT = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data'
OUT = os.path.join(ROOT, 'raw', 'buzsaki')
SETS = {'000003': 'Senzai & Buzsaki 2017 (mouse DG, granule and mossy cells)',
        '000552': 'Huszar et al. 2022 (mouse CA1)',
        '000568': 'Valero et al. 2022 (mouse hippocampus, uLED probes)'}
KEEP = ['processing', 'general', 'units', 'intervals']


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def dl_url(asset_id):
    return 'https://api.dandiarchive.org/api/assets/%s/download/' % asset_id


def assets(did):
    s = requests.Session()
    url = 'https://api.dandiarchive.org/api/dandisets/%s/versions/draft/assets/?page_size=1000' % did
    out = []
    while url:
        r = s.get(url, timeout=60).json()
        out += r['results']
        url = r.get('next')
    return [a for a in out if a['path'].endswith('.nwb')]


def storage(o):
    if isinstance(o, h5py.Dataset):
        try:
            return o.id.get_storage_size()
        except Exception:  # noqa: BLE001
            return o.size * o.dtype.itemsize
    tot = 0
    for k in o.keys():
        try:
            tot += storage(o[k])
        except Exception:  # noqa: BLE001
            pass
    return tot


def survey(a):
    did, path, aid, size = a
    try:
        f = HttpFile(dl_url(aid), block=1 << 20)
        h = h5py.File(f, 'r')
        rec = {'dandiset': did, 'path': path, 'asset_id': aid, 'size': size}
        lfp = None

        def find(name, o):
            nonlocal lfp
            if lfp is None and isinstance(o, h5py.Dataset) and name.lower().endswith('/data') and \
                    'lfp' in name.lower() and o.ndim == 2:
                lfp = (name, o)
        h['processing'].visititems(find) if 'processing' in h else None
        if lfp:
            name, o = lfp
            par = o.parent
            rate = par['starting_time'].attrs.get('rate') if 'starting_time' in par else None
            rec.update({'lfp_path': 'processing/' + name, 'lfp_samples': o.shape[0], 'lfp_channels': o.shape[1],
                        'lfp_rate': float(rate) if rate is not None else np.nan,
                        'lfp_storage': int(o.id.get_storage_size())})
        keep = sum(storage(h[k]) for k in KEEP if k in h)
        rec['extract_bytes'] = int(keep)
        try:
            e = electrodes(h)
            rec['n_electrodes'] = len(e)
            rec['locations'] = ', '.join('%s %d' % kv for kv in e['location'].value_counts().items()) \
                if 'location' in e else ''
            rec['shanks'] = int(e['group_name'].nunique()) if 'group_name' in e else np.nan
            rec['hilus_reference'] = int(pd.to_numeric(e['hilus_reference'], errors='coerce').fillna(0).astype(bool).sum()) \
                if 'hilus_reference' in e else np.nan
        except Exception:  # noqa: BLE001
            pass
        ds = h.get('processing/ecephys/dentate_spikes/id')
        rec['dentate_spikes'] = int(ds.shape[0]) if ds is not None else 0
        sg = h.get('general/subject')
        if sg is not None:
            for k in ('subject_id', 'genotype', 'sex', 'age', 'species', 'strain'):
                if k in sg:
                    v = sg[k][()]
                    rec[k] = v.decode() if isinstance(v, bytes) else str(v)
        rec['requests'] = f.n_requests
        return rec
    except Exception as e:  # noqa: BLE001
        return {'dandiset': did, 'path': path, 'asset_id': aid, 'size': size, 'error': repr(e)}


def plan():
    todo = []
    for did in SETS:
        for a in assets(did):
            if a['path'].endswith('raw_ecephys.nwb') or '-raw_' in a['path']:
                continue  # raw-only files: 20 kHz, nothing to extract
            todo.append((did, a['path'], a['asset_id'], a['size']))
    log('surveying', len(todo), 'files')
    with mp.Pool(8) as p:
        rows = []
        for i, r in enumerate(p.imap_unordered(survey, todo)):
            rows.append(r)
            if i % 20 == 0:
                log(i, r.get('path'), round(r.get('extract_bytes', 0) / 1e9, 2), 'GB', r.get('error', ''))
    df = pd.DataFrame(rows)
    os.makedirs(OUT, exist_ok=True)
    df.to_parquet(os.path.join(OUT, 'plan.parquet'), index=False)
    df.drop(columns=['asset_id']).to_csv(os.path.join(OUT, 'sessions.csv'), index=False)
    ok = df[df.get('lfp_path').notna()] if 'lfp_path' in df else df.iloc[:0]
    log('files with LFP', len(ok), 'extract GB', round(ok['extract_bytes'].sum() / 1e9, 1))
    print(ok.groupby('dandiset').agg(files=('path', 'size'), mice=('subject_id', 'nunique'),
                                     GB=('extract_bytes', lambda x: round(x.sum() / 1e9, 1)),
                                     hours=('lfp_samples', lambda x: round(x.sum() / 1250 / 3600, 1))))


def dest_for(r):
    base = os.path.basename(r['path'])[:-4]
    return os.path.join(OUT, 'dandi_' + r['dandiset'], r['path'].split('/')[0], base + '_lfp.h5')


def extract_one(r):
    dest = dest_for(r)
    if os.path.exists(dest):
        return dest, 'have', 0
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    part = dest + '.part'
    if os.path.exists(part):
        os.remove(part)
    t0 = time.time()
    for attempt in range(4):
        try:
            f = HttpFile(dl_url(r['asset_id']), block=8 << 20, max_blocks=32)
            src = h5py.File(f, 'r')
            with h5py.File(part, 'w') as dst:
                for k, v in src.attrs.items():
                    try:
                        dst.attrs[k] = v
                    except Exception:  # noqa: BLE001
                        pass
                for k in KEEP:
                    if k in src:
                        src.copy(src[k], dst, name=k)
                dst.attrs['sexton_source'] = 'DANDI %s %s (asset %s); groups %s copied unchanged' % (
                    r['dandiset'], r['path'], r['asset_id'], ', '.join(KEEP))
            try:
                electrodes(src).to_csv(dest[:-3] + '_electrodes.csv', index=False)
            except Exception:  # noqa: BLE001
                pass
            src.close()
            os.replace(part, dest)
            return dest, 'ok', time.time() - t0
        except Exception as e:  # noqa: BLE001
            log('retry', r['path'], repr(e))
            time.sleep(10 * (attempt + 1))
            if os.path.exists(part):
                os.remove(part)
    return dest, 'FAIL', time.time() - t0


def on_disk():
    tot = 0
    for d, _, fs in os.walk(os.path.join(ROOT, 'raw')):
        for f in fs:
            try:
                tot += os.path.getsize(os.path.join(d, f))
            except OSError:
                pass
    return tot


def extract(budget_gb, procs):
    df = pd.read_parquet(os.path.join(OUT, 'plan.parquet'))
    df = df[df['lfp_path'].notna()].copy()
    order = {k: i for i, k in enumerate(SETS)}
    df['set_rank'] = df['dandiset'].map(order)
    df = df.sort_values(['dandiset', 'subject_id', 'path'])
    df['round'] = df.groupby(['dandiset', 'subject_id']).cumcount()
    df = df.sort_values(['round', 'set_rank', 'subject_id'])
    have = sum(os.path.getsize(dest_for(r)) for _, r in df.iterrows() if os.path.exists(dest_for(r)))
    spent, pick = have, []
    for _, r in df.iterrows():
        if os.path.exists(dest_for(r)):
            continue
        if spent + r['extract_bytes'] > budget_gb * 1e9:
            continue
        spent += r['extract_bytes']
        pick.append(r.to_dict())
    log('have %.1f GB of extracts; picking %d more files, %.1f GB, ending at %.1f GB of %.0f' % (
        have / 1e9, len(pick), (spent - have) / 1e9, spent / 1e9, budget_gb))
    pd.DataFrame(pick)[['dandiset', 'path', 'subject_id', 'extract_bytes']].to_csv(
        os.path.join(OUT, 'picked.csv'), index=False)
    logp = os.path.join(ROOT, '_manifest', 'downloads.jsonl')
    with mp.Pool(procs) as p:
        for dest, res, sec in p.imap_unordered(extract_one, pick):
            sz = os.path.getsize(dest) if os.path.exists(dest) else 0
            log(res, os.path.relpath(dest, ROOT), '%.2f GB' % (sz / 1e9), '%.0f s' % sec)
            with open(logp, 'ab') as f:
                f.write((json.dumps({'t': time.strftime('%Y-%m-%d %H:%M:%S'), 'dest': os.path.relpath(dest, ROOT),
                                     'bytes': sz, 'sec': round(sec, 1), 'group': 'buzsaki', 'res': res}) + '\n').encode())
    log('finished')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['plan', 'extract'])
    ap.add_argument('--budget-gb', type=float, default=160)
    ap.add_argument('--procs', type=int, default=6)
    a = ap.parse_args()
    if a.cmd == 'plan':
        plan()
    else:
        extract(a.budget_gb, a.procs)
