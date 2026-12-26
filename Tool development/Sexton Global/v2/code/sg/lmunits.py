# -*- coding: utf-8 -*-
"""Published spike sorts per probe shank, streamed (Sexton Global v2 unit landmarks).

Each loader returns a dict: y (um, in the frame of the plan's rows), good, rate (Hz), width_ms (trough to peak),
amp_uv, trains (spike times in s, 300-1,200 s of the session, good units only, else None), or None when the
source has no public sort for the probe. Nothing is written to disk: cluster tables come through ONE's job cache
(deleted with the job, the v3 practice) and spike times by HTTP byte ranges of the first 1,200 s only.

  ibl        alf/<probe>/pykilosort (else alf/<probe>): clusters.depths, metrics (label == 1 is good),
             peakToTrough, amps; spikes.times and spikes.clusters by range read
  allen_vc   session NWB units (quality good, Allen QC: isi_violations < 0.5, amplitude_cutoff < 0.1,
             presence_ratio > 0.9); peak_channel_id -> probe_vertical_position; spike_times by unit
  allen_vbn  the same columns in the Visual Behavior session NWB
  openscope  older sets: the session NWB beside the probe files; newer sets: units with depth and device_name
  others     None (Steinmetz's release on temp has no spikes; SHIELD and the PFC map are not wired yet)
Unit labels of brain regions in these tables are never read.
"""
import ast
import io
import struct

import numpy as np

from . import cfg
from .landmarks import UNIT_DUR, UNIT_T0

cfg.use_v3()


class RangeFile:
    """Byte ranges of one URL. (v3's HttpFile asks HEAD for Content-Length, which IBL's file server leaves out
    for ALF files; here the size comes from the Content-Range of a one-byte GET.)"""

    def __init__(self, url, tries=6):
        import requests
        self.url = url
        self.tries = tries
        self.s = requests.Session()
        self.s.headers['User-Agent'] = cfg.UA
        self.n_bytes = 0
        r = self._get(0, 1)
        cr = r.headers.get('Content-Range', '')
        if r.status_code == 206 and '/' in cr:
            self.size = int(cr.rsplit('/', 1)[1])
        else:
            self.size = len(r.content)
            self._whole = r.content

    def _get(self, a, b):
        import time as _t
        last = None
        for i in range(self.tries):
            try:
                r = self.s.get(self.url, headers={'Range': 'bytes=%d-%d' % (a, b - 1)}, timeout=120,
                               allow_redirects=True)
                if r.status_code in (200, 206):
                    self.n_bytes += len(r.content)
                    return r
                last = 'http %s' % r.status_code
                if r.status_code == 404:
                    break
            except Exception as e:  # noqa: BLE001
                last = '%s: %s' % (type(e).__name__, e)
            _t.sleep(min(30.0, 2.0 ** i))
        raise IOError('range read failed %s (%s)' % (self.url[:120], last))

    def read_range(self, a, b):
        if b <= a:
            return b''
        if getattr(self, '_whole', None) is not None:
            return self._whole[a:b]
        r = self._get(a, b)
        if r.status_code == 200:          # the server ignored the range: keep the whole file once
            self._whole = r.content
            return self._whole[a:b]
        return r.content


class RemoteNpy:
    """A 1-D .npy file read by HTTP byte ranges."""

    def __init__(self, url):
        self.f = RangeFile(url)
        head = self.f.read_range(0, min(self.f.size, 4096))
        if head[:6] != b'\x93NUMPY':
            raise ValueError('not an npy file: %s' % url[:120])
        if head[6] == 1:
            hl, off = struct.unpack('<H', head[8:10])[0], 10
        else:
            hl, off = struct.unpack('<I', head[8:12])[0], 12
        hdr = ast.literal_eval(head[off:off + hl].decode('latin1'))
        self.dtype = np.dtype(hdr['descr'])
        self.n = int(np.prod(hdr['shape']))
        self.data0 = off + hl

    def get(self, i0, i1):
        i0, i1 = max(0, int(i0)), min(self.n, int(i1))
        if i1 <= i0:
            return np.zeros(0, self.dtype)
        isz = self.dtype.itemsize
        return np.frombuffer(self.f.read_range(self.data0 + i0 * isz, self.data0 + i1 * isz), self.dtype)

    def searchsorted(self, v):
        lo, hi = 0, self.n
        while hi - lo > 8192:
            mid = (lo + hi) // 2
            if float(self.get(mid, mid + 1)[0]) < v:
                lo = mid + 1
            else:
                hi = mid
        return lo + int(np.searchsorted(self.get(lo, hi), v))

    def all(self):
        return self.get(0, self.n)

    @property
    def n_bytes(self):
        return self.f.n_bytes


def _trains(times, clus, n_clusters, keep):
    """Spike trains per cluster index (None where not kept)."""
    out = [None] * n_clusters
    if not len(times):
        return out
    o = np.argsort(clus, kind='stable')
    c = clus[o]
    t = times[o]
    b = np.searchsorted(c, np.arange(n_clusters + 1))
    for i in np.flatnonzero(keep):
        if i < n_clusters:
            out[i] = np.sort(t[b[i]:b[i + 1]])
    return out


# ------------------------------------------------------------------ IBL
def _alf_urls(o, eid, coll):
    recs = o.alyx.rest('datasets', 'list', session=eid, collection=coll)
    out = {}
    for d in recs:
        if d.get('default_dataset') is False:
            continue
        for fr in d.get('file_records', []):
            if fr.get('data_url') and fr.get('exists', True):
                # revision folders (#2024-05-06#) must be escaped, or '#' starts a URL fragment and the server
                # answers with the folder's HTML listing
                out.setdefault(d['name'], fr['data_url'].replace('#', '%23'))
                break
    return out


def ibl_units(unit, log=print):
    from sexton.sources.ibl import one
    import pandas as pd
    o = one()
    eid, pname = o.pid2eid(unit['pid'])
    if eid is None:
        return None
    urls = {}
    for coll in ('alf/%s/pykilosort' % pname, 'alf/%s' % pname):
        urls = _alf_urls(o, str(eid), coll)
        if 'spikes.times.npy' in urls and 'clusters.depths.npy' in urls:
            break
    else:
        return None
    nb = 0
    dep = RemoteNpy(urls['clusters.depths.npy'])
    y = dep.all().astype(float)
    nb += dep.n_bytes
    nc = len(y)
    good = np.ones(nc, bool)
    rate = np.full(nc, np.nan)
    if 'clusters.metrics.pqt' in urls:
        f = RangeFile(urls['clusters.metrics.pqt'])
        met = pd.read_parquet(io.BytesIO(f.read_range(0, f.size)))
        nb += f.n_bytes
        # the metrics table may cover only some clusters: place its rows by cluster_id
        cid = np.asarray(met['cluster_id'], np.int64) if 'cluster_id' in met else np.arange(len(met))
        ok = (cid >= 0) & (cid < nc)
        if 'label' in met:
            good = np.zeros(nc, bool)
            good[cid[ok]] = np.asarray(met['label'], float)[ok] >= 1.0
        if 'firing_rate' in met:
            rate[cid[ok]] = np.asarray(met['firing_rate'], float)[ok]

    def _fit(v):
        out = np.full(nc, np.nan)
        out[:min(nc, len(v))] = v[:nc]
        return out
    width = np.full(nc, np.nan)
    if 'clusters.peakToTrough.npy' in urls:
        r = RemoteNpy(urls['clusters.peakToTrough.npy'])
        width = _fit(np.abs(r.all().astype(float)))
        nb += r.n_bytes
        if np.nanmedian(width) > 5.0:           # stored in samples at 30 kHz, not ms
            width = width / 30.0
    amp = np.full(nc, np.nan)
    if 'clusters.amps.npy' in urls:
        r = RemoteNpy(urls['clusters.amps.npy'])
        amp = _fit(r.all().astype(float))
        nb += r.n_bytes
        if np.nanmedian(amp) < 1e-2:
            amp = amp * 1e6
    st = RemoteNpy(urls['spikes.times.npy'])
    sc = RemoteNpy(urls['spikes.clusters.npy'])
    i0 = st.searchsorted(UNIT_T0)
    i1 = st.searchsorted(UNIT_T0 + UNIT_DUR)
    times = st.get(i0, i1).astype(float)
    clus = sc.get(i0, i1).astype(np.int64)
    nb += st.n_bytes + sc.n_bytes
    dur = float(times[-1] - times[0]) if len(times) > 1 else 0.0
    trains = _trains(times, clus, nc, good)
    if dur > 60 and not np.isfinite(rate).any():   # no metrics table: rates from the window
        rate = np.array([len(t) / dur if t is not None else np.nan for t in trains])
    return {'y': y, 'good': good, 'rate': rate, 'width_ms': width, 'amp_uv': amp, 'trains': trains,
            'dur': dur, 'bytes': int(nb), 'collection': 'pykilosort' if 'pykilosort' in str(urls) else 'alf'}


# ------------------------------------------------------------------ Allen-layout NWB
def _col(u, name, n, dtype=float):
    if name not in u:
        return np.full(n, np.nan) if dtype is float else None
    v = u[name][()]
    if dtype is str:
        return np.array([x.decode() if isinstance(x, bytes) else str(x) for x in v])
    return np.asarray(v, float)


def _read_trains(u, idx, rate, log=print):
    """Spike times of units idx (rows of the units table), 300-1,200 s, reading only the first part of each."""
    st = u['spike_times']
    sti = np.asarray(u['spike_times_index'][()], np.int64)
    out = {}
    t_end = UNIT_T0 + UNIT_DUR
    for k in idx:
        a = int(sti[k - 1]) if k > 0 else 0
        b = int(sti[k])
        if b <= a:
            out[k] = np.zeros(0)
            continue
        r = rate[k] if np.isfinite(rate[k]) else 20.0
        m = min(b, a + int(r * (t_end + 120.0) * 1.5) + 500)
        t = np.asarray(st[a:m], float)
        out[k] = t[(t >= UNIT_T0) & (t < t_end)]
    return out


def nwb_units_allen(url, probe_filter, log=print):
    from sexton.nwb import NWB
    n = NWB(url)
    try:
        u = n.h['units']
        pc = np.asarray(u['peak_channel_id'][()], int)
        N = len(pc)
        rate = _col(u, 'firing_rate', N)
        q = _col(u, 'quality', N, str)
        q = q if q is not None else np.array(['good'] * N)
        isi = _col(u, 'isi_violations', N)
        ac = _col(u, 'amplitude_cutoff', N)
        pr = _col(u, 'presence_ratio', N)
        wd = _col(u, 'waveform_duration', N)
        amp = _col(u, 'amplitude', N)
        ids = np.asarray(n.el_numeric('id'), int)
        vy = np.asarray(n.el_numeric('probe_vertical_position'), float)
        pid = n.el_numeric('probe_id')
        grp = n.el_groups()
        pos = dict(zip(ids, range(len(ids))))
        e = np.array([pos.get(int(c), -1) for c in pc])
        keep = e >= 0
        for k in np.flatnonzero(keep):
            keep[k] = probe_filter(str(pid[e[k]]) if pid is not None else '', str(grp[e[k]]))
        y = np.where(keep, vy[np.clip(e, 0, len(vy) - 1)], np.nan)
        qc = (q == 'good') & ~(isi >= 0.5) & ~(ac >= 0.1) & ~(pr <= 0.9)
        sel = np.flatnonzero(keep & np.isfinite(y))
        good = qc[sel]
        tr = _read_trains(u, sel[good], rate, log)
        trains = [tr.get(k) for k in sel]
        a = amp[sel]
        if np.nanmedian(a) < 1e-2:
            a = a * 1e6
        return {'y': y[sel], 'good': good, 'rate': rate[sel], 'width_ms': wd[sel], 'amp_uv': a, 'trains': trains,
                'dur': UNIT_DUR, 'bytes': int(n.n_bytes)}
    finally:
        n.close()


def allen_vc_units(unit, log=print):
    url = ('https://allen-brain-observatory.s3.us-west-2.amazonaws.com/visual-coding-neuropixels/ecephys-cache/'
           'session_%s/session_%s.nwb') % (unit['session'], unit['session'])
    return nwb_units_allen(url, lambda pid, g: pid == str(unit['probe']), log)


def allen_vbn_units(unit, log=print):
    url = ('https://visual-behavior-neuropixels-data.s3.us-west-2.amazonaws.com/visual-behavior-neuropixels/'
           'behavior_ecephys_sessions/%s/ecephys_session_%s.nwb') % (unit['session'], unit['session'])
    return nwb_units_allen(url, lambda pid, g: pid == str(unit.get('insertion_id')) or g == str(unit['probe']), log)


_ASSETS = {}


def openscope_units(unit, log=print):
    from sexton.nwb import NWB, asset_url, dandi_assets
    path = unit['path']
    if 'probe-' in path:     # older layout: the session file beside the probe files
        d = unit['dandiset']
        if d not in _ASSETS:
            _ASSETS[d] = [a for a in dandi_assets(d) if a['path'].endswith('.nwb') and 'probe-' not in a['path']]
        sub = path.split('/')[0]
        ses = path.split('/')[-1].split('_')[1]
        cand = [a for a in _ASSETS[d] if a['path'].startswith(sub + '/') and ses in a['path']]
        if len(cand) != 1:
            return None
        return nwb_units_allen(asset_url(cand[0]['asset_id']), lambda pid, g: g == str(unit['probe']), log)
    url = asset_url(unit['asset_id'])
    n = NWB(url)
    try:
        u = n.h['units']
        dev = _col(u, 'device_name', len(u['depth']), str)
        dep = np.asarray(u['depth'][()], float)
        N = len(dep)
        rate = _col(u, 'firing_rate', N)
        qc = np.asarray(u['default_qc'][()], bool) if 'default_qc' in u else np.ones(N, bool)
        p2v = _col(u, 'peak_to_valley', N) * 1e3
        amp = _col(u, 'amplitude', N)
        sel = np.flatnonzero(np.array([d.lower() == str(unit['probe']).lower() for d in dev]))
        good = qc[sel]
        tr = _read_trains(u, sel[good], rate, log)
        trains = [tr.get(k) for k in sel]
        a = amp[sel]
        if np.nanmedian(a) < 1e-2:
            a = a * 1e6
        return {'y': dep[sel], 'good': good, 'rate': rate[sel], 'width_ms': p2v[sel], 'amp_uv': a,
                'trains': trains, 'dur': UNIT_DUR, 'bytes': int(n.n_bytes)}
    finally:
        n.close()


LOADERS = {'ibl': ibl_units, 'allen_vc': allen_vc_units, 'allen_vbn': allen_vbn_units, 'openscope': openscope_units}


def load_units(unit, log=print):
    f = LOADERS.get(unit['source'])
    return None if f is None else f(unit, log)
