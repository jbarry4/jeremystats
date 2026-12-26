# -*- coding: utf-8 -*-
"""Build one Sexton shard from a reader (SEXTON_V3_PLAN.md section 2).

A reader is any object with:
  fs, n_samples          the LFP source's rate and length (samples)
  rows                   list of dicts, dorsal first: axial_um (height on the shank, decreasing down the
                         list), ccf (AP, DV, LR um or NaN), label (author layer name or None),
                         region (free-text region or None), bad (bool), mua (float or NaN)
  awake                  list of (s0, s1) source sample ranges that are awake
  read(s0, s1)           rows x samples float32 volts (sites of a row already averaged)
  has_fast, fast_fs, fast_is_ap, read_fast(t0, t1)   optional fast band (seconds in source time)
  info                   dict of provenance (asset ids, versions, digests) for meta.json
  close()

Steps: stream up to STREAM_S awake seconds in 60 s chunks (notch, resample to 1,250 Hz) into a v2-format
pack in scratch; run v2's features on it; choose N_WIN windows (half high theta/delta, half low); copy the
fast band for N_WIN_FAST of them; attach labels; check; then copy into the store and rename (atomic).
"""
import json
import os
import shutil
import sys
import time

import numpy as np

from . import cfg, labels, prep
from .util import code_hashes, log, rmtree_quiet, safe, sha256_array, write_json


class Interrupted(Exception):
    pass


class Unusable(Exception):
    """The unit cannot make a shard (too little awake data, no rows); it is marked skipped, not failed."""


_FT = None


def v2_features():
    global _FT
    if _FT is None:
        for p in (cfg.V2, cfg.V1):
            if p not in sys.path:
                sys.path.insert(0, p)
        import features as FT  # noqa: E402  (v2)
        _FT = FT
    return _FT


def plan_chunks(awake, fs, total_s=cfg.STREAM_S, chunk_s=cfg.CHUNK_S):
    """Up to total_s seconds of awake time in chunks of at most chunk_s, spread evenly over the session."""
    pieces = []
    for a, b in sorted(awake):
        a, b = int(a), int(b)
        s = a
        while b - s >= int(10 * fs):
            e = min(b, s + int(chunk_s * fs))
            pieces.append((s, e))
            s = e
    if not pieces:
        return []
    tot = sum(e - s for s, e in pieces) / fs
    if tot <= total_s:
        return pieces
    k = int(np.ceil(total_s / chunk_s))
    idx = np.unique(np.linspace(0, len(pieces) - 1, k).round().astype(int))
    return [pieces[i] for i in idx]


def build(unit, reader, stop=lambda: False):
    """Make the shard for one unit spec. Returns an info dict; raises on failure."""
    t_start = time.time()
    source = unit['source']
    uid = safe(unit['unit'])
    work = os.path.join(cfg.TMP, 'work', safe(source), uid)
    rmtree_quiet(work)
    os.makedirs(work, exist_ok=True)
    try:
        if getattr(reader, 'lfp_absent', False):
            return _build_fast_only(unit, reader, work, stop, t_start)
        return _build(unit, reader, work, stop, t_start)
    finally:
        rmtree_quiet(work)


def _labels_for(unit, rows):
    kind = unit.get('label_kind', 'none')
    n = len(rows)
    layer = np.full(n, -1, int)
    sub = np.full(n, -1, int)
    reg = np.full(n, -1, int)
    unknown = []
    ccf = np.array([r.get('ccf', [np.nan] * 3) for r in rows], float).reshape(n, 3)
    if kind == 'ccf':
        layer, sub, reg = labels.from_ccf(ccf)
    elif kind == 'author':
        layer, sub, reg, unknown = labels.from_author([r.get('label') or '' for r in rows],
                                                      unit.get('label_scheme', 'aery'))
    elif kind == 'acronym':
        sub, reg = labels.from_acronyms([r.get('acr') or '' for r in rows])
    elif kind == 'region':
        for i, r in enumerate(rows):
            nm = r.get('region') or ''
            if nm:
                sub[i], reg[i] = labels.from_region_name(nm)
    for i, r in enumerate(rows):  # landmark rows (e.g. the authors' hilus channel) claim that one lamina
        if r.get('landmark') == 'hil' and layer[i] < 0:
            layer[i] = labels.common().CI['hil']
            sub[i], reg[i] = labels.SI['DG'], labels.RI['HIP']
    return layer, sub, reg, unknown, ccf


def _build_fast_only(unit, reader, work, stop, t_start):
    """Spike-band-only sources (MAP): no LFP, so no v2 features; windows come in blocks the reader can
    fetch cheaply (reader.fast_blocks() -> list of (t0, t1) seconds), and each window keeps only the
    HF and MUA envelopes."""
    source = unit['source']
    uid = safe(unit['unit'])
    rows = reader.rows
    R = len(rows)
    if R < 4:
        raise Unusable('only %d rows' % R)
    axial = np.array([r['axial_um'] for r in rows], float)
    win_s = cfg.WIN_N / cfg.FS
    starts = []
    for b0, b1 in reader.fast_blocks():
        t = b0 + 0.3
        while t + win_s + 0.3 <= b1 and len(starts) < int(unit.get('n_fast', cfg.N_WIN_FAST)):
            starts.append(t)
            t += win_s
    if len(starts) < 10:
        raise Unusable('only %d fast windows' % len(starts))
    F = np.zeros((len(starts), 2, R, cfg.WIN_FAST_N), np.float16)
    pad = 0.2
    t = time.time()
    for j, t0 in enumerate(starts):
        if stop():
            raise Interrupted()
        Xf = reader.read_fast(t0 - pad, t0 + win_s + pad)
        E = prep.envelopes(Xf, reader.fast_fs, is_ap_band=bool(getattr(reader, 'fast_is_ap', False)))
        o = int(round(pad * cfg.FAST_FS))
        seg = E[:, :, o:o + cfg.WIN_FAST_N]
        if seg.shape[-1] < cfg.WIN_FAST_N:
            seg = np.pad(seg, ((0, 0), (0, 0), (0, cfg.WIN_FAST_N - seg.shape[-1])), mode='edge')
        F[j] = np.clip(seg * 1e6, -6e4, 6e4).astype(np.float16)
    t_fast = time.time() - t
    layer, sub, reg, unknown, ccf = _labels_for(unit, rows)
    mua = F[:, 1].astype(np.float32).mean(axis=(0, 2))
    bad = mua < 0.05 * np.median(mua[mua > 0]) if (mua > 0).any() else np.zeros(R, bool)
    sdir = os.path.join(work, 'shard')
    os.makedirs(sdir)
    np.save(os.path.join(sdir, 'win_fast.npy'), F)
    np.savez(os.path.join(sdir, 'rows.npz'), axial_um=axial, depth_um=axial[0] - axial, ccf=ccf, bad=bad,
             mua=mua, layer=layer, subfield=sub, region=reg,
             label_text=np.array([str(r.get('label') or r.get('acr') or '') for r in rows]),
             grid_row=np.clip(np.round((axial[0] - axial) / cfg.GRID_UM).astype(int), 0, None),
             row_std_uv=np.zeros(R, np.float32))
    np.savez(os.path.join(sdir, 'windows.npz'), start_pack=np.full(len(starts), -1, np.int64),
             t_source_s=np.asarray(starts), theta_delta=np.full(len(starts), np.nan, np.float32),
             fast_index=np.arange(len(starts), dtype=np.int32), ref_row=-1)
    meta = {'unit': unit['unit'], 'source': source, 'spec': unit, 'n_rows': R, 'n_windows': 0,
            'n_fast': int(len(starts)), 'lfp': False, 'win_n': cfg.WIN_N, 'fs': cfg.FS,
            'fast_units': 'microvolts (float16) at %g Hz: [HF 300-600 Hz, MUA 600-6000 Hz] envelopes' % cfg.FAST_FS,
            'fast_fs_stored': cfg.FAST_FS, 'win_fast_n': cfg.WIN_FAST_N, 'source_fs': 0.0,
            'fast_fs': float(reader.fast_fs), 'fast_is_ap_band': bool(getattr(reader, 'fast_is_ap', False)),
            'unknown_labels': unknown, 'provenance': getattr(reader, 'info', {}), 'code': code_hashes(),
            'made': time.strftime('%Y-%m-%d %H:%M:%S')}
    write_json(os.path.join(sdir, 'meta.json'), meta)
    final = os.path.join(cfg.SHARDS, safe(source), uid)
    part = final + '.partial'
    rmtree_quiet(part)
    os.makedirs(os.path.dirname(final), exist_ok=True)
    shutil.copytree(sdir, part)
    rmtree_quiet(final)
    os.replace(part, final)
    size = sum(os.path.getsize(os.path.join(final, f)) for f in os.listdir(final))
    info = {'rows': R, 'windows': 0, 'fast': int(len(starts)), 'bytes_stored': int(size),
            'bytes_read': int(getattr(reader, 'bytes_read', 0) or 0), 't_fast': round(t_fast, 1),
            't_total': round(time.time() - t_start, 1),
            'labels': {'layer_rows': int((layer >= 0).sum()), 'sub_rows': int((sub >= 0).sum())}}
    log(source, unit['unit'], 'fast-only shard', info)
    return info


def _build(unit, reader, work, stop, t_start):
    source = unit['source']
    uid = safe(unit['unit'])
    rows = reader.rows
    R = len(rows)
    if R < 4:
        raise Unusable('only %d rows' % R)
    axial = np.array([r['axial_um'] for r in rows], float)
    if np.any(np.diff(axial) >= 0):
        raise ValueError('rows must run dorsal to ventral (axial decreasing)')
    state_filter = getattr(reader, 'state_filter', None)
    # without behavior or lab scoring, twice the time is streamed and the sleep-like part is cut afterwards
    chunks = plan_chunks(reader.awake, reader.fs, total_s=cfg.STREAM_S * (2 if state_filter else 1))
    if not chunks:
        raise Unusable('no awake stretch of 10 s or more')
    # ------------------------------------------------------------ 1. stream LFP into a pack
    parts, segs, cmap = [], [], []
    pos = 0
    t_read = 0.0
    for s0, s1 in chunks:
        if stop():
            raise Interrupted()
        t = time.time()
        X = reader.read(s0, s1)
        t_read += time.time() - t
        if X.shape[-1] < int(2 * reader.fs):  # a reader can return less than asked (a file shorter than its header)
            continue
        if not parts:  # a wrong scale shows in the first chunk: fail now, not after 20 minutes of streaming
            med = float(np.median(np.abs(X))) if X.size else 0.0
            if med > 5e-3 or (X.size and med < 1e-8 and np.abs(X).max() > 0):
                raise ValueError('implausible LFP scale: median |x| = %.3g V' % med)
        # resample first, then notch at 1,250 Hz: every mains harmonic notched (50-180 Hz) sits below the new
        # Nyquist, so the result is the same as notching first, at a fraction of the cost for 30 kHz sources
        Y = prep.notch_mains(prep.to_fs(X, reader.fs, cfg.FS), cfg.FS)
        q = np.clip(np.rint(Y / cfg.LFP_SCALE), -32767, 32767).astype(np.int16)
        parts.append(q)
        segs.append([pos, pos + q.shape[1]])
        cmap.append((pos, s0 / reader.fs))
        pos += q.shape[1]
    if state_filter == 'lfp_emg':
        runs = prep.awake_runs(parts, cfg.LFP_SCALE)
        t_starts = [t for _, t in cmap]
        parts2, segs, cmap = [], [], []
        pos = 0
        for ci, rr in enumerate(runs):
            for a, b in rr:
                q = parts[ci][:, a:b]
                parts2.append(q)
                segs.append([pos, pos + q.shape[1]])
                cmap.append((pos, t_starts[ci] + a / cfg.FS))
                pos += q.shape[1]
        if not parts2:
            raise Unusable('no awake-looking stretch (delta/theta/EMG rule)')
        awake_frac = pos / max(1, sum(p.shape[1] for p in parts))
        parts = parts2
        # keep at most STREAM_S seconds
        tot = 0
        keep = []
        for p in parts:
            if tot >= cfg.STREAM_S * cfg.FS:
                break
            keep.append(p)
            tot += p.shape[1]
        parts, segs, cmap = keep, segs[:len(keep)], cmap[:len(keep)]
        log(source, unit['unit'], 'awake by the LFP/EMG rule: %.0f%% of %d chunks' % (100 * awake_frac, len(chunks)))
    L = np.concatenate(parts, axis=1)
    del parts
    seconds = L.shape[1] / cfg.FS
    if seconds < 120:
        raise Unusable('only %.0f s of awake signal' % seconds)
    lpath = os.path.join(work, 'pack.lfp.npy')
    np.save(lpath, L)
    ccf = np.array([r.get('ccf', [np.nan] * 3) for r in rows], float).reshape(R, 3)
    bad = np.array([bool(r.get('bad', False)) for r in rows])
    mua = np.array([float(r.get('mua', np.nan)) for r in rows])
    meta_v2 = {'dataset': source, 'rid': uid, 'subject': unit.get('subject'), 'session': unit.get('session'),
               'probe': unit.get('probe'), 'insertion': unit['unit'], 'lab': unit.get('lab', source),
               'precision': unit.get('precision'), 'error_um': unit.get('error_um'),
               'label_source': 'ccf' if unit.get('label_kind') == 'ccf' else unit.get('label_kind', 'none'),
               'probe_model': unit.get('probe_model'), 'state': unit.get('state', 'awake'),
               'source_fs': float(reader.fs)}
    ppath = os.path.join(work, 'pack.npz')
    np.savez(ppath, meta=json.dumps(meta_v2), axial_um=axial, ccf=ccf, bad=bad, mua=mua,
             segs=np.asarray(segs, np.int64), fs=float(cfg.FS), scale=float(cfg.LFP_SCALE), lfp_file=lpath,
             truth=json.dumps({}))
    # ------------------------------------------------------------ 2. v2 features (summary, events, landmarks)
    if stop():
        raise Interrupted()
    FT = v2_features()
    fpath = os.path.join(work, 'features.npz')
    t = time.time()
    fmsg = FT.compute(ppath, fpath)
    t_feat = time.time() - t
    fz = np.load(fpath, allow_pickle=False)
    finfo = json.loads(str(fz['info']))
    gdepth = np.asarray(fz['depth'], float)
    rdepth = axial[0] - axial
    grid_of_row = np.clip(np.round(rdepth / cfg.GRID_UM).astype(int), 0, len(gdepth) - 1)
    ref_g = finfo.get('theta_ref_row')
    ref_r = int(np.argmin(np.abs(rdepth - gdepth[ref_g]))) if ref_g is not None else R // 2
    if bad[ref_r]:
        good = np.flatnonzero(~bad)
        ref_r = int(good[np.argmin(np.abs(good - ref_r))]) if len(good) else ref_r
    # ------------------------------------------------------------ 3. windows
    seg_b = [(a, b) for a, b in segs]
    starts = prep.pick_windows(seg_b, L.shape[1], cfg.WIN_N, cfg.N_WIN,
                               scores=lambda s: prep.theta_delta(L[ref_r, s:s + cfg.WIN_N].astype(np.float64), cfg.FS))
    if len(starts) < 20:
        raise Unusable('only %d windows' % len(starts))
    W = np.stack([L[:, s:s + cfg.WIN_N] for s in starts], 0)  # (N, R, WIN_N) int16
    td = np.array([prep.theta_delta(L[ref_r, s:s + cfg.WIN_N].astype(np.float64), cfg.FS) for s in starts])
    seg_of = np.searchsorted(np.array([a for a, _ in segs]), starts, side='right') - 1
    t_src = np.array([cmap[k][1] + (s - cmap[k][0]) / cfg.FS for s, k in zip(starts, seg_of)])
    # ------------------------------------------------------------ 4. fast streams
    fast = None
    fast_idx = np.zeros(0, int)
    t_fast = 0.0
    if getattr(reader, 'has_fast', False):
        k = min(int(unit.get('n_fast', cfg.N_WIN_FAST)), len(starts))
        fast_idx = np.unique(np.linspace(0, len(starts) - 1, k).round().astype(int))
        F = np.zeros((len(fast_idx), 2, R, cfg.WIN_FAST_N), np.float16)
        pad = 0.2
        t = time.time()
        for j, wi in enumerate(fast_idx):
            if stop():
                raise Interrupted()
            t0 = t_src[wi] - pad
            Xf = reader.read_fast(t0, t0 + cfg.WIN_N / cfg.FS + 2 * pad)
            E = prep.envelopes(Xf, reader.fast_fs, is_ap_band=bool(getattr(reader, 'fast_is_ap', False)))
            o = int(round(pad * cfg.FAST_FS))
            seg = E[:, :, o:o + cfg.WIN_FAST_N]
            if seg.shape[-1] < cfg.WIN_FAST_N:
                seg = np.pad(seg, ((0, 0), (0, 0), (0, cfg.WIN_FAST_N - seg.shape[-1])), mode='edge')
            F[j] = np.clip(seg * 1e6, -6e4, 6e4).astype(np.float16)  # microvolts
        t_fast = time.time() - t
        fast = F
    # ------------------------------------------------------------ 5. labels
    # (a region name for a whole probe says "somewhere along here", not "every row": it stays a unit-level
    # claim in meta['region_claim'] and no row gets a label from it)
    layer, sub, reg, unknown, _ = _labels_for(unit, rows)
    label_text = np.array([str(r.get('label') or r.get('region') or r.get('acr') or '') for r in rows])
    # ------------------------------------------------------------ 6. checks
    sat = float(np.mean(np.abs(W) >= 32767))
    rstd = W.reshape(len(W), R, -1).astype(np.float32).std(axis=(0, 2)) * cfg.LFP_SCALE * 1e6  # uV
    flat = rstd < 1.0
    if sat > 0.01:
        raise ValueError('%.2f%% of samples clipped' % (100 * sat))
    if (flat & ~bad).sum() > 0.5 * R:
        raise ValueError('most rows are flat')
    # ------------------------------------------------------------ 7. write the shard (scratch, then the store)
    sdir = os.path.join(work, 'shard')
    os.makedirs(sdir)
    np.save(os.path.join(sdir, 'win_lfp.npy'), W)
    if fast is not None:
        np.save(os.path.join(sdir, 'win_fast.npy'), fast)
    shutil.copy2(fpath, os.path.join(sdir, 'features.npz'))
    np.savez(os.path.join(sdir, 'rows.npz'), axial_um=axial, depth_um=rdepth, ccf=ccf, bad=bad | flat, mua=mua,
             layer=layer, subfield=sub, region=reg, label_text=label_text, grid_row=grid_of_row,
             row_std_uv=rstd.astype(np.float32))
    np.savez(os.path.join(sdir, 'windows.npz'), start_pack=np.asarray(starts, np.int64), t_source_s=t_src,
             theta_delta=td.astype(np.float32), fast_index=fast_idx.astype(np.int32), ref_row=ref_r)
    meta = {'unit': unit['unit'], 'source': source, 'spec': unit, 'n_rows': R, 'n_windows': int(len(W)),
            'n_fast': int(len(fast_idx)), 'win_n': cfg.WIN_N, 'fs': cfg.FS, 'lfp_scale_v': cfg.LFP_SCALE,
            'fast_units': 'microvolts (float16) at %g Hz: [HF 300-600 Hz, MUA 600-6000 Hz] envelopes' % cfg.FAST_FS,
            'fast_fs_stored': cfg.FAST_FS, 'win_fast_n': cfg.WIN_FAST_N,
            'source_fs': float(reader.fs), 'fast_fs': float(getattr(reader, 'fast_fs', 0) or 0),
            'nyquist_hz': float(reader.fs) / 2, 'seconds_streamed': seconds, 'chunks': len(chunks),
            'features': fmsg, 'features_info': {k: finfo.get(k) for k in ('n_ripples', 'n_ds', 'landmarks',
                                                                          'ripple_row', 'hilus_row', 'theta_ref_row',
                                                                          'n_theta_windows', 'n_nontheta_windows')},
            'unknown_labels': unknown, 'clipped_fraction': sat, 'flat_rows': int(flat.sum()),
            'region_claim': (dict(zip(('subfield', 'region'), labels.from_region_name(unit['region'])),
                                  text=unit['region']) if unit.get('region') else None),
            'provenance': getattr(reader, 'info', {}), 'code': code_hashes(),
            'digest_win_lfp': sha256_array(W), 'made': time.strftime('%Y-%m-%d %H:%M:%S')}
    write_json(os.path.join(sdir, 'meta.json'), meta)
    final = os.path.join(cfg.SHARDS, safe(source), uid)
    part = final + '.partial'
    rmtree_quiet(part)
    os.makedirs(os.path.dirname(final), exist_ok=True)
    shutil.copytree(sdir, part)
    rmtree_quiet(final)
    os.replace(part, final)
    size = sum(os.path.getsize(os.path.join(final, f)) for f in os.listdir(final))
    info = {'rows': R, 'windows': int(len(W)), 'fast': int(len(fast_idx)), 'seconds': round(seconds, 1),
            'bytes_stored': int(size), 'bytes_read': int(getattr(reader, 'bytes_read', 0) or 0),
            't_read': round(t_read, 1), 't_features': round(t_feat, 1), 't_fast': round(t_fast, 1),
            't_total': round(time.time() - t_start, 1), 'features': fmsg,
            'labels': {'layer_rows': int((layer >= 0).sum()), 'sub_rows': int((sub >= 0).sum()),
                       'unknown': unknown}}
    log(source, unit['unit'], 'shard', info)
    return info
