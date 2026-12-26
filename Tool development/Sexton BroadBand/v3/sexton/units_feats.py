# -*- coding: utf-8 -*-
"""Spike-sorted units per row, from the sorts each source already published (the "Kilosort" input).

    python sexton/units_feats.py --source ibl,allen_vc_raw,allen_vbn,openscope_dandi,steinmetz [--shard i/n]

Per row (units whose peak site lies within 15 um of the row): log1p(number of good units), log1p(their summed
firing rate), the fraction of narrow-spiking units (waveform duration under 0.4 ms: mostly interneurons), and
the median log amplitude. Cell layers (pyramidale, granule layer, hilus) carry most units; interneuron-rich
strata change the narrow fraction. Written to units.npz in the shard; NaN where a source has no sort.
  ibl             clusters (depths, metrics: label, firing_rate; amps) from IBL's public server (ONE)
  allen_vc_raw    Visual Coding session NWB units (peak_channel_id -> probe_vertical_position)
  allen_vbn       Visual Behavior session NWB units (same columns)
  openscope_dandi older sets: the session NWB beside the probe files; newer sets: units 'depth' and
                  'device_name' in the same file
  steinmetz       clusters.* from the extracted release on temp
"""
import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg  # noqa: E402

NAMES = ['units_n', 'units_rate', 'units_narrow', 'units_amp']
_CACHE = {}


def per_row(row_y, unit_y, good, rate, width_ms, amp):
    """Features per row from unit positions (same frame as the rows' axial_um)."""
    R = len(row_y)
    F = np.zeros((R, 4), np.float32)
    F[:, 3] = np.nan
    if len(unit_y) == 0:
        return F
    j = np.abs(row_y[:, None] - unit_y[None, :])
    near = np.argmin(j, axis=0)
    ok = j[near, np.arange(len(unit_y))] <= 15.0
    for r in range(R):
        m = ok & (near == r)
        g = m & good
        F[r, 0] = np.log1p(g.sum())
        F[r, 1] = np.log1p(np.nansum(rate[g])) if g.any() else 0.0
        F[r, 2] = float(np.mean(width_ms[g] < 0.4)) if g.any() and np.isfinite(width_ms[g]).any() else 0.0
        F[r, 3] = float(np.nanmedian(np.log(np.maximum(amp[m], 1e-9)))) if m.any() and np.isfinite(amp[m]).any() \
            else np.nan
    return F


def _nwb_units_allen(url, probe_filter):
    """(y, good, rate, width_ms, amp) for units of one probe in an Allen-layout session NWB."""
    from sexton.nwb import NWB
    key = url
    if key not in _CACHE:
        n = NWB(url)
        try:
            u = n.h['units']
            pc = np.asarray(u['peak_channel_id'][()], int)
            rate = np.asarray(u['firing_rate'][()], float)
            q = np.array([x.decode() if isinstance(x, bytes) else str(x) for x in u['quality'][()]]) \
                if 'quality' in u else np.array(['good'] * len(pc))
            wd = np.asarray(u['waveform_duration'][()], float) if 'waveform_duration' in u else np.full(len(pc), np.nan)
            amp = np.asarray(u['amplitude'][()], float) if 'amplitude' in u else np.full(len(pc), np.nan)
            ids = np.asarray(n.el_numeric('id'), int)
            vy = np.asarray(n.el_numeric('probe_vertical_position'), float)
            pid = n.el_numeric('probe_id')
            grp = n.el_groups()
            _CACHE[key] = (pc, rate, q, wd, amp, dict(zip(ids, range(len(ids)))), vy,
                           None if pid is None else np.asarray(pid), grp)
        finally:
            n.close()
    pc, rate, q, wd, amp, pos, vy, pid, grp = _CACHE[key]
    idx = np.array([pos.get(int(c), -1) for c in pc])
    ok = idx >= 0
    keep = ok.copy()
    for k in np.flatnonzero(ok):
        e = idx[k]
        val = str(pid[e]) if pid is not None else ''
        keep[k] = probe_filter(val, str(grp[e]))
    y = np.where(keep, vy[np.clip(idx, 0, len(vy) - 1)], np.nan)
    m = keep & np.isfinite(y)
    return y[m], (q[m] == 'good'), rate[m], wd[m], amp[m] * 1e6 if np.nanmedian(amp[m]) < 1e-2 else amp[m]


def feats_allen_vc(meta):
    s = meta['spec']
    url = ('https://allen-brain-observatory.s3.us-west-2.amazonaws.com/visual-coding-neuropixels/ecephys-cache/'
           'session_%s/session_%s.nwb') % (s['session'], s['session'])
    return _nwb_units_allen(url, lambda pid, g: pid == str(s['probe']))


def feats_allen_vbn(meta):
    s = meta['spec']
    url = ('https://visual-behavior-neuropixels-data.s3.us-west-2.amazonaws.com/visual-behavior-neuropixels/'
           'behavior_ecephys_sessions/%s/ecephys_session_%s.nwb') % (s['session'], s['session'])
    return _nwb_units_allen(url, lambda pid, g: pid == str(s.get('insertion_id')) or g == str(s['probe']))


def feats_openscope(meta):
    from sexton.nwb import NWB, asset_url, dandi_assets
    s = meta['spec']
    path = s['path']
    if 'probe-' in path:  # older layout: the session file beside the probe files
        d = s['dandiset']
        key = ('assets', d)
        if key not in _CACHE:
            _CACHE[key] = [a for a in dandi_assets(d) if a['path'].endswith('.nwb') and 'probe-' not in a['path']]
        sub = path.split('/')[0]
        ses = path.split('/')[-1].split('_')[1]
        cand = [a for a in _CACHE[key] if a['path'].startswith(sub + '/') and ses in a['path']]
        if not cand:
            return None
        url = asset_url(cand[0]['asset_id'])
        return _nwb_units_allen(url, lambda pid, g: g == str(s['probe']))
    # newer layout: units with depth and device name in the same session file
    url = asset_url(s['asset_id'])
    if url not in _CACHE:
        n = NWB(url)
        try:
            u = n.h['units']
            dev = np.array([x.decode() if isinstance(x, bytes) else str(x) for x in u['device_name'][()]])
            dep = np.asarray(u['depth'][()], float)
            rate = np.asarray(u['firing_rate'][()], float)
            qc = np.asarray(u['default_qc'][()], bool) if 'default_qc' in u else np.ones(len(dep), bool)
            p2v = np.asarray(u['peak_to_valley'][()], float) * 1e3 if 'peak_to_valley' in u else np.full(len(dep), np.nan)
            amp = np.asarray(u['amplitude'][()], float) if 'amplitude' in u else np.full(len(dep), np.nan)
            _CACHE[url] = (dev, dep, rate, qc, p2v, amp)
        finally:
            n.close()
    dev, dep, rate, qc, p2v, amp = _CACHE[url]
    m = np.array([d.lower() == str(s['probe']).lower() for d in dev])
    return dep[m], qc[m], rate[m], p2v[m], amp[m]


_ONE = None


def feats_ibl(meta):
    global _ONE
    from sexton.sources.ibl import one
    s = meta['spec']
    o = one()
    eid, pname = o.pid2eid(s['pid'])
    if eid is None:
        return None
    for coll in ('alf/%s/pykilosort' % pname, 'alf/%s' % pname):
        try:
            c = o.load_object(eid, 'clusters', collection=coll, attribute=['depths', 'metrics', 'amps'])
            break
        except Exception:  # noqa: BLE001
            c = None
    if c is None:
        return None
    y = np.asarray(c['depths'], float)
    met = c['metrics']
    good = np.asarray(met['label'], float) >= 1.0 if 'label' in met else np.ones(len(y), bool)
    rate = np.asarray(met['firing_rate'], float) if 'firing_rate' in met else np.full(len(y), np.nan)
    amp = np.asarray(c['amps'], float) * 1e6 if 'amps' in c else np.full(len(y), np.nan)
    return y, good, rate, np.full(len(y), np.nan), amp


def feats_steinmetz(meta):
    s = meta['spec']
    ext = s['ext']
    pi = int(s['probe_index'])
    cp = np.load(os.path.join(ext, 'clusters.peakChannel.npy')).ravel().astype(int) - 1
    cprobe = np.load(os.path.join(ext, 'clusters.probes.npy')).ravel().astype(int)
    pos = np.load(os.path.join(ext, 'channels.sitePositions.npy'))
    ann = np.load(os.path.join(ext, 'clusters._phy_annotation.npy')).ravel()
    sp_cl = np.load(os.path.join(ext, 'spikes.clusters.npy'), mmap_mode='r').ravel()
    st = np.load(os.path.join(ext, 'spikes.times.npy'), mmap_mode='r').ravel()
    dur = float(st[-1] - st[0]) if len(st) else 1.0
    counts = np.bincount(np.asarray(sp_cl, int), minlength=len(cp))
    m = cprobe == pi
    y = pos[np.clip(cp[m], 0, len(pos) - 1), 1].astype(float)
    return y, ann[m] >= 2, counts[m] / max(dur, 1.0), np.full(m.sum(), np.nan), np.full(m.sum(), np.nan)


FUN = {'ibl': feats_ibl, 'allen_vc_raw': feats_allen_vc, 'allen_vbn': feats_allen_vbn,
       'openscope_dandi': feats_openscope, 'steinmetz': feats_steinmetz}


def one_shard(d):
    meta = json.load(open(os.path.join(d, 'meta.json')))
    src = meta['source']
    got = FUN[src](meta)
    if got is None:
        return 'no sort'
    y, good, rate, wd, amp = got
    r = np.load(os.path.join(d, 'rows.npz'))
    F = per_row(np.asarray(r['axial_um'], float), np.asarray(y, float), np.asarray(good, bool),
                np.asarray(rate, float), np.asarray(wd, float), np.asarray(amp, float))
    tmp = os.path.join(d, 'units.tmp.npz')
    np.savez(tmp, F=F, names=np.array(NAMES), n_units=int(len(y)), version='units-1')
    os.replace(tmp, os.path.join(d, 'units.npz'))
    return 'ok %d units' % len(y)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--source', default=','.join(FUN))
    ap.add_argument('--shard', default='0/1')
    ap.add_argument('--redo', action='store_true')
    a = ap.parse_args()
    i, n = (int(v) for v in a.shard.split('/'))
    dirs = []
    for s in a.source.split(','):
        sd = os.path.join(cfg.SHARDS, s)
        if os.path.isdir(sd):
            dirs += [os.path.join(sd, u) for u in sorted(os.listdir(sd)) if not u.endswith('.partial')]
    dirs = dirs[i::n]
    t0 = time.time()
    ok = 0
    for k, d in enumerate(dirs):
        if not a.redo and os.path.exists(os.path.join(d, 'units.npz')):
            continue
        try:
            msg = one_shard(d)
            ok += msg.startswith('ok')
        except Exception as e:  # noqa: BLE001
            msg = 'FAILED %s: %s' % (type(e).__name__, str(e)[:200])
        if k % 25 == 0 or msg.startswith('FAILED'):
            print(time.strftime('%H:%M:%S'), '%d/%d' % (k + 1, len(dirs)), os.path.basename(d), msg, flush=True)
    print('units for %d of %d shards in %.0f s' % (ok, len(dirs), time.time() - t0), flush=True)


if __name__ == '__main__':
    main()
