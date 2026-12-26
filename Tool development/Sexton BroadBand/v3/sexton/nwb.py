# -*- coding: utf-8 -*-
"""NWB (HDF5) access that is cheap over HTTP (SEXTON_V3_PLAN.md 1.2).

Rules learned on 2026-12-14:
  * numeric electrode columns are cheap; text columns in very large files are scattered over the file
    (about 1 MB of transfer per string), so they are read only for the rows that matter;
  * never iterate a group that holds hundreds of video arrays: look up known names instead.
"""
import h5py
import numpy as np
import requests

from . import cfg
from .httpfile import HttpFile

API = 'https://api.dandiarchive.org/api'
_S = None


def session():
    global _S
    if _S is None:
        _S = requests.Session()
        _S.headers['User-Agent'] = cfg.UA
    return _S


def dandi_assets(dandiset, version='draft'):
    url = f'{API}/dandisets/{dandiset}/versions/{version}/assets/?page_size=1000'
    out = []
    while url:
        r = session().get(url, timeout=60)
        r.raise_for_status()
        d = r.json()
        out += d['results']
        url = d.get('next')
    return out


def dandi_version(dandiset):
    d = session().get(f'{API}/dandisets/{dandiset}/', timeout=60).json()
    v = d.get('most_recent_published_version') or d.get('draft_version')
    return v['version']


def asset_url(asset_id):
    return f'{API}/assets/{asset_id}/download/'


class NWB:
    """An open NWB file, local or remote (the remote one counts its transfer)."""

    def __init__(self, src, block=1 << 20):
        self.src = src
        if str(src).startswith('http'):
            self.f = HttpFile(src, block=block)
            self.h = h5py.File(self.f, 'r')
        else:
            self.f = None
            self.h = h5py.File(src, 'r')

    @property
    def n_bytes(self):
        return self.f.n_bytes if self.f is not None else 0

    def close(self):
        try:
            self.h.close()
        except Exception:  # noqa: BLE001
            pass

    def text(self, path, default=''):
        try:
            v = self.h[path][()]
            if isinstance(v, np.ndarray):
                v = v.ravel()[0] if v.size else ''
            return v.decode('utf-8', 'replace') if isinstance(v, bytes) else str(v)
        except Exception:  # noqa: BLE001
            return default

    def electrodes(self):
        return self.h['general/extracellular_ephys/electrodes']

    def el_numeric(self, col):
        e = self.electrodes()
        if col not in e:
            return None
        return np.asarray(e[col][()])

    def el_text(self, col, rows=None):
        """Strings of one electrodes column, for the given rows only (all rows if None)."""
        e = self.electrodes()
        if col not in e:
            return None
        ds = e[col]
        if rows is None:
            v = ds[()]
        else:
            rows = np.asarray(rows, int)
            lo, hi = int(rows.min()), int(rows.max()) + 1
            v = ds[lo:hi][rows - lo]
        return np.array([x.decode('utf-8', 'replace') if isinstance(x, bytes) else str(x) for x in v])

    def el_groups(self):
        """Group name of every electrode, from the object references (cheap: one lookup per group)."""
        e = self.electrodes()
        if 'group_name' in e:
            return self.el_text('group_name')
        refs = e['group'][()]
        names = {}
        out = []
        for r in refs:
            try:
                k = hash(r)
            except TypeError:
                k = None
            if k is None or k not in names:
                nm = self.h[r].name.split('/')[-1]
                if k is not None:
                    names[k] = nm
            else:
                nm = names[k]
            out.append(nm)
        return np.array(out)

    def series(self, path):
        """(dataset, rate, volts per stored unit, electrode rows, starting time) of an ElectricalSeries."""
        g = self.h[path]
        d = g['data']
        rate = None
        t0 = 0.0
        if 'starting_time' in g:
            rate = float(g['starting_time'].attrs.get('rate'))
            t0 = float(g['starting_time'][()])
        conv = to_volts(d)
        el = np.asarray(g['electrodes'][()]) if 'electrodes' in g else None
        return d, rate, conv, el, t0


UNIT_V = {'volts': 1.0, 'volt': 1.0, 'v': 1.0, 'millivolts': 1e-3, 'mv': 1e-3, 'microvolts': 1e-6, 'uv': 1e-6,
          'µv': 1e-6, 'microvolt': 1e-6, 'nanovolts': 1e-9}


def to_volts(d):
    """Volts per stored value: the conversion attribute times the declared unit (000165 stores microvolts
    with conversion 1.0 and unit 'microvolts')."""
    conv = float(d.attrs.get('conversion', 1.0))
    u = d.attrs.get('unit', 'volts')
    u = (u.decode() if isinstance(u, bytes) else str(u)).strip().lower()
    return conv * UNIT_V.get(u, 1.0)
