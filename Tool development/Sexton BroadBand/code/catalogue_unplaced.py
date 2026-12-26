# -*- coding: utf-8 -*-
"""Catalogue the hippocampal sets that carry no atlas coordinates.

    python -I catalogue_unplaced.py

They enter Aim 3 as physiology-placed data only, so here they get what
anatomy they do state: region labels per electrode, probe geometry columns,
animals, files and size. DANDI sets are read from their NWB electrodes
tables (every local file for the two downloaded sets, one streamed file for
the large ones). Writes <Sexton Data>/catalogue/unplaced.csv and
unplaced_electrodes.parquet.
"""
import glob
import os
import sys
from collections import Counter

import h5py
import pandas as pd
import requests

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from nwb_electrodes import electrodes, open_remote  # noqa: E402

ROOT = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data'
RAW = os.path.join(ROOT, 'raw')
OUT = os.path.join(ROOT, 'catalogue')

DANDI = [
    ('000003', 'Senzai & Buzsaki 2017, mouse DG granule and mossy cells', 'Buzsaki64 / 64sp silicon (8 or 6 shanks)'),
    ('000552', 'Huszar et al. 2022, mouse CA1 preconfigured dynamics', 'multi-shank silicon, 250 um between shanks'),
    ('000568', 'Valero et al. 2022, mouse hippocampus pulsed optogenetics', 'uLED 4-shank probes'),
    ('001470', 'odor sequences in mouse dorsal CA1', 'Neuropixels (version not stated)'),
    ('001701', 'Aery Jones et al. 2026, MEC and CA1', 'Neuropixels (version not stated)'),
    ('001695', 'NP 2.0 + SiNAPS, DG / CA1-3 / RSC', 'Neuropixels 2.0 and 1024-ch SiNAPS'),
]
OTHER = [
    {'dataset': 'GIN Dvorak et al. 2021', 'species': 'mouse', 'what': 'dentate spikes, 32-ch linear across CA1 and DG',
     'probe': 'NeuroNexus A1x32-6mm-50-703 (50 um)', 'anatomy_stated': 'hilus channel in the readme (channel 24)',
     'status': 'downloaded (raw/gin_dvorak2021)'},
    {'dataset': 'Lopes-dos-Santos et al. 2025 embedding', 'species': 'mouse', 'what': 'CA1-to-DG layer embedding code and resource',
     'probe': '32/64-ch NeuroNexus and Cambridge NeuroTech', 'anatomy_stated': 'layers called from LFP landmarks',
     'status': 'downloaded (raw/lopes_dos_santos2025)'},
    {'dataset': 'MRC BNDU dentate spike waveforms', 'species': 'mouse', 'what': 'DS-triggered snippets, 8 mice, 3 labs',
     'probe': 'linear, model not named', 'anatomy_stated': 'hilus channel per mouse',
     'status': 'not fetched: needs an account'},
    {'dataset': 'Buzsaki Lab databank (Globus), mouse sessions', 'species': 'mouse',
     'what': 'the lab\'s mouse hippocampal sessions beyond the three DANDI sets',
     'probe': 'per-session Neuroscope .xml', 'anatomy_stated': 'region per channel; the public animal pages list no '
     'implant coordinates or histology for these mice (checked 2026-12-11)',
     'status': 'not fetched: files only through Globus, entries API needs a login; the three mouse DANDI sets are '
               'placed in the map instead (About precision)'},
]
# Rat data are out of scope (user, 2026-12-11): CRCNS hc-3 and the rat Buzsaki sets are not listed.
BUZ = {'000003', '000552', '000568'}


def buzsaki_row(did, what, probe):
    """Summarize a Buzsaki set from buzsaki.py's full survey and the extracts on disk."""
    p = os.path.join(RAW, 'buzsaki', 'plan.parquet')
    if not os.path.exists(p):
        return None
    pl = pd.read_parquet(p)
    d = pl[(pl['dandiset'] == did) & pl['lfp_path'].notna()]
    if not len(d):
        return None
    got = glob.glob(os.path.join(RAW, 'buzsaki', 'dandi_' + did, '*', '*.nwb'))  # whole files (.part excluded)
    got_b = {os.path.basename(g)[:-4] for g in got}
    d = d.assign(base=d['path'].str.split('/').str[-1].str[:-4])
    have = d[d['base'].isin(got_b)]
    locs = Counter()
    for s in d['locations'].dropna():
        for part in s.split(', '):
            if ' ' in part:
                k, v = part.rsplit(' ', 1)
                locs[k] += int(v)
    hrs = d['lfp_samples'].sum() / d['lfp_rate'].median() / 3600
    hrs_have = have['lfp_samples'].sum() / d['lfp_rate'].median() / 3600 if len(have) else 0
    ds = int(d['dentate_spikes'].sum())
    return {'dataset': 'DANDI %s (Buzsaki Lab)' % did, 'species': 'mouse', 'what': what, 'probe': probe,
            'anatomy_stated': 'electrode labels: ' + ', '.join('%s %d' % kv for kv in locs.most_common(5)) +
            (('; %s dentate spikes detected, hilus channel per event' % format(ds, ',')) if ds else '') +
            ('; hilus reference electrode flagged' if d['hilus_reference'].fillna(0).sum() else ''),
            'status': 'NWB files (LFP, no 20 kHz raw) on disk for %d of %d sessions (%d of %d mice, %.0f of %.0f hours of 1,250 Hz LFP), '
                      'raw/buzsaki/dandi_%s; every file surveyed (raw/buzsaki/sessions.csv)' % (
                          len(have), len(d), have['subject_id'].nunique(), d['subject_id'].nunique(),
                          hrs_have, hrs, did)}


def summarize(e):
    loc = Counter()
    for c in ('location', 'brain_area', 'region'):
        if c in e:
            loc.update(e[c].astype(str).str.strip().tolist())
            break
    top = ', '.join('%s %d' % (k, v) for k, v in loc.most_common(8))
    geo = [c for c in e.columns if any(s in c.lower() for s in ('rel_', 'position', 'shank', 'x', 'y', 'z'))]
    return top, ' '.join(sorted(set(geo)))[:200]


def main():
    s = requests.Session()
    rows, allel = [], []
    for did, what, probe in DANDI:
        if did in BUZ and os.path.exists(os.path.join(RAW, 'buzsaki', 'placements.parquet')):
            continue  # placed in the map now (buzsaki_place.py), so not "unplaced"
        if did in BUZ:
            r = buzsaki_row(did, what, probe)
            if r:
                rows.append(r)
                print(r)
                continue
        url ='https://api.dandiarchive.org/api/dandisets/%s/versions/draft/assets/?page_size=1000' % did
        assets = []
        while url:
            r = s.get(url, timeout=60).json()
            assets += r['results']
            url = r.get('next')
        nwb = [a for a in assets if a['path'].endswith('.nwb')]
        subj = {a['path'].split('/')[0] for a in nwb}
        size = sum(a['size'] for a in assets)
        local = os.path.join(RAW, 'dandi_' + did)
        els = []
        if os.path.isdir(local):
            for fp in glob.glob(os.path.join(local, '**', '*.nwb'), recursive=True):
                try:
                    with h5py.File(fp, 'r') as h:
                        e = electrodes(h)
                    e['file'] = os.path.relpath(fp, local)
                    els.append(e)
                except Exception as ex:  # noqa: BLE001
                    print(did, fp, 'failed', ex)
            how = 'all %d local files' % len(els)
        else:
            a = sorted([a for a in nwb if 'derivatives' not in a['path']] or nwb, key=lambda a: a['size'])[0]
            try:
                h, _ = open_remote('https://api.dandiarchive.org/api/assets/%s/download/' % a['asset_id'])
                e = electrodes(h)
                e['file'] = a['path']
                els.append(e)
            except Exception as ex:  # noqa: BLE001
                print(did, 'stream failed', ex)
            how = 'one streamed file (%s)' % a['path'].split('/')[-1]
        if els:
            E = pd.concat(els, ignore_index=True)
            top, geo = summarize(E)
            E['dandiset'] = did
            for c in E.columns:
                if E[c].dtype == object:
                    E[c] = E[c].astype(str)
            allel.append(E)
            nel = len(E)
        else:
            top, geo, nel = '', '', 0
        rows.append({'dataset': 'DANDI %s' % did, 'species': 'mouse', 'what': what, 'probe': probe,
                     'anatomy_stated': ('electrode labels: ' + top) if top else 'none read',
                     'status': ('downloaded' if os.path.isdir(local) else 'catalogued, not fetched') +
                     '; %d subjects, %d files, %.1f GB; read %s; %d electrodes; geometry columns: %s' % (
                         len(subj), len(nwb), size / 1e9, how, nel, geo or 'none')})
        print(rows[-1])
    rows += OTHER
    os.makedirs(OUT, exist_ok=True)
    pd.DataFrame(rows).to_csv(os.path.join(OUT, 'unplaced.csv'), index=False)
    if allel:
        pd.concat(allel, ignore_index=True).to_parquet(os.path.join(OUT, 'unplaced_electrodes.parquet'))


if __name__ == '__main__':
    main()
