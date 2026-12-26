# -*- coding: utf-8 -*-
"""Tier A: sets whose authors called the layer of every contact.

shuman_000638  DANDI 000638 (Feng, Dong, Shuman; Cell Rep 2025). Head-fixed VR, awake throughout. One
               hippocampal shank and one entorhinal shank exported per mouse, 64 channels each, LFP at
               1 kHz (float64, contiguous). Electrode-table order runs from the tip up (CA3 / lower blade
               first, oriens last), so rows are reversed to run dorsal to ventral. Contact pitch is not
               stated: 20 um is assumed (the labeled layers span 60 channels from CA1 pyramidale to the
               lower blade, about 1.1-1.3 mm); the error is set to 60 um to cover the doubt.
               Controls only (decision D3, 2026-12-14): pilocarpine mice stay out.
aeryjones2021_000165  DANDI 000165 (Aery Jones et al.; Cell Rep 2021). Labels per site from Nissl sections
               plus LFP. Single-shank A1x32-6mm-50 (9 mice; 50 um) and four-shank A4x8-5mm-400-200 (55 mice;
               200 um). LFP int16 at 1 kHz, filtered 0.1-300 Hz. Vehicle sessions only (D3): every mouse
               carries hM4D or a control virus, and CNO sessions are left out. Home-cage sessions keep only
               moving stretches (speed above the session's 70th percentile, plus 5 s after each bout),
               because REM sleep looks like running theta; linear-track sessions are awake throughout.
"""
import numpy as np

from .. import cfg
from ..nwb import NWB, asset_url, dandi_assets, dandi_version
from ..util import log


# ------------------------------------------------------------------ common NWB LFP reader
class NWBLfpReader:
    """Rows from one ElectricalSeries of a (remote) NWB file."""

    def __init__(self, unit, cols_dorsal_first, fs, series_path, awake=None):
        self.unit = unit
        self.nwb = NWB(asset_url(unit['asset_id']))
        d, rate, conv, _, _ = self.nwb.series(series_path)
        self.d = d
        self.conv = conv
        self.fs = float(rate or fs)
        self.n_samples = int(d.shape[0])
        self.cols = np.asarray(cols_dorsal_first, int)
        self.awake = awake if awake is not None else [(0, self.n_samples)]
        self.has_fast = False
        self.info = {'dandiset': unit.get('dandiset'), 'version': unit.get('version'), 'asset_id': unit['asset_id'],
                     'path': unit.get('path'), 'series': series_path, 'conversion': conv, 'source_fs': self.fs}

    @property
    def bytes_read(self):
        return self.nwb.n_bytes

    def read(self, s0, s1):
        lo, hi = int(self.cols.min()), int(self.cols.max()) + 1
        X = np.asarray(self.d[int(s0):int(s1), lo:hi], np.float64)[:, self.cols - lo]
        return (X.T * self.conv).astype(np.float32)

    def close(self):
        self.nwb.close()


# ------------------------------------------------------------------ 000638
# Estimated 2026-12-14 (tools/pitch_000638.py): the authors' pyramidale-to-fissure and pyramidale-to-granule
# spans (median 22.5 and 33.0 rows over the 11 control shanks) against the Seahorse atlas along vertical
# dorsal tracks (472 and 740 um) give 21.0 and 22.4 um per channel; a tilted probe would make the true
# pitch slightly larger, so 21.5 um is used with a 60 um label error.
SHUMAN_PITCH = 21.5


def plan_shuman():
    did = '000638'
    ver = dandi_version(did)
    units = []
    for a in dandi_assets(did, ver):
        if not a['path'].endswith('.nwb'):
            continue
        nwb = NWB(asset_url(a['asset_id']))
        try:
            desc = nwb.text('general/subject/description')
            sub = nwb.text('general/subject/subject_id') or a['path'].split('/')[0]
            group = 'control' if 'control' in desc.lower() else 'pilocarpine'
            loc_all = nwb.el_text('location')
            bad_all = nwb.el_numeric('isBadChannel')
            for k in nwb.h['acquisition'].keys():
                if not k.startswith('shank'):
                    continue
                _, rate, conv, el, _ = nwb.series('acquisition/' + k)
                el = np.asarray(el, int)
                gloc = nwb.text('general/extracellular_ephys/%s/location' % k) or \
                    str(nwb.h['general/extracellular_ephys/' + k].attrs.get('location', ''))
                region = 'HPC' if 'HPC' in gloc.upper() else 'EC'
                labs = [str(loc_all[i]) for i in el]
                units.append({'unit': '%s_%s' % (sub, k), 'source': 'shuman_000638', 'tier': 'A',
                              'dandiset': did, 'version': ver, 'asset_id': a['asset_id'], 'path': a['path'],
                              'series': 'acquisition/' + k, 'el_rows': el.tolist(), 'labels': labs,
                              'bad': [bool(bad_all[i]) for i in el] if bad_all is not None else [False] * len(el),
                              'subject': 'shuman/' + sub, 'dedupe': 'shuman/%s/%s' % (sub, k), 'session': sub,
                              'probe': 'Masmanidis 256-ch, %s (%s)' % (k, region), 'probe_model': 'Masmanidis 64-ch shank',
                              'shank_region': region, 'group': group, 'flags': [] if group == 'control' else [group],
                              'include': group == 'control', 'label_kind': 'author', 'label_scheme': 'shuman',
                              'error_um': 60.0, 'precision': 'author layers (signals + DiI)', 'fs': rate,
                              'pitch_um': SHUMAN_PITCH, 'pitch_note': 'estimated (not stated by the authors)',
                              'state': 'awake head-fixed VR', 'description': desc})
            log('planned', a['path'], desc)
        finally:
            nwb.close()
    return units


def reader_shuman(unit):
    el = np.asarray(unit['el_rows'], int)
    n = len(el)
    # table order runs from the tip up: reverse so row 0 is the most dorsal contact
    order = np.arange(n)[::-1]
    r = NWBLfpReader(unit, order, unit.get('fs') or 1000.0, unit['series'])
    labs = [unit['labels'][i] for i in order]
    bad = [unit['bad'][i] for i in order]
    r.rows = [{'axial_um': (n - 1 - j) * SHUMAN_PITCH, 'ccf': [np.nan] * 3, 'label': labs[j], 'bad': bad[j]}
              for j in range(n)]
    return r


# ------------------------------------------------------------------ 000165
def _awake_from_position(nwb, fs_lfp, n_lfp):
    """Moving stretches (speed above the 70th percentile, smoothed 1 s) plus 5 s after each bout."""
    try:
        g = nwb.h['processing/behavior/Position/SpatialSeries']
        xy = np.asarray(g['data'][()], float)
        ts = np.asarray(g['timestamps'][()], float)
    except KeyError:
        return []
    ok = np.isfinite(xy).all(axis=1) & np.isfinite(ts)
    xy, ts = xy[ok], ts[ok]
    if len(ts) < 100:
        return []
    dt = np.median(np.diff(ts))
    sp = np.r_[0, np.hypot(*np.diff(xy, axis=0).T) / np.maximum(np.diff(ts), 1e-6)]
    k = max(1, int(round(1.0 / dt)))
    sp = np.convolve(sp, np.ones(k) / k, mode='same')
    thr = np.percentile(sp, 70)
    mov = sp > thr
    # extend each bout by 5 s
    ext = int(round(5.0 / dt))
    idx = np.flatnonzero(np.diff(np.r_[0, mov.astype(int), 0]))
    out = []
    for a, b in zip(idx[::2], idx[1::2]):
        t0, t1 = ts[a], ts[min(b + ext, len(ts) - 1)]
        if t1 - t0 >= 2.0:
            out.append((int(t0 * fs_lfp), min(n_lfp, int(t1 * fs_lfp))))
    # merge overlaps
    out.sort()
    merged = []
    for a, b in out:
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


def plan_aery():
    from concurrent.futures import ThreadPoolExecutor
    did = '000165'
    ver = dandi_version(did)
    assets = [a for a in sorted(dandi_assets(did, ver), key=lambda x: x['path']) if a['path'].endswith('.nwb')]
    with ThreadPoolExecutor(12) as ex:
        parts = list(ex.map(lambda a: _plan_aery_one(did, ver, a), assets))
    return [u for p in parts for u in p]


def _plan_aery_one(did, ver, a):
    units = []
    for _ in range(1):
        nwb = NWB(asset_url(a['asset_id']))
        try:
            pharm = nwb.text('general/pharmacology')
            virus = nwb.text('general/virus')
            sid = nwb.text('general/session_id')
            sub = nwb.text('general/subject/subject_id') or a['path'].split('/')[0]
            kind = 'track' if 'linear' in sid.lower() else 'homecage'
            dev = ' '.join(str(o.attrs.get('description', '')) for o in nwb.h['general/devices'].values())
            single = 'A1x32' in dev
            loc = nwb.el_text('location')
            grp = nwb.el_text('group_name')
            lfp_path = 'processing/ecephys/LFP/ElectricalSeries'
            _, rate, conv, el, _ = nwb.series(lfp_path)
            el = np.asarray(el, int)
            include = pharm.strip().lower() == 'vehicle'
            shanks = sorted(set(grp[el]), key=lambda s: (len(s), s))
            for sh in shanks:
                cols = [j for j, i in enumerate(el) if grp[i] == sh]
                rows_el = [int(el[j]) for j in cols]
                units.append({'unit': '%s_%s' % (sid, sh.replace('electrode group for ', '')),
                              'source': 'aeryjones2021_000165', 'tier': 'A', 'dandiset': did, 'version': ver,
                              'asset_id': a['asset_id'], 'path': a['path'], 'series': lfp_path, 'cols': cols,
                              'labels': [str(loc[i]) for i in rows_el],
                              'subject': 'aeryjones2021/' + sub, 'dedupe': 'aeryjones2021/%s/%s' % (sub, sh),
                              'session': sid, 'probe': dev.strip()[:60] + ' ' + sh,
                              'probe_model': 'A1x32-6mm-50' if single else 'A4x8-5mm-400-200',
                              'pitch_um': 50.0 if single else 200.0, 'session_kind': kind, 'pharmacology': pharm,
                              'virus': virus, 'include': include, 'flags': [] if include else ['cno'],
                              'label_kind': 'author', 'label_scheme': 'aery', 'error_um': 40.0 if single else 100.0,
                              'precision': 'author layers (Nissl + signals)', 'fs': rate,
                              'state': 'awake moving stretches' if kind == 'homecage' else 'awake linear track'})
            log('planned', a['path'], pharm, virus, len(shanks), 'shanks')
        except Exception as e:  # noqa: BLE001
            log('PLAN FAILED', a['path'], type(e).__name__, e)
        finally:
            nwb.close()
    return units


def reader_aery(unit):
    cols = list(unit['cols'])  # the order in the electrodes table runs from the top down on these probes
    r = NWBLfpReader(unit, cols, unit.get('fs') or 1000.0, unit['series'])
    n = len(cols)
    p = float(unit['pitch_um'])
    r.rows = [{'axial_um': (n - 1 - j) * p, 'ccf': [np.nan] * 3, 'label': unit['labels'][j], 'bad': False}
              for j in range(n)]
    if unit.get('session_kind') == 'homecage':
        r.awake = _awake_from_position(r.nwb, r.fs, r.n_samples)
    return r


SOURCES = {'shuman_000638': (plan_shuman, reader_shuman),
           'aeryjones2021_000165': (plan_aery, reader_aery)}
