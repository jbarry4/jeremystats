# -*- coding: utf-8 -*-
"""Build queue_bulk.json: hippocampal LFP, best shanks first, inside the budget.

    python -I queue_bulk.py <out.json>

Only shanks that cross both CA1 and the dentate gyrus are queued (the layer
sequence Aim 3 has to read). Within each source they are ranked by how many
hippocampal layers they cross (CA1, CA2, CA3, DG-mo, DG-sg, DG-po, SUB/ProS)
and then by how much hippocampus they span. The order of the tiers sets what
the budget cuts first:

  1  Allen OpenScope Vision2Hippocampus (000690): probes aimed at hippocampus
  2  Steinmetz 2019: full 384-channel LFP at 2.5 kHz, one tar member per probe
     (byte ranges, so other probes in the same session tar are not fetched)
  3  Allen Visual Coding: every-4th-channel LFP at 1.25 kHz, per probe
  4  Allen Visual Behavior: same, larger files; fills what is left

Each item names its dataset and insertion so heatmap.py can tell which shanks
have their LFP on disk.
"""
import json
import os
import re
import sys

import numpy as np
import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from tar_members import members  # noqa: E402

ROOT = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data'
RAW = os.path.join(ROOT, 'raw')
UA = {'User-Agent': 'sexton-broadband/0.1 (research data catalogue)'}
S = requests.Session()
CTX = ['CA1', 'CA2', 'CA3', 'DG-mo', 'DG-sg', 'DG-po', 'SUB/ProS']
CAPS = {'steinmetz': 24, 'allen_vc': 130}  # shanks per source before the next tier


def s3_list(base, prefix):
    out, token = [], None
    while True:
        url = base + '/?list-type=2&prefix=' + prefix + ('&continuation-token=' + requests.utils.quote(token) if token else '')
        x = S.get(url, headers=UA, timeout=60).text
        for k, s in re.findall(r'<Key>([^<]+)</Key>.*?<Size>(\d+)</Size>', x, flags=re.S):
            out.append((k, int(s)))
        m = re.search(r'<NextContinuationToken>([^<]+)</NextContinuationToken>', x)
        if not m:
            return out
        token = m.group(1)


def ranked(sites, ds):
    d = sites[(sites['dataset'] == ds) & sites['in_hpf']]
    rows = []
    for ins, g in d.groupby('insertion'):
        cl = set(g['hpf_class'])
        dg = any(c.startswith('DG') for c in cl)
        if 'CA1' not in cl or not dg:
            continue
        rows.append({'insertion': ins, 'session': g['session'].iloc[0], 'n_layers': len(cl & set(CTX)),
                     'n_hpf': len(g), 'classes': ' '.join(sorted(cl))})
    r = pd.DataFrame(rows)
    if len(r):
        r = r.sort_values(['n_layers', 'n_hpf'], ascending=False)
    print(ds, 'shanks crossing CA1 and DG:', len(r))
    return r


def main():
    sites = pd.read_parquet(os.path.join(ROOT, 'catalogue', 'sites.parquet'),
                            columns=['dataset', 'insertion', 'session', 'hpf_class', 'in_hpf'])
    q = []

    # 1 OpenScope
    e = pd.read_parquet(os.path.join(RAW, 'dandi_000690', 'electrodes_tables.parquet'))
    e = e[e['asset_path'].str.contains('_probe-')]
    e['session'] = e['asset_path'].str.extract(r'ses-(\d+)')[0]
    e['insertion'] = e['session'] + '_' + e['group_name'].astype(str)
    files = e.drop_duplicates('asset_path')[['insertion', 'asset_path', 'asset_id', 'asset_size']]
    r = ranked(sites, 'openscope').merge(files, on='insertion')
    for _, x in r.iterrows():
        q.append({'url': 'https://api.dandiarchive.org/api/assets/%s/download/' % x['asset_id'],
                  'dest': 'raw/dandi_000690/' + x['asset_path'], 'size': int(x['asset_size']),
                  'group': 'lfp_openscope', 'dataset': 'openscope', 'insertion': x['insertion'],
                  'why': 'LFP, %d layers: %s' % (x['n_layers'], x['classes'])})

    # 2 Steinmetz: tar members of the hippocampal probes
    fig = S.get('https://api.figshare.com/v2/articles/9727895', headers=UA, timeout=60).json()
    tars = {f['name'].replace('_lfp.tar', ''): f for f in fig['files']}
    r = ranked(sites, 'steinmetz').head(CAPS['steinmetz'])
    for ses, grp in r.groupby('session', sort=False):
        f = tars.get(ses)
        if not f:
            print('steinmetz: no LFP tar for', ses)
            continue
        ext = os.path.join(RAW, 'steinmetz2019', 'extracted', ses)
        raw = pd.read_csv(os.path.join(ext, 'probes.rawFilename.tsv'), sep='\t')['rawFilename'].tolist()
        try:
            mem, _, _ = members(f['download_url'])
        except Exception as ex:  # noqa: BLE001
            print('steinmetz tar listing failed', ses, ex)
            continue
        byname = {os.path.basename(m['name']): m for m in mem}
        for _, x in grp.iterrows():
            pi = int(x['insertion'].rsplit('probe', 1)[1])
            want = raw[pi].replace('.imec.ap_CAR.bin', '.imec.lf.bin').replace('.imec.ap.bin', '.imec.lf.bin')
            m = byname.get(want)
            if not m:
                print('steinmetz: no member', want, 'in', sorted(byname))
                continue
            q.append({'url': f['download_url'], 'offset': int(m['offset']), 'size': int(m['size']),
                      'dest': 'raw/steinmetz2019/lfp/%s/%s' % (ses, want), 'group': 'lfp_steinmetz',
                      'dataset': 'steinmetz', 'insertion': x['insertion'],
                      'why': 'LFP 385 ch 2.5 kHz, %d layers: %s' % (x['n_layers'], x['classes'])})
            # the lf timestamps or meta, when the tar carries them
            for k, mm in byname.items():
                if k.startswith(want.replace('.lf.bin', '')) and k != want and mm['size'] < 50e6:
                    q.append({'url': f['download_url'], 'offset': int(mm['offset']), 'size': int(mm['size']),
                              'dest': 'raw/steinmetz2019/lfp/%s/%s' % (ses, k), 'group': 'lfp_steinmetz',
                              'dataset': 'steinmetz', 'why': 'companion file'})

    # 3 Allen Visual Coding
    VC = 'https://allen-brain-observatory.s3.us-west-2.amazonaws.com'
    r = ranked(sites, 'allen_vc').head(CAPS['allen_vc'])
    sizes = {}
    for ses in r['session'].unique():
        for k, s in s3_list(VC, 'visual-coding-neuropixels/ecephys-cache/session_%s/' % ses):
            sizes[k] = s
    for _, x in r.iterrows():
        k = 'visual-coding-neuropixels/ecephys-cache/session_%s/probe_%s_lfp.nwb' % (x['session'], x['insertion'])
        if k not in sizes:
            continue
        q.append({'url': VC + '/' + k, 'dest': 'raw/allen_visual_coding/' + k.split('ecephys-cache/')[1],
                  'size': sizes[k], 'group': 'lfp_allen_vc', 'dataset': 'allen_vc', 'insertion': x['insertion'],
                  'why': 'LFP every 4th ch 1.25 kHz, %d layers: %s' % (x['n_layers'], x['classes'])})

    # 4 Allen Visual Behavior
    VB = 'https://visual-behavior-neuropixels-data.s3.us-west-2.amazonaws.com'
    pr = pd.read_csv(os.path.join(RAW, 'allen_visual_behavior', 'metadata', 'probes.csv'))
    pname = dict(zip(pr['ecephys_probe_id'].astype(str), pr['name']))
    r = ranked(sites, 'allen_vbn')
    vb_sizes = {}
    for ses in r['session'].unique()[:80]:
        for k, s in s3_list(VB, 'visual-behavior-neuropixels/behavior_ecephys_sessions/%s/' % ses):
            vb_sizes[k] = s
    for _, x in r.iterrows():
        k = 'visual-behavior-neuropixels/behavior_ecephys_sessions/%s/probe_%s_lfp.nwb' % (
            x['session'], pname.get(x['insertion'], ''))
        if k not in vb_sizes:
            continue
        q.append({'url': VB + '/' + k, 'dest': 'raw/allen_visual_behavior/' + k.split('visual-behavior-neuropixels/')[1],
                  'size': vb_sizes[k], 'group': 'lfp_allen_vbn', 'dataset': 'allen_vbn',
                  'insertion': x['insertion'],
                  'why': 'LFP every 4th ch, %d layers: %s' % (x['n_layers'], x['classes'])})

    json.dump(q, open(sys.argv[1], 'w'), indent=1)
    df = pd.DataFrame(q)
    print(df.groupby('group')['size'].agg(['count', 'sum']).assign(GB=lambda t: (t['sum'] / 1e9).round(1)))
    print('total', round(df['size'].sum() / 1e9, 1), 'GB queued (the fetch budget cuts the tail)')


if __name__ == '__main__':
    main()
