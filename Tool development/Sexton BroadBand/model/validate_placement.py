# -*- coding: utf-8 -*-
"""Test the PTEN placement procedure itself on held-out public recordings.

    python -I validate_placement.py

A PTEN recording is one H3: 64 contacts, 20 um apart, 1.26 mm, crossing
CA1's cell layer and the dentate's granule layer. Every held-out IBL shank
(histology "Absolute") holds stretches like that. For each shank, the
64-row stretch with the most hippocampus that crosses both cell layers is
placed exactly the way pten_place.py places a PTEN recording: the
out-of-fold layer probabilities (from the model that never saw that lab),
a straight line searched through the atlas in AP, ML, depth and two tilts,
and a loose prior around where the probe was aimed. The aim here is the
histology's own top contact moved by a random 0.3 mm in AP and ML (a
realistic stereotaxic miss), so the prior does not hand over the answer.

The placed contacts are then compared with the histology contacts:
distance, depth along the track, AP and ML, and the layers of every
contact. Adds 'placement_validation' to results.json and writes
placement_validation.csv.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402
import train_eval as T  # noqa: E402
import pten_place as PP  # noqa: E402

AIM_SD_MM = 0.3


def tilt_of(u):
    """Tilts (deg) in the line_points convention: u ~ [tan(ap), 1, tan(ml)]."""
    u = u / u[1]
    return float(np.degrees(np.arctan(u[0]))), float(np.degrees(np.arctan(u[2])))


def main():
    rng = np.random.default_rng(7)
    res = json.load(open(os.path.join(C.OUT, 'results.json')))
    rnd = res['rounds'][-1]['round']
    z = np.load(os.path.join(C.OUT, 'oof_round%d.npz' % rnd))
    shanks = [s for s in T.load_all() if s['key'] in z.files and s['meta']['dataset'] == 'ibl'
              and s['meta']['precision'] == 'Absolute']
    allL = np.concatenate([s['labels'] for s in shanks])
    prior = (np.bincount(allL, minlength=T.K) + 1.0)
    prior /= prior.sum()
    L = PP.atlas_grid()
    g = PP.GRID
    org = np.array([g['ap'][0], g['dv'][0], g['lr'][0]], float)
    SP, GCL = C.CI['ca1sp'], C.CI['gcl']
    rows = []
    for s in shanks:
        best = None
        for wi, r0 in enumerate(s['starts']):
            lab = s['labels'][r0:r0 + C.WIN]
            if len(lab) < C.WIN or not ((lab == SP).any() and (lab == GCL).any()):
                continue
            co = s['coords'][r0:r0 + C.WIN].copy()
            if not np.isfinite(co).all():
                continue
            nh = int(np.isin(lab, T.HIPPO_I).sum())
            if best is None or nh > best[0]:
                best = (nh, wi, r0, co)
        if best is None:
            continue
        nh, wi, r0, co = best
        co[:, 2] = np.where(co[:, 2] < 5700, 11400 - co[:, 2], co[:, 2])  # right hemisphere, as the atlas grid
        u = co[-1] - co[0]
        u /= np.linalg.norm(u)
        t_ap, t_ml = tilt_of(u)
        ap_top = -(co[0, 0] - PP.BREGMA['ap']) / 1000.0
        ml_top = (co[0, 2] - PP.BREGMA['lr']) / 1000.0
        if not (-3.3 <= ap_top <= -1.5 and 0.7 <= ml_top <= 2.3 and 700 <= co[0, 1] <= 2700):
            continue  # outside the search box built for the PTEN craniotomy
        if max(abs(t_ap), abs(t_ml)) > 15:
            continue  # steeper than the search allows
        aim_ap = ap_top + rng.normal(0, AIM_SD_MM)
        aim_ml = ml_top + rng.normal(0, AIM_SD_MM)
        emis = T.emissions(z[s['key']][wi], prior)
        Tt, Ta, S = PP.search(L, emis, ap0=aim_ap, ml0=aim_ml)
        sm = PP.summarize(Tt, Ta, S)
        pts = PP.line_points(np.array(sm['top_ccf_um']), sm['tilt_ap_deg'], sm['tilt_ml_deg'])
        idx = np.clip(np.round((pts - org) / g['um']).astype(int), 0, np.array(L.shape) - 1)
        at = L[idx[:, 0], idx[:, 1], idx[:, 2]].astype(int)
        truth = s['labels'][r0:r0 + C.WIN]
        hip = np.isin(truth, T.HIPPO_I)
        d3 = np.linalg.norm(pts - co, axis=1)
        diff = (pts - co).mean(axis=0)
        rows.append({'key': s['key'], 'lab': s['meta']['lab'], 'n_hip_rows': nh,
                     'tilt_ap_true': t_ap, 'tilt_ml_true': t_ml,
                     'tilt_ap_fit': sm['tilt_ap_deg'], 'tilt_ml_fit': sm['tilt_ml_deg'],
                     'aim_miss_mm': float(np.hypot(aim_ap - ap_top, aim_ml - ml_top)),
                     'median_contact_distance_um': float(np.median(d3)),
                     'along_track_um': float(diff @ u), 'dv_um': float(diff[1]),
                     'ap_um': float(-diff[0]), 'ml_um': float(diff[2]),
                     'exact': float((at == truth)[hip].mean()),
                     'tol1': float(T.tol_hits(at, truth, 1)[hip].mean()),
                     'tol2': float(T.tol_hits(at, truth, 2)[hip].mean()),
                     'sd_ap_um': sm['sd_ap_um'], 'sd_ml_um': sm['sd_ml_um'], 'sd_dv_um': sm['sd_dv_um']})
        r = rows[-1]
        print('%-40s %-18s 3D %4.0f  track %+5.0f  AP %+5.0f  ML %+5.0f  exact %.2f tol2 %.2f' % (
            s['key'][:40], r['lab'], r['median_contact_distance_um'], r['along_track_um'], r['ap_um'], r['ml_um'],
            r['exact'], r['tol2']), flush=True)
    d = pd.DataFrame(rows)
    d.to_csv(os.path.join(C.OUT, 'placement_validation.csv'), index=False)
    at = d['along_track_um'].abs()
    out = {'n_shanks': int(len(d)), 'n_labs': int(d['lab'].nunique()), 'aim_sd_mm': AIM_SD_MM,
           'median_contact_distance_um': float(d['median_contact_distance_um'].median()),
           'along_track_median_abs_um': float(at.median()),
           'along_track_within_50um': float((at <= 50).mean()),
           'along_track_within_100um': float((at <= 100).mean()),
           'along_track_over_300um': float((at > 300).mean()),
           'along_track_median_signed_um': float(d['along_track_um'].median()),
           'ap_median_abs_um': float(d['ap_um'].abs().median()),
           'ml_median_abs_um': float(d['ml_um'].abs().median()),
           'exact': float(d['exact'].mean()), 'tol1': float(d['tol1'].mean()), 'tol2': float(d['tol2'].mean()),
           'exact_median': float(d['exact'].median())}
    print(out, flush=True)
    res = json.load(open(os.path.join(C.OUT, 'results.json')))
    res['placement_validation'] = out
    json.dump(res, open(os.path.join(C.OUT, 'results.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
