# -*- coding: utf-8 -*-
"""Tier C and D sources that are not IBL or Allen.

buzsaki_dandi   DANDI 000003 (Senzai and Buzsaki 2017, dentate), 000552 (Huszar et al. 2022, CA1) and
                000568 (Valero et al. 2022, CA1). Every session, every shank. Awake time comes from the lab's
                own state scoring in the file (brain_states or SleepStates: wake labels only); a session with
                no scoring is left out. Labels: a probe-level claim (the paper's target region) plus, for
                000003, the hilus reference channel the authors used for dentate spikes (a landmark row).
steinmetz       Steinmetz et al. 2019, LFP band (2.5 kHz) from the copy on VACC temp; atlas per channel from
                the authors' histology (tier C). Awake head-fixed throughout.
pfcmap_001260   PFC map (DANDI 001260; Nat Neurosci 2025): DiI + SHARP-Track, Allen acronym per channel and
                full LFP at 2.5 kHz; labels from the acronyms (subfield and region heads only).
"""
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from .. import cfg
from ..nwb import NWB, asset_url, dandi_assets, dandi_version, to_volts
from ..util import log
from .allen import _is_hpf

WAKE = {'awake', 'wake', 'wakestate', 'wake_state', 'active', 'quiet', 'quietwake'}
CLAIM = {'000003': 'dentate gyrus', '000552': 'CA1', '000568': 'CA1'}


def _wake_epochs(nwb, fs, n):
    for k in ('processing/behavior/brain_states', 'processing/behavior/SleepStates',
              'processing/behavior/sleep_states', 'intervals/sleep_states'):
        if k in nwb.h:
            g = nwb.h[k]
            try:
                lab = [x.decode() if isinstance(x, bytes) else str(x) for x in g['label'][()]]
                st, sp = np.asarray(g['start_time'][()], float), np.asarray(g['stop_time'][()], float)
            except KeyError:
                continue
            out = [(int(a * fs), min(n, int(b * fs))) for a, b, l in zip(st, sp, lab)
                   if l.strip().lower().replace(' ', '') in WAKE and b - a >= 10]
            return out, k
    return None, None


def _plan_buzsaki_file(did, ver, a):
    units = []
    try:
        nwb = NWB(asset_url(a['asset_id']))
    except Exception as e:  # noqa: BLE001
        log('PLAN FAILED (open)', did, a['path'], e)
        return units
    try:
        lfp = None
        cands = ['processing/ecephys/LFP/LFP', 'processing/ecephys/LFP/lfp', 'processing/ecephys/LFP/ElectricalSeries',
                 'processing/ecephys/lfp']
        if 'processing/ecephys/LFP' in nwb.h:
            cands += ['processing/ecephys/LFP/' + k for k in nwb.h['processing/ecephys/LFP'].keys()]
        for p in cands:
            if p in nwb.h and 'data' in nwb.h[p]:
                lfp = p
                break
        if lfp is None:
            log('no LFP array', did, a['path'])
            return units
        g = nwb.h[lfp]
        d = g['data']
        fs = float(g['starting_time'].attrs.get('rate')) if 'starting_time' in g else 1250.0
        n = int(d.shape[0])
        wake, src = _wake_epochs(nwb, fs, n)
        if not wake:
            log('no wake scoring', did, a['path'])
            return units
        el = np.asarray(g['electrodes'][()], int) if 'electrodes' in g else np.arange(d.shape[1])
        shank = nwb.el_numeric('shank')
        if shank is None:  # NeuroConv re-exports: the group name says the shank
            gn = nwb.el_groups()
            shank = np.array([int(''.join(ch for ch in str(x) if ch.isdigit()) or -1) for x in gn])
        ry = nwb.el_numeric('rel_y')
        geom = 'rel_y'
        if ry is None:
            k = nwb.el_numeric('shank_electrode_number')
            if k is None:
                log('no geometry', did, a['path'])
                return units
            # Neuroscope order runs from the top of a shank to its tip; sites assumed 20 um apart
            ry = -20.0 * np.asarray(k, float)
            geom = 'shank_electrode_number (top first, 20 um assumed)'
        side = nwb.el_text('probe_side') if 'probe_side' in nwb.electrodes() else None
        badc = nwb.el_numeric('bad_channel')
        hil = nwb.el_numeric('hilus_reference') if 'hilus_reference' in nwb.electrodes() else None
        sub = nwb.text('general/subject/subject_id') or a['path'].split('/')[0].replace('sub-', '')
        ses = a['path'].split('/')[-1].replace('.nwb', '')
        col_of = {int(e): j for j, e in enumerate(el)}
        keys = sorted(set(zip(side if side is not None else [''] * len(shank), shank)))
        for sd, sk in keys:
            sel = [i for i in range(len(shank)) if shank[i] == sk and (side is None or side[i] == sd) and i in col_of]
            if len(sel) < 8:
                continue
            ys = np.asarray([ry[i] for i in sel], float)
            rows = []
            for y in np.unique(ys)[::-1]:
                m = [sel[j] for j in np.flatnonzero(ys == y)]
                lab = 'hil' if hil is not None and any(bool(hil[i]) for i in m) else None
                rows.append({'axial_um': float(y), 'ccf': [np.nan] * 3, 'cols': [col_of[i] for i in m],
                             'bad': bool(badc is not None and all(bool(badc[i]) for i in m)), 'landmark': lab})
            uid = '%s_%s%s' % (ses, (sd or '')[:1], sk)
            units.append({'unit': uid, 'source': 'buzsaki_dandi', 'tier': 'D', 'dandiset': did, 'version': ver,
                          'asset_id': a['asset_id'], 'path': a['path'], 'series': lfp, 'fs': fs, 'n_samples': n,
                          'awake': wake, 'state_source': src, 'geometry': geom, 'rows': rows,
                          'subject': 'buzsaki/%s' % sub,
                          'dedupe': 'buzsaki/%s/%s/%s' % (sub, ses, uid), 'session': ses, 'probe': 'shank %s' % sk,
                          'probe_model': 'silicon (Buzsaki lab)', 'label_kind': 'region', 'region': CLAIM[did],
                          'error_um': 300.0, 'precision': 'About (paper target + landmark)',
                          'state': 'awake epochs from the lab scoring', 'include': True, 'flags': []})
    except Exception as ex:  # noqa: BLE001
        log('PLAN FAILED', did, a['path'], type(ex).__name__, ex)
    finally:
        nwb.close()
    return units


def plan_buzsaki_dandi():
    units = []
    for did in ('000003', '000552', '000568'):
        ver = dandi_version(did)
        assets = [a for a in dandi_assets(did, ver) if a['path'].endswith('.nwb')]
        with ThreadPoolExecutor(8) as ex:
            parts = list(ex.map(lambda a: _plan_buzsaki_file(did, ver, a), assets))
        got = [u for p in parts for u in p]
        log('planned', did, len(assets), 'files ->', len(got), 'shank units')
        units += got
    return units


class ColsReader:
    """Rows (lists of columns) from one 2-D NWB array; awake ranges given by the unit."""

    def __init__(self, unit):
        self.unit = unit
        self.nwb = NWB(asset_url(unit['asset_id']))
        g = self.nwb.h[unit['series']]
        self.d = g['data']
        # some files declare 'volts' but store raw counts (001260: int16, conversion 1.0, median 9 counts)
        self.conv = float(unit.get('volts_per_unit') or to_volts(self.d))
        self.fs = float(unit['fs'])
        self.n_samples = int(self.d.shape[0])
        self.rows = [dict(r) for r in unit['rows']]
        for r in self.rows:
            if r.get('landmark') == 'hil':
                r['label'] = 'hil'
        self.awake = [tuple(x) for x in unit.get('awake') or [(0, self.n_samples)]]
        allc = sorted({c for r in self.rows for c in r['cols']})
        self.lo, self.hi = allc[0], allc[-1] + 1
        self.has_fast = False
        self.info = {k: unit.get(k) for k in ('dandiset', 'version', 'asset_id', 'path', 'series')}

    @property
    def bytes_read(self):
        return self.nwb.n_bytes

    def read(self, s0, s1):
        X = np.asarray(self.d[int(s0):int(s1), self.lo:self.hi], np.float64)
        return (np.stack([X[:, [c - self.lo for c in r['cols']]].mean(axis=1) for r in self.rows], 0)
                * self.conv).astype(np.float32)

    def close(self):
        self.nwb.close()


# ------------------------------------------------------------------ Steinmetz 2019 (VACC temp copy)
RAWV = os.environ.get('SEXTON_RAWV') or '/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/Sexton Data/raw'


def plan_steinmetz():
    import pandas as pd
    s = pd.read_parquet(os.path.join(cfg.CAT, 'sites.parquet'),
                        columns=['dataset', 'subject', 'session', 'insertion', 'channel', 'ap', 'dv', 'lr', 'axial_um',
                                 'atlas_acronym', 'in_hpf'])
    s = s[s.dataset == 'steinmetz']
    units = []
    for ins, g in s.groupby('insertion'):
        if g.in_hpf.sum() < 10:
            continue
        ses, pi = ins.rsplit('_probe', 1)
        ext = os.path.join(RAWV, 'steinmetz2019', 'extracted', ses)
        units.append({'unit': ins, 'source': 'steinmetz', 'tier': 'C', 'session': ses, 'probe_index': int(pi),
                      'ext': ext, 'lfp_dir': os.path.join(RAWV, 'steinmetz2019', 'lfp', ses),
                      'subject': 'steinmetz/' + ses.split('_')[0], 'dedupe': 'steinmetz/' + ins, 'probe': 'probe' + pi,
                      'probe_model': 'Neuropixels 3A', 'label_kind': 'ccf', 'error_um': 88.7, 'precision': 'Absolute',
                      'state': 'awake head-fixed task + passive', 'include': True, 'flags': []})
    log('planned steinmetz', len(units), 'probes')
    return units


class SteinmetzReader:
    def __init__(self, unit):
        import pandas as pd
        ext = unit['ext']
        pi = unit['probe_index']
        probe = np.load(os.path.join(ext, 'channels.probe.npy')).ravel().astype(int)
        rawrow = np.load(os.path.join(ext, 'channels.rawRow.npy')).ravel().astype(int)
        pos = np.load(os.path.join(ext, 'channels.sitePositions.npy'))
        loc = pd.read_csv(os.path.join(ext, 'channels.brainLocation.tsv'), sep='\t')
        raw = pd.read_csv(os.path.join(ext, 'probes.rawFilename.tsv'), sep='\t')['rawFilename'].tolist()
        fn = raw[pi].replace('.imec.ap_CAR.bin', '.imec.lf.bin').replace('.imec.ap.bin', '.imec.lf.bin')
        self.path = os.path.join(unit['lfp_dir'], fn)
        self.remote = None
        if not os.path.exists(self.path):
            # v1 downloaded the LF band only for the probes it needed (21 of 50). The rest are read straight
            # out of the session's LFP tar on figshare (article 9727895) by byte range: the tar's headers give
            # the member's offset, and the member is a flat int16 file (385 channels, 2.5 kHz).
            self.remote = _steinmetz_remote(unit['session'], fn)
        m = np.flatnonzero(probe == pi)
        ys = pos[m, 1].astype(float)
        ccf = loc[['ccf_ap', 'ccf_dv', 'ccf_lr']].to_numpy(float)[m]
        acr = loc['allen_ontology'].astype(str).to_numpy()[m] if 'allen_ontology' in loc else np.array([''] * len(m))
        hpf = np.array([_is_hpf(x) for x in acr])
        if hpf.sum() >= 5:
            lo, hi = ys[hpf].min() - cfg.MARGIN_UM, ys[hpf].max() + cfg.MARGIN_UM
        else:
            lo, hi = ys.min(), ys.max()
        keep = (ys >= lo) & (ys <= hi)
        self.rows = []
        for y in np.unique(ys[keep])[::-1]:
            j = np.flatnonzero(keep & (ys == y))
            self.rows.append({'axial_um': float(y), 'ccf': [float(v) for v in np.nanmean(ccf[j], axis=0)],
                              'cols': [int(rawrow[m[i]]) for i in j], 'bad': False})
        self.nch = 385
        self.fs = 2500.0
        if self.remote is None:
            self.n_samples = os.path.getsize(self.path) // (self.nch * 2)
            self.info = {'lfp_file': self.path}
        else:
            hf, off, size = self.remote
            self.n_samples = size // (self.nch * 2)
            self.info = {'lfp_url': hf.url[:200], 'tar_offset': off, 'member': fn}
        e = int(300 * self.fs)
        self.awake = [(e, self.n_samples - e)]
        self.has_fast = False
        self.bytes_read = 0

    def read(self, s0, s1):
        a, b = int(s0) * self.nch * 2, int(s1) * self.nch * 2
        if self.remote is None:
            with open(self.path, 'rb') as fh:
                fh.seek(a)
                b = fh.read(b - a)
        else:
            hf, off, _ = self.remote
            b = hf.read_range(off + a, off + b)
        self.bytes_read += len(b)
        X = np.frombuffer(b, '<i2').reshape(-1, self.nch).astype(np.float32)
        return np.stack([X[:, r['cols']].mean(axis=1) for r in self.rows], 0) * 4.69e-6

    def close(self):
        pass


_STEIN_TARS = {}


def _steinmetz_remote(session, member):
    """(HttpFile on the session's LFP tar, data offset of the member, member size) from figshare."""
    import tarfile
    import requests
    from ..httpfile import HttpError, HttpFile
    if not _STEIN_TARS:
        r = requests.get('https://api.figshare.com/v2/articles/9727895', headers={'User-Agent': cfg.UA}, timeout=60)
        r.raise_for_status()
        for f in r.json()['files']:
            _STEIN_TARS[f['name'].replace('_lfp.tar', '')] = f['download_url']
    url = _STEIN_TARS.get(session)
    if not url:
        raise HttpError('no LFP tar for %s on figshare' % session, 404)
    hf = HttpFile(url, block=64 << 10, max_blocks=8)
    with tarfile.open(fileobj=hf, mode='r:') as t:
        for m in t:
            if m.isfile() and os.path.basename(m.name) == member:
                return HttpFile(url, block=1 << 22), int(m.offset_data), int(m.size)
    raise HttpError('member %s not in the %s tar' % (member, session), 404)


# ------------------------------------------------------------------ PFC map (DANDI 001260)
def _plan_pfcmap_file(did, ver, a):
    units = []
    try:
        nwb = NWB(asset_url(a['asset_id']))
    except Exception as e:  # noqa: BLE001
        log('PLAN FAILED (open)', a['path'], e)
        return units
    try:
        p = 'processing/ecephys/LFP/ElectricalSeries'
        if p not in nwb.h:
            return units
        g = nwb.h[p]
        el = np.asarray(g['electrodes'][()], int)
        fs = float(g['starting_time'].attrs.get('rate')) if 'starting_time' in g else 2500.0
        acr = nwb.el_text('location')
        dv = nwb.el_numeric('DV')
        if dv is None or acr is None:
            return units
        hpf = np.array([_is_hpf(acr[i]) for i in el])
        if hpf.sum() < 10:
            return units
        ax = 5000.0 + np.asarray(dv, float)[el] * 1000.0  # DV in mm below the surface: deeper = smaller
        lo, hi = ax[hpf].min() - cfg.MARGIN_UM, ax[hpf].max() + cfg.MARGIN_UM
        keep = (ax >= lo) & (ax <= hi)
        axr = np.round(ax, 0)
        rows = []
        for y in np.unique(axr[keep])[::-1]:
            j = np.flatnonzero(keep & (axr == y))
            rows.append({'axial_um': float(y), 'ccf': [np.nan] * 3, 'cols': [int(v) for v in j],
                         'acr': str(acr[el[j[0]]]), 'bad': False})
        sub = nwb.text('general/subject/subject_id') or a['path'].split('/')[0]
        ses = a['path'].split('/')[-1].replace('.nwb', '')
        units.append({'unit': ses, 'source': 'pfcmap_001260', 'tier': 'C', 'dandiset': did, 'version': ver,
                      'asset_id': a['asset_id'], 'path': a['path'], 'series': p, 'fs': fs, 'rows': rows,
                      'subject': 'pfcmap/' + sub, 'dedupe': 'pfcmap/' + ses, 'session': ses, 'probe': ses,
                      'probe_model': 'Neuropixels', 'label_kind': 'acronym', 'error_um': 150.0,
                      # int16 counts labelled volts with conversion 1.0: the Neuropixels 1.0 LF-band step
                      'volts_per_unit': 4.6875e-6,
                      'precision': 'Accurate (DiI + SHARP-Track)', 'state': 'awake head-fixed (passive listening)',
                      'include': True, 'flags': []})
    except Exception as ex:  # noqa: BLE001
        log('PLAN FAILED', a['path'], type(ex).__name__, ex)
    finally:
        nwb.close()
    return units


def plan_pfcmap():
    did = '001260'
    ver = dandi_version(did)
    assets = [a for a in dandi_assets(did, ver) if a['path'].endswith('.nwb')]
    with ThreadPoolExecutor(8) as ex:
        parts = list(ex.map(lambda a: _plan_pfcmap_file(did, ver, a), assets))
    units = [u for p in parts for u in p]
    log('planned pfcmap', len(assets), 'files ->', len(units))
    return units


def reader_cols(unit):
    r = ColsReader(unit)
    return r


# ------------------------------------------------------------------ MAP (DANDI 000363): spike band only
MAP_SCAN = os.path.join(cfg.V3, 'scans', 'map_hpc_probes.csv')


def _plan_map_one(row, ver):
    units = []
    try:
        nwb = NWB(asset_url(row['asset_id']))
    except Exception as e:  # noqa: BLE001
        log('PLAN FAILED (open)', row['path'], e)
        return units
    try:
        g = nwb.h['acquisition/' + row['series']]
        el = np.asarray(g['electrodes'][()], int)
        rate = float(g['starting_time'].attrs.get('rate')) if 'starting_time' in g else 30000.0
        n = int(g['data'].shape[0])
        x, y, z = (np.asarray(nwb.el_numeric(c), float)[el] for c in ('x', 'y', 'z'))
        ccf = np.stack([z, y, x], 1)  # MAP: x = left-right, y = dorsal-ventral, z = anterior-posterior
        ry = np.asarray(nwb.el_numeric('rel_y'), float)[el]
        sh = nwb.el_numeric('shank')
        sh = np.asarray(sh, int)[el] if sh is not None else np.zeros(len(el), int)
        lay, sub, reg = (None, None, None)
        from .. import labels as LB
        lay, sub, reg = LB.from_ccf(ccf)
        hip = np.isin(reg, [LB.RI['HIP']])
        for s in np.unique(sh):
            m = sh == s
            if (hip & m).sum() < 10:
                continue
            lo, hi = ry[hip & m].min() - cfg.MARGIN_UM, ry[hip & m].max() + cfg.MARGIN_UM
            keep = m & (ry >= lo) & (ry <= hi)
            rows = []
            for yy in np.unique(ry[keep])[::-1]:
                j = np.flatnonzero(keep & (ry == yy))
                c = ccf[j]
                rows.append({'axial_um': float(yy), 'ccf': [float(v) for v in np.nanmean(c, axis=0)],
                             'cols': [int(v) for v in j], 'bad': False})
            uid = '%s_%s_s%d' % (row['session'], row['series'], int(s))
            units.append({'unit': uid, 'source': 'map_000363', 'tier': 'B', 'dandiset': '000363', 'version': ver,
                          'asset_id': row['asset_id'], 'path': row['path'], 'series': 'acquisition/' + row['series'],
                          'fast_fs': rate, 'n_samples': n, 'rows': rows, 'subject': 'map/' + row['subject'],
                          'dedupe': 'map/%s' % uid, 'session': row['session'], 'probe': row['series'],
                          'probe_model': 'Neuropixels (MAP)', 'label_kind': 'ccf', 'error_um': 100.0,
                          'precision': 'Absolute (light-sheet + ephys landmarks)', 'state': 'awake head-fixed task',
                          'include': True, 'flags': ['spike band only'], 'n_fast': 52})
    except Exception as ex:  # noqa: BLE001
        log('PLAN FAILED', row['path'], type(ex).__name__, ex)
    finally:
        nwb.close()
    return units


def plan_map():
    import pandas as pd
    hp = pd.read_csv(MAP_SCAN)
    files = pd.read_csv(os.path.join(cfg.V3, 'scans', 'map_files.csv'))
    hp = hp.merge(files[['path', 'asset_id']], on='path', how='left')
    hp = hp[hp.series.str.startswith('ElectricalSeries')]
    ver = dandi_version('000363')
    rows = [r for _, r in hp.iterrows()]
    with ThreadPoolExecutor(6) as ex:
        parts = list(ex.map(lambda r: _plan_map_one(r, ver), rows))
    units = [u for p in parts for u in p]
    log('planned map_000363', len(rows), 'probes ->', len(units), 'shank units')
    return units


class MapReader:
    """30 kHz spike-band arrays stored in 30 s x 4-channel chunks: whole chunk-aligned blocks are read
    once and windows are cut from them."""
    lfp_absent = True

    def __init__(self, unit):
        self.unit = unit
        self.nwb = NWB(asset_url(unit['asset_id']))
        g = self.nwb.h[unit['series']]
        self.d = g['data']
        self.conv = to_volts(self.d)
        self.fast_fs = float(unit['fast_fs'])
        self.fast_is_ap = True
        self.has_fast = True
        self.rows = [dict(r) for r in unit['rows']]
        allc = sorted({c for r in self.rows for c in r['cols']})
        self.lo, self.hi = allc[0], allc[-1] + 1
        self.chunk_t = int(self.d.chunks[0]) if self.d.chunks else int(30 * self.fast_fs)
        self.n = int(self.d.shape[0])
        self.fs = 0.0
        self.n_samples = 0
        self.awake = []
        self._blk = None
        self.info = {k: unit.get(k) for k in ('dandiset', 'version', 'asset_id', 'path', 'series')}

    @property
    def bytes_read(self):
        return self.nwb.n_bytes

    def fast_blocks(self, k=4):
        nchunk = self.n // self.chunk_t
        edge = int(np.ceil(300 * self.fast_fs / self.chunk_t))
        idx = np.unique(np.linspace(edge, max(edge, nchunk - edge - 1), k).round().astype(int))
        return [(i * self.chunk_t / self.fast_fs, (i + 1) * self.chunk_t / self.fast_fs) for i in idx]

    def read_fast(self, t0, t1):
        a, b = int(round(t0 * self.fast_fs)), int(round(t1 * self.fast_fs))
        ci = a // self.chunk_t
        if self._blk is None or self._blk[0] != ci or b > self._blk[2]:
            b0 = ci * self.chunk_t
            b1 = min(self.n, max(b, (ci + 1) * self.chunk_t))
            X = np.asarray(self.d[b0:b1, self.lo:self.hi], np.float32)
            self._blk = (ci, b0, b1, X)
        _, b0, _, X = self._blk
        seg = X[max(0, a - b0):b - b0]
        return np.stack([seg[:, [c - self.lo for c in r['cols']]].mean(axis=1) for r in self.rows], 0) * self.conv

    def close(self):
        self.nwb.close()


# ------------------------------------------------------------------ Dvorak et al. 2021 (G-Node GIN copy on temp)
DVORAK_ZIP = os.path.join(RAWV, 'gin_dvorak2021', '10.12751_g-node.o1ho0y.zip')


def plan_dvorak():
    import zipfile
    z = zipfile.ZipFile(DVORAK_ZIP)
    units = []
    for i in z.infolist():
        if not i.filename.endswith('_eeg.mat'):
            continue
        name = os.path.basename(i.filename).replace('_eeg.mat', '')
        units.append({'unit': name, 'source': 'dvorak2021', 'tier': 'D', 'member': i.filename,
                      'subject': 'dvorak/' + (name.split('_')[-4] if name.count('_') >= 4 else name.split('_')[0]),
                      'dedupe': 'dvorak/' + name, 'session': name, 'probe': 'NeuroNexus A1x32 (50 um)',
                      'probe_model': 'A1x32-6mm-50', 'label_kind': 'region', 'region': 'dentate gyrus',
                      'error_um': 100.0, 'precision': 'hilus channel from the readme (channel 24)',
                      'state': 'awake by the LFP/EMG rule (home cage)', 'state_filter': 'lfp_emg',
                      'include': True, 'flags': []})
    log('planned dvorak2021', len(units), 'sessions')
    return units


class DvorakReader:
    """One session's 32-channel LFP (.mat, HDF5) extracted from the zip to scratch, held in memory."""

    def __init__(self, unit):
        import h5py
        import shutil
        import zipfile
        tmp = os.path.join(cfg.TMP, 'dvorak_%s.mat' % unit['unit'])
        with zipfile.ZipFile(DVORAK_ZIP) as z, z.open(unit['member']) as src, open(tmp, 'wb') as dst:
            shutil.copyfileobj(src, dst, 32 << 20)
        try:
            with h5py.File(tmp, 'r') as h:
                X = np.asarray(h['eegData'][()], np.float32)
                fs = float(np.ravel(h['eegFS'][()])[0])
        finally:
            os.remove(tmp)
        if X.shape[0] > X.shape[1]:
            X = X.T
        units_v = 1.0 if np.nanpercentile(np.abs(X), 99) < 0.05 else 1e-6
        self.X = X * units_v
        self.fs = fs
        self.n_samples = self.X.shape[1]
        R = self.X.shape[0]
        self.rows = [{'axial_um': float((R - 1 - j) * 50.0), 'ccf': [np.nan] * 3, 'bad': False,
                      'landmark': 'hil' if j == 23 else None} for j in range(R)]
        self.awake = [(0, self.n_samples)]
        self.state_filter = 'lfp_emg'
        self.has_fast = False
        self.bytes_read = 0
        self.info = {'zip': DVORAK_ZIP, 'member': unit['member'], 'units_guess': 'volts' if units_v == 1.0 else 'uV'}

    def read(self, s0, s1):
        return self.X[:, int(s0):int(s1)]

    def close(self):
        self.X = None


SOURCES = {'buzsaki_dandi': (plan_buzsaki_dandi, reader_cols),
           'dvorak2021': (plan_dvorak, lambda u: DvorakReader(u)),
           'steinmetz': (plan_steinmetz, lambda u: SteinmetzReader(u)),
           'pfcmap_001260': (plan_pfcmap, reader_cols),
           'map_000363': (plan_map, lambda u: MapReader(u))}
