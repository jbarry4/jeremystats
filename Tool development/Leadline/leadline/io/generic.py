# -*- coding: utf-8 -*-
"""Plain arrays: .npy, and raw binary (.dat, .bin, .raw) with a JSON sidecar or explicit arguments.

Sidecar: <file>.json, <file>.leadline.json or info.json beside the file, with
  fs (Hz, required), n_channels (raw binary), dtype (default int16), layout ('time-major' = interleaved samples,
  the default for raw binary; 'channel-major' = one channel after another), and the scale: scale_uv (microvolts
  per unit) or units ('V', 'mV', 'uV'; default uV for float data, counts need scale_uv).
A .npy array is taken as (channels, samples) when it has fewer rows than columns, else (samples, channels).
The lab extracts of the Sexton lab check (lfp.npy + info.json with fs and scale_uv) read as they are.
"""
import json
import os

import numpy as np

from .base import ArrayRecording

_UNITS = {'v': 1.0, 'mv': 1e-3, 'uv': 1e-6, 'µv': 1e-6}


def sidecar(path):
    stem = os.path.splitext(path)[0]
    for p in (path + '.json', stem + '.json', stem + '.leadline.json', os.path.join(os.path.dirname(path), 'info.json')):
        if os.path.exists(p) and p != path:
            with open(p, encoding='utf-8') as fh:
                return json.load(fh), p
    return {}, None


def _scale(meta, dtype):
    if 'scale_uv' in meta:
        return float(meta['scale_uv']) * 1e-6
    if 'scale_v' in meta:
        return float(meta['scale_v'])
    u = str(meta.get('units', 'uV' if np.dtype(dtype).kind == 'f' else '')).lower()
    if u in _UNITS:
        return _UNITS[u]
    raise ValueError('integer data need a scale: give scale_uv (microvolts per count) in the sidecar or --scale-uv')


def open_array(path, fs=None, n_channels=None, dtype=None, layout=None, scale_uv=None, units=None):
    meta, src = sidecar(path)
    meta = dict(meta)
    for k, v in (('fs', fs), ('n_channels', n_channels), ('dtype', dtype), ('layout', layout),
                 ('scale_uv', scale_uv), ('units', units)):
        if v is not None:
            meta[k] = v
    if 'fs' not in meta:
        raise ValueError('the sampling rate is unknown: give fs in a sidecar JSON or --fs')
    if path.endswith('.npy'):
        X = np.load(path, mmap_mode='r')
        if X.ndim != 2:
            raise ValueError('expected a 2-D array in ' + path)
        time_major = X.shape[0] > X.shape[1]
        if meta.get('layout') in ('time-major', 'channel-major'):
            time_major = meta['layout'] == 'time-major'
        dt = X.dtype
    else:
        dt = np.dtype(meta.get('dtype', 'int16'))
        nch = int(meta.get('n_channels') or 0)
        if nch <= 0:
            raise ValueError('raw binary needs n_channels (sidecar or --n-channels)')
        n = os.path.getsize(path) // (dt.itemsize * nch)
        time_major = meta.get('layout', 'time-major') == 'time-major'
        X = np.memmap(path, dtype=dt, mode='r', shape=(n, nch) if time_major else (nch, n))
    scale = _scale(meta, dt)
    nch = X.shape[1] if time_major else X.shape[0]
    names = meta.get('channel_names') or ['ch%d' % i for i in range(nch)]
    return ArrayRecording(X, float(meta['fs']), scale, names, fmt='array', path=path, time_major=time_major,
                          meta={'sidecar': src, 'dtype': str(dt), 'layout': 'time-major' if time_major else
                                'channel-major', 'fs_raw': meta.get('fs_raw')})
