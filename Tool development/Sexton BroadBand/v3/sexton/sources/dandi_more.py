# -*- coding: utf-8 -*-
"""More DANDI sets found by the 2026-12-14 sweep (tier D: region names, no layers).

peyrache_000939  Duszkiewicz / Peyrache (Nat Neurosci 2024): 64-site linear arrays (12.5 um) in postsubiculum,
                 31 mice; LFP 1,250 Hz; awake = the 'wake_square' epochs (open field). Every contact is labelled
                 Postsubiculum, so every row gets the region label (hippocampal formation outside the
                 hippocampus proper): useful negatives.
cp_002096        CA1 multi-shank and linear probes in freely behaving mice (12 mice); LFP 1,250 Hz; awake =
                 the lab's WAKE state intervals. Sessions with the drug (Asunaprevir) are left out (D3); saline
                 sessions stay. Probe-level claim "CA1" only.
singer_001371    Singer lab (7 mice): two NeuroNexus 2x32 probes in CA1, LFP 2 kHz, virtual-reality task
                 (awake throughout). Probe-level claim "CA1" only.
"""
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .. import cfg
from ..nwb import NWB, asset_url, dandi_assets, dandi_version
from ..util import log
from .other import ColsReader

SETS = {
    'peyrache_000939': {'did': '000939', 'lfp': 'processing/ecephys/LFP/LFP', 'awake': 'epochs:wake',
                        'claim': None, 'row_region': True},
    'cp_002096': {'did': '002096', 'lfp': 'processing/ecephys/LFP/ElectricalSeriesLFP', 'awake': 'states:WAKE',
                  'claim': 'CA1', 'row_region': False, 'exclude_text': ['asunaprevir']},
    # the files say conversion 0.001 (millivolts) but hold microvolts: median 47-127, peaks near 600, theta-led
    'singer_001371': {'did': '001371', 'lfp': 'processing/ecephys/LFP/LFP', 'awake': 'all', 'claim': 'CA1',
                      'row_region': False, 'volts_per_unit': 1e-6},
}


def _intervals(nwb, kind, fs, n):
    mode, want = kind.split(':', 1) if ':' in kind else (kind, '')
    if mode == 'all':
        return [(0, n)]
    out = []
    if mode == 'epochs' and 'intervals/epochs' in nwb.h:
        g = nwb.h['intervals/epochs']
        st, sp = g['start_time'][()], g['stop_time'][()]
        tags = None
        if 'tags' in g:
            raw = g['tags'][()]
            idx = g['tags_index'][()] if 'tags_index' in g else np.arange(1, len(st) + 1)
            lab = [x.decode() if isinstance(x, bytes) else str(x) for x in raw]
            tags = []
            a = 0
            for b in idx:
                tags.append(' '.join(lab[a:int(b)]))
                a = int(b)
        for i, (a, b) in enumerate(zip(st, sp)):
            if tags is None or want.lower() in tags[i].lower():
                out.append((int(a * fs), min(n, int(b * fs))))
    if mode == 'states':
        for k in ('intervals/sleep_states', 'processing/behavior/sleep_states'):
            if k in nwb.h:
                g = nwb.h[k]
                col = 'state' if 'state' in g else 'label'
                lab = [x.decode() if isinstance(x, bytes) else str(x) for x in g[col][()]]
                for a, b, l in zip(g['start_time'][()], g['stop_time'][()], lab):
                    if l.strip().upper() == want.upper() and b - a >= 10:
                        out.append((int(a * fs), min(n, int(b * fs))))
                break
    return [(a, b) for a, b in out if b - a >= int(10 * fs)]


def _plan_file(source, conf, ver, a):
    units = []
    try:
        nwb = NWB(asset_url(a['asset_id']))
    except Exception as e:  # noqa: BLE001
        log('PLAN FAILED (open)', a['path'], e)
        return units
    try:
        # the session's own description names its infusion (Baseline, Saline or the drug); the experiment
        # description names both, so only the session's text decides
        text = ' '.join(nwb.text(p) for p in ('session_description', 'general/session_id',
                                               'general/pharmacology')).lower()
        if any(w in text for w in conf.get('exclude_text', [])):
            return units
        if conf['lfp'] not in nwb.h:
            return units
        g = nwb.h[conf['lfp']]
        fs = float(g['starting_time'].attrs.get('rate')) if 'starting_time' in g else 1250.0
        n = int(g['data'].shape[0])
        awake = _intervals(nwb, conf['awake'], fs, n)
        if not awake:
            return units
        el = np.asarray(g['electrodes'][()], int)
        col_of = {int(e): j for j, e in enumerate(el)}
        grp = nwb.el_groups()
        ry = nwb.el_numeric('rel_y')
        loc = nwb.el_text('location')
        if ry is None:
            return units
        sub = nwb.text('general/subject/subject_id') or a['path'].split('/')[0].replace('sub-', '')
        ses = os.path.splitext(a['path'].split('/')[-1])[0]
        for gname in sorted(set(grp[el])):
            sel = [i for i in el if grp[i] == gname]
            if len(sel) < 8:
                continue
            ys = np.asarray([ry[i] for i in sel], float)
            rows = []
            for y in np.unique(ys)[::-1]:
                m = [sel[j] for j in np.flatnonzero(ys == y)]
                rows.append({'axial_um': float(y), 'ccf': [np.nan] * 3, 'cols': [col_of[i] for i in m], 'bad': False,
                             'region': str(loc[m[0]]) if conf['row_region'] else ''})
            uid = '%s_%s' % (ses, gname)
            units.append({'unit': uid, 'source': source, 'tier': 'D', 'dandiset': conf['did'], 'version': ver,
                          'asset_id': a['asset_id'], 'path': a['path'], 'series': conf['lfp'], 'fs': fs,
                          'awake': awake, 'rows': rows, 'subject': '%s/%s' % (source, sub),
                          'dedupe': '%s/%s' % (source, uid), 'session': ses, 'probe': gname,
                          'probe_model': 'silicon', 'label_kind': 'region', 'region': conf['claim'],
                          'error_um': 300.0, 'precision': 'region name only', 'state': conf['awake'],
                          'include': True, 'flags': []})
    except Exception as ex:  # noqa: BLE001
        log('PLAN FAILED', a['path'], type(ex).__name__, ex)
    finally:
        nwb.close()
    return units


def _plan(source):
    conf = SETS[source]
    ver = dandi_version(conf['did'])
    assets = [a for a in dandi_assets(conf['did'], ver) if a['path'].endswith('.nwb')]
    with ThreadPoolExecutor(8) as ex:
        parts = list(ex.map(lambda a: _plan_file(source, conf, ver, a), assets))
    units = [u for p in parts for u in p]
    log('planned', source, len(assets), 'files ->', len(units), 'units')
    return units


def _reader(source, u):
    vpu = u.get('volts_per_unit') or SETS[source].get('volts_per_unit')
    return ColsReader(dict(u, volts_per_unit=vpu) if vpu else u)


SOURCES = {k: ((lambda k=k: _plan(k)), (lambda u, k=k: _reader(k, u))) for k in SETS}
