# -*- coding: utf-8 -*-
"""Tier B: IBL Brain Wide Map probes, streamed from IBL's public data server by compressed chunk.

Rows come from the v1 catalogue (IBL's own channel geometry and atlas positions). The LF band (2.5 kHz)
and the AP band (30 kHz) are SpikeGLX files compressed with mtscomp in 1-second chunks; the small .ch
file lists each chunk's byte offset, so only the chunks a window needs are fetched (tested 2026-12-14:
3 s x 385 channels = 37.7 MB). Gains come from the .meta file. The whole session is awake (task and
passive replay); the first and last 5 minutes are left out. Probes without a public LF file are marked
missing (v2 read them from the 250 Hz aggregate, which has no ripple band). AP-band fast windows: 60 per
probe (2 minutes), to keep the transfer near 2.5 GB per probe.
"""
import json
import os
import threading

import numpy as np

from .. import cfg
from ..httpfile import HttpError, HttpFile
from ..util import log

ONE_URL = 'https://openalyx.internationalbrainlab.org'
_ONE = threading.local()


def one():
    if getattr(_ONE, 'one', None) is None:
        from one.api import ONE
        # IBL's documented public read-only login (no account of ours is involved)
        _ONE.one = ONE(base_url=ONE_URL, username='intbrainlab', password='international', silent=True,
                       cache_dir=os.path.join(cfg.TMP, 'one_cache'))
    return _ONE.one


def plan_ibl():
    import pandas as pd
    ins = pd.read_csv(os.path.join(cfg.CAT, 'insertions.csv'))
    ins = ins[(ins.dataset == 'ibl') & (ins.n_hpf >= 10)]
    s = pd.read_parquet(os.path.join(cfg.CAT, 'sites.parquet'),
                        columns=['dataset', 'insertion', 'channel', 'axial_um', 'ap', 'dv', 'lr', 'atlas_acronym',
                                 'in_hpf'])
    s = s[s.dataset == 'ibl']
    units = []
    for _, r in ins.iterrows():
        g = s[s.insertion == r['insertion']]
        h = g[g.in_hpf]
        if len(h) < 10:
            continue
        lo, hi = h.axial_um.min() - cfg.MARGIN_UM, h.axial_um.max() + cfg.MARGIN_UM
        k = g[(g.axial_um >= lo) & (g.axial_um <= hi)]
        rows = []
        for y in sorted(k.axial_um.unique(), reverse=True):
            m = k[k.axial_um == y]
            rows.append({'axial_um': float(y), 'ccf': [float(v) for v in m[['ap', 'dv', 'lr']].mean()],
                         'cols': [int(c) for c in m.channel], 'acr': str(m.atlas_acronym.iloc[0]), 'bad': False})
        model = str(r['probe_model'])
        units.append({'unit': r['insertion'], 'source': 'ibl', 'tier': 'B', 'pid': r['insertion'], 'rows': rows,
                      'subject': 'ibl/' + str(r['subject']), 'dedupe': 'ibl/' + r['insertion'],
                      'session': r['session'], 'probe': r['insertion'], 'probe_model': model,
                      'np2': model.startswith('NP2') or '_2' in model or model.startswith('NPPRB_2'),
                      'label_kind': 'ccf', 'error_um': float(r['error_um']), 'precision': r['precision'],
                      'state': 'awake head-fixed task + passive', 'include': True, 'flags': [], 'n_fast': 60})
    log('planned ibl', len(units), 'probes')
    return units


def _urls(eid, pname):
    recs = one().alyx.rest('datasets', 'list', session=eid, collection='raw_ephys_data/%s' % pname)
    out = {}
    for d in recs:
        for fr in d.get('file_records', []):
            if fr.get('data_url') and fr.get('exists', True):
                out[d['name']] = fr['data_url']
                break
    return out


def _http_reader_class():
    """mtscomp.Reader that fetches each compressed chunk with one HTTP range request.

    mtscomp reads chunks with os.pread(file.fileno(), ...) on Linux, which an HTTP file cannot offer
    (it worked on Windows, where mtscomp falls back to seek + read). The decompression below is
    mtscomp 1.0.2's own read_chunk, unchanged."""
    import zlib
    import mtscomp

    class HttpReader(mtscomp.Reader):
        def read_chunk(self, chunk_idx, chunk_start, chunk_length):
            cbuffer = self.cdata.read_range(int(chunk_start), int(chunk_start) + int(chunk_length))
            if len(cbuffer) != chunk_length:
                raise IOError('short chunk %d' % chunk_idx)
            chunk = np.frombuffer(zlib.decompress(cbuffer), self.dtype)
            i0, i1 = self.chunk_bounds[chunk_idx:chunk_idx + 2]
            chunk = chunk.reshape((i1 - i0, self.n_channels), order=self.chunk_order)
            chunki = mtscomp.cumsum_along_axis(chunk, axis=1 if self.cmeta.do_spatial_diff else None)
            chunki = mtscomp.cumsum_along_axis(chunki, axis=0 if self.cmeta.do_time_diff else None)
            return np.ascontiguousarray(chunki)
    return HttpReader


class CbinStream:
    """One SpikeGLX compressed stream (.cbin + .ch + .meta) read by chunk over HTTP."""

    def __init__(self, urls, band):
        import requests
        from spikeglx import _conversion_sample2v_from_meta, read_meta_data
        nm = {k: v for k, v in urls.items() if '.%s.' % band in k}
        cb = [v for k, v in nm.items() if k.endswith('.cbin')]
        ch = [v for k, v in nm.items() if k.endswith('.ch')]
        mt = [v for k, v in nm.items() if k.endswith('.meta')]
        if not (cb and ch and mt):
            raise HttpError('no public %s band' % band, 404)
        s = requests.Session()
        s.headers['User-Agent'] = cfg.UA
        self.cmeta = s.get(ch[0], timeout=60).json()
        mpath = os.path.join(cfg.TMP, 'meta_%d_%s.meta' % (os.getpid(), band))
        with open(mpath, 'wb') as f:
            f.write(s.get(mt[0], timeout=60).content)
        meta = read_meta_data(mpath)
        conv = _conversion_sample2v_from_meta(meta)
        os.remove(mpath)
        self.s2v = np.asarray(conv.get(band, conv.get('ap')), float)
        self.f = HttpFile(cb[0], block=1 << 22)
        self.r = _http_reader_class()()
        self.r.open(self.f, self.cmeta)
        self.fs = float(self.cmeta['sample_rate'])
        self.n_samples = int(self.cmeta['chunk_bounds'][-1])

    def read(self, s0, s1, cols):
        X = self.r[int(s0):int(s1), :]
        return X[:, cols].astype(np.float32) * self.s2v[cols].astype(np.float32)


class IBLReader:
    def __init__(self, unit):
        self.unit = unit
        eid, pname = one().pid2eid(unit['pid'])
        if eid is None or pname is None:
            raise HttpError('insertion %s not found on the public IBL database' % unit['pid'], 404)
        urls = _urls(str(eid), pname)
        self.lf = CbinStream(urls, 'lf')
        self.fs = self.lf.fs
        self.n_samples = self.lf.n_samples
        self.rows = [dict(r) for r in unit['rows']]
        self.cols = sorted({c for r in self.rows for c in r['cols']})
        self.cidx = {c: i for i, c in enumerate(self.cols)}
        e = int(300 * self.fs)
        self.awake = [(e, self.n_samples - e)] if self.n_samples > 4 * e else [(0, self.n_samples)]
        self._urls = urls
        self._ap = None
        self.has_fast = any('.ap.' in k and k.endswith('.cbin') for k in urls)
        self.fast_fs = 30000.0
        self.fast_is_ap = not unit.get('np2', False)
        self.info = {'eid': str(eid), 'probe': pname, 'pid': unit['pid'],
                     'lf_url': [v for k, v in urls.items() if '.lf.' in k and k.endswith('.cbin')][0]}

    @property
    def bytes_read(self):
        return self.lf.f.n_bytes + (self._ap.f.n_bytes if self._ap is not None else 0)

    def _rows(self, X):
        return np.stack([X[:, [self.cidx[c] for c in r['cols']]].mean(axis=1) for r in self.rows], 0)

    def read(self, s0, s1):
        return self._rows(self.lf.read(s0, s1, self.cols))

    def read_fast(self, t0, t1):
        if self._ap is None:
            self._ap = CbinStream(self._urls, 'ap')
        a = max(0, int(round(t0 * self._ap.fs)))
        b = min(self._ap.n_samples, int(round(t1 * self._ap.fs)))
        return self._rows(self._ap.read(a, b, self.cols))

    def close(self):
        pass


def reader_ibl(unit):
    return IBLReader(unit)


SOURCES = {'ibl': (plan_ibl, reader_ibl)}
