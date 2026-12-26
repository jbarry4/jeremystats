# -*- coding: utf-8 -*-
"""Tier B sources from the Allen Institute's pipelines.

openscope_dandi  OpenScope sets and SHIELD on DANDI, read from their NWB LFP arrays:
                 older layout = one NWB per probe (acquisition/probe_N_lfp/probe_N_lfp_data, float32 volts,
                 timestamps; electrodes x/y/z = AP/DV/LR um; probe_vertical_position);
                 newer layout = one NWB per session (processing/ecephys/LFP/ElectricalSeries<probe>-LFP,
                 int16 x conversion; electrodes rel_y; x/y/z in mm or um).
allen_vbn        Allen Visual Behavior probe LFP NWBs on Allen's S3 bucket (older layout).
allen_vc_raw     Allen Visual Coding raw data on S3: lfp_band.dat (2.5 kHz) and spike_band.dat (30 kHz), int16,
                 384 interleaved channels; atlas positions per channel from the v1 catalogue.
Every Allen session is awake head-fixed (passive viewing or a task), so the whole recording counts as
awake; the first and last 5 minutes are left out.
A probe becomes a unit when at least 10 of its LFP channels sit in the hippocampal formation; rows run
from 0.5 mm above the topmost hippocampal channel to 0.5 mm below the lowest.
"""
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .. import cfg
from ..httpfile import HttpFile
from ..nwb import NWB, asset_url, dandi_assets, dandi_version, to_volts
from ..util import log

HPF_ACR = {'CA1', 'CA2', 'CA3', 'DG', 'DG-mo', 'DG-sg', 'DG-po', 'ProS', 'SUB', 'POST', 'PRE', 'PAR', 'HPF', 'IG', 'FC',
           'CA', 'HIP'}
EDGE_S = 300.0


def _is_hpf(acr):
    a = str(acr).strip()
    return a in HPF_ACR or a.startswith(('CA1', 'CA2', 'CA3', 'DG'))


def _lfp_paths(nwb):
    out = []
    if 'acquisition' in nwb.h:
        for k in nwb.h['acquisition'].keys():
            if not k.lower().endswith('_lfp'):
                continue
            g = nwb.h['acquisition'][k]
            for k2 in g.keys():
                if k2.endswith('_data') and 'data' in g[k2]:
                    out.append('acquisition/%s/%s' % (k, k2))
    if 'processing/ecephys/LFP' in nwb.h:
        for k in nwb.h['processing/ecephys/LFP'].keys():
            if 'data' in nwb.h['processing/ecephys/LFP'][k]:
                out.append('processing/ecephys/LFP/' + k)
    return out


def _fs_t0(g):
    if 'starting_time' in g:
        return float(g['starting_time'].attrs.get('rate')), float(g['starting_time'][()])
    ts = np.asarray(g['timestamps'][:20000], float)
    dt = float(np.median(np.diff(ts)))
    if dt > 1.0:  # stamped in 30 kHz samples (some OpenScope files)
        return 30000.0 / dt, float(ts[0]) / 30000.0
    return 1.0 / dt, float(ts[0])


def rows_from_channels(vert, horiz, ccf, acr, cols, margin=cfg.MARGIN_UM, min_hpf=10):
    """Group channels into depth rows (dorsal first) and keep the hippocampal stretch +- margin.

    vert: height from the tip (um) per channel; cols: the channel's column in the LFP array.
    Returns (rows, n_hpf) where rows are dicts with axial_um, ccf, cols, acr, bad.
    """
    vert = np.asarray(vert, float)
    hpf = np.array([_is_hpf(a) for a in acr])
    if hpf.sum() < min_hpf:
        return [], int(hpf.sum())
    lo, hi = vert[hpf].min() - margin, vert[hpf].max() + margin
    keep = (vert >= lo) & (vert <= hi) & np.isfinite(vert)
    uy = np.unique(vert[keep])[::-1]
    rows = []
    for y in uy:
        m = np.flatnonzero(keep & (vert == y))
        c = np.asarray(ccf, float)[m]
        c = np.nanmean(c, axis=0) if np.isfinite(c).any() else np.full(3, np.nan)
        rows.append({'axial_um': float(y), 'ccf': [float(v) for v in c], 'cols': [int(cols[i]) for i in m],
                     'acr': str(acr[m[0]]), 'bad': False})
    return rows, int(hpf.sum())


# ------------------------------------------------------------------ DANDI (OpenScope, SHIELD)
DANDI_SETS = {'000253': 'OpenScope Global/Local Oddball', '000248': 'OpenScope Illusion', '000563': 'OpenScope Barcoding',
              '001191': 'OpenScope Loop', '001417': 'OpenScope Psycode', '001416': 'OpenScope Psycode (legacy)',
              '001637': 'OpenScope Predictive Processing', '001568': 'OpenScope Cross-Species V2',
              '000690': 'OpenScope Vision2Hippocampus', '001051': 'SHIELD dynamic gating'}


def _plan_file(did, ver, a, source):
    units = []
    try:
        nwb = NWB(asset_url(a['asset_id']))
    except Exception as e:  # noqa: BLE001
        log('PLAN FAILED (open)', did, a['path'], e)
        return units
    try:
        paths = _lfp_paths(nwb)
        if not paths:
            return units
        e = nwb.electrodes()
        x, y, z = (nwb.el_numeric(c) for c in ('x', 'y', 'z'))
        if x is None:
            return units
        ccf = np.stack([x, y, z], 1).astype(float)
        if np.nanmax(np.abs(ccf)) < 50:  # millimetres
            ccf = ccf * 1000.0
        vert = nwb.el_numeric('probe_vertical_position')
        if vert is None:
            vert = nwb.el_numeric('rel_y')
        valid = nwb.el_numeric('valid_data')
        acr = nwb.el_text('location')
        grp = nwb.el_groups() if 'group' in e or 'group_name' in e else np.array([''] * len(acr))
        sub = nwb.text('general/subject/subject_id') or a['path'].split('/')[0].replace('sub-', '')
        ses = nwb.text('general/session_id') or a['path'].split('/')[-1].split('_')[1]
        for p in paths:
            g = nwb.h[p]
            el = np.asarray(g['electrodes'][()], int)
            fs, t0 = _fs_t0(g)
            n = int(g['data'].shape[0])
            ok = np.ones(len(el), bool) if valid is None else np.asarray(valid, bool)[el]
            el_ok = el[ok]
            cols = np.flatnonzero(ok)
            rows, nh = rows_from_channels(vert[el_ok], None, ccf[el_ok], acr[el_ok], cols)
            if not rows:
                continue
            probe = str(grp[el_ok[0]]) if len(el_ok) else p.split('/')[-1]
            uid = '%s_%s_%s' % (sub, ses, probe)
            units.append({'unit': uid, 'source': source, 'tier': 'B', 'dandiset': did, 'version': ver,
                          'asset_id': a['asset_id'], 'path': a['path'], 'series': p, 'fs': fs, 't0': t0,
                          'n_samples': n, 'rows': rows, 'n_hpf_channels': nh, 'subject': '%s/%s' % (source, sub),
                          'dedupe': 'allen/%s/%s/%s' % (sub, ses, probe), 'session': ses, 'probe': probe,
                          'probe_model': 'Neuropixels', 'set_name': DANDI_SETS.get(did, did),
                          'label_kind': 'ccf', 'error_um': 125.0, 'precision': 'Accurate',
                          'state': 'awake head-fixed', 'include': True, 'flags': []})
    except Exception as ex:  # noqa: BLE001
        log('PLAN FAILED', did, a['path'], type(ex).__name__, ex)
    finally:
        nwb.close()
    return units


def plan_dandi_sets(dids, source):
    units = []
    for did in dids:
        ver = dandi_version(did)
        assets = [a for a in dandi_assets(did, ver) if a['path'].endswith('.nwb')]
        # one-file-per-probe sets: the probe files hold the LFP; skip the session files (no LFP arrays)
        if any('probe-' in a['path'] for a in assets):
            assets = [a for a in assets if 'probe-' in a['path']]
        with ThreadPoolExecutor(12) as ex:
            parts = list(ex.map(lambda a: _plan_file(did, ver, a, source), assets))
        got = [u for p in parts for u in p]
        log('planned', did, len(assets), 'files ->', len(got), 'hippocampal probes')
        units += got
    return units


class NWBProbeReader:
    def __init__(self, unit, url=None):
        self.unit = unit
        self.nwb = NWB(url or asset_url(unit['asset_id']))
        g = self.nwb.h[unit['series']]
        self.d = g['data']
        self.conv = to_volts(self.d)
        self.offset = float(self.d.attrs.get('offset', 0.0)) * (self.conv / max(1e-30, float(self.d.attrs.get(
            'conversion', 1.0)) or 1.0))
        self.fs = float(unit['fs'])
        self.n_samples = int(self.d.shape[0])
        self.rows = [dict(r) for r in unit['rows']]
        e = int(EDGE_S * self.fs)
        self.awake = [(e, self.n_samples - e)] if self.n_samples > 4 * e else [(0, self.n_samples)]
        self.has_fast = False
        allc = sorted({c for r in self.rows for c in r['cols']})
        self.lo, self.hi = allc[0], allc[-1] + 1
        self.info = {k: unit.get(k) for k in ('dandiset', 'version', 'asset_id', 'path', 'series', 'url')}

    @property
    def bytes_read(self):
        return self.nwb.n_bytes

    def read(self, s0, s1):
        X = np.asarray(self.d[int(s0):int(s1), self.lo:self.hi], np.float64)
        out = np.stack([X[:, [c - self.lo for c in r['cols']]].mean(axis=1) for r in self.rows], 0)
        return (out * self.conv + self.offset).astype(np.float32)

    def close(self):
        self.nwb.close()


def plan_openscope():
    return plan_dandi_sets(['000253', '000248', '000563', '001191', '001417', '001416', '001637', '001568', '000690'],
                           'openscope_dandi')


def plan_shield():
    return plan_dandi_sets(['001051'], 'shield_001051')


def reader_dandi(unit):
    return NWBProbeReader(unit)


# ------------------------------------------------------------------ Allen Visual Behavior (S3)
VB = ('https://visual-behavior-neuropixels-data.s3.us-west-2.amazonaws.com/visual-behavior-neuropixels/'
      'behavior_ecephys_sessions/%s/probe_%s_lfp.nwb')
VBN_BAD_HIST = os.path.join(cfg.V3, 'scans', 'vbn_abnormal_sessions.txt')


def plan_vbn():
    import pandas as pd
    s = pd.read_parquet(os.path.join(cfg.CAT, 'sites.parquet'),
                        columns=['dataset', 'subject', 'session', 'insertion', 'in_hpf'])
    s = s[s.dataset == 'allen_vbn']
    mouse = dict(zip(s.session.astype(str), s.subject.astype(str)))  # VBN mice have two sessions each
    n = s.groupby(['session', 'insertion'])['in_hpf'].sum()
    pr = pd.read_csv(os.path.join(cfg.CAT, 'allen_vbn_probes.csv'))
    names = dict(zip(pr['ecephys_probe_id'].astype(str), pr['name']))
    bad = set(open(VBN_BAD_HIST).read().split()) if os.path.exists(VBN_BAD_HIST) else set()
    jobs = [(str(ses), str(ins), names.get(str(ins))) for (ses, ins), k in n.items() if k >= 10]
    jobs = [j for j in jobs if j[2] and j[0] not in bad]

    def one(j):
        ses, ins, nm = j
        url = VB % (ses, nm)
        out = []
        try:
            nwb = NWB(url)
        except Exception as e:  # noqa: BLE001
            log('PLAN FAILED (open)', url, e)
            return out
        try:
            p = _lfp_paths(nwb)[0]
            g = nwb.h[p]
            el = np.asarray(g['electrodes'][()], int)
            fs, t0 = _fs_t0(g)
            x, y, z = (nwb.el_numeric(c) for c in ('x', 'y', 'z'))
            ccf = np.stack([x, y, z], 1).astype(float)
            vert = nwb.el_numeric('probe_vertical_position')
            valid = nwb.el_numeric('valid_data')
            acr = nwb.el_text('location')
            ok = np.ones(len(el), bool) if valid is None else np.asarray(valid, bool)[el]
            rows, nh = rows_from_channels(vert[el[ok]], None, ccf[el[ok]], acr[el[ok]], np.flatnonzero(ok))
            if rows:
                out.append({'unit': '%s_%s' % (ses, nm), 'source': 'allen_vbn', 'tier': 'B', 'url': url, 'series': p,
                            'fs': fs, 't0': t0, 'n_samples': int(g['data'].shape[0]), 'rows': rows,
                            'n_hpf_channels': nh, 'subject': 'allen_vbn/' + mouse.get(ses, ses),
                            'dedupe': 'allen_vbn/%s/%s' % (ses, ins), 'insertion_id': ins,
                            'session': ses, 'probe': nm, 'probe_model': 'Neuropixels 1.0', 'label_kind': 'ccf',
                            'error_um': 125.0, 'precision': 'Accurate', 'state': 'awake head-fixed', 'include': True,
                            'flags': []})
        except Exception as ex:  # noqa: BLE001
            log('PLAN FAILED', url, type(ex).__name__, ex)
        finally:
            nwb.close()
        return out
    with ThreadPoolExecutor(12) as ex:
        parts = list(ex.map(one, jobs))
    units = [u for p in parts for u in p]
    log('planned allen_vbn', len(jobs), 'probes ->', len(units))
    return units


def plan_vbn_catalog():
    """Visual Behavior units from the v1 catalogue alone (no NWB reads at plan time: reading ~800 remote
    electrode tables took over 90 minutes on 2026-12-14). Rows hold probe channel numbers; the reader
    maps them to the LFP file's columns and drops rows the LFP file does not carry."""
    import pandas as pd
    s = pd.read_parquet(os.path.join(cfg.CAT, 'sites.parquet'),
                        columns=['dataset', 'subject', 'session', 'insertion', 'channel', 'ap', 'dv', 'lr', 'axial_um',
                                 'atlas_acronym', 'in_hpf'])
    s = s[s.dataset == 'allen_vbn']
    pr = pd.read_csv(os.path.join(cfg.CAT, 'allen_vbn_probes.csv'))
    names = dict(zip(pr['ecephys_probe_id'].astype(str), pr['name']))
    bad = set(open(VBN_BAD_HIST).read().split()) if os.path.exists(VBN_BAD_HIST) else set()
    units = []
    for (ses, ins), g in s.groupby(['session', 'insertion']):
        ses, ins = str(ses), str(ins)
        nm = names.get(ins)
        if not nm or ses in bad or g.in_hpf.sum() < 10:
            continue
        rows, nh = rows_from_channels(g.axial_um.to_numpy(float), None, g[['ap', 'dv', 'lr']].to_numpy(float),
                                      g.atlas_acronym.astype(str).to_numpy(), g.channel.to_numpy(int))
        if not rows:
            continue
        for r in rows:
            r['channels'] = r.pop('cols')  # probe channel numbers here, not LFP columns
        units.append({'unit': '%s_%s' % (ses, nm), 'source': 'allen_vbn', 'tier': 'B', 'url': VB % (ses, nm),
                      'rows': rows, 'n_hpf_channels': nh, 'subject': 'allen_vbn/%s' % g.subject.iloc[0],
                      'dedupe': 'allen_vbn/%s/%s' % (ses, ins), 'session': ses, 'probe': nm, 'insertion_id': ins,
                      'probe_model': 'Neuropixels 1.0', 'label_kind': 'ccf', 'error_um': 125.0,
                      'precision': 'Accurate', 'state': 'awake head-fixed', 'include': True, 'flags': []})
    log('planned allen_vbn (catalogue)', len(units), 'probes')
    return units


_D713 = []


def _vbn_dandi_url(session, probe_id):
    """The same probe's LFP NWB on DANDI 000713 (used when Allen's bucket answers 404)."""
    if not _D713:
        _D713.extend(a for a in dandi_assets('000713') if a['path'].endswith('.nwb'))
    for a in _D713:
        p = a['path']
        if ('ses-%s' % session) in p and ('probe-%s' % probe_id) in p:
            return asset_url(a['asset_id'])
    return None


def reader_vbn(unit):
    if 'series' in unit:
        return NWBProbeReader(unit, url=unit['url'])
    from ..httpfile import HttpError
    try:
        nwb = NWB(unit['url'])
    except HttpError as e:
        if getattr(e, 'status', None) != 404:
            raise
        alt = _vbn_dandi_url(unit['session'], unit.get('insertion_id', ''))
        if not alt:
            raise
        unit = dict(unit, url=alt, url_note='Allen bucket 404; DANDI 000713 copy')
        nwb = NWB(alt)
    return _vbn_from_open(unit, nwb)


def _vbn_from_open(unit, nwb):
    try:
        p = _lfp_paths(nwb)[0]
        g = nwb.h[p]
        el = np.asarray(g['electrodes'][()], int)
        fs, t0 = _fs_t0(g)
        key = None
        for k in ('probe_channel_number', 'local_index', 'channel'):
            if nwb.el_numeric(k) is not None:
                key = k
                break
        chn = np.asarray(nwb.el_numeric(key), int)[el] if key else el
        valid = nwb.el_numeric('valid_data')
        ok = np.ones(len(el), bool) if valid is None else np.asarray(valid, bool)[el]
        col_of = {int(c): j for j, c in enumerate(chn) if ok[j]}
        n = int(g['data'].shape[0])
    finally:
        nwb.close()
    rows = []
    for r in unit['rows']:
        cols = [col_of[c] for c in r['channels'] if c in col_of]
        if cols:
            rows.append(dict(r, cols=cols))
    u = dict(unit, series=p, fs=fs, t0=t0, n_samples=n, rows=rows)
    return NWBProbeReader(u, url=unit['url'])


# ------------------------------------------------------------------ Allen Visual Coding raw (S3)
VC_RAW = 'https://allen-brain-observatory.s3.us-west-2.amazonaws.com/visual-coding-neuropixels/raw-data/%s/%s/%s'
NCH = 384
BIT_V = 0.195e-6  # Open Ephys int16 step in volts; checked against the NWB LFP in the smoke test


def plan_vc_raw():
    import pandas as pd
    s = pd.read_parquet(os.path.join(cfg.CAT, 'sites.parquet'),
                        columns=['dataset', 'subject', 'session', 'insertion', 'channel', 'ap', 'dv', 'lr', 'axial_um',
                                 'atlas_acronym', 'in_hpf'])
    s = s[s.dataset == 'allen_vc']
    units = []
    for (ses, ins), g in s.groupby(['session', 'insertion']):
        if g.in_hpf.sum() < 10:
            continue
        ch = g.channel.to_numpy(int)
        if ch.max() >= NCH:
            continue
        rows, nh = rows_from_channels(g.axial_um.to_numpy(float), None, g[['ap', 'dv', 'lr']].to_numpy(float),
                                      g.atlas_acronym.astype(str).to_numpy(), ch)
        if not rows:
            continue
        units.append({'unit': '%s_%s' % (ses, ins), 'source': 'allen_vc_raw', 'tier': 'B',
                      'lfp_url': VC_RAW % (ses, ins, 'lfp_band.dat'), 'ap_url': VC_RAW % (ses, ins, 'spike_band.dat'),
                      'rows': rows, 'n_hpf_channels': nh, 'subject': 'allen_vc/%s' % g.subject.iloc[0],
                      'dedupe': 'allen/vc/%s/%s' % (ses, ins), 'session': str(ses), 'probe': str(ins),
                      'probe_model': 'Neuropixels 3a', 'label_kind': 'ccf', 'error_um': 125.0, 'precision': 'Accurate',
                      'state': 'awake head-fixed', 'include': True, 'flags': [],
                      # every fast window reads all 384 interleaved channels at 30 kHz (about 56 MB): keep 60
                      'n_fast': 60})
    log('planned allen_vc_raw', len(units), 'probes')
    return units


class RawDatReader:
    """int16 interleaved flat binaries over HTTP: LFP band at 2.5 kHz, AP band at 30 kHz."""

    def __init__(self, unit, nch=NCH, fs=2500.0, fast_fs=30000.0, bit_v=BIT_V):
        self.unit = unit
        self.nch = nch
        self.bit_v = bit_v
        self.lf = HttpFile(unit['lfp_url'], block=1 << 22)
        self.fs = fs
        self.n_samples = self.lf.size // (2 * nch)
        self.rows = [dict(r) for r in unit['rows']]
        e = int(EDGE_S * fs)
        self.awake = [(e, self.n_samples - e)]
        self.has_fast = bool(unit.get('ap_url'))
        self.fast_fs = fast_fs
        self.fast_is_ap = True
        self._ap = None
        self.info = {'lfp_url': unit['lfp_url'], 'ap_url': unit.get('ap_url'), 'bit_volts': bit_v}

    @property
    def bytes_read(self):
        return self.lf.n_bytes + (self._ap.n_bytes if self._ap is not None else 0)

    def _rows(self, raw):
        X = raw.reshape(-1, self.nch).astype(np.float32)
        return np.stack([X[:, r['cols']].mean(axis=1) for r in self.rows], 0) * self.bit_v

    def read(self, s0, s1):
        b = self.lf.read_range(int(s0) * 2 * self.nch, int(s1) * 2 * self.nch)
        return self._rows(np.frombuffer(b, '<i2'))

    def read_fast(self, t0, t1):
        if self._ap is None:
            self._ap = HttpFile(self.unit['ap_url'], block=1 << 22)
        a = max(0, int(round(t0 * self.fast_fs)))
        b = int(round(t1 * self.fast_fs))
        raw = np.frombuffer(self._ap.read_range(a * 2 * self.nch, b * 2 * self.nch), '<i2')
        return self._rows(raw)

    def close(self):
        pass


VC_NWB = ('https://allen-brain-observatory.s3.us-west-2.amazonaws.com/visual-coding-neuropixels/ecephys-cache/'
          'session_%s/probe_%s_lfp.nwb')


def reader_vc_raw(unit):
    from ..httpfile import HttpError
    try:
        return RawDatReader(unit)
    except HttpError as e:
        if getattr(e, 'status', None) != 404:
            raise
    # no raw folder for this probe: its NWB LFP (every 4th channel, 1,250 Hz) instead
    url = VC_NWB % (unit['session'], unit['probe'])
    rows = [dict(r, channels=list(r['cols'])) for r in unit['rows']]
    u = dict(unit, url=url, rows=rows, url_note='raw-data 404; ecephys-cache NWB LFP', n_fast=0)
    return _vbn_from_open(u, NWB(url))


SOURCES = {'openscope_dandi': (plan_openscope, reader_dandi),
           'shield_001051': (plan_shield, reader_dandi),
           'allen_vbn': (plan_vbn_catalog, reader_vbn),
           'allen_vc_raw': (plan_vc_raw, reader_vc_raw)}
