# -*- coding: utf-8 -*-
"""Theta review, step 2 (on the PC): one page per probe from tools/theta_review_extract.py's files.

    python -I tools/theta_review_figs.py <folder with index.json> [--out <pdf>]

Each page: the theta CSD (the user, 2026-12-15: "not the raw theta traces. A theta CSD please"), twice:
  - the theta-cycle average: every row's 4-12 Hz LFP averaged on the troughs of the strongest-theta row over
    all high-theta windows, its CSD as a colour map (sinks blue, sources red, as in Jarvis) with the averaged
    traces drawn over it;
  - the theta CSD over 4 s of the walking stretch (4-12 Hz, the same CSD), so single cycles show.
CSD: minus the second difference along depth over the true row spacing (um -> mm), bad rows interpolated first,
smoothed across rows (Gaussian, one row), edge rows left blank. Beside the CSD: four layer rails (the lab's
labels, StrataScope's proposal, Sexton with the reduced anchors, plain Sexton, both held out), the physiology
markers, then the depth curves the proposal reads. StrataScope's proposal is its own code
(_Jarvis/app/backend/stratasteps.py: suggest_ca1 ->
suggest_hilus -> suggest_ml, Method A, from the depth curves alone, no dentate spikes), run on the stretch from
300 um above the labelled CA1 to 200 um below the labelled dentate, as if it were one of our probes.
Writes the PDF, a PNG per page and borders.json (where each rail puts four borders, and the offsets from the
lab's labels).
"""
import argparse
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..', '_Jarvis', 'app'))
sys.path.insert(0, APP)
from backend import stratasteps as S  # noqa: E402

import matplotlib  # noqa: E402
matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

CLASSES = ['ctx', 'wm', 'alv', 'ca1so', 'ca1sp', 'ca1sr', 'ca1slm', 'ml_up', 'gcl', 'hil', 'ml_lo',
           'ca3', 'ca2', 'sub', 'th', 'other']
CI = {c: i for i, c in enumerate(CLASSES)}
SHORT = {'ctx': 'ctx', 'wm': 'wm', 'alv': 'alv', 'ca1so': 'so', 'ca1sp': 'sp', 'ca1sr': 'sr', 'ca1slm': 'slm',
         'ml_up': 'ml', 'gcl': 'gcl', 'hil': 'hil', 'ml_lo': 'ml2', 'ca3': 'CA3', 'ca2': 'CA2', 'sub': 'sub',
         'th': 'th', 'other': 'oth'}
COLOR = {'ctx': '#D9D9D9', 'wm': '#BDBDBD', 'alv': '#9E9E9E', 'ca1so': '#C6DBEF', 'ca1sp': '#08519C',
         'ca1sr': '#6BAED6', 'ca1slm': '#41B6C4', 'ml_up': '#A1D99B', 'gcl': '#C2410C', 'hil': '#FDD049',
         'ml_lo': '#74C476', 'ca3': '#9E9AC8', 'ca2': '#BCBDDC', 'sub': '#DADAEB', 'th': '#A6761D',
         'other': '#F0F0F0'}
STRATA_TO = {'ca1_so': 'ca1so', 'ca1_sp': 'ca1sp', 'ca1_rad': 'ca1sr', 'ca1_slm': 'ca1slm', 'dg_oml1': 'ml_up',
             'dg_mml1': 'ml_up', 'dg_iml1': 'ml_up', 'dg_gcl1': 'gcl', 'hil': 'hil', 'dg_gcl2': 'gcl',
             'dg_iml2': 'ml_lo', 'dg_mml2': 'ml_lo', 'dg_oml2': 'ml_lo', 'thal': 'th'}
LAB_NAME = {'shuman_000638': 'Shuman (DANDI 000638)', 'aeryjones2021_000165': 'Aery Jones (DANDI 000165)',
            'allen_vc_raw': 'Allen Visual Coding (atlas labels)', 'ibl': 'IBL (atlas labels)'}
HIPPO = {CI[c] for c in ('ca1so', 'ca1sp', 'ca1sr', 'ca1slm', 'ml_up', 'gcl', 'hil', 'ml_lo', 'ca3', 'ca2')}


def strata(z, rows, pitch):
    """StrataScope's proposal on rows (top to bottom) -> class id per row (-1 where it says nothing)."""
    curves = {k: np.asarray(z['curve_' + k], float)[rows] for k in
              ('theta', 'ripple', 'mua', 'slow_gamma', 'mid_gamma', 'fast_gamma', 'theta_phase',
               'theta_coherence')}
    bad = np.asarray(z['bad'], bool)[rows]
    for k in curves:
        curves[k] = np.where(bad, np.nan, curves[k])
    prof = {'channels': list(range(len(rows))), 'bad': bad, 'curves': curves}
    params = {'spacing_um': pitch, 'species': 'mouse'}
    n = len(rows)
    s1 = S.suggest_ca1(prof, params)
    f_at = next((ln['at'] for ln in s1['lines'] if ln['below'] == 'dg_oml1'), None)
    s2 = S.suggest_hilus(prof, params, fissure_at=f_at)
    hil_top = next((ln['at'] for ln in s2['lines'] if ln['below'] == 'hil'), None)
    hil_end = next((ln['at'] for ln in s2['lines'] if ln['above'] == 'hil'), None)
    s3 = S.suggest_ml(n, params, fissure_at=f_at, hil_top=hil_top, hil_end=hil_end)
    lines = [ln for ln in s1['lines'] if ln['below'] != 'dg_oml1'] if s3['lines'] else list(s1['lines'])
    lines += s3['lines'] if s3['lines'] else s2['lines']
    lab = S.labels_from_lines(lines, n)
    out = np.full(n, -1, int)
    for r, reg in lab.items():
        if reg in STRATA_TO:
            out[r] = CI[STRATA_TO[reg]]
    sp = s1['anchors'][0]['lead']['row']
    if sp is not None:  # StrataScope labels the hippocampus: oriens stops 200 um above the pyramidale
        top = sp - int(round(200.0 / pitch))
        out[:max(0, top)] = -1
    notes = {'sp': s1['anchors'][0], 'fissure': s1['anchors'][1], 'gcl1': s2['anchors'][0],
             'gcl2': s2['anchors'][1], 'ml_notes': s3.get('notes')}
    return out, notes


def interp_bad(X, bad):
    """Bad rows replaced by linear interpolation along depth from the nearest good rows (as Lucidify does)."""
    X = np.array(X, float)
    good = np.flatnonzero(~bad)
    if len(good) < 2 or not bad.any():
        return X
    for b in np.flatnonzero(bad):
        lo, hi = good[good < b], good[good > b]
        if len(lo) and len(hi):
            a, c = lo[-1], hi[0]
            w = (b - a) / float(c - a)
            X[b] = (1 - w) * X[a] + w * X[c]
        else:
            X[b] = X[lo[-1]] if len(lo) else X[hi[0]]
    return X


def csd_map(V, depth_um, bad, smooth_rows=1.0):
    """CSD (uV/mm^2, sinks negative) of V (rows x time, uV) at rows depth_um (top to bottom, spacing may vary):
    minus the second difference over the true spacing, bad rows interpolated first, Gaussian smoothing across
    rows; the two edge rows are NaN."""
    from scipy.ndimage import gaussian_filter1d
    V = interp_bad(V, np.asarray(bad, bool))
    d = np.asarray(depth_um, float) * 1e-3
    C = np.full(V.shape, np.nan)
    for i in range(1, len(d) - 1):
        d1, d2 = max(1e-3, d[i] - d[i - 1]), max(1e-3, d[i + 1] - d[i])
        a, b, c = 2 / (d1 * (d1 + d2)), -2 / (d1 * d2), 2 / (d2 * (d1 + d2))
        C[i] = -(a * V[i - 1] + b * V[i] + c * V[i + 1])
    if smooth_rows and len(d) > 4:
        inner = gaussian_filter1d(C[1:-1], smooth_rows, axis=0, mode='nearest')
        C[1:-1] = inner
    return C


def csd_outlier_rows(A, depth_um, bad, max_frac=0.10):
    """Contacts with their own gain (or a poor contact) leave a tell-tale mark in the CSD: an isolated spike at the
    contact, with its two neighbours carrying about half of it with the opposite sign (the CSD of a gain error eps
    on contact j is -2 eps A_j at j and +eps A_j at j-1 and j+1). A real sink or source spreads over several contacts
    with neighbours of the same sign. So a contact is set aside only when its CSD time course runs opposite to both
    neighbours' (correlation below -0.5), is at least 1.5 times either neighbour's, and at least twice the median
    contact's. Worst first, then checked again without it; at most max_frac of the contacts. CSD maps only."""
    A = np.asarray(A, float)
    out = np.asarray(bad, bool).copy()
    n = len(A)
    found = []
    for _ in range(max(1, int(max_frac * n))):
        C = csd_map(A, depth_um, out, smooth_rows=0)
        nrm = np.sqrt(np.nansum(C ** 2, axis=1))
        med = float(np.nanmedian(nrm[np.isfinite(nrm) & (nrm > 0)])) if (nrm > 0).any() else 0.0
        best, best_v = None, 0.0
        for j in range(2, n - 2):
            if out[j] or out[j - 1] or out[j + 1] or not np.isfinite(C[j]).all():
                continue
            cj = C[j] - C[j].mean()
            ok = True
            for k in (j - 1, j + 1):
                ck = C[k] - C[k].mean()
                den = np.linalg.norm(cj) * np.linalg.norm(ck)
                if den <= 0 or (cj @ ck) / den > -0.5 or nrm[j] < 1.5 * nrm[k]:
                    ok = False
                    break
            if ok and nrm[j] > 2 * med and nrm[j] > best_v:
                best, best_v = j, nrm[j]
        if best is None:
            break
        out[best] = True
        found.append(int(best))
    return found

def csd_panel(ax, C, depth, pitch, x, scale, title, xlabel):
    """Draw one CSD map: rows as horizontal bands at their depths, sinks blue, sources red."""
    from matplotlib.colors import TwoSlopeNorm
    edges_y = np.concatenate([[depth[0] - pitch / 2], 0.5 * (depth[1:] + depth[:-1]), [depth[-1] + pitch / 2]])
    dx = np.median(np.diff(x)) if len(x) > 1 else 1.0
    edges_x = np.concatenate([x - dx / 2, [x[-1] + dx / 2]])
    m = ax.pcolormesh(edges_x, edges_y, np.ma.masked_invalid(C), cmap='RdBu_r',
                      norm=TwoSlopeNorm(vcenter=0.0, vmin=-scale, vmax=scale), shading='flat', rasterized=True)
    ax.set_title(title, fontsize=8.5, loc='left')
    ax.set_xlabel(xlabel, fontsize=8.5)
    ax.tick_params(labelsize=7.5)
    return m


def borders(lab, depth):
    """Four borders (um from the top row) of one rail: pyramidale centre, fissure (slm -> ml), granule top,
    hilus centre."""
    out = {}
    sp = np.flatnonzero(lab == CI['ca1sp'])
    out['sp_centre'] = float(depth[sp].mean()) if len(sp) else None
    f = [i for i in range(len(lab) - 1) if lab[i] == CI['ca1slm'] and lab[i + 1] == CI['ml_up']]
    out['fissure'] = float(0.5 * (depth[f[0]] + depth[f[0] + 1])) if f else None
    g = np.flatnonzero(lab == CI['gcl'])
    out['gcl_top'] = float(depth[g[0]] - 0.5 * np.median(np.diff(depth))) if len(g) else None
    h = np.flatnonzero(lab == CI['hil'])
    out['hilus_centre'] = float(depth[h].mean()) if len(h) else None
    return out


def rail(ax, lab, depth, pitch, title):
    for i, c in enumerate(lab):
        col = COLOR[CLASSES[c]] if c >= 0 else 'white'
        ax.add_patch(plt.Rectangle((0, depth[i] - pitch / 2), 1, pitch, color=col, lw=0))
    # a short name at the middle of each run
    i = 0
    while i < len(lab):
        j = i
        while j + 1 < len(lab) and lab[j + 1] == lab[i]:
            j += 1
        if lab[i] >= 0 and (depth[j] - depth[i] + pitch) >= 2.2 * pitch:
            dark = CLASSES[lab[i]] in ('ca1sp', 'gcl', 'th')
            ax.text(0.5, 0.5 * (depth[i] + depth[j]), SHORT[CLASSES[lab[i]]], ha='center', va='center',
                    fontsize=7, color='white' if dark else '#1F2937')
        i = j + 1
    ax.set_xlim(0, 1)
    ax.set_xticks([])
    ax.set_title(title, fontsize=8)


def page(z, info):
    depth_all = np.asarray(z['depth'], float)
    order = np.argsort(depth_all)
    layer = np.asarray(z['layer'], int)[order]
    hippo = np.flatnonzero(np.isin(layer, list(HIPPO)))
    pitch = float(np.median(np.diff(depth_all[order])))
    if len(hippo) == 0:
        return None, None
    d0 = depth_all[order][hippo[0]] - 300.0
    d1 = depth_all[order][hippo[-1]] + 200.0
    keep = order[(depth_all[order] >= d0) & (depth_all[order] <= d1)]
    depth = depth_all[keep]
    lab_rail = np.asarray(z['layer'], int)[keep]
    cand = np.asarray(z['pred_cand'], int)[keep]
    plain = np.asarray(z['pred_plain'], int)[keep]
    st, notes = strata(z, keep, pitch)
    X = np.asarray(z['traces'], float)[keep]
    fs = float(z['fs_traces'])
    bad = np.asarray(z['bad'], bool)[keep]
    rowpos = {int(r): i for i, r in enumerate(keep)}
    from scipy import signal as sg
    lab_lines = [0.5 * (depth[i] + depth[i + 1]) for i in range(len(lab_rail) - 1) if lab_rail[i] != lab_rail[i + 1]]

    fig = plt.figure(figsize=(17, 9))
    gs = fig.add_gridspec(1, 15, width_ratios=[3.2, 0.22, 3.2, 0.09, 0.32, 0.55, 0.55, 0.55, 0.55, 0.85, 0.12,
                                               1.0, 1.0, 1.0, 1.0],
                          wspace=0.08, left=0.05, right=0.985, top=0.85, bottom=0.07)
    # CSD settings: smoothed across about 40 um (at least one row); contacts whose own CSD swamps the rest are
    # found on the theta-cycle average and treated as bad for both maps (open squares)
    sm = max(1.0, 40.0 / pitch)
    have_avg = 'theta_avg' in z.files
    A = np.asarray(z['theta_avg'], float)[keep] if have_avg else None
    outl = csd_outlier_rows(A, depth, bad) if have_avg else []
    cbad = bad.copy()
    cbad[outl] = True
    # ---- 1. the theta-cycle average: CSD with the averaged LFP over it
    ax = fig.add_subplot(gs[0])
    if have_avg:
        lags = np.asarray(z['theta_avg_lags_s'], float) * 1e3
        Ca = csd_map(A, depth, cbad, smooth_rows=sm)
        sc = float(np.nanpercentile(np.abs(Ca), 99)) if np.isfinite(Ca).any() else 1.0
        csd_panel(ax, Ca, depth, pitch, lags, sc, 'Theta-cycle average (4-12 Hz): CSD in colour, LFP as lines',
                  'ms from the theta trough at the trigger row\n%d troughs in %d walking windows; colour full '
                  'scale %.0f uV/mm2' % (int(z['theta_avg_n']), int(z['theta_avg_windows']), sc))
        Ai = interp_bad(A, cbad)
        g = 1.5 * pitch / max(1e-9, float(np.nanmax(np.abs(Ai))))
        for i in range(len(depth)):
            ax.plot(lags, depth[i] - Ai[i] * g, color='#9CA3AF' if cbad[i] else '#111827', lw=0.55)
        ax.axvline(0, color='#374151', lw=0.6, ls=':')
        tr = int(z['theta_trig_row'])
        if tr in rowpos:
            ax.plot([lags[0]], [depth[rowpos[tr]]], marker='>', color='#C2410C', ms=7, clip_on=False)
        ax.set_xlim(lags[0], lags[-1])
    else:
        ax.text(0.5, 0.5, 'no theta average for this probe', transform=ax.transAxes, ha='center')
    for b in np.flatnonzero(bad):
        ax.plot([ax.get_xlim()[0]], [depth[b]], marker='s', color='#9CA3AF', ms=3.5, clip_on=False)
    for b in outl:
        ax.plot([ax.get_xlim()[0]], [depth[b]], marker='s', mfc='white', mec='#6B7280', ms=3.5, clip_on=False)
    ax.set_ylabel('depth along the probe (um)', fontsize=9)
    # ---- 2. the theta CSD over one 2 s stretch of walking (single cycles), filtered on its own
    ax2 = fig.add_subplot(gs[2], sharey=ax)
    sos = sg.butter(3, (4.0, 12.0), btype='bandpass', fs=fs, output='sos')
    joined = 'not continuous' in info['segment']
    n2 = int(round(2.048 * fs))
    a0 = 0 if joined else min(int(round(2.0 * fs)), max(0, X.shape[1] - n2))
    Xt = sg.sosfiltfilt(sos, X[:, a0:a0 + n2], axis=-1)
    Cc = csd_map(Xt, depth, cbad, smooth_rows=sm)
    tt = (a0 + np.arange(Cc.shape[1])) / fs
    sc2 = float(np.nanpercentile(np.abs(Cc), 99)) if np.isfinite(Cc).any() else 1.0
    m2 = csd_panel(ax2, Cc, depth, pitch, tt, sc2, 'One 2 s stretch of walking: theta CSD (4-12 Hz)',
                   'seconds into the stretch shown\ncolour full scale %.0f uV/mm2' % sc2)
    ax2.tick_params(labelleft=False)
    # the lab's borders across both maps, so a change in the CSD can be held against them
    for a_ in (ax, ax2):
        for y in lab_lines:
            a_.axhline(y, color='#0D9488', lw=0.8, alpha=0.8)
    ax.set_ylim(depth[-1] + pitch, depth[0] - pitch)
    cax = fig.add_subplot(gs[3])
    cb = fig.colorbar(m2, cax=cax, ticks=[-sc2, 0, sc2])
    cb.ax.set_yticklabels(['sink', '0', 'source'], fontsize=7.5)
    cb.outline.set_linewidth(0.4)
    rails = [(lab_rail, "Lab's\nlabels"), (st, 'Strata-\nScope'), (cand, 'Sexton\n+anchors'),
             (plain, 'Sexton\nplain')]
    for k, (lab, ttl) in enumerate(rails):
        a2 = fig.add_subplot(gs[5 + k], sharey=ax)
        rail(a2, lab, depth, pitch, ttl)
        a2.tick_params(labelleft=False, left=False)
    # physiology markers the anchors use (v2's detectors on this probe): where each landmark sits
    a4 = fig.add_subplot(gs[9], sharey=ax)
    a4.set_xlim(0, 1)
    a4.set_xticks([])
    a4.tick_params(labelleft=False, left=False)
    a4.set_title('Physiology\nmarkers', fontsize=8)
    lmn = {'rip': 'ripple peak', 'spw_sink': 'SW sink', 'theta_rev': 'theta reversal', 'theta_max': 'theta peak',
           'hilus': 'hilus mark', 'ds_rev': 'DS reversal'}
    if 'lm_keys' in z.files:
        for k_, r_ in zip(z['lm_keys'], z['lm_rows']):
            if int(r_) in rowpos:
                y = depth[rowpos[int(r_)]]
                a4.plot([0, 0.18], [y, y], color='#C2410C', lw=2)
                a4.text(0.22, y, lmn.get(str(k_), str(k_)), va='center', fontsize=7, color='#1F2937')
    curves = [('theta', 'Theta power\n(walking)', '#0D9488'), ('ripple', 'Ripple power\n(still)', '#C2410C'),
              ('mua', 'Multiunit', '#6B7280'), ('theta_phase', 'Theta phase\n(deg vs ref)', '#2563EB')]
    for k, (key, ttl, col) in enumerate(curves):
        a3 = fig.add_subplot(gs[11 + k], sharey=ax)
        v = np.asarray(z['curve_' + key], float)[keep]
        v = np.where(bad, np.nan, v)
        if key in ('theta', 'ripple', 'mua'):
            v = np.sqrt(np.maximum(v, 0))
        if key == 'theta_phase' and np.isfinite(v).any():
            ok = np.isfinite(v)
            v[ok] = np.degrees(np.unwrap(np.radians(v[ok])))
        if np.isfinite(v).any():
            a3.plot(v, depth, color=col, lw=1.4)
        else:
            a3.text(0.5, 0.5, 'none\n(no fast band)', transform=a3.transAxes, ha='center', fontsize=8,
                    color='#6B7280')
        a3.set_title(ttl, fontsize=8)
        a3.tick_params(labelleft=False, left=False, labelsize=7)
        a3.grid(alpha=0.3)
        for name, b in (('sp', borders(lab_rail, depth)['sp_centre']), ('fis', borders(lab_rail, depth)['fissure'])):
            if b is not None:
                a3.axhline(b, color='#9CA3AF', lw=0.6, ls='--')
    lab_name = LAB_NAME.get(info['source'], info['source'])
    fig.suptitle('%s  |  mouse %s, probe %s  |  held-out fold %d' % (lab_name, info['mouse'], info['unit'],
                                                                      info['fold']), fontsize=13, x=0.05, ha='left')
    fig.text(0.05, 0.935, 'Teal lines: the lab\'s borders. Orange arrow: the trigger row (strongest theta). Grey '
             'squares: bad rows; open squares: contacts left out of the CSD (an isolated spike with opposite-signed neighbours: a contact with its own gain). '
             'Sinks blue, sources red.', fontsize=9, color='#374151')
    fig.text(0.05, 0.912, 'Theta/delta of the walking windows shown %.1f (median of the recording %.1f). Dashed '
             'lines on the curves: the lab\'s pyramidale centre and fissure. StrataScope: sp %s, fissure %s, '
             'granule %s.' % (info['theta_delta_shown'], info['theta_delta_median'], notes['sp']['confidence'],
                              notes['fissure']['confidence'], notes['gcl1']['confidence']), fontsize=9,
             color='#374151')
    handles = [Patch(color=COLOR[c], label=SHORT[c]) for c in
               ('ca1so', 'ca1sp', 'ca1sr', 'ca1slm', 'ml_up', 'gcl', 'hil', 'ml_lo', 'ca3', 'th', 'ctx', 'other')]
    fig.legend(handles=handles, loc='lower right', ncol=12, fontsize=7, frameon=False, bbox_to_anchor=(0.985, 0.0))
    bd = {k: borders(v, depth) for k, v in (('lab', lab_rail), ('strata', st), ('sexton_anchors', cand),
                                             ('sexton_plain', plain))}
    return fig, bd


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('folder')
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    idx = json.load(open(os.path.join(a.folder, 'index.json')))
    out = a.out or os.path.join(a.folder, 'theta_review.pdf')
    allb = {}
    with PdfPages(out) as pdf:
        for info in idx['probes']:
            z = np.load(os.path.join(a.folder, info['name'] + '.npz'))
            fig, bd = page(z, info)
            if fig is None:
                continue
            pdf.savefig(fig)
            fig.savefig(os.path.join(a.folder, info['name'] + '.png'), dpi=110)
            plt.close(fig)
            off = {}
            for who in ('strata', 'sexton_anchors', 'sexton_plain'):
                off[who] = {k: (None if bd[who][k] is None or bd['lab'][k] is None else
                                round(bd[who][k] - bd['lab'][k], 1)) for k in bd['lab']}
            allb[info['name']] = {'source': info['source'], 'borders_um': bd, 'offset_from_lab_um': off}
            print(info['name'], json.dumps(off))
    json.dump(allb, open(os.path.join(a.folder, 'borders.json'), 'w'), indent=1)
    print('wrote', out)


if __name__ == '__main__':
    main()
