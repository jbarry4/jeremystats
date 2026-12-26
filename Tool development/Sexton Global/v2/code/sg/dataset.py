# -*- coding: utf-8 -*-
"""Assemble the featurized shanks into training arrays, with labels at every level, splits and normalisation.

Splits (constitution Article 4): the mouse is the unit. The frozen test set is about 5% of the mice of the
richest sources (IBL, Allen Visual Behavior, Allen Visual Coding), chosen by a hash of the mouse id and written
to <store>/catalog/test_set.json before any training (testset()). Development mice get a 5-fold assignment from
another part of the same hash. Normalisation statistics come from the training mice of each run only.
"""
import glob
import hashlib
import json
import os

import numpy as np

from . import cfg, onto

TEST_SOURCES = ('ibl', 'allen_vbn', 'allen_vc')
FAMILY = {'ibl': 'ibl', 'allen_vc': 'allen', 'allen_vbn': 'allen', 'openscope': 'allen', 'shield': 'allen',
          'steinmetz': 'ucl', 'pfcmap': 'pfcmap', 'map': 'janelia'}

# Label frames (v5 relabel5.py, constitution 3.2): v3's pre-registered per-source shifts, read from v3's store and
# checked against the pin v5 used. Negative = the published labels sit that far too deep for the recording's own
# physiology, so each bin takes the label found that far below it. Only plain whole-probe shifts exist.
V3_OFFSETS = '/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/store/atlas_offsets.json'
V3_OFFSETS_PIN = '0b9a735f02d22b5fb08afe594f10f14bd6841e7bd2c172b695f674b216085863'
V3_NAME = {'allen_vbn': 'allen_vbn', 'allen_vc_raw': 'allen_vc', 'openscope_dandi': 'openscope',
           'shield_001051': 'shield', 'ibl': 'ibl', 'steinmetz': 'steinmetz'}


def frame_offsets():
    raw = open(V3_OFFSETS, 'rb').read()
    if hashlib.sha256(raw).hexdigest() != V3_OFFSETS_PIN:
        raise RuntimeError('the pre-registered offset table changed')
    out = {}
    for k, e in json.loads(raw)['sources'].items():
        if k in V3_NAME and e['apply_ca1_um'] == e['apply_dg_um'] and e['apply_ca1_um']:
            out[V3_NAME[k]] = float(e['apply_ca1_um'])
    return out


def shift_labels(lab, y, off, bin_um=None):
    """Labels in the physiological frame: the bin at height y takes the label of the bin nearest y + off
    (off < 0: from below); bins whose source lies off the shank become unlabelled (-1)."""
    bin_um = bin_um or cfg.BIN_UM
    y = np.asarray(y, float)
    src = y + off
    j = np.abs(y[None, :] - src[:, None]).argmin(1)
    out = np.asarray(lab)[j].copy()
    out[np.abs(y[j] - src) > bin_um / 2 + 1e-6] = -1
    return out


_IBL_SUBJ = None


def ibl_subjects():
    """pid -> 'ibl/<lab>/<mouse>' from <ibl_tables>/pid_subjects.json (sg.iblsubj); {} before that job ran."""
    global _IBL_SUBJ
    if _IBL_SUBJ is None:
        p = os.path.join(cfg.IBL_TABLES, 'pid_subjects.json')
        d = json.load(open(p)) if os.path.exists(p) else {}
        _IBL_SUBJ = {k: 'ibl/%s/%s' % (v['lab'], v['subject']) for k, v in d.items()
                     if v.get('subject') not in (None, '', 'None', 'nan')}
    return _IBL_SUBJ


def mouse_of(source, unit, subject):
    """The mouse id used for every split. IBL ids come from the insertion table when it is there: the v1
    catalogue lacks the mouse of 323 IBL insertions (stored as 'ibl/nan')."""
    if source == 'ibl':
        m = ibl_subjects().get(str(unit))
        if m:
            return m
    if not subject or str(subject).endswith('/nan') or str(subject).endswith('/None'):
        return '%s/unit/%s' % (source, unit)  # unknown mouse: its own group, never pooled with others
    return subject


def _h(s):
    return hashlib.sha256(str(s).encode()).hexdigest()


def is_test(mouse):
    return int(_h(mouse)[:8], 16) % 20 == 7


def fold_of(mouse, k=5):
    return int(_h(mouse)[8:16], 16) % k


def testset(sources=TEST_SOURCES):
    """Write the frozen test set (mouse list + hash) once; refuse to overwrite."""
    from .readers import load_plan
    p = os.path.join(cfg.CATALOG, 'test_set.json')
    if os.path.exists(p):
        return json.load(open(p))
    if not ibl_subjects():
        raise RuntimeError('run sg.iblsubj first: the IBL mouse ids are incomplete without it')
    mice = sorted({mouse_of(s, u['unit'], u.get('subject')) for s in sources for u in load_plan(s)})
    test = [m for m in mice if is_test(m)]
    body = {'rule': 'sha256(mouse)[:8] mod 20 == 7, sources %s' % ','.join(sources), 'mice': test,
            'n_mice_considered': len(mice)}
    body['hash'] = _h(json.dumps(test))[:16]
    cfg.atomic_json(p, body)
    return body


class Shank:
    __slots__ = ('key', 'source', 'family', 'mouse', 'tier', 'error_um', 'y', 'F', 'atlas', 'atlas_pub', 'ccf',
                 'div', 'beryl', 'cosmos', 'layer', 'meta', 'frame_um')


def load_all(sources, min_bins=8, frame='published', lm=True):
    """Every featurized shank of the given sources, labelled at all levels. frame 'physio' moves the labels of
    the sources in v3's pre-registered offset table (Allen VBN, Allen VC raw, OpenScope); scoring that wants the
    published labels uses atlas_pub."""
    bcls = onto.beryl_classes()
    ccls = onto.cosmos_classes()
    bidx = {int(v): i for i, v in enumerate(bcls)}
    cidx = {int(v): i for i, v in enumerate(ccls)}
    offs = frame_offsets() if frame == 'physio' else {}
    out = []
    for s in sources:
        for p in sorted(glob.glob(os.path.join(cfg.FEATS, s, '*.npz'))):
            z = np.load(p, allow_pickle=False)
            if len(z['y']) < min_bins:
                continue
            meta = json.loads(str(z['meta']))
            sh = Shank()
            sh.key = '%s/%s' % (s, os.path.basename(p)[:-4])
            sh.source = s
            sh.family = FAMILY.get(s, s)
            sh.mouse = mouse_of(s, meta.get('unit') or os.path.basename(p)[:-4], meta.get('subject'))
            sh.tier = meta.get('tier') or 'B'
            sh.error_um = float(meta.get('error_um') or 125.0)
            sh.y = z['y'].astype(np.float32)
            sh.F = z['F'].astype(np.float32)
            if lm:
                sh.F = np.concatenate([sh.F, _landmarks(s, os.path.basename(p), sh.y)], 1)
            sh.atlas_pub = z['atlas'].astype(np.int64)
            sh.frame_um = offs.get(s, 0.0)
            sh.atlas = shift_labels(sh.atlas_pub, sh.y, sh.frame_um) if sh.frame_um else sh.atlas_pub
            sh.ccf = z['ccf'].astype(np.float32)
            d, b, c, l = onto.levels(sh.atlas)
            sh.div = d.astype(np.int64)
            sh.beryl = np.array([bidx.get(int(v), -1) for v in b], np.int64)
            sh.cosmos = np.array([cidx.get(int(v), -1) for v in c], np.int64)
            sh.layer = l.astype(np.int64)
            sh.meta = meta
            out.append(sh)
    return out


def _landmarks(source, fname, y):
    """v2 landmark columns of one shank (sg.run_lm), NaN where the shank has none or its bins differ."""
    from .landmarks import LM_NAMES
    out = np.full((len(y), len(LM_NAMES)), np.nan, np.float32)
    p = os.path.join(cfg.LM, source, fname)
    if os.path.exists(p):
        z = np.load(p, allow_pickle=False)
        if len(z['y']) == len(y) and np.allclose(z['y'], y) and list(z['names']) == list(LM_NAMES):
            out = z['L'].astype(np.float32)
    return out


def lab_of(s):
    """The lab that recorded a shank: IBL's own lab names (ibl/<lab>, from the resolved mouse id: the catalogue's lab
    field says 'ibl/nan' for 323 insertions), else the source."""
    if s.source == 'ibl' and str(s.mouse).count('/') >= 2 and '/unit/' not in str(s.mouse):
        return '/'.join(str(s.mouse).split('/')[:2])
    return s.source


def split(shanks, fold=None, holdout_family=None, k=5, holdout_lab=None, holdout_source=None):
    """(train, valid) lists of development shanks; test mice never appear. fold: 5-fold CV by mouse;
    holdout_family: train on every other family, validate on this one; holdout_lab: one IBL lab out (the other
    IBL labs cover the same regions, so this is a new lab without new regions); holdout_source: one dataset out."""
    dev = [s for s in shanks if not is_test(s.mouse)]
    if holdout_family is not None:
        return [s for s in dev if s.family != holdout_family], [s for s in dev if s.family == holdout_family]
    if holdout_lab is not None:
        return [s for s in dev if lab_of(s) != holdout_lab], [s for s in dev if lab_of(s) == holdout_lab]
    if holdout_source is not None:
        return [s for s in dev if s.source != holdout_source], [s for s in dev if s.source == holdout_source]
    return [s for s in dev if fold_of(s.mouse, k) != fold], [s for s in dev if fold_of(s.mouse, k) == fold]


def norm_stats(shanks):
    """Median and IQR of every feature over the training bins (NaN ignored)."""
    X = np.concatenate([s.F for s in shanks], 0)
    med = np.nanmedian(X, 0)
    q1, q3 = np.nanpercentile(X, 25, 0), np.nanpercentile(X, 75, 0)
    iqr = np.where(np.isfinite(q3 - q1) & ((q3 - q1) > 1e-6), q3 - q1, 1.0)
    med = np.where(np.isfinite(med), med, 0.0)
    return med.astype(np.float32), iqr.astype(np.float32)


def normed(F, med, iqr, clip=6.0):
    """Robust z-scores with missing values set to 0 and a presence mask appended."""
    Z = (F - med) / iqr
    m = np.isfinite(Z)
    Z = np.where(m, np.clip(Z, -clip, clip), 0.0).astype(np.float32)
    return Z, m.astype(np.float32)
