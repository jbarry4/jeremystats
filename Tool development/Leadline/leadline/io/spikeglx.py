# -*- coding: utf-8 -*-
"""SpikeGLX (Neuropixels 1.0, 2.0, NHP and other imec probes): <run>_g0_t0.imec0.lf.bin / .ap.bin with .meta.

Volts per count = imAiRangeMax / imMaxInt / gain. Gains come from the imro table (Neuropixels 1.0 style rows
carry AP and LF gains; 2.0 probes have a fixed gain of 80). Geometry, in order of preference: ~snsGeomMap
(shank:x:z:used per channel, z = distance from the probe tip), ~snsShankMap (shank:col:row:used), then the probe
type's standard layout from the imro electrode numbers. The sync channel (the last saved channel) is dropped.
Only the common case of every neural channel saved is fully supported; with a channel subset the geometry is read
from the subset's own entries and a warning is kept.
"""
import os
import re

import numpy as np

from .base import ArrayRecording
from ..probes.geometry import Probe

NP2_TYPES = {21, 24, 2003, 2004, 2013, 2014, 2020, 2021}


def read_meta(path):
    meta = {}
    with open(path, encoding='utf-8', errors='replace') as f:
        for line in f:
            if '=' in line:
                k, v = line.rstrip('\n').split('=', 1)
                meta[k.lstrip('~')] = v
    return meta


def _entries(s):
    return re.findall(r'\(([^()]*)\)', s or '')


def _probe_type(meta):
    try:
        return int(meta.get('imDatPrb_type', '0'))
    except ValueError:
        return 0


def _gains(meta, n_neural, band):
    t = _probe_type(meta)
    if t in NP2_TYPES:
        return np.full(n_neural, 80.0)
    rows = _entries(meta.get('imroTbl'))[1:]
    g = []
    for r in rows:
        p = r.split()
        if len(p) >= 5:
            g.append(float(p[3] if band == 'ap' else p[4]))
    if len(g) >= n_neural:
        return np.array(g[:n_neural])
    return np.full(n_neural, 500.0 if band == 'ap' else 250.0)


def _max_int(meta):
    if 'imMaxInt' in meta:
        return float(meta['imMaxInt'])
    return 8192.0 if _probe_type(meta) in NP2_TYPES else 512.0


def geometry(meta, n_neural, name='SpikeGLX probe'):
    """Probe of the saved neural channels (channel i = column i of the file)."""
    t = _probe_type(meta)
    gm = _entries(meta.get('snsGeomMap'))
    if len(gm) >= n_neural + 1:
        ent = [e.split(':') for e in gm[1:n_neural + 1]]
        shank = [int(e[0]) for e in ent]
        x = [float(e[1]) for e in ent]
        y = [float(e[2]) for e in ent]
        head = gm[0].split(',')
        if len(head) >= 4:
            try:
                x = [xi + int(s) * float(head[2]) for xi, s in zip(x, shank)]
            except ValueError:
                pass
        return Probe(x, y, shank, list(range(n_neural)), name='%s (snsGeomMap, %s)' % (name, head[0]))
    sm = _entries(meta.get('snsShankMap'))
    if len(sm) >= n_neural + 1:
        ent = [e.split(':') for e in sm[1:n_neural + 1]]
        pitch = 15.0 if t in NP2_TYPES else 20.0
        colp = 32.0 if t in NP2_TYPES else 16.0
        shank = [int(e[0]) for e in ent]
        x = [int(e[1]) * colp + int(e[0]) * 250.0 for e in ent]
        y = [int(e[2]) * pitch for e in ent]
        return Probe(x, y, shank, list(range(n_neural)), name='%s (snsShankMap, type %d)' % (name, t))
    # standard layout from the imro electrode numbers
    rows = [r.split() for r in _entries(meta.get('imroTbl'))[1:n_neural + 1]]
    x, y, shank = [], [], []
    for i, p in enumerate(rows):
        if t in NP2_TYPES and t in (24, 2013, 2014):          # 4-shank: chan shank bank ref electrode
            sh, e = int(p[1]), int(p[4])
        elif t in NP2_TYPES:                                  # 1-shank: chan bankmask ref electrode
            sh, e = 0, int(p[3])
        else:                                                 # 1.0: chan bank ref apgain lfgain hipass
            sh, e = 0, int(p[1]) * 384 + int(p[0])
        if t in NP2_TYPES:
            x.append(sh * 250.0 + (27.0 if e % 2 == 0 else 59.0))
            y.append(15.0 * (e // 2))
        else:
            x.append([43.0, 11.0, 59.0, 27.0][e % 4])
            y.append(20.0 * (e // 2))
        shank.append(sh)
    if len(rows) < n_neural:
        return None
    return Probe(x, y, shank, list(range(n_neural)), name='%s (imro layout, type %d)' % (name, t))


def _counts(meta):
    c = [int(v) for v in meta.get('snsApLfSy', '0,0,0').split(',')]
    return c  # ap, lf, sync channel counts saved


def open_bin(bin_path, meta=None):
    meta = meta or read_meta(os.path.splitext(bin_path)[0] + '.meta')
    n_saved = int(meta['nSavedChans'])
    fs = float(meta.get('imSampRate') or meta.get('niSampRate'))
    band = 'lf' if '.lf.' in os.path.basename(bin_path) else 'ap'
    ap_n, lf_n, sy_n = _counts(meta)
    n_neural = (lf_n if band == 'lf' else ap_n) or (n_saved - sy_n)
    size = os.path.getsize(bin_path)
    n = size // (2 * n_saved)
    X = np.memmap(bin_path, dtype='<i2', mode='r', shape=(n, n_saved))
    scale = float(meta['imAiRangeMax']) / _max_int(meta) / _gains(meta, n_neural, band)
    probe = geometry(meta, n_neural, name=meta.get('imDatPrb_pn') or 'Neuropixels')
    rec = ArrayRecording(X[:, :n_neural], fs, scale, ['ch%d' % i for i in range(n_neural)],
                         kind='lf' if band == 'lf' else 'wideband', fmt='spikeglx', path=bin_path, probe=probe,
                         time_major=True, meta={'imDatPrb_type': _probe_type(meta),
                                                'subset': meta.get('snsSaveChanSubset', 'all')})
    if meta.get('snsSaveChanSubset', 'all') not in ('all', '0:%d' % (n_saved - 1)):
        rec.meta['warning'] = 'channel subset saved: check the geometry against the probe'
    return rec


def open_spikeglx(path):
    """path: an .lf.bin / .ap.bin / .meta file or a folder holding them. The LF stream is the main stream when it
    exists (Neuropixels 1.0); the AP stream is attached as the fast stream. Neuropixels 2.0 saves only a
    wideband AP stream: it is then the main stream (Leadline derives the LF band from it)."""
    if os.path.isdir(path):
        bins = sorted(f for f in os.listdir(path) if f.endswith('.bin') and '.imec' in f)
        if not bins:
            raise FileNotFoundError('no SpikeGLX imec .bin in ' + path)
        probes = sorted({re.sub(r'\.(ap|lf)\.bin$', '', b) for b in bins})
        if len(probes) > 1:
            raise ValueError('several probes in %s: pass one .bin (%s)' % (path, ', '.join(probes)))
        stem = os.path.join(path, probes[0])
    else:
        stem = re.sub(r'\.(ap|lf)\.(bin|meta)$', '', path)
    lf, ap = stem + '.lf.bin', stem + '.ap.bin'
    if os.path.exists(lf):
        rec = open_bin(lf)
        if os.path.exists(ap):
            rec.fast = open_bin(ap)
        return rec
    if os.path.exists(ap):
        return open_bin(ap)
    raise FileNotFoundError('no %s.lf.bin or .ap.bin' % stem)
