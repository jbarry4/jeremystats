# -*- coding: utf-8 -*-
"""Leadline outputs, written to one folder:

leadline_result.json       everything: inputs, probe, plan, model checksums, settings, warnings, per-shank readings
channels.csv               one row per channel: shank, position, bad, Brain division/region (+ probability),
                           isocortex layer, track CCF position and atlas region, hippocampal layer and region
channel_locations_shank<k>.json   the International Brain Laboratory alignment format (x = ML, y = AP, z = DV in um
                           from bregma; brain_region acronym) for each shank with a track, for the IBL alignment GUI
                           and anything that reads it
report.html                one self-contained page: the shank, its calls and the track, readable without Python
"""
import csv
import html
import json
import os

import numpy as np

BREGMA = (5400.0, 332.0, 5739.0)
COLS = ['channel', 'shank', 'x_um', 'y_um', 'bad', 'division', 'p_division', 'division_network', 'region', 'p_region',
        'layer',
        'ccf_ap_um', 'ccf_dv_um', 'ccf_lr_um', 'track_region', 'hpc_layer', 'hpc_region', 'hpc_confidence']
# Allen division colors (structure tree rgb triplets)
DIV_COLOR = {'Isocortex': '70FF71', 'OLF': '9AD2BD', 'HPF': '7ED04B', 'CTXsp': '8ADA87', 'STR': '98D6F9',
             'PAL': '8599CC', 'TH': 'FF7080', 'HY': 'E64438', 'MB': 'FF64FF', 'P': 'FF9B88', 'MY': 'FF9BCD',
             'CB': 'F0F080', 'fiber tracts': 'CCCCCC', 'VS': 'AAAAAA', 'outside': 'FFFFFF'}
HPC_COLOR = {'CA1': '4C9F70', 'upper blade': '2F5D8A', 'hilus': 'C98A1B', 'lower blade': '6F9CC6', 'CA3': '8A6BB8',
             'cortex': 'B8D8B8', 'white matter': 'DDDDDD', 'other': 'F2F2F2'}


def _jsonable(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def write(result, out):
    os.makedirs(out, exist_ok=True)
    tmp = os.path.join(out, 'leadline_result.json.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(result, f, default=_jsonable)
    os.replace(tmp, os.path.join(out, 'leadline_result.json'))
    rows = [c for S in result['shanks'] for c in S.get('channels', [])]
    with open(os.path.join(out, 'channels.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=COLS, extrasaction='ignore')
        w.writeheader()
        for r in sorted(rows, key=lambda r: (r['shank'], -r['y_um'])):
            w.writerow(r)
    for S in result['shanks']:
        ch = [c for c in S.get('channels', []) if 'ccf_ap_um' in c]
        if not ch:
            continue
        loc = {}
        for c in sorted(ch, key=lambda c: c['channel']):
            loc['channel_%d' % c['channel']] = {
                'x': round(c['ccf_lr_um'] - BREGMA[2], 1), 'y': round(BREGMA[0] - c['ccf_ap_um'], 1),
                'z': round(-(c['ccf_dv_um'] - BREGMA[1]), 1), 'axial': c['y_um'], 'lateral': c['x_um'],
                'brain_region': c.get('track_region', '')}
        loc['origin'] = {'bregma': [BREGMA[2], BREGMA[0], BREGMA[1]]}
        loc['note'] = 'Leadline track (Allen CCF, IBL bregma convention); hemisphere as the track search chose it'
        with open(os.path.join(out, 'channel_locations_shank%d.json' % S['shank']), 'w', encoding='utf-8') as fh:
            json.dump(loc, fh, indent=1)
    with open(os.path.join(out, 'report.html'), 'w', encoding='utf-8') as f:
        f.write(report(result))


def _strip(cells, x, w, top, scale, color_of, label_of):
    """SVG rectangles for consecutive runs of the same label along the shank (cells: [(height, label)])."""
    out = []
    if not cells:
        return ''
    runs = []
    for h, lab in cells:
        if runs and runs[-1][2] == lab:
            runs[-1][1] = h
        else:
            runs.append([h, h, lab])
    for h0, h1, lab in runs:
        y0 = top + (cells[0][0] - h0) * scale
        hh = max(2.0, (h0 - h1) * scale + 40 * scale)
        out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#%s" stroke="#ffffff" stroke-width="0.5">'
                   '<title>%s</title></rect>' % (x, y0 - 20 * scale, w, hh, color_of(lab), html.escape(str(lab))))
        if hh > 11:
            out.append('<text x="%.1f" y="%.1f" font-size="10" text-anchor="middle" fill="#1f2933">%s</text>' % (
                x + w / 2, y0 - 20 * scale + hh / 2 + 3, html.escape(label_of(lab))))
    return ''.join(out)


def report(result):
    parts = ['<!DOCTYPE html><html><head><meta charset="utf-8"><title>Leadline report</title><style>',
             'body{font-family:Calibri,Arial,sans-serif;margin:24px;color:#1f2933;background:#fff}',
             'h1{font-family:Cambria,Georgia,serif;font-weight:normal}table{border-collapse:collapse}',
             'td,th{padding:2px 8px;border-bottom:1px solid #e5e7eb;text-align:left;font-size:13px}',
             '.warn{background:#fff7e6;border-left:4px solid #C98A1B;padding:6px 10px;margin:6px 0}',
             '</style></head><body>']
    inp = result['input']
    parts.append('<h1>Leadline reading</h1><p>%s &middot; %s &middot; %d channels at %.0f Hz &middot; %.0f s &middot; '
                 'probe: %s &middot; Leadline %s, models %s</p>' % (
                     html.escape(os.path.basename(str(inp['path']))), html.escape(inp['format']), inp['n_channels'],
                     inp['fs'], inp['duration_s'], html.escape(result['probe']['name']), result['leadline'],
                     html.escape(str(result['models'].get('bundle')))))
    if result.get('plan'):
        p = result['plan']
        parts.append('<p>Plan: %s</p>' % html.escape(', '.join('%s %s' % (k, v) for k, v in p.items()
                                                              if v not in (None, '', [], 0.0) and k != 'warnings')))
    for w in result.get('warnings', []):
        parts.append('<div class="warn">%s</div>' % html.escape(w))
    for S in result['shanks']:
        parts.append('<h2>Shank %d</h2>' % S['shank'])
        if S.get('error'):
            parts.append('<div class="warn">%s</div>' % html.escape(S['error']))
            continue
        b = S.get('brain')
        h = S.get('hippocampus') or {}
        heights = [c['y_um'] for c in S['channels']]
        hmax, hmin = max(heights), min(heights)
        scale = min(1.0, 640.0 / max(hmax - hmin + 40, 40))
        H = (hmax - hmin + 80) * scale + 40
        svg = ['<svg width="560" height="%.0f" xmlns="http://www.w3.org/2000/svg">' % H]
        svg.append('<text x="0" y="12" font-size="12">Brain division</text><text x="150" y="12" font-size="12">'
                   'Brain region</text><text x="300" y="12" font-size="12">Atlas on the track</text>'
                   '<text x="450" y="12" font-size="12">Hippocampus</text>')
        top = 30 + 20 * scale
        if b:
            cells = [(x['height_um'], x['division']) for x in b['bins']]
            svg.append(_strip(cells, 0, 120, top, scale, lambda l: DIV_COLOR.get(l, 'EEEEEE'), lambda l: l))
            cells = [(x['height_um'], x['region']) for x in b['bins']]
            svg.append(_strip(cells, 150, 120, top, scale, lambda l: 'E8EEF5', lambda l: l))
            if b.get('tracks'):
                t = b['tracks'][0]
                cells = [(x['height_um'], r) for x, r in zip(b['bins'], t['atlas_region_top_down'])]
                svg.append(_strip(cells, 300, 120, top, scale, lambda l: 'F3EDE2', lambda l: l))
        if h.get('layers'):
            cells = [(y, r) for y, r in zip(h['rows_height_um'], h['regions'])]
            svg.append(_strip(cells, 450, 100, top, scale, lambda l: HPC_COLOR.get(l, 'EEEEEE'), lambda l: l))
        svg.append('</svg>')
        parts.append(''.join(svg))
        info = []
        if b:
            info.append(('Brain', '%d bins of 40 um; spike band %s; LF %.0f Hz%s' % (
                len(b['bins']), 'used' if b.get('spike_band') else 'absent', b.get('lf_fs') or 0.0,
                ' (derived from wideband)' if b.get('lf_derived') else '')))
            if b.get('gap_note'):
                info.append(('Spacing', b['gap_note']))
            if b.get('span_note'):
                info.append(('Span', b['span_note']))
            if b.get('tracks'):
                t = b['tracks'][0]
                info.append(('Track (%s)' % b.get('track_mode', ''), 'tip CCF AP %.0f, DV %.0f, LR %.0f um; %.1f deg from '
                             'vertical; %s hemisphere as chosen (its mirror scores the same)' % (
                                 t['tip_ccf_um'][0], t['tip_ccf_um'][1], t['tip_ccf_um'][2], t['theta_deg'],
                                 t['hemisphere'])))
            if b.get('track_note'):
                info.append(('Note', b['track_note']))
        if h:
            info.append(('Hippocampus', h.get('placement') or h.get('skipped', '')))
        info.append(('Bad contacts', ', '.join('%s (%s)' % (c, r) for c, r in S.get('bad_reasons', {}).items()) or 'none'))
        parts.append('<table>%s</table>' % ''.join('<tr><th>%s</th><td>%s</td></tr>' % (html.escape(k), html.escape(v))
                                                    for k, v in info))
    parts.append('<p style="color:#6b7280;font-size:12px">Region calls are probabilities from models trained on public '
                 'awake mouse recordings; check them against histology where it matters.</p></body></html>')
    return ''.join(parts)
