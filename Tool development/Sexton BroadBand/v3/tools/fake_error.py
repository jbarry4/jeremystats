# -*- coding: utf-8 -*-
"""Fake-error recovery test, atlas style (TRACK_ANCHORED.md 5a): can the candidate-track machinery undo a known
placement error?

    python -I tools/fake_error.py --run <run> [--trials 3] [--limit N] [--out <file>]

Input: the run's held-out H3-like windows (runs/<run>/oof_h3.pkl from tools/v3_oof.py): per window the model's
per-row layer probabilities (read from the recording only) and the rows' atlas coordinates, treated here as the
truth. For each window and trial: move the true track by a known error (AP and ML uniform +-100 um, DV uniform
+-100 um, tilts uniform +-3 deg) and call the atlas sequence at the moved track the "published" labels. Then do
what training does: enumerate candidate corrections around the moved track (the candidate_tracks.py grid:
AP/ML +-150 um in 50 um steps, DV +-160 um in 20 um steps, tilt -5/0/+5 deg, stretch 0.9/1/1.1; the same prior),
score each by the model's log-likelihood of its sequence plus its prior, and take the best. Recovery: the
recovered contacts against the true ones (DV, AP, ML error, um), and the share of rows whose recovered layer
equals the true layer, against doing nothing (the moved labels). Reports the share of windows recovered within
20 and 40 um of DV.
"""
import argparse
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg, labels  # noqa: E402
sys.path.insert(0, HERE)
from candidate_tracks import rot  # noqa: E402


def move(P, d_ap, d_dv, d_ml, t_ap, t_ml, k=1.0):
    """Rigid move about the track centre: shifts in (ap, dv, lr) and two tilts, optional stretch."""
    c = P.mean(axis=0)
    _, _, vt = np.linalg.svd(P - c, full_matrices=False)
    u = vt[0] if vt[0][1] >= 0 else -vt[0]
    s = (P - c) @ u
    resid = (P - c) - s[:, None] * u[None, :]
    Rm = rot('lr', t_ap) @ rot('ap', t_ml)
    return c + np.array([d_ap, d_dv, d_ml]) + (s[:, None] * k * u[None, :] + resid) @ Rm.T


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--trials', type=int, default=3)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--err-um', type=float, default=75.0, help='the prior: stated 3D error of the labels')
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    A = labels.atlas()
    oof = pickle.load(open(os.path.join(cfg.ROOT, 'runs', a.run, 'oof_h3.pkl'), 'rb'))
    keys = sorted(oof)[:a.limit] if a.limit else sorted(oof)
    rng = np.random.default_rng(11)
    sd_t = a.err_um / np.sqrt(3.0)
    xy = 50.0 * np.arange(-3, 4)
    dz = 20.0 * np.arange(-8, 9)
    T = np.stack(np.meshgrid(xy, dz, xy, indexing='ij'), -1).reshape(-1, 3)  # (ap, dv, lr)
    res = []
    for key in keys:
        o = oof[key]
        truth = np.asarray(o['ccf'], float)
        if not np.isfinite(truth).all():
            continue
        logP = np.log(np.maximum(np.asarray(o['P'], float), 1e-9))
        true_seq = A.classes_at(truth[:, 0], truth[:, 1], truth[:, 2])
        for _ in range(a.trials):
            err = (rng.uniform(-100, 100), rng.uniform(-100, 100), rng.uniform(-100, 100), rng.uniform(-3, 3),
                   rng.uniform(-3, 3))
            moved = move(truth, *err)
            pub_seq = A.classes_at(moved[:, 0], moved[:, 1], moved[:, 2])
            best = (-np.inf, None, None)
            for ta in (-5.0, 0.0, 5.0):
                for tm in (-5.0, 0.0, 5.0):
                    for k in (0.9, 1.0, 1.1):
                        base = move(moved, 0, 0, 0, ta, tm, k)  # the candidate's tilt and stretch about the centre
                        pts = base[None, :, :] + T[:, None, :]
                        cls = A.classes_at(pts[..., 0].ravel(), pts[..., 1].ravel(), pts[..., 2].ravel()).reshape(len(T), -1)
                        ll = logP[np.arange(cls.shape[1])[None, :], cls].sum(axis=1)
                        lp = (-0.5 * ((T / sd_t) ** 2).sum(axis=1)
                              - 0.5 * ((ta / 3.0) ** 2 + (tm / 3.0) ** 2 + ((k - 1.0) / 0.07) ** 2))
                        sc = ll + lp
                        j = int(np.argmax(sc))
                        if sc[j] > best[0]:
                            best = (sc[j], pts[j], cls[j])
            rec_pts, rec_seq = best[1], best[2]
            d = (rec_pts - truth).mean(axis=0)  # mean contact displacement after the correction
            d0 = (moved - truth).mean(axis=0)
            res.append({'key': key, 'source': o.get('dataset', key.split('/')[0]),
                        'err': [float(x) for x in err],
                        'dv_err_um': float(d[1]), 'ap_err_um': float(d[0]), 'ml_err_um': float(d[2]),
                        'dv_err0_um': float(d0[1]), 'ap_err0_um': float(d0[0]), 'ml_err0_um': float(d0[2]),
                        'seq_match': float(np.mean(rec_seq == true_seq)),
                        'seq_match0': float(np.mean(pub_seq == true_seq))})
        if len(res) % 30 == 0:
            print(len(res), 'trials', flush=True)
    if not res:
        print('no windows')
        return
    dv = np.abs([r['dv_err_um'] for r in res])
    dv0 = np.abs([r['dv_err0_um'] for r in res])
    apml = np.hypot([r['ap_err_um'] for r in res], [r['ml_err_um'] for r in res])
    apml0 = np.hypot([r['ap_err0_um'] for r in res], [r['ml_err0_um'] for r in res])
    summ = {'run': a.run, 'trials': len(res), 'windows': len({r['key'] for r in res}),
            'dv_within_20um': float(np.mean(dv <= 20)), 'dv_within_40um': float(np.mean(dv <= 40)),
            'dv_within_20um_uncorrected': float(np.mean(dv0 <= 20)), 'dv_within_40um_uncorrected': float(np.mean(dv0 <= 40)),
            'dv_median_um': float(np.median(dv)), 'dv_median_uncorrected_um': float(np.median(dv0)),
            'apml_median_um': float(np.median(apml)), 'apml_median_uncorrected_um': float(np.median(apml0)),
            'seq_match': float(np.mean([r['seq_match'] for r in res])),
            'seq_match_uncorrected': float(np.mean([r['seq_match0'] for r in res]))}
    print(json.dumps(summ, indent=1))
    if a.out:
        json.dump({'summary': summ, 'trials': res}, open(a.out, 'w'), indent=1)


if __name__ == '__main__':
    main()
