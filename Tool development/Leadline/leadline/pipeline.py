# -*- coding: utf-8 -*-
"""Leadline end to end: recording + probe (+ plan) -> brain regions per channel, the track through the brain, and
hippocampal layers where the shank crosses the hippocampus.

    import leadline
    res = leadline.read('run_g0_t0.imec0.lf.bin', plan={'ap_mm': -2.0, 'ml_mm': 1.5, 'depth_mm': 3.5},
                        out='results/')

Each shank is read on its own:
 1. bad contacts: the given list plus a conservative screen (leadline.dsp.find_bad), unless turned off;
 2. Leadline Brain: 40 um bins, eight 8 s LF windows (and six 1 s spike-band windows when the spike band is there),
    five networks averaged; then the track search (blind, or around the plan);
 3. Leadline Hippocampus: where Brain calls the hippocampal formation (plus 500 um above and below, as the
    model's training windows), 144 windows of 2.048 s at 1,250 Hz, 50 networks averaged, layer-order decoder.
Every input, setting, model checksum and warning is kept in the result.
"""
import datetime
import hashlib
import json
import os
import platform
import time

import numpy as np

from . import __version__, bundle as B, dsp
from .io import open_recording
from .plan import Plan, from_dict as plan_from_dict
from .probes import resolve as resolve_probe

LF_FS = 2500.0          # LF rate Leadline Brain reads when it has to derive the LF band from a wideband stream
HPC_FS = 1250.0
HPC_MARGIN_UM = 500.0
HPC_MAX_SPAN_UM = 4120.0


class ShankReader:
    """One shank as Leadline Brain's feature code expects it: rows (dorsal first) and LF / spike-band reads."""

    def __init__(self, rec, rows):
        self.rec = rec
        self.rows = [{'axial_um': h, 'cols': ch, 'n_ch': len(ch), 'atlas_id': -1, 'ccf': [np.nan] * 3, 'bad': False}
                     for h, ch in rows if ch]
        self.chans = sorted({c for r in self.rows for c in r['cols']})
        self.derived = rec.fs > 5000
        self.fs = LF_FS if self.derived else rec.fs
        self.n_samples = int(rec.n_samples * self.fs / rec.fs)
        fast = rec.fast if rec.fast is not None else (rec if rec.fs >= 20000 else None)
        self.fast = fast
        self.has_fast = fast is not None
        self.fast_fs = float(fast.fs) if fast is not None else 0.0
        self.fast_n = int(fast.n_samples) if fast is not None else 0
        self.bytes_read = 0
        self.info = {'lf_derived_from': rec.kind if self.derived else None}

    def _rows_mean(self, X, chans):
        idx = {c: i for i, c in enumerate(chans)}
        return np.stack([X[[idx[c] for c in r['cols']]].mean(0) for r in self.rows])

    def read(self, s0, s1):
        if not self.derived:
            X = self.rec.read(s0, s1, self.chans)
        else:
            X = dsp.read_at(self.rec, s0 / self.fs, (s1 - s0) / self.fs, self.fs, self.chans)
        return self._rows_mean(X, self.chans)

    def read_fast(self, t0, t1):
        f = self.fast
        X = f.read(int(t0 * f.fs), int(t1 * f.fs), self.chans)
        return self._rows_mean(X, self.chans)


def _bins_of_height(y_bins, heights):
    """Index of the 40 um bin of each height (Leadline Brain bins: centre (floor(h / 40) + 0.5) x 40)."""
    centre = {round(float(c), 3): i for i, c in enumerate(y_bins)}
    out = []
    for h in heights:
        c = round((np.floor(h / 40.0 + 1e-6) + 0.5) * 40.0, 3)
        out.append(centre.get(c, -1))
    return out


def _hpc_windows(rec, rows, starts, notch=True, log=print):
    """(144, rows, 2560) microvolts at 1,250 Hz, rows = [(height, channels)] (empty channels -> zeros)."""
    from .hippocampus.features import SAMPLES
    chans = sorted({c for _, ch in rows for c in ch})
    W = np.zeros((len(starts), len(rows), SAMPLES), np.float32)
    idx = {c: i for i, c in enumerate(chans)}
    t = time.time()
    for w, s in enumerate(starts):
        X = dsp.read_at(rec, s / HPC_FS, SAMPLES / HPC_FS, HPC_FS, chans, pad_s=1.0) if chans else None
        if X is None:
            continue
        if notch:
            X = dsp.notch_mains(X, HPC_FS)
        for r, (_, ch) in enumerate(rows):
            if ch:
                W[w, r] = X[[idx[c] for c in ch]].mean(0) * 1e6
        if w and w % 48 == 0:
            log('  hippocampus windows %d/%d (%.0f s)' % (w, len(starts), time.time() - t))
    return W


def _sha_small(path):
    try:
        st = os.stat(path)
        return {'bytes': int(st.st_size), 'modified': datetime.datetime.fromtimestamp(st.st_mtime).isoformat()}
    except OSError:
        return None


def read(recording, probe=None, plan=None, models=('brain', 'hippocampus'), bundle=None, bad=None, auto_bad=True,
         channel_order=None, shanks=None, out=None, device='cpu', fmt=None, stream=None, hippocampus='auto',
         notch='auto', tracks=3, log=print, **reader_kw):
    """Read one recording. Returns the result dict (and writes it to `out` when given; see leadline.outputs)."""
    t_all = time.time()
    warnings = []
    rec = open_recording(recording, fmt=fmt, stream=stream, **reader_kw)
    if rec.meta and rec.meta.get('warning'):
        warnings.append(rec.meta['warning'])
    pr = resolve_probe(probe, rec, channel_order)
    if isinstance(plan, dict):
        plan = plan_from_dict(plan)
    if plan is not None and not isinstance(plan, Plan):
        raise TypeError('plan must be a leadline.plan.Plan or a dict')
    models = tuple(models)
    bdir = B.locate(bundle)
    man = B.verify(bdir)
    log('Leadline %s | %s | %s | %d channels at %.0f Hz, %.0f s | probe %s' % (
        __version__, rec.fmt, os.path.basename(str(rec.path)), rec.n_channels, rec.fs, rec.duration_s, pr.name))
    if rec.duration_s < 180:
        warnings.append('recording is %.0f s long; both models were trained on at least 3 minutes' % rec.duration_s)
    brain = hpcm = None
    if 'brain' in models:
        from .brain.readout import BrainModel
        brain = BrainModel(os.path.join(bdir, 'brain'), device=device)
    if 'hippocampus' in models:
        from .hippocampus.readout import HippocampusModel
        hpcm = HippocampusModel(os.path.join(bdir, 'hippocampus'))
    search_plan = None
    if plan is not None and brain is not None:
        div_vol = brain.searcher().div.cpu().numpy() if plan.depth_mm is not None and plan.ccf_tip_um is None else None
        search_plan = plan.to_search(div_vol)
        warnings += plan.warnings
    user_bad = set(int(c) for c in (bad or []))
    result = {'leadline': __version__, 'created': datetime.datetime.now().isoformat(timespec='seconds'),
              'python': platform.python_version(), 'input': {**rec.describe(), 'file': _sha_small(str(rec.path)),
                                                            'reader_meta': rec.meta},
              'probe': pr.summary(), 'probe_channels': pr.to_dict(), 'plan': plan.to_dict() if plan else None,
              'models': {'bundle': man.get('version'), 'bundle_dir': bdir, 'brain': man.get('brain'),
                         'hippocampus': man.get('hippocampus'),
                         'manifest_sha256': hashlib.sha256(json.dumps(man, sort_keys=True).encode()).hexdigest()},
              'settings': {'models': list(models), 'auto_bad': bool(auto_bad), 'user_bad': sorted(user_bad),
                           'hippocampus': hippocampus, 'notch': notch, 'device': device},
              'shanks': [], 'warnings': warnings}
    for sh in (shanks if shanks is not None else pr.shanks()):
        t0 = time.time()
        S = {'shank': int(sh)}
        k = np.flatnonzero(pr.shank == sh)
        span = float(pr.y[k].max() - pr.y[k].min())
        auto = {}
        if auto_bad:
            auto = dsp.find_bad(rec, pr, sh)
        badset = (user_bad | set(auto)) & set(pr.channel[k].tolist())
        S['bad_channels'] = sorted(badset)
        S['bad_reasons'] = {**{str(c): 'given' for c in user_bad & set(pr.channel[k].tolist())},
                            **{str(c): r for c, r in auto.items()}}
        rows = pr.rows(sh, exclude=badset)
        S['rows'] = len(rows)
        S['span_um'] = span
        if sum(1 for _, ch in rows if ch) < 6:
            S['error'] = 'fewer than six usable rows on this shank'
            result['shanks'].append(S)
            continue
        hpf_heights = None
        if brain is not None:
            rd = ShankReader(rec, rows)
            yg, F, fmeta, present = brain.featurize(rd, log=log)
            lp = {h: v[present] for h, v in brain.posteriors(F).items()}
            y = yg[present]
            trk, fused = brain.locate(lp, y, plan=search_plan, n=max(tracks, 1)) if tracks else ([], None)
            S['brain'] = {'bins': brain.bins(y, lp, fused), 'lf_fs': rd.fs, 'lf_derived': rd.derived,
                          'spike_band': rd.has_fast, 'lf_windows_s': fmeta.get('lf_windows_s'),
                          'calls': 'fused (network and atlas along the plausible tracks, calibrated)' if fused
                          else 'network only (no track search)'}
            if fused is not None:
                S['brain']['fuse_settings'] = fused['settings']
            if not present.all():
                S['brain']['gap_bins'] = int((~present).sum())
                S['brain']['gap_note'] = ('%d of %d 40 um bins hold no usable contact (contacts more than 40 um apart, '
                                          'or bad contacts); they were read as missing rows' % ((~present).sum(),
                                                                                               len(present)))
            if not rd.has_fast:
                S['brain']['note'] = 'no spike band: the spike-band features are missing (training hid them on 25% ' \
                                     'of views)'
            span = float(y.max() - y.min()) + 40.0 if len(y) else 0.0
            if span < 2000.0:
                # review round 3: emulated on public held-out shanks, network calls drop on short spans (0.64 mm:
                # about 9 points below whole shanks with the retrained network, more with LF only)
                S['brain']['span_note'] = ('short span (%.2f mm): Leadline Brain reads short probes less well than '
                                           'whole Neuropixels shanks; the plan matters more here' % (span / 1000.0))
            S['brain']['tracks'] = trk[:tracks]
            S['brain']['track_mode'] = 'planned' if search_plan else 'blind'
            if search_plan and tracks:
                # review round 1 (plan sensitivity, folds 1-4, L3s): the search beats the plan's own track once the
                # plan's tip is more than about 250 um off; from a perfect plan it drifts to a median 229 um, while
                # its labels still beat the plan's (81.0% against 79.3%)
                S['brain']['track_note'] = ('planned track: the search corrects plans that are off by more than about '
                                            '250 um; if your track is verified to better than that, keep your track '
                                            'and use these labels along it')
            if not search_plan and tracks:
                S['brain']['track_note'] = ('blind track: ephys cannot tell the hemispheres apart, and without a plan '
                                            'the search can confuse similar laminar sequences in different places '
                                            '(for example dorsal and ventral hippocampus). Give a plan.')
            hb = [b['height_um'] for b in S['brain']['bins'] if b['division'] == 'HPF']
            hpf_heights = (min(hb), max(hb)) if hb else None
            S['brain']['y'] = [float(v) for v in y]
        if hpcm is not None:
            S['hippocampus'] = _hippocampus(rec, pr, sh, badset, hpf_heights, hippocampus, notch, hpcm, log,
                                            brain is not None)
        S['channels'] = _channels(pr, sh, badset, S, brain)
        S['seconds'] = round(time.time() - t0, 1)
        log('shank %d: %s (%.0f s)' % (sh, _one_line(S), S['seconds']))
        result['shanks'].append(S)
    result['seconds'] = round(time.time() - t_all, 1)
    if out:
        from .outputs import write
        write(result, out)
        result['out'] = os.path.abspath(out)
    return result


def _hippocampus(rec, pr, sh, badset, hpf_heights, mode, notch, model, log, brain_ran):
    from .hippocampus.features import FS
    if mode == 'never':
        return {'skipped': 'turned off'}
    allrows = pr.rows(sh)                                  # every row, bad contacts included (flagged)
    heights = np.array([h for h, _ in allrows])
    if brain_ran and hpf_heights is None and mode == 'auto':
        return {'skipped': 'Leadline Brain found no hippocampal formation on this shank (hippocampus="always" '
                           'reads it anyway)'}
    if hpf_heights is not None and mode == 'auto':
        lo, hi = hpf_heights[0] - HPC_MARGIN_UM, hpf_heights[1] + HPC_MARGIN_UM
    else:
        lo, hi = float(heights.min()), float(heights.max())
    return _hpc_read(rec, allrows, heights, lo, hi, badset, notch, model, log, FS)


def _hpc_read(rec, allrows, heights, lo, hi, badset, notch, model, log, FS):
    keep = [i for i, h in enumerate(heights) if lo <= h <= hi]
    if not keep:
        return {'skipped': 'no rows in the hippocampal window'}
    if (heights[keep].max() - heights[keep].min()) > HPC_MAX_SPAN_UM:
        # longest stretch the network takes, centred on the window
        mid = 0.5 * (lo + hi)
        keep = [i for i in keep if abs(heights[i] - mid) <= HPC_MAX_SPAN_UM / 2]
    rows = [(allrows[i][0], [c for c in allrows[i][1] if c not in badset]) for i in keep]
    bad_rows = np.array([not ch for _, ch in rows])
    if len(rows) < 6 or (~bad_rows).sum() < 4:
        return {'skipped': 'fewer than six rows (or four usable) in the hippocampal window'}
    top = rows[0][0]
    depth = np.array([top - h for h, _ in rows], 'f')
    n_rec = int(rec.n_samples * HPC_FS / rec.fs)
    starts = model.window_starts(n_rec)
    do_notch = notch is True or (notch == 'auto' and not (rec.meta or {}).get('notched'))
    log('  hippocampus: %d rows, %.0f um, %d windows' % (len(rows), depth[-1], len(starts)))
    W = _hpc_windows(rec, rows, starts, notch=do_notch, log=log)
    res = model.read(W, depth, bad_rows, rec.fs / 2.0)
    res['window_starts_s'] = [round(s / HPC_FS, 3) for s in starts]
    res['rows_height_um'] = [float(h) for h, _ in rows]
    res['rows_channels'] = [ch for _, ch in rows]
    res['window_um'] = [float(heights[keep].min()), float(heights[keep].max())]
    res['notched'] = bool(do_notch)
    return res


def _channels(pr, sh, badset, S, brain):
    k = np.flatnonzero(pr.shank == sh)
    out = []
    b = S.get('brain')
    bi = _bins_of_height(b['y'], pr.y[k]) if b else [-1] * len(k)
    tr = (b or {}).get('tracks') or []
    hp = S.get('hippocampus') or {}
    hrow = {}
    if hp.get('layers'):
        for j, ch in enumerate(hp['rows_channels']):
            for c in ch:
                hrow[c] = j
        # bad contacts sit on rows too: give them the row's call, flagged bad
        for j, h in enumerate(hp['rows_height_um']):
            for i in k:
                if abs(pr.y[i] - h) < 1.0:
                    hrow.setdefault(int(pr.channel[i]), j)
    for n, i in enumerate(k):
        c = int(pr.channel[i])
        row = {'channel': c, 'shank': int(sh), 'x_um': float(pr.x[i]), 'y_um': float(pr.y[i]), 'bad': c in badset}
        if b and bi[n] >= 0:
            bb = b['bins'][bi[n]]
            row.update({'division': bb['division'], 'p_division': round(bb['p_division'], 4),
                        'division_network': bb.get('division_network', ''), 'region': bb['region'],
                        'p_region': round(bb['p_region'], 4), 'layer': bb.get('layer', '')})
        if tr:
            t = tr[0]
            tip, top = np.array(t['tip_ccf_um']), np.array(t['top_ccf_um'])
            ymax = max(b['y'])
            u = (top - tip) / max(np.linalg.norm(top - tip), 1e-9)
            P = tip + t['stretch'] * pr.y[i] * u if ymax > 0 else tip
            row.update({'ccf_ap_um': round(float(P[0]), 1), 'ccf_dv_um': round(float(P[1]), 1),
                        'ccf_lr_um': round(float(P[2]), 1)})
            if bi[n] >= 0:
                row['track_region'] = t['atlas_region_top_down'][bi[n]]
        if c in hrow:
            j = hrow[c]
            row.update({'hpc_layer': hp['layers'][j], 'hpc_region': hp['regions'][j],
                        'hpc_confidence': hp['confidence'][j]})
        out.append(row)
    return out


def _one_line(S):
    parts = []
    b = S.get('brain')
    if b:
        seq = []
        for x in b['bins']:
            if not seq or seq[-1] != x['division']:
                seq.append(x['division'])
        parts.append('Brain ' + ' > '.join(seq))
        if b.get('tracks'):
            t = b['tracks'][0]
            parts.append('tip CCF (%.0f, %.0f, %.0f)' % tuple(t['tip_ccf_um']))
    h = S.get('hippocampus')
    if h:
        parts.append('Hippocampus ' + (h.get('placement') or h.get('skipped', '')))
    return ' | '.join(parts)
