# -*- coding: utf-8 -*-
"""The PTEN placement procedure, tested on held-out public windows.

    python -I validate3d.py <run dir> [--anchors W] [--aim-sd 0.3] [--prior-sd 0.5] [--limit N]

Uses the round's out-of-fold probabilities for one H3-like window per probe
(crossing CA1 pyramidale and the granule layer), places it with the same 3D
line search as pten_place2.py (AP, ML, depth, two tilts; anchors; craniotomy
prior centred on the true top contact moved by a random aim miss), and
compares the placed contacts with the histology contacts: depth along the
track, AP, ML, and layers. Writes validate3d.json and validate3d.csv in the
run folder.
"""
import argparse
import json
import os
import pickle
import sys
import zlib

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine as E  # noqa: E402
import paths as P  # noqa: E402
import pten_place as PP  # noqa: E402
import pten_place2 as Q  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('run')
    ap.add_argument('--anchors', type=float, default=1.0)
    ap.add_argument('--aim-sd', type=float, default=0.3)
    ap.add_argument('--prior-sd', type=float, default=0.5)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--tag', default='')
    ap.add_argument('--max-tilt', type=float, default=15.0,
                    help='only tracks this close to vertical (PTEN probes go in vertically)')
    ap.add_argument('--shard', default='')
    ap.add_argument('--merge', type=int, default=0, help='combine N shard csvs of this tag and summarize')
    ap.add_argument('--temp', type=float, default=1.0, help='emission temperature (rows are correlated)')
    ap.add_argument('--stretch-sd', type=float, default=0.0, help='stretch prior SD (0 = pten_place2 default)')
    ap.add_argument('--alpha', type=float, default=1.0, help='emissions = log P - alpha log prior')
    ap.add_argument('--grid', default='', help='several settings in one pass: temp:anchors:stretch_sd:alpha;...')
    a = ap.parse_args()
    run = a.run if os.path.isabs(a.run) else os.path.join(P.RUNS, a.run)
    tag = ('_' + a.tag) if a.tag else ''
    if a.merge:
        d = pd.concat([pd.read_csv(os.path.join(run, 'validate3d%s_s%d.csv' % (tag, i))) for i in range(a.merge)])
        return summarize(d, a, run, tag)
    oof = pickle.load(open(os.path.join(run, 'oof_pten_like.pkl'), 'rb'))
    L = PP.atlas_grid()
    g = PP.GRID
    org = np.array([g['ap'][0], g['dv'][0], g['lr'][0]], float)
    rng = np.random.default_rng(7)
    rows = []
    keys = sorted(oof)
    if a.limit:
        keys = keys[:a.limit]
    if a.shard:
        i, nsh = (int(v) for v in a.shard.split('/'))
        keys = keys[i::nsh]
    paths = {os.path.basename(os.path.dirname(f)) + '/' + os.path.basename(f)[:-4]: f
             for f in __import__('glob').glob(os.path.join(P.FEATS, '*', '*.npz'))}
    # each set's frame offset as the round learned it (per key: the fold that scored it)
    pw = pd.read_csv(os.path.join(run, 'per_window.csv'), usecols=['key', 'frame_um'])
    frame_of = pw.groupby('key')['frame_um'].first().to_dict()
    configs = ([tuple(float(v) for v in c.split(':')) for c in a.grid.split(';') if c] if a.grid else
               [(a.temp, a.anchors, a.stretch_sd, a.alpha)])
    old_sd = PP.prior_logp.__defaults__
    PP.prior_logp.__defaults__ = (a.prior_sd, old_sd[1])
    for key in keys:
        o = oof[key]
        pr = E.load_probe(paths[key], with_labels=True)
        r0 = o['r0']
        co = pr['ccf'][r0:r0 + E.WIN].copy()
        if not np.isfinite(co).all():
            continue
        co[:, 2] = np.where(co[:, 2] < 5700, 11400 - co[:, 2], co[:, 2])
        u = co[-1] - co[0]
        u /= np.linalg.norm(u)
        ap_top = -(co[0, 0] - PP.BREGMA['ap']) / 1000.0
        ml_top = (co[0, 2] - PP.BREGMA['lr']) / 1000.0
        if not (-3.5 <= ap_top <= -1.3 and 0.5 <= ml_top <= 2.7 and 650 <= co[0, 1] <= 2750):
            continue
        tilt = np.degrees(np.arctan(np.abs(u[[0, 2]] / u[1])))
        if tilt.max() > a.max_tilt:
            continue
        rk = np.random.default_rng(zlib.crc32(key.encode()))  # the same aim miss for a probe in every test
        aim_ap = ap_top + rk.normal(0, a.aim_sd)
        aim_ml = ml_top + rk.normal(0, a.aim_sd)
        lm = {k: v - r0 for k, v in o['lm'].items()}  # landmark rows are the probe's; the line is the window's
        truth = pr['labels'][r0:r0 + E.WIN]
        hip = np.isin(truth, E.HIPPO_I)
        fo = float(frame_of.get(key, 0.0))
        oi = int(np.argmin(np.abs(E.SHIFTS - fo)))
        truth_f = pr['stack'][oi, r0:r0 + E.WIN].astype(int)
        hip_f = np.isin(truth_f, E.HIPPO_I)
        reading = o['P'].argmax(1)  # the layer read at each contact, no atlas
        for cfg in configs:
            tmp_, anc_, ssd_, alp_ = cfg
            em = np.log(np.maximum(o['P'], 1e-9)) - alp_ * np.log(np.maximum(o['prior'], 1e-9))
            T, Ta, S, St = Q.place(L, em, lm, o['cal'], anc_, ap0=aim_ap, ml0=aim_ml, temp=tmp_,
                                     stretch_sd=ssd_ or None)
            sm = Q.summarize(T, Ta, S, St)
            pts = Q.line_points(np.array(sm['top_ccf_um']), sm['tilt_ap_deg'], sm['tilt_ml_deg'], sm['stretch'])
            lab = Q.lines_labels(L, np.array([sm['top_ccf_um']]), np.array([[sm['tilt_ap_deg'], sm['tilt_ml_deg']]]),
                                   64, [sm['stretch']])[0]
            diff = (pts - co).mean(axis=0)
            rows.append({'cfg': '%g:%g:%g:%g' % cfg, 'key': key, 'dataset': pr['dataset'], 'precision': pr['precision'],
                         'readF': float((reading == truth_f)[hip_f].mean()) if hip_f.any() else np.nan,
                         'read_tol2F': float(E.tol_hits(reading, truth_f, 2)[hip_f].mean()) if hip_f.any() else np.nan,
                         'along_track_um': float(diff @ u), 'ap_um': float(-diff[0]), 'ml_um': float(diff[2]),
                         'exact': float((lab == truth)[hip].mean()), 'tol1': float(E.tol_hits(lab, truth, 1)[hip].mean()),
                         'tol2': float(E.tol_hits(lab, truth, 2)[hip].mean()), 'n_lm': len(o['lm']),
                         'frame_um': fo, 'along_track_F_um': float(diff @ u) - fo,
                         'exactF': float((lab == truth_f)[hip_f].mean()) if hip_f.any() else np.nan,
                         'tol2F': float(E.tol_hits(lab, truth_f, 2)[hip_f].mean()) if hip_f.any() else np.nan,
                         'tilt_ap': float(tilt[0]), 'tilt_ml': float(tilt[1]), 'stretch_fit': sm['stretch'],
                         'stretch_true': float(np.linalg.norm(co[-1] - co[0]) / (63 * P.GRID_UM))})
    PP.prior_logp.__defaults__ = old_sd
    d = pd.DataFrame(rows)
    if a.shard:
        d.to_csv(os.path.join(run, 'validate3d%s_s%s.csv' % (tag, a.shard.split('/')[0])), index=False)
        return
    summarize(d, a, run, tag)


def summarize(d, a, run, tag):
    d.to_csv(os.path.join(run, 'validate3d%s.csv' % tag), index=False)
    if 'cfg' in d and d['cfg'].nunique() > 1:
        allc = {}
        for c, dc in d.groupby('cfg'):
            allc[c] = summarize_one(dc, a)
            t, an, ss, al = (float(v) for v in c.split(':'))
            allc[c].update({'temp': t, 'anchors': an, 'stretch_sd': ss or Q.STRETCH_SD, 'alpha': al})
        json.dump({'configs': allc}, open(os.path.join(run, 'validate3d%s.json' % tag), 'w'), indent=1)
        cols = ['n', 'depth_median_abs_um', 'exact', 'tol2']
        for c, v in sorted(allc.items(), key=lambda t: -t[1]['tune_half']['exactF']):
            print('%-22s tune: depthF %5.0f within100 %.2f exactF %.3f tol2F %.3f | report: depthF %5.0f exactF %.3f '
                  'tol2F %.3f | readF %.3f' % (c, v['tune_half']['depth_F_median_abs_um'], v['tune_half']['within_100_F'],
                                               v['tune_half']['exactF'], v['tune_half']['tol2F'],
                                               v['report_half']['depth_F_median_abs_um'], v['report_half']['exactF'],
                                               v['report_half']['tol2F'], v['readF']))
        return
    out = summarize_one(d, a)
    json.dump(out, open(os.path.join(run, 'validate3d%s.json' % tag), 'w'), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k not in ('by_dataset', 'frame_corrected')}))
    if 'frame_corrected' in out:
        print('frame corrected', json.dumps({k: v for k, v in out['frame_corrected'].items() if k != 'by_dataset'}))


def summarize_one(d, a):
    at = d['along_track_um'].abs()
    out = {'n': int(len(d)), 'anchors': a.anchors, 'aim_sd_mm': a.aim_sd, 'prior_sd_mm': a.prior_sd,
           'max_tilt': a.max_tilt, 'temp': a.temp, 'stretch_sd': a.stretch_sd or Q.STRETCH_SD,
           'depth_median_abs_um': float(at.median()), 'depth_within_50': float((at <= 50).mean()),
           'depth_within_100': float((at <= 100).mean()), 'depth_over_300': float((at > 300).mean()),
           'ap_median_abs_um': float(d['ap_um'].abs().median()), 'ml_median_abs_um': float(d['ml_um'].abs().median()),
           'exact': float(d['exact'].mean()), 'tol1': float(d['tol1'].mean()), 'tol2': float(d['tol2'].mean()),
           'by_dataset': {k: {'n': int(len(v)), 'depth_median_abs_um': float(v['along_track_um'].abs().median()),
                              'exact': float(v['exact'].mean()), 'tol2': float(v['tol2'].mean())}
                          for k, v in d.groupby('dataset')}}
    if 'along_track_F_um' in d:  # against each set's histology after its frame offset (what the 1D scores call F)
        af = d['along_track_F_um'].abs()
        out['frame_corrected'] = {'depth_median_abs_um': float(af.median()), 'depth_within_50': float((af <= 50).mean()),
                                  'depth_within_100': float((af <= 100).mean()),
                                  'depth_over_300': float((af > 300).mean()),
                                  'exact': float(d['exactF'].mean()), 'tol2': float(d['tol2F'].mean()),
                                  'by_dataset': {k: {'n': int(len(v)),
                                                     'depth_median_abs_um': float(v['along_track_F_um'].abs().median()),
                                                     'exact': float(v['exactF'].mean()),
                                                     'tol2': float(v['tol2F'].mean())}
                                                 for k, v in d.groupby('dataset')}}
        # the halves used to choose settings (even crc) and to report them (odd crc)
        par = d['key'].map(lambda k: zlib.crc32(('half' + k).encode()) % 2)
        for nm, h in (('tune_half', d[par == 0]), ('report_half', d[par == 1])):
            out[nm] = {'n': int(len(h)), 'depth_F_median_abs_um': float(h['along_track_F_um'].abs().median()),
                       'within_100_F': float((h['along_track_F_um'].abs() <= 100).mean()),
                       'exactF': float(h['exactF'].mean()), 'tol2F': float(h['tol2F'].mean())}
    nv = d[d['dataset'] != 'allen_vbn']  # Visual Behavior registrations are stretched ~14%
    out['not_vbn'] = {'n': int(len(nv)), 'depth_median_abs_um': float(nv['along_track_um'].abs().median()),
                      'depth_within_100': float((nv['along_track_um'].abs() <= 100).mean()),
                      'exact': float(nv['exact'].mean()), 'tol2': float(nv['tol2'].mean())}
    if 'readF' in d:
        out['readF'] = float(d['readF'].mean())
        out['read_tol2F'] = float(d['read_tol2F'].mean())
    return out


if __name__ == '__main__':
    main()
