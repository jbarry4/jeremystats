# -*- coding: utf-8 -*-
"""Analyses asked for by the publication review (2026-12-25), on development data only (VACC, CPU).

    python -m sg.paper leak  --out <json>          # leakage audit of the mouse splits
    python -m sg.paper stats --tag L3 --out <json> # mouse-level bootstrap, per source, calibration, tracks,
                                                   # trajectory novelty, near-boundary errors
    python -m sg.paper gbm   --tag L3 --out <json> # gradient-boosting baselines on the same features
    python -m sg.paper emulate --tag L3 --out <json>   # short spans and sparse pitch, emulated from public shanks
    python -m sg.paper plans --tag L3 --out <json>     # the plan-error sensitivity runs (evaltraj variants)

Nothing here reads the sealed test mice (dataset.split drops them) or any lab recording. The fused-readout
settings are the ones fold 0 chose (read from runs/<tag>/regions_fuse_tune_fold0.json), never refit here, except
for the calibration temperature, which is fit on fold 0 and only applied to folds 1-4.
"""
import argparse
import hashlib
import json
import os
from collections import Counter, defaultdict

import numpy as np

from . import cfg, dataset as D, onto, spanmask
from .regions import SPARSE, TARGET, WELL, calls, fused_probs, load_split

FOLDS = ['fold1_s0', 'fold2_s0', 'fold3_s0', 'fold4_s0']
DIVS = onto.DIV_NAMES
NDIV = len(DIVS)
TGT = WELL + SPARSE
RNG_SEED = 20261225


def _srcs(tag, split):
    m = json.load(open(os.path.join(cfg.RUNS, tag, split, 'metrics.json')))
    srcs = [x for x in m['args']['sources'].split(',') if os.path.isdir(os.path.join(cfg.FEATS, x))]
    return srcs, m['args'].get('frame', 'published'), m['args']


def _settings(tag):
    t = json.load(open(os.path.join(cfg.RUNS, tag, 'regions_fuse_folds1to4.json')))
    return {m: t[m]['settings'] for m in ('planned', 'blind')}


# ------------------------------------------------------------------ leakage audit
def leak(a):
    srcs = sorted(x for x in os.listdir(cfg.FEATS) if os.path.isdir(os.path.join(cfg.FEATS, x)))
    sh = D.load_all(srcs, frame='published', lm=False)
    out = {'sources': {}, 'n_shanks': len(sh)}
    by_src = defaultdict(list)
    for s in sh:
        by_src[s.source].append(s)
    for src, L in sorted(by_src.items()):
        mice = Counter(s.mouse for s in L)
        out['sources'][src] = {'shanks': len(L), 'mice': len(mice),
                               'unknown_mouse_shanks': sum('/unit/' in s.mouse for s in L),
                               'max_shanks_per_mouse': max(mice.values()),
                               'test_shanks': sum(D.is_test(s.mouse) for s in L)}
    # sessions: every shank of a session must belong to one mouse, so one fold and one side of the test line
    sess = defaultdict(set)
    for s in sh:
        k = s.meta.get('session')
        if k not in (None, '', 'None', 'nan'):
            sess[(s.source, str(k))].add(s.mouse)
    multi = {'%s/%s' % k: sorted(v) for k, v in sess.items() if len(v) > 1}
    out['sessions_with_several_mouse_ids'] = len(multi)
    out['sessions_with_several_mouse_ids_examples'] = dict(list(multi.items())[:10])
    split_sess = [k for k, v in multi.items() if len({D.is_test(m) for m in v}) > 1 or len({D.fold_of(m) for m in v}) > 1]
    out['sessions_split_across_folds_or_test'] = len(split_sess)
    out['sessions_split_examples'] = split_sess[:10]
    # the same session id under two sources (one recording read by two readers)
    by_id = defaultdict(set)
    for (src, k) in sess:
        by_id[k].add(src)
    out['session_ids_in_several_sources'] = sorted('%s:%s' % (k, ','.join(sorted(v))) for k, v in by_id.items()
                                                   if len(v) > 1)[:50]
    # identical recordings under different mice: hash of the rounded LF power columns
    h = defaultdict(list)
    for s in sh:
        X = np.round(np.nan_to_num(s.F[:, :12], nan=-99.0), 2)
        h[hashlib.sha256(X.tobytes()).hexdigest()].append(s)
    dup = [[x.key for x in v] for v in h.values() if len({x.mouse for x in v}) > 1]
    out['identical_features_different_mice'] = len(dup)
    out['identical_examples'] = dup[:10]
    dup_test = [v for v in h.values() if len({D.is_test(x.mouse) for x in v}) > 1]
    out['identical_features_across_test_line'] = len(dup_test)
    cfg.atomic_json(a.out, out)
    print(json.dumps(out, indent=1)[:4000], flush=True)


# ------------------------------------------------------------------ helpers for stats
def conf(y, p, n=NDIV):
    ok = (y >= 0) & (p >= 0)
    return np.bincount(y[ok] * n + p[ok], minlength=n * n).reshape(n, n)


def summary(M):
    tot = M.sum()
    rec = {}
    for i, d in enumerate(DIVS):
        r = M[i].sum()
        rec[d] = float(M[i, i] / r) if r else np.nan
    tg = [rec[d] for d in TGT]
    return {'accuracy': float(np.trace(M) / tot) if tot else np.nan,
            'macro_recall_12': float(np.nanmean(tg)),
            'well_at_80': int(sum((rec[d] or 0) >= 0.8 for d in WELL)),
            'sparse_at_70': int(sum((rec[d] or 0) >= 0.7 for d in SPARSE)),
            'progress': float(np.mean([min(1.0, (0 if np.isnan(rec[d]) else rec[d]) / TARGET[d]) for d in TGT])),
            'recall': rec}


def boot(per_mouse, reps=2000, seed=RNG_SEED):
    """Percentile 95% intervals with the mouse as the resampled unit."""
    keys = sorted(per_mouse)
    Ms = np.stack([per_mouse[k] for k in keys])
    rng = np.random.default_rng(seed)
    point = summary(Ms.sum(0))
    acc, mac, rec = [], [], defaultdict(list)
    for _ in range(reps):
        M = Ms[rng.integers(0, len(keys), len(keys))].sum(0)
        s = summary(M)
        acc.append(s['accuracy'])
        mac.append(s['macro_recall_12'])
        for d in TGT:
            rec[d].append(s['recall'][d])
    ci = lambda v: [float(np.nanpercentile(v, 2.5)), float(np.nanpercentile(v, 97.5))]  # noqa: E731
    pm = [np.trace(M) / M.sum() for M in Ms if M.sum()]
    return {**point, 'n_mice': len(keys), 'accuracy_ci': ci(acc), 'macro_recall_12_ci': ci(mac),
            'recall_ci': {d: ci(rec[d]) for d in TGT},
            'per_mouse_accuracy': {'median': float(np.median(pm)), 'q25': float(np.percentile(pm, 25)),
                                   'q75': float(np.percentile(pm, 75))}}


def _items(tag, splits, variant='fuse'):
    srcs, frame, _ = _srcs(tag, splits[0])
    shanks_all = D.load_all(srcs, frame=frame)
    mouse = {s.key: s.mouse for s in shanks_all}
    data = [load_split(tag, sp, variant, shanks_all) for sp in splits]
    return data, mouse, shanks_all


def readout_confusions(data, mouse, mode, kind, st, by='mouse'):
    out = defaultdict(lambda: np.zeros((NDIV, NDIV), np.int64))
    for items, prior in data:
        for it in items:
            kw = dict(beta=st['beta'], tau=st['tau'], eps=st['eps']) if kind == 'fused' else \
                dict(tau=st['tau']) if kind == 'net' else {}
            p = calls(it, mode, kind, 'div', prior=prior, **kw)
            if p is None:
                continue
            g = mouse.get(it['key'], it['key']) if by == 'mouse' else it['source']
            out[g] += conf(it['lab_div'], np.asarray(p, int))
    return out


def calib(data, mode, st, T=1.0, nb=10):
    conf_, right = [], []
    for items, prior in data:
        for it in items:
            net, pr = it['net_div'], prior['div']
            m = it.get(mode)
            if m is None:
                continue
            sc = (net - st['tau'] * pr[None, :] + st['beta'] * np.log(m['pa'] + st['eps'])) / T
            sc = sc - sc.max(1, keepdims=True)
            p = np.exp(sc)
            p /= p.sum(1, keepdims=True)
            ok = it['lab_div'] >= 0
            conf_.append(p.max(1)[ok])
            right.append((p.argmax(1) == it['lab_div'])[ok])
    c, r = np.concatenate(conf_), np.concatenate(right)
    edges = np.linspace(0, 1, nb + 1)
    rows, ece = [], 0.0
    for i in range(nb):
        k = (c > edges[i]) & (c <= edges[i + 1])
        if k.any():
            rows.append({'lo': float(edges[i]), 'hi': float(edges[i + 1]), 'n': int(k.sum()),
                         'confidence': float(c[k].mean()), 'accuracy': float(r[k].mean())})
            ece += k.mean() * abs(c[k].mean() - r[k].mean())
    return {'ece': float(ece), 'bins': rows, 'T': T}


def nll(data, mode, st, T):
    tot, n = 0.0, 0
    for items, prior in data:
        for it in items:
            m = it.get(mode)
            if m is None:
                continue
            sc = (it['net_div'] - st['tau'] * prior['div'][None, :] + st['beta'] * np.log(m['pa'] + st['eps'])) / T
            sc = sc - sc.max(1, keepdims=True)
            lp = sc - np.log(np.exp(sc).sum(1, keepdims=True))
            ok = it['lab_div'] >= 0
            tot -= lp[ok, it['lab_div'][ok]].sum()
            n += ok.sum()
    return tot / max(n, 1)


def tracks(tag, splits, variant='fuse', mouse=None):
    rows = []
    for sp in splits:
        p = os.path.join(cfg.RUNS, tag, sp, 'traj_%s.jsonl' % variant)
        if os.path.exists(p):
            rows += [json.loads(x) for x in open(p)]
    out = {}
    for mode in ('planned', 'blind'):
        rr = [r for r in rows if r.get(mode)]
        if not rr:
            continue
        g = lambda k, src=None: np.array([(src or r[mode])[k] for r in rr if (src or r[mode]).get(k) is not None])  # noqa
        q = lambda v: {'median': float(np.median(v)), 'q25': float(np.percentile(v, 25)),  # noqa: E731
                       'q75': float(np.percentile(v, 75)), 'n': int(len(v))}
        out[mode] = {'tip_um': q(g('tip_um')), 'angle_deg': q(g('angle_deg')), 'mean_bin_um': q(g('mean_bin_um')),
                     'mirrored_share': float(np.mean([bool(r[mode].get('mirrored')) for r in rr]))}
        if mode == 'planned':
            po = [r['planned']['plan_only'] for r in rr if r['planned'].get('plan_only')]
            out['plan_only'] = {k: q(np.array([x[k] for x in po])) for k in ('tip_um', 'angle_deg', 'mean_bin_um')}
            better = [r['planned']['mean_bin_um'] < r['planned']['plan_only']['mean_bin_um'] for r in rr
                      if r['planned'].get('plan_only')]
            out['planned_beats_plan_share'] = float(np.mean(better))
        if mode == 'blind':
            far = [r['blind']['tip_um'] > 1000 for r in rr]
            out['blind_tip_over_1mm_share'] = float(np.mean(far))
    return out


def novelty(data, shanks_all, tag, splits, mode, st):
    """Accuracy against how far a held-out track lies from every training track (hemispheres folded)."""
    from scipy.spatial import cKDTree
    from .traj import MID_LR
    sh = {s.key: s for s in shanks_all}
    rows = []
    for sp, (items, prior) in zip(splits, data):
        from .regions import split_lists
        tr, _ = split_lists(sp, shanks_all)
        P = np.concatenate([s.ccf[np.isfinite(s.ccf).all(1)] for s in tr], 0)
        P[:, 2] = MID_LR + np.abs(P[:, 2] - MID_LR)
        tree = cKDTree(P)
        for it in items:
            s = sh.get(it['key'])
            if s is None:
                continue
            Q = s.ccf[np.isfinite(s.ccf).all(1)].copy()
            if len(Q) < 6:
                continue
            Q[:, 2] = MID_LR + np.abs(Q[:, 2] - MID_LR)
            d, _ = tree.query(Q)
            p = calls(it, mode, 'fused', 'div', beta=st['beta'], tau=st['tau'], eps=st['eps'], prior=prior)
            if p is None:
                continue
            ok = it['lab_div'] >= 0
            rows.append((float(np.median(d)), int((p[ok] == it['lab_div'][ok]).sum()), int(ok.sum())))
    edges = [0, 50, 100, 200, 400, 800, 1e9]
    out = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        r = [x for x in rows if lo <= x[0] < hi]
        if r:
            out.append({'lo_um': lo, 'hi_um': hi if hi < 1e8 else None, 'shanks': len(r),
                        'accuracy': sum(x[1] for x in r) / max(1, sum(x[2] for x in r)),
                        'median_shank_accuracy': float(np.median([x[1] / max(1, x[2]) for x in r]))})
    return {'bins': out, 'median_novelty_um': float(np.median([x[0] for x in rows]))}


def near_boundary(data, mode, st):
    """For every wrong bin: the distance along the shank to the nearest bin whose label is the called class."""
    dist = []
    for items, prior in data:
        for it in items:
            p = calls(it, mode, 'fused', 'div', beta=st['beta'], tau=st['tau'], eps=st['eps'], prior=prior)
            if p is None:
                continue
            y = it['lab_div']
            idx = np.arange(len(y))
            for i in np.flatnonzero((y >= 0) & (p != y)):
                j = idx[y == p[i]]
                dist.append(40.0 * np.abs(j - i).min() if len(j) else np.inf)
    d = np.array(dist)
    return {'wrong_bins': int(len(d)), **{'within_%d_um' % t: float(np.mean(d <= t)) for t in (40, 80, 120, 200)},
            'called_class_absent_from_shank': float(np.mean(~np.isfinite(d)))}


def stats(a):
    st_all = _settings(a.tag)
    res = {'tag': a.tag, 'settings': st_all, 'splits': {}}
    groups = {'folds1to4': FOLDS,
              'labs': sorted(x for x in os.listdir(os.path.join(cfg.RUNS, a.tag)) if x.startswith('lab_')),
              'ucl': ['holdout_ucl_s0']}
    data0, mouse0, _ = _items(a.tag, ['fold0_s0'])
    for name, splits in groups.items():
        data, mouse, shanks_all = _items(a.tag, splits)
        R = {}
        for mode in ('planned', 'blind'):
            st = st_all[mode]
            for kind in ('net', 'line', 'plan', 'fused'):
                if kind == 'plan' and mode != 'planned':
                    continue
                pm = readout_confusions(data, mouse, mode, kind, st)
                if not pm:
                    continue
                R['%s_%s' % (mode, kind)] = boot(pm)
                ps = readout_confusions(data, mouse, mode, kind, st, by='source')
                R['%s_%s_by_source' % (mode, kind)] = {k: summary(v) for k, v in ps.items()}
                if kind == 'fused':
                    R['%s_fused_confusion' % mode] = sum(pm.values()).tolist()
            if name == 'folds1to4':
                Ts = [0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 2.5, 3.0, 4.0]
                fit = {T: nll(data0, mode, st, T) for T in Ts}
                Tb = min(fit, key=fit.get)
                R['%s_calibration' % mode] = {'raw': calib(data, mode, st, 1.0), 'scaled': calib(data, mode, st, Tb),
                                              'T_fold0': Tb, 'fold0_nll': fit}
                R['%s_novelty' % mode] = novelty(data, shanks_all, a.tag, splits, mode, st)
                R['%s_near_boundary' % mode] = near_boundary(data, mode, st)
        R['tracks'] = tracks(a.tag, splits)
        res['splits'][name] = R
        print(name, json.dumps({k: (v.get('accuracy'), v.get('accuracy_ci')) for k, v in R.items()
                                if isinstance(v, dict) and 'accuracy_ci' in v}), flush=True)
    cfg.atomic_json(a.out, res)


# ------------------------------------------------------------------ gradient boosting baselines
def _context(F, k):
    if not k:
        return F
    n = len(F)
    cols = [F]
    for s in range(1, k + 1):
        up = np.full_like(F, np.nan)
        dn = np.full_like(F, np.nan)
        up[s:] = F[:-s]
        dn[:-s] = F[s:]
        cols += [up, dn]
    return np.concatenate(cols, 1) if n else F


def gbm(a):
    from sklearn.ensemble import HistGradientBoostingClassifier
    from .featset import FNAMES, LM_GROUPS
    srcs, frame, args = _srcs(a.tag, 'fold1_s0')
    shanks_all = D.load_all(srcs, frame=frame)
    drop = tuple([x for x in (args.get('drop_feats') or '').split(',') if x] + list(LM_GROUPS[args.get('lm', 'all')]))
    keep = np.array([not n.startswith(drop) for n in FNAMES]) if drop else np.ones(len(FNAMES), bool)
    st = _settings(a.tag)['planned']
    res = {'tag': a.tag, 'features': int(keep.sum()), 'folds': {}}
    rng = np.random.default_rng(RNG_SEED)
    tot = defaultdict(lambda: np.zeros((NDIV, NDIV), np.int64))
    for sp in FOLDS:
        from .regions import split_lists
        tr, va = split_lists(sp, shanks_all)
        data, _ = load_split(a.tag, sp, 'fuse', shanks_all)
        netp = {it['key']: it for it in data}
        for k in (0, 2):
            X = np.concatenate([_context(s.F[:, keep], k) for s in tr], 0)
            y = np.concatenate([s.div for s in tr])
            ok = y >= 0
            X, y = X[ok], y[ok]
            if len(y) > a.max_train:
                j = rng.choice(len(y), a.max_train, replace=False)
                X, y = X[j], y[j]
            cnt = np.bincount(y, minlength=NDIV) + 1.0
            w = (cnt[y] / cnt.sum()) ** -0.3      # the class weights of recipe F (0.3)
            clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.1, max_leaf_nodes=63,
                                                 random_state=RNG_SEED)
            clf.fit(X, y, sample_weight=w)
            lp_prior = np.log(cnt / cnt.sum())
            for s in va:
                if s.key not in netp:
                    continue
                P = np.full((len(s.y), NDIV), 1e-9)
                P[:, clf.classes_] = clf.predict_proba(_context(s.F[:, keep], k)) + 1e-9
                for tau in (0, 1):
                    p = np.argmax(np.log(P) - tau * lp_prior[None, :], 1)
                    tot['gbm_ctx%d_tau%d' % (k, tau)] += conf(s.div, p)
        # the network's own calls at tau 0 and 1 (training-split prior, as regions.calls) on the same shanks
        items, prior = load_split(a.tag, sp, 'fuse', shanks_all)
        for it in items:
            for tau in (0, 1):
                p = calls(it, 'planned', 'net', 'div', tau=tau, prior=prior)
                tot['net_tau%d' % tau] += conf(it['lab_div'], np.asarray(p, int))
            p = calls(it, 'planned', 'fused', 'div', beta=st['beta'], tau=st['tau'], eps=st['eps'], prior=prior)
            if p is not None:
                tot['fused_planned'] += conf(it['lab_div'], np.asarray(p, int))
        print(sp, {k: round(summary(v)['accuracy'], 4) for k, v in tot.items()}, flush=True)
    res['pooled'] = {k: summary(v) for k, v in tot.items()}
    cfg.atomic_json(a.out, res)


# ------------------------------------------------------------------ probe emulation
def _mask_for_span(names, centre, present):
    """Features of each present bin that a probe covering only the present bins could not compute (NaN)."""
    n = len(centre)
    pos = {round(float(c)): i for i, c in enumerate(centre) if present[i]}
    M = np.zeros((n, len(names)), bool)

    def has(c):
        return round(float(c)) in pos
    for i in range(n):
        if not present[i]:
            continue
        c = centre[i]
        ring = [round(float(x)) for x in centre if 79.0 <= abs(x - c) <= 201.0]
        nring = sum(r in pos for r in ring)
        for j, nm in enumerate(names):
            if nm.startswith('lf_loc_') and nring < 4:
                M[i, j] = True
            elif nm.startswith('lf_csd_') and not (has(c + 80) and has(c - 80)):
                M[i, j] = True
            elif nm.startswith('lf_corr_'):
                k = int(nm[-1])
                M[i, j] = not has(c + (40 * k if '_up' in nm else -40 * k))
            elif nm == 'lf_theta_rev_up':
                M[i, j] = not has(c + 400)
            elif nm == 'lf_theta_rev_dn':
                M[i, j] = not has(c - 400)
    return M


def emulate(a):
    import torch
    from .featset import FNAMES, G_AP, G_LMU, LM_GROUPS
    from .model import Net
    from .regions import split_lists
    srcs, frame, args = _srcs(a.tag, 'fold1_s0')
    shanks_all = D.load_all(srcs, frame=frame)
    drop = tuple([x for x in (args.get('drop_feats') or '').split(',') if x] + list(LM_GROUPS[args.get('lm', 'all')]))
    R = spanmask.rules(FNAMES)
    tot = defaultdict(lambda: np.zeros((NDIV, NDIV), np.int64))
    res = {'tag': a.tag, 'note': 'Network calls (tau 0) on public held-out shanks cut to a span or thinned to a '
                                 'pitch; features that the shorter probe could not compute are set missing. Values '
                                 'of local-reference features with part of their ring cut keep the full-ring value '
                                 '(an approximation).'}
    for sp in FOLDS:
        ck = torch.load(os.path.join(cfg.RUNS, a.tag, sp, 'model.pt'), map_location='cpu', weights_only=False)
        net = Net(2 * len(ck['fnames']), ck['heads'], d=ck['args']['width'], drop=0.0)
        net.load_state_dict(ck['state'])
        net.eval()
        _, va = split_lists(sp, shanks_all)
        for s in va:
            F = s.F.copy()
            if drop:
                F[:, [i for i, n in enumerate(FNAMES) if n.startswith(drop)]] = np.nan
            n = len(s.y)
            h = int(hashlib.sha256(s.key.encode()).hexdigest()[:8], 16)
            settings = [('full', np.ones(n, bool))]
            for span in (640, 1280, 2560):
                nb = int(span // 40)
                if nb >= n:
                    continue
                for r in range(2):
                    a0 = (h >> (4 * r)) % (n - nb + 1)
                    pr = np.zeros(n, bool)
                    pr[a0:a0 + nb] = True
                    settings.append(('span%d' % span, pr))
            for pitch in (50, 100):
                settings.append(('pitch%d' % pitch, spanmask.pitch_pattern(s.y, pitch)))
            full_p = _net_calls(net, ck, F)
            # review round 3: the package has no spike sort (unit landmarks missing) and many lab recordings carry
            # only the LF band (spike band missing too); read every held-out shank in those two conditions
            Gn = F.copy()
            Gn[:, G_LMU] = np.nan
            Gl = Gn.copy()
            Gl[:, G_AP] = np.nan
            tot['nosort'] += conf(s.div, _net_calls(net, ck, Gn))
            tot['lfonly'] += conf(s.div, _net_calls(net, ck, Gl))
            for name, pr in settings:
                if name in ('span640', 'pitch100'):
                    G = Gl.copy()
                    G[spanmask.missing(FNAMES, s.y, pr, R)] = np.nan
                    keep = np.flatnonzero(pr)
                    if name == 'span640':
                        tot['lfonly_span640'] += conf(s.div[keep], _net_calls(net, ck, G[keep]))
                    else:
                        tot['lfonly_pitch100g'] += conf(s.div[keep], _net_calls(net, ck, G)[keep])
            for name, pr in settings:
                G = F.copy()
                if name != 'full':
                    G[spanmask.missing(FNAMES, s.y, pr, R)] = np.nan
                keep = np.flatnonzero(pr)
                p = _net_calls(net, ck, G[keep])
                tot[name] += conf(s.div[keep], p)
                if name.startswith('pitch'):
                    # bins without a contact kept as missing rows, so the network keeps the true spacing
                    tot[name + 'g'] += conf(s.div[keep], _net_calls(net, ck, G)[keep])
                if name != 'full':
                    # the same bins read from the full shank, for a like-for-like comparison
                    tot[name + '_fullref'] += conf(s.div[keep], full_p[keep])
        print(sp, {k: round(summary(v)['accuracy'], 4) for k, v in tot.items()}, flush=True)
    res['pooled'] = {k: summary(v) for k, v in tot.items()}
    cfg.atomic_json(a.out, res)


def _net_calls(net, ck, F):
    import torch
    Z, M = D.normed(F, ck['med'], ck['iqr'])
    X = torch.from_numpy(np.concatenate([Z.T, M.T], 0)[None])
    with torch.no_grad():
        o = net(X, torch.ones((1, 1, len(Z))))
    return o['div'][0].float().argmax(0).numpy()


# ------------------------------------------------------------------ plan-error sensitivity
def plans(a):
    st = _settings(a.tag)['planned']
    out = {'tag': a.tag, 'settings': st, 'variants': {}}
    srcs, frame, _ = _srcs(a.tag, FOLDS[0])
    shanks_all = D.load_all(srcs, frame=frame)
    mouse = {s.key: s.mouse for s in shanks_all}
    for v in ['fuse', 'p0', 'p250', 'p1000', 'p500d10']:
        try:
            data = [load_split(a.tag, sp, v, shanks_all) for sp in FOLDS]
        except FileNotFoundError:
            continue
        if not any('planned' in it for items, _ in data for it in items):
            continue
        R = {}
        for kind in ('plan', 'line', 'fused'):
            pm = readout_confusions(data, mouse, 'planned', kind, st)
            if pm:
                R[kind] = boot(pm, reps=500)
        R['tracks'] = tracks(a.tag, FOLDS, v).get('planned')
        R['plan_only_track'] = tracks(a.tag, FOLDS, v).get('plan_only')
        sm = json.load(open(os.path.join(cfg.RUNS, a.tag, FOLDS[0], 'traj_summary_%s.json' % v)))
        R['plan_settings'] = sm.get('plan')        # not R['plan']: that key holds the plan-only readout
        out['variants'][v] = R
        print(v, R['plan_settings'], {k: round(R[k]['accuracy'], 4) for k in ('plan', 'line', 'fused') if k in R},
              flush=True)
    cfg.atomic_json(a.out, out)


# ------------------------------------------------------------------ data coverage (figure 2)
def coverage(a):
    """Development data only (the sealed test mice and the 87 limbo shanks are left out): shanks, mice and bins per
    source, bins and mice per division, and where the bins sit in the CCF (100 um projections, both hemispheres
    folded onto the right). Writes <out>.json and <out>.npz."""
    srcs, frame, _ = _srcs(a.tag, 'fold1_s0')
    shanks = [s for s in D.load_all(srcs, frame=frame) if not D.is_test(s.mouse)]
    C = len(onto.DIV_NAMES)
    by_src = defaultdict(lambda: {'shanks': 0, 'mice': set(), 'bins': 0, 'div_bins': np.zeros(C, np.int64)})
    div_mice = defaultdict(set)
    sag = np.zeros((132, 80), np.int64)      # AP x DV, 100 um
    cor = np.zeros((58, 80), np.int64)       # |LR - midline| x DV
    spans = []
    for s in shanks:
        r = by_src[s.source]
        r['shanks'] += 1
        r['mice'].add(s.mouse)
        ok = s.div >= 0
        r['bins'] += int(ok.sum())
        r['div_bins'] += np.bincount(s.div[ok], minlength=C)[:C]
        for d in np.unique(s.div[ok]):
            div_mice[int(d)].add(s.mouse)
        spans.append(float(s.y.max() - s.y.min()) + 40.0)
        P = np.asarray(s.ccf, float)
        P = P[np.isfinite(P).all(1)]
        if len(P):
            i = np.clip((P[:, 0] / 100).astype(int), 0, 131)
            j = np.clip((P[:, 1] / 100).astype(int), 0, 79)
            k = np.clip((np.abs(P[:, 2] - 5700.0) / 100).astype(int), 0, 57)
            np.add.at(sag, (i, j), 1)
            np.add.at(cor, (k, j), 1)
    out = {'tag': a.tag, 'n_shanks': len(shanks), 'n_mice': len({s.mouse for s in shanks}),
           'sources': {k: {'shanks': v['shanks'], 'mice': len(v['mice']), 'bins': v['bins'],
                           'div_bins': {onto.DIV_NAMES[d]: int(n) for d, n in enumerate(v['div_bins'])}}
                       for k, v in sorted(by_src.items())},
           'div_mice': {onto.DIV_NAMES[d]: len(m) for d, m in sorted(div_mice.items())},
           'span_um': {'median': float(np.median(spans)), 'q10': float(np.percentile(spans, 10)),
                       'q90': float(np.percentile(spans, 90))}}
    cfg.atomic_json(a.out + '.json', out)
    np.savez_compressed(a.out + '.npz', sagittal=sag, coronal=cor)
    print(json.dumps({k: v for k, v in out.items() if k != 'sources'}), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['leak', 'stats', 'gbm', 'emulate', 'plans', 'coverage'])
    ap.add_argument('--tag', default='L3')
    ap.add_argument('--out', required=True)
    ap.add_argument('--max_train', type=int, default=600000)
    a = ap.parse_args()
    {'leak': leak, 'stats': stats, 'gbm': gbm, 'emulate': emulate, 'plans': plans, 'coverage': coverage}[a.cmd](a)


if __name__ == '__main__':
    main()
