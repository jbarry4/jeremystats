# -*- coding: utf-8 -*-
"""IBL probes whose raw files are not on the public database (404 from openalyx): the 250 Hz LFP aggregate.

IBL's compressed aggregate (lf_compressed_v05_a2p5_fine_all.h5, 64 GB on E:, read with lfpack) holds every
Brain Wide Map probe at 250 Hz, common-average referenced and denoised by IBL's codec, two sites per row.
Its Nyquist is 125 Hz, so these shards have no ripple band (the model sees nyquist 125 and the ripple
features are blank, as in v2). Built on the lab PC (the file is local). Only probes marked missing by the
streamed `ibl` source are planned, so no probe enters twice.
"""
import json
import os

import numpy as np

from .. import cfg
from ..util import log

IBL_H5 = os.environ.get('SEXTON_IBL_H5') or r'E:\Sexton Data\raw\ibl\lfp_aggregates\lf_compressed_v05_a2p5_fine_all.h5'
IBL_B = (5739.0, 5400.0, 332.0)  # bregma in CCF: lr, ap, dv


def plan_ibl_agg():
    import h5py
    import pandas as pd
    ibl_units = {json.loads(ln)['unit']: json.loads(ln) for ln in open(os.path.join(cfg.UNITS, 'ibl.jsonl'))}
    st_dir = os.path.join(cfg.STATUS, 'ibl')
    missing = []
    for u in ibl_units:
        p = os.path.join(st_dir, u + '.json')
        if os.path.exists(p) and json.load(open(p)).get('state') == 'missing':
            missing.append(u)
    with h5py.File(IBL_H5, 'r') as f:
        have = set(f.keys())
    units = []
    for pid in missing:
        if pid not in have:
            continue
        u = dict(ibl_units[pid])
        u.update({'unit': pid, 'source': 'ibl_agg', 'h5': IBL_H5, 'fs': 250.0, 'n_fast': 0,
                  'precision': u.get('precision'), 'note': 'IBL 250 Hz aggregate (no ripple band)'})
        units.append(u)
    log('planned ibl_agg', len(units), 'of', len(missing), 'missing IBL probes')
    return units


class AggReader:
    def __init__(self, unit):
        import h5py
        from lfpack import LFPackReader
        pid = unit['unit']
        with h5py.File(unit['h5'], 'r') as f:
            at = f[pid]['00/meta'].attrs
            ml, ap, dv = np.asarray(at['ml']), np.asarray(at['ap']), np.asarray(at['dv'])
        self.sr = LFPackReader(unit['h5'], recording=pid, bin_channels=2)
        y = np.asarray(self.sr.geometry['y'], float)
        nrow = len(y)

        def cb(v):
            v = np.asarray(v, float)
            return v[:2 * nrow].reshape(nrow, 2).mean(axis=1)
        ccf = np.stack([IBL_B[1] - cb(ap) * 1e6, IBL_B[2] - cb(dv) * 1e6, cb(ml) * 1e6 + IBL_B[0]], 1)
        hpf_y = [r['axial_um'] for r in unit['rows']]
        lo, hi = min(hpf_y), max(hpf_y)
        keep = np.flatnonzero((y >= lo) & (y <= hi))
        keep = keep[np.argsort(-y[keep], kind='stable')]
        self.cols = keep
        self.rows = [{'axial_um': float(y[i]), 'ccf': [float(v) for v in ccf[i]], 'bad': False} for i in keep]
        self.fs = 250.0
        self.n_samples = int(self.sr.ns)
        e = int(300 * self.fs)
        self.awake = [(e, self.n_samples - e)]
        self.has_fast = False
        self.bytes_read = 0
        self.info = {'h5': unit['h5'], 'pid': pid}

    def read(self, s0, s1):
        X = np.asarray(self.sr.read(slice(int(s0), int(s1)), sync=False), np.float32) / 2.0  # sum of 2 -> mean
        return X[:, self.cols].T

    def close(self):
        pass


SOURCES = {'ibl_agg': (plan_ibl_agg, lambda u: AggReader(u))}
