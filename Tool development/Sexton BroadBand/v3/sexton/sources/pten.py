# -*- coding: utf-8 -*-
"""Our 12 PTEN WT baseline recordings (Constitution 2.5): localized only, NEVER trained, tuned or pretrained.

Read on the lab PC from the raw Neuralynx files (CSC1..CSC64 at 30 kHz; the H3 read contact 1 at the top
to 64 at the tip, 20 um apart, as StrataScope and v2 read them), through the app's own reader
(_Jarvis/app/backend/nlx.py, true polarity). The fast streams come from the same wideband files after the
single-pole 300 Hz high-pass, so the PTEN shards can be read in every view, the spike-band one included.
Channels StrataScope skipped are bad rows. The whole recording is awake (user, 2026-12-11).
"""
import json
import os
import sys

import numpy as np

from .. import cfg
from ..util import log

COHORT = os.path.join(cfg.V1, 'pten_ctl_cohort.json')
APP = os.path.normpath(os.path.join(cfg.SB, '..', '..', '_Jarvis', 'app'))
STRATA = os.path.join(APP, 'GUI_logs', '.cache', 'strata')


def _nlx():
    p = os.path.join(APP, 'backend')
    if os.path.exists(os.path.join(p, 'nlx.py')):
        if p not in sys.path:
            sys.path.insert(0, p)
        import nlx  # noqa: E402
        return nlx
    from ..vendor import nlx  # the copy that travels to the VACC
    return nlx


def plan_pten():
    recs = [r for r in json.load(open(COHORT))['recordings'] if r.get('condition') == 'base']
    units = []
    for r in recs:
        mp = os.path.join(STRATA, r['gid'], 'meta.json')
        if not os.path.exists(mp):
            log('no StrataScope metadata for', r['gid'])
            continue
        m = json.load(open(mp))
        path = m['path']
        if not os.path.isdir(path):
            log('raw folder not on this PC:', path)
            continue
        skipped = set(int(s) for s in m.get('skipped') or [])
        rows = [{'axial_um': float((64 - k) * 20.0), 'ccf': [np.nan] * 3, 'csc': 'CSC%d.ncs' % k,
                 'bad': k in skipped} for k in range(1, 65)]
        units.append({'unit': '%s_%s' % (r['mouse'], r['gid']), 'source': 'pten_baselines', 'tier': 'none',
                      'gid': r['gid'], 'mouse': r['mouse'], 'raw_dir': path, 'rows': rows, 'fs': float(m['fs']),
                      'subject': 'pten/' + r['mouse'], 'dedupe': 'pten/' + r['gid'], 'session': r['gid'],
                      'probe': 'H3', 'probe_model': 'Cambridge H3 64 x 20 um', 'label_kind': 'none',
                      'error_um': None, 'precision': None, 'state': 'awake (PTEN project)', 'include': True,
                      'flags': ['pten-baseline', 'never-train'], 'n_fast': 120})
    log('planned pten_baselines', len(units), 'recordings')
    return units


class PtenReader:
    def __init__(self, unit):
        self.unit = unit
        self.nlx = _nlx()
        self.rows = [dict(r) for r in unit['rows']]
        self.paths = [os.path.join(unit['raw_dir'], r['csc']) for r in self.rows]
        self.fs = float(unit['fs'])
        size = os.path.getsize(self.paths[0])
        n_rec = max(0, (size - self.nlx.HEADER_BYTES) // self.nlx.RECORD_DTYPE.itemsize)
        self.n_samples = int(n_rec * self.nlx.SAMPLES_PER_RECORD)
        e = int(60 * self.fs)
        self.awake = [(e, self.n_samples - e)]
        self.has_fast = True
        self.fast_fs = self.fs
        self.fast_is_ap = False
        self.bytes_read = 0
        self.info = {'raw_dir': unit['raw_dir'], 'gid': unit['gid']}

    def _read(self, t0, t1):
        out = []
        n = None
        for r, p in zip(self.rows, self.paths):
            if r['bad'] or not os.path.exists(p):
                out.append(None)
                continue
            x, _, _ = self.nlx.read_ncs_range(p, t0, t1, invert=True)
            out.append(x)
            n = len(x) if n is None else min(n, len(x))
        n = n or 0
        X = np.zeros((len(self.rows), n), np.float32)
        for i, x in enumerate(out):
            if x is not None:
                X[i] = x[:n]
        self.bytes_read += X.nbytes // 2
        return X * 1e-6  # microvolts -> volts

    def read(self, s0, s1):
        return self._read(s0 / self.fs, s1 / self.fs)

    def read_fast(self, t0, t1):
        return self._read(t0, t1)

    def close(self):
        pass


SOURCES = {'pten_baselines': (plan_pten, lambda u: PtenReader(u))}
