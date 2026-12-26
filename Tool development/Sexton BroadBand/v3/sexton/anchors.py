# -*- coding: utf-8 -*-
"""Physiological anchors in the loss (TRACK_ANCHORED.md 2a/2c).

Each anchor ties a landmark that the recording's own v2 features found (features.npz info['landmarks'], with
info['landmark_conf'] where present) to a layer feature of the model's prediction:
  centre  the soft centroid of one class (sum over rows of depth x p(class) / sum of p(class))
  border  the expected depth of the border between an upper class set and a lower one
          (rows r, r+1 weighted by p_r(upper) x p_{r+1}(lower))
The predicted feature must sit at (landmark + literature offset), penalised by a Huber loss on
(error / literature spread), weighted by detection confidence; skipped where the landmark is missing, lies
outside the sample, or the model predicts too little of the class to place it. Spacing terms tie two predicted
features (pyramidale centre to fissure). Offsets and spreads come from anchors_v3.csv (literature values; the
measured ones are reported, not used, unless they agree: TRACK step 0b).

Modes (train.py --anchors): 'full' = every anchor marked 'loss' with a detector in v2's features; 'reduced' =
the mutant-robust ones (reduced_mode yes); or an explicit list. Whatever is not in the loss is held out and only
judges the run (tools/anchor_check.py). DS1/DS2 (A09, A10) are always held out (user, 2026-12-14).
"""
import json
import os

import numpy as np
import torch

# id: (landmark key, kind, upper classes (or the class for 'centre'), lower classes, offset um, spread um).
# Keys are v2's landmarks (features.npz info) except spw_rev, units_sp and units_gcl, which detect_extra finds
# in the enrichment files (12-14 late; held out everywhere until measured: see TRACK_ANCHORED.md 2a).
SPECS = {
    'A01': ('rip', 'centre', ('ca1sp',), (), 0.0, 40.0),
    'A02': ('spw_rev', 'border', ('ca1sp',), ('ca1sr',), 0.0, 40.0),
    'A03': ('spw_sink', 'centre', ('ca1sr',), (), 0.0, 145.0),
    'A04': ('theta_max', 'border', ('ca1slm',), ('ml_up',), 0.0, 60.0),
    'A06': ('sgam_max', 'centre', ('ca1sr',), (), 0.0, 145.0),
    'A07': ('mgam_max', 'centre', ('ca1slm',), (), 0.0, 62.0),
    'A09': ('ds1_up', 'border', ('ca1slm',), ('ml_up',), 36.0, 36.0),
    'A10': ('ds2_up', 'border', ('ca1slm',), ('ml_up',), 108.0, 36.0),
    'A11': ('ds_rev', 'border', ('ml_up',), ('gcl',), 0.0, 55.0),
    'A12': ('hilus', 'centre', ('hil',), (), 0.0, 50.0),
    'A14': ('units_sp', 'centre', ('ca1sp',), (), 0.0, 40.0),
    'A15': ('units_gcl', 'centre', ('gcl',), (), 0.0, 55.0),
}
ORDER = sorted(SPECS)
FULL = ('A01', 'A03', 'A04', 'A06', 'A07', 'A11', 'A12')
REDUCED = ('A01', 'A03', 'A04')  # plus A02 and A14 once their detectors exist
ALWAYS_HELD_OUT = ('A09', 'A10')
SPACING = (('A01', 'A04', 460.0, 51.0),)  # pyramidale centre to fissure (atlas, anchors_v3.csv S01)


def parse(arg):
    if not arg or arg == 'none':
        return ()
    if arg == 'full':
        ids = FULL
    elif arg == 'reduced':
        ids = REDUCED
    else:
        ids = tuple(x.strip() for x in arg.split(',') if x.strip())
    bad = [x for x in ids if x not in SPECS]
    if bad:
        raise ValueError('unknown anchors: %s' % bad)
    return tuple(x for x in ids if x not in ALWAYS_HELD_OUT)


def unit_anchors(info, gd, extra=None):
    """{anchor id: (depth um from the unit's top row, weight)} for the landmarks v2 found, plus the ones
    detect_extra found (extra: {key: (depth um, weight)})."""
    lms = info.get('landmarks') or {}
    conf = info.get('landmark_conf') or {}
    extra = extra or {}
    out = {}
    for aid, (key, *_rest) in SPECS.items():
        if key in extra:
            out[aid] = extra[key]
            continue
        gr = lms.get(key)
        if gr is None or not (0 <= gr < len(gd)):
            continue
        c = conf.get(key)
        w = 1.0 if c is None else float(min(1.0, max(0.1, c)))
        out[aid] = (float(gd[gr]), w)
    return out


def _smooth(x, depth, um):
    out = np.full(len(x), np.nan)
    for r in range(len(x)):
        m = (np.abs(depth - depth[r]) <= um) & np.isfinite(x)
        if m.any():
            out[r] = float(np.mean(x[m]))
    return out


def detect_extra(depth, names, F, lm_um):
    """Landmarks v2 lacks, per probe (depth: the rows' um from the top row; names/F: the per-row feature
    columns, with wave.npz's sw_lfp_* and units.npz's units_n among them, NaN where a file is missing;
    lm_um: v2 landmark depths in um, keyed as in features.npz). Returns {key: (depth um, weight)}:
      spw_rev    the steepest fall of the sharp-wave amplitude (LFP at the ripple peak minus its value 80 ms
                 either side, smoothed over +-25 um) from 20 um above to 250 um below the ripple row: the
                 polarity reversal at the pyramidale/radiatum border, free of the reference's own offset
                 (A02; measured on the local hand-labelled shards 12-14: Shuman -22 um, robust SD 64;
                 Aery Jones 0, at their 50 um pitch);
      units_sp   the peak of the sorted-unit count per row (smoothed over +-30 um) within 150 um of the ripple
                 row (A14), where the source published a sort with at least 3 units in that stretch;
      units_gcl  the same peak from 120 to 450 um below the theta maximum (A15, the upper granule layer).
    Each detector leans on a v2 landmark for its search window, so as a held-out check it is not independent
    of that landmark (A02 and A14 of A01, A15 of A04)."""
    out = {}
    depth = np.asarray(depth, float)
    pitch = float(np.median(np.diff(depth))) if len(depth) > 1 else 20.0
    col = {n: i for i, n in enumerate(names)}
    rip, th = lm_um.get('rip'), lm_um.get('theta_max')
    lfp_cols = sorted([n for n in names if n.startswith('sw_lfp_')], key=lambda n: int(n.rsplit('_', 1)[1]))
    if rip is not None and len(lfp_cols) >= 3:
        W = F[:, [col[n] for n in lfp_cols]].astype(float)
        mid = len(lfp_cols) // 2  # the ripple peak (WAVE_T is symmetric about 0)
        x = W[:, mid] - 0.5 * (W[:, 0] + W[:, -1])
        if np.isfinite(x).sum() >= 4:
            xs = _smooth(x, depth, max(25.0, 0.6 * pitch))
            idx = np.flatnonzero((depth >= rip - 20) & (depth <= rip + 250) & np.isfinite(xs))
            if len(idx) > 3:
                g = np.diff(xs[idx]) / np.maximum(np.diff(depth[idx]), 1.0)
                j = int(np.argmin(g))
                if g[j] < 0:
                    out['spw_rev'] = (0.5 * float(depth[idx][j] + depth[idx][j + 1]), 0.5)
    if 'units_n' in col:
        n = F[:, col['units_n']].astype(float)
        if np.isfinite(n).any():
            ns = _smooth(n, depth, max(30.0, 0.6 * pitch))
            for key, lo, hi, base in (('units_sp', -150.0, 150.0, rip), ('units_gcl', 120.0, 450.0, th)):
                if base is None:
                    continue
                idx = np.flatnonzero((depth >= base + lo) & (depth <= base + hi) & np.isfinite(ns))
                if len(idx) and np.nansum(n[idx]) >= 3:
                    j = idx[int(np.argmax(ns[idx]))]
                    contrast = float(ns[j] / max(np.median(ns[idx]), 1e-6)) if np.median(ns[idx]) > 0 else 3.0
                    out[key] = (float(depth[j]), float(min(1.0, max(0.1, (contrast - 1.0) / 2.0))))
    return out


def anchors_for_dir(d):
    """A shard folder's anchors as Unit.__init__ finds them ({} without features.npz): v2 landmarks and the
    detect_extra ones (wave.npz, units.npz). Depths in um from the top row."""
    fp = os.path.join(d, 'features.npz')
    if not os.path.exists(fp):
        return {}
    z = np.load(fp, allow_pickle=False)
    info = json.loads(str(z['info']))
    gd = np.asarray(z['depth'], float)
    depth = np.asarray(np.load(os.path.join(d, 'rows.npz'))['depth_um'], float)
    names, cols = [], []
    for fn, key in (('wave.npz', 'sw_lfp_'), ('units.npz', 'units_')):
        p = os.path.join(d, fn)
        if os.path.exists(p):
            q = np.load(p)
            nm = [str(n) for n in q['names']]
            if q['F'].shape[0] == len(depth):
                for i, n in enumerate(nm):
                    if n.startswith(key):
                        names.append(n)
                        cols.append(np.asarray(q['F'][:, i], float))
    F = np.stack(cols, 1) if cols else np.zeros((len(depth), 0))
    lm_um = {k: float(gd[v]) for k, v in (info.get('landmarks') or {}).items() if v is not None and 0 <= v < len(gd)}
    return unit_anchors(info, gd, detect_extra(depth, names, F, lm_um))


def _cls_idx(names, CI):
    return [CI[n] for n in names]


def predicted_features(prob, depth, rowmask, CI, ids):
    """prob (B, R, K) class probabilities, depth (B, R) um. Returns {id: (value (B,), ok (B,))}."""
    out = {}
    for aid in ids:
        _, kind, up, lo, _, _ = SPECS[aid]
        if kind == 'centre':
            p = prob[..., _cls_idx(up, CI)].sum(-1) * rowmask
            mass = p.sum(-1)
            val = (p * depth).sum(-1) / mass.clamp(min=1e-6)
            out[aid] = (val, mass >= 0.5)
        else:
            pu = prob[..., _cls_idx(up, CI)].sum(-1) * rowmask
            pl = prob[..., _cls_idx(lo, CI)].sum(-1) * rowmask
            b = pu[:, :-1] * pl[:, 1:]
            mid = 0.5 * (depth[:, :-1] + depth[:, 1:])
            mass = b.sum(-1)
            val = (b * mid).sum(-1) / mass.clamp(min=1e-6)
            out[aid] = (val, mass >= 0.05)
    return out


def huber(z, d=2.0):
    a = z.abs()
    return torch.where(a <= d, 0.5 * z * z, d * (a - 0.5 * d))


def anchor_loss(logits, b, CI, ids):
    """Mean Huber penalty over the anchors in ids (and the spacing terms between them) that each sample holds."""
    if not ids:
        return torch.zeros((), device=logits.device)
    prob = torch.softmax(logits.float(), -1)
    depth = b['depth'].float()
    rm = b['rowmask'].float()
    feats = predicted_features(prob, depth, rm, CI, ids)
    tot = torch.zeros((), device=logits.device)
    wsum = torch.zeros((), device=logits.device)
    for aid in ids:
        j = ORDER.index(aid)
        lm = b['anc_d'][:, j]
        w = b['anc_w'][:, j]
        _, _, _, _, off, sd = SPECS[aid]
        val, ok = feats[aid]
        use = torch.isfinite(lm) & ok & (w > 0)
        if bool(use.any()):
            z = (val[use] - (lm[use] + off)) / sd
            tot = tot + (huber(z) * w[use]).sum()
            wsum = wsum + w[use].sum()
    for a1, a2, dist, sd in SPACING:
        if a1 in ids and a2 in ids:
            v1, ok1 = feats[a1]
            v2, ok2 = feats[a2]
            use = ok1 & ok2
            if bool(use.any()):
                tot = tot + huber(((v2 - v1)[use] - dist) / sd).sum()
                wsum = wsum + use.float().sum()
    return tot / wsum.clamp(min=1.0)
