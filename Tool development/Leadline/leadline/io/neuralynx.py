# -*- coding: utf-8 -*-
"""Neuralynx continuous files (.ncs; Cheetah, Pegasus): one file per channel, a 16 KiB text header, then records
of uint64 timestamp, uint32 channel, uint32 rate, uint32 valid samples and 512 int16 samples.

Volts per count = ADBitVolts; with -InputInverted True the sign is flipped (as neo does). The valid samples of
every record are concatenated; timestamp gaps (recording paused) are counted and reported, not filled, so a
recording with pauses is read as if continuous. A folder is read as every CSC<n>.ncs in natural order (CSC1 first).
"""
import glob
import os
import re

import numpy as np

from .base import Recording

HEADER = 16384
_REC = np.dtype([('ts', '<u8'), ('ch', '<u4'), ('fs', '<u4'), ('nv', '<u4'), ('x', '<i2', 512)])


def header(p):
    with open(p, 'rb') as f:
        h = f.read(HEADER).decode('latin-1', errors='replace')
    g = lambda k, d=None: (re.search(r'-%s\s+(\S+)' % k, h) or [None, d])[1]  # noqa: E731
    return {'fs': float(g('SamplingFrequency', '0')), 'bitvolts': float(g('ADBitVolts', '1')),
            'inverted': str(g('InputInverted', 'False')).lower() == 'true', 'name': g('AcqEntName', '')}


class NcsRecording(Recording):
    def __init__(self, files):
        self.files = files
        hs = [header(p) for p in files]
        self.maps = [np.memmap(p, dtype=_REC, mode='r', offset=HEADER) for p in files]
        nrec = min(len(m) for m in self.maps)
        nv = np.asarray(self.maps[0]['nv'][:nrec], np.int64)
        for m in self.maps[1:]:
            if not np.array_equal(np.asarray(m['nv'][:nrec], np.int64), nv):
                raise ValueError('Neuralynx channels disagree on their record lengths: read them separately')
        self.nrec = nrec
        self.nv = nv
        self.cum = np.concatenate([[0], np.cumsum(nv)])
        self.full = bool((nv == 512).all())
        rates = {h['fs'] for h in hs}
        if len(rates) != 1:
            raise ValueError('Neuralynx channels with different rates: %s' % sorted(rates))
        self.fs = rates.pop()
        self.n_samples = int(self.cum[-1])
        self.scale = np.array([h['bitvolts'] * (-1.0 if h['inverted'] else 1.0) for h in hs])
        self.channel_names = [os.path.splitext(os.path.basename(p))[0] for p in files]
        self.kind = 'lf' if self.fs <= 5000 else 'wideband'
        self.fmt = 'neuralynx'
        self.path = os.path.dirname(files[0])
        ts = np.asarray(self.maps[0]['ts'][:nrec], np.float64)
        dt = np.diff(ts)
        expect = nv[:-1] / self.fs * 1e6
        self.meta = {'records': int(nrec), 'partial_records': int((nv != 512).sum()),
                     'gaps_over_1ms': int((np.abs(dt - expect) > 1000).sum()) if len(dt) else 0}

    def read(self, s0, s1, channels=None):
        s0, s1 = self._clip(s0, s1)
        ch = range(len(self.files)) if channels is None else channels
        if s1 <= s0:
            return np.zeros((len(list(ch)), 0))
        r0 = int(np.searchsorted(self.cum, s0, side='right') - 1)
        r1 = int(np.searchsorted(self.cum, s1, side='left'))
        out = []
        for c in ch:
            blk = self.maps[c]['x'][r0:r1]
            if self.full:
                x = np.asarray(blk, np.float64).ravel()
            else:
                x = np.concatenate([np.asarray(b[:n], np.float64) for b, n in zip(blk, self.nv[r0:r1])])
            off = s0 - self.cum[r0]
            out.append(x[off:off + (s1 - s0)] * self.scale[c])
        return np.stack(out)


def open_ncs(path):
    if os.path.isdir(path):
        files = glob.glob(os.path.join(path, '*.ncs')) + glob.glob(os.path.join(path, '*.Ncs'))
        csc = [f for f in files if re.match(r'CSC\d+', os.path.basename(f), re.I)]
        files = csc or files
    else:
        files = [path]
    if not files:
        raise FileNotFoundError('no .ncs files in ' + path)
    files = sorted(set(files), key=lambda f: [int(t) if t.isdigit() else t.lower()
                                              for t in re.split(r'(\d+)', os.path.basename(f))])
    return NcsRecording(files)
