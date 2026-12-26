# -*- coding: utf-8 -*-
"""PTEN-project control recordings as packs, then features, exactly like the
public probes (nothing from them trains anything).

    python -I pten_packs.py [--baseline-only]

Source: the StrataScope scan cache (_Jarvis/app/GUI_logs/.cache/strata/<gid>):
lfp.npy (int16, channel rows, 1,250 Hz, per-channel scale in bins.npz, true
polarity after the scan's inversion), meta.json (channels, skipped), bins.npz
(per-second multiunit power). The H3 is read contact 1 (top) to 64, 20 um
apart. Packs go to E:\\Sexton Data\\packs\\pten, features to v2_features\\pten.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import paths as P  # noqa: E402
import packs  # noqa: E402
import features as FT  # noqa: E402

STRATA = os.path.join(P.APP, 'GUI_logs', '.cache', 'strata')
COHORT = os.path.join(P.V1, 'pten_ctl_cohort.json')


def build(rec):
    gid = rec['gid']
    d = os.path.join(STRATA, gid)
    meta = json.load(open(os.path.join(d, 'meta.json')))
    z = np.load(os.path.join(d, 'bins.npz'))
    mm = np.load(os.path.join(d, 'lfp.npy'), mmap_mode='r')
    chans = [int(c) for c in meta['channels']]
    row = {c: i for i, c in enumerate(chans)}
    fs = float(meta['lfp_fs'])
    n = mm.shape[1]
    T = int(min(n, P.MAX_SECONDS * fs))
    a = int((n - T) // 2)
    skipped = set(int(s) for s in meta.get('skipped') or [])
    scale_out = 1e-6 / 4
    _, lpath = packs.out_paths('pten', gid)
    bad = np.zeros(64, bool)
    mua = np.full(64, np.nan)
    tb = z['bin_t']
    inb = (tb >= a / fs) & (tb < (a + T) / fs)

    def blocks():
        step = int(60 * fs)
        for s0 in range(a, a + T, step):
            s1 = min(a + T, s0 + step)
            B = np.zeros((64, s1 - s0), np.float32)
            for k in range(64):
                r = row.get(k + 1)
                if r is None or (k + 1) in skipped:
                    continue
                B[k] = np.asarray(mm[r, s0:s1], np.float32) * float(z['lfp_scale'][r]) * 1e-6  # uV -> V
            yield B
    for k in range(64):
        r = row.get(k + 1)
        if r is None or (k + 1) in skipped:
            bad[k] = True
        else:
            mua[k] = float(np.nanmean(z['mua'][r, inb]))
    ns = packs.write_lfp(lpath, blocks(), 64, scale_out)
    m = {'subject': 'PTEN ' + rec['mouse'], 'session': gid, 'probe': 'H3', 'insertion': gid, 'lab': 'barry_pten',
         'precision': None, 'error_um': None, 'label_source': 'none', 'probe_model': 'NeuroNexus H3 64 x 20 um',
         'state': 'awake (PTEN project)', 'condition': rec.get('condition'), 'mouse': rec['mouse'], 'source_fs': fs,
         'note': 'placed only; never used to train'}
    axial = 1260.0 - 20.0 * np.arange(64)
    packs.save('pten', gid, m, axial, np.full((64, 3), np.nan), [[0, ns]], fs, scale_out, lpath, bad=bad, mua=mua)
    return ns / fs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--baseline-only', action='store_true')
    ap.add_argument('--redo', action='store_true')
    a = ap.parse_args()
    recs = json.load(open(COHORT))['recordings']
    if a.baseline_only:
        recs = [r for r in recs if r.get('condition') == 'base']
    od = os.path.join(P.FEATS, 'pten')
    os.makedirs(od, exist_ok=True)
    for r in recs:
        if not packs.have('pten', r['gid']) or a.redo:
            sec = build(r)
            print(r['mouse'], r['gid'], r['condition'], 'pack %.0f s' % sec, flush=True)
        npz, _ = packs.out_paths('pten', r['gid'])
        op = os.path.join(od, r['gid'] + '.npz')
        if not os.path.exists(op) or a.redo:
            print('  ', FT.compute(npz, op), flush=True)


if __name__ == '__main__':
    main()
