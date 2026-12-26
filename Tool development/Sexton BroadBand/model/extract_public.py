# -*- coding: utf-8 -*-
"""Features and layer labels for every public hippocampal shank.

    python -I extract_public.py [--procs 5] [--only ibl|steinmetz]

One .npz per shank in <Sexton Data>/model/features/: the row coordinates
(CCF um), the row labels from the laminar atlas, and the features of every
64-row window (stride 8) that holds at least 4 hippocampal rows. Eight
minutes of awake signal from the middle of the task.
  IBL        lfpack whole-session LFP (250 Hz), the two sites of each row
             averaged; insertions whose histology reaches the hippocampus
  Steinmetz  raw lf.bin (2,500 Hz, 385 ch), sites averaged per row
"""
import argparse
import glob
import json
import multiprocessing as mp
import os
import sys
import time
import traceback

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402

SECONDS = 480
H5 = r'E:\Sexton Data\raw\ibl\lfp_aggregates\lf_compressed_v05_a2p5_fine_all.h5'  # moved off netfiles 12-12
IBL_B = (5739.0, 5400.0, 332.0)
_ATLAS = None


def atlas():
    global _ATLAS
    if _ATLAS is None:
        _ATLAS = C.LabelAtlas()
    return _ATLAS


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def windows_for(labels):
    hip = np.isin(labels, [C.CI[c] for c in C.HIPPO])
    R = len(labels)
    return [r0 for r0 in range(0, R - C.WIN + 1, C.STRIDE) if hip[r0:r0 + C.WIN].sum() >= 4]


def finish(key, X, coords, bad, mua, meta):
    A = atlas()
    lab = A.classes_at(coords[:, 0], coords[:, 1], coords[:, 2])
    starts = windows_for(lab)
    if not starts:
        return 'no hippocampal window'
    Xp = C.prep(X, C.FS, bad=bad)
    st = C.shank_stats(Xp)
    feats = np.stack([C.window_features(st, r0, mua=mua) for r0 in starts])
    out = os.path.join(C.FEAT, key + '.npz')
    tmp = out + '.tmp.npz'
    np.savez_compressed(tmp, feats=feats, starts=np.array(starts), labels=lab, coords=coords,
                        bad=bad, mua=mua if mua is not None else np.full(len(lab), np.nan),
                        meta=json.dumps(meta))
    os.replace(tmp, out)
    return 'ok %d windows' % len(starts)


# ------------------------------------------------------------------ IBL
def ibl_job(job):
    pid, meta, t_mid, mua_rows = job
    key = 'ibl_' + pid
    if os.path.exists(os.path.join(C.FEAT, key + '.npz')):
        return key, 'have'
    try:
        import h5py
        from lfpack import LFPackReader
        with h5py.File(H5, 'r') as f:
            at = f[pid]['00/meta'].attrs
            ml, ap, dv = np.asarray(at['ml']), np.asarray(at['ap']), np.asarray(at['dv'])
            labels = np.asarray(at['labels']) if 'labels' in at else np.zeros(len(ml))
        sr = LFPackReader(H5, recording=pid, bin_channels=2)
        ns = sr.ns
        mid = int((t_mid if np.isfinite(t_mid) else ns / C.FS / 2) * C.FS)
        a = max(0, min(ns - int(SECONDS * C.FS), mid - int(SECONDS * C.FS / 2)))
        X = sr.read(slice(a, a + int(SECONDS * C.FS)), sync=False) / 2.0 * 1e6  # sum of 2 -> mean, V -> uV
        y = np.asarray(sr.geometry['y'])
        nrow = X.shape[1]
        lr = C_B(ml, 0, nrow) * 1e6 + IBL_B[0]
        apc = IBL_B[1] - C_B(ap, 0, nrow) * 1e6
        dvc = IBL_B[2] - C_B(dv, 0, nrow) * 1e6
        badch = np.isin(labels, [1, 2])
        bad = badch.reshape(-1, 2).all(axis=1)[:nrow]
        order = np.argsort(-y, kind='stable')  # row 0 = most dorsal
        X = X[:, order]
        coords = np.stack([apc, dvc, lr], 1)[order]
        bad = bad[order] | C.bad_rows_auto(X)
        mua = mua_rows[order] if mua_rows is not None else None
        return key, finish(key, X, coords, bad, mua, meta)
    except Exception as e:  # noqa: BLE001
        return key, 'FAIL ' + repr(e) + traceback.format_exc()[-400:]


def C_B(v, _a, n):
    v = np.asarray(v, float)
    return v[:2 * n].reshape(n, 2).mean(axis=1)


def ibl_jobs():
    sites = pd.read_parquet(os.path.join(C.ROOT, 'catalogue', 'sites.parquet'),
                            columns=['dataset', 'insertion', 'session', 'subject', 'precision', 'in_hpf', 'error_um'])
    s = sites[(sites['dataset'] == 'ibl') & sites['in_hpf']]
    ins = s.groupby('insertion').agg(session=('session', 'first'), subject=('subject', 'first'),
                                     precision=('precision', 'first'), error_um=('error_um', 'first')).reset_index()
    tr = pd.read_parquet(os.path.join(C.RAW, 'ibl', 'bwm_2026_Q2', 'trials.pqt'), columns=['eid', 'intervals_0', 'intervals_1'])
    tw = tr.groupby('eid').agg(t0=('intervals_0', 'min'), t1=('intervals_1', 'max'))
    feats = pd.read_parquet(os.path.join(C.RAW, 'ibl', 'ephys_atlas_2026_W50', 'raw_ephys_features.pqt'),
                            columns=['spike_count']).reset_index()
    feats = {k: g for k, g in feats.groupby('pid')}
    import h5py
    with h5py.File(H5, 'r') as f:
        have = set(f.keys())
    jobs = []
    for _, r in ins.iterrows():
        if r['insertion'] not in have:
            continue
        t_mid = np.nan
        if r['session'] in tw.index:
            t_mid = float((tw.loc[r['session'], 't0'] + tw.loc[r['session'], 't1']) / 2)
        f = feats.get(r['insertion'])
        mua = None
        if f is not None and len(f):
            sc = np.zeros(384)
            sc[f['channel'].astype(int).clip(0, 383)] = f['spike_count'].fillna(0).values
            mua = np.log1p(sc.reshape(192, 2).sum(axis=1))
        lab = str(r['subject']).split('/')[0] if '/' in str(r['subject']) else ''
        meta = {'dataset': 'ibl', 'insertion': r['insertion'], 'session': r['session'], 'subject': r['subject'],
                'lab': lab, 'precision': r['precision'], 'error_um': float(r['error_um'])}
        jobs.append((r['insertion'], meta, t_mid, mua))
    return jobs


# ------------------------------------------------------------------ Steinmetz
def stein_job(job):
    ses, pi, meta = job
    key = 'steinmetz_%s_probe%d' % (ses, pi)
    if os.path.exists(os.path.join(C.FEAT, key + '.npz')):
        return key, 'have'
    try:
        ext = os.path.join(C.RAW, 'steinmetz2019', 'extracted', ses)
        probe = np.load(os.path.join(ext, 'channels.probe.npy')).ravel().astype(int)
        rawrow = np.load(os.path.join(ext, 'channels.rawRow.npy')).ravel().astype(int)
        pos = np.load(os.path.join(ext, 'channels.sitePositions.npy'))
        loc = pd.read_csv(os.path.join(ext, 'channels.brainLocation.tsv'), sep='\t')
        raw = pd.read_csv(os.path.join(ext, 'probes.rawFilename.tsv'), sep='\t')['rawFilename'].tolist()
        fn = raw[pi].replace('.imec.ap_CAR.bin', '.imec.lf.bin').replace('.imec.ap.bin', '.imec.lf.bin')
        lfp = os.path.join(C.RAW, 'steinmetz2019', 'lfp', ses, fn)
        m = probe == pi
        ys = pos[m, 1]
        uy = np.sort(np.unique(ys))[::-1]  # most dorsal first
        fs = 2500.0
        n = os.path.getsize(lfp) // (385 * 2)
        tri = os.path.join(ext, 'trials.intervals.npy')
        mid = n / fs / 2
        if os.path.exists(tri):
            ti = np.load(tri)
            mid = float((ti[:, 0].min() + ti[:, 1].max()) / 2)
        a = int(max(0, min(n - SECONDS * fs, (mid - SECONDS / 2) * fs)))
        nr = int(SECONDS * fs)
        # one contiguous read (a memory map over SMB pages in 4 KB at a time)
        with open(lfp, 'rb') as fh:
            fh.seek(a * 385 * 2)
            buf = fh.read(nr * 385 * 2)
        blk = np.frombuffer(buf, dtype='<i2').reshape(-1, 385)  # int16; scaled per row below
        cols = rawrow[m]
        X = np.zeros((blk.shape[0], len(uy)), np.float32)
        coords = np.zeros((len(uy), 3))
        for k, yv in enumerate(uy):
            sel = np.flatnonzero(m)[ys == yv]
            X[:, k] = blk[:, rawrow[sel]].mean(axis=1) * 4.69
            coords[k] = [loc['ccf_ap'].values[sel].mean(), loc['ccf_dv'].values[sel].mean(),
                         loc['ccf_lr'].values[sel].mean()]
        del blk, buf
        from scipy import signal as sg
        X = sg.resample_poly(X, 1, 10, axis=0).astype(np.float32)
        bad = C.bad_rows_auto(X) | ~np.isfinite(coords).all(axis=1)
        coords[~np.isfinite(coords)] = np.nan
        return key, finish(key, X, coords, bad, None, meta)
    except Exception as e:  # noqa: BLE001
        return key, 'FAIL ' + repr(e) + traceback.format_exc()[-400:]


def stein_jobs():
    sites = pd.read_parquet(os.path.join(C.ROOT, 'catalogue', 'sites.parquet'),
                            columns=['dataset', 'insertion', 'session', 'subject', 'precision', 'in_hpf', 'error_um'])
    s = sites[(sites['dataset'] == 'steinmetz') & sites['in_hpf']]
    jobs = []
    for ins, g in s.groupby('insertion'):
        ses = g['session'].iloc[0]
        pi = int(ins.rsplit('probe', 1)[1])
        if not glob.glob(os.path.join(C.RAW, 'steinmetz2019', 'lfp', ses, '*.lf.bin')):
            continue
        ext = os.path.join(C.RAW, 'steinmetz2019', 'extracted', ses)
        raw = pd.read_csv(os.path.join(ext, 'probes.rawFilename.tsv'), sep='\t')['rawFilename'].tolist()
        fn = raw[pi].replace('.imec.ap_CAR.bin', '.imec.lf.bin').replace('.imec.ap.bin', '.imec.lf.bin')
        if not os.path.exists(os.path.join(C.RAW, 'steinmetz2019', 'lfp', ses, fn)):
            continue
        meta = {'dataset': 'steinmetz', 'insertion': ins, 'session': ses, 'subject': g['subject'].iloc[0],
                'lab': 'steinmetz', 'precision': g['precision'].iloc[0], 'error_um': float(g['error_um'].iloc[0])}
        jobs.append((ses, pi, meta))
    return jobs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--procs', type=int, default=5)
    ap.add_argument('--only', default='')
    a = ap.parse_args()
    os.makedirs(C.FEAT, exist_ok=True)
    work = []
    if a.only in ('', 'steinmetz'):
        work += [(stein_job, j) for j in stein_jobs()]
    if a.only in ('', 'ibl'):
        work += [(ibl_job, j) for j in ibl_jobs()]
    log('shanks to do', len(work))
    with mp.Pool(a.procs) as p:
        for i, (key, res) in enumerate(p.imap_unordered(run, work)):
            log(i + 1, '/', len(work), key, res[:300])


def run(w):
    fn, j = w
    return fn(j)


if __name__ == '__main__':
    main()
