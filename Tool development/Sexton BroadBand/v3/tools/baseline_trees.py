# -*- coding: utf-8 -*-
"""Phase 4 baseline: v2's model (ExtraTrees on v2 features with depth context) retrained on the v3 store.

    python tools/baseline_trees.py --fold 0 [--trees 300] [--out <root>/runs/trees_f0]

Training probes: every development unit with v2 features and row labels (tiers A, B, C), test mice
excluded, the chosen fold held out. Atlas-labelled units get v2's labels (Seahorse laminae along the
track) with v2's frame correction (one landmark-based offset per source, never per probe); author-labelled
units (tier A) use the authors' layers on the 20 um grid. Windows crossing CA1 pyramidale and the granule
layer count three times (v2's final setting). Scores on the held-out fold use the same per-contact metric
as sexton/train.py (exact, within one and two contacts on the unit's own rows), raw and with one shift
per source. Writes metrics.json and per-unit results.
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
from sexton import cfg, data as D  # noqa: E402

for p in (cfg.V2, cfg.V1):
    if p not in sys.path:
        sys.path.insert(0, p)
import engine as E  # noqa: E402
import rounds as R  # noqa: E402
import common as C  # noqa: E402


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def grid_labels(u, G):
    """Author layers moved onto the 20 um grid: each grid row takes the nearest native row within 15 um."""
    gd = np.arange(G) * cfg.GRID_UM
    out = np.full(G, -1, int)
    for g in range(G):
        j = int(np.argmin(np.abs(u.depth - gd[g])))
        if abs(u.depth[j] - gd[g]) <= 15.0:
            out[g] = u.layer[j]
    return out


def load(rec):
    u = D.Unit(rec)
    fp = os.path.join(rec['dir'], 'features.npz')
    if not os.path.exists(fp) or not (u.layer >= 0).any():
        return None, u
    pr = E.load_probe(fp, with_labels=False)
    pr['dataset'] = rec['source']
    pr['key'] = '%s/%s' % (rec['source'], rec['unit'])
    pr['subject'] = rec['subject']
    kind = u.meta.get('spec', {}).get('label_kind')
    if kind == 'ccf' and np.isfinite(pr['ccf']).all(axis=1).sum() >= 8:
        E.add_labels(pr)
        pr['kind'] = 'ccf'
    else:
        pr['labels'] = grid_labels(u, pr['G'])
        pr['labels_ref'] = pr['labels'].copy()
        pr['kind'] = 'author'
    tw = D.TIER_W.get(rec['tier'], 0.0)
    if rec['tier'] == 'B' and str(rec.get('precision')) == 'Absolute':
        tw = 1.0
    pr['weight'] = tw
    return pr, u


def fit_trees(M, probes, lab_key, stride=16):
    """v2's Models.fit for the trees, with rows that carry no label (-1, author sets) left out."""
    Xs, ys, ws = [], [], []
    for pr in probes:
        L = pr[lab_key]
        for r0 in E.windows_of(pr, stride=stride):
            Xc, _, _, n = M.inputs(pr, r0)
            lw = L[r0:r0 + n]
            ok = lw >= 0
            if not ok.any():
                continue
            w = pr.get('weight', 1.0)
            if (lw == C.CI['ca1sp']).any() and (lw == C.CI['gcl']).any():
                w = w * M.pten_weight
            Xs.append(Xc[ok])
            ys.append(lw[ok])
            ws.append(np.full(int(ok.sum()), w))
    y = np.concatenate(ys).astype(int)
    cnt = np.bincount(y, minlength=E.K).astype(float)
    M.prior = (cnt + 1.0) / (cnt + 1.0).sum()
    we = np.concatenate(ws)
    M.m, _ = E.fit(np.concatenate(Xs), y, n_estimators=M.trees, w_extra=None if np.all(we == 1.0) else we)
    return len(y)


def predict_rows(M, pr, u):
    G = pr['G']
    P = np.zeros((G, len(C.CLASSES)))
    cnt = np.zeros(G)
    starts = [0] if G <= E.WIN else sorted(set(list(range(0, G - E.WIN + 1, 8)) + [G - E.WIN]))
    for r0 in starts:
        it = M.inputs(pr, r0)
        Pw = M.predict([it])[0]
        n = it[3]
        P[r0:r0 + n] += Pw
        cnt[r0:r0 + n] += 1
    P /= np.maximum(cnt, 1)[:, None]
    return P


def tol_hits(pred, true, tol):
    n = len(true)
    ok = np.zeros(n, bool)
    for d in range(-tol, tol + 1):
        ok |= pred == true[np.clip(np.arange(n) + d, 0, n - 1)]
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--fold', type=int, default=0)
    ap.add_argument('--trees', type=int, default=300)
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    out = a.out or os.path.join(cfg.ROOT, 'runs', 'trees_f%d' % a.fold)
    os.makedirs(out, exist_ok=True)
    idx = [r for r in D.build_index() if not r['test'] and r['lfp'] and r['tier'] in ('A', 'B', 'C')]
    tr, dv = [], []
    for r in idx:
        pr, u = load(r)
        if pr is None:
            continue
        (dv if r['fold'] == a.fold else tr).append((pr, u, r))
    log('train probes %d, dev probes %d' % (len(tr), len(dv)))
    probes = [p for p, _, _ in tr]
    ccf_probes = [p for p in probes if p['kind'] == 'ccf']
    cal = E.calibrate(ccf_probes, 'labels')
    frame = {}
    if ccf_probes:
        shifts = {p['key']: E.refine_by_landmarks(p, cal) for p in ccf_probes}
        for ds in sorted({p['dataset'] for p in ccf_probes}):
            frame[ds] = float(np.median([shifts[p['key']] for p in ccf_probes if p['dataset'] == ds]))
        for p in ccf_probes:
            oi = int(np.argmin(np.abs(E.SHIFTS - frame[p['dataset']])))
            p['labels_ref'] = p['stack'][oi].astype(int)
    log('frame offsets (um)', {k: round(v) for k, v in frame.items()})
    keep = R.base_keep(probes[0]['names'], [])
    M = R.Models('trees', keep, a.trees, 40, offs=[-24, -12, -6, -3, 3, 6, 12, 24], pten_weight=3.0)
    t0 = time.time()
    n = fit_trees(M, [p for p in probes if p.get('weight', 0) > 0], 'labels_ref')
    log('fitted on %d rows in %.0f min' % (n, (time.time() - t0) / 60))
    if hasattr(M, 'm'):
        M.m.n_jobs = int(os.environ.get('SLURM_CPUS_PER_TASK', '4'))
    res = []
    for pr, u, r in dv:
        P = predict_rows(M, pr, u)
        g = np.clip(u.grid_row, 0, len(P) - 1)
        t = u.layer
        ok = t >= 0
        best = {}
        for s in range(-15, 16):
            pred = P[np.clip(g + s, 0, len(P) - 1)].argmax(1)
            best[s] = {k: float(np.mean(tol_hits(pred, t, k)[ok])) for k in (0, 1, 2)}
        like = bool((t == C.CI['ca1sp']).any() and (t == C.CI['gcl']).any())
        res.append({'unit': r['unit'], 'source': r['source'], 'tier': r['tier'], 'like_ours': like,
                    'by_shift': best})
    summ = {}
    for src in sorted({x['source'] for x in res}):
        rr = [x for x in res if x['source'] == src]
        raw = {k: float(np.mean([x['by_shift'][0][k] for x in rr])) for k in (0, 1, 2)}
        sb = max(range(-15, 16), key=lambda s: np.mean([x['by_shift'][s][0] for x in rr]))
        fc = {k: float(np.mean([x['by_shift'][sb][k] for x in rr])) for k in (0, 1, 2)}
        summ[src] = {'units': len(rr), 'raw': raw, 'frame_shift_rows': sb, 'frame_corrected': fc}
    for name, sel in (('all', lambda x: True), ('like_ours', lambda x: x['like_ours']),
                      ('tierA', lambda x: x['tier'] == 'A'), ('tierB', lambda x: x['tier'] == 'B')):
        rr = [x for x in res if sel(x)]
        if rr:
            summ['_' + name] = {k: float(np.mean([x['by_shift'][0][k] for x in rr])) for k in (0, 1, 2)}
            summ['_' + name]['units'] = len(rr)
    json.dump({'summary': summ, 'frame_um': frame, 'units': res, 'n_train': len(tr), 'n_dev': len(dv)},
              open(os.path.join(out, 'metrics.json'), 'w'), indent=1)
    pickle.dump(M, open(os.path.join(out, 'model.pkl'), 'wb'))
    log(json.dumps({k: v for k, v in summ.items() if k.startswith('_')}, indent=1))


if __name__ == '__main__':
    main()
