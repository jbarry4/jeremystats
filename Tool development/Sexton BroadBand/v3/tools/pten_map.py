# -*- coding: utf-8 -*-
"""Where each PTEN baseline probe most likely sat, and how sure that is: a probability map per recording.

    python -I tools/pten_map.py calibrate [--runs round5_ptenw] [--limit 240] [--jobs 4]
    python -I tools/pten_map.py map [--from v2|v3] [--run <v3 run>] [--tau T] [--mice m26,m2] [--out DIR]

These mice have no histology and no landmark calls, so the answer is a probability, not a line. Every
candidate straight probe (AP, ML, depth, two tilts, a stretch: about 1.3 million lines on a local grid
around the best one) is scored the way Sexton v2 places probes: the model's layer probabilities at all 64
contacts against the 20 um laminar atlas, the landmarks found in the recording's own signals (ripple
layer, sharp-wave sink, theta maximum and the like), and the craniotomy as a loose prior (AP -2.2,
ML 1.4 mm, SD 0.5 mm). Scores become probabilities through one temperature: neighbouring contacts are
not independent, so the raw likelihood is far too sure of itself.

calibrate  picks that temperature on public probes with histology (out-of-fold H3-like windows, the same
           test as v2's validate3d.py: the craniotomy prior centred on the true track moved by a random
           aim miss), so that the true track sits inside the central 50% and 90% ranges about 50% and 90%
           of the time. Writes calibration.json.
map        draws, per recording, the most likely probe as a solid line and every other candidate as a
           blue haze whose opacity follows its probability, the way a phone map shows a position: on a
           coronal and a sagittal atlas section, with the 50% and 90% regions outlined, and beside it the
           layer each contact most likely sits in, fading where that is uncertain. Writes one PNG per
           recording, a PDF of all of them, and <mouse>_<gid>.json with the numbers.
"""
import argparse
import glob
import json
import os
import sys
import time
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
SB = os.path.dirname(V3)
sys.path.insert(0, os.path.join(SB, 'v2'))
sys.path.insert(0, os.path.join(SB, 'model'))
import engine as E  # noqa: E402
import paths as P  # noqa: E402
import pten_place as PP  # noqa: E402
import pten_place2 as Q  # noqa: E402
import common as C  # noqa: E402

AP0, ML0 = -2.2, 1.4  # the craniotomy (Sextant answer 7), a loose prior
# AP and ML over the whole dorsal hippocampus (a narrower box cut the prior-led sideways spread off at its
# edges), depth +-600 um around v2's best line, tilts and stretch around their priors: about 1 million lines
GRID = {'ap': (-3.6, -1.2), 'ml': (0.4, 2.8), 'step': 0.1, 'step_dv': 20.0, 'half_dv': 600.0,
        'tilts': (-8.0, 0.0, 8.0), 'stretches': (0.94, 1.0, 1.06)}
TAUS = (1.0, 2.0, 4.0, 8.0, 12.0, 16.0, 24.0, 32.0, 48.0, 64.0)
HIST_EDGES = np.arange(-1500.0, 1500.0 + 1e-9, 10.0)  # um along the track, for the posterior histograms
SIGMAS = (0.0, 50.0, 75.0, 100.0, 125.0, 150.0, 200.0, 250.0)  # a systematic depth spread (um) added on top
OUT = os.environ.get('SEXTON_MAP_OUT') or r'E:\Sexton Data\v3\maps'
V2_FINAL = os.path.join(P.RUNS, 'final')


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def ap_ml(tops):
    return -(tops[:, 0] - PP.BREGMA['ap']) / 1000.0, (tops[:, 2] - PP.BREGMA['lr']) / 1000.0


# ------------------------------------------------------------------ the candidate probes and their scores
def candidates(L, em, lm, cal, ap0=AP0, ml0=ML0, temp=1.0, ssd=0.06, anchor_w=1.0, grid=GRID):
    """Every line of a uniform local grid around v2's best line, with its atlas classes and score.
    Returns tops (N, 3) CCF um, tilts (N, 2), stretch (N,), classes (N, n) uint8, score (N,)."""
    T, Ta, S, St = Q.place(L, em, lm, cal, anchor_w, ap0=ap0, ml0=ml0, temp=temp, stretch_sd=ssd)
    b = int(np.argmax(S))
    aps = np.arange(grid['ap'][1], grid['ap'][0] - 1e-9, -grid['step'])
    mls = np.arange(grid['ml'][0], grid['ml'][1] + 1e-9, grid['step'])
    dvs = T[b, 1] + np.arange(-grid['half_dv'], grid['half_dv'] + 1e-9, grid['step_dv'])
    dvs = dvs[(dvs >= PP.GRID['dv'][0]) & (dvs < PP.GRID['dv'][1])]
    tops, tilts, st = Q._grid(aps, mls, dvs, np.array(grid['tilts'], float), np.array(grid['stretches'], float))
    n = em.shape[0]
    rows = np.arange(n)[None, :]
    cls = np.empty((len(tops), n), np.uint8)
    score = np.empty(len(tops))
    for s0 in range(0, len(tops), 40000):
        sl = slice(s0, s0 + 40000)
        c = Q.lines_labels(L, tops[sl], tilts[sl], n, st[sl])
        cls[sl] = c
        s = temp * em[rows, c].sum(axis=1)
        if anchor_w > 0 and lm:
            s = s + E.anchor_scores(c, lm, cal, 0, anchor_w)
        score[sl] = s
    score += PP.prior_logp(tops, tilts, ap0, ml0) - 0.5 * ((st - 1.0) / ssd) ** 2
    candidates.shape = (len(aps), len(mls), len(dvs), len(grid['tilts']), len(grid['tilts']), len(grid['stretches']))
    return tops, tilts, st, cls, score


def smooth_depth(w, shape, sigma_um, step_um=GRID['step_dv']):
    """Spread each line's probability along the depth axis of the grid (Gaussian, SD sigma_um): the systematic
    part of the depth uncertainty that the calibration measured (registrations and label conventions differ
    between labs), which one recording's likelihood cannot show."""
    if not sigma_um:
        return w
    from scipy.ndimage import gaussian_filter1d
    ws = gaussian_filter1d(w.reshape(shape), sigma_um / step_um, axis=2, mode='constant')
    ws = ws.ravel()
    return ws / ws.sum()


def weights(score, tau):
    w = np.exp((score - score.max()) / tau)
    return w / w.sum()


def wquant(v, w, qs):
    o = np.argsort(v)
    c = np.cumsum(w[o])
    return [float(v[o][min(len(v) - 1, int(np.searchsorted(c, q)))]) for q in qs]


def pit(v, w, truth):
    """Posterior probability below the truth (half of any tie): uniform on [0, 1] when calibrated."""
    return float(np.sum(w[v < truth]) + 0.5 * np.sum(w[v == truth]))


# ------------------------------------------------------------------ calibrate: the temperature from public probes
def _cal_one(args):
    key, run, aim_sd, prior_sd = args
    import pickle
    import pandas as pd
    oof = _cal_one.oof.get(run)
    if oof is None:
        oof = pickle.load(open(os.path.join(P.RUNS, run, 'oof_pten_like.pkl'), 'rb'))
        pw = pd.read_csv(os.path.join(P.RUNS, run, 'per_window.csv'), usecols=['key', 'frame_um'])
        _cal_one.oof[run] = oof
        _cal_one.frame[run] = pw.groupby('key')['frame_um'].first().to_dict()
    if _cal_one.L is None:
        _cal_one.L = PP.atlas_grid()
        _cal_one.paths = {os.path.basename(os.path.dirname(f)) + '/' + os.path.basename(f)[:-4]: f
                          for f in glob.glob(os.path.join(P.FEATS, '*', '*.npz'))}
    o = oof[key]
    pr = E.load_probe(_cal_one.paths[key], with_labels=True)
    r0 = o['r0']
    co = pr['ccf'][r0:r0 + E.WIN].copy()
    if not np.isfinite(co).all():
        return None
    co[:, 2] = np.where(co[:, 2] < 5700, 11400 - co[:, 2], co[:, 2])
    u = co[-1] - co[0]
    u /= np.linalg.norm(u)
    ap_top = -(co[0, 0] - PP.BREGMA['ap']) / 1000.0
    ml_top = (co[0, 2] - PP.BREGMA['lr']) / 1000.0
    if not (-3.5 <= ap_top <= -1.3 and 0.5 <= ml_top <= 2.7 and 650 <= co[0, 1] <= 2750):
        return None
    tilt = np.degrees(np.arctan(np.abs(u[[0, 2]] / u[1])))
    if tilt.max() > 15.0:
        return None
    rk = np.random.default_rng(zlib.crc32(key.encode()))  # the same aim miss as validate3d.py
    aim_ap = ap_top + rk.normal(0, aim_sd)
    aim_ml = ml_top + rk.normal(0, aim_sd)
    lm = {k: v - r0 for k, v in o['lm'].items()}
    em = np.log(np.maximum(o['P'], 1e-9))  # alpha 0, as in v2's final settings
    old = PP.prior_logp.__defaults__
    PP.prior_logp.__defaults__ = (prior_sd, old[1])
    try:
        tops, tilts, st, cls, score = candidates(_cal_one.L, em, lm, o['cal'], ap0=aim_ap, ml0=aim_ml)
    finally:
        PP.prior_logp.__defaults__ = old
    fo = float(_cal_one.frame[run].get(key, 0.0))
    # compare probe centres (the mean of the 64 contacts), as validate3d.py does: a top contact alone
    # carries the stretch (VBN tracks run about 14% long in atlas um), which is not a placement error
    c_true = (co + fo * u[None, :]).mean(axis=0)  # the set's frame offset, as validate3d.py scores along the track
    uc = np.stack([np.tan(np.deg2rad(tilts[:, 0])), np.ones(len(tilts)), np.tan(np.deg2rad(tilts[:, 1]))], 1)
    uc /= np.linalg.norm(uc, axis=1, keepdims=True)
    centres = tops + (31.5 * P.GRID_UM * st)[:, None] * uc
    along = (centres - c_true[None, :]) @ u  # where each candidate's centre sits along the true track
    ap_c, ml_c = ap_ml(centres)
    ap_t, ml_t = ap_ml(c_true[None, :])
    out = {'key': key, 'run': run, 'dataset': pr['dataset'], 'pit': {}, 'width90': {}, 'hist': {}}
    for tau in TAUS:
        w = weights(score, tau)
        out['pit'][str(tau)] = {'along': pit(along, w, 0.0), 'ap': pit(ap_c, w, float(ap_t[0])),
                                'ml': pit(ml_c, w, float(ml_t[0]))}
        lo, hi = wquant(along, w, (0.05, 0.95))
        out['width90'][str(tau)] = hi - lo
        # the posterior of the centre along the true track, kept so a systematic spread can be added later
        h, _ = np.histogram(np.clip(along, HIST_EDGES[0] + 1, HIST_EDGES[-1] - 1), bins=HIST_EDGES, weights=w)
        out['hist'][str(tau)] = np.round(h, 7).tolist()
    i = int(np.argmax(score))
    out['map_along_um'] = float(along[i])
    return out


_cal_one.oof, _cal_one.frame, _cal_one.L, _cal_one.paths = {}, {}, None, {}


def _cal_generic(args):
    """One held-out window in the generic format (tools/v3_oof.py): P (64, K), lm, ccf (64, 3), dataset."""
    key, o, aim_sd, prior_sd = args
    if _cal_one.L is None:
        _cal_one.L = PP.atlas_grid()
    if not hasattr(_cal_generic, 'cal'):
        _cal_generic.cal = json.load(open(os.path.join(V2_FINAL, 'config.json')))['calibration']
    co = np.asarray(o['ccf'], float).copy()
    if co.shape[0] != 64 or not np.isfinite(co).all():
        return None
    co[:, 2] = np.where(co[:, 2] < 5700, 11400 - co[:, 2], co[:, 2])
    u = co[-1] - co[0]
    u /= np.linalg.norm(u)
    c_true = co.mean(axis=0)
    ap_top = -(co[0, 0] - PP.BREGMA['ap']) / 1000.0
    ml_top = (co[0, 2] - PP.BREGMA['lr']) / 1000.0
    if not (-3.5 <= ap_top <= -1.3 and 0.5 <= ml_top <= 2.7 and 650 <= co[0, 1] <= 2750):
        return None
    tilt = np.degrees(np.arctan(np.abs(u[[0, 2]] / u[1])))
    if tilt.max() > 15.0:
        return None
    rk = np.random.default_rng(zlib.crc32(key.encode()))
    aim_ap, aim_ml = ap_top + rk.normal(0, aim_sd), ml_top + rk.normal(0, aim_sd)
    em = np.log(np.maximum(np.asarray(o['P'], float), 1e-9))
    old = PP.prior_logp.__defaults__
    PP.prior_logp.__defaults__ = (prior_sd, old[1])
    try:
        tops, tilts, st, cls, score = candidates(_cal_one.L, em, dict(o.get('lm') or {}), _cal_generic.cal,
                                                 ap0=aim_ap, ml0=aim_ml)
    finally:
        PP.prior_logp.__defaults__ = old
    uc = np.stack([np.tan(np.deg2rad(tilts[:, 0])), np.ones(len(tilts)), np.tan(np.deg2rad(tilts[:, 1]))], 1)
    uc /= np.linalg.norm(uc, axis=1, keepdims=True)
    centres = tops + (31.5 * P.GRID_UM * st)[:, None] * uc
    along = (centres - c_true[None, :]) @ u
    ap_c, ml_c = ap_ml(centres)
    ap_t, ml_t = ap_ml(c_true[None, :])
    out = {'key': key, 'run': 'oof', 'dataset': o.get('dataset', key.split('/')[0]), 'pit': {}, 'width90': {},
           'hist': {}}
    for tau in TAUS:
        w = weights(score, tau)
        out['pit'][str(tau)] = {'along': pit(along, w, 0.0), 'ap': pit(ap_c, w, float(ap_t[0])),
                                'ml': pit(ml_c, w, float(ml_t[0]))}
        lo, hi = wquant(along, w, (0.05, 0.95))
        out['width90'][str(tau)] = hi - lo
        h, _ = np.histogram(np.clip(along, HIST_EDGES[0] + 1, HIST_EDGES[-1] - 1), bins=HIST_EDGES, weights=w)
        out['hist'][str(tau)] = np.round(h, 7).tolist()
    out['map_along_um'] = float(along[int(np.argmax(score))])
    return out


def calibrate(a):
    import pickle
    from concurrent.futures import ProcessPoolExecutor
    jobs = []
    fn = _cal_one
    if a.oof:  # held-out readings from a v3 run (tools/v3_oof.py)
        oof = pickle.load(open(a.oof, 'rb'))
        keys = sorted(oof)
        if a.limit and len(keys) > a.limit:
            keys = keys[::int(np.ceil(len(keys) / a.limit))]
        jobs = [(k, oof[k], a.aim_sd, a.prior_sd) for k in keys]
        fn = _cal_generic
    else:
        for run in a.runs.split(','):
            oof = pickle.load(open(os.path.join(P.RUNS, run, 'oof_pten_like.pkl'), 'rb'))
            keys = sorted(oof)
            if a.limit and len(keys) > a.limit:  # a spread over sets: every k-th key in sorted (set/probe) order
                keys = keys[::int(np.ceil(len(keys) / a.limit))]
            jobs += [(k, run, a.aim_sd, a.prior_sd) for k in keys]
    log('calibration probes to try:', len(jobs))
    res = []
    t0 = time.time()
    with ProcessPoolExecutor(a.jobs) as ex:
        for k, r in enumerate(ex.map(fn, jobs, chunksize=2)):
            if r is not None:
                res.append(r)
            if (k + 1) % 20 == 0:
                log('%d/%d done, %d used, %.0f s' % (k + 1, len(jobs), len(res), time.time() - t0))
    summ = {}
    for tau in TAUS:
        t = str(tau)
        row = {}
        for dim in ('along', 'ap', 'ml'):
            p = np.array([r['pit'][t][dim] for r in res])
            row[dim] = {'in50': float(np.mean((p > 0.25) & (p < 0.75))), 'in90': float(np.mean((p > 0.05) & (p < 0.95))),
                        'below': float(np.mean(p < 0.05)), 'above': float(np.mean(p > 0.95))}
        row['median_width90_um'] = float(np.median([r['width90'][t] for r in res]))
        summ[t] = row
    best = min(TAUS, key=lambda tau: abs(summ[str(tau)]['along']['in90'] - 0.9) +
               abs(summ[str(tau)]['along']['in50'] - 0.5))
    out = {'made': time.strftime('%Y-%m-%d %H:%M'), 'runs': a.runs, 'probes': len(res), 'aim_sd_mm': a.aim_sd,
           'prior_sd_mm': a.prior_sd, 'grid': GRID, 'by_tau': summ, 'chosen_tau': best,
           'median_abs_map_along_um': float(np.median(np.abs([r['map_along_um'] for r in res]))),
           'by_set': {}}
    for ds in sorted({r['dataset'] for r in res}):
        p = np.array([r['pit'][str(best)]['along'] for r in res if r['dataset'] == ds])
        out['by_set'][ds] = {'probes': int(len(p)), 'in90': float(np.mean((p > 0.05) & (p < 0.95)))}
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(os.path.join(OUT, a.out_name), 'w'), indent=1)
    json.dump(res, open(os.path.join(OUT, a.out_name.replace('.json', '_probes.json')), 'w'))
    for tau in TAUS:
        r = summ[str(tau)]
        log('tau %5.1f  depth in50 %.2f in90 %.2f (90%% width %4.0f um)  AP in90 %.2f  ML in90 %.2f' % (
            tau, r['along']['in50'], r['along']['in90'], r['median_width90_um'], r['ap']['in90'], r['ml']['in90']))
    log('chosen tau', best, '->', os.path.join(OUT, a.out_name))
    if res and 'hist' in res[0]:
        joint_calibration(res, name=a.out_name)


def joint_calibration(res, write=True, name='calibration.json'):
    """Temperature and a systematic depth spread together. The spread stands for what no single recording can
    show: atlas registrations and label conventions differ between labs by about a hundred microns (v2 measured
    +100 to +200 um set offsets), so a calibrated depth range must include it. Each probe's posterior of its
    centre along the true track is blurred by a Gaussian of SD sigma; the pair whose 50% and 90% ranges hold
    the truth closest to 50% and 90% of the time wins (the narrower on a tie)."""
    cen = 0.5 * (HIST_EDGES[1:] + HIST_EDGES[:-1])
    rows = []
    for tau in TAUS:
        for sg in SIGMAS:
            pits, widths = [], []
            for r in res:
                h = np.asarray(r['hist'][str(tau)], float)
                if sg > 0:
                    k = np.exp(-0.5 * (np.arange(-4 * sg, 4 * sg + 1e-9, 10.0) / sg) ** 2)
                    h = np.convolve(h, k / k.sum(), mode='same')
                h = h / max(h.sum(), 1e-12)
                pits.append(float(h[cen < 0].sum()))
                c = np.cumsum(h)
                widths.append(float(cen[min(len(cen) - 1, np.searchsorted(c, 0.95))] -
                                    cen[min(len(cen) - 1, np.searchsorted(c, 0.05))]))
            p = np.array(pits)
            rows.append({'tau': tau, 'sigma_um': sg, 'in50': float(np.mean((p > 0.25) & (p < 0.75))),
                         'in90': float(np.mean((p > 0.05) & (p < 0.95))), 'width90_um': float(np.median(widths))})
    best = min(rows, key=lambda r: (round(abs(r['in50'] - 0.5) + abs(r['in90'] - 0.9), 2), r['width90_um']))
    for r in sorted(rows, key=lambda r: abs(r['in50'] - 0.5) + abs(r['in90'] - 0.9))[:8]:
        log('tau %5.1f sigma %3.0f um: depth in50 %.2f in90 %.2f, 90%% width %4.0f um' % (
            r['tau'], r['sigma_um'], r['in50'], r['in90'], r['width90_um']))
    log('chosen: tau %g, sigma %g um' % (best['tau'], best['sigma_um']))
    if write:
        p = os.path.join(OUT, name)
        c = json.load(open(p)) if os.path.exists(p) else {}
        c.update({'joint': rows, 'chosen_joint': best})
        json.dump(c, open(p, 'w'), indent=1)
    return best


# ------------------------------------------------------------------ inputs per PTEN baseline
def cohort():
    rs = json.load(open(os.path.join(P.V1, 'pten_ctl_cohort.json')))['recordings']
    return [r for r in rs if r.get('condition') == 'base']


def inputs_v2(r):
    """v2's per-contact probabilities and landmark contacts for one baseline (from its placement json)."""
    d = json.load(open(os.path.join(V2_FINAL, 'pten', r['gid'] + '.json')))
    Pm = np.asarray(d['probabilities'], float)
    lm = {k: int(v) - 1 for k, v in (d.get('landmarks') or {}).items()}
    return Pm, lm, np.zeros(len(Pm), bool), 'Sexton v2 final model (trees, public data only)'


def inputs_v3(r, run):
    """A finished v3 run's per-contact probabilities (tools/predict_pten.py) and the landmarks that the
    shard's v2 features found in the recording's own signals."""
    root = os.environ.get('SEXTON3_ROOT') or r'E:\Sexton Data\v3'
    unit = '%s_%s' % (r['mouse'], r['gid'])
    d = json.load(open(os.path.join(root, 'runs', run, 'predict_pten_baselines', unit + '.json')))
    Pm = np.asarray(d['prob'], float)
    sd = os.path.join(root, 'shards', 'pten_baselines', unit)
    z = np.load(os.path.join(sd, 'features.npz'), allow_pickle=False)
    info = json.loads(str(z['info']))
    lm = {k: int(v) for k, v in (info.get('landmarks') or {}).items() if v is not None}
    bad = np.asarray(np.load(os.path.join(sd, 'rows.npz'))['bad'], bool)
    return Pm, lm, bad, 'Sexton v3, run %s' % run


def raw_date(r):
    try:
        for ln in open(os.path.join(os.environ.get('SEXTON3_ROOT') or r'E:\Sexton Data\v3', 'units',
                                    'pten_baselines.jsonl')):
            u = json.loads(ln)
            if u.get('gid') == r['gid']:
                return os.path.basename(u.get('raw_dir', ''))[:10]
    except OSError:
        pass
    return ''


# ------------------------------------------------------------------ drawing
INK, INK2, INK3, HAIR, SURF = '#0b0b0b', '#52514e', '#898781', '#e1e0d9', '#fcfcfb'
BLUE, BLUE_D = '#2a78d6', '#104281'
BASE = {'outside': SURF, 'other': '#f1f0ec', 'ctx': '#e8e6df', 'th': '#e2e0d8', 'wm': '#d6d3c9', 'alv': '#d6d3c9',
        'ca1so': '#f4f2ec', 'ca1sr': '#f4f2ec', 'ca1slm': '#ecead2', 'ml_up': '#ecead2', 'ml_lo': '#ecead2',
        'hil': '#e4e0d3', 'sub': '#f0eee7', 'ca1sp': '#a8a497', 'gcl': '#a8a497', 'ca3': '#bdb9ad',
        'ca2': '#bdb9ad'}
GROUPS = [('Cortex', ['ctx']), ('CA1', ['ca1so', 'ca1sp', 'ca1sr', 'ca1slm']), ('Dentate gyrus', ['ml_up', 'gcl', 'hil',
                                                                                             'ml_lo']),
          ('CA3', ['ca3']), ('Thalamus', ['th']), ('White matter', ['wm', 'alv'])]
SHORT = {'ctx': 'Cortex', 'wm': 'White matter', 'alv': 'Alveus', 'ca1so': 'CA1 oriens', 'ca1sp': 'CA1 pyramidal layer',
         'ca1sr': 'CA1 radiatum', 'ca1slm': 'CA1 lacunosum-moleculare', 'ml_up': 'DG molecular (upper)',
         'gcl': 'DG granule layer', 'hil': 'DG hilus', 'ml_lo': 'DG molecular (lower)', 'ca3': 'CA3', 'ca2': 'CA2',
         'sub': 'Subiculum', 'th': 'Thalamus', 'other': 'Other / ventricle'}


class Sections:
    """Atlas sections at 10 um (laminar classes plus a brain mask), cached per plane."""

    def __init__(self):
        self.A = C.LabelAtlas()
        self.cache = {}

    def coronal(self, ap_ccf, lr0, lr1, dv0, dv1, um=10.0):
        key = ('c', round(ap_ccf / 10), lr0, lr1, dv0, dv1)
        if key not in self.cache:
            dv = np.arange(dv0, dv1, um)
            lr = np.arange(lr0, lr1, um)
            D, R = np.meshgrid(dv, lr, indexing='ij')
            Aa = np.full(D.shape, ap_ccf)
            cl = self.A.classes_at(Aa, D, R)
            brain = self.A.A.ids_at(Aa.ravel(), D.ravel(), R.ravel()).reshape(D.shape) != 0
            self.cache[key] = (cl, brain)
        return self.cache[key]

    def sagittal(self, lr_ccf, ap0, ap1, dv0, dv1, um=10.0):
        key = ('s', round(lr_ccf / 10), ap0, ap1, dv0, dv1)
        if key not in self.cache:
            dv = np.arange(dv0, dv1, um)
            ap = np.arange(ap0, ap1, um)
            D, Aa = np.meshgrid(dv, ap, indexing='ij')
            Rr = np.full(D.shape, lr_ccf)
            cl = self.A.classes_at(Aa, D, Rr)
            brain = self.A.A.ids_at(Aa.ravel(), D.ravel(), Rr.ravel()).reshape(D.shape) != 0
            self.cache[key] = (cl, brain)
        return self.cache[key]


def basemap(cl, brain):
    from matplotlib.colors import to_rgb
    img = np.ones(cl.shape + (3,))
    for c, nm in enumerate(C.CLASSES):
        img[cl == c] = to_rgb(BASE.get(nm, BASE['other']))
    img[~brain] = to_rgb(BASE['outside'])
    edge = np.zeros(cl.shape, bool)
    edge[:-1] |= cl[:-1] != cl[1:]
    edge[:, :-1] |= cl[:, :-1] != cl[:, 1:]
    edge &= brain
    img[edge] = img[edge] * 0.35 + 0.65  # thin light seams between laminae
    return img


def rasterize(pts, w, x_of, y_of, x0, y0, um, shape, rng):
    """Probability that the probe passes through each pixel: pts (N, n, 3) contact positions (CCF um),
    w (N,) line probabilities. Each line counts once per pixel; contacts are joined at 2x density."""
    D = np.zeros(shape)
    for s0 in range(0, len(pts), 20000):
        p0 = pts[s0:s0 + 20000]
        q = np.concatenate([p0, 0.5 * (p0[:, 1:] + p0[:, :-1])], axis=1)
        ww = w[s0:s0 + 20000]
        xi = np.floor((x_of(q) - x0) / um).astype(np.int64)
        yi = np.floor((y_of(q) - y0) / um).astype(np.int64)
        ok = (xi >= 0) & (xi < shape[1]) & (yi >= 0) & (yi < shape[0])
        pid = np.where(ok, yi * shape[1] + xi, -1)
        pid.sort(axis=1)
        keep = (pid >= 0) & np.concatenate([np.ones((len(pid), 1), bool), pid[:, 1:] != pid[:, :-1]], axis=1)
        np.add.at(D.ravel(), pid[keep], np.broadcast_to(ww[:, None], pid.shape)[keep])
    return D


def hpd_levels(D, fracs=(0.5, 0.9)):
    v = np.sort(D.ravel())[::-1]
    c = np.cumsum(v)
    c /= c[-1] if c[-1] > 0 else 1.0
    return [float(v[min(len(v) - 1, int(np.searchsorted(c, f)))]) for f in fracs]


def surface_point(S, top, u):
    """Where the line through the top contact, extended upward, leaves the brain."""
    p = np.array(top, float)
    for _ in range(400):
        q = p - 20.0 * u
        if S.A.A.ids_at(np.array([q[0]]), np.array([q[1]]), np.array([q[2]]))[0] == 0:
            return q
        p = q
    return p


def draw(rec, S, out_png, pdf=None):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.patheffects as pe
    import matplotlib.pyplot as plt
    from scipy import ndimage
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 8, 'axes.edgecolor': '#c3c2b7',
                         'axes.labelcolor': INK2, 'xtick.color': INK2, 'ytick.color': INK2})
    tops, tilts, st, w = rec['_tops'], rec['_tilts'], rec['_st'], rec['_w']
    i = int(np.argmax(w))
    order = np.argsort(w)[::-1]  # the lines holding 99.9% of the probability, at most 150,000
    keep = order[:min(int(np.searchsorted(np.cumsum(w[order]), 0.999)) + 1, 150000)]
    rng = np.random.default_rng(zlib.crc32(rec['gid'].encode()))
    jit = np.zeros((len(keep), 3))
    jit[:, 0] = rng.uniform(-50, 50, len(keep))  # spread each line within its 0.1 mm grid cell
    jit[:, 2] = rng.uniform(-50, 50, len(keep))
    jit[:, 1] = rng.uniform(-10, 10, len(keep))
    u = np.stack([np.tan(np.deg2rad(tilts[keep, 0])), np.ones(len(keep)), np.tan(np.deg2rad(tilts[keep, 1]))], 1)
    u /= np.linalg.norm(u, axis=1, keepdims=True)
    k = np.arange(64) * P.GRID_UM
    pts = (tops[keep] + jit)[:, None, :] + (k[None, :, None] * st[keep][:, None, None]) * u[:, None, :]
    wk = w[keep] / w[keep].sum()
    best = Q.line_points(tops[i], tilts[i, 0], tilts[i, 1], st[i])
    ub = best[-1] - best[0]
    ub /= np.linalg.norm(ub)
    surf = surface_point(S, best[0], ub)
    um = 10.0
    lr_c, ap_c = best[:, 2].mean(), best[:, 0].mean()
    dv0, dv1 = 0.0, min(PP.GRID['dv'][1], best[-1, 1] + 900.0)
    lr0, lr1 = max(PP.GRID['lr'][0], lr_c - 1300.0), min(PP.GRID['lr'][1], lr_c + 1300.0)
    ap0, ap1 = max(PP.GRID['ap'][0], ap_c - 1300.0), min(PP.GRID['ap'][1], ap_c + 1300.0)
    fig = plt.figure(figsize=(11, 8.5), facecolor=SURF)
    views = [('coronal', [0.05, 0.215, 0.31, 0.635]), ('sagittal', [0.385, 0.215, 0.245, 0.635])]
    mmx = {'coronal': lambda v: (v - PP.BREGMA['lr']) / 1000.0, 'sagittal': lambda v: -(v - PP.BREGMA['ap']) / 1000.0}
    for name, box in views:
        ax = fig.add_axes(box)
        if name == 'coronal':
            cl, brain = S.coronal(ap_c, lr0, lr1, dv0, dv1, um)
            xo, x0, x1 = (lambda q: q[..., 2]), lr0, lr1
            bx = best[:, 2]
            sx = surf[2]
        else:
            cl, brain = S.sagittal(lr_c, ap0, ap1, dv0, dv1, um)
            xo, x0, x1 = (lambda q: q[..., 0]), ap0, ap1
            bx = best[:, 0]
            sx = surf[0]
        img = basemap(cl, brain)
        ext = (mmx[name](x0), mmx[name](x1), (dv1 - PP.BREGMA['dv']) / 1000.0, (dv0 - PP.BREGMA['dv']) / 1000.0)
        ax.imshow(img, extent=ext, origin='upper', interpolation='nearest', aspect='equal')
        D = rasterize(pts, wk, xo, lambda q: q[..., 1], x0, dv0, um, cl.shape, rng)
        D = ndimage.gaussian_filter(D, 2.2)
        lv50, lv90 = hpd_levels(D)
        Dn = D / D.max() if D.max() > 0 else D
        rgba = np.zeros(D.shape + (4,))
        rgba[..., :3] = np.array([42, 120, 214]) / 255.0
        rgba[..., 3] = 0.82 * np.clip(Dn, 0, 1) ** 0.6
        ax.imshow(rgba, extent=ext, origin='upper', interpolation='bilinear', aspect='equal')
        X = np.linspace(ext[0], ext[1], D.shape[1])
        Y = np.linspace(ext[3], ext[2], D.shape[0])
        ax.contour(X, Y, D, levels=[lv90], colors=[BLUE], linewidths=0.9, linestyles=[(0, (3, 2))])
        ax.contour(X, Y, D, levels=[lv50], colors=[BLUE_D], linewidths=0.9)
        # the most likely probe: shank from the brain surface (thin), recording contacts (thick, haloed)
        yb = (best[:, 1] - PP.BREGMA['dv']) / 1000.0
        ax.plot([mmx[name](sx), mmx[name](bx[0])], [(surf[1] - PP.BREGMA['dv']) / 1000.0, yb[0]], color=INK2, lw=0.9,
                zorder=5)
        ax.plot(mmx[name](bx), yb, color=BLUE_D, lw=2.4, solid_capstyle='round', zorder=6,
                path_effects=[pe.Stroke(linewidth=4.6, foreground='white'), pe.Normal()])
        for mk in rec.get('marks') or []:  # what the recording's own DSs and cells say, on the same line (12-18)
            c = int(mk['contact']) - 1
            if 0 <= c < len(bx):
                ax.plot([mmx[name](bx[c])], [yb[c]], marker=mk['marker'], ms=mk.get('ms', 7.5), color=mk['color'],
                        mec='white', mew=1.2, zorder=9, linestyle='none',
                        transform=ax.transData + matplotlib.transforms.ScaledTranslation(
                            (-0.13 if name == 'coronal' else 0.13), 0, fig.dpi_scale_trans))
        for c in (0, 63):
            dx = 6 if name == 'coronal' else -6
            ax.annotate('contact %d' % (c + 1), (mmx[name](bx[c]), yb[c]), xytext=(dx, -3 if c == 0 else 3),
                        textcoords='offset points', fontsize=6.5, color=INK2, zorder=7,
                        ha='left' if dx > 0 else 'right',
                        path_effects=[pe.withStroke(linewidth=2.2, foreground='white')])
        # region names on the map
        for label, members in GROUPS:
            m = np.isin(cl, [C.CI[c] for c in members]) & brain
            if m.sum() < 400:
                continue
            lab, nlab = ndimage.label(m)
            sizes = ndimage.sum(m, lab, range(1, nlab + 1))
            j = int(np.argmax(sizes)) + 1
            yy, xx = np.nonzero(lab == j)
            cx = np.interp(np.median(xx), [0, D.shape[1] - 1], [ext[0], ext[1]])
            cy = np.interp(np.median(yy), [0, D.shape[0] - 1], [ext[3], ext[2]])
            ax.text(cx, cy, label, fontsize=7, color=INK2, ha='center', va='center', zorder=4, style='italic',
                    path_effects=[pe.withStroke(linewidth=2.4, foreground=SURF)])
        ax.set_xlim(ext[0], ext[1])
        ax.set_ylim(ext[2], ext[3])
        if name == 'coronal':
            ax.set_xlabel('Distance from the midline (mm)')
            ax.set_ylabel('Depth below bregma (mm)')
            ax.set_title('Front view (coronal, AP %.2f mm)' % rec['map']['ap_mm'], fontsize=9,
                         color=INK, loc='left', fontweight='bold')
        else:
            ax.set_xlabel('AP from bregma (mm; front to the left)')
            ax.set_title('Side view (sagittal, ML %.2f mm)' % rec['map']['ml_mm'], fontsize=9, color=INK,
                         loc='left', fontweight='bold')
        for sp in ax.spines.values():
            sp.set_visible(False)
        ax.tick_params(length=2, labelsize=7)
        if name == 'coronal':  # the haze key: opacity falls with the odds
            kx = ax.inset_axes([0.03, 0.035, 0.30, 0.035])
            g = np.linspace(1, 0, 200)[None, :]
            key = np.zeros((1, 200, 4))
            key[..., :3] = np.array([42, 120, 214]) / 255.0
            key[..., 3] = 0.82 * g ** 0.6
            kx.imshow(key, aspect='auto', extent=(0, 1, 0, 1))
            kx.set_xticks([0, 1])
            kx.set_xticklabels(['most likely', 'unlikely'], fontsize=6.3, color=INK2)
            kx.set_yticks([])
            kx.tick_params(length=0, pad=1.5)
            for sp in kx.spines.values():
                sp.set_edgecolor(HAIR)
    Qc = np.asarray(rec['contact_layers_prob'])
    # the two cell layers, contact by contact: the chance each contact sits in them
    for k, (nm, ttl) in enumerate((('ca1sp', 'CA1 pyr.'), ('gcl', 'Granule'))):
        ax = fig.add_axes([0.672 + 0.042 * k, 0.215, 0.032, 0.635])
        pc = Qc[:, C.CI[nm]]
        for c in range(64):
            ax.barh(c + 1, pc[c], height=0.86, color=BLUE_D, alpha=float(0.12 + 0.88 * pc[c]), linewidth=0)
        ax.set_ylim(64.6, 0.4)
        ax.set_xlim(0, 1)
        ax.set_xticks([0, 1])
        ax.set_xticklabels(['', '1'] if k else ['0', '1'], fontsize=6)
        ax.set_yticks([1, 8, 16, 24, 32, 40, 48, 56, 64])
        ax.set_yticklabels([] if k else ['1', '8', '16', '24', '32', '40', '48', '56', '64'])
        ax.set_title(ttl, fontsize=6.8, color=INK, loc='left', fontweight='bold')
        for sp in ('top', 'right'):
            ax.spines[sp].set_visible(False)
        ax.tick_params(length=2, labelsize=7)
        if k == 0:
            ax.set_ylabel('Contact (1 = top)')
    fig.text(0.672, 0.177, 'Chance each contact sits' + chr(10) + 'in the cell layer (0 to 1)', fontsize=6.3, color=INK2, va='top')
    # along the probe: where each contact most likely sits, faded by how sure
    ax = fig.add_axes([0.775, 0.215, 0.08, 0.635])
    top = Qc.argmax(1)
    pk = Qc.max(1)
    for c in range(64):
        ax.barh(c + 1, pk[c], height=0.86, color=BLUE, alpha=float(0.15 + 0.85 * pk[c]), linewidth=0)
    runs = np.split(np.arange(64), np.flatnonzero(np.diff(top) != 0) + 1)
    y_free = -10.0  # labels take two lines (about 2.6 contacts): a label that would overlap the one above it
    for rr in runs:  # moves down inside its own run, or is left out
        if len(rr) < 2 and pk[rr].mean() < 0.5:
            continue
        y = max(rr[0] + 1 - 0.3, y_free)
        ax.axhline(rr[0] + 0.5, color=HAIR, lw=0.6)
        if y > rr[-1] + 1:
            continue
        ax.text(1.04, y, '%s' % SHORT[C.CLASSES[top[rr[0]]]] + chr(10) + '%.0f%%, contacts %d-%d' % (
            100 * pk[rr].mean(), rr[0] + 1, rr[-1] + 1),
            fontsize=6.2, color=INK if pk[rr].mean() >= 0.5 else INK3, va='top', ha='left', linespacing=1.15,
            transform=ax.get_yaxis_transform(), clip_on=False)
        y_free = y + 2.7
    for mk in rec.get('marks') or []:
        ax.plot([-0.09], [int(mk['contact'])], marker=mk['marker'], ms=mk.get('ms', 9) - 2, color=mk['color'], mec='white',
                mew=1.0, clip_on=False, zorder=9, linestyle='none')
    ax.set_ylim(64.6, 0.4)
    ax.set_xlim(0, 1)
    ax.set_yticks([1, 8, 16, 24, 32, 40, 48, 56, 64])
    ax.set_xticks([0, 0.5, 1])
    ax.set_xticklabels(['0', '50%', '100%'])
    ax.set_yticklabels([])
    ax.set_xlabel('Chance of its most likely layer', fontsize=7)
    ax.set_title('Most likely layer', fontsize=7.5, color=INK, loc='left', fontweight='bold')
    for sp in ('top', 'right'):
        ax.spines[sp].set_visible(False)
    ax.tick_params(length=2, labelsize=7)
    # words
    m = rec['map']
    r90 = rec['range90']
    fig.text(0.05, 0.955, rec.get('title') or '%s baseline%s: where the probe most likely sat' % (
        rec['mouse'], (' (%s)' % rec['date']) if rec.get('date') else ''), fontsize=13, fontweight='bold', color=INK)
    fig.text(0.05, 0.925, 'Dark blue line: the most likely position of the 64 contacts. Blue haze: other positions '
             'that also fit the signals, more transparent as they get less likely.', fontsize=8, color=INK2)
    fig.text(0.05, 0.905, 'Solid outline: the probe lies inside it with 50% probability; dashed outline: 90%. '
             'No histology: this is an estimate from the recording itself, not a measurement.',
             fontsize=8, color=INK2)
    for k, t in enumerate(rec.get('extra_lines') or []):
        fig.text(0.05, 0.885 - 0.019 * k, t, fontsize=8.2, color=INK2)
    lines = ['Most likely: contact 1 at AP %.2f mm, ML %.2f mm, %.2f mm below bregma (tilts %+.0f / %+.0f deg).' % (
        m['ap_mm'], m['ml_mm'], m['top_depth_mm'], m['tilt_ap_deg'], m['tilt_ml_deg']),
        '90%% range: depth of contact 1 %.2f to %.2f mm; AP %.2f to %.2f mm; ML %.2f to %.2f mm.' % (
            r90['top_depth_mm'][0], r90['top_depth_mm'][1], r90['ap_mm'][0], r90['ap_mm'][1], r90['ml_mm'][0],
            r90['ml_mm'][1]),
        'Depth comes from the signals; AP and ML lean mostly on the craniotomy (AP -2.2, ML 1.4 mm), so the haze is '
        'wide sideways and narrow up and down.']
    cells = rec.get('cell_layers') or {}
    words = []
    for nm, lab in (('ca1sp', 'CA1 pyramidal layer'), ('gcl', 'DG granule layer')):
        c = cells.get(nm)
        if c:
            words.append('%s: crossed with %.0f%% probability, most likely at contacts %d-%d (peak %.0f%% at contact %d)'
                         % (lab, 100 * c['p_cross'], c['contacts'][0], c['contacts'][1], 100 * c['peak_p'],
                            c['peak_contact']))
    if words:
        lines[1:1] = [x + '.' for x in words]
    for k, t in enumerate(lines):
        fig.text(0.05, 0.135 - 0.019 * k, t, fontsize=7.8, color=INK if k <= len(words) else INK2)
    spread = (' plus a %g um depth spread for lab-to-lab differences' % rec['sigma_um']) if rec.get('sigma_um') else ''
    fig.text(0.05, 0.038, 'Layer readings: %s. Haze width: temperature %g%s, set on %s public probes with histology'
             % (rec['source'], rec['tau'], spread, rec.get('cal_probes', '?')), fontsize=6.5, color=INK3)
    fig.text(0.05, 0.024, '(the true probe center fell inside the 90%% outline in %.0f%% of them).' % (
        100 * (rec.get('cal_in90') if rec.get('cal_in90') is not None else float('nan'))), fontsize=6.5, color=INK3)
    fig.text(0.97, 0.012, (rec.get('footer') or 'Sexton BroadBand v3 / PTEN controls') + ' / %s' % time.strftime('%Y-%m-%d'), ha='right',
             fontsize=6.5, color=INK3)
    fig.savefig(out_png, dpi=160, facecolor=SURF)
    if pdf is not None:
        pdf.savefig(fig, facecolor=SURF)
    plt.close(fig)


def mapping(a):
    from matplotlib.backends.backend_pdf import PdfPages
    cfg = json.load(open(os.path.join(V2_FINAL, 'config.json')))
    cal = cfg['calibration']
    calp = os.path.join(OUT, a.cal or ('calibration_v3.json' if a.src == 'v3' else 'calibration.json'))
    calj = json.load(open(calp)) if os.path.exists(calp) else {}
    cj = calj.get('chosen_joint') or {}
    tau = a.tau or float(cj.get('tau') or calj.get('chosen_tau', PP.TAU))
    sigma = a.sigma if a.sigma >= 0 else float(cj.get('sigma_um') or 0.0)
    cal_in90 = cj.get('in90') if (cj and not a.tau and a.sigma < 0) else         calj.get('by_tau', {}).get(str(tau), {}).get('along', {}).get('in90', float('nan'))
    L = PP.atlas_grid()
    S = Sections()
    out = a.out or os.path.join(OUT, 'pten_%s' % (a.src if a.src == 'v2' else a.run))
    os.makedirs(out, exist_ok=True)
    recs = cohort()
    if a.mice:
        want = set(a.mice.split(','))
        recs = [r for r in recs if r['mouse'] in want]
    recs.sort(key=lambda r: int(r['mouse'][1:]))
    pdf_path = os.path.join(out, 'PTEN_controls_probe_maps.pdf')
    with PdfPages(pdf_path) as pdf:
        for r in recs:
            t0 = time.time()
            Pm, lm, bad, source = inputs_v2(r) if a.src == 'v2' else inputs_v3(r, a.run)
            em = np.log(np.maximum(Pm, 1e-9))
            em[bad] = 0.0  # a bad contact says nothing
            n = em.shape[0]
            if n < 64:
                em = np.pad(em, ((0, 64 - n), (0, 0)))
            tops, tilts, st, cls, score = candidates(L, em, lm, cal)
            w = smooth_depth(weights(score, tau), candidates.shape, sigma)
            i = int(np.argmax(w))
            apc, mlc = ap_ml(tops)
            depth = (tops[:, 1] - PP.BREGMA['dv']) / 1000.0
            Qc = np.zeros((64, len(C.CLASSES)))
            for c in range(64):
                Qc[c] = np.bincount(cls[:, c], weights=w, minlength=len(C.CLASSES))
            cells = {}
            for nm in ('ca1sp', 'gcl'):  # the cell layers: does the probe cross them, and at which contacts
                pc = Qc[:, C.CI[nm]]
                j = int(np.argmax(pc))
                lo_c, hi_c = j, j
                while lo_c > 0 and pc[lo_c - 1] >= 0.5 * pc[j]:
                    lo_c -= 1
                while hi_c < 63 and pc[hi_c + 1] >= 0.5 * pc[j]:
                    hi_c += 1
                cells[nm] = {'p_cross': float(np.sum(w[(cls == C.CI[nm]).any(axis=1)])), 'peak_contact': j + 1,
                             'peak_p': float(pc[j]), 'contacts': [lo_c + 1, hi_c + 1]}
            rec = {'mouse': r['mouse'], 'gid': r['gid'], 'date': raw_date(r), 'source': source, 'tau': tau,
                   'sigma_um': sigma,
                   'cal_probes': calj.get('probes'), 'cal_in90': cal_in90,
                   'map': {'ap_mm': float(apc[i]), 'ml_mm': float(mlc[i]), 'top_depth_mm': float(depth[i]),
                           'tilt_ap_deg': float(tilts[i, 0]), 'tilt_ml_deg': float(tilts[i, 1]),
                           'stretch': float(st[i]), 'top_ccf_um': tops[i].tolist()},
                   'range90': {'ap_mm': wquant(apc, w, (0.05, 0.95)), 'ml_mm': wquant(mlc, w, (0.05, 0.95)),
                               'top_depth_mm': wquant(depth, w, (0.05, 0.95))},
                   'range50': {'ap_mm': wquant(apc, w, (0.25, 0.75)), 'ml_mm': wquant(mlc, w, (0.25, 0.75)),
                               'top_depth_mm': wquant(depth, w, (0.25, 0.75))},
                   'contact_layers_prob': np.round(Qc, 4).tolist(),
                   'contact_layer': [C.CLASSES[k] for k in Qc.argmax(1)], 'cell_layers': cells,
                   'landmarks_used': lm, 'n_lines': int(len(w)), 'eff_lines': float(1.0 / np.sum(w ** 2)),
                   'grid': GRID}
            json.dump(rec, open(os.path.join(out, '%s_%s.json' % (r['mouse'], r['gid'])), 'w'), indent=1)
            rec.update({'_tops': tops, '_tilts': tilts, '_st': st, '_w': w})
            draw(rec, S, os.path.join(out, '%s_%s.png' % (r['mouse'], r['gid'])), pdf)
            log(r['mouse'], 'AP %.2f ML %.2f top %.2f mm; 90%% depth %.2f-%.2f; %.0f s' % (
                rec['map']['ap_mm'], rec['map']['ml_mm'], rec['map']['top_depth_mm'],
                rec['range90']['top_depth_mm'][0], rec['range90']['top_depth_mm'][1], time.time() - t0))
    log('wrote', pdf_path)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('calibrate')
    c.add_argument('--runs', default='round5_ptenw')
    c.add_argument('--limit', type=int, default=240)
    c.add_argument('--jobs', type=int, default=4)
    c.add_argument('--aim-sd', type=float, default=0.3)
    c.add_argument('--prior-sd', type=float, default=0.5)
    c.add_argument('--oof', default='', help='held-out v3 readings (tools/v3_oof.py) instead of v2 rounds')
    c.add_argument('--out-name', default='calibration.json')
    m = sub.add_parser('map')
    m.add_argument('--from', dest='src', default='v2', choices=['v2', 'v3'])
    m.add_argument('--run', default='')
    m.add_argument('--tau', type=float, default=0.0)
    m.add_argument('--sigma', type=float, default=-1.0, help='systematic depth spread, um (default: calibrated)')
    m.add_argument('--mice', default='')
    m.add_argument('--cal', default='', help='calibration file in the maps folder (default: by --from)')
    m.add_argument('--out', default='')
    a = ap.parse_args()
    if a.cmd == 'calibrate':
        calibrate(a)
    else:
        mapping(a)


if __name__ == '__main__':
    main()
