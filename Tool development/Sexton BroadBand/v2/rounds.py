# -*- coding: utf-8 -*-
"""One development round of the v2 placement model.

    python -I rounds.py --round 1 [--labels raw|refined] [--anchors W] [--folds 5]
                        [--model trees|net|both] [--drop-groups ...] [--tag note]

Folds hold out whole mice (stricter than leaving out one recording: a mouse's
other probes never help place it). A fixed 2% of the labelled probes (whole
mice) is the final test set and is never touched here. Scores are always
against the raw histology labels; refined labels are only used for training.

Writes E:\\Sexton Data\\v2_runs\\round<N>[_tag]\\: results.json, per_window.csv
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine as E  # noqa: E402
import paths as P  # noqa: E402
import common as C  # noqa: E402

GROUPS = {'band': ('lfp_', 'csd_', 'theta_delta', 'ripple_beta'), 'theta': ('theta_coh', 'theta_cos', 'theta_sin',
          'theta_csd'), 'events': ('ripple_evoked', 'spw_', 'ds_lfp', 'ds_csd', 'ds_count'), 'landmarks': ('d_',),
          'mua': ('mua_',), 'nb': ('nb_',)}


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def holdout(probes, frac=0.02, seed=1):
    p = os.path.join(P.RUNS, 'holdout.json')
    if os.path.exists(p):
        return set(json.load(open(p))['keys'])
    rng = np.random.default_rng(seed)
    keys = []
    by = {}
    for pr in probes:
        by.setdefault(pr['dataset'], []).append(pr['subject'])
    for ds, subs in by.items():
        us = sorted(set(subs))
        rng.shuffle(us)
        want = max(1, int(round(frac * len(subs))))
        got = 0
        for s in us:
            if got >= want:
                break
            keys += [pr['key'] for pr in probes if pr['subject'] == s]
            got += subs.count(s)
    json.dump({'keys': sorted(keys), 'frac': frac, 'seed': seed, 'made': time.strftime('%Y-%m-%d %H:%M'),
               'note': 'whole mice, about 2% of each labelled dataset; never used before the final report'},
              open(p, 'w'), indent=1)
    return set(keys)


def folds_by_subject(probes, k, seed=0):
    subs = sorted({pr['subject'] for pr in probes})
    rng = np.random.default_rng(seed)
    rng.shuffle(subs)
    f = {s: i % k for i, s in enumerate(subs)}
    return np.array([f[pr['subject']] for pr in probes])


def base_keep(names, drop_groups):
    keep = np.ones(len(names), bool)
    for g in drop_groups:
        for j, nm in enumerate(names):
            if any(nm.startswith(p) for p in GROUPS[g]):
                keep[j] = False
    return keep


class Models:
    """Trees, network, or both (geometric mean of their probabilities)."""

    def __init__(self, kind, keep, trees=300, epochs=40, offs=None, pten_weight=1.0):
        self.kind, self.keep, self.trees, self.epochs = kind, keep, trees, epochs
        self.offs = list(E.OFFS if offs is None else offs)
        self.pten_weight = pten_weight
        self.cols = np.tile(keep, 1 + len(self.offs))

    def inputs(self, pr, r0, **kw):
        Xb, lm = E.window_base(pr, r0, **kw)
        n = Xb.shape[0]
        Xc = E.with_context(Xb, getattr(self, 'offs', E.OFFS))[:, self.cols]
        Wn = np.full((E.WIN, int(self.keep.sum())), np.nan, np.float32)
        Wn[:n] = Xb[:, self.keep]
        return Xc, Wn, lm, n

    def fit(self, probes, lab_key, stride=16):
        Xs, ys, Ws, Ys, ws = [], [], [], [], []
        for pr in probes:
            L = pr[lab_key]
            for r0 in E.windows_of(pr, stride=stride):
                Xc, Wn, _, n = self.inputs(pr, r0)
                Xs.append(Xc)
                ys.append(L[r0:r0 + n])
                w = pr.get('weight', 1.0)
                lw = L[r0:r0 + n]
                if self.pten_weight != 1.0 and (lw == C.CI['ca1sp']).any() and (lw == C.CI['gcl']).any():
                    w = w * self.pten_weight  # windows like ours (crossing CA1 pyramidale and the granule layer)
                ws.append(np.full(n, w))
                y2 = np.full(E.WIN, -1, int)
                y2[:n] = L[r0:r0 + n]
                Ws.append(Wn)
                Ys.append(y2)
        y = np.concatenate(ys).astype(int)
        cnt = np.bincount(y, minlength=E.K).astype(float)
        self.prior = (cnt + 1.0) / (cnt + 1.0).sum()
        if self.kind in ('trees', 'both'):
            we = np.concatenate(ws)
            self.m, _ = E.fit(np.concatenate(Xs), y, n_estimators=self.trees,
                              w_extra=None if np.all(we == 1.0) else we)
        if self.kind in ('net', 'both'):
            import deepnet as D
            cw = 1.0 / np.sqrt(np.maximum(cnt, 1))
            cw = cw / cw[cnt > 0].mean()
            self.net = D.fit_net(np.stack(Ws), np.stack(Ys), E.K, epochs=self.epochs, class_w=cw, verbose=False)
        return len(y)

    def predict(self, items):
        """items: list of (Xc, Wn, lm, n) -> list of (n, K) probabilities."""
        sizes = [it[3] for it in items]
        out_t = out_n = None
        if self.kind in ('trees', 'both'):
            Pt = E.proba(self.m, np.concatenate([it[0] for it in items]))
            out_t = np.split(Pt, np.cumsum(sizes)[:-1])
        if self.kind in ('net', 'both'):
            import deepnet as D
            Pn = D.predict_net(self.net, np.stack([it[1] for it in items]))
            out_n = [Pn[i, :n] for i, n in enumerate(sizes)]
        if out_t is not None and out_n is not None:
            res = []
            for a, b in zip(out_t, out_n):
                g = np.exp(0.5 * np.log(np.maximum(a, 1e-9)) + 0.5 * np.log(np.maximum(b, 1e-9)))
                res.append(g / g.sum(axis=1, keepdims=True))
            return res
        return out_t if out_t is not None else out_n


def place(pr, r0, Pw, prior, cal, lm, anchor_w):
    n = Pw.shape[0]
    em = E.emissions(Pw, prior)
    stack_w = pr['stack'][:, r0:r0 + n]
    an = E.anchor_scores(stack_w, lm, cal, r0, anchor_w) if anchor_w > 0 and cal else None
    b, _ = E.depth_fit(stack_w, em, an)
    return b, stack_w[b].astype(int)


def summ(d):
    s = {'n_windows': int(len(d)), 'n_probes': int(d['key'].nunique())}
    for nm in ('fit', 'anch', 'fitF', 'anchF'):
        if nm + '_exact' not in d or d[nm + '_exact'].isna().all():
            continue
        s[nm] = {'exact': float(d[nm + '_exact'].mean()), 'tol1': float(d[nm + '_tol1'].mean()),
                 'tol2': float(d[nm + '_tol2'].mean()),
                 'depth_median_abs_um': float(d[nm + '_shift'].abs().median()),
                 'depth_within_40': float((d[nm + '_shift'].abs() <= 40).mean()),
                 'depth_within_100': float((d[nm + '_shift'].abs() <= 100).mean()),
                 'depth_over_300': float((d[nm + '_shift'].abs() > 300).mean())}
    s['argmax_exact'] = float(d['argmax_exact'].mean())
    hide = {c[5:]: d[c].dropna() for c in d.columns if c.startswith('hide_')}
    s['hide_one'] = {k: {'n': int(len(v)), 'median_abs_um': float(v.abs().median()),
                         'within_40': float((v.abs() <= 40).mean()), 'within_100': float((v.abs() <= 100).mean())}
                     for k, v in hide.items() if len(v) >= 10}
    return s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--round', type=int, required=True)
    ap.add_argument('--labels', default='raw')
    ap.add_argument('--anchors', type=float, default=1.0)
    ap.add_argument('--folds', type=int, default=5)
    ap.add_argument('--model', default='trees')
    ap.add_argument('--drop-groups', default='')
    ap.add_argument('--trees', type=int, default=300)
    ap.add_argument('--epochs', type=int, default=40)
    ap.add_argument('--tag', default='')
    ap.add_argument('--holdout-test', action='store_true', help='final: train on all, score the held-out 2%%')
    ap.add_argument('--pilot', action='store_true', help='no held-out set (code checks only)')
    ap.add_argument('--datasets', default='')
    ap.add_argument('--train-weight', action='store_true')
    ap.add_argument('--offs', default='', help='context offsets in rows, e.g. -24,-12,-6,-3,3,6,12,24')
    ap.add_argument('--pten-weight', type=float, default=1.0, help='weight of training windows like ours')
    a = ap.parse_args()
    out = os.path.join(P.RUNS, 'round%d%s' % (a.round, ('_' + a.tag) if a.tag else ''))
    os.makedirs(out, exist_ok=True)
    t0 = time.time()
    probes = [pr for pr in E.load_all() if pr['dataset'] in E.LABELLED and pr.get('has_ccf')]
    frozen = os.path.join(P.RUNS, 'probe_list.json')
    if not a.pilot:
        if os.path.exists(frozen):  # every round uses the same probes
            keep_keys = set(json.load(open(frozen))['keys'])
            probes = [pr for pr in probes if pr['key'] in keep_keys]
        else:
            json.dump({'keys': sorted(pr['key'] for pr in probes), 'made': time.strftime('%Y-%m-%d %H:%M')},
                      open(frozen, 'w'), indent=0)
    hold = set() if a.pilot else holdout(probes)
    test = [pr for pr in probes if pr['key'] in hold]
    probes = [pr for pr in probes if pr['key'] not in hold]
    if a.datasets:  # train and score within these sets only (an ablation)
        probes = [pr for pr in probes if pr['dataset'] in a.datasets.split(',')]
        test = [pr for pr in test if pr['dataset'] in a.datasets.split(',')]
    if a.train_weight:  # down-weight probes by label quality: w = (75 / error_um) ** 2
        for pr in probes:
            pr['weight'] = min(1.0, (75.0 / pr['error_um']) ** 2)
    log('labelled probes', len(probes), 'held out (untouched)', len(test),
        pd.Series([pr['dataset'] for pr in probes]).value_counts().to_dict())
    names = probes[0]['names']
    keep = base_keep(names, [g for g in a.drop_groups.split(',') if g])
    fold = folds_by_subject(probes, a.folds)
    fold_ids = list(range(a.folds))
    if a.holdout_test:
        fold = np.zeros(len(probes), int) - 1
        fold_ids = [-1]
    results = {'round': a.round, 'tag': a.tag, 'labels': a.labels, 'anchors': a.anchors, 'folds': a.folds,
               'model': a.model, 'drop_groups': a.drop_groups, 'n_probes': len(probes),
               'n_test_untouched': len(test), 'n_base_features': int(keep.sum()), 'by_dataset': {},
               'datasets': pd.Series([pr['dataset'] for pr in probes]).value_counts().to_dict()}
    rows = []
    cal_all = {}
    shifts_all = {}
    conf = {'fit': np.zeros((E.K, E.K), int), 'anch': np.zeros((E.K, E.K), int)}
    conf_pl = {'fit': np.zeros((E.K, E.K), int), 'anch': np.zeros((E.K, E.K), int)}
    oof_pl = {}
    for k in fold_ids:
        tr = [pr for pr, f in zip(probes, fold) if f != k] if k >= 0 else list(probes)  # held-out test: train on all
        va = [pr for pr, f in zip(probes, fold) if f == k] if k >= 0 else test
        cal = E.calibrate(tr, 'labels')
        lab_key = 'labels'
        sh = {pr['key']: E.refine_by_landmarks(pr, cal) for pr in tr}
        # each set's frame offset, learned from the training mice only: the median landmark shift
        frame = pd.Series({pr['dataset']: None for pr in tr}).index
        frame = {ds: float(np.median([sh[pr['key']] for pr in tr if pr['dataset'] == ds])) for ds in frame}
        if a.labels == 'refined':
            shifts_all.update(sh)
            cal = E.calibrate(tr, 'labels_ref')
            lab_key = 'labels_ref'
            log('fold', k, 'refined: median |shift| %.0f um' % np.median(np.abs(list(sh.values()))),
                'frames', {d: round(v) for d, v in frame.items()})
        elif a.labels == 'frame':
            # one shift per set (its frame offset), never per probe
            for pr in tr:
                oi = int(np.argmin(np.abs(E.SHIFTS - frame.get(pr['dataset'], 0.0))))
                pr['labels_ref'] = pr['stack'][oi].astype(int)
            cal = E.calibrate(tr, 'labels_ref')
            lab_key = 'labels_ref'
            log('fold', k, 'frame labels', {d: round(v) for d, v in frame.items()})
        else:
            for pr in tr:  # raw-label rounds train on raw labels
                pr['labels_ref'] = pr['labels'].copy()
        cal_all[str(k)] = cal
        M = Models(a.model, keep, a.trees, a.epochs, offs=[int(v) for v in a.offs.split(',')] if a.offs else None,
                   pten_weight=a.pten_weight)
        nrows = M.fit(tr, lab_key)
        log('fold', k, 'trained on', nrows, 'rows from', len(tr), 'probes')
        for pr in va:
            starts = E.windows_of(pr, stride=E.STRIDE)
            if not starts:
                continue
            items = [M.inputs(pr, r0) for r0 in starts]
            Ps = M.predict(items)
            # hide-one-landmark: every 4th window, each landmark dropped in turn (feature and anchor)
            hj = []
            for wi, r0 in enumerate(starts):
                if wi % 4 == 0 and cal:
                    for hk in items[wi][2]:
                        if hk in cal:
                            hj.append((wi, hk, M.inputs(pr, r0, drop_landmark=hk)))
            hide_res = {}
            if hj:
                Phs = M.predict([h[2] for h in hj])
                for (wi, hk, it), Ph in zip(hj, Phs):
                    r0 = starts[wi]
                    b, lab = place(pr, r0, Ph, M.prior, cal, it[2], 1.0)
                    e = E.expected_row(lab, hk)
                    if np.isfinite(e):
                        hide_res.setdefault(wi, {})['hide_' + hk] = float(
                            ((items[wi][2][hk] - r0) - e) * P.GRID_UM - cal[hk]['mu'])
            best_pl = None
            for wi, (r0, it, Pw) in enumerate(zip(starts, items, Ps)):
                lm = it[2]
                n = Pw.shape[0]
                truth = pr['labels'][r0:r0 + n]
                hip = np.isin(truth, E.HIPPO_I)
                if not hip.any():
                    continue
                if (truth == C.CI['ca1sp']).any() and (truth == C.CI['gcl']).any() and n == E.WIN:
                    if best_pl is None or hip.sum() > best_pl[0]:
                        best_pl = (int(hip.sum()), r0, Pw, lm)
                rec = {'key': pr['key'], 'dataset': pr['dataset'], 'precision': pr['precision'], 'r0': r0,
                       'fold': k, 'n_lm': len(lm), 'n_hip': int(hip.sum()),
                       'pten_like': bool((truth == C.CI['ca1sp']).any() and (truth == C.CI['gcl']).any()),
                       'argmax_exact': float((Pw.argmax(1) == truth)[hip].mean())}
                rec.update(hide_res.get(wi, {}))
                # the histology after one set-wide frame offset (learned from the training mice)
                fo = frame.get(pr['dataset'], 0.0)
                oi = int(np.argmin(np.abs(E.SHIFTS - fo)))
                truth_f = pr['stack'][oi, r0:r0 + n].astype(int)
                hip_f = np.isin(truth_f, E.HIPPO_I)
                rec['frame_um'] = fo
                for nm, w in (('fit', 0.0), ('anch', a.anchors)):
                    b, lab = place(pr, r0, Pw, M.prior, cal, lm, w)
                    rec[nm + '_exact'] = float((lab == truth)[hip].mean())
                    rec[nm + '_tol1'] = float(E.tol_hits(lab, truth, 1)[hip].mean())
                    rec[nm + '_tol2'] = float(E.tol_hits(lab, truth, 2)[hip].mean())
                    rec[nm + '_shift'] = float(E.SHIFTS[b])
                    if hip_f.any():
                        rec[nm + 'F_exact'] = float((lab == truth_f)[hip_f].mean())
                        rec[nm + 'F_tol1'] = float(E.tol_hits(lab, truth_f, 1)[hip_f].mean())
                        rec[nm + 'F_tol2'] = float(E.tol_hits(lab, truth_f, 2)[hip_f].mean())
                        rec[nm + 'F_shift'] = float(E.SHIFTS[b] - E.SHIFTS[oi])
                    np.add.at(conf[nm], (truth[hip], lab[hip]), 1)
                    if rec['pten_like']:
                        np.add.at(conf_pl[nm], (truth[hip], lab[hip]), 1)
                rows.append(rec)
            if best_pl is not None:  # one H3-like window per probe, kept for the 3D placement test
                oof_pl[pr['key']] = {'r0': best_pl[1], 'P': best_pl[2].astype(np.float32), 'lm': best_pl[3],
                                     'prior': M.prior, 'cal': cal}
        log('fold', k, 'scored', len(va), 'probes; %.0f min so far' % ((time.time() - t0) / 60))
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(out, 'per_window.csv'), index=False)
    import pickle
    pickle.dump(oof_pl, open(os.path.join(out, 'oof_pten_like.pkl'), 'wb'))
    results['all'] = summ(df)
    results['pten_like'] = summ(df[df['pten_like']]) if df['pten_like'].any() else None
    for ds, d in df.groupby('dataset'):
        results['by_dataset'][ds] = summ(d)
    for pc, d in df.groupby('precision'):
        results['by_precision_' + str(pc)] = summ(d)
    results['calibration'] = cal_all
    results['confusion'] = {k: v.tolist() for k, v in conf.items()}
    results['confusion_pten_like'] = {k: v.tolist() for k, v in conf_pl.items()}
    results['recall'] = {}
    for nm, cm in (('all', conf['anch']), ('pten_like', conf_pl['anch'])):
        rs = cm.sum(axis=1)
        results['recall'][nm] = {C.CLASSES[i]: (float(cm[i, i] / rs[i]) if rs[i] else None) for i in range(E.K)}
    if shifts_all:
        v = np.abs(np.array(list(shifts_all.values())))
        results['refine_shift_median_abs_um'] = float(np.median(v))
    results['minutes'] = (time.time() - t0) / 60
    json.dump(results, open(os.path.join(out, 'results.json'), 'w'), indent=1, default=float)
    a1, pl = results['all'], results['pten_like'] or {}
    for nm in ('fit', 'anch', 'anchF'):
        if nm in a1:
            log('ALL %s exact %.3f tol1 %.3f tol2 %.3f depth med %.0f w100 %.2f' % (
                nm, a1[nm]['exact'], a1[nm]['tol1'], a1[nm]['tol2'], a1[nm]['depth_median_abs_um'],
                a1[nm]['depth_within_100']))
        if pl and nm in pl:
            log('PTEN-like %s exact %.3f tol2 %.3f depth med %.0f w100 %.2f' % (
                nm, pl[nm]['exact'], pl[nm]['tol2'], pl[nm]['depth_median_abs_um'], pl[nm]['depth_within_100']))
    log('hide-one median |err| um', {k: round(v['median_abs_um']) for k, v in a1['hide_one'].items()})


if __name__ == '__main__':
    main()
