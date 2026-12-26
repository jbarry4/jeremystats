# -*- coding: utf-8 -*-
"""Probe configurations: built-in layouts, configuration files, and the geometry a recording file carries.

resolve(spec, recording, channel_order) returns a Probe whose channels index the recording's channels:
  None                      the geometry in the recording file (SpikeGLX, Open Ephys Neuropixels, NWB rel_x/rel_y)
  a catalog name            neuropixels-1.0, neuropixels-2.0-1shank, neuropixels-2.0-4shank, cambridge-h3,
                            neuronexus-a1x32-50, ... or linear:N:PITCH[:SHANKS:SPACING]
  a file                    probeinterface .json, Kilosort chanMap .mat, SpikeGLX .meta, Open Ephys settings.xml,
                            .csv (channel,x,y[,shank]) or a Leadline .json ({"x","y","shank","channel"})
  pi:<manufacturer>/<model> probeinterface's online library (needs probeinterface and a network connection)
"""
import csv
import json
import os

import numpy as np

from . import catalog
from .geometry import Probe

__all__ = ['Probe', 'resolve', 'load_file', 'catalog']


def _probeinterface_json(d):
    probes = d['probes'] if 'probes' in d else [d]
    x, y, sh, ch = [], [], [], []
    for k, p in enumerate(probes):
        pos = np.asarray(p['contact_positions'], float)
        dev = p.get('device_channel_indices')
        dev = np.arange(len(pos)) if dev is None else np.asarray(dev, int)
        sids = p.get('shank_ids')
        sids = [str(k)] * len(pos) if not sids or all(s in ('', None) for s in sids) else \
            ['%d:%s' % (k, s) for s in sids]
        for i in range(len(pos)):
            if dev[i] < 0:
                continue                       # not connected
            x.append(pos[i, 0])
            y.append(pos[i, 1])
            sh.append(sids[i])
            ch.append(int(dev[i]))
    us = sorted(set(sh))
    return Probe(x, y, [us.index(s) for s in sh], ch, 'probeinterface file')


def _chanmap_mat(path):
    try:
        from scipy.io import loadmat
        m = loadmat(path, squeeze_me=True)
    except NotImplementedError:                # MATLAB v7.3 = HDF5
        import h5py
        f = h5py.File(path, 'r')
        m = {k: np.asarray(f[k]).squeeze() for k in f.keys()}
    if 'chanMap0ind' in m:
        ch = np.asarray(m['chanMap0ind'], int)
    else:
        ch = np.asarray(m['chanMap'], int) - 1
    x = np.asarray(m['xcoords'], float)
    y = np.asarray(m['ycoords'], float)
    k = np.asarray(m.get('kcoords', np.ones(len(x))), float)
    conn = np.asarray(m.get('connected', np.ones(len(x))), bool)
    us = sorted(set(k[conn].tolist()))
    return Probe(x[conn], y[conn], [us.index(v) for v in k[conn]], ch[conn], 'Kilosort channel map')


def _csv(path):
    with open(path, encoding='utf-8-sig') as fh:
        rows = list(csv.DictReader(fh))
    key = {k.lower().strip(): k for k in rows[0]}
    g = lambda r, *names, d=None: next((r[key[n]] for n in names if n in key), d)  # noqa: E731
    ch = [int(g(r, 'channel', 'chan', 'ch')) for r in rows]
    x = [float(g(r, 'x', 'x_um', d=0.0)) for r in rows]
    y = [float(g(r, 'y', 'y_um', 'height', 'z')) for r in rows]
    sh = [int(float(g(r, 'shank', 'shank_id', d=0))) for r in rows]
    return Probe(x, y, sh, ch, 'CSV probe file')


def load_file(path):
    low = path.lower()
    if low.endswith('.mat'):
        return _chanmap_mat(path)
    if low.endswith('.csv'):
        return _csv(path)
    if low.endswith('.meta'):
        from ..io.spikeglx import geometry, read_meta
        meta = read_meta(path)
        ap, lf, sy = [int(v) for v in meta.get('snsApLfSy', '0,0,0').split(',')]
        p = geometry(meta, (lf or ap) or int(meta['nSavedChans']) - sy)
        if p is None:
            raise ValueError('no geometry in ' + path)
        return p
    if low.endswith('.xml'):
        from ..io.openephys import _settings_probe
        p = _settings_probe(os.path.abspath(path))
        if p is None:
            raise ValueError('no Neuropixels probe in ' + path)
        return p
    if low.endswith('.json'):
        with open(path, encoding='utf-8') as fh:
            d = json.load(fh)
        if 'specification' in d or 'probes' in d or 'contact_positions' in d:
            return _probeinterface_json(d)
        return Probe.from_dict(d)
    raise ValueError('unknown probe file type: ' + path)


def _library(spec):
    try:
        import probeinterface as pi
    except ImportError as e:
        raise ImportError('pi:<manufacturer>/<model> needs probeinterface (pip install probeinterface)') from e
    man, model = spec[3:].split('/', 1)
    p = pi.get_probe(man, model)
    pos = p.contact_positions
    sh = p.shank_ids if p.shank_ids is not None and len(p.shank_ids) and p.shank_ids[0] != '' else ['0'] * len(pos)
    us = sorted(set(sh))
    # library probes carry contact ids, not wiring: contacts are listed in the library's order
    order = np.argsort(-pos[:, 1], kind='stable')
    return Probe(pos[order, 0], pos[order, 1], [us.index(s) for s in np.asarray(sh)[order]], range(len(pos)),
                 'probeinterface library %s/%s (contacts top-first)' % (man, model))


def _order_arg(channel_order):
    if channel_order is None or channel_order in ('top-first', 'tip-first'):
        return channel_order
    if isinstance(channel_order, str) and os.path.exists(channel_order):
        with open(channel_order, encoding='utf-8') as fh:
            txt = fh.read().replace(',', ' ').split()
        return [int(v) for v in txt]
    if isinstance(channel_order, str):
        return [int(v) for v in channel_order.replace(',', ' ').split()]
    return list(channel_order)


def resolve(spec, recording=None, channel_order=None):
    n_rec = recording.n_channels if recording is not None else None
    order = _order_arg(channel_order)
    if spec is None:
        if recording is None or recording.probe is None:
            raise ValueError('the recording carries no probe geometry: pass --probe (a catalog name, a probe file, '
                             'or pi:<manufacturer>/<model>)')
        p = recording.probe
    elif isinstance(spec, Probe):
        p = spec
    elif isinstance(spec, str) and spec.startswith('pi:'):
        p = catalog.wire(_library(spec), order)
    elif isinstance(spec, str) and os.path.exists(spec):
        p = load_file(spec)
    else:
        p = catalog.make(spec, order)
    if n_rec is not None:
        if p.channel.max() >= n_rec:
            raise ValueError('%s wires channel %d but the recording has %d channels' % (p.name, p.channel.max(), n_rec))
    return p
