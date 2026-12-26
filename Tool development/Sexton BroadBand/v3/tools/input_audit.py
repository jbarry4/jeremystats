# -*- coding: utf-8 -*-
"""Input audit: are a source's model inputs inside the range the training sources span? (A data check, not a
score: it reads inputs only, never a model's output, so it can look at sources nothing may be tuned on.)

    python -I tools/input_audit.py --run <run> [--sources pten_baselines] [--per-source 40] [--windows 4]
                                   [--out <file>]

Builds the exact arrays the model is given (data.make_sample, evaluation view) for up to --per-source units of
every source in the run's units.json and for the audited sources, and compares, per input:
  meta    the six meta values (LFP present, fast band present, LFP band, log amplitude, family, pitch);
  fast    the two fast-band envelopes after log1p (median and 95th percentile per row);
  feat    every summary feature after the run's normalisation (median per unit, share present), and whether
          the unit's feature names match the normalisation's (a mismatch zeroes every feature);
  lfp     the per-row spread of the scaled LFP and the share of zero rows.
A value is flagged when the audited source's median lies outside the 1st-99th percentile of the training
sources' unit medians, or a feature present in training is missing there (or the reverse).
On 2026-12-14 this kind of check would have caught the PTEN meta value 24 (raw 30 kHz Nyquist) at once.
"""
import argparse
import json
import os
import sys
from collections import defaultdict

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg, data as D, runload  # noqa: E402

META = ('has_lfp', 'has_fast', 'lfp_band', 'log_amp', 'family', 'pitch')


def unit_stats(u, norm, n_feat, windows, rng):
    nw = u.lfp.shape[0] if u.lfp is not None else (u.fast.shape[0] if u.fast is not None else 0)
    if not nw:
        return None
    wins = np.unique(np.linspace(0, nw - 1, min(windows, nw)).round().astype(int))
    meta, fast_med, fast_p95, feat, fmask, lfp_sd, lfp_zero = [], [], [], [], [], [], []
    for w in wins:
        s = D.make_sample(u, int(w), rng, train=False, n_feat=n_feat, norm=norm, views=False, r_max=len(u.depth))
        meta.append(s['meta'][:6])
        if s['meta'][1] > 0:
            fast_med.append(np.median(s['fast'], axis=(0, 2)))
            fast_p95.append(np.percentile(s['fast'], 95, axis=(0, 2)))
        if n_feat:
            feat.append(np.where(s['fmask'] > 0, s['feat'], np.nan))
            fmask.append(s['fmask'].mean(0))
        if s['meta'][0] > 0:
            sd = s['lfp'].std(axis=1)
            lfp_sd.append(np.median(sd[sd > 0]) if (sd > 0).any() else 0.0)
            lfp_zero.append(float(np.mean(sd == 0)))
    out = {'meta': np.median(np.array(meta), 0)}
    if fast_med:
        out['fast_med'] = np.median(np.array(fast_med), 0)
        out['fast_p95'] = np.median(np.array(fast_p95), 0)
    if feat:
        F = np.concatenate(feat, 0)
        with np.errstate(all='ignore'):
            out['feat_med'] = np.nanmedian(F, 0)
        out['feat_present'] = np.mean(np.array(fmask), 0)
    if lfp_sd:
        out['lfp_sd'] = float(np.median(lfp_sd))
        out['lfp_zero'] = float(np.mean(lfp_zero))
    out['names_match'] = bool(norm is None or u.feat is None or u.feat_names == norm.names)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--run', required=True)
    ap.add_argument('--sources', default='pten_baselines')
    ap.add_argument('--per-source', type=int, default=40)
    ap.add_argument('--windows', type=int, default=4)
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    R_ = runload.load(a.run, 'best.pt')
    norm, n_feat, rdir = R_['norm'], R_['n_feat'], R_['rdir']
    audited = [x for x in a.sources.split(',') if x]
    keys = set(json.load(open(os.path.join(rdir, 'units.json')))['all'])
    index = D.build_index(include_never=True)
    trained = runload.trained_families(a.run, index)
    rng = np.random.default_rng(0)
    by_src = defaultdict(list)
    for r in index:
        if r['source'] in audited or ('%s/%s' % (r['source'], r['unit']) in keys and not r.get('pretrain_only')):
            by_src[r['source']].append(r)
    stats = defaultdict(list)
    for src, rr in sorted(by_src.items()):
        pick = [rr[i] for i in rng.permutation(len(rr))[:a.per_source]]
        for r in pick:
            purpose = 'score' if src in audited else 'train'
            if src in audited:
                r = dict(r, family=runload.family_for(r['family'], trained))  # as predict_pten reads it
            try:
                u = D.Unit(r, purpose=purpose)
                s = unit_stats(u, norm, n_feat, a.windows, rng)
            except D.ExcludedRecording:
                continue
            if s is not None:
                stats[src].append(s)
        print('%-22s %d units' % (src, len(stats[src])), flush=True)
    train_srcs = [s for s in stats if s not in audited]
    flags = []

    def pool(key, idx=None):
        v = [x[key] if idx is None else x[key][idx] for s in train_srcs for x in stats[s] if key in x]
        return np.array(v, float)

    report = {'run': a.run, 'audited': audited, 'train_sources': train_srcs, 'checks': {}}
    for src in audited:
        rows = []
        xs = stats.get(src, [])
        if not xs:
            continue
        mm = [x['names_match'] for x in xs]
        if not all(mm):
            flags.append((src, 'feature names', 'differ from the normalisation in %d of %d units: every summary '
                          'feature reads as missing' % (len(mm) - sum(mm), len(mm))))
        for i, nm in enumerate(META):
            tv = pool('meta', i)
            v = float(np.median([x['meta'][i] for x in xs]))
            lo, hi = np.percentile(tv, [1, 99])
            rows.append(('meta', nm, v, float(lo), float(hi)))
        for key, lab in (('fast_med', 'fast median'), ('fast_p95', 'fast 95th')):
            have = [x for x in xs if key in x]
            tv = pool(key) if any(key in x for s in train_srcs for x in stats[s]) else np.zeros((0, 2))
            if have and len(tv):
                for j, band in enumerate(('300-600 Hz', '600-6000 Hz')):
                    v = float(np.median([x[key][j] for x in have]))
                    lo, hi = np.percentile(tv[:, j], [1, 99])
                    rows.append(('fast', '%s %s' % (lab, band), v, float(lo), float(hi)))
        for key in ('lfp_sd', 'lfp_zero'):
            have = [x[key] for x in xs if key in x]
            tv = pool(key)
            if have and len(tv):
                lo, hi = np.percentile(tv, [1, 99])
                rows.append(('lfp', key, float(np.median(have)), float(lo), float(hi)))
        if n_feat and any('feat_med' in x for x in xs):
            TM = np.array([x['feat_med'] for s in train_srcs for x in stats[s] if 'feat_med' in x], float)
            TP = np.array([x['feat_present'] for s in train_srcs for x in stats[s] if 'feat_present' in x], float)
            AM = np.array([x['feat_med'] for x in xs if 'feat_med' in x], float)
            AP = np.array([x['feat_present'] for x in xs if 'feat_present' in x], float)
            for j, nm in enumerate(norm.names):
                tp, apr = float(np.mean(TP[:, j])), float(np.mean(AP[:, j]))
                with np.errstate(all='ignore'):
                    v = float(np.nanmedian(AM[:, j])) if np.isfinite(AM[:, j]).any() else float('nan')
                    tvals = TM[:, j][np.isfinite(TM[:, j])]
                lo, hi = (np.percentile(tvals, [1, 99]) if len(tvals) else (np.nan, np.nan))
                rows.append(('feat', nm, v, float(lo), float(hi)))
                if tp > 0.5 and apr < 0.1:
                    flags.append((src, 'feature ' + nm, 'present in %.0f%% of training rows, %.0f%% here' % (100 * tp, 100 * apr)))
                elif tp < 0.1 and apr > 0.5:
                    flags.append((src, 'feature ' + nm, 'present here (%.0f%%) but almost never in training (%.0f%%)' % (100 * apr, 100 * tp)))
        for kind, nm, v, lo, hi in rows:
            if np.isfinite(v) and np.isfinite(lo) and (v < lo - 1e-6 or v > hi + 1e-6):
                flags.append((src, '%s %s' % (kind, nm), '%.3g outside the training 1st-99th percentile %.3g to %.3g' % (v, lo, hi)))
        report['checks'][src] = [{'kind': k, 'input': n, 'value': v, 'train_p01': lo, 'train_p99': hi}
                                 for k, n, v, lo, hi in rows]
    report['flags'] = [{'source': s, 'input': i, 'note': n} for s, i, n in flags]
    out = a.out or os.path.join(rdir, 'input_audit.json')
    json.dump(report, open(out, 'w'), indent=1, default=float)
    print('\n%d flags' % len(flags))
    for s, i, n in flags:
        print('  %-16s %-34s %s' % (s, i, n))
    for src in audited:
        for c in report['checks'].get(src, []):
            if c['kind'] in ('meta', 'fast', 'lfp'):
                print('  %-16s %-5s %-24s %8.3f   training %8.3f to %8.3f' % (src, c['kind'], c['input'], c['value'],
                                                                           c['train_p01'], c['train_p99']))
    print('wrote', out)


if __name__ == '__main__':
    main()
