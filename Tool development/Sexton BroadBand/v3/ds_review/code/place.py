# -*- coding: utf-8 -*-
"""Where Sexton thinks each probe sat, as numbers for the review page (DS review, 2026-12-18 night).

    python -I place.py <list.json> <loc_dir> <out_dir> [--keys k1,k2]

The same search as the probe maps (v3/tools/pten_map.py via loc_map.py): every straight 64-contact line of a local grid
(AP, ML, depth, two tilts, a stretch) scored by Sexton's per-contact layer probabilities against the 20 um laminar
atlas plus the craniotomy prior, turned into probabilities by the calibrated temperature. P comes from the Localizer's
localization (loc_id) or from loc_shards.py (<loc_dir>/<key>.json; the same Lab-S-4fold bundle, read on the VACC).
Writes <out_dir>/<key>.json: the most likely line, the 50% and 90% ranges, the blades crossed, and the 300 most likely
lines (for the haze the page draws). Reads only; nothing trains.
"""
import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(V3, 'tools'))
import pten_map as PM  # noqa: E402

LOC = os.path.join(os.path.dirname(V3), 'Sexton Localizer', 'localizations')


def read_P(r, loc_dir):
    if r.get('loc_id'):
        J = json.load(open(os.path.join(LOC, r['loc_id'], 'localization.json'), encoding='utf-8'))
        res = J['result']
        bad = [row['row'] for row in J['probe']['rows'] if row.get('bad')]
        return np.asarray(res['P'], float), res['classes'], bad, J['model']['bundle'], J['model'].get('members') or []
    p = os.path.join(loc_dir, r['key'] + '.json')
    if not os.path.exists(p):
        return None
    J = json.load(open(p))
    bad = [i for i, b in enumerate(J['bad']) if b]
    return np.asarray(J['P'], float), J['classes'], bad, J['bundle'], J['members']


def one(r, loc_dir, L, cal, tau, sigma, top_k=300):
    got = read_P(r, loc_dir)
    if got is None:
        return None
    Pm, classes, bad_rows, bundle, members = got
    ci = {c: i for i, c in enumerate(classes)}
    em = np.log(np.maximum(Pm[:, [ci.get(c, ci['other']) for c in PM.C.CLASSES]], 1e-9))
    bad = np.zeros(len(em), bool)
    for c in r.get('lab_bad') or []:
        if 1 <= c <= len(bad):
            bad[c - 1] = True
    bad[bad_rows] = True
    em[bad] = 0.0
    if em.shape[0] < 64:
        em = np.pad(em, ((0, 64 - em.shape[0]), (0, 0)))
    tops, tilts, st, cls, score = PM.candidates(L, em, {}, cal, anchor_w=0.0)
    w = PM.smooth_depth(PM.weights(score, tau), PM.candidates.shape, sigma)
    i = int(np.argmax(w))
    apc, mlc = PM.ap_ml(tops)
    depth = (tops[:, 1] - PM.PP.BREGMA['dv']) / 1000.0
    Qc = np.zeros((64, len(PM.C.CLASSES)))
    for c in range(64):
        Qc[c] = np.bincount(cls[:, c], weights=w, minlength=len(PM.C.CLASSES))
    blades = {'p_upper': float(np.sum(w[(cls == PM.C.CI['ml_up']).any(axis=1)])),
              'p_lower': float(np.sum(w[(cls == PM.C.CI['ml_lo']).any(axis=1)])),
              'p_hilus': float(np.sum(w[(cls == PM.C.CI['hil']).any(axis=1)])),
              'p_gcl': float(np.sum(w[(cls == PM.C.CI['gcl']).any(axis=1)])),
              'p_ca1sp': float(np.sum(w[(cls == PM.C.CI['ca1sp']).any(axis=1)]))}
    order = np.argsort(w)[::-1][:top_k]
    cand = [[round(float(apc[j]), 3), round(float(mlc[j]), 3), round(float(depth[j]), 3), float(tilts[j, 0]),
             float(tilts[j, 1]), round(float(st[j]), 3), float(w[j])] for j in order]
    vp = [PM.C.CLASSES[int(k)] for k in Pm.argmax(1)] if False else None  # noqa: F841 (the call is the list's own)
    return {'key': r['key'], 'bundle': bundle, 'members': members, 'tau': tau, 'sigma_um': sigma,
            'map': {'ap_mm': float(apc[i]), 'ml_mm': float(mlc[i]), 'top_depth_mm': float(depth[i]),
                    'tilt_ap_deg': float(tilts[i, 0]), 'tilt_ml_deg': float(tilts[i, 1]), 'stretch': float(st[i])},
            'range90': {'ap_mm': PM.wquant(apc, w, (0.05, 0.95)), 'ml_mm': PM.wquant(mlc, w, (0.05, 0.95)),
                        'top_depth_mm': PM.wquant(depth, w, (0.05, 0.95))},
            'range50': {'ap_mm': PM.wquant(apc, w, (0.25, 0.75)), 'ml_mm': PM.wquant(mlc, w, (0.25, 0.75)),
                        'top_depth_mm': PM.wquant(depth, w, (0.25, 0.75))},
            'blades': blades, 'contact_layer': [PM.C.CLASSES[k] for k in Qc.argmax(1)],
            'contact_layer_p': np.round(Qc.max(1), 3).tolist(),
            'P': np.round(Pm, 3).tolist(), 'classes': list(classes),
            'candidates': cand, 'cand_fields': ['ap_mm', 'ml_mm', 'top_depth_mm', 'tilt_ap_deg', 'tilt_ml_deg', 'stretch',
                                                'w'],
            'n_lines': int(len(w)), 'eff_lines': float(1.0 / np.sum(w ** 2))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('list')
    ap.add_argument('loc_dir')
    ap.add_argument('out')
    ap.add_argument('--keys', default='')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    cfg = json.load(open(os.path.join(PM.V2_FINAL, 'config.json')))
    cal = cfg['calibration']
    calj = json.load(open(os.path.join(PM.OUT, 'calibration.json')))
    cj = calj.get('chosen_joint') or {}
    tau = float(cj.get('tau') or calj.get('chosen_tau', PM.PP.TAU))
    sigma = float(cj.get('sigma_um') or 0.0)
    L = PM.PP.atlas_grid()
    recs = json.load(open(a.list, encoding='utf-8'))
    if a.keys:
        want = set(a.keys.split(','))
        recs = [r for r in recs if r['key'] in want]
    for r in recs:
        dst = os.path.join(a.out, r['key'] + '.json')
        if os.path.exists(dst):
            continue
        t0 = time.time()
        rec = one(r, a.loc_dir, L, cal, tau, sigma)
        if rec is None:
            PM.log(r['key'], 'no layer reading yet')
            continue
        json.dump(rec, open(dst, 'w'))
        PM.log(r['key'], 'AP %.2f ML %.2f top %.2f mm; lower blade %.0f%%; %.0f s' % (
            rec['map']['ap_mm'], rec['map']['ml_mm'], rec['map']['top_depth_mm'], 100 * rec['blades']['p_lower'],
            time.time() - t0))


if __name__ == '__main__':
    main()
