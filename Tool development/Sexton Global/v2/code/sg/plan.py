# -*- coding: utf-8 -*-
"""Plan whole-probe units for every catalogued source (VACC; writes <store>/catalog/plan_<source>.jsonl).

    python -m sg.plan ibl allen_vc allen_vbn steinmetz      # from the v1 catalogue (sites.parquet)
    python -m sg.plan openscope shield pfcmap               # from DANDI electrode tables (streamed)

Exclusions (constitution 2.6/2.7): sessions listed in v3/public_exclusions.csv; whole sets whose sessions are
manipulated (001417 psilocybin); Allen sessions keep only 10-80% of their length (optotagging sits at the end,
lines carrying ChR2 stay in by the 2026-12-14 reading of 2.7: a tagged line is not a manipulated session).
"""
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import cfg
from .readers import rows_from_sites

cfg.use_v3()
V3 = os.path.dirname(cfg.V3CODE.rstrip('/'))  # .../sexton_v3/code
V3DIR = os.path.join(V3, 'v3')
EXCL = os.path.join(V3DIR, 'public_exclusions.csv')
EXCLUDED_SETS = {'001417': 'psilocybin sessions (v3 audit 2026-12-14)', '001416': 'Psycode legacy (psilocybin)'}


def _sites(ds):
    cols = ['dataset', 'subject', 'session', 'insertion', 'channel', 'ap', 'dv', 'lr', 'axial_um', 'atlas_id',
            'atlas_acronym', 'probe_model', 'error_um', 'precision', 'lfp_available']
    s = pd.read_parquet(os.path.join(cfg.CAT1, 'sites.parquet'), columns=cols)
    return s[s.dataset == ds]


def _excluded_sessions():
    if not os.path.exists(EXCL):
        return set()
    e = pd.read_csv(EXCL, dtype=str)
    return set(e['session'].dropna().astype(str))


def _write(source, units):
    cfg.ensure()
    p = os.path.join(cfg.CATALOG, 'plan_%s.jsonl' % source)
    tmp = p + '.tmp'
    with open(tmp, 'w') as f:
        for u in units:
            f.write(json.dumps(u, default=float) + '\n')
    os.replace(tmp, p)
    print('planned', source, len(units), 'units ->', p, flush=True)


def plan_ibl():
    s = _sites('ibl')
    units = []
    for pid, g in s.groupby('insertion'):
        rows = rows_from_sites(g.axial_um.to_numpy(float), g[['ap', 'dv', 'lr']].to_numpy(float),
                               g.atlas_id.fillna(-1).to_numpy(int), g.channel.to_numpy(int))
        model = str(g.probe_model.iloc[0])
        subj = str(g.subject.iloc[0])
        units.append({'unit': str(pid), 'source': 'ibl', 'pid': str(pid), 'rows': rows,
                      'subject': 'ibl/' + subj, 'lab': 'ibl/' + subj.split('/')[0], 'session': str(g.session.iloc[0]),
                      'probe_model': model, 'np2': model.startswith('NP2') or model.startswith('NPPRB_2'),
                      'tier': 'B' if str(g.precision.iloc[0]) == 'Absolute' else 'C',
                      'precision': str(g.precision.iloc[0]), 'error_um': float(g.error_um.iloc[0]),
                      'usable': [0.0, 1.0], 'edge_s': 300.0, 'family': 'ibl'})
    _write('ibl', units)


VC_RAW = 'https://allen-brain-observatory.s3.us-west-2.amazonaws.com/visual-coding-neuropixels/raw-data/%s/%s/%s'


def plan_vc():
    s = _sites('allen_vc')
    units = []
    for (ses, ins), g in s.groupby(['session', 'insertion']):
        ch = g.channel.to_numpy(int)
        if ch.max() >= 384:
            continue
        rows = rows_from_sites(g.axial_um.to_numpy(float), g[['ap', 'dv', 'lr']].to_numpy(float),
                               g.atlas_id.fillna(-1).to_numpy(int), ch)
        for r in rows:
            r['channels'] = list(r['cols'])
        units.append({'unit': '%s_%s' % (ses, ins), 'source': 'allen_vc', 'session': str(ses), 'probe': str(ins),
                      'lfp_url': VC_RAW % (ses, ins, 'lfp_band.dat'), 'ap_url': VC_RAW % (ses, ins, 'spike_band.dat'),
                      'rows': rows, 'subject': 'allen_vc/%s' % g.subject.iloc[0], 'lab': 'allen',
                      'probe_model': 'Neuropixels 3a', 'tier': 'B', 'precision': 'Accurate', 'error_um': 125.0,
                      'usable': [0.10, 0.80], 'edge_s': 0.0, 'family': 'allen'})
    _write('allen_vc', units)


VB = ('https://visual-behavior-neuropixels-data.s3.us-west-2.amazonaws.com/visual-behavior-neuropixels/'
      'behavior_ecephys_sessions/%s/probe_%s_lfp.nwb')


def plan_vbn():
    s = _sites('allen_vbn')
    pr = pd.read_csv(os.path.join(cfg.CAT1, 'allen_vbn_probes.csv'))
    names = dict(zip(pr['ecephys_probe_id'].astype(str), pr['name']))
    bad_p = os.path.join(V3DIR, 'scans', 'vbn_abnormal_sessions.txt')
    bad = set(open(bad_p).read().split()) if os.path.exists(bad_p) else set()
    units = []
    for (ses, ins), g in s.groupby(['session', 'insertion']):
        ses, ins = str(ses), str(ins)
        nm = names.get(ins)
        if not nm or ses in bad:
            continue
        rows = rows_from_sites(g.axial_um.to_numpy(float), g[['ap', 'dv', 'lr']].to_numpy(float),
                               g.atlas_id.fillna(-1).to_numpy(int), g.channel.to_numpy(int))
        for r in rows:
            r['channels'] = list(r.pop('cols'))
        units.append({'unit': '%s_%s' % (ses, nm), 'source': 'allen_vbn', 'url': VB % (ses, nm), 'rows': rows,
                      'subject': 'allen_vbn/%s' % g.subject.iloc[0], 'lab': 'allen', 'session': ses, 'probe': nm,
                      'insertion_id': ins, 'probe_model': 'Neuropixels 1.0', 'tier': 'B', 'precision': 'Accurate',
                      'error_um': 125.0, 'usable': [0.10, 0.80], 'edge_s': 0.0, 'family': 'allen'})
    _write('allen_vbn', units)


RAWV = '/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/Sexton Data/raw'


def plan_steinmetz():
    from . import onto
    s = _sites('steinmetz')
    units = []
    for ins in sorted(s.insertion.unique()):
        ses, pi = ins.rsplit('_probe', 1)
        pi = int(pi)
        ext = os.path.join(RAWV, 'steinmetz2019', 'extracted', ses)
        try:
            probe = np.load(os.path.join(ext, 'channels.probe.npy')).ravel().astype(int)
            rawrow = np.load(os.path.join(ext, 'channels.rawRow.npy')).ravel().astype(int)
            pos = np.load(os.path.join(ext, 'channels.sitePositions.npy'))
            loc = pd.read_csv(os.path.join(ext, 'channels.brainLocation.tsv'), sep='\t')
            raw = pd.read_csv(os.path.join(ext, 'probes.rawFilename.tsv'), sep='\t')['rawFilename'].tolist()
        except FileNotFoundError as e:
            print('steinmetz: missing', ins, e, flush=True)
            continue
        fn = raw[pi].replace('.imec.ap_CAR.bin', '.imec.lf.bin').replace('.imec.ap.bin', '.imec.lf.bin')
        m = np.flatnonzero(probe == pi)
        acr = loc['allen_ontology'].astype(str).to_numpy()[m]
        atlas = onto.from_acronym(acr)
        rows = rows_from_sites(pos[m, 1].astype(float), loc[['ccf_ap', 'ccf_dv', 'ccf_lr']].to_numpy(float)[m],
                               atlas, rawrow[m])
        units.append({'unit': ins, 'source': 'steinmetz', 'session': ses, 'probe_index': pi,
                      'lfp_path': os.path.join(RAWV, 'steinmetz2019', 'lfp', ses, fn), 'rows': rows,
                      'subject': 'steinmetz/' + ses.split('_')[0], 'lab': 'steinmetz', 'probe_model': 'Neuropixels 3A',
                      'tier': 'C', 'precision': 'Absolute', 'error_um': 88.7, 'usable': [0.0, 1.0], 'edge_s': 300.0,
                      'family': 'ucl'})
    _write('steinmetz', units)


# ---------------------------------------------------------------- DANDI sets with CCF electrodes (streamed tables)
DANDI = {'openscope': ['000253', '000248', '000563', '001191', '001637', '001568', '000690'],
         'shield': ['001051'],
         'pfcmap': ['001260']}


def _plan_nwb_file(did, ver, a, source, excl):
    from sexton.nwb import NWB, asset_url
    from sexton.sources.allen import _fs_t0, _lfp_paths
    from . import onto
    out = []
    try:
        nwb = NWB(asset_url(a['asset_id']))
    except Exception as e:  # noqa: BLE001
        print('PLAN FAILED (open)', did, a['path'], e, flush=True)
        return out
    try:
        paths = _lfp_paths(nwb)
        if source == 'pfcmap' and 'processing/ecephys/LFP/ElectricalSeries' in nwb.h:
            paths = ['processing/ecephys/LFP/ElectricalSeries']
        if not paths:
            return out
        sub = nwb.text('general/subject/subject_id') or a['path'].split('/')[0].replace('sub-', '')
        ses = nwb.text('general/session_id') or a['path'].split('/')[-1].split('_')[1].replace('ses-', '')
        if str(ses) in excl:
            return out
        if str(ses).lower() in ('none', 'nan', ''):
            # SHIELD (001051) files carry no session id; one file per insertion (sub-X_ses-None_probe-N_ecephys.nwb)
            # and probe letters repeat across a mouse's insertions, so the file's probe-N names the insertion
            tok = [t for t in a['path'].split('/')[-1].split('_') if t.startswith('probe-')]
            ses = tok[0] if tok else a['path'].split('/')[-1].rsplit('.', 1)[0]
        acr_all = nwb.el_text('location')
        x, y, z = (nwb.el_numeric(c) for c in ('x', 'y', 'z'))
        vert = nwb.el_numeric('probe_vertical_position')
        if vert is None:
            vert = nwb.el_numeric('rel_y')
        if source == 'pfcmap':
            dvp = nwb.el_numeric('DV')
            vert = None if dvp is None else 5000.0 + np.asarray(dvp, float) * 1000.0
            x = y = z = None
        if vert is None or acr_all is None:
            return out
        valid = nwb.el_numeric('valid_data')
        grp = nwb.el_groups()
        if x is not None:
            ccf = np.stack([x, y, z], 1).astype(float)
            if np.nanmax(np.abs(ccf)) < 50:
                ccf = ccf * 1000.0
        else:
            ccf = np.full((len(acr_all), 3), np.nan)
        atlas = onto.from_acronym(acr_all)
        for p in paths:
            g = nwb.h[p]
            el = np.asarray(g['electrodes'][()], int)
            fs, t0 = _fs_t0(g) if source != 'pfcmap' else (float(g['starting_time'].attrs.get('rate', 2500.0)), 0.0)
            ok = np.ones(len(el), bool) if valid is None else np.asarray(valid, bool)[el]
            cols = np.flatnonzero(ok)
            e2 = el[ok]
            for shank in np.unique(grp[e2]):
                m = grp[e2] == shank
                rows = rows_from_sites(np.asarray(vert, float)[e2[m]], ccf[e2[m]], atlas[e2[m]], cols[m])
                if len(rows) < 8:
                    continue
                uid = '%s_%s_%s' % (sub, ses, shank)
                out.append({'unit': uid, 'source': source, 'dandiset': did, 'version': ver, 'asset_id': a['asset_id'],
                            'path': a['path'], 'series': p, 'fs': fs, 't0': t0, 'n_samples': int(g['data'].shape[0]),
                            'rows': rows, 'subject': '%s/%s' % (source, sub), 'lab': 'allen' if source != 'pfcmap'
                            else 'pfcmap', 'session': str(ses), 'probe': str(shank), 'probe_model': 'Neuropixels',
                            'tier': 'B' if source != 'pfcmap' else 'C',
                            'precision': 'Accurate' if source != 'pfcmap' else 'DiI + SHARP-Track',
                            'error_um': 125.0 if source != 'pfcmap' else 150.0,
                            'usable': [0.10, 0.80] if source != 'pfcmap' else [0.0, 1.0],
                            'edge_s': 0.0 if source != 'pfcmap' else 60.0,
                            'volts_per_unit': 4.6875e-6 if source == 'pfcmap' else None,
                            'family': 'allen' if source != 'pfcmap' else 'pfcmap'})
    except Exception as ex:  # noqa: BLE001
        print('PLAN FAILED', did, a['path'], type(ex).__name__, ex, flush=True)
    finally:
        nwb.close()
    return out


def plan_dandi(source):
    from sexton.nwb import dandi_assets, dandi_version
    excl = _excluded_sessions()
    units = []
    for did in DANDI[source]:
        if did in EXCLUDED_SETS:
            continue
        ver = dandi_version(did)
        assets = [a for a in dandi_assets(did, ver) if a['path'].endswith('.nwb')]
        if any('probe-' in a['path'] for a in assets):
            assets = [a for a in assets if 'probe-' in a['path']]
        with ThreadPoolExecutor(10) as ex:
            parts = list(ex.map(lambda a: _plan_nwb_file(did, ver, a, source, excl), assets))
        got = [u for p in parts for u in p]
        print('planned', did, len(assets), 'files ->', len(got), 'shanks', flush=True)
        units += got
    _write(source, units)


PLANS = {'ibl': plan_ibl, 'allen_vc': plan_vc, 'allen_vbn': plan_vbn, 'steinmetz': plan_steinmetz,
         'openscope': lambda: plan_dandi('openscope'), 'shield': lambda: plan_dandi('shield'),
         'pfcmap': lambda: plan_dandi('pfcmap')}

if __name__ == '__main__':
    for k in sys.argv[1:]:
        PLANS[k]()
