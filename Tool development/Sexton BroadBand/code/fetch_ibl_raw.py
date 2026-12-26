# -*- coding: utf-8 -*-
"""IBL raw LFP (2,500 Hz) for every hippocampal probe, kept small on E:.

    python -I fetch_ibl_raw.py [--workers 4] [--limit N] [--pid PID]

Per probe (446 with ten or more hippocampal sites):
  1. ONE (public openalyx login) downloads the compressed LF band
     (`_spikeglx_ephysData_g0_t0.imec*.lf.cbin`, .ch, .meta) into a scratch
     cache on E:.
  2. Only the rows from 0.5 mm above the hippocampus to 0.5 mm below it are
     kept. The two sites of each Neuropixels row are averaged (LFP is smooth
     over 32 um sideways; IBL's own lfpack does the same), the whole session
     is decimated 2,500 -> 1,250 Hz (ripples are 140-250 Hz), and stored as
     int16 with a per-file scale.
  3. The .cbin is deleted.
Writes E:\\Sexton Data\\raw\\ibl_raw_lf\\<pid>.npy (rows x samples, row 0 =
most dorsal) and <pid>.json (rows' depth along the shank, channels averaged,
volts per count, duration). Resumable: finished probes are skipped.
"""
import argparse
import json
import os
import shutil
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed

import numpy as np
import pandas as pd
from scipy import signal

CAT = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data\catalogue'
OUT = r'E:\Sexton Data\raw\ibl_raw_lf'
CACHE = r'E:\Sexton Data\_one_cache'
MARGIN_UM = 500.0
CHUNK_S = 30.0


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def one_api():
    from one.api import ONE
    # IBL's documented public read-only login; no account of ours is involved
    return ONE(base_url='https://openalyx.internationalbrainlab.org', username='intbrainlab',
               password='international', silent=True, cache_dir=CACHE)


def plan():
    ins = pd.read_csv(os.path.join(CAT, 'insertions.csv'))
    ins = ins[(ins.dataset == 'ibl') & (ins.n_hpf >= 10) & ins.lfp_available]
    sites = pd.read_parquet(os.path.join(CAT, 'sites.parquet'),
                            columns=['dataset', 'insertion', 'channel', 'axial_um', 'in_hpf'])
    sites = sites[(sites.dataset == 'ibl') & sites.insertion.isin(ins.insertion)]
    out = []
    for pid, g in sites.groupby('insertion'):
        h = g[g.in_hpf]
        if len(h) < 10:
            continue
        lo, hi = h.axial_um.min() - MARGIN_UM, h.axial_um.max() + MARGIN_UM
        # IBL's own channel geometry (channels.localCoordinates), not spikeglx's defaults,
        # which are wrong for the 2.0 probes whose .meta has no geometry map
        out.append({'pid': pid, 'axial_lo': float(lo), 'axial_hi': float(hi),
                    'chan': g.channel.to_numpy(int), 'axial': g.axial_um.to_numpy(float)})
    return out


def fetch_probe(one, job):
    pid = job['pid']
    dst = os.path.join(OUT, pid + '.npy')
    if os.path.exists(dst) and os.path.exists(os.path.join(OUT, pid + '.json')):
        return 'skip'
    import spikeglx
    eid, pname = one.pid2eid(pid)
    coll = 'raw_ephys_data/%s' % pname
    dsets = [d for d in one.list_datasets(eid, collection=coll) if '.lf.' in d]
    if not any(d.endswith('.cbin') for d in dsets):
        return 'no raw lf'
    paths = [one.load_dataset(eid, os.path.basename(d), collection=coll, download_only=True) for d in dsets]
    cbin = [str(p) for p in paths if str(p).endswith('.cbin')][0]
    t0 = time.time()
    sr = spikeglx.Reader(cbin)
    nch = sr.nc - 1  # the last channel is the sync line
    y = np.full(nch, np.nan)
    ok = job['chan'] < nch
    y[job['chan'][ok]] = job['axial'][ok]
    keep = np.flatnonzero(np.isfinite(y) & (y >= job['axial_lo']) & (y <= job['axial_hi']))
    rows = np.unique(y[keep])[::-1]  # most dorsal (largest y from the tip) first
    fs = float(sr.fs)
    q = int(round(fs / 1250.0))
    ns = sr.ns
    nout = int(np.ceil(ns / q))
    tmp = dst + '.part'
    mm = np.lib.format.open_memmap(tmp, mode='w+', dtype=np.int16, shape=(len(rows), nout))
    s2v = float(np.median(sr.channel_conversion_sample2v['lf'][:nch]))
    scale = s2v / 4.0  # a quarter of the recording's own step: +-38 mV of range, ~1 uV resolution
    step = int(CHUNK_S * fs)
    pad = int(fs)  # one second either side against the filter's edges
    w = 0
    for a in range(0, ns, step):
        b = min(ns, a + step)
        a0, b0 = max(0, a - pad), min(ns, b + pad)
        X = sr[a0:b0, :nch][:, keep].astype(np.float32)  # samples x kept channels (volts)
        R = np.stack([X[:, y[keep] == r].mean(axis=1) for r in rows], axis=1)
        D = signal.resample_poly(R, 1, q, axis=0)
        i0 = (a - a0) // q
        D = D[i0:i0 + int(np.ceil((b - a) / q))]
        n = min(len(D), nout - w)
        mm[:, w:w + n] = np.clip(np.rint(D[:n] / scale), -32767, 32767).astype(np.int16).T
        w += n
    del mm
    os.replace(tmp, dst)
    meta = {'pid': pid, 'eid': str(eid), 'probe': pname, 'fs': fs / q, 'fs_raw': fs, 'n_samples': w,
            'duration_s': w / (fs / q), 'volts_per_count': scale, 'sample2volt_raw': s2v,
            'rows_axial_um': [float(r) for r in rows],
            'row_channels': [[int(c) for c in keep[y[keep] == r]] for r in rows],
            'axial_lo_um': job['axial_lo'], 'axial_hi_um': job['axial_hi'], 'seconds_to_make': time.time() - t0,
            'note': 'row = mean of the sites at one depth; decimated by resample_poly; volts = counts * volts_per_count'}
    json.dump(meta, open(os.path.join(OUT, pid + '.json'), 'w'))
    sr.close()
    for p in paths:  # the cbin and its companions go; the npy stays
        try:
            os.remove(str(p))
        except OSError:
            pass
    return 'ok %d rows %.0f s' % (len(rows), meta['duration_s'])


def main():
    global OUT, CACHE, CAT
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--pid', default='')
    # for running on the VACC: other folders, a shard of the list, from the end, minus what is done
    ap.add_argument('--out', default='')
    ap.add_argument('--cache', default='')
    ap.add_argument('--cat', default='')
    ap.add_argument('--shard', default='')  # "i/n"
    ap.add_argument('--reverse', action='store_true')
    ap.add_argument('--skip-file', default='')
    a = ap.parse_args()
    OUT = a.out or OUT
    CACHE = a.cache or CACHE
    CAT = a.cat or CAT
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(CACHE, exist_ok=True)
    jobs = plan()
    if a.reverse:
        jobs = jobs[::-1]
    if a.skip_file and os.path.exists(a.skip_file):
        skip = set(open(a.skip_file).read().split())
        jobs = [j for j in jobs if j['pid'] not in skip]
    if a.shard:
        i, n = (int(v) for v in a.shard.split('/'))
        jobs = jobs[i::n]
    if a.pid:
        jobs = [j for j in jobs if j['pid'] == a.pid]
    if a.limit:
        jobs = jobs[:a.limit]
    log('probes', len(jobs))
    ones = {}

    def run(j):
        import threading
        k = threading.get_ident()
        if k not in ones:
            ones[k] = one_api()
        for attempt in range(3):
            try:
                return j['pid'], fetch_probe(ones[k], j)
            except Exception as e:  # noqa: BLE001
                err = '%s: %s' % (type(e).__name__, e)
                if attempt == 2:
                    return j['pid'], 'FAIL ' + err + ' ' + traceback.format_exc(limit=2).replace('\n', ' | ')
                time.sleep(20)
    done = 0
    with ThreadPoolExecutor(a.workers) as ex:
        for f in as_completed([ex.submit(run, j) for j in jobs]):
            pid, msg = f.result()
            done += 1
            free = shutil.disk_usage(OUT).free / 1e9
            log('%d/%d' % (done, len(jobs)), pid, msg, 'free %.0f GB' % free)
            if free < 60:
                log('disk nearly full, stopping')
                os._exit(2)
    log('done')


if __name__ == '__main__':
    main()
