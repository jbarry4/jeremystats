# -*- coding: utf-8 -*-
"""Train the layer model on public wild-type data and test it on labs it never saw.

    python -I train_eval.py [--rounds 2]

Data: the Absolute-precision shanks, all from awake mice -- IBL insertions
whose histology-to-physiology alignment is resolved (12 labs) and the
Steinmetz 2019 probes (a 13th, fully external lab). IBL Accurate shanks
(alignment not resolved) are scored too, never trained on.

Model, per 64-row window (an H3's length):
  1. extremely randomized trees read each row's physiology and its
     neighbours' (common.with_context) and give a probability for every
     layer class;
  2. placement: the window is slid along its track and the depth at which
     the atlas layers best explain those probabilities is taken; the layers
     at that depth are the answer (anatomy fixes order and thickness). A
     hidden-Markov pass (layer orders seen in real tracks) is kept as a
     second reading that needs no track at all.

Test: leave one lab out. Every held-out shank is scored against its own,
unrefined histology.

Overlap ("refine the labels", 2026-12-11): after a round, each training
shank's histology may slide along its own track and stretch +/-5 % to where
the other labs' model puts it, under a Gaussian prior of its stated error;
the next round trains on those refined labels. Held-out labs are still
scored against raw histology.

Precision beyond the histology: a perfect model scored against histology
that is off by SD s agrees with it ceiling(s) of the time (simulated on the
real tracks). The total error that matches the observed agreement, less the
histology's own (75 um), leaves the model's own error.

Writes <Sexton Data>/model/: results.json, per_shank_round*.csv,
refine.csv, oof_round*.npz, model_final.pkl, labels_refined.npz.
"""
import argparse
import glob
import json
import os
import pickle
import sys
import time

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import common as C  # noqa: E402

K = len(C.CLASSES)
HIPPO_I = np.array([C.CI[c] for c in C.HIPPO])
SHIFTS = np.arange(-600, 601, 20.0)
NAN = -9.0


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


# ------------------------------------------------------------------ data
def load_all():
    sh = []
    for p in sorted(glob.glob(os.path.join(C.FEAT, '*.npz'))):
        z = np.load(p, allow_pickle=False)
        m = json.loads(str(z['meta']))
        sh.append({'key': os.path.basename(p)[:-4], 'meta': m, 'feats': z['feats'], 'starts': z['starts'],
                   'labels': z['labels'].astype(int), 'coords': z['coords'], 'bad': z['bad']})
    return sh


def shank_axis(coords):
    c = coords[np.isfinite(coords).all(axis=1)]
    mu = c.mean(axis=0)
    _, _, vt = np.linalg.svd(c - mu, full_matrices=False)
    u = vt[0]
    if u[1] < 0:  # point ventral (DV grows ventrally)
        u = -u
    return mu, u


def add_shift_stack(shanks, atlas):
    """Atlas layers of every row with the shank slid by each of SHIFTS."""
    for s in shanks:
        co = s['coords']
        _, u = shank_axis(co)
        s['u'] = u
        s['stack'] = np.stack([atlas.classes_at(*(co + d * u).T) for d in SHIFTS]).astype(np.int8)


def window_X(F):
    X = C.with_context(F)
    return np.where(np.isnan(X), NAN, X)


def xy(shanks, lab_key, every=2, mask_mua=0.3, rng=None):
    Xs, ys = [], []
    mi = C.FEATURES.index('mua')
    for s in shanks:
        L = s[lab_key]
        for wi in range(0, len(s['starts']), every):
            F = s['feats'][wi].copy()
            if rng is not None and rng.random() < mask_mua:
                F[:, mi] = np.nan
            Xs.append(window_X(F))
            ys.append(L[s['starts'][wi]:s['starts'][wi] + C.WIN])
    return np.concatenate(Xs), np.concatenate(ys)


def fit(X, y, seed=0):
    cnt = np.bincount(y, minlength=K).astype(float)
    w = 1.0 / np.sqrt(np.maximum(cnt[y], 1))
    m = ExtraTreesClassifier(n_estimators=300, min_samples_leaf=3, max_features='sqrt', n_jobs=12,
                             random_state=seed)
    m.fit(X, y, sample_weight=w * len(y) / w.sum())
    prior = (cnt + 1.0) / (cnt + 1.0).sum()
    return m, prior


def proba(model, X):
    P = np.full((len(X), K), 1e-6)
    P[:, model.classes_] = model.predict_proba(X)
    return P / P.sum(axis=1, keepdims=True)


def transitions(shanks, lab_key, eps=1e-4):
    T = np.full((K, K), eps)
    for s in shanks:
        L = s[lab_key]
        np.add.at(T, (L[:-1], L[1:]), 1)
    T /= T.sum(axis=1, keepdims=True)
    return np.log(T)


def emissions(P, prior):
    return np.log(np.maximum(P, 1e-9)) - np.log(np.maximum(prior, 1e-9))


def depth_fit(s, wi, em):
    """Best shift index along the track for window wi, and the layers there."""
    L = s['stack'][:, s['starts'][wi]:s['starts'][wi] + C.WIN].astype(int)
    sc = em[np.arange(C.WIN)[None, :], L].sum(axis=1)
    b = int(np.argmax(sc))
    return b, L[b], sc


# ------------------------------------------------------------------ scoring
def tol_hits(pred, true, tol):
    n = len(true)
    ok = np.zeros(n, bool)
    for d in range(-tol, tol + 1):
        ok |= pred == true[np.clip(np.arange(n) + d, 0, n - 1)]
    return ok


def evaluate(group, oofP, prior, logT, offset_um=0.0):
    """Scores on hippocampal rows of every window in `group`."""
    acc = {'argmax': [], 'viterbi': [], 'fit': [], 'fit_tol1': [], 'fit_tol2': []}
    errs, per = [], []
    conf = np.zeros((K, K), int)
    oi = int(np.argmin(np.abs(SHIFTS - offset_um)))
    for s in group:
        if s['key'] not in oofP:
            continue
        hs = []
        for wi, r0 in enumerate(s['starts']):
            P = oofP[s['key']][wi]
            em = emissions(P, prior)
            truth = s['stack'][oi, r0:r0 + C.WIN].astype(int) if offset_um else s['labels'][r0:r0 + C.WIN]
            hip = np.isin(truth, HIPPO_I)
            if not hip.any():
                continue
            b, lab, _ = depth_fit(s, wi, em)
            vit = C.viterbi(em, logT, np.log(prior))
            acc['argmax'].append((P.argmax(1) == truth)[hip])
            acc['viterbi'].append((vit == truth)[hip])
            acc['fit'].append((lab == truth)[hip])
            acc['fit_tol1'].append(tol_hits(lab, truth, 1)[hip])
            acc['fit_tol2'].append(tol_hits(lab, truth, 2)[hip])
            np.add.at(conf, (truth[hip], lab[hip]), 1)
            errs.append(SHIFTS[b] - SHIFTS[oi])
            hs.append((lab == truth)[hip])
        if hs:
            per.append({'key': s['key'], 'lab': s['meta']['lab'], 'dataset': s['meta']['dataset'],
                        'precision': s['meta']['precision'], 'subject': s['meta']['subject'],
                        'fit_exact': float(np.concatenate(hs).mean()), 'n_rows': int(sum(len(h) for h in hs)),
                        'median_shift_um': float(np.median(errs[-len(hs):]))})
    out = {k: (float(np.concatenate(v).mean()) if v else None) for k, v in acc.items()}
    e = np.abs(np.array(errs)) if errs else np.array([np.nan])
    out.update({'n_windows': len(errs), 'n_rows': int(sum(len(v) for v in acc['fit'])),
                'depth_median_abs_um': float(np.median(e)), 'depth_within_40um': float(np.mean(e <= 40)),
                'depth_within_100um': float(np.mean(e <= 100)),
                'depth_median_signed_um': float(np.median(errs)) if errs else None})
    rows = conf.sum(axis=1)
    out['recall'] = {C.CLASSES[i]: (float(conf[i, i] / rows[i]) if rows[i] else None) for i in range(K)}
    return out, conf, pd.DataFrame(per)


# ------------------------------------------------------------------ overlap refinement
def refine(group, oofP, prior, atlas, search=SHIFTS):
    """Slide/stretch each shank's labels along its own track to where the
    out-of-fold model puts them, under a Gaussian prior of its stated error."""
    rows = []
    for s in group:
        if s['key'] not in oofP:
            s['labels_ref'] = s['labels'].copy()
            continue
        R = len(s['labels'])
        acc = np.zeros((R, K))
        cnt = np.zeros(R)
        for wi, r0 in enumerate(s['starts']):
            acc[r0:r0 + C.WIN] += emissions(oofP[s['key']][wi], prior)
            cnt[r0:r0 + C.WIN] += 1
        use = np.flatnonzero(cnt > 0)
        lp = acc[use] / cnt[use][:, None]
        co = s['coords']
        u = s['u']
        hip = np.isin(s['labels'], HIPPO_I)
        c0 = co[hip].mean(axis=0) if hip.any() else np.nanmean(co, axis=0)
        sd = float(s['meta'].get('error_um') or 80.0)
        best = (-np.inf, 0.0, 1.0, None)
        for st in (0.95, 1.0, 1.05):
            for d in search:
                nc = c0 + st * (co - c0) + d * u
                lab = atlas.classes_at(*nc.T)
                sc = lp[np.arange(len(use)), lab[use]].sum() - 0.5 * (d / sd) ** 2 - 0.5 * ((st - 1) / 0.03) ** 2
                if sc > best[0]:
                    best = (sc, d, st, lab)
        s['labels_ref'] = best[3]
        rows.append({'key': s['key'], 'lab': s['meta']['lab'], 'dataset': s['meta']['dataset'],
                     'shift_um': best[1], 'stretch': best[2], 'stated_error_um': sd,
                     'changed_hip_rows': float(np.mean(best[3][hip] != s['labels'][hip])) if hip.any() else 0.0})
    return pd.DataFrame(rows)


# ------------------------------------------------------------------ ceiling
def ceiling_curve(group, sigmas=(0, 20, 40, 60, 75, 90, 100, 120, 150, 200, 250), n_rep=6, seed=1):
    """Agreement of histology labels with themselves after a random depth
    error of SD sigma (the shift stack makes this exact on the real tracks)."""
    rng = np.random.default_rng(seed)
    out = {}
    for sg in sigmas:
        hits = []
        for s in group:
            hip = np.isin(s['labels'], HIPPO_I)
            if not hip.any():
                continue
            for _ in range(n_rep):
                d = rng.normal(0, sg) if sg else 0.0
                i = int(np.argmin(np.abs(SHIFTS - d)))
                hits.append(s['stack'][i][hip] == s['stack'][int(np.argmin(np.abs(SHIFTS)))][hip])
        out[int(sg)] = float(np.concatenate(hits).mean())
    return out


def implied_total(acc, curve):
    xs = np.array(sorted(curve))
    ys = np.array([curve[x] for x in xs])
    if acc >= ys[0]:
        return 0.0
    if acc <= ys[-1]:
        return float(xs[-1])
    return float(np.interp(-acc, -ys, xs))


# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--rounds', type=int, default=2)
    a = ap.parse_args()
    rng = np.random.default_rng(0)
    shanks = load_all()
    atlas = C.LabelAtlas()
    add_shift_stack(shanks, atlas)
    for s in shanks:
        s['labels_ref'] = s['labels'].copy()
    ibl_abs = [s for s in shanks if s['meta']['dataset'] == 'ibl' and s['meta']['precision'] == 'Absolute']
    ibl_acc = [s for s in shanks if s['meta']['dataset'] == 'ibl' and s['meta']['precision'] != 'Absolute']
    ste = [s for s in shanks if s['meta']['dataset'] == 'steinmetz']
    labs = sorted({s['meta']['lab'] for s in ibl_abs})
    log('IBL Absolute', len(ibl_abs), 'shanks in', len(labs), 'labs; IBL Accurate', len(ibl_acc),
        '; Steinmetz', len(ste))
    curve = ceiling_curve(ibl_abs)
    log('ceiling (agreement vs histology depth error SD):', curve)
    res = {'labs': labs, 'n_ibl_absolute': len(ibl_abs), 'n_ibl_accurate': len(ibl_acc), 'n_steinmetz': len(ste),
           'n_mice_absolute': len({s['meta']['subject'] for s in ibl_abs + ste}),
           'ceiling': curve, 'rounds': [], 'classes': C.CLASSES}
    lab_key = 'labels'
    tabs = []
    steinmetz_offset = 0.0
    for rnd in range(a.rounds):
        log('round', rnd, '(training labels: %s)' % ('raw histology' if rnd == 0 else 'refined'))
        oofP = {}
        for L in labs + ['steinmetz']:
            tr = [s for s in ibl_abs if s['meta']['lab'] != L]
            if rnd > 0 and L != 'steinmetz':
                tr = tr + ste  # Steinmetz joins training once its labels are refined onto the common frame
            key = 'labels' if rnd == 0 else 'labels_ref'
            X, y = xy(tr, key, every=2, rng=rng)
            m, prior = fit(X, y, seed=rnd)
            te = [s for s in ibl_abs + ibl_acc if s['meta']['lab'] == L] if L != 'steinmetz' else ste
            for s in te:
                oofP[s['key']] = proba(m, np.concatenate([window_X(F) for F in s['feats']])).reshape(
                    len(s['starts']), C.WIN, K)
            log('  held out %-20s trained on %3d shanks (%6d rows), scored %3d shanks' % (L, len(tr), len(y), len(te)))
        # global prior and transitions for decoding (training-set statistics)
        allL = np.concatenate([s['labels'] for s in ibl_abs])
        prior_all = (np.bincount(allL, minlength=K) + 1.0)
        prior_all /= prior_all.sum()
        logT = transitions(ibl_abs, 'labels')
        ev_abs, conf_abs, per_abs = evaluate(ibl_abs, oofP, prior_all, logT)
        ev_acc, _, per_acc = evaluate(ibl_acc, oofP, prior_all, logT)
        ev_ste, conf_ste, per_ste = evaluate(ste, oofP, prior_all, logT)
        if rnd == 0:
            steinmetz_offset = ev_ste['depth_median_signed_um'] or 0.0
        ev_ste_off, _, _ = evaluate(ste, oofP, prior_all, logT, offset_um=steinmetz_offset)
        tot = implied_total(ev_abs['fit'], curve)
        r = {'round': rnd, 'training_labels': 'raw' if rnd == 0 else 'refined',
             'ibl_absolute': ev_abs, 'ibl_accurate': ev_acc, 'steinmetz_raw': ev_ste,
             'steinmetz_offset_um': steinmetz_offset, 'steinmetz_after_offset': ev_ste_off,
             'implied_total_error_um': tot, 'histology_error_um': 75.0,
             'implied_model_error_um': float(np.sqrt(max(tot ** 2 - 75.0 ** 2, 0.0))),
             'confusion_ibl_absolute': conf_abs.tolist()}
        res['rounds'].append(r)
        pd.concat([per_abs, per_acc, per_ste]).to_csv(os.path.join(C.OUT, 'per_shank_round%d.csv' % rnd), index=False)
        np.savez_compressed(os.path.join(C.OUT, 'oof_round%d.npz' % rnd), **oofP)
        log('round %d  IBL held-out labs, hippocampal rows: layers exact %.3f (argmax %.3f, HMM %.3f), '
            '+/-20um %.3f, +/-40um %.3f; depth |err| median %.0f um, within 100 um %.2f' % (
                rnd, ev_abs['fit'], ev_abs['argmax'], ev_abs['viterbi'], ev_abs['fit_tol1'], ev_abs['fit_tol2'],
                ev_abs['depth_median_abs_um'], ev_abs['depth_within_100um']))
        log('         implied total error %.0f um -> model error %.0f um (histology 75 um)' % (
            tot, r['implied_model_error_um']))
        log('         IBL Accurate %.3f | Steinmetz raw %.3f, after one %+.0f um frame offset %.3f' % (
            ev_acc['fit'], ev_ste['fit'], steinmetz_offset, ev_ste_off['fit']))
        json.dump(res, open(os.path.join(C.OUT, 'results.json'), 'w'), indent=1)
        if rnd < a.rounds - 1:
            t1 = refine(ibl_abs, oofP, prior_all, atlas, search=np.arange(-200, 201, 20.0))
            t2 = refine(ste, oofP, prior_all, atlas, search=SHIFTS)
            t = pd.concat([t1, t2])
            t['round'] = rnd
            tabs.append(t)
            pd.concat(tabs).to_csv(os.path.join(C.OUT, 'refine.csv'), index=False)
            log('refined: IBL |shift| median %.0f um (SD %.0f); Steinmetz shift median %+.0f um (SD %.0f)' % (
                t1['shift_um'].abs().median(), t1['shift_um'].std(), t2['shift_um'].median(), t2['shift_um'].std()))
    # final model: every Absolute shank, refined labels
    final = ibl_abs + ste
    X, y = xy(final, 'labels_ref' if a.rounds > 1 else 'labels', every=1, rng=rng)
    m, prior = fit(X, y, seed=7)
    logT = transitions(ibl_abs, 'labels')
    with open(os.path.join(C.OUT, 'model_final.pkl'), 'wb') as f:
        pickle.dump({'model': m, 'logT': logT, 'prior': prior, 'classes': C.CLASSES, 'features': C.FEATURES,
                     'nan': NAN, 'trained_on': [s['key'] for s in final]}, f)
    np.savez_compressed(os.path.join(C.OUT, 'labels_refined.npz'), **{s['key']: s['labels_ref'] for s in shanks})
    res['final'] = {'n_shanks': len(final), 'n_rows': int(len(y))}
    json.dump(res, open(os.path.join(C.OUT, 'results.json'), 'w'), indent=1)
    log('done')


if __name__ == '__main__':
    main()
