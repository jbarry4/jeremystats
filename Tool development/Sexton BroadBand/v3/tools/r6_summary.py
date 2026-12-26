# -*- coding: utf-8 -*-
"""Round 6 table: every arm on the two unseen main-test labs (IBL held out, Allen pipeline held out).

    python -I tools/r6_summary.py [--out <root>/r6_summary.md]

From each run's saved evaluations (dev_*.json): probes like ours (CA1 pyramidale and the granule layer labelled),
within one contact and cell-layer rows against the published labels, the same in the physiology frame
(atlas_offsets.json), the best-shift score, and the mean of the last three evaluations (the runs move a few points
between evaluations). Runs not finished show their latest step.
"""
import argparse
import glob
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from sexton import cfg  # noqa: E402
import compare_runs as CR  # noqa: E402

ARMS = [('base', 'S + reduced anchors (the base)'), ('plain', 'S, no anchors'),
        ('lp', '+ 400 Hz low-pass for all'), ('pitch', '+ contact-spacing re-sampling'), ('dann', '+ lab-blind trunk (DANN)'),
        ('inv', '+ low-pass, spacing, DANN together'), ('edge', '+ anchors off the ends, CA1-only crops'),
        ('lit', '+ layer labels only from atlas sets near their physiology'), ('lsd', '+ wider hand-label targets'),
        ('lim', '+ limited-recording view'), ('e2', '+ 26 literature markers'), ('nox', '- ICA, theta-gamma, waveforms, sorts'),
        ('plim', 'no anchors + limited view'), ('pe2', 'no anchors + literature markers'),
        ('pinv', 'no anchors + low-pass, spacing, DANN, limited view'), ('pnox', 'no anchors - ICA, sorts and the rest')]


def unit_rows(d, offs, C):
    out = []
    for u in d.get('units', []):
        if 'pred' not in u or not u.get('like_ours'):
            continue
        t = np.asarray(u['truth'])
        p = np.asarray(u.get('vpred') or u['pred'])
        pitch = float(u.get('pitch_um') or 20.0)
        r = CR.unit_scores(p, t, pitch, C)
        r.update(CR.shift_scores(p, t, pitch))
        o = float((offs.get(u['source']) or {}).get('apply_ca1_um') or 0.0)
        tc = CR.moved(t, int(round(o / max(pitch, 1.0)))) if o else t
        r['c_tol1'] = CR.unit_scores(p, tc, pitch, C)['tol1']
        out.append(r)
    return out


def summarize(rdir, offs, C):
    fs = sorted(glob.glob(os.path.join(rdir, 'dev_*.json')))
    if not fs:
        return None
    vals = []
    for f in fs[-3:]:
        rows = unit_rows(json.load(open(f)), offs, C)
        if rows:
            vals.append({k: float(np.mean([r[k] for r in rows if r.get(k) is not None]))
                         for k in ('tol1', 'cell_tol1', 'c_tol1', 'shift_tol1')} | {'probes': len(rows)})
    if not vals:
        return None
    last = vals[-1]
    step = int(os.path.basename(fs[-1])[4:10])
    return {'step': step, 'last': last, 'mean3': {k: float(np.mean([v[k] for v in vals])) for k in last}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(cfg.ROOT, 'r6_summary.md'))
    a = ap.parse_args()
    C = CR.common()
    op = os.path.join(cfg.ROOT, 'atlas_offsets.json')
    offs = json.load(open(op if os.path.exists(op) else os.path.join(cfg.V3, 'atlas_offsets.json')))['sources']
    lines = ['# Round 6 on the unseen main-test labs (size S, 20k steps; probes like ours)', '',
             'Within one contact (Viterbi path) / cell rows / physiology frame; mean of the last three evaluations; '
             'step of the last one.', '',
             '| Arm | IBL held out | Allen held out | Mean within one contact |', '|---|---|---|---|']
    res = {}
    for key, title in ARMS:
        cells, means = [], []
        for setting in ('ibl', 'allen'):
            s = summarize(os.path.join(cfg.ROOT, 'runs', 'r6_%s_loso_%s' % (key, setting)), offs, C)
            res['%s_%s' % (key, setting)] = s
            if s is None:
                cells.append('-')
                continue
            m = s['mean3']
            cells.append('%.1f / %.1f / %.1f (%d, step %d)' % (100 * m['tol1'], 100 * m['cell_tol1'], 100 * m['c_tol1'],
                                                              m['probes'], s['step']))
            means.append(m['tol1'])
        lines.append('| %s | %s | %s | %s |' % (title, cells[0], cells[1],
                                               '%.1f' % (100 * np.mean(means)) if len(means) == 2 else '-'))
    open(a.out, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    json.dump(res, open(a.out.replace('.md', '.json'), 'w'), indent=1)
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
