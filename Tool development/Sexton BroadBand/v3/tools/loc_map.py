# -*- coding: utf-8 -*-
"""Where Sexton thinks the probe sat, for any saved Localizer localization: the PTEN map's picture (tools/pten_map.py:
the most likely probe as a clean dark-blue line, every other position that also fits as a blue haze, 50% and 90%
outlines, on a coronal and a sagittal atlas section) drawn from the Localizer's own per-contact layer probabilities.
Added 2026-12-18 for the Miss check v2 deck (the user: "add a cross section ... make the probe a clean line with a
confidence blue shade around it").

    python -I tools/loc_map.py <list.json> <out_dir> [--keys k1,k2]

list.json: entries with key, name, loc_id (a folder in Sexton Localizer/localizations), lab_bad (CSC numbers).
Writes <out_dir>/<key>.png and <key>.json. Reads only; nothing trains. The haze width uses the temperature
calibrated for Sexton v2's readings (maps/calibration.json); it is not yet recalibrated for the lab model's readings.
"""
import argparse
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import pten_map as PM  # noqa: E402

LOC = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'Sexton Localizer', 'localizations')


def one(r, L, S, cal, tau, sigma, calj, out, extra=None):
    J = json.load(open(os.path.join(LOC, r['loc_id'], 'localization.json'), encoding='utf-8'))
    res = J['result']
    Pm = np.asarray(res['P'], float)
    ci = {c: i for i, c in enumerate(res['classes'])}
    em = np.log(np.maximum(Pm[:, [ci.get(c, ci['other']) for c in PM.C.CLASSES]], 1e-9))
    bad = np.zeros(len(em), bool)
    for c in r.get('lab_bad') or []:
        if 1 <= c <= len(bad):
            bad[c - 1] = True
    for row in J['probe']['rows']:
        if row.get('bad'):
            bad[row['row']] = True
    em[bad] = 0.0
    if em.shape[0] < 64:
        em = np.pad(em, ((0, 64 - em.shape[0]), (0, 0)))
    tops, tilts, st, cls, score = PM.candidates(L, em, {}, cal, anchor_w=0.0)
    w = PM.smooth_depth(PM.weights(score, tau), PM.candidates.shape, sigma)
    i = int(np.argmax(w))
    apc, mlc = PM.ap_ml(tops)
    depth = (tops[:, 1] - PM.PP.BREGMA['dv']) / 1000.0
    Qc = np.zeros((64, len(PM.C.CLASSES)))
    for c in range(64):
        Qc[c] = np.bincount(cls[:, c], weights=w, minlength=len(PM.C.CLASSES))
    cells = {}
    for nm in ('ca1sp', 'gcl'):
        pc = Qc[:, PM.C.CI[nm]]
        j = int(np.argmax(pc))
        lo_c, hi_c = j, j
        while lo_c > 0 and pc[lo_c - 1] >= 0.5 * pc[j]:
            lo_c -= 1
        while hi_c < 63 and pc[hi_c + 1] >= 0.5 * pc[j]:
            hi_c += 1
        cells[nm] = {'p_cross': float(np.sum(w[(cls == PM.C.CI[nm]).any(axis=1)])), 'peak_contact': j + 1,
                     'peak_p': float(pc[j]), 'contacts': [lo_c + 1, hi_c + 1]}
    blades = {'p_upper': float(np.sum(w[(cls == PM.C.CI['ml_up']).any(axis=1)])),
              'p_lower': float(np.sum(w[(cls == PM.C.CI['ml_lo']).any(axis=1)])),
              'p_hilus': float(np.sum(w[(cls == PM.C.CI['hil']).any(axis=1)]))}
    rec = {'mouse': r['name'], 'gid': r['key'], 'date': '', 'tau': tau, 'sigma_um': sigma, 'blades': blades,
           'source': 'the Localizer (%s, %s)' % (J['model']['bundle'], ', '.join(J['model'].get('members') or [])),
           'cal_probes': calj.get('probes'),
           'cal_in90': (calj.get('chosen_joint') or {}).get('in90') or
           calj.get('by_tau', {}).get(str(tau), {}).get('along', {}).get('in90'),
           'title': '%s: where Sexton thinks the probe sat' % r['name'].replace('(base)', '(baseline)').replace(
               '(cno)', '(CNO day)'),
           'footer': 'Sexton BroadBand v3 / Miss check v2',
           'map': {'ap_mm': float(apc[i]), 'ml_mm': float(mlc[i]), 'top_depth_mm': float(depth[i]),
                   'tilt_ap_deg': float(tilts[i, 0]), 'tilt_ml_deg': float(tilts[i, 1]), 'stretch': float(st[i]),
                   'top_ccf_um': tops[i].tolist()},
           'range90': {'ap_mm': PM.wquant(apc, w, (0.05, 0.95)), 'ml_mm': PM.wquant(mlc, w, (0.05, 0.95)),
                       'top_depth_mm': PM.wquant(depth, w, (0.05, 0.95))},
           'range50': {'ap_mm': PM.wquant(apc, w, (0.25, 0.75)), 'ml_mm': PM.wquant(mlc, w, (0.25, 0.75)),
                       'top_depth_mm': PM.wquant(depth, w, (0.25, 0.75))},
           'contact_layers_prob': np.round(Qc, 4).tolist(), 'contact_layer': [PM.C.CLASSES[k] for k in Qc.argmax(1)],
           'cell_layers': cells, 'landmarks_used': {}, 'n_lines': int(len(w)), 'eff_lines': float(1.0 / np.sum(w ** 2))}
    if extra:  # the recording's own DSs and cells, drawn on the same probe (12-18: placement and DS signal side by side)
        rec.update(extra(r, rec))
    json.dump(rec, open(os.path.join(out, r['key'] + '.json'), 'w'), indent=1)
    rec.update({'_tops': tops, '_tilts': tilts, '_st': st, '_w': w})
    PM.draw(rec, S, os.path.join(out, r['key'] + '.png'))
    return rec


def ds_extra(results, cells_json, eval_json):
    """Marks and two lines for each recording: where its DS sinks and source sit, where its cells fire, and the two
    answers (does the layer model put the probe through both blades; does the DS check find both blades)."""
    cells = json.load(open(cells_json))
    ev = json.load(open(eval_json, encoding='utf-8'))['per_session']

    def f(r, rec):
        p = os.path.join(results, r['key'], 'result.json')
        if not os.path.exists(p):
            return {}
        res = json.load(open(p))
        g = res.get('geom') or {}
        marks = []
        if res.get('found') and g.get('ok'):
            if g.get('sink_up') is not None:
                marks.append({'contact': g['sink_up'] + 1, 'marker': 'v', 'color': '#1f3f8f', 'label': 'DS sink (upper)'})
            marks.append({'contact': g['source'] + 1, 'marker': 'o', 'color': '#b5442f', 'label': 'DS source'})
            if g.get('sink_lo') is not None:
                marks.append({'contact': g['sink_lo'] + 1, 'marker': '^', 'color': '#1f3f8f', 'label': 'DS sink (lower)'})
        for c in (cells.get(r['key']) or {}).get('peaks') or []:
            marks.append({'contact': c, 'marker': '*', 'color': '#e08a00', 'ms': 10, 'label': 'cells fire'})
        v = (ev.get(r['key']) or {}).get('final') or {}
        b = rec['blades']
        lines = ['On the line, from the recording itself: triangles = DS sinks, circle = DS source, star = cells firing.']
        rec_note = {'p_lower': b['p_lower'], 'p_upper': b['p_upper'], 'verdict': v.get('verdict'), 'why': v.get('why')}
        return {'marks': marks, 'extra_lines': lines, 'two_answers': rec_note}
    return f


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('list')
    ap.add_argument('out')
    ap.add_argument('--keys', default='')
    ap.add_argument('--ds', default='', help='Miss check v2: <results dir>|<cells_peaks.json>|<eval.json> to draw the '
                                            'DS sinks, source and cell firing on the probe and say both answers')
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    cfg = json.load(open(os.path.join(PM.V2_FINAL, 'config.json')))
    cal = cfg['calibration']
    calj = json.load(open(os.path.join(PM.OUT, 'calibration.json')))
    cj = calj.get('chosen_joint') or {}
    tau = float(cj.get('tau') or calj.get('chosen_tau', PM.PP.TAU))
    sigma = float(cj.get('sigma_um') or 0.0)
    L = PM.PP.atlas_grid()
    S = PM.Sections()
    recs = json.load(open(a.list, encoding='utf-8'))
    extra = ds_extra(*a.ds.split('|')) if a.ds else None
    if a.keys:
        want = set(a.keys.split(','))
        recs = [r for r in recs if r['key'] in want]
    for r in recs:
        if os.path.exists(os.path.join(a.out, r['key'] + '.png')):
            continue
        t0 = time.time()
        rec = one(r, L, S, cal, tau, sigma, calj, a.out, extra)
        PM.log(r['key'], 'AP %.2f ML %.2f top %.2f mm; granule layer crossed %.0f%%; %.0f s' % (
            rec['map']['ap_mm'], rec['map']['ml_mm'], rec['map']['top_depth_mm'],
            100 * rec['cell_layers']['gcl']['p_cross'], time.time() - t0))


if __name__ == '__main__':
    main()
