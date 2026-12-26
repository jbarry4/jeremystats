# -*- coding: utf-8 -*-
"""Step 1a of TRACK_ANCHORED.md: candidate tracks for every atlas-labelled probe.

    python -I tools/candidate_tracks.py [--source s1,s2] [--shard i/n] [--redo] [--limit N]

An atlas probe's contacts were placed in the CCF with 75-150 um of 3D error, so its published layer sequence
is one of many it could have. For each probe: the contacts' CCF positions (rows.npz ccf) are moved rigidly by
every combination of AP and ML shifts (+-150 um, 50 um steps), a DV shift (+-150 um, 20 um steps), two tilts
about the track centre (-5, 0, +5 deg in the AP-DV and ML-DV planes) and a stretch along the track (0.9, 1.0,
1.1); Steinmetz and the PFC map get +-250 um. The laminar atlas class at every moved contact (the same
LabelAtlas.classes_at that made the published labels) gives one sequence per candidate. Each candidate's prior
is a Gaussian in every perturbation (per-axis SD = the source's stated error / sqrt(3); tilt 3 deg; stretch
0.07). Identical sequences are merged (their prior masses added) and the 256 most probable kept, with the
share of prior mass they hold. The unperturbed sequence must equal the published labels (checked).

Writes <store>/tracks/<source>/<unit>.npz: seqs (K, R) int8 (-1 where a row has no coordinates), logprior
(K,), zero (index of the published sequence), and the counts. Pure atlas geometry: no recording is read
beyond its row coordinates and labels, and only WT recordings are listed (EXCLUDED_MUTANTS.csv applies).
"""
import argparse
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg, data as D, labels  # noqa: E402

ATLAS_SOURCES = ('ibl', 'ibl_agg', 'allen_vbn', 'allen_vc_raw', 'openscope_dandi', 'shield_001051', 'steinmetz',
                 'pfcmap_001260', 'map_000363')
WIDE = {'steinmetz': 250.0, 'pfcmap_001260': 250.0}
KEEP = 256


def rot(axis, deg):
    t = np.deg2rad(deg)
    c, s = np.cos(t), np.sin(t)
    if axis == 'lr':  # tilt in the AP-DV plane (rotation about the left-right axis); coordinates are (ap, dv, lr)
        return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])  # about the AP axis: the ML-DV plane


def tracks_for(ccf, err_um, half_um, with_params=False):
    """with_params: also return 'params' (K, 6): for each kept sequence, the perturbation that put it on the
    list (the most plausible one giving that sequence): AP, DV, ML shift (um), AP-DV tilt, ML-DV tilt (deg),
    stretch. Off by default, so the saved track files are unchanged."""
    ok = np.isfinite(ccf).all(axis=1)
    P = ccf[ok]
    c = P.mean(axis=0)
    _, _, vt = np.linalg.svd(P - c, full_matrices=False)
    u = vt[0] if vt[0][1] >= 0 else -vt[0]  # pointing deeper
    s = (P - c) @ u
    resid = (P - c) - s[:, None] * u[None, :]
    sd_t = max(err_um, 30.0) / np.sqrt(3.0)
    xy = 50.0 * np.arange(-round(half_um / 50.0), round(half_um / 50.0) + 1)  # both grids contain 0
    dz = 20.0 * np.arange(-round(half_um / 20.0), round(half_um / 20.0) + 1)
    T = np.stack(np.meshgrid(xy, dz, xy, indexing='ij'), -1).reshape(-1, 3)  # (ap, dv, lr) shifts
    lp_t = -0.5 * ((T / sd_t) ** 2).sum(axis=1)
    A = labels.atlas()
    seqs, lps, combos = [], [], []
    for ta in (-5.0, 0.0, 5.0):
        for tm in (-5.0, 0.0, 5.0):
            Rm = rot('lr', ta) @ rot('ap', tm)
            for k in (0.9, 1.0, 1.1):
                combos.append((ta, tm, k))
                off = (s[:, None] * k * u[None, :] + resid) @ Rm.T  # (n, 3) about the centre
                pts = c[None, None, :] + T[:, None, :] + off[None, :, :]  # (nT, n, 3)
                cls = A.classes_at(pts[..., 0].ravel(), pts[..., 1].ravel(), pts[..., 2].ravel()).reshape(len(T), -1)
                seqs.append(cls.astype(np.int8))
                lps.append(lp_t - 0.5 * ((ta / 3.0) ** 2 + (tm / 3.0) ** 2 + ((k - 1.0) / 0.07) ** 2))
    S = np.concatenate(seqs, 0)
    L = np.concatenate(lps, 0)
    uniq, inv = np.unique(S, axis=0, return_inverse=True)
    inv = inv.ravel()
    agg = np.full(len(uniq), -np.inf)
    np.logaddexp.at(agg, inv, L)
    tot = np.logaddexp.reduce(agg)
    # keep the sequences of the most plausible perturbations (ranked by each candidate's own prior, the
    # unperturbed one first), not the largest merged masses: on a long probe nearly every candidate is a distinct
    # sequence, and merged mass would favour flat stretches over the published track
    order, seen, rep = [], set(), []
    for j in np.argsort(-L, kind='stable'):
        q = int(inv[j])
        if q not in seen:
            seen.add(q)
            order.append(q)
            rep.append(int(j))
            if len(order) == KEEP:
                break
    order = np.array(order)
    zero_cls = A.classes_at(P[:, 0], P[:, 1], P[:, 2]).astype(np.int8)
    full = np.full((len(order), len(ccf)), -1, np.int8)
    full[:, ok] = uniq[order]
    zi = np.flatnonzero((uniq[order] == zero_cls[None, :]).all(axis=1))
    out = {'seqs': full, 'logprior': (agg[order] - tot).astype(np.float32), 'zero': int(zi[0]) if len(zi) else -1,
           'n_candidates': int(len(S)), 'n_unique': int(len(uniq)),
           'mass_kept': float(np.exp(np.logaddexp.reduce(agg[order]) - tot)), 'err_um': float(err_um),
           'half_um': float(half_um)}
    if with_params:
        nT = len(T)
        out['params'] = np.array([list(T[j % nT]) + list(combos[j // nT]) for j in rep], np.float32)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--source', default=','.join(ATLAS_SOURCES))
    ap.add_argument('--shard', default='0/1')
    ap.add_argument('--redo', action='store_true')
    ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args()
    i, n = (int(v) for v in a.shard.split('/'))
    want = set(a.source.split(','))
    idx = [r for r in D.build_index() if r['source'] in want and r['tier'] in ('B', 'C')][i::n]
    if a.limit:
        idx = idx[:a.limit]
    out_root = os.path.join(cfg.ROOT, 'tracks')
    t0 = time.time()
    done = mismatch = 0
    for k, r in enumerate(idx):
        p = os.path.join(out_root, r['source'], r['unit'] + '.npz')
        if os.path.exists(p) and not a.redo:
            continue
        rows = np.load(os.path.join(r['dir'], 'rows.npz'))
        ccf = np.asarray(rows['ccf'], float)
        pub = np.asarray(rows['layer'], int)
        if np.isfinite(ccf).all(axis=1).sum() < 8:
            continue
        res = tracks_for(ccf, r['error_um'], WIDE.get(r['source'], 150.0))
        okr = np.isfinite(ccf).all(axis=1)
        if res['zero'] < 0 or not np.array_equal(res['seqs'][res['zero']][okr], pub[okr].astype(np.int8)):
            mismatch += 1  # the published sequence should be among the kept candidates
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = p + '.tmp.npz'
        np.savez_compressed(tmp, **res)
        os.replace(tmp, p)
        done += 1
        if k % 25 == 0:
            print('%d/%d %s/%s K=%d unique=%d mass=%.2f %.0f s' % (k + 1, len(idx), r['source'], r['unit'][:30],
                                                                 len(res['seqs']), res['n_unique'], res['mass_kept'],
                                                                 time.time() - t0), flush=True)
    print('tracks for %d probes (%d whose published sequence was not among the kept) in %.0f s' % (
        done, mismatch, time.time() - t0), flush=True)


if __name__ == '__main__':
    main()
