# -*- coding: utf-8 -*-
"""What a candidate-track run did with the atlas labels (TRACK_ANCHORED.md 5c and 7).

    python -I tools/track_report.py --run trk_C_f0 [--ckpt best.pt] [--split both|train|dev] [--windows 8]
                                    [--limit N] [--workers 12] [--out <file>]

For every atlas-labelled probe of the run that has candidate tracks (tools/candidate_tracks.py): the model
reads the whole probe, and every candidate sequence is scored the way training scores it (model.cand_layer_loss:
mean cross-entropy of the candidate's labels under the reading, times the probe's labelled weight, plus the
candidate's prior, reweighted by the run's own --dv-guess anchors when it used them). Per source and split:
 - how often the most probable candidate is the published track, and the posterior share the published
   track keeps;
 - the atlas offset the most probable candidate stands for: the most plausible perturbation giving that
   sequence (AP, DV, ML shift, two tilts, stretch), recomputed with candidate_tracks.py's grid;
 - whether that sequence differs from the published one beyond a depth shift (after the best whole-row slide
   of the published sequence, more than 5% of rows still disagree);
 - development probes (step 7): within one contact, cell layers and band centres against the published labels
   and against the most probable candidate (the lenient score: the truth is any track within the stated
   error). Training probes show what training settled on; only development probes are scores.
"""
import argparse
import json
import os
import sys
from collections import defaultdict
from multiprocessing import Pool

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
from sexton import anchors as ANCH, cfg, data as D, decode as DEC, runload  # noqa: E402
from sexton.train import predict_unit, tol_hits  # noqa: E402


def slide_mismatch(a, b, max_rows=8):
    """Smallest share of disagreeing rows between sequence a and b slid by whole rows, and the slide (rows) that
    gives it. Rows count where both are valid and not next to a border of either (a border off by a row is
    rounding, not a different sequence)."""
    best = (1.0, 0)
    n = len(a)

    def near_border(x):
        ch = np.zeros(n, bool)
        d = (x[1:] != x[:-1])
        ch[1:] |= d
        ch[:-1] |= d
        return ch

    na = near_border(a)
    for s in range(-max_rows, max_rows + 1):
        bb = np.full(n, -1)
        if s >= 0:
            bb[s:] = b[:n - s]
        else:
            bb[:s] = b[-s:]
        ok = (a >= 0) & (bb >= 0) & ~na & ~near_border(bb)
        if ok.sum() < max(4, n // 4):
            continue
        m = float(np.mean(a[ok] != bb[ok]))
        if m < best[0] - 1e-9 or (abs(m - best[0]) < 1e-9 and abs(s) < abs(best[1])):
            best = (m, s)
    return best


def scores(pred, t, depth, pitch, C):
    ok = t >= 0
    if not ok.any():
        return {}
    cell = np.isin(t, [C.CI['ca1sp'], C.CI['gcl']])
    return {'tol1': float(np.mean(tol_hits(pred, t, 1)[ok])),
            'cell_tol1': float(np.mean(tol_hits(pred, t, 1)[cell])) if cell.any() else None,
            'sp_center': DEC.band_center_hit(pred, t, depth, C.CI['ca1sp'], pitch),
            'gcl_center': DEC.band_center_hit(pred, t, depth, C.CI['gcl'], pitch)}


def _params(job):
    """The perturbation behind candidate k of one probe (recomputed; checked against the saved sequences).
    Everything the worker needs travels in the job (Python 3.14 starts pool workers with forkserver)."""
    from candidate_tracks import WIDE, tracks_for
    d, src, k, err_um, tpath = job
    ccf = np.asarray(np.load(os.path.join(d, 'rows.npz'))['ccf'], float)
    saved = np.asarray(np.load(tpath)['seqs'], np.int8)
    res = tracks_for(ccf, err_um, WIDE.get(src, 150.0), with_params=True)
    same = res['seqs'].shape == saved.shape and np.array_equal(res['seqs'], saved)
    return (res['params'][k].tolist() if k < len(res['params']) else None), bool(same)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--ckpt', default='best.pt')
    ap.add_argument('--split', default='both', choices=('both', 'train', 'dev'))
    ap.add_argument('--windows', type=int, default=8)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--workers', type=int, default=12)
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    if cfg.V1 not in sys.path:
        sys.path.insert(0, cfg.V1)
    import common as C
    R_ = runload.load(a.run, a.ckpt)
    model, norm, n_feat, args, rdir, dev = R_['model'], R_['norm'], R_['n_feat'], R_['args'], R_['rdir'], R_['dev']
    if args.get('dv_guess'):  # the run's own candidate priors
        D.ANCHOR_DV_GUESS = ANCH.parse(args['dv_guess'])
    uj = json.load(open(os.path.join(rdir, 'units.json')))
    keep = set(uj['all'])
    fold = int(uj.get('fold', args.get('fold', 0)))
    loso = args.get('loso') or ''
    idx = [r for r in D.build_index() if not r['test'] and '%s/%s' % (r['source'], r['unit']) in keep and
           not r.get('pretrain_only') and r['tier'] in ('B', 'C')]
    rows = []
    for r in idx:
        split = 'dev' if ((r['source'] == loso) if loso else (r['fold'] == fold)) else 'train'
        if a.split != 'both' and split != a.split:
            continue
        u = D.Unit(r)
        tr = u.tracks
        if tr is None:
            continue
        seqs, lp = tr
        P = predict_unit(model, u, norm, n_feat, dev, n_windows=a.windows, no_raw=args.get('no_raw', False))
        logp = np.log(np.maximum(P, 1e-9))
        valid = seqs >= 0
        ce = -logp[np.arange(len(logp))[None, :], np.clip(seqs, 0, None).astype(int)]  # (K, R)
        w = u.soft_w.astype(float)
        wk = w[None, :] * valid
        Lm = (ce * wk).sum(1) / np.maximum(wk.sum(1), 1e-6)
        n0 = max(float(w.sum()), 1e-6)
        sc = np.where(wk.sum(1) > 0, lp - n0 * Lm, -1e9)
        post = sc - np.logaddexp.reduce(sc)
        kb = int(np.argmax(post))
        z = np.load(u._tracks_path)
        k0 = int(z['zero'])
        depth = np.asarray(u.depth, float)
        pitch = float(np.median(np.diff(depth))) if len(depth) > 1 else 20.0
        pub = u.layer
        mm, sl = slide_mismatch(seqs[kb].astype(int), np.asarray(pub, int))
        rec = {'source': r['source'], 'unit': r['unit'], 'split': split, 'dir': r['dir'],
               'error_um': float(r['error_um']), 'rows': len(depth),
               'pitch_um': pitch, 'best': kb, 'published': k0, 'best_is_published': kb == k0,
               'post_best': float(np.exp(post[kb])), 'post_published': float(np.exp(post[k0])) if k0 >= 0 else None,
               'n_eff': float(1.0 / np.sum(np.exp(2 * post))),
               'slide_rows': int(sl), 'slide_um': float(sl * pitch), 'mismatch_after_slide': mm,
               'beyond_depth_shift': bool(mm > 0.05)}
        if split == 'dev':
            pred = P.argmax(1)
            rec['vs_published'] = scores(pred, np.asarray(pub, int), depth, pitch, C)
            rec['vs_best_candidate'] = scores(pred, seqs[kb].astype(int), depth, pitch, C)
        rows.append(rec)
        if len(rows) % 50 == 0:
            print(len(rows), 'probes', flush=True)
        if a.limit and len(rows) >= a.limit:
            break
    # the perturbation behind each probe's most probable candidate (CPU, in parallel)
    jobs = [(rec['dir'], rec['source'], rec['best'], rec['error_um'],
             os.path.join(cfg.ROOT, 'tracks', rec['source'], rec['unit'] + '.npz')) for rec in rows]
    with Pool(max(1, a.workers)) as pool:
        got = pool.map(_params, jobs, chunksize=4)
    same_all = 0
    for rec, (prm, same) in zip(rows, got):
        rec['offset'] = None if prm is None else dict(zip(('ap_um', 'dv_um', 'ml_um', 'tilt_apdv_deg',
                                                           'tilt_mldv_deg', 'stretch'), [float(x) for x in prm]))
        rec['regenerated_same'] = same
        same_all += same
    # per source and split
    summ = defaultdict(dict)
    groups = defaultdict(list)
    for rec in rows:
        groups[(rec['split'], rec['source'])].append(rec)
        groups[(rec['split'], 'ALL')].append(rec)
    for (split, src), rr in sorted(groups.items()):
        off = [x['offset'] for x in rr if x['offset']]
        e = {'probes': len(rr), 'best_is_published': float(np.mean([x['best_is_published'] for x in rr])),
             'post_published_median': float(np.median([x['post_published'] or 0.0 for x in rr])),
             'n_eff_median': float(np.median([x['n_eff'] for x in rr])),
             'beyond_depth_shift': float(np.mean([x['beyond_depth_shift'] for x in rr])),
             'slide_um_median_abs': float(np.median(np.abs([x['slide_um'] for x in rr])))}
        if off:
            e['dv_um_median_abs'] = float(np.median(np.abs([o['dv_um'] for o in off])))
            e['dv_um_mean'] = float(np.mean([o['dv_um'] for o in off]))
            e['apml_um_median'] = float(np.median(np.hypot([o['ap_um'] for o in off], [o['ml_um'] for o in off])))
            e['tilted'] = float(np.mean([(o['tilt_apdv_deg'] != 0) or (o['tilt_mldv_deg'] != 0) for o in off]))
            e['stretched'] = float(np.mean([o['stretch'] != 1.0 for o in off]))
        if split == 'dev':
            for which in ('vs_published', 'vs_best_candidate'):
                for k in ('tol1', 'cell_tol1', 'sp_center', 'gcl_center'):
                    v = [x[which][k] for x in rr if x.get(which) and x[which].get(k) is not None]
                    e['%s_%s' % (which, k)] = float(np.mean(v)) if v else None
        summ[split][src] = e
    report = {'run': a.run, 'ckpt': a.ckpt, 'step': R_['step'], 'dv_guess': args.get('dv_guess') or '',
              'probes': len(rows), 'regenerated_same': same_all, 'summary': summ,
              'probes_detail': [{k: v for k, v in x.items() if k != 'dir'} for x in rows]}
    out = a.out or os.path.join(rdir, 'track_report.json')
    json.dump(report, open(out + '.tmp', 'w'), indent=1)
    os.replace(out + '.tmp', out)
    for split in summ:
        print('==', split)
        for src, e in summ[split].items():
            print('  %-18s n %4d  published best %3.0f%%  beyond a depth shift %3.0f%%  |DV| %s  AP/ML %s%s' % (
                src, e['probes'], 100 * e['best_is_published'], 100 * e['beyond_depth_shift'],
                '%.0f um' % e['dv_um_median_abs'] if 'dv_um_median_abs' in e else '-',
                '%.0f um' % e['apml_um_median'] if 'apml_um_median' in e else '-',
                ('  tol1 %.3f -> %.3f' % (e['vs_published_tol1'], e['vs_best_candidate_tol1'])
                 if split == 'dev' and e.get('vs_published_tol1') is not None else '')))
    print('regenerated candidate lists identical for %d of %d probes; wrote %s' % (same_all, len(rows), out))


if __name__ == '__main__':
    main()
