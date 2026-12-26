# -*- coding: utf-8 -*-
"""The main test (the user, 2026-12-15: "the main test should be done on the high recording LFP data sets ...
similar to ours ... not the limited weird ones"): development scores on the dense, wide-band probe sets that look
like our H3 recordings, pooled over five folds, from the runs' saved last evaluations.

    python -I tools/main_test.py [--out <md>]

Sets (all head-fixed awake mice, Neuropixels, dense rows):
  full band   ibl, allen_vc_raw              LFP plus the spike band (multiunit) and published Kilosort sorts
  LFP only    allen_vbn, openscope_dandi, shield_001051
Only probes that hold both CA1 pyramidale and the granule layer in their labels ("like ours"). Their labels are atlas
registrations, which carry each source's offset from the physiology (tools/source_offsets.py), so every number is
given three ways: against the published labels; in the physiology frame (labels moved by the source's measured
offset, atlas_offsets.json); and with one best shift per probe within +-100 um (registration error forgiven).
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from sexton import cfg  # noqa: E402
import compare_runs as CR  # noqa: E402

FULL = ('ibl', 'allen_vc_raw')
LFP_ONLY = ('allen_vbn', 'openscope_dandi', 'shield_001051')
STEMS = [('S (5M)', 'r1c_both_f'), ('S + reduced anchors', 'trk_anc_reduced_f'), ('M (29M)', 'r4_M_both_f'),
         ('M + reduced anchors', 'r4_MancRed_f'), ('L (154M)', 'r4_L_both_f'),
         ('L + reduced anchors', 'r4_LancRed_f'), ('XL (273M)', 'r4_XL_both_f'),
         ('L + anchors + DS reversal', 'r5_LancDS_f'), ('L + anchors, no Aery Jones layers', 'r5_LancNoAJ_f')]


def unit_rows(d, offs, C):
    out = []
    for u in d.get('units', []):
        if 'pred' not in u or u.get('source') not in FULL + LFP_ONLY or not u.get('like_ours'):
            continue
        t = np.asarray(u['truth'])
        p = np.asarray(u['pred'])
        pitch = float(u.get('pitch_um') or 20.0)
        r = {'source': u['source'], 'unit': u['unit']}
        r.update(CR.unit_scores(p, t, pitch, C))
        r.update(CR.shift_scores(p, t, pitch))
        o = float((offs.get(u['source']) or {}).get('apply_ca1_um') or 0.0)
        tc = CR.moved(t, int(round(o / max(pitch, 1.0)))) if o else t
        r.update({'c_' + k: v for k, v in CR.unit_scores(p, tc, pitch, C).items()})
        out.append(r)
    return out


def pool(rows, keys=('tol1', 'w50um', 'cell_tol1', 'sp_center', 'gcl_center', 'c_tol1', 'c_cell_tol1',
                     'shift_tol1')):
    res = {'probes': len(rows)}
    for k in keys:
        v = [r[k] for r in rows if r.get(k) is not None]
        res[k] = float(np.mean(v)) if v else None
    return res


def f(v):
    return '-' if v is None else '%.1f' % (100 * v)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(cfg.ROOT, 'main_test.md'))
    a = ap.parse_args()
    C = CR.common()
    op = os.path.join(cfg.ROOT, 'atlas_offsets.json')
    op = op if os.path.exists(op) else os.path.join(cfg.V3, 'atlas_offsets.json')
    offs = json.load(open(op))['sources']
    lines = ['# Main test: dense wide-band probe sets like ours (five folds pooled, development mice)', '',
             'Within one contact / cell-layer rows, against the published atlas labels; then in the physiology frame; '
             'then with one best shift per probe (+-100 um).', '',
             '| Arm | Full band (IBL, Allen VC): probes | within 1 | cell rows | phys. frame within 1 | best shift within 1 '
             '| LFP only (VBN, OpenScope, SHIELD): probes | within 1 | cell rows | phys. frame within 1 |',
             '|---|---|---|---|---|---|---|---|---|---|']
    out = {}
    for name, stem in STEMS:
        rows = []
        n_f = 0
        for k in range(5):
            last, _ = CR.last_eval(os.path.join(cfg.ROOT, 'runs', '%s%d' % (stem, k)))
            if last is None:
                continue
            n_f += 1
            rows += unit_rows(last, offs, C)
        if not rows:
            continue
        full = pool([r for r in rows if r['source'] in FULL])
        lfp = pool([r for r in rows if r['source'] in LFP_ONLY])
        by = {s: pool([r for r in rows if r['source'] == s]) for s in FULL + LFP_ONLY}
        out[stem] = {'folds': n_f, 'full_band': full, 'lfp_only': lfp, 'by_source': by}
        lines.append('| %s%s | %d | %s | %s | %s | %s | %d | %s | %s | %s |' % (
            name, '' if n_f == 5 else ' (%d folds)' % n_f, full['probes'], f(full['tol1']), f(full['cell_tol1']),
            f(full['c_tol1']), f(full['shift_tol1']), lfp['probes'], f(lfp['tol1']), f(lfp['cell_tol1']),
            f(lfp['c_tol1'])))
    lines += ['', '## By source (within one contact: published / physiology frame / best shift; cell rows)', '',
              '| Arm | ' + ' | '.join(FULL + LFP_ONLY) + ' |', '|---|' + '---|' * len(FULL + LFP_ONLY)]
    for name, stem in STEMS:
        if stem not in out:
            continue
        cells = []
        for s in FULL + LFP_ONLY:
            b = out[stem]['by_source'][s]
            cells.append('%d: %s / %s / %s; %s' % (b['probes'], f(b['tol1']), f(b['c_tol1']), f(b['shift_tol1']),
                                                  f(b['cell_tol1'])) if b['probes'] else '-')
        lines.append('| %s | %s |' % (name, ' | '.join(cells)))
    open(a.out, 'w', encoding='utf-8').write('\n'.join(lines) + '\n')
    json.dump(out, open(a.out.replace('.md', '.json'), 'w'), indent=1)
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
