# -*- coding: utf-8 -*-
"""Place the PTEN controls with the final v2 model (frozen; public data only).

    python -I pten_place2.py [--model-dir <RUNS>/final]

For each recording (one H3 = one 64-row window): layer probabilities from the
final model, the classical landmarks found in the recording, then a straight
line searched through the 20 um laminar atlas (AP, ML, depth, two tilts;
coarse then fine) scored by the probabilities plus the landmark anchors
(each detected landmark should sit where its lamina is, at the offset and
spread measured on the public probes), with the craniotomy as a loose prior
(AP -2.2, ML 1.4 mm, SD 0.5 mm). Checks that do not enter the placement: raw
theta peak vs the placed fissure, repeat days of the same mouse, Sextant.
Writes <RUNS>/final/pten/<gid>.json and pten_placements.csv.
"""
import argparse
import json
import os
import pickle
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine as E  # noqa: E402
import paths as P  # noqa: E402
import common as C  # noqa: E402
import pten_place as PP  # noqa: E402  (v1: atlas grid, line scoring, prior, Sextant)
import rounds  # noqa: E402,F401  (Models must be importable for unpickling)

COHORT = os.path.join(P.V1, 'pten_ctl_cohort.json')


STRETCH_SD = 0.06  # atlas um per probe um: IBL, Allen VC, OpenScope median 1.00 (SD ~0.09); VBN 1.14


def lines_labels(L, tops, tilts, n=64, stretch=None):
    """Atlas classes along lines; tilts (N, 2); stretch (N,) atlas um per probe um (default 1)."""
    g = PP.GRID
    shape = np.array(L.shape)
    org = np.array([g['ap'][0], g['dv'][0], g['lr'][0]], float)
    st = np.ones(len(tops)) if stretch is None else np.asarray(stretch, float)
    k = np.arange(n) * P.GRID_UM
    u = np.stack([np.tan(np.deg2rad(tilts[:, 0])), np.ones(len(tilts)), np.tan(np.deg2rad(tilts[:, 1]))], 1)
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    out = np.empty((len(tops), n), int)
    for s0 in range(0, len(tops), 20000):
        sl = slice(s0, s0 + 20000)
        Pp = tops[sl][:, None, :] + (k[None, :, None] * st[sl][:, None, None]) * u[sl][:, None, :]
        idx = np.round((Pp - org) / g['um']).astype(int)
        ok = np.all((idx >= 0) & (idx < shape), axis=-1)
        idx = np.clip(idx, 0, shape - 1)
        cls = L[idx[..., 0], idx[..., 1], idx[..., 2]].astype(int)
        cls[~ok] = C.CI['other']
        out[sl] = cls
    return out


def line_points(top, tilt_ap, tilt_ml, stretch=1.0, n=64):
    u = np.array([np.tan(np.deg2rad(tilt_ap)), 1.0, np.tan(np.deg2rad(tilt_ml))])
    u /= np.linalg.norm(u)
    return top[None, :] + (np.arange(n) * P.GRID_UM * stretch)[:, None] * u[None, :]


def _grid(ap_r, ml_r, dv_r, til, sts):
    A, M, Dv, Ta, Tm, St = np.meshgrid(ap_r, ml_r, dv_r, til, til, sts, indexing='ij')
    tops = np.stack([PP.BREGMA['ap'] - A.ravel() * 1000.0, Dv.ravel(), PP.BREGMA['lr'] + M.ravel() * 1000.0], 1)
    return tops, np.stack([Ta.ravel(), Tm.ravel()], 1), St.ravel()


STRETCHES = (0.9, 0.95, 1.0, 1.05, 1.1, 1.15)
_COARSE = {}


def coarse_lines(L, stretches=STRETCHES):
    """The coarse line grid and its atlas classes. The same for every recording, so it is
    built once and kept on disk next to the runs (about 120 MB)."""
    import zlib
    key = '%08x_%s' % (zlib.crc32(np.ascontiguousarray(L).tobytes()), '-'.join('%g' % v for v in stretches))
    if key in _COARSE:
        return _COARSE[key]
    tops, tilts, st = _grid(np.arange(-1.2, -3.61, -0.1), np.arange(0.4, 2.81, 0.1), np.arange(600, 2801, 40),
                            np.array([-10.0, 0.0, 10.0]), np.array(stretches))
    f = os.path.join(P.RUNS, 'coarse_lines_%s.npy' % key)
    if os.path.exists(f):
        cls = np.load(f)
    else:
        cls = np.empty((len(tops), 64), np.uint8)
        for s0 in range(0, len(tops), 50000):
            sl = slice(s0, s0 + 50000)
            cls[sl] = lines_labels(L, tops[sl], tilts[sl], 64, st[sl])
        tmp = f + '.%d.tmp.npy' % os.getpid()
        np.save(tmp, cls)
        try:
            os.replace(tmp, f)
        except OSError:
            pass
    _COARSE[key] = (tops, tilts, st, cls)
    return _COARSE[key]


def place(L, emis, lm, cal, anchor_w, ap0=-2.2, ml0=1.4, keep=3000, stretches=STRETCHES, temp=1.0,
          stretch_sd=None):
    """Lines through the atlas: AP, ML, top depth, two tilts and a stretch (the probe's 20 um
    in atlas um; brains and registrations differ in scale). Scored by the emissions (times
    temp: rows are correlated, so a temp below 1 lets the priors and anchors speak), the
    craniotomy prior, a stretch prior and, optionally, the landmark anchors."""
    n = emis.shape[0]
    ssd = STRETCH_SD if stretch_sd is None else stretch_sd
    rows = np.arange(n)[None, :]

    def full_score(tops, tilts, st, cls=None):
        s = np.empty(len(tops))
        for s0 in range(0, len(tops), 50000):
            sl = slice(s0, s0 + 50000)
            c = lines_labels(L, tops[sl], tilts[sl], n, st[sl]) if cls is None else cls[sl, :n]
            s[sl] = emis[rows, c].sum(axis=1)
        return temp * s + PP.prior_logp(tops, tilts, ap0, ml0) - 0.5 * ((st - 1.0) / ssd) ** 2
    tops, tilts, st, CL = coarse_lines(L, stretches)
    s = full_score(tops, tilts, st, CL)
    top = np.argsort(s)[-keep:]
    tops, tilts, st, s = tops[top], tilts[top], st[top], s[top]
    if anchor_w > 0 and lm:
        s = s + E.anchor_scores(CL[top, :n].astype(int), lm, cal, 0, anchor_w)
    cand = [(tops, tilts, st, s)]
    for b in np.argsort(s)[-20:]:
        ap_b = -(tops[b, 0] - PP.BREGMA['ap']) / 1000.0
        ml_b = (tops[b, 2] - PP.BREGMA['lr']) / 1000.0
        t2, a2, s2 = _grid(ap_b + np.arange(-0.1, 0.101, 0.05), ml_b + np.arange(-0.1, 0.101, 0.05),
                           tops[b, 1] + np.arange(-40, 41, 20.0), np.array([-5.0, 0.0, 5.0]),
                           st[b] + np.array([-0.025, 0.0, 0.025]))
        a2 = np.clip(a2 + tilts[b][None, :], -15, 15)
        ss = full_score(t2, a2, s2)
        if anchor_w > 0 and lm:
            ss = ss + E.anchor_scores(lines_labels(L, t2, a2, n, s2), lm, cal, 0, anchor_w)
        cand.append((t2, a2, s2, ss))
    return (np.concatenate([c[0] for c in cand]), np.concatenate([c[1] for c in cand]),
            np.concatenate([c[3] for c in cand]), np.concatenate([c[2] for c in cand]))


def summarize(T, Ta, S, St):
    sm = PP.summarize(T, Ta, S)
    i = int(np.argmax(S))
    w = np.exp((S - S.max()) / PP.TAU)
    w /= w.sum()
    sm['stretch'] = float(St[i])
    sm['sd_stretch'] = float(np.sqrt(np.sum(w * (St - np.sum(w * St)) ** 2)))
    return sm


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model-dir', default=os.path.join(P.RUNS, 'final'))
    a = ap.parse_args()
    M = pickle.load(open(os.path.join(a.model_dir, 'model.pkl'), 'rb'))
    cfg = json.load(open(os.path.join(a.model_dir, 'config.json')))
    cal = cfg['calibration']
    anchor_w = float(cfg.get('anchors', 1.0))
    L = PP.atlas_grid()
    out = os.path.join(a.model_dir, 'pten')
    os.makedirs(out, exist_ok=True)
    rows = []
    cohort = json.load(open(COHORT))['recordings']
    for r in cohort:
        f = os.path.join(P.FEATS, 'pten', r['gid'] + '.npz')
        if not os.path.exists(f):
            print('no features', r['gid'])
            continue
        pr = E.load_probe(f, with_labels=False)
        it = M.inputs(pr, 0)
        Pw = M.predict([it])[0]
        lm = it[2]
        em = E.emissions(Pw, M.prior, float(cfg.get('alpha', 1.0)))
        n = Pw.shape[0]
        T, Ta, S, St = place(L, np.pad(em, ((0, 64 - n), (0, 0))) if n < 64 else em, lm, cal, anchor_w,
                             temp=float(cfg.get('temp', 1.0)), stretch_sd=cfg.get('stretch_sd'))
        sm = summarize(T, Ta, S, St)
        pts = line_points(np.array(sm['top_ccf_um']), sm['tilt_ap_deg'], sm['tilt_ml_deg'], sm['stretch'])
        lab = lines_labels(L, np.array([sm['top_ccf_um']]), np.array([[sm['tilt_ap_deg'], sm['tilt_ml_deg']]]),
                           64, [sm['stretch']])[0]
        reading = Pw.argmax(1)
        agree = float(np.mean(lab[:n] == reading))
        lm_check = {}
        for k, rr in lm.items():
            if k in cal:
                e = E.expected_row(lab, k)
                lm_check[k] = {'contact': int(rr) + 1, 'lamina_contact': None if not np.isfinite(e) else float(e) + 1,
                               'offset_um': None if not np.isfinite(e) else float((rr - e) * 20 - cal[k]['mu']),
                               'sd_um': cal[k]['sd']}
        info = pr['info']
        thp = pr.get('theta_pow_th')
        fiss = next((i for i in range(1, 64) if lab[i - 1] == C.CI['ca1slm'] and lab[i] in (
            C.CI['ml_up'], C.CI['gcl'], C.CI['hil'])), None)
        th_peak = int(np.argmax(thp)) if thp is not None else None
        sx = PP.sextant_line(r['gid'])
        d_sx = None
        if sx is not None:
            sxp = sx[0][None, :] + np.linspace(0, 1, 64)[:, None] * (sx[1] - sx[0])[None, :]
            d_sx = float(np.median(np.linalg.norm(sxp - pts, axis=1)))
        has_ca1 = bool(np.isin(reading, [C.CI[c] for c in ('ca1so', 'ca1sp', 'ca1sr', 'ca1slm')]).any())
        has_dg = bool(np.isin(reading, [C.CI[c] for c in ('gcl', 'hil', 'ml_up', 'ml_lo')]).any())
        quality = 'full' if (has_ca1 and has_dg and agree >= 0.7 and len(lm) >= 4) else 'partial'
        rec = {'mouse': r['mouse'], 'gid': r['gid'], 'condition': r.get('condition'), 'placement': sm,
               'contacts_ccf_um': pts.round(1).tolist(), 'layers_at_placement': [C.CLASSES[c] for c in lab],
               'layers_read': [C.CLASSES[c] for c in reading], 'agreement': agree,
               'probabilities': np.round(Pw, 4).tolist(), 'landmarks': {k: int(v) + 1 for k, v in lm.items()},
               'landmark_check': lm_check, 'theta_peak_contact': None if th_peak is None else th_peak + 1,
               'fissure_contact': None if fiss is None else fiss + 1,
               'theta_peak_to_fissure_um': None if (th_peak is None or fiss is None) else float((th_peak - fiss) * 20),
               'sextant_median_distance_um': d_sx, 'quality': quality,
               'n_ripples': info['n_ripples'], 'n_ds': info['n_ds'], 'ds_types': info['ds_types'],
               'seconds': info.get('seconds'), 'settings': {k: cfg.get(k) for k in ('temp', 'stretch_sd', 'anchors', 'alpha')},
               'bad_rows': info['bad_rows']}
        json.dump(rec, open(os.path.join(out, r['gid'] + '.json'), 'w'), indent=1, default=float)
        rows.append({'mouse': r['mouse'], 'gid': r['gid'], 'condition': r.get('condition'), 'quality': quality,
                     'ap_mm': sm['ap_mm'], 'ml_mm': sm['ml_mm'], 'top_dv_um': sm['top_dv_um'],
                     'tilt_ap': sm['tilt_ap_deg'], 'tilt_ml': sm['tilt_ml_deg'], 'sd_ap_um': sm['sd_ap_um'],
                     'sd_ml_um': sm['sd_ml_um'], 'sd_dv_um': sm['sd_dv_um'], 'agreement': agree,
                     'n_landmarks': len(lm), 'gcl_contact': next((i + 1 for i, c in enumerate(lab) if c == C.CI['gcl']),
                                                                 None),
                     'fissure_contact': rec['fissure_contact'], 'theta_peak_contact': rec['theta_peak_contact'],
                     'theta_peak_to_fissure_um': rec['theta_peak_to_fissure_um'], 'sextant_dist_um': d_sx,
                     'layers': ' '.join(dict.fromkeys(C.CLASSES[c] for c in lab))})
        print(r['mouse'], r['condition'], quality, 'AP %.2f ML %.2f DV %.0f agree %.2f lm %d' % (
            sm['ap_mm'], sm['ml_mm'], sm['top_dv_um'], agree, len(lm)), rows[-1]['layers'], flush=True)
    pd.DataFrame(rows).to_csv(os.path.join(out, 'pten_placements.csv'), index=False)


if __name__ == '__main__':
    main()
