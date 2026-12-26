# -*- coding: utf-8 -*-
"""Per-source atlas offsets from physiology: the proposed alternative to the per-probe candidate-track search
that failed its fake-error test (STATUS.md 2026-12-14 22:00).

    python -I tools/source_offsets.py [--dev-fold 0] [--boot 2000] [--min-um 20] [--out <v3>/atlas_offsets.json]

For every atlas-labelled source (tiers B and C), on non-test mice outside the development fold only (the offsets
feed training labels): per probe, where the recording's own landmarks sit against its atlas labels.
  CA1 side      ripple-power peak (A01) and sorted-unit peak (A14) against the labelled pyramidale centre;
  dentate side  theta-power peak (A04) against the labelled fissure, and the hilus landmark (A12) against the
                labelled hilus centre.
On 000638's hand labels these detectors sit +11 (A01), -14 (A04) and -7 um (A12) from the labelled layer
(anchors_measured.csv), so on a source whose labels are right they should read near 0.
Per probe, each side's value is the mean of its anchors present; per source, the median over mice of each
mouse's median, with a bootstrap over mice (90% interval).

Only a plain registration shift is corrected: when the two sides agree (|CA1 - dentate| <= --agree-um, the
fissure anchor's literature spread), one offset for the whole probe (all four anchors pooled per probe, same
median-of-mice and bootstrap) is applied if its interval excludes 0 and it is at least --min-um. When the sides
disagree (a source whose labels stretch or squeeze the hippocampus, or whose detectors are biased on one side)
nothing is applied and the source is flagged: moving one side alone would give labels with an implausible
pyramidale-to-fissure distance (IBL: 430 um labelled, about 320 um after a CA1-only move, against 410-512 in the
atlas).

Sign: offset = landmark depth - label depth. Positive means the physiology sits deeper than the labels say, so
training moves that source's labels deeper by that much (train.py --atlas-offsets; data.shift_labels).
Writes atlas_offsets.json: {source: {ca1_um, ca1_ci, dg_um, dg_ci, apply_ca1_um, apply_dg_um, mice, probes}}.
"""
import argparse
import json
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from sexton import anchors as ANCH, cfg, data as D  # noqa: E402
from anchors_measure import ref_points  # noqa: E402

SIDES = {'ca1': (('A01', 'sp_center'), ('A14', 'sp_center')),
         'dg': (('A04', 'fissure'), ('A12', 'hil_center'))}


def boot_ci(per_mouse, n_boot, rng):
    v = np.array(list(per_mouse.values()), float)
    if len(v) < 3:
        return float(np.median(v)) if len(v) else None, None
    b = np.array([np.median(rng.choice(v, len(v), replace=True)) for _ in range(n_boot)])
    return float(np.median(v)), [float(np.percentile(b, 5)), float(np.percentile(b, 95))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dev-fold', type=int, default=0)
    ap.add_argument('--boot', type=int, default=2000)
    ap.add_argument('--min-um', type=float, default=20.0)
    ap.add_argument('--agree-um', type=float, default=60.0)
    ap.add_argument('--out', default=os.path.join(cfg.V3, 'atlas_offsets.json'))
    a = ap.parse_args()
    if cfg.V1 not in sys.path:
        sys.path.insert(0, cfg.V1)
    import common as C
    rng = np.random.default_rng(3)
    idx = [r for r in D.build_index() if r['tier'] in ('B', 'C') and not r['test'] and r['fold'] != a.dev_fold]
    vals = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))  # source -> side -> mouse -> [probe values]
    probes = defaultdict(set)
    for r in idx:
        try:
            rows = np.load(os.path.join(r['dir'], 'rows.npz'))
        except OSError:
            continue
        depth = np.asarray(rows['depth_um'], float)
        lay = np.asarray(rows['layer'], int)
        if len(depth) < 8:
            continue
        refs = ref_points(depth, lay, C.CI)
        anc = ANCH.anchors_for_dir(r['dir'])
        pooled = []
        for side, pairs in SIDES.items():
            got = [anc[aid][0] - refs[ref] for aid, ref in pairs if aid in anc and ref in refs]
            if got:
                vals[r['source']][side][r['subject']].append(float(np.mean(got)))
                probes[r['source']].add(r['unit'])
                pooled += got
        if pooled:
            vals[r['source']]['all'][r['subject']].append(float(np.mean(pooled)))
    out = {}
    for src in sorted(vals):
        e = {'probes': len(probes[src])}
        for side in list(SIDES) + ['all']:
            pm = {m: float(np.median(v)) for m, v in vals[src][side].items()}
            med, ci = boot_ci(pm, a.boot, rng)
            e[side + '_um'] = None if med is None else round(med, 1)
            e[side + '_ci'] = None if ci is None else [round(x, 1) for x in ci]
            e[side + '_mice'] = len(pm)
        agree = e['ca1_um'] is not None and e['dg_um'] is not None and abs(e['ca1_um'] - e['dg_um']) <= a.agree_um
        e['sides_agree'] = bool(agree)
        apply = 0.0
        if agree and e['all_ci'] is not None and (e['all_ci'][0] > 0 or e['all_ci'][1] < 0) and abs(e['all_um']) >= a.min_um:
            apply = e['all_um']
        e['apply_ca1_um'] = e['apply_dg_um'] = apply  # one shift for the whole probe
        e['note'] = ('shift applied' if apply else
                     ('sides disagree: not a plain shift, left as published' if (e['ca1_um'] is not None and
                                                                               e['dg_um'] is not None and not agree)
                      else 'no reliable offset'))
        out[src] = e
        print('%-16s probes %4d | CA1 %s (90%% %s, %d mice) | dentate %s (90%% %s, %d mice) | pooled %s (90%% %s) -> %s (%s)' % (
            src, e['probes'], e['ca1_um'], e['ca1_ci'], e['ca1_mice'], e['dg_um'], e['dg_ci'], e['dg_mice'],
            e['all_um'], e['all_ci'], apply, e['note']))
    doc = {'made_by': 'tools/source_offsets.py', 'dev_fold_excluded': a.dev_fold, 'min_um': a.min_um,
           'agree_um': a.agree_um,
           'sign': 'landmark minus label: + moves the labels deeper', 'sources': out}
    json.dump(doc, open(a.out, 'w'), indent=1)
    print('wrote', a.out)


if __name__ == '__main__':
    main()
