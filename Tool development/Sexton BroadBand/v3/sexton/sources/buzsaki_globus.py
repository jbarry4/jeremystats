# -*- coding: utf-8 -*-
"""Buzsaki Lab databank sessions (Globus guest collection, read anonymously over HTTPS).

Mouse sessions found by tools/buzsaki_inventory.py (v3/scans/buzsaki_sessions.jsonl) whose folder holds an
LFP file (.lfp or .eeg, int16 interleaved, 1,250 Hz) and a session.mat. Folders already on DANDI are
skipped (SenzaiY = 000003, HuszarR = 000552, ValeroM = 000568), so no recording enters twice.
Plan and build run on the VACC: from there the server gives about 6 MB/s (2026-12-14), from the lab PC
about 11 KB/s.
  rows      shank by shank from the session's electrode groups (Neuroscope order: top of the shank first;
            20 um apart unless chanCoords gives the positions)
  awake     SleepState.states.mat ints.WAKEstate (the lab's own scoring); no scoring, no unit
  labels    session.brainRegions: names with a layer (CA1so/sp/sr/slm, CA3sp...) become author labels
            (the lab's calls, mostly from LFP signatures; label_weight 0.6), other names are region names
"""
import io
import json
import os

import numpy as np

from .. import cfg
from ..httpfile import HttpError, HttpFile
from ..util import log

HTTPS = 'https://g-37a367.d7cfca.08cc.data.globus.org'
INV = os.path.join(cfg.V3, 'scans', 'buzsaki_sessions.jsonl')
ON_DANDI = {'SenzaiY', 'HuszarR', 'ValeroM'}
LAYER_NAMES = {'ca1so': 'ca1so', 'ca1sp': 'ca1sp', 'ca1sr': 'ca1sr', 'ca1slm': 'ca1slm', 'ca1slm_': 'ca1slm',
               'ca3sp': 'ca3', 'ca3so': 'ca3', 'ca3sr': 'ca3', 'ca2': 'ca2', 'dgmo': 'ml_up', 'dgsg': 'gcl',
               'dggc': 'gcl', 'dghil': 'hil', 'hilus': 'hil'}


def _get(url):
    f = HttpFile(url)
    return f.read_range(0, f.size)


def _loadmat(b):
    import scipy.io as sio
    try:
        return sio.loadmat(io.BytesIO(b), squeeze_me=True, struct_as_record=False)
    except NotImplementedError:  # v7.3: HDF5
        import h5py
        return {'_h5': h5py.File(io.BytesIO(b), 'r')}


def _session_info(folder, files):
    base = folder.rstrip('/').split('/')[-1]
    sm = [k for k in files if k.endswith('.session.mat')]
    if not sm:
        return None
    m = _loadmat(_get(HTTPS + folder + '/' + sm[0]))
    if '_h5' in m:
        return None  # rare; left out rather than guessed
    s = m['session']
    ex = s.extracellular
    nch = int(ex.nChannels)
    sr = float(getattr(ex, 'srLfp', 1250) or 1250)
    groups = []
    eg = getattr(ex, 'electrodeGroups', None)
    ch = getattr(eg, 'channels', None) if eg is not None else None
    if ch is None:
        return None
    for g in np.atleast_1d(ch):
        groups.append([int(c) - 1 for c in np.atleast_1d(g)])  # MATLAB 1-based
    regions = {}
    br = getattr(s, 'brainRegions', None)
    if br is not None and hasattr(br, '_fieldnames'):
        for k in br._fieldnames:
            v = getattr(br, k)
            c = getattr(v, 'channels', None)
            if c is not None:
                for x in np.atleast_1d(c):
                    regions[int(x) - 1] = k
    an = getattr(s, 'animal', None)
    animal = str(getattr(an, 'name', '') or base.split('_')[0])
    lfp = [k for k in files if k.endswith('.lfp')] or [k for k in files if k.endswith('.eeg')]
    st = [k for k in files if 'SleepState.states' in k]
    return {'base': base, 'nch': nch, 'sr': sr, 'groups': groups, 'regions': regions, 'animal': animal,
            'lfp': folder + '/' + lfp[0], 'states': folder + '/' + st[0] if st else None}


def _wake(states_path, sr):
    if not states_path:
        return []
    m = _loadmat(_get(HTTPS + states_path))
    if '_h5' in m:
        return []
    ss = m.get('SleepState')
    ints = getattr(ss, 'ints', None)
    if ints is None:
        return []
    out = []
    for k in ('WAKEstate', 'QWAKEstate'):
        v = getattr(ints, k, None) if hasattr(ints, '_fieldnames') and k in ints._fieldnames else None
        if v is None:
            continue
        v = np.atleast_2d(np.asarray(v, float))
        for a, b in v:
            if b - a >= 10:
                out.append((int(a * sr), int(b * sr)))
    return sorted(out)


def plan_buzsaki_globus():
    from concurrent.futures import ThreadPoolExecutor
    S = [json.loads(ln) for ln in open(INV, encoding='utf-8')]
    keep = [s for s in S if s['investigator'] not in ON_DANDI and
            any(w in str((s.get('meta') or {}).get('species', '')).lower() for w in ('mouse', 'mice', 'mus'))]
    with ThreadPoolExecutor(8) as ex:
        parts = list(ex.map(_plan_one_session, keep))
    units = [u for p in parts for u in p]
    log('planned buzsaki_globus', len(keep), 'sessions ->', len(units), 'shank units')
    return units


def _plan_one_session(s):
    units = []
    for _ in range(1):
        try:
            info = _session_info(s['folder'], s['files'])
            if info is None:
                continue
            wake = _wake(info['states'], info['sr'])
            if not wake:
                log('no wake scoring', s['folder'])
                continue
            for gi, chans in enumerate(info['groups']):
                if len(chans) < 8:
                    continue
                rows = []
                n = len(chans)
                for j, c in enumerate(chans):
                    nm = info['regions'].get(c, '')
                    key = nm.lower().replace('_', '').replace('-', '')
                    lab = LAYER_NAMES.get(key)
                    rows.append({'axial_um': float((n - 1 - j) * 20.0), 'ccf': [np.nan] * 3, 'cols': [int(c)],
                                 'label': lab, 'region': nm if not lab else '', 'bad': False})
                has_lab = any(r['label'] for r in rows)
                uid = '%s_g%d' % (info['base'], gi + 1)
                units.append({'unit': uid, 'source': 'buzsaki_globus', 'tier': 'A' if has_lab else 'D',
                              'label_weight': 0.6 if has_lab else 0.0, 'lfp_url': HTTPS + info['lfp'],
                              'nch': info['nch'], 'fs': info['sr'], 'awake': wake, 'rows': rows,
                              'subject': 'buzsaki/%s' % info['animal'], 'dedupe': 'buzsaki_globus/' + uid,
                              'session': info['base'], 'probe': 'group %d' % (gi + 1),
                              'investigator': s['investigator'], 'probe_model': 'silicon (Buzsaki lab)',
                              'label_kind': 'author' if has_lab else 'region', 'label_scheme': 'buzsaki',
                              'error_um': 80.0, 'precision': 'lab channel calls (mostly LFP signatures)',
                              'state': 'awake (lab scoring)', 'include': True, 'flags': []})
        except Exception as e:  # noqa: BLE001
            log('PLAN FAILED', s['folder'], type(e).__name__, e)
    return units


class LfpFileReader:
    """A Neuroscope .lfp (int16, nch interleaved) over HTTPS; volts from 0.195 uV per count (Intan)."""

    def __init__(self, unit, bit_v=0.195e-6):
        self.unit = unit
        self.f = HttpFile(unit['lfp_url'], block=1 << 22)
        self.nch = int(unit['nch'])
        self.fs = float(unit['fs'])
        self.n_samples = self.f.size // (2 * self.nch)
        self.rows = [dict(r) for r in unit['rows']]
        self.awake = [tuple(x) for x in unit['awake']]
        self.has_fast = False
        self.bit_v = bit_v
        self.info = {'lfp_url': unit['lfp_url'], 'bit_volts': bit_v}

    @property
    def bytes_read(self):
        return self.f.n_bytes

    def read(self, s0, s1):
        s1 = min(int(s1), self.n_samples)
        b = self.f.read_range(int(s0) * 2 * self.nch, s1 * 2 * self.nch)
        X = np.frombuffer(b, '<i2').reshape(-1, self.nch).astype(np.float32)
        return np.stack([X[:, r['cols']].mean(axis=1) for r in self.rows], 0) * self.bit_v

    def close(self):
        pass


SOURCES = {'buzsaki_globus': (plan_buzsaki_globus, lambda u: LfpFileReader(u))}
