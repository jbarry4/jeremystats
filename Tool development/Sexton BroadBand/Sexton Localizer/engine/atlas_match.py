# -*- coding: utf-8 -*-
"""Where the probe sits in the atlas: the localization matched against the mouse atlas, the way a car matches its
sensors against an HD map (v3/SELF_DRIVING_IDEAS.md, principle 1).

The map is the Allen CCFv3 with Seahorse's 10 um hippocampal laminae (Jarvis's seahorse_raw; v1 common.LabelAtlas).
Candidate probes are vertical tracks on a grid around the lab's craniotomy (AP -2.2, ML 1.4 mm from bregma; 25
tracks, +-0.3 mm), each with a depth (the top contact's DV, 10 um steps) and a stretch (0.90-1.10: the brain
compresses and the atlas mouse is not this mouse). A candidate's score is the localization's own probability of the
atlas layer at each contact (log, summed over good contacts), divided by a temperature (neighbouring contacts are not
independent; 12, Sexton v2's calibrated value, not yet recalibrated for v3). The answer is the best candidate, how
far down the top contact sits below the brain surface, a spread for that depth, and the atlas layer at each contact
along the best track, to set against the call.
"""
import base64
import io
import os
import sys

import numpy as np

BREGMA_AP = 5400.0   # CCF um (the usual approximation)
AP0, ML0 = -2.2, 1.4
TAU = 12.0
_LA = {}


def atlas():
    if 'la' not in _LA:
        from sexton import cfg
        for p in (cfg.V1, cfg.CODE1):
            if p not in sys.path:
                sys.path.insert(0, p)
        import common as C
        import atlas as A
        _LA['la'] = C.LabelAtlas()
        _LA['C'] = C
        _LA['midline'] = float(A.MIDLINE_LR)
    return _LA


def track_classes(ap_mm, ml_mm, dv):
    L = atlas()
    ap = BREGMA_AP - ap_mm * 1000.0
    lr = L['midline'] + ml_mm * 1000.0
    return L['la'].classes_at(np.full(len(dv), ap), dv, np.full(len(dv), lr))


def match(P, depth_um, bad, classes, ap0=AP0, ml0=ML0, half_mm=0.3, n=5, stretches=(0.9, 0.95, 1.0, 1.05, 1.1),
          tau=TAU):
    L = atlas()
    CI_model = {c: i for i, c in enumerate(classes)}
    C = L['C']
    remap = np.array([CI_model.get(c, CI_model.get('other', 0)) for c in C.CLASSES])
    dv = np.arange(0.0, 6000.0, 10.0)
    good = ~np.asarray(bad, bool)
    logP = np.log(np.asarray(P, float)[good] + 0.02)
    d = np.asarray(depth_um, float)[good]
    span = float(np.max(depth_um) - np.min(depth_um))
    best = None
    grid = []
    aps = np.linspace(ap0 - half_mm, ap0 + half_mm, n)
    mls = np.linspace(ml0 - half_mm, ml0 + half_mm, n)
    for ap in aps:
        for ml in mls:
            cl = remap[track_classes(ap, ml, dv)]
            inside = np.flatnonzero(C.CLASSES.index('other') != track_classes(ap, ml, dv))
            surf = float(dv[inside[0]]) if len(inside) else 0.0
            for s in stretches:
                tops = np.arange(surf, dv[-1] - s * span, 10.0)
                if not len(tops):
                    continue
                idx = np.clip(np.round((tops[:, None] + s * d[None, :]) / 10.0).astype(int), 0, len(dv) - 1)
                score = logP[np.arange(len(d))[None, :], cl[idx]].sum(1) / tau
                k = int(np.argmax(score))
                grid.append((ap, ml, s, surf, tops, score))
                if best is None or score[k] > best[0]:
                    best = (float(score[k]), ap, ml, s, float(tops[k]), surf)
    if best is None:
        return None
    # posterior over every candidate (one temperature), marginal over the top contact's depth below the surface
    mx = best[0]
    hist = {}
    tot = 0.0
    for ap, ml, s, surf, tops, score in grid:
        w = np.exp(score - mx)
        tot += w.sum()
        for t, ww in zip(np.round(tops - surf, -1), w):
            if ww > 1e-6:
                hist[float(t)] = hist.get(float(t), 0.0) + float(ww)
    ks = np.array(sorted(hist))
    pk = np.array([hist[k] for k in ks]) / max(tot, 1e-12)
    cdf = np.cumsum(pk)
    lo = float(ks[np.searchsorted(cdf, 0.05)]) if len(ks) else None
    hi = float(ks[min(len(ks) - 1, np.searchsorted(cdf, 0.95))]) if len(ks) else None
    # the same posterior seen in the coronal plane, for the picture: every candidate (ML, top, stretch) with its weight,
    # summed over AP; the page draws them as a blue haze around the most likely probe (12-18: "a clean line with a
    # confidence blue shade around it")
    tr = {}
    for ap_, ml_, s_, surf_, tops_, score_ in grid:
        w_ = np.exp(score_ - mx)
        for t_, ww in zip(tops_, w_):
            if ww > 1e-3:
                k_ = (round(float(ml_), 3), float(t_), float(s_))
                tr[k_] = tr.get(k_, 0.0) + float(ww)
    tracks = sorted(([k_[0], k_[1], k_[2], v_] for k_, v_ in tr.items()), key=lambda r: -r[3])[:3000]
    wmax = tracks[0][3] if tracks else 1.0
    tracks = [[r[0], r[1], r[2], round(r[3] / wmax, 5)] for r in tracks]
    score, ap, ml, s, top, surf = best
    cl_best = remap[track_classes(ap, ml, dv)]
    idx = np.clip(np.round((top + s * np.asarray(depth_um, float)) / 10.0).astype(int), 0, len(dv) - 1)
    at_contacts = [classes[int(c)] for c in cl_best[idx]]
    call = np.asarray(P).argmax(1)
    agree = float(np.mean([classes[int(c)] == a for c, a in zip(call[good], np.array(at_contacts)[good])]))
    return {'ap_mm': round(float(ap), 2), 'ml_mm': round(float(ml), 2), 'stretch': s, 'top_dv_um': top,
            'surface_dv_um': surf, 'top_below_surface_um': round(top - surf, 0),
            'tip_below_surface_um': round(top + s * float(np.max(depth_um)) - surf, 0),
            'top_below_surface_90': [lo, hi], 'atlas_at_contacts': at_contacts, 'agree_with_call': round(agree, 3),
            'depth_posterior': {'um': ks.tolist(), 'p': np.round(pk, 5).tolist()}, 'tau': tau,
            'tracks': tracks, 'ml_step_mm': float(mls[1] - mls[0]) if len(mls) > 1 else 0.1,
            'note': 'vertical tracks within +-%.1f mm of AP %.1f, ML %.1f; temperature %.0f (Sexton v2 calibration, '
                    'not yet recalibrated for v3)' % (half_mm, ap0, ml0, tau)}


def coronal_png(ap_mm, classes_colors, ml_range=(-0.2, 3.2), dv_range=(0.0, 4400.0), step=10.0):
    """A coronal atlas section (right hemisphere) coloured by the model's classes; returns (data URI, extent)."""
    L = atlas()
    C = L['C']
    ml = np.arange(ml_range[0] * 1000, ml_range[1] * 1000 + 1e-6, step)
    dv = np.arange(dv_range[0], dv_range[1] + 1e-6, step)
    MLg, DVg = np.meshgrid(ml, dv)
    ap = BREGMA_AP - ap_mm * 1000.0
    cl = L['la'].classes_at(np.full(MLg.size, ap), DVg.ravel(), L['midline'] + MLg.ravel()).reshape(MLg.shape)
    rgb = np.zeros(cl.shape + (3,), np.uint8)
    for i, c in enumerate(C.CLASSES):
        h = classes_colors.get(c, '#3a3a3a').lstrip('#')
        rgb[cl == i] = [int(h[k:k + 2], 16) for k in (0, 2, 4)]
    rgb[cl == C.CLASSES.index('other')] = [24, 30, 27]
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    buf = io.BytesIO()
    plt.imsave(buf, rgb, format='png')
    return 'data:image/png;base64,' + base64.b64encode(buf.getvalue()).decode(), \
        {'ml_mm': [float(ml_range[0]), float(ml_range[1])], 'dv_um': [float(dv_range[0]), float(dv_range[1])]}
