# -*- coding: utf-8 -*-
"""Whole-probe unit specs and streaming readers for Sexton Global.

A unit is one shank of one probe insertion. Its spec lists every row of contacts (dorsal first) with the
atlas label of each row, so the whole shank is read, not the hippocampal window v3 cut. The readers are v3's
(imported, unchanged) wherever their behavior is right for whole probes; two are replaced here:
  * Allen Visual Coding raw: lfp_band.dat stores each block of 24 channels as its 12 even channels then its
    12 odd channels (found in v5, vcraw_chan5.py). Columns are mapped with col_of(); the spike band order is
    tested on every probe from its silent reference columns (3a references 36, 75, ... under identity).
  * Steinmetz 2019: v3's reader keeps only the hippocampal stretch; here every row is kept.

Plans (lists of unit specs) are written to <store>/catalog/plan_<source>.jsonl by plan.py.
"""
import json
import os

import numpy as np

from . import cfg

cfg.use_v3()

REFS_3A = [36, 75, 112, 151, 188, 227, 264, 303, 340, 379]


def col_of(p):
    """File column of probe channel p in a Visual Coding raw lfp_band.dat (v5 vcraw_chan5.py)."""
    p = np.asarray(p, int)
    b, q = p // 24, p % 24
    return 24 * b + np.where(q % 2 == 0, q // 2, 12 + (q - 1) // 2)


def rows_from_sites(axial, ccf, atlas, cols, extra=None):
    """Group contacts into rows by height on the shank (dorsal first)."""
    axial = np.asarray(axial, float)
    ok = np.isfinite(axial)
    rows = []
    for y in np.unique(axial[ok])[::-1]:
        m = np.flatnonzero(ok & (axial == y))
        c = np.asarray(ccf, float)[m]
        c = np.nanmean(c, axis=0) if np.isfinite(c).any() else np.full(3, np.nan)
        a = np.asarray(atlas)[m]
        a = a[a >= 0] if np.issubdtype(np.asarray(a).dtype, np.number) else a
        vals, cnt = np.unique(a, return_counts=True) if len(a) else (np.array([-1]), np.array([1]))
        r = {'axial_um': float(y), 'ccf': [float(v) for v in c], 'cols': [int(cols[i]) for i in m],
             'atlas_id': int(vals[np.argmax(cnt)]), 'n_ch': int(len(m)), 'bad': False}
        if extra:
            for k, v in extra.items():
                r[k] = [v[i] for i in m]
        rows.append(r)
    return rows


# ---------------------------------------------------------------- readers
class VCRawReader:
    """Allen Visual Coding raw flat binaries (int16, 384 channels): LFP 2.5 kHz, spike band 30 kHz."""

    def __init__(self, unit):
        from sexton.httpfile import HttpFile
        self.unit = unit
        self.nch = 384
        self.bit_v = 0.195e-6
        self.lf = HttpFile(unit['lfp_url'], block=1 << 22)
        self.fs = 2500.0
        self.n_samples = self.lf.size // (2 * self.nch)
        self.rows = [dict(r) for r in unit['rows']]
        self.has_fast = bool(unit.get('ap_url'))
        self.fast_fs = 30000.0
        self._ap = None
        self._ap_order = None
        self.info = {'lfp_url': unit['lfp_url'], 'ap_url': unit.get('ap_url'), 'lfp_order': 'blocks of 24 (v5)'}

    @property
    def bytes_read(self):
        return self.lf.n_bytes + (self._ap.n_bytes if self._ap is not None else 0)

    def read(self, s0, s1):
        b = self.lf.read_range(int(s0) * 2 * self.nch, int(s1) * 2 * self.nch)
        X = np.frombuffer(b, '<i2').reshape(-1, self.nch).astype(np.float32)
        return np.stack([X[:, col_of(r['channels'])].mean(axis=1) for r in self.rows], 0) * self.bit_v

    def read_fast(self, t0, t1):
        from sexton.httpfile import HttpFile
        if self._ap is None:
            self._ap = HttpFile(self.unit['ap_url'], block=1 << 22)
            self.fast_n = self._ap.size // (2 * self.nch)
        a = max(0, int(round(t0 * self.fast_fs)))
        b = min(self.fast_n, int(round(t1 * self.fast_fs)))
        X = np.frombuffer(self._ap.read_range(a * 2 * self.nch, b * 2 * self.nch), '<i2')
        X = X.reshape(-1, self.nch).astype(np.float32)
        if self._ap_order is None:
            # which order does the spike band use? physical neighbours (same column one row away, and the row
            # partner) correlate in the spike band only under the right map. Measured 2026-12-24 on 3 probes:
            # identity 0.33-0.46, blocks 0.18-0.25, so the spike band is stored in channel order.
            from scipy import signal as _s
            sos = _s.butter(3, [300.0, 6000.0], btype='band', fs=self.fast_fs, output='sos')
            Y = _s.sosfiltfilt(sos, X - X.mean(0), axis=0)
            Z = (Y - Y.mean(0)) / np.maximum(Y.std(0), 1e-9)
            C = (Z.T @ Z) / len(Z)

            def sc(cm):
                return float(np.nanmean([C[cm(p), cm(q)] for p in range(382) for q in (p + 2, p ^ 1) if q < 384]))
            ident, inter = sc(lambda p: p), sc(lambda p: int(col_of(p)))
            self._ap_order = 'blocks' if inter > ident else 'identity'
            self.info['ap_order'] = self._ap_order
            self.info['ap_order_corr'] = {'identity': round(ident, 3), 'blocks': round(inter, 3)}
        cmap = (lambda ch: col_of(ch)) if self._ap_order == 'blocks' else (lambda ch: np.asarray(ch, int))
        return np.stack([X[:, cmap(r['channels'])].mean(axis=1) for r in self.rows], 0) * self.bit_v

    def close(self):
        pass


class SteinmetzFullReader:
    """Steinmetz et al. 2019 LFP band (2.5 kHz, 385 channels): the copy on VACC temp or the figshare tar."""

    def __init__(self, unit):
        from sexton.sources.other import _steinmetz_remote
        self.unit = unit
        self.nch = 385
        self.fs = 2500.0
        self.rows = [dict(r) for r in unit['rows']]
        self.path = unit['lfp_path']
        self.remote = None
        if not os.path.exists(self.path):
            self.remote = _steinmetz_remote(unit['session'], os.path.basename(self.path))
        if self.remote is None:
            self.n_samples = os.path.getsize(self.path) // (self.nch * 2)
            self.info = {'lfp_file': self.path}
        else:
            hf, off, size = self.remote
            self.n_samples = size // (self.nch * 2)
            self.info = {'lfp_url': hf.url[:200], 'tar_offset': off}
        self.has_fast = False
        self.bytes_read = 0

    def read(self, s0, s1):
        a, b = int(s0) * self.nch * 2, int(s1) * self.nch * 2
        if self.remote is None:
            with open(self.path, 'rb') as fh:
                fh.seek(a)
                buf = fh.read(b - a)
        else:
            hf, off, _ = self.remote
            buf = hf.read_range(off + a, off + b)
        self.bytes_read += len(buf)
        X = np.frombuffer(buf, '<i2').reshape(-1, self.nch).astype(np.float32)
        return np.stack([X[:, r['cols']].mean(axis=1) for r in self.rows], 0) * 4.69e-6

    def close(self):
        pass


def open_reader(unit):
    src = unit['source']
    if src == 'ibl':
        from sexton.sources.ibl import IBLReader
        return IBLReader(unit)
    if src == 'allen_vc':
        try:
            return VCRawReader(unit)
        except Exception as e:  # noqa: BLE001
            if getattr(e, 'status', None) != 404:
                raise
            # no raw folder: the NWB LFP (every 4th channel, 1,250 Hz), mapped by channel number
            from sexton.nwb import NWB
            from sexton.sources.allen import VC_NWB, _vbn_from_open
            url = VC_NWB % (unit['session'], unit['probe'])
            u = dict(unit, url=url, url_note='raw-data 404; ecephys-cache NWB LFP')
            r = _vbn_from_open(u, NWB(url))
            r.has_fast = False
            return r
    if src == 'allen_vbn':
        from sexton.sources.allen import reader_vbn
        r = reader_vbn(unit)
        r.has_fast = False
        return r
    if src in ('openscope', 'shield', 'pfcmap', 'dandi_ccf'):
        from sexton.sources.allen import NWBProbeReader
        r = NWBProbeReader(unit)
        if unit.get('volts_per_unit'):
            r.conv = float(unit['volts_per_unit'])
        r.has_fast = False
        return r
    if src == 'steinmetz':
        return SteinmetzFullReader(unit)
    raise KeyError('no reader for source %s' % src)


def load_plan(source):
    p = os.path.join(cfg.CATALOG, 'plan_%s.jsonl' % source)
    with open(p) as f:
        return [json.loads(ln) for ln in f if ln.strip()]
