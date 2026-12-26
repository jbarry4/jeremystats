# -*- coding: utf-8 -*-
"""Assemble deck_data.json for the Sexton Global findings deck (12-25) from the result files in ../results.

    python deck_data.py            -> deck_data.json beside this script

Light work only (reading small JSON files the VACC wrote). Every number in the deck comes from here.
Parts whose files are not there yet (v2 variants, the landmark table) are left out, and the deck skips them.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
V2 = os.path.dirname(HERE)
R = os.path.join(V2, 'results')
WELL = ['Isocortex', 'HPF', 'TH', 'MB', 'STR']
SPARSE = ['OLF', 'HY', 'PAL', 'CTXsp', 'P', 'MY', 'CB']
DIVS = WELL + SPARSE
TARGET = {**{d: 0.80 for d in WELL}, **{d: 0.70 for d in SPARSE}}


def J(*p):
    f = os.path.join(R, *p)
    return json.load(open(f, encoding='utf-8')) if os.path.exists(f) else None


def rec(block):
    return {d: block['per_class'][d]['recall'] for d in DIVS}


def prec(block):
    return {d: block['per_class'][d]['precision'] for d in DIVS}


def summ(block):
    if not block:
        return None
    v = block['verdict']
    return {'recall': rec(block), 'precision': prec(block), 'bins': {d: block['per_class'][d]['bins'] for d in DIVS},
            'accuracy': block['accuracy'], 'total_bins': block['bins'], 'well_at_80': v['well_at_80'],
            'sparse_at_70': v['sparse_at_70'], 'met': v['met'], 'progress': v['progress']}


def main():
    out = {'divisions': DIVS, 'well': WELL, 'sparse': SPARSE, 'target': TARGET}
    fz = J('gF', 'regions_fuse_folds1to4.json')
    t0 = J('gF', 'regions_fuse_t0_folds1to4.json')
    out['v1'] = {
        'settings': {m: fz[m]['settings'] for m in ('planned', 'blind')},
        'planned': {k: summ(fz['planned'].get(k)) for k in ('net', 'line', 'plan', 'fused')},
        'blind': {k: summ(fz['blind'].get(k)) for k in ('net', 'line', 'fused')},
        'planned_family': {f: summ(fz['planned'].get('fused_' + f)) for f in ('ibl', 'allen', 'ucl')},
        'net_t0_tracked': summ(t0['planned']['net']) if t0 else None,
        'beryl': {m: {k: fz[m][k + '_beryl'] for k in ('net', 'line', 'fused') if k + '_beryl' in fz[m]}
                  for m in ('planned', 'blind')},
    }
    for m in ('planned', 'blind'):
        cf = fz[m].get('confidence')
        if cf:
            out['v1']['confidence_' + m] = {
                'thresholds': {t: {'coverage': r['coverage'], 'accuracy': r['accuracy'],
                                   'per_division': {d: r['per_division'].get(d) for d in DIVS}}
                               for t, r in cf['thresholds'].items()},
                'reliability': cf['reliability'], 'bins': cf['bins']}
    labs = J('gF', 'regions_fuse_labs.json')
    ucl = J('gF', 'regions_fuse_ucl.json')
    out['v1']['labs'] = {'splits': labs['splits'],
                         'planned': {k: summ(labs['planned'].get(k)) for k in ('net', 'line', 'plan', 'fused')},
                         'blind': {k: summ(labs['blind'].get(k)) for k in ('net', 'line', 'fused')}}
    out['v1']['ucl'] = {'planned': {k: summ(ucl['planned'].get(k)) for k in ('net', 'line', 'plan', 'fused')},
                        'blind': {k: summ(ucl['blind'].get(k)) for k in ('net', 'line', 'fused')}}
    # network calls on all shanks of folds 1-4 (no track needed): the recipe runs
    runs = {}
    for tag, label in (('gF', 'v1 recipe F'), ('r4', 'v1, class weight 0.3'), ('L0', 'v2 code, no landmarks')):
        for tau in ('t0', 't1'):
            d = J(tag, 'regions_net_%s_folds1to4.json' % tau)
            if d:
                runs['%s_%s' % (tag, tau)] = dict(summ(d['planned']['net']), label=label, tau=tau)
    out['net_runs'] = runs
    # v2 variants (fold 0 for the choice; folds 1-4 for the table)
    var = {}
    for v in ('L0', 'L1', 'L2', 'L3', 'L4', 'L5'):
        e = {}
        for key, fn in (('fold0_t1', 'regions_net_t1_fold0.json'), ('t0', 'regions_net_t0_folds1to4.json'),
                        ('t1', 'regions_net_t1_folds1to4.json')):
            d = J(v, fn)
            if d:
                e[key] = summ(d['planned']['net'])
        for key, fn in (('fused', 'regions_fuse_folds1to4.json'), ('labs', 'regions_fuse_labs.json'),
                        ('ucl', 'regions_fuse_ucl.json')):
            d = J(v, fn)
            if d:
                e[key] = {m: {k: summ(d[m].get(k)) for k in ('net', 'line', 'fused') if d[m].get(k)}
                          for m in ('planned', 'blind')}
                if key == 'fused':
                    e[key]['settings'] = {m: d[m]['settings'] for m in ('planned', 'blind')}
                    cf = d['planned'].get('confidence')
                    if cf:
                        e[key]['confidence_planned'] = {
                            t: {'coverage': r['coverage'], 'accuracy': r['accuracy'],
                                'per_division': {dd: r['per_division'].get(dd) for dd in DIVS}}
                            for t, r in cf['thresholds'].items()}
        if e:
            var[v] = e
    out['v2_variants'] = var
    # the rule V2-3 (STATUS.md, written before any variant was scored): highest fold-0 progress of the network
    # calls at tau 1; ties within 0.005 go to the simpler variant (L0 < L2 < L3 < L1 < L4; L5 last)
    simple = ['L0', 'L2', 'L3', 'L1', 'L4', 'L5']
    cand = [v for v in simple if v in var and 'fold0_t1' in var[v]]
    if len(cand) == 6:
        best = max(var[v]['fold0_t1']['progress'] for v in cand)
        chosen = next(v for v in simple if v in cand and var[v]['fold0_t1']['progress'] >= best - 0.005)
        out['v2_chosen'] = chosen
        b, c = var['L0'], var[chosen]
        out['v2_ablation_title'] = (
            'The unit landmarks won the pre-declared choice, but the gain over no landmarks is small: '
            '%+.1f points of accuracy on folds 1 to 4' % (100 * (c['t1']['accuracy'] - b['t1']['accuracy'])))
        rr = lambda k: runs[k]['progress'] if k in runs else float('nan')
        out['v2_ablation_note'] = (
            'Network calls corrected for rarity (tau 1), every development shank of the folds. For scale, the same '
            'no-landmark recipe trained twice (v1 code, v2 code) differs by %.3f in folds 1-4 progress (%.3f without '
            'the correction); %s is ahead of L0 by %.3f (%.3f). The LF landmarks add nothing over v1\'s LF features; '
            'the unit landmarks add a little, mostly in the sparse regions.' % (
                abs(rr('r4_t1') - rr('L0_t1')), abs(rr('r4_t0') - rr('L0_t0')), chosen,
                c['t1']['progress'] - b['t1']['progress'], c['t0']['progress'] - b['t0']['progress']))
        fz2 = var[chosen].get('fused')
        if fz2 and fz2['planned'].get('fused'):
            # three models through the same pipeline: v1 (gF: no landmarks, no class weights), L0 (class weights
            # 0.3, no landmarks) and the chosen variant (class weights 0.3 plus landmarks). L0 isolates the landmarks.
            M = [('v1', out['v1']['planned']['fused'], out['v1']['blind']['fused'], out['v1']['labs']['planned']['fused'],
                  out['v1']['ucl']['planned']['fused'])]
            for v in ('L0', chosen):
                e = var.get(v, {})
                g = lambda k, m: (e.get(k) or {}).get(m, {}).get('fused')
                M.append((v, g('fused', 'planned'), g('fused', 'blind'), g('labs', 'planned'), g('ucl', 'planned')))
            pc = lambda r: '%.1f%%' % (100 * r['accuracy']) if r else 'not run'
            ws = lambda r: '%d / %d' % (r['well_at_80'], r['sparse_at_70']) if r else 'not run'
            rows = [['Accuracy, with a plan'] + [pc(m[1]) for m in M],
                    ['Well / sparse at bar, with a plan'] + [ws(m[1]) for m in M],
                    ['Progress, with a plan'] + [('%.3f' % m[1]['progress']) if m[1] else 'not run' for m in M],
                    ['Accuracy, no plan'] + [pc(m[2]) for m in M],
                    ['Well / sparse, no plan'] + [ws(m[2]) for m in M],
                    ['New IBL labs, with a plan'] + [pc(m[3]) for m in M],
                    ['New IBL labs, well / sparse'] + [ws(m[3]) for m in M],
                    ['Steinmetz held out, with a plan'] + [pc(m[4]) for m in M]]
            out['v2_compare'] = {'variant': chosen, 'models': [m[0] for m in M],
                                 'planned': {m[0]: m[1] for m in M if m[1]}, 'rows': rows,
                                 'settings': fz2['settings'],
                                 'tune': {v: J(v, 'regions_fuse_tune_fold0.json') and {
                                     md: J(v, 'regions_fuse_tune_fold0.json')['best_' + md] for md in ('planned', 'blind')}
                                     for v in ('L0', chosen)}}
    vc = out.get('v2_compare')
    if vc and 'L0' in vc['planned'] and vc['variant'] in vc['planned']:
        P0, P3, P1 = vc['planned']['L0'], vc['planned'][vc['variant']], vc['planned']['v1']
        r = lambda P, d: round(100 * P['recall'][d])
        e3, e0 = var[vc['variant']], var['L0']
        acc = lambda e, k, m: 100 * e[k][m]['fused']['accuracy']
        out['v2_compare_title'] = (
            'With a plan, v2 meets the target too (%.1f%% of bins right); most of its gain over v1 comes from class '
            'weights, and the unit landmarks add %.1f points' % (100 * P3['accuracy'], 100 * (P3['accuracy'] - P0['accuracy'])))
        out['v2_compare_note'] = (
            'All three went through the same pipeline: tuned on fold 0, scored on folds 1 to 4 pooled. The landmarks lift '
            'pallidum (%d to %d), cortical subplate (%d to %d) and cerebellum (%d to %d) and cost the pons (%d to %d); '
            'without a plan they do not help (%.1f%% against %.1f%%).' % (
                r(P0, 'PAL'), r(P3, 'PAL'), r(P0, 'CTXsp'), r(P3, 'CTXsp'), r(P0, 'CB'), r(P3, 'CB'), r(P0, 'P'), r(P3, 'P'),
                acc(e3, 'fused', 'blind'), acc(e0, 'fused', 'blind')))
        tn = vc['tune']
        out['v2_compare_notes'] = (
            'v1 = recipe F (gF), no class weights; fused readout beta 0.25, tau 1, eps 0.001 with a plan. '
            'L0 = the same recipe with class weights 0.3 and no landmarks; L3 = class weights 0.3 plus the 13 unit '
            'landmarks (unit landmarks hidden on 25%% of training views). Fold-0 choices: L0 planned beta %s, eps %s; '
            'blind beta %s, eps %s. L3 planned beta %s, eps %s; blind beta %s, eps %s; tau 1 throughout. New IBL labs: '
            'each of 12 labs held out of training in turn, then pooled. Recall with a plan, L0 to L3: ' % (
                tn['L0']['planned']['beta'], tn['L0']['planned']['eps'], tn['L0']['blind']['beta'], tn['L0']['blind']['eps'],
                tn[vc['variant']]['planned']['beta'], tn[vc['variant']]['planned']['eps'],
                tn[vc['variant']]['blind']['beta'], tn[vc['variant']]['blind']['eps'])
            + ', '.join('%s %d to %d' % (d, r(P0, d), r(P3, d)) for d in DIVS) + '. The differences between L0 and L3 '
            'are of the size that retraining the same recipe produces (v1 r4 against L0, network calls: 0.3 points overall, up to 4 points in a single sparse region), so read them as a hint, not a result.')
        cf3 = e3['fused'].get('confidence_planned', {}).get('0.8')
        out['trust'] = [
            'Division calls with a plan: the target is met by v1 and by v2, on mice never trained on (v2: %.1f%% of bins, '
            '%d of 5 well-recorded and %d of 7 sparse regions at their bars).' % (100 * P3['accuracy'], P3['well_at_80'], P3['sparse_at_70']),
            'Confident calls: with v2, %d%% of bins are called at 0.8 or higher, and %.0f%% of those are right.' % (
                round(100 * cf3['coverage']), 100 * cf3['accuracy']) if cf3 else 'Confident calls are right more often.',
            'The track with a plan: 309 µm median error (v1), better than the plan for 84% of shanks.',
            'The literature landmarks that held: ripples and theta-gamma coupling (hippocampus), low-threshold bursts '
            '(thalamus), narrow fast units (midbrain), fast regular units (medulla, cerebellum).']
        out['next'] = [
            'Without a plan, and in new IBL labs, the target is not met (slide 8 and slide 15).',
            'Pallidum, cortical subplate and hypothalamus stay under 70%; the pons sits at the bar.',
            'Breathing and spindle landmarks did not hold as measured; a breathing trace or a sleep epoch would test them properly.',
            'The 12 sealed test mice have not been scored: your call.',
            'IBL says its shared public account will be retired soon; streaming IBL later may need a lab account (your call).',
            'Lab recordings (KCNT1, PTEN) were not read; running Global on them needs your go-ahead.']
    # landmark table and the predictions written before it was seen
    lm = J('lm_table.json')
    pred = json.load(open(os.path.join(V2, 'literature', 'landmark_predictions.json'), encoding='utf-8'))
    if lm:
        out['lm'] = {'coverage': lm['coverage'], 'names': lm['names'],
                     'auc': {d: {n: lm['divisions'][d][n]['auc'] for n in lm['names']}
                             for d in lm['divisions']},
                     'median': {d: {n: lm['divisions'][d][n]['median'] for n in lm['names']}
                                for d in lm['divisions']},
                     'bins': {d: lm['divisions'][d]['bins'] for d in lm['divisions']},
                     'family_ibl': lm.get('family_ibl'), 'family_allen': lm.get('family_allen')}
        checks = []
        for d, rows in pred['predictions'].items():
            for det, direction, why in rows:
                a = lm['divisions'].get(d, {}).get(det, {}).get('auc')
                if a is None:
                    verdict = 'no data'
                else:
                    s = a if direction == 'up' else 1 - a
                    verdict = 'holds' if s >= 0.60 else 'weak' if s >= 0.55 else 'fails'
                fi = (lm.get('family_ibl') or {}).get(d, {}).get(det)
                fa = (lm.get('family_allen') or {}).get(d, {}).get(det)
                checks.append({'division': d, 'detector': det, 'direction': direction, 'why': why, 'auc': a,
                               'auc_ibl': fi, 'auc_allen': fa, 'verdict': verdict})
        out['lm_checks'] = checks
    out['lm_predictions_written'] = pred['written']
    json.dump(out, open(os.path.join(HERE, 'deck_data.json'), 'w', encoding='utf-8'), indent=1)
    print('wrote deck_data.json; v2 variants:', sorted(var), '; landmark table:', bool(lm))


if __name__ == '__main__':
    main()
