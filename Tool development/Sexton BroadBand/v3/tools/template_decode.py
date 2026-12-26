# -*- coding: utf-8 -*-
"""Round 6, offline track: decode by matching the atlas ("HD-map matching", v3/SELF_DRIVING_IDEAS.md principle 1).

    python -I tools/template_decode.py --stems r4_L_both_f,r1c_both_f [--tag main] [--tracks 1500]

A car does not trust one camera frame for its position; it finds the pose on the map that best explains everything it
sees. Here the "map" is a library of straight tracks through the dorsal hippocampus in the atlas (CCFv3 with the 10 um
Seahorse laminae; entry points on a grid over AP -1.4 to -3.0 and ML 0.6 to 2.6 mm, tilts of 0 and +-10 degrees in
both planes; only tracks that cross both CA1 pyramidale and the granule layer), each read as the layer sequence along
it every 10 um. For each development probe, every track, depth offset (10 um) and stretch (0.85-1.15) is scored by the
model's own per-contact probabilities (sum of log p of the track's layer at each good contact); the decoded call is
the best track's layer sequence (MAP), or the probability-weighted mix of all of them (soft, temperature 12: Sexton
v2's calibrated value, fixed, not tuned here). Nothing about the probe's labels or position is used. Scored on the
main test exactly as tools/main_test.py / offline_study.py score.
"""
import argparse
import json
import os
import pickle
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from sexton import cfg, decode as DEC  # noqa: E402
import compare_runs as CR  # noqa: E402

BREGMA_AP = 5400.0
FULL = ('ibl', 'allen_vc_raw')


def library(n_max, seed=0):
    for p in (cfg.V1, cfg.CODE1):
        if p not in sys.path:
            sys.path.insert(0, p)
    import common as C
    import atlas as A
    LA = C.LabelAtlas()
    mid = float(A.MIDLINE_LR)
    rng = np.random.default_rng(seed)
    out = []
    t = np.arange(0.0, 5000.0, 10.0)
    sp, gcl, oth = C.CI['ca1sp'], C.CI['gcl'], C.CI['other']
    cands = [(ap, ml, ta, tm) for ap in np.arange(-1.4, -3.01, -0.1) for ml in np.arange(0.6, 2.61, 0.1)
             for ta in (-10.0, 0.0, 10.0) for tm in (-10.0, 0.0, 10.0)]
    rng.shuffle(cands)
    for ap, ml, ta, tm in cands:
        a, m = np.radians(ta), np.radians(tm)
        v = np.array([np.sin(a), np.cos(a) * np.cos(m), np.sin(m)])  # (AP, DV, LR) direction, mostly down
        v /= np.linalg.norm(v)
        p0 = np.array([BREGMA_AP - ap * 1000.0, 0.0, mid + ml * 1000.0])
        pts = p0[None, :] + t[:, None] * v[None, :]
        cl = LA.classes_at(pts[:, 0], pts[:, 1], pts[:, 2])
        if not ((cl == sp).any() and (cl == gcl).any()):
            continue
        ins = np.flatnonzero(cl != oth)
        if not len(ins):
            continue
        cl = cl[ins[0]:]
        out.append(cl.astype(np.int16))
        if len(out) >= n_max:
            break
    return out, list(C.CLASSES)


def decode(P, depth, bad, lib, stretches=np.arange(0.9, 1.101, 0.05), tau=12.0, top=20):
    """MAP layer sequence over every track, offset and stretch, and a soft mix of each track's top candidates."""
    good = ~np.asarray(bad, bool)
    logP = np.log(np.asarray(P, float) + 0.02)
    logP[~good] = 0.0
    d = np.asarray(depth, float) - float(depth[0])
    R, K = P.shape
    rr = np.arange(R)
    best_s, best_c = -np.inf, None
    cand_s, cand_c = [], []
    for T in lib:
        L = len(T)
        for s in stretches:
            n_o = int((L * 10.0 - s * d[-1]) // 10.0)
            if n_o <= 0:
                continue
            idx = np.clip(np.round((np.arange(n_o)[:, None] * 10.0 + s * d[None, :]) / 10.0).astype(int), 0, L - 1)
            cls = T[idx]
            sc = logP[rr[None, :], cls].sum(1)
            k = min(top, len(sc))
            jj = np.argpartition(-sc, k - 1)[:k]
            cand_s.append(sc[jj])
            cand_c.append(cls[jj])
            if sc[jj].max() > best_s:
                best_s = float(sc[jj].max())
                best_c = cls[jj[int(np.argmax(sc[jj]))]].copy()
    if best_c is None:
        return None, np.full((R, K), 1.0 / K)
    S = np.concatenate(cand_s)
    Cc = np.concatenate(cand_c, 0)
    w = np.exp((S - best_s) / tau)
    keep = w > 1e-4
    soft = np.zeros((R, K))
    np.add.at(soft, (np.broadcast_to(rr, Cc[keep].shape), Cc[keep]), np.broadcast_to(w[keep][:, None], Cc[keep].shape))
    return best_c, soft / max(w[keep].sum(), 1e-12)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--stems', default='r4_L_both_f,r1c_both_f')
    ap.add_argument('--tag', default='main')
    ap.add_argument('--tracks', type=int, default=1500)
    ap.add_argument('--out', default=os.path.join(cfg.ROOT, 'template_decode.md'))
    a = ap.parse_args()
    t0 = time.time()
    lib, classes = library(a.tracks)
    print('track library: %d tracks (%.0f s)' % (len(lib), time.time() - t0), flush=True)
    C = CR.common()
    op = os.path.join(cfg.ROOT, 'atlas_offsets.json')
    offs = json.load(open(op if os.path.exists(op) else os.path.join(cfg.V3, 'atlas_offsets.json')))['sources']
    lines = ['# Decoding by matching the atlas (main test, five folds, probes like ours)', '',
             '%d atlas tracks; within one contact / cell rows / physiology frame / best shift.' % len(lib), '',
             '| Arm | Decoder | Full band (IBL, Allen VC) | LFP only (VBN, OpenScope, SHIELD) |', '|---|---|---|---|']
    res = {}
    for stem in a.stems.split(','):
        rows = {k: [] for k in ('viterbi', 'atlas_map', 'atlas_soft')}
        for k in range(5):
            p = os.path.join(cfg.ROOT, 'probs', '%s%d__%s.pkl' % (stem, k, a.tag))
            if not os.path.exists(p):
                continue
            dd = pickle.load(open(p, 'rb'))
            trans = np.load(os.path.join(cfg.ROOT, 'runs', '%s%d' % (stem, k), 'transitions.npy'))
            for unit, r in dd['units'].items():
                P = np.asarray(r['P']['plain'], float)
                depth = np.asarray(r['depth'], float)
                t = np.asarray(r['truth']).astype(int)
                pitch = float(np.median(np.diff(depth)))
                o = float((offs.get(r['source']) or {}).get('apply_ca1_um') or 0.0)
                tc = CR.moved(t, int(round(o / max(pitch, 1.0)))) if o else t
                vmap, soft = decode(P, depth, r['bad'], lib)
                preds = {'viterbi': DEC.viterbi(P, DEC.for_spacing(trans, pitch)), 'atlas_map': vmap,
                         'atlas_soft': soft.argmax(1)}
                for key, pred in preds.items():
                    if pred is None:
                        continue
                    s = CR.unit_scores(pred, t, pitch, C)
                    s.update(CR.shift_scores(pred, t, pitch))
                    s['c_tol1'] = CR.unit_scores(pred, tc, pitch, C)['tol1']
                    s['source'] = r['source']
                    rows[key].append(s)
            print(stem, k, len(dd['units']), 'probes', '%.0f s' % (time.time() - t0), flush=True)
        res[stem] = {}
        for key, rr in rows.items():
            out = {}
            for grp, sel in (('full', lambda x: x['source'] in FULL), ('lfp', lambda x: x['source'] not in FULL)):
                g = [x for x in rr if sel(x)]
                out[grp] = {'probes': len(g)}
                for m in ('tol1', 'cell_tol1', 'c_tol1', 'shift_tol1'):
                    v = [x[m] for x in g if x.get(m) is not None]
                    out[grp][m] = float(np.mean(v)) if v else None
            res[stem][key] = out
            f = lambda d: '%d: %s' % (d['probes'], ' / '.join('-' if d[m] is None else '%.1f' % (100 * d[m])  # noqa: E731
                                                               for m in ('tol1', 'cell_tol1', 'c_tol1', 'shift_tol1')))
            lines.append('| %s | %s | %s | %s |' % (stem, key, f(out['full']), f(out['lfp'])))
            print(lines[-1], flush=True)
    open(a.out, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    json.dump(res, open(a.out.replace('.md', '.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
