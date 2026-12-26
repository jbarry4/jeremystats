# -*- coding: utf-8 -*-
"""Step 0b: each anchor's offset from its labelled border on the hand-labelled WT training mice, per lab.

    python -I tools/anchors_measure.py [--dev-fold 0] [--out <v3>/anchors_measured.csv]

Mice: the hand-labelled sources (000165 Aery Jones, 000638 Shuman; the Buzsaki databank is excluded), never
the frozen test mice and never the development fold (anchors measured here go into training losses, so the
fold that judges runs stays out). Landmarks: the depths the recording's own v2 features found (features.npz
info['landmarks'], 20 um grid). Reference points from the labels: pyramidale centre, the pyramidale/radiatum
border, radiatum top and centre, lacunosum-moleculare centre, the fissure, the top and centre of the upper
granule layer, the hilus centre, the top of the lower molecular layer. Offset = landmark depth - reference
depth (+ = deeper). Per lab: probes, mice, median, IQR, robust SD (1.4826 MAD) over probes, and the median of
per-mouse medians; then each lab against the literature row of anchors_v3.csv (agrees when the lab median is
within the literature spread of the literature offset). Disagreements are flagged, never resolved silently.
"""
import argparse
import csv
import json
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import anchors as ANCH, cfg, data as D  # noqa: E402

LABS = ('aeryjones2021_000165', 'shuman_000638')
# anchor id -> (v2 landmark key, reference point)
PAIRS = [('A01', 'rip', 'sp_center'), ('A03', 'spw_sink', 'sr_center'), ('A04', 'theta_max', 'fissure'),
         ('A05', 'theta_rev', 'sr_top'), ('A06', 'sgam_max', 'sr_center'), ('A07', 'mgam_max', 'slm_center'),
         ('A07f', 'mgam_max', 'fissure'), ('A09', 'ds1_up', 'fissure'), ('A10', 'ds2_up', 'fissure'),
         ('A11', 'ds_rev', 'gcl_top'), ('A12', 'hilus', 'hil_center')]
# detectors outside v2 (sexton/anchors.py detect_extra): (id, detector key, reference point)
EXTRA_PAIRS = [('A02', 'spw_rev', 'sp_sr_border'), ('A14', 'units_sp', 'sp_center'), ('A15', 'units_gcl', 'gcl_center')]
ATLAS_SOURCES = ('ibl', 'ibl_agg', 'allen_vbn', 'allen_vc_raw', 'openscope_dandi', 'shield_001051', 'steinmetz')
# spacing between labelled reference points (S rows of anchors_v3.csv): (id, from, to)
SPACING = [('S01', 'sp_center', 'fissure'), ('S02', 'fissure', 'gcl_top'), ('S03', 'sp_center', 'gcl_center')]


def runs(mask):
    idx = np.flatnonzero(mask)
    return np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1) if len(idx) else []


def ref_points(depth, lay, CI):
    out = {}
    sp = runs(lay == CI['ca1sp'])
    sr = runs(lay == CI['ca1sr'])
    slm = runs(lay == CI['ca1slm'])
    if sp:
        out['sp_center'] = float(depth[sp[0]].mean())
        if sr:
            s1 = [r for r in sr if r[0] > sp[0][-1]]
            if s1:
                out['sp_sr_border'] = 0.5 * float(depth[sp[0][-1]] + depth[s1[0][0]])
    if sr:
        out['sr_top'] = float(depth[sr[0][0]])
        out['sr_center'] = float(depth[sr[0]].mean())
    if slm:
        out['slm_center'] = float(depth[slm[0]].mean())
        ml = [r for r in runs(lay == CI['ml_up']) if r[0] > slm[0][-1]]
        if ml:
            out['fissure'] = 0.5 * float(depth[slm[0][-1]] + depth[ml[0][0]])
    fis = out.get('fissure', -1e9)
    g = [r for r in runs(lay == CI['gcl']) if depth[r[0]] > fis]
    if g:
        out['gcl_top'] = float(depth[g[0][0]])
        out['gcl_center'] = float(depth[g[0]].mean())
    h = runs(lay == CI['hil'])
    if h:
        out['hil_center'] = float(depth[max(h, key=len)].mean())
    lo = runs(lay == CI['ml_lo'])
    if lo:
        out['ml_lo_top'] = float(depth[lo[0][0]])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dev-fold', type=int, default=0)
    ap.add_argument('--max-pitch', type=float, default=55.0,
                    help='only probes this fine (um): 000165 four-shank probes have 200 um rows, too coarse')
    ap.add_argument('--atlas', action='store_true',
                    help='measure on atlas-labelled training probes instead (their labels carry 75-150 um of '
                         'registration error: a check of the unit-density detectors, which hand-labelled '
                         'sources cannot give, since they published no spike band)')
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    if cfg.V1 not in sys.path:
        sys.path.insert(0, cfg.V1)
    import common as C
    labs = ATLAS_SOURCES if a.atlas else LABS
    if not a.out:
        a.out = os.path.join(cfg.V3, 'anchors_measured_atlas.csv' if a.atlas else 'anchors_measured.csv')
    idx = [r for r in D.build_index() if r['source'] in labs and not r['test'] and r['fold'] != a.dev_fold]
    vals = defaultdict(list)  # (lab, anchor) -> [(mouse, offset)]
    n_probe = defaultdict(int)
    for r in idx:
        try:
            rows = np.load(os.path.join(r['dir'], 'rows.npz'))
            z = np.load(os.path.join(r['dir'], 'features.npz'), allow_pickle=False)
        except OSError:
            continue
        depth = np.asarray(rows['depth_um'], float)
        lay = np.asarray(rows['layer'], int)
        if len(depth) < 8 or float(np.median(np.diff(depth))) > a.max_pitch:
            continue
        refs = ref_points(depth, lay, C.CI)
        info = json.loads(str(z['info']))
        gd = np.asarray(z['depth'], float)
        lms = {k: float(gd[v]) for k, v in (info.get('landmarks') or {}).items() if v is not None and 0 <= v < len(gd)}
        n_probe[r['source']] += 1
        for aid, lk, rk in PAIRS:
            if lk in lms and rk in refs:
                vals[(r['source'], aid)].append((r['subject'], lms[lk] - refs[rk]))
        anc = ANCH.anchors_for_dir(r['dir'])
        for aid, lk, rk in EXTRA_PAIRS:
            if aid in anc and rk in refs:
                vals[(r['source'], aid)].append((r['subject'], anc[aid][0] - refs[rk]))
        for sid, f0, f1 in SPACING:
            if f0 in refs and f1 in refs:
                vals[(r['source'], sid)].append((r['subject'], refs[f1] - refs[f0]))
    lit = {}
    for row in csv.DictReader(open(os.path.join(cfg.V3, 'anchors_v3.csv'), encoding='utf-8')):
        lit[row['id']] = row
    out = []
    for (lab, aid), v in sorted(vals.items()):
        off = np.array([x for _, x in v], float)
        per_mouse = defaultdict(list)
        for m, x in v:
            per_mouse[m].append(x)
        mm = np.array([np.median(x) for x in per_mouse.values()], float)
        med = float(np.median(off))
        rsd = float(1.4826 * np.median(np.abs(off - med)))
        L = lit.get(aid.rstrip('f'), {})
        lo, ls = L.get('lit_offset_um', ''), L.get('lit_spread_um', '')
        if aid == 'A07f':  # mid gamma against the fissure: literature puts it in lacunosum-moleculare, ~-62 um
            lo, ls = '-62', '62'
        agree = ''
        if lo not in ('', None) and ls not in ('', None):
            agree = 'agrees' if abs(med - float(lo)) <= float(ls) else 'DISAGREES'
        pr = [p for p in PAIRS + EXTRA_PAIRS + SPACING if p[0] == aid][0]
        out.append({'anchor': aid, 'landmark': pr[1], 'reference': pr[2], 'lab': lab, 'probes': len(off),
                    'mice': len(per_mouse), 'median_um': round(med, 1),
                    'iqr_um': '%.0f to %.0f' % tuple(np.percentile(off, [25, 75])), 'robust_sd_um': round(rsd, 1),
                    'median_of_mouse_medians_um': round(float(np.median(mm)), 1), 'lit_offset_um': lo,
                    'lit_spread_um': ls, 'vs_literature': agree})
    with open(a.out, 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
        w.writeheader()
        w.writerows(out)
    print('probes used:', dict(n_probe))
    for o in out:
        print('%-5s %-9s vs %-12s %-22s n %4d (%3d mice)  median %+6.0f  IQR %-12s rSD %4.0f  mice-median %+5.0f  '
              'lit %s +- %s  %s' % (o['anchor'], o['landmark'], o['reference'], o['lab'][:22], o['probes'], o['mice'],
                                    o['median_um'], o['iqr_um'], o['robust_sd_um'], o['median_of_mouse_medians_um'],
                                    o['lit_offset_um'], o['lit_spread_um'], o['vs_literature']))
    print('wrote', a.out)


if __name__ == '__main__':
    main()
