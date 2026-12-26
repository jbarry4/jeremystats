# -*- coding: utf-8 -*-
"""Allen Visual Coding and Visual Behavior probes not yet on disk: download
each probe's LFP NWB from Allen's public S3 bucket to E:, build its pack, and
delete the NWB.

    python -I stream_allen.py [--workers 3] [--min-hpf 30] [--only allen_vbn]

Probes are taken in order of how many hippocampal sites they have.
"""
import argparse
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import packs  # noqa: E402
import paths as P  # noqa: E402

VC = 'https://allen-brain-observatory.s3.us-west-2.amazonaws.com/visual-coding-neuropixels/ecephys-cache/session_%s/probe_%s_lfp.nwb'
VB = ('https://visual-behavior-neuropixels-data.s3.us-west-2.amazonaws.com/visual-behavior-neuropixels/'
      'behavior_ecephys_sessions/%s/probe_%s_lfp.nwb')
PROBES_CSV = os.path.join(P.CAT, 'allen_vbn_probes.csv')


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def jobs(min_hpf, only):
    s = pd.read_parquet(os.path.join(P.CAT, 'sites.parquet'),
                        columns=['dataset', 'session', 'insertion', 'channel', 'in_hpf', 'ap', 'dv', 'lr'])
    out = []
    names = {}
    if os.path.exists(PROBES_CSV):
        pr = pd.read_csv(PROBES_CSV)
        names = dict(zip(pr['ecephys_probe_id'].astype(str), pr['name']))
    for ds in ('allen_vc', 'allen_vbn'):
        if only and ds != only:
            continue
        x = s[s.dataset == ds]
        n = x.groupby(['session', 'insertion'])['in_hpf'].sum().sort_values(ascending=False)
        for (ses, ins), k in n.items():
            if k < min_hpf:
                continue
            rid = '%s_%s' % (ses, ins)
            if packs.have(ds, rid):
                continue
            if ds == 'allen_vc':
                url = VC % (ses, ins)
            else:
                nm = names.get(str(ins))
                if not nm:
                    continue
                url = VB % (ses, nm)
            g = x[(x.session == ses) & (x.insertion == ins)]
            lut = {int(c): (a, d, l) for c, a, d, l in zip(g.channel, g.ap, g.dv, g.lr)}
            out.append({'ds': ds, 'ses': str(ses), 'ins': str(ins), 'rid': rid, 'url': url, 'lut': lut, 'n_hpf': int(k)})
    return out


def run(j):
    tmpd = os.path.join(P.EROOT, '_tmp')
    os.makedirs(tmpd, exist_ok=True)
    f = os.path.join(tmpd, j['rid'] + '.nwb')
    try:
        for attempt in range(4):
            try:
                with urllib.request.urlopen(j['url'], timeout=120) as r, open(f + '.part', 'wb') as o:
                    while True:
                        b = r.read(32 << 20)
                        if not b:
                            break
                        o.write(b)
                os.replace(f + '.part', f)
                break
            except Exception as e:  # noqa: BLE001
                if attempt == 3:
                    return 'FAIL download %s' % e
                time.sleep(30)
        meta = {'subject': '%s_%s' % (j['ds'], j['ses']), 'session': j['ses'], 'probe': j['ins'],
                'insertion': j['ins'], 'lab': j['ds'], 'precision': 'Accurate', 'error_um': 125.0,
                'probe_model': 'NP1'}
        return packs.allen_nwb_pack(j['ds'], j['rid'], f, meta, ccf_by_local=j['lut'])
    except Exception as e:  # noqa: BLE001
        return 'FAIL %s: %s' % (type(e).__name__, e)
    finally:
        for p in (f, f + '.part'):
            if os.path.exists(p):
                os.remove(p)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, default=3)
    ap.add_argument('--min-hpf', type=int, default=30)
    ap.add_argument('--only', default='')
    ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args()
    js = jobs(a.min_hpf, a.only)
    if a.limit:
        js = js[:a.limit]
    log('probes to stream', len(js), pd.Series([j['ds'] for j in js]).value_counts().to_dict() if js else {})
    with ThreadPoolExecutor(a.workers) as ex:
        futs = {ex.submit(run, j): j for j in js}
        for k, fu in enumerate(as_completed(futs)):
            j = futs[fu]
            log('%d/%d' % (k + 1, len(js)), j['ds'], j['rid'], 'hpf sites %d' % j['n_hpf'], fu.result())


if __name__ == '__main__':
    main()
