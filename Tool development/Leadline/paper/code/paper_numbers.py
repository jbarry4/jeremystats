# -*- coding: utf-8 -*-
"""Every number the Leadline paper quotes, read from the result files (never typed by hand).

    python paper_numbers.py      prints the table; build_paper.py imports N (not numbers.py: that name hides the
                                 standard library module numpy needs)

A value whose file is not there yet is the string 'PENDING', so a draft built early shows the gap plainly.
"""
import json
import os

PAPER = r'E:\Sexton Data\Leadline\paper'
REG = os.path.join(os.path.dirname(__file__), '..', '..', 'review', 'results')
LABRES = os.path.join(os.path.dirname(__file__), '..', '..', '..', 'Sexton Global', 'v2', 'lab', 'results')
PENDING = 'PENDING'
# the Brain model the package ships: L3, or L3s (L3 retrained on short and sparse views, review round 3) if it is
# adopted by the rule fixed before its results (not worse on full shanks in folds 1-4, the IBL labs and UCL; better
# on short or sparse views). Its sg.paper stats file is stats_<tag>.json (stats.json for L3).
RELEASE = os.environ.get('LEADLINE_RELEASE', 'L3')


def _load(path):
    if not os.path.exists(path):
        return None
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def pct(x, d=1):
    return PENDING if x is None else ('%.' + str(d) + 'f') % (100.0 * x)


def ci(lo_hi, d=1):
    if not lo_hi:
        return PENDING
    return '%s-%s' % (pct(lo_hi[0], d), pct(lo_hi[1], d))


def um(x):
    return PENDING if x is None else '%d' % round(x)


DIV_NAMES = {'Isocortex': 'isocortex', 'OLF': 'olfactory areas', 'HPF': 'hippocampal formation',
             'CTXsp': 'cortical subplate', 'STR': 'striatum', 'PAL': 'pallidum', 'TH': 'thalamus',
             'HY': 'hypothalamus', 'MB': 'midbrain', 'P': 'pons', 'MY': 'medulla', 'CB': 'cerebellum'}


def collect():
    N = {}
    N['release'] = RELEASE
    st = _load(os.path.join(PAPER, 'stats.json' if RELEASE == 'L3' else 'stats_%s.json' % RELEASE))
    if st:
        for sp in ('folds1to4', 'labs', 'ucl'):
            f = st['splits'][sp]
            for mode in ('planned', 'blind'):
                for kind in ('net', 'line', 'plan', 'fused'):
                    k = '%s_%s' % (mode, kind)
                    if k not in f:
                        continue
                    N['%s.%s' % (sp, k)] = pct(f[k]['accuracy'])
                    N['%s.%s.ci' % (sp, k)] = ci(f[k].get('accuracy_ci'))
                    N['%s.%s.macro' % (sp, k)] = pct(f[k].get('macro_recall_12'))
                    N['%s.%s.mice' % (sp, k)] = str(f[k].get('n_mice', PENDING))
                    pm = f[k].get('per_mouse_accuracy') or {}
                    if pm:
                        N['%s.%s.mouse_median' % (sp, k)] = pct(pm.get('median'))
                        N['%s.%s.mouse_iqr' % (sp, k)] = '%s-%s' % (pct(pm.get('q25')), pct(pm.get('q75')))
                    for src, v in (f.get(k + '_by_source') or {}).items():
                        N['%s.%s.src.%s' % (sp, k, src)] = pct(v['accuracy'])
                    for div, v in (f[k].get('recall') or {}).items():
                        N['%s.%s.recall.%s' % (sp, k, div)] = pct(v)
                cal = f.get(mode + '_calibration')
                if cal:
                    N['%s.%s.ece_raw' % (sp, mode)] = '%.3f' % cal['raw']['ece']
                    N['%s.%s.ece_scaled' % (sp, mode)] = '%.3f' % cal['scaled']['ece']
                    N['%s.%s.T' % (sp, mode)] = '%g' % cal['scaled']['T']
                nov = f.get(mode + '_novelty')
                if nov:
                    N['%s.%s.novelty_median' % (sp, mode)] = um(nov['median_novelty_um'])
                    for b in nov['bins']:
                        N['%s.%s.novelty.%d' % (sp, mode, b['lo_um'])] = pct(b['accuracy'])
                        N['%s.%s.novelty_n.%d' % (sp, mode, b['lo_um'])] = str(b['shanks'])
                nb = f.get(mode + '_near_boundary')
                if nb:
                    N['%s.%s.wrong_bins' % (sp, mode)] = '{:,}'.format(nb['wrong_bins'])
                    for w in (40, 80, 120, 200):
                        N['%s.%s.near%d' % (sp, mode, w)] = pct(nb['within_%d_um' % w], 0)
                    N['%s.%s.absent' % (sp, mode)] = pct(nb['called_class_absent_from_shank'], 0)
            tr = f.get('tracks') or {}
            for mode in ('planned', 'plan_only', 'blind'):
                t = tr.get(mode)
                if not t:
                    continue
                for k in ('tip_um', 'mean_bin_um'):
                    v = t.get(k)
                    if isinstance(v, dict):
                        N['%s.track.%s.%s' % (sp, mode, k)] = um(v.get('median'))
                        if 'q25' in v:
                            N['%s.track.%s.%s.iqr' % (sp, mode, k)] = '%s-%s' % (um(v['q25']), um(v['q75']))
                    elif v is not None:
                        N['%s.track.%s.%s' % (sp, mode, k)] = um(v)
                a = t.get('angle_deg')
                if isinstance(a, dict):
                    N['%s.track.%s.angle' % (sp, mode)] = '%.1f' % a.get('median')
                elif a is not None:
                    N['%s.track.%s.angle' % (sp, mode)] = '%.1f' % a
            if 'planned_beats_plan_share' in tr:
                N['%s.track.beats_plan' % sp] = pct(tr['planned_beats_plan_share'], 0)
            if 'blind_tip_over_1mm_share' in tr:
                N['%s.track.blind_over_1mm' % sp] = pct(tr['blind_tip_over_1mm_share'], 0)
    g = _load(os.path.join(PAPER, 'gbm.json'))
    if g:
        for k, v in g['pooled'].items():
            N['gbm.%s' % k] = pct(v['accuracy'])
            N['gbm.%s.macro' % k] = pct(v['macro_recall_12'])
        N['gbm.features'] = str(g.get('features'))
    lk = _load(os.path.join(PAPER, 'leak.json'))
    if lk:
        N['leak.json'] = lk
    cov = _load(os.path.join(PAPER, 'coverage.json'))
    if cov:
        N['coverage.n_shanks'] = '{:,}'.format(cov['n_shanks'])
        N['coverage.n_mice'] = str(cov['n_mice'])
        N['coverage.span_median'] = um(cov['span_um']['median'])
    for tag, fn in (('L3', 'emulate_L3_v3.json'), ('L3', 'emulate_L3_v2.json'), ('L3s', 'emulate_L3s_v2.json'),
                    ('L3s', 'emulate_L3s.json')):
        # the newest file of a tag wins (setdefault below keeps the first one found)
        e = _load(os.path.join(PAPER, fn))
        if not e:
            continue
        for k, v in e['pooled'].items():
            N.setdefault('emu.%s.%s' % (tag, k), pct(v['accuracy']))
            N.setdefault('emu.%s.%s.macro' % (tag, k), pct(v['macro_recall_12']))
    pl = _load(os.path.join(PAPER, 'plans.json' if RELEASE == 'L3' else 'plans_%s.json' % RELEASE))
    if pl:
        for v, r in pl.get('variants', {}).items():
            if isinstance(r, dict) and 'fused' in r:
                N['plans.%s.fused' % v] = pct(r['fused'].get('accuracy'))
            if isinstance(r, dict) and 'plan' in r:
                N['plans.%s.plan' % v] = pct(r['plan'].get('accuracy'))
            if isinstance(r, dict) and 'tracks' in r:
                N['plans.%s.tip' % v] = um(r['tracks']['tip_um']['median'])
    # the released network under one name, whichever it is
    for k in list(N):
        if k.startswith('emu.%s.' % RELEASE):
            N['emu.rel.' + k[len('emu.%s.' % RELEASE):]] = N[k]
    N['net.tau0'] = N.get('emu.rel.full', PENDING)
    N['net.tau0.macro'] = N.get('emu.rel.full.macro', PENDING)
    N['net.tau1'] = N.get('folds1to4.planned_net', PENDING)
    # per-division recall of the fused call with a plan (held-out mice): the floor and the best six
    if st:
        rc = st['splits']['folds1to4']['planned_fused'].get('recall') or {}
        twelve = [d for d in DIV_NAMES if d in rc]
        if twelve:
            N['folds1to4.recall_min12'] = '%d' % int(min(rc[d] for d in twelve) * 100)
            top = sorted(twelve, key=lambda d: -rc[d])[:6]
            N['folds1to4.recall_top6_names'] = ', '.join(DIV_NAMES[d] for d in top[:-1]) + ' and ' + DIV_NAMES[top[-1]]
            N['folds1to4.recall_top6_range'] = '%d to %d' % (round(min(rc[d] for d in top) * 100),
                                                            round(max(rc[d] for d in top) * 100))
    rg = _load(os.path.join(REG, 'regression.json'))
    if rg:
        N['regression'] = rg
    tm = _load(os.path.join(PAPER, 'timing.json'))
    if tm:
        N['timing.median_s'] = str(tm['median_s'])
        N['timing.range_s'] = '%d-%d' % (tm['min_s'], tm['max_s'])
    lead = 'lab_compare_leadline.json' if RELEASE == 'L3' else 'lab_compare_leadline_%s.json' % RELEASE
    for name, tag in ((lead, 'lab.leadline'), ('lab_compare_%s_pspl.json' % RELEASE, 'lab.research')):
        lc = _load(os.path.join(LABRES, name))
        if lc:
            for grp, row in lc['table'].items():
                for k, v in row.items():
                    if isinstance(v, float):
                        N['%s.%s.%s' % (tag, grp, k)] = pct(v, 0)
                    else:
                        N['%s.%s.%s' % (tag, grp, k)] = str(v)
    if rg:
        for k in ('division_agree', 'region_agree', 'layer_agree', 'fused_changed'):
            v = rg.get(k) or {}
            if v.get('mean') is not None:
                N['reg.%s.mean' % k] = pct(v['mean'])
                N['reg.%s.min' % k] = pct(v['min'])
                N['reg.%s.n' % k] = str(v['n'])
        for k in ('p_division_maxdiff',):
            v = rg.get(k) or {}
            if v.get('mean') is not None:
                N['reg.%s.max' % k] = '%.3f' % v['max'] if 'max' in v else '%.3f' % v['median']
        t = rg.get('planned_tip_diff_um') or {}
        if t.get('median') is not None:
            N['reg.tip_diff.median'] = um(t['median'])
        for k in ('division_agree_no_gaps', 'division_agree_with_gaps'):
            v = rg.get(k) or {}
            if v.get('n'):
                N['reg.%s.n' % k] = str(v['n'])
                N['reg.%s.mean' % k] = pct(v['mean'])
                N['reg.%s.min' % k] = pct(v['min'])
        v = rg.get('p_division_maxdiff_no_gaps') or {}
        if v.get('max') is not None:
            N['reg.p_maxdiff_no_gaps'] = '%.4f' % v['max']
        N['reg.recordings_with_gaps'] = str(rg.get('recordings_with_gaps'))
        N['reg.placement_same'] = str(rg.get('placement_same'))
        N['reg.placement_n'] = str(rg.get('placement_n'))
        N['reg.n'] = str(rg.get('n_recordings'))
    return N


N = collect()

if __name__ == '__main__':
    for k in sorted(N):
        if isinstance(N[k], (dict, list)):
            print(k, '(table)')
        else:
            print(k, N[k])
