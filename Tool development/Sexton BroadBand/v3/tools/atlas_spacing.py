# -*- coding: utf-8 -*-
"""Mouse layer thicknesses and inter-landmark distances along vertical tracks through dorsal hippocampus, from
the Allen CCFv3 annotation with the Seahorse 10 um laminae (model/common.LabelAtlas): the spacing constraints
of the anchor table (anchors_v3.csv) and the prior width of rules whose literature offset is a definition.

    python -I tools/atlas_spacing.py [--out atlas_spacing.json]

Tracks: AP -1.7 to -2.7 mm and ML 0.9 to 1.9 mm in 0.1 mm steps (right hemisphere), vertical, 10 um samples.
Per track: thickness of the first run of each CA1 lamina and of the upper-blade dentate laminae, and the
distances pyramidale centre -> fissure (the CA1 lacunosum-moleculare / dentate molecular border),
fissure -> upper granule layer, molecular layer thickness, pyramidale centre -> upper granule centre.
Reports medians and 10th-90th percentiles over the tracks that cross CA1 and the upper granule layer.
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SB = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(SB, 'model'))
import common as C  # noqa: E402

BREGMA = {'lr': 5739.0, 'ap': 5400.0, 'dv': 332.0}


def runs(seq, cls):
    idx = np.flatnonzero(seq == cls)
    return np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1) if len(idx) else []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(os.path.dirname(HERE), 'atlas_spacing.json'))
    a = ap.parse_args()
    A = C.LabelAtlas()
    dv = np.arange(0.0, 4000.0, 10.0)
    CI = C.CI
    rec = []
    for apm in np.round(np.arange(-1.7, -2.71, -0.1), 2):
        for mlm in np.round(np.arange(0.9, 1.91, 0.1), 2):
            apc = BREGMA['ap'] - apm * 1000.0
            lr = BREGMA['lr'] + mlm * 1000.0
            seq = A.classes_at(np.full(dv.shape, apc), dv, np.full(dv.shape, lr))
            r = {'ap': float(apm), 'ml': float(mlm)}
            for nm in ('ca1so', 'ca1sp', 'ca1sr', 'ca1slm', 'ml_up', 'gcl', 'hil'):
                rr = runs(seq, CI[nm])
                r[nm] = float(len(rr[0]) * 10.0) if rr else None
                r[nm + '_top'] = float(dv[rr[0][0]]) if rr else None
                r[nm + '_mid'] = float(dv[rr[0]].mean()) if rr else None
            if r['ca1slm'] is not None and r['ml_up'] is not None:
                slm = runs(seq, CI['ca1slm'])[0]
                ml = [x for x in runs(seq, CI['ml_up']) if x[0] > slm[0]]
                if ml:
                    r['fissure'] = float(0.5 * (dv[slm[-1]] + dv[ml[0][0]]))
                    r['ml_up'] = float(len(ml[0]) * 10.0)
            if r.get('fissure') is not None and r['ca1sp_mid'] is not None:
                r['sp_to_fissure'] = r['fissure'] - r['ca1sp_mid']
            g = runs(seq, CI['gcl'])
            if r.get('fissure') is not None and g:
                g0 = [x for x in g if dv[x[0]] > r['fissure']]
                if g0:
                    r['fissure_to_gcl_top'] = float(dv[g0[0][0]] - r['fissure'])
                    r['gcl_up_mid'] = float(dv[g0[0]].mean())
                    if r['ca1sp_mid'] is not None:
                        r['sp_to_gcl_mid'] = r['gcl_up_mid'] - r['ca1sp_mid']
            rec.append(r)
    ok = [r for r in rec if r.get('sp_to_fissure') is not None and r.get('fissure_to_gcl_top') is not None]

    def summ(k):
        v = np.array([r[k] for r in ok if r.get(k) is not None], float)
        if not len(v):
            return None
        return {'median': float(np.median(v)), 'p10': float(np.percentile(v, 10)), 'p90': float(np.percentile(v, 90)),
                'n': int(len(v))}
    out = {'what': __doc__.strip().splitlines()[0], 'tracks': len(rec), 'tracks_crossing_ca1_and_dg': len(ok),
           'thickness_um': {k: summ(k) for k in ('ca1so', 'ca1sp', 'ca1sr', 'ca1slm', 'ml_up', 'gcl', 'hil')},
           'distance_um': {k: summ(k) for k in ('sp_to_fissure', 'fissure_to_gcl_top', 'sp_to_gcl_mid')},
           'per_track': rec}
    json.dump(out, open(a.out, 'w'), indent=1)
    for k, v in out['thickness_um'].items():
        print('thickness %-7s %s' % (k, v))
    for k, v in out['distance_um'].items():
        print('distance  %-18s %s' % (k, v))


if __name__ == '__main__':
    main()
