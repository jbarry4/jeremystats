# -*- coding: utf-8 -*-
"""Every public recording in one shape: a "pack" per probe shank.

    python -I packs.py <dataset> [--workers N] [--limit N]
    datasets: ibl steinmetz allen_vc openscope allen_vbn huszar dvorak all

A pack is E:\\Sexton Data\\packs\\<dataset>\\<rid>.npz holding
  meta      json: dataset, subject, session, probe, precision, error_um,
            label_source (ccf / landmark / none), notes
  axial_um  (R,) each row's height on the shank; row 0 is the most dorsal
  ccf       (R, 3) AP, DV, LR in um (NaN where the source has none)
  bad       (R,) rows to interpolate over
  mua       (R,) units or spikes per row where the source has them, else NaN
  segs      (K, 2) sample ranges of awake LFP inside the lfp file
  scale     volts per stored count;  fs  sampling rate (Hz)
  lfp_file  the int16 (R, T) array, row 0 dorsal (IBL packs point at the raw
            LF file on E: instead of copying it)
Rows run from 0.5 mm above the hippocampus to 0.5 mm below it; at most 40
minutes of awake LFP. The two sites of a Neuropixels row are averaged.
"""
import argparse
import glob
import json
import os
import shutil
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd
from scipy import signal

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths as P  # noqa: E402


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def out_paths(dataset, rid):
    d = os.path.join(P.PACKS, dataset)
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, rid + '.npz'), os.path.join(d, rid + '.lfp.npy')


def have(dataset, rid):
    return os.path.exists(out_paths(dataset, rid)[0])


def save(dataset, rid, meta, axial, ccf, segs, fs, scale, lfp_file, bad=None, mua=None, truth=None):
    npz, _ = out_paths(dataset, rid)
    R = len(axial)
    meta = dict(meta, rid=rid, dataset=dataset, n_rows=R, made=time.strftime('%Y-%m-%d %H:%M'))
    np.savez(npz + '.tmp.npz', meta=json.dumps(meta), axial_um=np.asarray(axial, float),
             ccf=np.asarray(ccf, float), bad=np.zeros(R, bool) if bad is None else np.asarray(bad, bool),
             mua=np.full(R, np.nan) if mua is None else np.asarray(mua, float),
             segs=np.asarray(segs, np.int64).reshape(-1, 2), fs=float(fs), scale=float(scale),
             lfp_file=str(lfp_file), truth=json.dumps(truth or {}))
    os.replace(npz + '.tmp.npz', npz)


def write_lfp(path, blocks, R, scale):
    """blocks: iterable of float32 (R, n) arrays in volts. Returns samples written."""
    tmp = path + '.part'
    chunks = []
    n = 0
    with open(tmp, 'wb') as f:
        for B in blocks:
            q = np.clip(np.rint(B / scale), -32767, 32767).astype(np.int16)
            chunks.append(q.shape[1])
            n += q.shape[1]
            f.write(np.ascontiguousarray(q.T).tobytes())  # time-major while streaming
    # store row-major (R, T): rewrite once (packs are at most ~1 GB)
    raw = np.fromfile(tmp, dtype=np.int16).reshape(n, R)
    np.save(path, np.ascontiguousarray(raw.T))
    os.remove(tmp)
    return n


def hpf_window(axial, in_hpf):
    """Rows within MARGIN of the hippocampal sites (axial in um)."""
    h = axial[in_hpf]
    if not len(h):
        return np.zeros(len(axial), bool)
    return (axial >= h.min() - P.MARGIN_UM) & (axial <= h.max() + P.MARGIN_UM)


def rows_from_sites(axial, ccf, values=None):
    """Average sites that share a height. Returns unique heights (dorsal first) and per-row means."""
    uy = np.unique(axial)[::-1]
    idx = [np.flatnonzero(axial == y) for y in uy]
    rc = np.array([np.nanmean(ccf[i], axis=0) if np.isfinite(ccf[i]).any() else [np.nan] * 3 for i in idx])
    return uy, idx, rc


# ------------------------------------------------------------------ IBL
def ibl_jobs():
    ins = pd.read_csv(os.path.join(P.CAT, 'insertions.csv'))
    ins = ins[(ins.dataset == 'ibl') & (ins.n_hpf >= 10)]
    return [r for _, r in ins.iterrows() if os.path.exists(os.path.join(P.IBL_RAW, r['insertion'] + '.json'))]


_SITES = {}


def sites_for(dataset):
    if dataset not in _SITES:
        s = pd.read_parquet(os.path.join(P.CAT, 'sites.parquet'))
        _SITES[dataset] = s[s.dataset == dataset]
    return _SITES[dataset]


def build_ibl(r):
    pid = r['insertion']
    if have('ibl', pid):
        return 'have'
    m = json.load(open(os.path.join(P.IBL_RAW, pid + '.json')))
    s = sites_for('ibl')
    s = s[s.insertion == pid]
    ccf = []
    mua = []
    feats = ibl_feats()
    f = feats.get(pid)
    for chans in m['row_channels']:
        g = s[s.channel.isin(chans)]
        ccf.append(g[['ap', 'dv', 'lr']].mean().to_numpy(float) if len(g) else [np.nan] * 3)
        if f is not None:
            mua.append(float(f.loc[f.index.intersection(chans)].sum()) if len(f) else np.nan)
    meta = {'subject': r['subject'], 'session': r['session'], 'probe': m['probe'], 'insertion': pid,
            'lab': str(r['subject']).split('/')[0], 'precision': r['precision'], 'error_um': float(r['error_um']),
            'label_source': 'ccf', 'probe_model': r['probe_model'], 'state': 'awake head-fixed task + passive',
            'source_fs': m['fs_raw']}
    segs = [[0, m['n_samples']]]
    save('ibl', pid, meta, m['rows_axial_um'], ccf, segs, m['fs'], m['volts_per_count'],
         os.path.join(P.IBL_RAW, pid + '.npy'), mua=mua if f is not None else None)
    return 'ok'


_IBLF = {}


def ibl_feats():
    """Spike counts per channel from IBL's raw_ephys_features (index: channel)."""
    if not _IBLF:
        fs = glob.glob(os.path.join(P.IBL_DIR, '**', 'raw_ephys_features.pqt'), recursive=True)
        if fs:
            f = pd.read_parquet(fs[0])
            if 'pid' not in f.columns:
                f = f.reset_index()
            for pid, g in f.groupby('pid'):
                _IBLF[pid] = g.set_index('channel')['spike_count'].fillna(0)
        _IBLF['_loaded'] = True
    return _IBLF


# ------------------------------------------------------------------ Steinmetz
def stein_jobs():
    s = sites_for('steinmetz')
    return [{'insertion': ins} for ins, g in s.groupby('insertion') if g.in_hpf.sum() >= 10]


def build_steinmetz(job):
    ins = job['insertion']
    if have('steinmetz', ins):
        return 'have'
    ses, pi = ins.rsplit('_probe', 1)
    pi = int(pi)
    ext = os.path.join(P.NETRAW, 'steinmetz2019', 'extracted', ses)
    probe = np.load(os.path.join(ext, 'channels.probe.npy')).ravel().astype(int)
    rawrow = np.load(os.path.join(ext, 'channels.rawRow.npy')).ravel().astype(int)
    pos = np.load(os.path.join(ext, 'channels.sitePositions.npy'))
    loc = pd.read_csv(os.path.join(ext, 'channels.brainLocation.tsv'), sep='\t')
    raw = pd.read_csv(os.path.join(ext, 'probes.rawFilename.tsv'), sep='\t')['rawFilename'].tolist()
    fn = raw[pi].replace('.imec.ap_CAR.bin', '.imec.lf.bin').replace('.imec.ap.bin', '.imec.lf.bin')
    lfp = os.path.join(P.NETRAW, 'steinmetz2019', 'lfp', ses, fn)
    if not os.path.exists(lfp):
        return 'no lfp'
    m = np.flatnonzero(probe == pi)
    ys = pos[m, 1].astype(float)
    ccf_s = loc[['ccf_ap', 'ccf_dv', 'ccf_lr']].to_numpy(float)[m]
    sites = sites_for('steinmetz')
    sites = sites[sites.insertion == ins]
    in_h = np.zeros(len(m), bool)
    hy = sites[sites.in_hpf].axial_um.to_numpy(float)
    keep_y = (ys >= hy.min() - P.MARGIN_UM) & (ys <= hy.max() + P.MARGIN_UM)
    uy = np.unique(ys[keep_y])[::-1]
    groups = [m[(ys == y)] for y in uy]
    ccf = np.array([np.nanmean(ccf_s[ys == y], axis=0) for y in uy])
    fs = 2500.0
    n = os.path.getsize(lfp) // (385 * 2)
    T = int(min(n, P.MAX_SECONDS * fs))
    a = int(max(0, (n - T) // 2))
    _, lpath = out_paths('steinmetz', ins)
    scale = 4.69e-6 / 4
    R = len(uy)

    def blocks():
        step = int(60 * fs)
        pad = int(fs)
        with open(lfp, 'rb') as fh:
            for s0 in range(a, a + T, step):
                s1 = min(a + T, s0 + step)
                r0, r1 = max(0, s0 - pad), min(n, s1 + pad)
                fh.seek(r0 * 385 * 2)
                blk = np.frombuffer(fh.read((r1 - r0) * 385 * 2), dtype='<i2').reshape(-1, 385)
                X = np.stack([blk[:, rawrow[g]].mean(axis=1) for g in groups], axis=0).astype(np.float32) * 4.69e-6
                D = signal.resample_poly(X, 1, 2, axis=1)
                i0 = (s0 - r0) // 2
                yield D[:, i0:i0 + (s1 - s0) // 2]
    ns = write_lfp(lpath, blocks(), R, scale)
    meta = {'subject': ses.split('_')[0], 'session': ses, 'probe': 'probe%d' % pi, 'insertion': ins,
            'lab': 'steinmetz2019', 'precision': 'Absolute', 'error_um': 88.7, 'label_source': 'ccf',
            'probe_model': 'NP3A', 'state': 'awake head-fixed task + passive', 'source_fs': fs,
            'frame_note': 'v1 found this set ~200 um shallower than the IBL frame'}
    save('steinmetz', ins, meta, uy, ccf, [[0, ns]], 1250.0, scale, lpath)
    return 'ok %d rows %d s' % (R, ns / 1250)


# ------------------------------------------------------------------ Allen-style NWB (VC, OpenScope, VBN)
def allen_nwb_pack(dataset, rid, nwb, meta, ccf_by_local=None):
    """ccf_by_local: {local channel index: (ap, dv, lr)} to use instead of the NWB's x/y/z
    (the Visual Coding LFP files carry z equal to y)."""
    import h5py
    _, lpath = out_paths(dataset, rid)
    with h5py.File(nwb, 'r') as h:
        acq = [k for k in h['acquisition'] if k.endswith('_lfp')][0]
        g = h['acquisition'][acq]
        g = g[[k for k in g if k.endswith('_data')][0]] if 'data' not in g else g
        D = g['data']
        ts = g['timestamps']
        conv = float(D.attrs.get('conversion', 1.0))
        eidx = g['electrodes'][:]
        e = h['general/extracellular_ephys/electrodes']
        ids = e['id'][:]
        loc = np.array([x.decode() if isinstance(x, bytes) else str(x) for x in e['location'][:]])
        vert = e['probe_vertical_position'][:].astype(float)
        xyz = np.stack([e['x'][:], e['y'][:], e['z'][:]], 1).astype(float)
        if ccf_by_local is not None:
            key = 'local_index' if 'local_index' in e else 'probe_channel_number' if 'probe_channel_number' in e else None
            if key is not None:
                li = e[key][:].astype(int)
                look = np.array([ccf_by_local.get(int(k), (np.nan, np.nan, np.nan)) for k in li], float)
                if np.isfinite(look).all(axis=1).mean() > 0.5:
                    xyz = look
        valid = e['valid_data'][:].astype(bool) if 'valid_data' in e else np.ones(len(ids), bool)
        # the LFP columns are a subset of the electrodes table
        rows_e = eidx
        lv = vert[rows_e]
        lloc = loc[rows_e]
        lxyz = xyz[rows_e]
        hpf = np.isin(lloc, HPF_ACR)
        if hpf.sum() < 5:
            return 'few hpf channels (%d)' % hpf.sum()
        keep = hpf_window(lv, hpf) & valid[rows_e]
        order = np.flatnonzero(keep)[np.argsort(-lv[keep], kind='stable')]
        uy, idx = np.unique(lv[order])[::-1], None
        groups = [order[lv[order] == y] for y in uy]
        ccf = np.array([np.nanmean(lxyz[gg], axis=0) for gg in groups])
        n = D.shape[0]
        # the median step of the first 20,000 stamps (a gap in the first stretch made the old
        # end-to-end estimate wrong for some OpenScope files)
        dt = float(np.median(np.diff(ts[:20000])))
        # most OpenScope files stamp the LFP in 30 kHz samples, not seconds
        fs = 30000.0 / dt if dt > 1.0 else 1.0 / dt
        T = int(min(n, P.MAX_SECONDS * fs))
        a = int(max(0, (n - T) // 2))
        cols = np.unique(np.concatenate(groups))
        cmap = {c: i for i, c in enumerate(cols)}
        R = len(uy)
        scale = 1e-6 / 4

        def blocks():
            step = int(60 * fs)
            for s0 in range(a, a + T, step):
                s1 = min(a + T, s0 + step)
                X = D[s0:s1, cols[0]:cols[-1] + 1][:, cols - cols[0]].astype(np.float32) * conv
                yield np.stack([X[:, [cmap[c] for c in gg]].mean(axis=1) for gg in groups], 0)
        ns = write_lfp(lpath, blocks(), R, scale)
    meta = dict(meta, source_fs=fs, label_source='ccf', state='awake head-fixed')
    save(dataset, rid, meta, uy, ccf, [[0, ns]], fs, scale, lpath)
    return 'ok %d rows %d s' % (R, ns / fs)


HPF_ACR = ['CA1', 'CA2', 'CA3', 'DG', 'DG-mo', 'DG-sg', 'DG-po', 'ProS', 'SUB', 'POST', 'PRE', 'PAR', 'HPF', 'IG',
           'FC', 'CA']


def allen_vc_jobs():
    fs = sorted(glob.glob(os.path.join(P.NETRAW, 'allen_visual_coding', 'session_*', 'probe_*_lfp.nwb')))
    return [{'nwb': f} for f in fs]


def build_allen_vc(job):
    f = job['nwb']
    ses = os.path.basename(os.path.dirname(f)).replace('session_', '')
    probe = os.path.basename(f).split('_')[1]
    rid = '%s_%s' % (ses, probe)
    if have('allen_vc', rid):
        return 'have'
    meta = {'subject': 'allen_vc_' + ses, 'session': ses, 'probe': probe, 'insertion': probe, 'lab': 'allen_vc',
            'precision': 'Accurate', 'error_um': 125.0, 'probe_model': 'NP1'}
    s = sites_for('allen_vc')
    s = s[s.insertion.astype(str) == probe]
    lut = {int(c): (a, d, l) for c, a, d, l in zip(s.channel, s.ap, s.dv, s.lr)}
    return allen_nwb_pack('allen_vc', rid, f, meta, ccf_by_local=lut)


def openscope_jobs():
    return [{'nwb': f} for f in sorted(glob.glob(os.path.join(P.NETRAW, 'dandi_000690', '*', '*_ecephys.nwb')))]


def build_openscope(job):
    f = job['nwb']
    b = os.path.basename(f).replace('.nwb', '')
    rid = b.replace('_ecephys', '')
    if have('openscope', rid):
        return 'have'
    sub = b.split('_')[0]
    meta = {'subject': sub, 'session': b.split('_')[1], 'probe': b.split('_')[2], 'insertion': rid,
            'lab': 'openscope', 'precision': 'Accurate', 'error_um': 125.0, 'probe_model': 'NP1'}
    return allen_nwb_pack('openscope', rid, f, meta)


# ------------------------------------------------------------------ Buzsaki (Huszar 000552)
def huszar_jobs():
    return [{'nwb': f} for f in sorted(glob.glob(os.path.join(P.NETRAW, 'buzsaki', 'dandi_000552', '**', '*.nwb'),
                                                  recursive=True))]


def build_huszar(job):
    import h5py
    f = job['nwb']
    base = os.path.basename(f).replace('.nwb', '')
    sub = base.split('_')[0].replace('sub-', '')
    ses = base.split('_')[1].replace('ses-', '')
    ep = pd.read_parquet(os.path.join(P.CAT, 'state_epochs.parquet'))
    ep = ep[(ep.dataset == 'buzsaki') & (ep.state == 'wake_free')]
    sess_keys = [s for s in ep.session.unique() if ses in str(s) or str(s) in base]
    wake = ep[ep.session.isin(sess_keys)][['start', 'stop']].to_numpy(float)
    out = []
    with h5py.File(f, 'r') as h:
        e = h['general/extracellular_ephys/electrodes']
        shank = e['shank'][:].astype(int)
        ry = e['rel_y'][:].astype(float)
        rx = e['rel_x'][:].astype(float)
        side = np.array([x.decode() if isinstance(x, bytes) else str(x) for x in e['probe_side'][:]]) \
            if 'probe_side' in e else np.array(['S'] * len(ry))
        badc = e['bad_channel'][:].astype(bool) if 'bad_channel' in e else np.zeros(len(ry), bool)
        D = h['processing/ecephys/LFP/LFP/data']
        conv = float(D.attrs.get('conversion', 1.0))
        fs = float(h['processing/ecephys/LFP/LFP'].get('starting_time').attrs.get('rate', 1250.0)) \
            if 'starting_time' in h['processing/ecephys/LFP/LFP'] else 1250.0
        n = D.shape[0]
        if not len(wake):
            return 'no wake epochs'
        wake = wake[np.argsort(-(wake[:, 1] - wake[:, 0]))]
        segs_t, tot = [], 0.0
        for a, b in wake:
            if b - a < 60:
                continue
            take = min(b - a, P.MAX_SECONDS - tot)
            segs_t.append((a, a + take))
            tot += take
            if tot >= P.MAX_SECONDS:
                break
        segs_t.sort()
        for (sd, sk) in sorted(set(zip(side, shank))):
            sel = np.flatnonzero((side == sd) & (shank == sk))
            if len(sel) < 12:
                continue
            rid = '%s_%s_%s%d' % (sub, ses, sd[:1], sk)
            if have('huszar', rid):
                out.append('have')
                continue
            uy = np.unique(ry[sel])[::-1]
            groups = [sel[ry[sel] == y] for y in uy]
            _, lpath = out_paths('huszar', rid)
            scale = 1e-6 / 4
            segs, pos = [], 0

            def blocks():
                nonlocal pos
                for a, b in segs_t:
                    i0, i1 = int(a * fs), min(n, int(b * fs))
                    for s0 in range(i0, i1, int(60 * fs)):
                        s1 = min(i1, s0 + int(60 * fs))
                        X = D[s0:s1, :].astype(np.float32)[:, :] * conv
                        yield np.stack([X[:, g].mean(axis=1) for g in groups], 0)
                    segs.append([pos, pos + (i1 - i0)])
                    pos += i1 - i0
            ns = write_lfp(lpath, blocks(), len(uy), scale)
            meta = {'subject': sub, 'session': ses, 'probe': '%s shank %d' % (sd, sk), 'insertion': rid,
                    'lab': 'buzsaki_huszar2022', 'precision': 'About', 'error_um': 300.0, 'label_source': 'landmark',
                    'probe_model': 'silicon', 'state': 'awake freely moving (lab wake epochs)', 'source_fs': fs}
            badr = np.array([badc[g].all() for g in groups])
            save('huszar', rid, meta, uy, np.full((len(uy), 3), np.nan), segs, fs, scale, lpath, bad=badr)
            out.append('ok %d rows %d s' % (len(uy), ns / fs))
    return '; '.join(out) or 'no shanks'


# ------------------------------------------------------------------ Dvorak 2021 (Fenton lab)
def dvorak_jobs():
    import zipfile
    z = zipfile.ZipFile(os.path.join(P.NETRAW, 'gin_dvorak2021', '10.12751_g-node.o1ho0y.zip'))
    return [{'member': i.filename} for i in z.infolist() if i.filename.endswith('_eeg.mat')]


def build_dvorak(job):
    import h5py
    import zipfile
    name = os.path.basename(job['member']).replace('_eeg.mat', '')
    if have('dvorak', name):
        return 'have'
    tmpd = os.path.join(P.EROOT, '_tmp')
    os.makedirs(tmpd, exist_ok=True)
    z = zipfile.ZipFile(os.path.join(P.NETRAW, 'gin_dvorak2021', '10.12751_g-node.o1ho0y.zip'))
    tmp = os.path.join(tmpd, name + '.mat')
    with z.open(job['member']) as src, open(tmp, 'wb') as dst:
        shutil.copyfileobj(src, dst, 32 << 20)
    try:
        with h5py.File(tmp, 'r') as h:
            X = h['eegData'][()]
            fs = float(np.ravel(h['eegFS'][()])[0])
        if X.shape[0] > X.shape[1]:
            X = X.T  # channels x samples
        X = X.astype(np.float32)
        units = 1.0 if np.nanpercentile(np.abs(X), 99) < 0.05 else 1e-6  # volts or microvolts
        X *= units
        D = signal.resample_poly(X, 5, 8, axis=1) if abs(fs - 2000) < 1 else signal.resample_poly(
            X, int(1250), int(fs), axis=1)
        R = D.shape[0]
        _, lpath = out_paths('dvorak', name)
        scale = 1e-6 / 4
        ns = write_lfp(lpath, [D], R, scale)
    finally:
        os.remove(tmp)
    meta = {'subject': name.split('_')[-4] if name.count('_') >= 4 else name.split('_')[0], 'session': name,
            'probe': 'NeuroNexus 1x32 (50 um)', 'insertion': name, 'lab': 'dvorak2021', 'precision': 'About',
            'error_um': 300.0, 'label_source': 'none', 'probe_model': 'NeuroNexus linear 50 um',
            'state': 'home cage, awake/asleep unlabelled (awake epochs chosen from the LFP)',
            'source_fs': fs, 'units_guess': 'volts' if units == 1.0 else 'microvolts',
            'row_order_note': 'channel 1 assumed dorsal; checked against physiology in features'}
    save('dvorak', name, meta, -np.arange(R) * 50.0, np.full((R, 3), np.nan), [[0, ns]], 1250.0, scale, lpath)
    return 'ok %d rows %d s' % (R, ns / 1250)


# ------------------------------------------------------------------ IBL without raw LF: the 250 Hz aggregate
IBL_H5 = os.environ.get('SEXTON_IBL_H5') or os.path.join(P.IBL_DIR, 'lfp_aggregates',
                                                         'lf_compressed_v05_a2p5_fine_all.h5')
IBL_B = (5739.0, 5400.0, 332.0)  # bregma in CCF: lr, ap, dv


def ibl_agg_jobs():
    import h5py
    ins = pd.read_csv(os.path.join(P.CAT, 'insertions.csv'))
    ins = ins[(ins.dataset == 'ibl') & (ins.n_hpf >= 10)]
    with h5py.File(IBL_H5, 'r') as f:
        have_h5 = set(f.keys())
    done_raw = set(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(P.IBL_RAW, '*.json')))
    skip = set()
    sk = os.environ.get('SEXTON_SKIP')
    if sk and os.path.exists(sk):
        skip = set(open(sk).read().split())
    return [r for _, r in ins.iterrows() if r['insertion'] in have_h5 and r['insertion'] not in done_raw
            and r['insertion'] not in skip]


def build_ibl_agg(r):
    """IBL probes whose raw LF is not public: 250 Hz, common-average referenced, denoised by
    IBL's codec. Upsampled to 1,250 Hz so every pack is read the same way; ripple-band
    features are left out downstream (source_fs 250)."""
    import h5py
    from lfpack import LFPackReader
    pid = r['insertion']
    if have('ibl', pid):
        return 'have'
    with h5py.File(IBL_H5, 'r') as f:
        at = f[pid]['00/meta'].attrs
        ml, ap, dv = np.asarray(at['ml']), np.asarray(at['ap']), np.asarray(at['dv'])
        labels = np.asarray(at['labels']) if 'labels' in at else np.zeros(len(ml))
    sr = LFPackReader(IBL_H5, recording=pid, bin_channels=2)
    fs0 = 250.0
    ns = sr.ns
    T = int(min(ns, P.MAX_SECONDS * fs0))
    a = int((ns - T) // 2)
    X = np.asarray(sr.read(slice(a, a + T), sync=False), np.float32) / 2.0  # sum of 2 -> mean (volts)
    y = np.asarray(sr.geometry['y'], float)
    nrow = X.shape[1]

    def cb(v):
        v = np.asarray(v, float)
        return v[:2 * nrow].reshape(nrow, 2).mean(axis=1)
    ccf = np.stack([IBL_B[1] - cb(ap) * 1e6, IBL_B[2] - cb(dv) * 1e6, cb(ml) * 1e6 + IBL_B[0]], 1)
    bad = np.isin(labels, [1, 2]).reshape(-1, 2).all(axis=1)[:nrow]
    s = sites_for('ibl')
    s = s[(s.insertion == pid) & s.in_hpf]
    order = np.argsort(-y, kind='stable')
    y, X, ccf, bad = y[order], X[:, order], ccf[order], bad[order]
    keep = (y >= s.axial_um.min() - P.MARGIN_UM) & (y <= s.axial_um.max() + P.MARGIN_UM) if len(s) else \
        np.ones(len(y), bool)
    y, X, ccf, bad = y[keep], X[:, keep], ccf[keep], bad[keep]
    D = signal.resample_poly(X, 5, 1, axis=0).T.astype(np.float32)  # rows x samples at 1,250 Hz
    _, lpath = out_paths('ibl', pid)
    scale = 1e-6 / 4
    ns2 = write_lfp(lpath, [D], D.shape[0], scale)
    feats = ibl_feats()
    f = feats.get(pid)
    mua = None
    meta = {'subject': r['subject'], 'session': r['session'], 'probe': '', 'insertion': pid,
            'lab': str(r['subject']).split('/')[0], 'precision': r['precision'], 'error_um': float(r['error_um']),
            'label_source': 'ccf', 'probe_model': r['probe_model'], 'state': 'awake head-fixed task + passive',
            'source_fs': fs0, 'lfp_source': 'IBL lfp aggregate (250 Hz, CAR, denoised); no raw LF public'}
    save('ibl', pid, meta, y, ccf, [[0, ns2]], 1250.0, scale, lpath, bad=bad, mua=mua)
    return 'ok %d rows %d s (aggregate)' % (len(y), ns2 / 1250)


BUILDERS = {'ibl_agg': (ibl_agg_jobs, build_ibl_agg), 'ibl': (ibl_jobs, build_ibl), 'steinmetz': (stein_jobs, build_steinmetz),
            'allen_vc': (allen_vc_jobs, build_allen_vc), 'openscope': (openscope_jobs, build_openscope),
            'huszar': (huszar_jobs, build_huszar), 'dvorak': (dvorak_jobs, build_dvorak)}


def _run(ds, job):
    try:
        return BUILDERS[ds][1](job)
    except Exception as e:  # noqa: BLE001
        return 'FAIL %s: %s | %s' % (type(e).__name__, e, traceback.format_exc(limit=3).replace('\n', ' | ')[-600:])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('dataset')
    ap.add_argument('--workers', type=int, default=3)
    ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args()
    names = list(BUILDERS) if a.dataset == 'all' else [a.dataset]
    for ds in names:
        jobs = BUILDERS[ds][0]()
        if a.limit:
            jobs = jobs[:a.limit]
        log(ds, 'jobs', len(jobs))
        with ProcessPoolExecutor(a.workers) as ex:
            futs = {ex.submit(_run, ds, j): j for j in jobs}
            for k, f in enumerate(as_completed(futs)):
                j = futs[f]
                lab = next((str(j[c]) for c in ('insertion', 'nwb', 'member') if c in j), '?')
                log(ds, '%d/%d' % (k + 1, len(jobs)), lab[-60:], f.result())


if __name__ == '__main__':
    main()
