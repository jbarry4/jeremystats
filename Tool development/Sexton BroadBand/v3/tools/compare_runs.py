# -*- coding: utf-8 -*-
"""Compare training runs on their development scores (the last evaluation of each run, and its best).

    python -I tools/compare_runs.py [run ...] [--root <store>] [--confusion <run>] [--by-source]

Every number is recomputed here from the per-unit predictions each evaluation saved (dev_<step>.json), so
runs evaluated by different code versions are scored the same way. Per run: units scored, then for the
pooled set, the H3-like units (CA1 pyramidale and granule layer both labelled), tier A (hand-labelled) and
tier B (atlas): exact, within one contact, within two, cell-layer rows within one contact, and the share of
CA1 pyramidale and granule-layer bands (each blade its own band) with a predicted band centred within one
contact; each as per-row argmax and as the anatomical-order (Viterbi) path. --confusion prints the row-level
confusion of one run's last evaluation (true layer by predicted layer, percent of the true layer's rows).
--atlas-offsets <atlas_offsets.json> adds a row "tierB*": tier B scored against its labels moved by each source's
physiological offset (tools/source_offsets.py; one shift per source, whole rows), the frame a run trained with
--atlas-offsets learns. Every run is scored both ways, so the comparison is like with like.
"""
import argparse
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg, decode as DEC  # noqa: E402

COLS = [('exact', 'exact'), ('tol1', 'w1'), ('tol2', 'w2'), ('w50um', 'w50um'), ('cell_tol1', 'cell'),
        ('sp_center', 'sp'), ('gcl_center', 'gcl')]
# 000165's four-shank probes (982 of its 1,009) have 200 um rows: 'within one contact' there means +-200 um, so
# hand-labelled accuracy is also shown for fine-pitch probes alone (<= 55 um rows) and in microns (w50um)
SETS = (('all', lambda r: True), ('like_ours', lambda r: r.get('like_ours')), ('tierA', lambda r: r['tier'] == 'A'),
        ('tierA_fine', lambda r: r['tier'] == 'A' and r['pitch'] <= 55),
        ('tierA_200um', lambda r: r['tier'] == 'A' and r['pitch'] > 55), ('tierB', lambda r: r['tier'] == 'B'))


def common():
    if cfg.V1 not in sys.path:
        sys.path.insert(0, cfg.V1)
    import common as C
    return C


def tol_hits(pred, true, tol):
    n = len(true)
    ok = np.zeros(n, bool)
    for d in range(-tol, tol + 1):
        ok |= pred == true[np.clip(np.arange(n) + d, 0, n - 1)]
    return ok


def unit_scores(pred, t, pitch, C):
    ok = t >= 0
    cell = np.isin(t, [C.CI['ca1sp'], C.CI['gcl']])
    depth = np.arange(len(t)) * pitch
    return {'exact': float(np.mean((pred == t)[ok])), 'tol1': float(np.mean(tol_hits(pred, t, 1)[ok])),
            'tol2': float(np.mean(tol_hits(pred, t, 2)[ok])),
            'w50um': float(np.mean(tol_hits(pred, t, int(50.0 // max(pitch, 1.0)))[ok])),
            'cell_tol1': float(np.mean(tol_hits(pred, t, 1)[cell])) if cell.any() else None,
            'sp_center': DEC.band_center_hit(pred, t, depth, C.CI['ca1sp'], pitch),
            'gcl_center': DEC.band_center_hit(pred, t, depth, C.CI['gcl'], pitch)}


def shift_scores(pred, t, pitch, max_um=100.0):
    """Atlas labels carry each probe's registration error: the best score over label shifts within +-max_um
    (one shift per probe). Reported beside the raw score for tiers B and C, never instead of it."""
    ok = t >= 0
    S = int(round(max_um / max(pitch, 1.0)))
    best = (-1.0, -1.0, 0)
    for d in range(-S, S + 1):
        ts = np.full_like(t, -1)
        if d >= 0:
            ts[d:] = t[:len(t) - d]
        else:
            ts[:d] = t[-d:]
        m = ts >= 0
        if m.sum() < 0.5 * ok.sum():
            continue
        e = float(np.mean((pred == ts)[m]))
        t1 = float(np.mean(tol_hits(pred, ts, 1)[m]))
        if e > best[0]:
            best = (e, t1, d)
    return {'shift_exact': best[0], 'shift_tol1': best[1], 'shift_um': best[2] * pitch}


def moved(t, rows):
    """Labels slid deeper by rows (negative: shallower), -1 where nothing moves in."""
    ts = np.full_like(t, -1)
    if rows > 0:
        ts[rows:] = t[:len(t) - rows]
    elif rows < 0:
        ts[:rows] = t[-rows:]
    else:
        ts = t.copy()
    return ts


def rescore(d, offs=None):
    """Pooled metrics recomputed from the saved per-unit predictions (falls back to the saved metrics)."""
    C = common()
    units = [u for u in d.get('units', []) if 'pred' in u and 'truth' in u]
    if not units:
        return d['metrics']
    rec = []
    for u in units:
        t = np.asarray(u['truth'])
        pitch = float(u.get('pitch_um') or 20.0)
        r = {'tier': u['tier'], 'source': u['source'], 'like_ours': u.get('like_ours'), 'pitch': pitch}
        r.update(unit_scores(np.asarray(u['pred']), t, pitch, C))
        if 'vpred' in u:
            r.update({'v_' + k: v for k, v in unit_scores(np.asarray(u['vpred']), t, pitch, C).items()})
        if u['tier'] in ('B', 'C'):
            r.update(shift_scores(np.asarray(u['pred']), t, pitch))
        if offs is not None and u['tier'] == 'B':
            o = float((offs.get(u['source']) or {}).get('apply_ca1_um') or 0.0)
            tc = moved(t, int(round(o / max(pitch, 1.0)))) if o else t
            if (tc >= 0).any():
                r.update({'c_' + k: v for k, v in unit_scores(np.asarray(u['pred']), tc, pitch, C).items()})
        rec.append(r)
    out = {'n_units': len(rec)}
    keys = [k for k, _ in COLS] + ['v_' + k for k, _ in COLS]
    for name, sel in SETS:
        rr = [r for r in rec if sel(r)]
        if rr:
            out[name] = {'units': len(rr)}
            for k in keys:
                v = [r[k] for r in rr if r.get(k) is not None]
                out[name][k] = float(np.mean(v)) if v else None
            out[name]['n_gcl'] = sum(1 for r in rr if r.get('gcl_center') is not None)
            out[name]['n_sp'] = sum(1 for r in rr if r.get('sp_center') is not None)
    if offs is not None:
        rr = [r for r in rec if r['tier'] == 'B' and 'c_tol1' in r]
        if rr:
            out['tierB*'] = {'units': len(rr)}
            for k, _ in COLS:
                v = [r['c_' + k] for r in rr if r.get('c_' + k) is not None]
                out['tierB*'][k] = float(np.mean(v)) if v else None
    by = {}
    for r in rec:
        by.setdefault(r['source'], []).append(r)
    out['by_source'] = {s: {'units': len(v), 'exact': float(np.mean([r['exact'] for r in v])),
                            'c_tol1': (float(np.mean([r['c_tol1'] for r in v if 'c_tol1' in r]))
                                       if any('c_tol1' in r for r in v) else None),
                            'tol1': float(np.mean([r['tol1'] for r in v])),
                            'v_tol1': float(np.mean([r.get('v_tol1', r['tol1']) for r in v])),
                            'shift_tol1': (float(np.mean([r['shift_tol1'] for r in v])) if 'shift_tol1' in v[0]
                                           else None),
                            'shift_um': (float(np.median([r['shift_um'] for r in v])) if 'shift_um' in v[0]
                                         else None)} for s, v in by.items()}
    return out


def last_eval(rdir):
    fs = sorted(glob.glob(os.path.join(rdir, 'dev_*.json')))
    if not fs:
        return None, None
    best, best_s = None, -1.0
    for f in fs:
        d = json.load(open(f))
        m = d['metrics']
        s = (m.get('like_ours') or m.get('all') or {}).get('exact') or 0.0
        if s > best_s:
            best, best_s = d, s
    return json.load(open(fs[-1])), best


def fmt(v):
    return '  -  ' if v is None else '%5.1f' % (100 * v)


def table(name, d, offs=None):
    m = rescore(d, offs)
    print('%s  (step %d, %d units)' % (name, d['step'], m.get('n_units', 0)))
    print('    %-10s %5s  %s  |  %s' % ('set', 'units', ' '.join('%5s' % c for _, c in COLS),
                                      ' '.join('%5s' % ('v' + c) for _, c in COLS)))
    for s in [k for k, _ in SETS] + ['tierB*']:
        x = m.get(s)
        if not x:
            continue
        print('    %-10s %5d  %s  |  %s' % (s, x.get('units', 0), ' '.join(fmt(x.get(k)) for k, _ in COLS),
                                          ' '.join(fmt(x.get('v_' + k)) for k, _ in COLS)))
    return m


def confusion(d):
    C = common()
    names = {v: k for k, v in C.CI.items()}
    K = 16
    M = np.zeros((K, K))
    for r in d['units']:
        if 'pred' not in r:
            continue
        p, t = np.array(r['pred']), np.array(r['truth'])
        ok = t >= 0
        np.add.at(M, (t[ok], p[ok]), 1)
    rows = [i for i in range(K) if M[i].sum() > 0]
    cols = [i for i in range(K) if M[:, i].sum() > 0]
    print('true \\ pred (% of the true layer)  ' + ' '.join('%6s' % names.get(c, c)[:6] for c in cols))
    for i in rows:
        print('%-8s n=%6d  ' % (names.get(i, i), M[i].sum()) +
              '                ' + ' '.join('%6.1f' % (100 * M[i, c] / M[i].sum()) for c in cols))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('runs', nargs='*')
    ap.add_argument('--root', default=os.path.join(cfg.ROOT, 'runs'))
    ap.add_argument('--confusion', default='')
    ap.add_argument('--by-source', action='store_true')
    ap.add_argument('--atlas-offsets', default='')
    a = ap.parse_args()
    offs = json.load(open(a.atlas_offsets))['sources'] if a.atlas_offsets else None
    runs = a.runs or sorted(os.listdir(a.root))
    for r in runs:
        last, best = last_eval(os.path.join(a.root, r))
        if last is None:
            print(r, ': no evaluation yet')
            continue
        m = table(r + ' [last]', last, offs)
        if best is not None and best['step'] != last['step']:
            table(r + ' [best]', best, offs)
        if a.by_source:
            for s, v in sorted(m.get('by_source', {}).items()):
                extra = ('  shifted within-1 %5.1f (median shift %+.0f um)' % (100 * v['shift_tol1'], v['shift_um'])
                         if v.get('shift_tol1') is not None else '')
                if v.get('c_tol1') is not None:
                    extra += '  offset-frame within-1 %5.1f' % (100 * v['c_tol1'])
                print('      %-24s units %4d  exact %5.1f  within-1 %5.1f  within-1 (Viterbi) %5.1f%s' % (
                    s, v['units'], 100 * v['exact'], 100 * v['tol1'], 100 * v['v_tol1'], extra))
        print()
    if a.confusion:
        last, _ = last_eval(os.path.join(a.root, a.confusion))
        if last:
            confusion(last)


if __name__ == '__main__':
    main()
