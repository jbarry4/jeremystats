# -*- coding: utf-8 -*-
"""NWB 2 (HDF5) extracellular recordings, read with h5py only (pynwb is not needed).

The ElectricalSeries is found by its neurodata_type anywhere in the file; an LFP series (rate <= 5 kHz) is preferred
unless --stream names another. Volts = data x conversion (x channel_conversion); a
constant offset is ignored, since every feature removes the mean. Rate from starting_time@rate, else from the median
timestamp step. Geometry from the electrodes table: rel_x / rel_y (probe coordinates) when present, with the electrode
group as the shank; x, y, z there are atlas coordinates in NWB and are kept only as metadata.
"""
import numpy as np

from .base import ArrayRecording
from ..probes.geometry import Probe


def _series(f):
    out = []

    def visit(name, obj):
        t = obj.attrs.get('neurodata_type')
        if isinstance(t, bytes):
            t = t.decode()
        if t in ('ElectricalSeries', 'SpikeEventSeries') and 'data' in obj:
            if t == 'ElectricalSeries':
                out.append(name)
    f.visititems(visit)
    return out


def _rate(g):
    if 'starting_time' in g:
        return float(g['starting_time'].attrs['rate'])
    ts = np.asarray(g['timestamps'][:10000])
    return float(1.0 / np.median(np.diff(ts)))


def _col(tab, name, idx):
    if name not in tab:
        return None
    v = tab[name][:]
    return np.asarray(v)[idx]


def open_nwb(path, stream=None):
    import h5py
    f = h5py.File(path, 'r')
    names = _series(f)
    if not names:
        raise ValueError('no ElectricalSeries in ' + path)
    if stream:
        pick = [n for n in names if stream.lower() in n.lower()]
        if not pick:
            raise ValueError('no series matching %r; series: %s' % (stream, ', '.join(names)))
        name = pick[0]
    else:
        rates = {n: _rate(f[n]) for n in names}
        lf = [n for n in names if rates[n] <= 5000]
        name = lf[0] if lf else names[0]
    g = f[name]
    data = g['data']
    conv = float(data.attrs.get('conversion', 1.0))
    offset = float(data.attrs.get('offset', 0.0))
    # a constant offset cannot change any feature (every window is mean-subtracted or band-passed): kept as a note
    if 'channel_conversion' in g:
        conv = conv * np.asarray(g['channel_conversion'][:], np.float64)
    fs = _rate(g)
    idx = np.asarray(g['electrodes'][:], int)
    tab = f['general/extracellular_ephys/electrodes']
    rx, ry = _col(tab, 'rel_x', idx), _col(tab, 'rel_y', idx)
    grp = _col(tab, 'group_name', idx)
    probe = None
    if rx is not None and ry is not None and np.isfinite(np.asarray(ry, float)).all():
        if grp is not None:
            labels = [x.decode() if isinstance(x, bytes) else str(x) for x in grp]
            uniq = sorted(set(labels))
            shank = [uniq.index(x) for x in labels]
        else:
            shank = [0] * len(idx)
        probe = Probe(np.asarray(rx, float), np.asarray(ry, float), shank, list(range(len(idx))),
                      name='NWB electrodes table (rel_x, rel_y)')
    loc = _col(tab, 'location', idx)
    meta = {'series': name, 'all_series': names, 'offset_v': offset,
            'nwb_locations': None if loc is None else sorted({x.decode() if isinstance(x, bytes) else str(x)
                                                              for x in loc})}
    rec = ArrayRecording(data, fs, conv, ['e%d' % i for i in idx], fmt='nwb', path=path, probe=probe,
                         time_major=True, meta=meta)
    rec._h5 = f
    return rec
