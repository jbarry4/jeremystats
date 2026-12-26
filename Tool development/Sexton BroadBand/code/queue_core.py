# -*- coding: utf-8 -*-
"""Build queue_core.json: every small and medium file worth having first.

Metadata and channel tables for every source, the IBL ephys-atlas feature
tables and compressed whole-session LFP for all IBL insertions, Steinmetz's
main dataset (channel CCF + spikes), Stringer's eight-probe set, two small
DANDI hippocampal sets, the Dvorak dentate-spike set and the
Lopes-dos-Santos embedding. Sizes come from HEAD requests or the APIs.

    python -I queue_core.py <out.json>
"""
import json
import sys

import requests

UA = {'User-Agent': 'sexton-broadband/0.1 (research data catalogue)'}
S = requests.Session()
IBL = 'https://ibl-brain-wide-map-public.s3.amazonaws.com/'
VC = 'https://allen-brain-observatory.s3.us-west-2.amazonaws.com/visual-coding-neuropixels/ecephys-cache/'
VBN = 'https://visual-behavior-neuropixels-data.s3.us-west-2.amazonaws.com/visual-behavior-neuropixels/project_metadata/'


def head(url):
    r = S.head(url, headers=UA, allow_redirects=True, timeout=60)
    r.raise_for_status()
    return int(r.headers.get('Content-Length') or 0)


q = []


def add(url, dest, group, why, size=None):
    q.append({'url': url, 'dest': dest, 'group': group, 'why': why,
              'size': size if size is not None else head(url)})


# IBL ------------------------------------------------------------------
A = 'aggregates/atlas/features/ea_active/2026_W50/agg_full/'
for f in ['df_all_cols_merged.pqt', 'raw_ephys_features.pqt',
          'raw_ephys_features_denoised.pqt', 'snippets_df.pqt']:
    add(IBL + A + f, 'raw/ibl/ephys_atlas_2026_W50/' + f, 'ibl',
        'per-channel LF/AP features with CCF for every IBL channel')
add(IBL + 'aggregates/atlas/projects/ibl_neuropixel_brainwide_01/histology_picks.json',
    'raw/ibl/histology_picks.json', 'ibl', 'traced histology tracks (ground truth)')
for f in ['clusters.pqt', 'trials.pqt', 'clusters.waveforms_peak.npy',
          'clusters.acgs_log.npy', 'acgs_log.times.npy']:
    add(IBL + 'aggregates/2026_Q2_IBL_et_al_BWM/' + f, 'raw/ibl/bwm_2026_Q2/' + f, 'ibl',
        'unit table, waveforms and autocorrelograms (cell-type layer)')

# Allen ----------------------------------------------------------------
for f in ['channels.csv', 'probes.csv', 'sessions.csv', 'units.csv', 'manifest.json',
          'brain_observatory_1.1_analysis_metrics.csv',
          'functional_connectivity_analysis_metrics.csv']:
    add(VC + f, 'raw/allen_visual_coding/metadata/' + f, 'allen_vc', 'project tables')
for f in ['channels.csv', 'probes.csv', 'ecephys_sessions.csv', 'behavior_sessions.csv',
          'units.csv']:
    add(VBN + f, 'raw/allen_visual_behavior/metadata/' + f, 'allen_vbn', 'project tables')

# Figshare: Steinmetz 2019 main set, Stringer 2019 eight-probe ----------
for aid, sub in [('9598406', 'raw/steinmetz2019/main/'), ('7739750', 'raw/stringer2019/')]:
    r = S.get('https://api.figshare.com/v2/articles/%s' % aid, headers=UA, timeout=60).json()
    for f in r['files']:
        add(f['download_url'], sub + f['name'], 'figshare_' + aid, r['title'], f['size'])

# Zenodo: Lopes-dos-Santos 2025 embedding ------------------------------
r = S.get('https://zenodo.org/api/records/15275527', headers=UA, timeout=60).json()
for f in r['files']:
    add(f['links']['self'], 'raw/lopes_dos_santos2025/' + f['key'].replace('/', '_'),
        'zenodo', r['metadata']['title'], f['size'])

# GIN: Dvorak et al. 2021 dentate spikes -------------------------------
add('https://doi.gin.g-node.org/10.12751/g-node.o1ho0y/10.12751_g-node.o1ho0y.zip',
    'raw/gin_dvorak2021/10.12751_g-node.o1ho0y.zip', 'gin',
    'Dentate spikes and external control of hippocampal function (32-ch linear, hilus channel given)')

# DANDI: two small hippocampal sets, whole ---------------------------------
for did in ['001701', '001695']:
    url = 'https://api.dandiarchive.org/api/dandisets/%s/versions/draft/assets/?page_size=1000' % did
    while url:
        r = S.get(url, headers=UA, timeout=60).json()
        for a in r['results']:
            add('https://api.dandiarchive.org/api/assets/%s/download/' % a['asset_id'],
                'raw/dandi_%s/%s' % (did, a['path']), 'dandi_' + did, 'whole dandiset', a['size'])
        url = r.get('next')

# IBL compressed LFP, all insertions, finest of the three codecs (last: biggest)
add(IBL + 'aggregates/atlas/projects/ibl_neuropixel_brainwide_01/lfp_aggregates/'
    'lf_compressed_v05_a2p5_fine_all.h5',
    'raw/ibl/lfp_aggregates/lf_compressed_v05_a2p5_fine_all.h5', 'ibl',
    'whole-session LFP of 1,099 insertions, lfpack codec, 250 Hz, finest setting')

json.dump(q, open(sys.argv[1], 'w'), indent=1)
print(len(q), 'files', round(sum(i['size'] for i in q) / 1e9, 2), 'GB')
