# -*- coding: utf-8 -*-
"""Per-region accuracy of the localizer's calls, against the loop target declared in STATUS.md (VACC, CPU).

    python -m sg.regions --tag gF --splits fold0_s0 --variant fuse --tune
    python -m sg.regions --tag gF --splits fold1_s0,fold2_s0,fold3_s0,fold4_s0 --variant fuse \
        --set planned:beta=1,tau=0.5 --set blind:beta=1,tau=0.5 --out fuse_folds1to4

Readouts of the division of every bin (and the same for the Beryl level):
  net    - the networks' own call; tau > 0 subtracts tau x log(training share of each class) first, so classes that
           are rare in training are not called less often than they occur (logit adjustment);
  line   - the atlas label along the single best track;
  plan   - the atlas label along the plan itself (planned mode only: what a lab gets by trusting its plan);
  fused  - log p_net - tau log prior + beta log(p_atlas + eps), where p_atlas is the share of the plausible tracks
           (weighted by their posterior, sg.evaltraj --save_bins) that put the bin in each class.
Accuracy of a region = recall (share of its bins, published labels, called that region); precision beside it.
Target (STATUS.md, 12-25 02:10): >= 3 of the 5 well-recorded regions at 80% and >= 4 of the 7 sparse at 70%.
"""
import argparse
import itertools
import json
import os

import numpy as np

from . import cfg, dataset as D, onto

WELL = ['Isocortex', 'HPF', 'TH', 'MB', 'STR']
SPARSE = ['OLF', 'HY', 'PAL', 'CTXsp', 'P', 'MY', 'CB']
OTHER = ['fiber tracts', 'VS', 'outside']
TARGET = {**{r: 0.80 for r in WELL}, **{r: 0.70 for r in SPARSE}}


def split_lists(name, shanks):
    """(train, valid) of a run split name such as fold3_s0, holdout_ucl_s0, lab_cortexlab_s0, source_shield_s0."""
    sp = name.rsplit('_s', 1)[0]
    if sp.startswith('fold'):
        return D.split(shanks, fold=int(sp[4:]))
    if sp.startswith('lab_'):
        return D.split(shanks, holdout_lab='ibl/' + sp[4:])
    if sp.startswith('source_'):
        return D.split(shanks, holdout_source=sp[7:])
    if sp.startswith('holdout_'):
        return D.split(shanks, holdout_family=sp[8:])
    raise ValueError(name)


def load_split(tag, split, variant, shanks_all):
    run = os.path.join(cfg.RUNS, tag, split)
    z = np.load(os.path.join(run, 'preds.npz'))
    keys = list(z['keys'])
    bp = os.path.join(run, 'bins_%s.npz' % variant)
    zb = np.load(bp) if os.path.exists(bp) else {'idx_done': np.arange(len(keys))}   # none: network calls only
    sh = {s.key: s for s in shanks_all}
    bcls = onto.beryl_classes()
    bidx = {int(v): i for i, v in enumerate(bcls)}
    tr, _ = split_lists(split, shanks_all)
    C = len(onto.DIV_NAMES)
    nb = len(bcls)
    cnt_d = np.ones(C)
    cnt_b = np.ones(nb)
    for s in tr:
        cnt_d += np.bincount(s.div[s.div >= 0], minlength=C)[:C]
        cnt_b += np.bincount(s.beryl[s.beryl >= 0], minlength=nb)[:nb]
    prior = {'div': np.log(cnt_d / cnt_d.sum()), 'ber': np.log(cnt_b / cnt_b.sum())}
    files = set(zb.files) if hasattr(zb, 'files') else set()
    items = []
    for i in zb['idx_done']:
        i = int(i)
        s = sh.get(keys[i])
        if s is None:
            continue
        d, b, _, _ = onto.levels(s.atlas_pub)
        it = {'key': keys[i], 'family': s.family, 'source': s.source, 'lab_div': d.astype(int),
              'lab_ber': np.array([bidx.get(int(v), -1) for v in b], int),
              'net_div': z['div_%d' % i].astype(np.float32), 'net_ber': z['beryl_%d' % i].astype(np.float32)}
        for m in ('blind', 'planned'):
            if 'pa_div_%s_%d' % (m, i) in files:
                it[m] = {'pa': zb['pa_div_%s_%d' % (m, i)].astype(np.float32),
                         'pbi': zb['pb_idx_%s_%d' % (m, i)].astype(int),
                         'pbw': zb['pb_w_%s_%d' % (m, i)].astype(np.float32),
                         'line_div': zb['line_div_%s_%d' % (m, i)].astype(int),
                         'line_ber': zb['line_ber_%s_%d' % (m, i)].astype(int)}
        if 'plan_div_%d' % i in files:
            it['plan_div'] = zb['plan_div_%d' % i].astype(int)
            it['plan_ber'] = zb['plan_ber_%d' % i].astype(int)
        items.append(it)
    return items, prior


def calls(it, mode, kind, level, beta=0.0, tau=0.0, eps=1e-2, prior=None):
    """Per-bin class calls of one shank for one readout."""
    if level == 'div':
        net, pr = it['net_div'], prior['div']
    else:
        net, pr = it['net_ber'], prior['ber']
    if kind == 'net':
        return np.argmax(net - tau * pr[None, :], 1)
    if kind == 'plan':
        return it.get('plan_div') if level == 'div' else it.get('plan_ber')
    m = it.get(mode)
    if m is None:
        return None
    if kind == 'line':
        return m['line_div'] if level == 'div' else m['line_ber']
    if level == 'div':
        pa = m['pa']
    else:
        pa = np.zeros_like(net)
        np.put_along_axis(pa, m['pbi'], m['pbw'], 1)
    return np.argmax(net - tau * pr[None, :] + beta * np.log(pa + eps), 1)


def fused_probs(it, mode, beta, tau, eps, prior):
    """Division probabilities of the fused readout (softmax over the fused scores); None without the mode."""
    net, pr = it['net_div'], prior['div']
    m = it.get(mode)
    if m is None:
        return None
    sc = net - tau * pr[None, :] + beta * np.log(m['pa'] + eps)
    sc = sc - sc.max(1, keepdims=True)
    p = np.exp(sc)
    return p / p.sum(1, keepdims=True)


def confidence(items_by_split, mode, beta, tau, eps, thresholds=(0.5, 0.6, 0.7, 0.8, 0.9, 0.95)):
    """How often the fused call is right when its probability passes a threshold, and how many bins pass
    (selective prediction): overall and per division (the recall of a division among its confident bins)."""
    P, Y = [], []
    for items, prior in items_by_split:
        for it in items:
            p = fused_probs(it, mode, beta, tau, eps, prior)
            if p is None:
                continue
            ok = it['lab_div'] >= 0
            P.append(p[ok])
            Y.append(it['lab_div'][ok])
    if not P:
        return None
    P = np.concatenate(P)
    Y = np.concatenate(Y)
    call = P.argmax(1)
    conf = P.max(1)
    out = {'bins': int(len(Y)), 'thresholds': {}}
    for t in thresholds:
        k = conf >= t
        row = {'coverage': float(k.mean()), 'accuracy': float((call[k] == Y[k]).mean()) if k.any() else None,
               'per_division': {}}
        for d, n in enumerate(onto.DIV_NAMES):
            kd = Y == d
            if kd.sum() < 50:
                continue
            kk = kd & k
            row['per_division'][n] = {'coverage': float(kk.sum() / kd.sum()),
                                      'recall_confident': float((call[kk] == d).mean()) if kk.any() else None}
        out['thresholds'][str(t)] = row
    # reliability: accuracy within bands of confidence
    edges = np.array([0.0, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 1.0001])
    rel = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        k = (conf >= lo) & (conf < hi)
        if k.sum():
            rel.append({'lo': float(lo), 'hi': float(min(hi, 1.0)), 'bins': int(k.sum()),
                        'mean_conf': float(conf[k].mean()), 'accuracy': float((call[k] == Y[k]).mean())})
    out['reliability'] = rel
    return out


def tally(pairs, n_cls):
    """Confusion counts from (labels, calls) pairs. Unlabeled bins (-1) are skipped; a bin with no call (an atlas
    voxel under no class) counts as a miss, in the extra last column."""
    M = np.zeros((n_cls, n_cls + 1), np.int64)
    for lab, pred in pairs:
        ok = lab >= 0
        pr = np.where((pred >= 0) & (pred < n_cls), pred, n_cls)
        np.add.at(M, (lab[ok], pr[ok]), 1)
    return M


def per_class(M, names):
    out = {}
    for c, n in enumerate(names):
        tot = M[c].sum()
        called = M[:, c].sum()
        out[n] = {'bins': int(tot), 'recall': float(M[c, c] / tot) if tot else None,
                  'precision': float(M[c, c] / called) if called else None}
    return out


def verdict(pc):
    well = {r: pc[r]['recall'] for r in WELL}
    sparse = {r: pc[r]['recall'] for r in SPARSE}
    nw = sum(1 for v in well.values() if v is not None and v >= 0.80)
    ns = sum(1 for v in sparse.values() if v is not None and v >= 0.70)
    prog = np.mean([min(1.0, (pc[r]['recall'] or 0.0) / TARGET[r]) for r in WELL + SPARSE])
    return {'well_at_80': nw, 'sparse_at_70': ns, 'met': nw >= 3 and ns >= 4, 'progress': float(prog),
            'well': well, 'sparse': sparse}


def evaluate(items_by_split, mode, kind, level, beta=0.0, tau=0.0, eps=1e-2, family=None):
    names = onto.DIV_NAMES if level == 'div' else [onto.acronym(int(v)) for v in onto.beryl_classes()]
    pairs = []
    for items, prior in items_by_split:
        for it in items:
            if family and it['family'] != family:
                continue
            p = calls(it, mode, kind, level, beta, tau, eps, prior)
            if p is None:
                continue
            pairs.append((it['lab_div'] if level == 'div' else it['lab_ber'], np.asarray(p, int)))
    M = tally(pairs, len(names))
    tot = M.sum()
    res = {'bins': int(tot), 'accuracy': float(np.trace(M) / tot) if tot else None, 'per_class': per_class(M, names)}
    if level == 'div':
        res['verdict'] = verdict(res['per_class'])
    else:
        rec = [(n, v['recall'], v['bins']) for n, v in res['per_class'].items() if v['bins'] >= 200]
        res['beryl_regions_200_bins'] = len(rec)
        res['beryl_at_80'] = sum(1 for _, r, _ in rec if r >= 0.80)
        res['beryl_at_70'] = sum(1 for _, r, _ in rec if r >= 0.70)
        res['beryl_median_recall'] = float(np.median([r for _, r, _ in rec])) if rec else None
    return res


def fmt(res):
    if not res.get('bins'):
        return 'no bins (readout not available for this variant)'
    v = res['verdict']
    w = ' '.join('%s %.0f' % (r, 100 * (v['well'][r] or 0)) for r in WELL)
    s = ' '.join('%s %.0f' % (r, 100 * (v['sparse'][r] or 0)) for r in SPARSE)
    return 'acc %.1f | well %d/5 [%s] | sparse %d/7 [%s] | progress %.3f%s' % (
        100 * res['accuracy'], v['well_at_80'], w, v['sparse_at_70'], s, v['progress'], ' MET' if v['met'] else '')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', required=True)
    ap.add_argument('--splits', required=True)
    ap.add_argument('--variant', required=True)
    ap.add_argument('--tune', action='store_true')
    ap.add_argument('--set', action='append', default=[], help='mode:beta=..,tau=..,eps=.. for the fused readout')
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    splits = a.splits.split(',')
    srcs = None
    frame = None
    for sp in splits:
        m = json.load(open(os.path.join(cfg.RUNS, a.tag, sp, 'metrics.json')))
        srcs = [x for x in m['args']['sources'].split(',') if os.path.isdir(os.path.join(cfg.FEATS, x))]
        frame = m['args'].get('frame', 'published')
    shanks_all = D.load_all(srcs, frame=frame)
    data = [load_split(a.tag, sp, a.variant, shanks_all) for sp in splits]
    print('shanks scored:', sum(len(x[0]) for x in data), flush=True)
    out = {'tag': a.tag, 'splits': splits, 'variant': a.variant}
    if a.tune:
        grid = []
        for mode in ('planned', 'blind'):
            for beta, tau, eps in itertools.product([0, 0.25, 0.5, 1, 2, 4], [0, 0.25, 0.5, 0.75, 1.0],
                                                    [1e-3, 1e-2, 1e-1]):
                if beta == 0 and eps != 1e-2:
                    continue
                r = evaluate(data, mode, 'fused', 'div', beta, tau, eps)
                grid.append({'mode': mode, 'beta': beta, 'tau': tau, 'eps': eps, 'progress': r['verdict']['progress'],
                             'accuracy': r['accuracy'], 'well_at_80': r['verdict']['well_at_80'],
                             'sparse_at_70': r['verdict']['sparse_at_70']})
            best = max([g for g in grid if g['mode'] == mode], key=lambda g: (g['progress'], g['accuracy']))
            out['best_%s' % mode] = best
            print('best', mode, json.dumps(best), flush=True)
        out['grid'] = grid
    sets = {}
    for s in a.set:
        mode, kv = s.split(':')
        sets[mode] = {'beta': 1.0, 'tau': 0.0, 'eps': 1e-2, **{k: float(v) for k, v in (x.split('=') for x in kv.split(','))}}
    for mode in ('planned', 'blind'):
        if a.tune and mode not in sets:
            b = out['best_%s' % mode]
            sets[mode] = {'beta': b['beta'], 'tau': b['tau'], 'eps': b['eps']}
        st = sets.get(mode, {'beta': 1.0, 'tau': 0.0, 'eps': 1e-2})
        rows = {}
        for kind in ('net', 'line', 'plan', 'fused'):
            if kind == 'plan' and mode != 'planned':
                continue
            kw = dict(beta=st['beta'], tau=st['tau'], eps=st['eps']) if kind == 'fused' else \
                dict(tau=st['tau']) if kind == 'net' else {}
            r = evaluate(data, mode, kind, 'div', **kw)
            if not r['bins']:
                continue
            rows[kind] = r
            print('%-7s %-5s %s' % (mode, kind, fmt(r)), flush=True)
            if kind in ('net', 'fused'):
                for fam in ('ibl', 'allen', 'ucl'):
                    rf = evaluate(data, mode, kind, 'div', family=fam, **kw)
                    if rf['bins']:
                        rows['%s_%s' % (kind, fam)] = rf
                        print('        %-5s %s' % (fam, fmt(rf)), flush=True)
            rb = evaluate(data, mode, kind, 'beryl', **kw)
            rows[kind + '_beryl'] = {k: v for k, v in rb.items() if k != 'per_class'}
            rows[kind + '_beryl_per_class'] = {n: v for n, v in rb['per_class'].items() if v['bins'] >= 200}
            print('        beryl: acc %.1f, regions with >= 200 bins %d, at 80%% %d, at 70%% %d, median recall %.1f'
                  % (100 * rb['accuracy'], rb['beryl_regions_200_bins'], rb['beryl_at_80'], rb['beryl_at_70'],
                     100 * (rb['beryl_median_recall'] or 0)), flush=True)
        rows['settings'] = st
        cf = confidence(data, mode, st['beta'], st['tau'], st['eps'])
        if cf is not None:
            rows['confidence'] = cf
            print('        confidence: ' + ', '.join('p>=%s covers %.0f%% at %.1f%% right' % (
                t, 100 * r['coverage'], 100 * (r['accuracy'] or 0)) for t, r in cf['thresholds'].items()), flush=True)
        out[mode] = rows
    if a.out:
        cfg.atomic_json(os.path.join(cfg.RUNS, a.tag, 'regions_%s.json' % a.out), out)


if __name__ == '__main__':
    main()
