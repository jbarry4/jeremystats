# -*- coding: utf-8 -*-
"""Training data from the shard store (SEXTON_V3_PLAN.md sections 3, 6 and 8).

Index      every finished shard (meta.json) with its source, tier, mouse and sizes; test mice come from
           v3/test_set.json and are never served for training (Constitution 4.3); development folds are
           a hash of the mouse (5 folds).
Unit       a shard opened lazily: windows as memory maps, rows (depths, labels, bad rows), the v2 summary
           features per row, and soft layer targets smoothed along depth by the source's label error.
Sample     one window of one unit, cropped to at most R_MAX rows, with the view augmentations:
           sparser rows (40 / 50 / 200 um), the 64-row H3 crop, 1 kHz low-pass, fast streams hidden,
           LFP hidden (spike-band-only view), common-average re-reference, amplitude scaling.
"""
import hashlib
import json
import os

import numpy as np
from scipy import signal

from . import cfg, labels

R_MAX = 96
MAX_BORDERS = 24
ANCHOR_DV_GUESS = ()  # anchor ids whose landmarks reweight atlas candidates (train.py --dv-guess); () = off
# Round 6 (exploration, 2026-12-15) input and view options, set by train.py from its arguments and by runload.py
# from a finished run's args.json, so scoring sees the inputs the run trained on. All off by default, so every
# earlier run reads exactly as before.
#   lowpass_all       every LFP window through the 400 Hz low-pass, Nyquist input fixed at 500 Hz (the 500 Hz band
#                     exists only in the two hand-labelled labs: one of the cues that let the trunk tell labs apart)
#   pitch_aug         training only: probability of re-sampling a sample's rows to a new contact spacing (x0.7 to
#                     x1.5, random offset; cubic spline along depth), so the spacing stops naming the lab
#   crop_ca1          training only: probability of cutting a probe that holds CA1 and the dentate just above the
#                     fissure (a CA1-only probe, like Aery Jones's Ladybug, which the anchored model read as "other")
#   anchor_edge_rows  anchors (landmarks) within this many rows of a sample's ends are not used: a profile that
#                     still rises at the tip peaks there by construction, not because the landmark is there
#   extra2            the second enrichment (sexton/enrich2.py, extra2.npz) joins the summary features
#   limited           training only: probability of the "limited recording" view (the user, 2026-12-15: high-quality
#                     recordings are modified to match the limited ones): 400 Hz low-pass (a 1 kHz file), no spike
#                     band, no spike sort, rows thinned to 40-60 um half the time, common-average reference half
#                     the time. Domain randomisation in the sense of sim-to-real training.
VIEW_OPTS = {'lowpass_all': False, 'pitch_aug': 0.0, 'crop_ca1': 0.0, 'anchor_edge_rows': 0, 'extra2': False,
             'limited': 0.0}
SRC_IDS = {}  # source -> index for the domain head (train.py --dann); empty = no domain head


def anchor_track_score(seqs, depth, unit_anchors, ids):
    """Log-likelihood of each candidate sequence under the probe's detected landmarks: for every anchor in ids
    the candidate's own centre or border (from its labels) against landmark + offset, Gaussian with the anchor's
    spread; a candidate lacking the anchor's layer gets a fixed penalty (z = 3)."""
    from . import anchors as A
    from .labels import common
    CI = common().CI
    out = np.zeros(len(seqs), np.float32)
    for aid in ids:
        if aid not in unit_anchors:
            continue
        lm, w = unit_anchors[aid]
        key, kind, up, lo, off, sd = A.SPECS[aid]
        upm = np.isin(seqs, [CI[c] for c in up])
        if kind == 'centre':
            cnt = upm.sum(1)
            val = (upm * depth[None, :]).sum(1) / np.maximum(cnt, 1)
            have = cnt > 0
        else:
            lom = np.isin(seqs, [CI[c] for c in lo])
            hit = upm[:, :-1] & lom[:, 1:]
            first = hit.argmax(1)
            have = hit.any(1)
            val = 0.5 * (depth[first] + depth[np.minimum(first + 1, len(depth) - 1)])
        z = np.where(have, (val - (lm + off)) / sd, 3.0)
        out -= 0.5 * w * np.minimum(z * z, 16.0)
    return out
N_LAYER = 16
N_SUB = len(labels.SUBFIELDS)
N_REG = len(labels.REGIONS)
LANDMARKS = ['rip', 'spw_sink', 'theta_rev', 'theta_max', 'hilus', 'ds_rev']
TIER_W = {'A': 1.0, 'B': 0.7, 'C': 0.4, 'D': 0.0}
FAMILIES = ['neuropixels', 'linear', 'multishank', 'h3', 'other']


def family(meta):
    m = str(meta.get('spec', {}).get('probe_model', '')).lower()
    if 'neuropixel' in m or m.startswith(('np', 'npprb')):
        return 0
    if 'h3' in m:
        return 3
    if 'a1x32' in m or 'linear' in m or '64-ch shank' in m or 'masmanidis' in m:
        return 1
    if 'a4x8' in m or 'shank' in m or 'silicon' in m:
        return 2
    return 4


def mouse_fold(subject, k=5):
    return int(hashlib.sha256(('fold|' + subject).encode()).hexdigest(), 16) % k


NEVER_TRAIN = {'pten_baselines'}  # Constitution 2.5: our baselines are localized, never learned from

# HARD RULE (user, 2026-12-14): no mutant or manipulated recording may reach any part of training or model
# selection. v3/EXCLUDED_MUTANTS.csv is the single source of truth (tools/exclusions.py): 'excluded' and
# 'pending' recordings are never served; 'score_only' (the PTEN WT baselines) only to score finished models.
# The list is required: without it nothing loads (fail closed).
EXCLUSIONS_CSV = os.path.join(cfg.V3, 'EXCLUDED_MUTANTS.csv')
_EXCL = {}


class ExcludedRecording(RuntimeError):
    pass


def exclusions():
    if not _EXCL:
        import csv
        if not os.path.exists(EXCLUSIONS_CSV):
            raise ExcludedRecording('EXCLUDED_MUTANTS.csv is missing: refusing to load any recording')
        for r in csv.DictReader(open(EXCLUSIONS_CSV, encoding='utf-8')):
            _EXCL[(r['source'], r['unit'])] = r['status']
        _EXCL[('__loaded__', '')] = 'ok'
    return _EXCL


# OUR LAB TRACK (user, 2026-12-16): our WT recordings with a curated Sextant placement (v3/lab_labels.json, made by
# tools/lab_labels.py) may train, but only leave-one-mouse-out: every mouse is scored only by a model that never
# saw it (lab_fold below). Purpose 'lab'. Mutants stay excluded: 'excluded' and 'pending' still raise first.
LAB_JSON = os.path.join(cfg.V3, 'lab_labels.json')
_LAB = {}
LAB_ERROR_UM = 40.0  # Sextant's placement precision (layer check 11-25: +-40 um)


def mouse_key(project_or_source, mouse):
    """'PTEN/2', 'KCNT1/416': one name for a mouse however a source spells it ('m2', 'kcnt1_416', 'm416'). The Sexton
    Localizer's guard.mouse_key is the same function."""
    import re
    sp = str(project_or_source or '').lower()
    proj = 'KCNT1' if 'kcnt1' in sp else 'PTEN' if ('pten' in sp or sp == 'ctl') else sp.upper()
    nums = re.findall(r'\d+', str(mouse or '').lower().replace('kcnt1', ''))
    return '%s/%s' % (proj, nums[-1]) if nums else None


def lab_table():
    if not _LAB and os.path.exists(LAB_JSON):
        for g, r in json.load(open(LAB_JSON)).items():
            if r.get('unit') and r.get('source'):
                _LAB[(r['source'], r['unit'])] = r
    return _LAB


LAB_FOLDS_JSON = os.path.join(cfg.V3, 'lab_folds.json')


def lab_folds(k=4):
    """Mouse -> fold. Frozen in v3/lab_folds.json (12-16 review: recomputing it from whatever lab_labels.json holds
    would silently move mice between folds when a recording is added, and every finished run's held-out set with them).
    A mouse not in the frozen file has no fold and is left out of the lab track until the folds are re-made on purpose."""
    if os.path.exists(LAB_FOLDS_JSON):
        fz = json.load(open(LAB_FOLDS_JSON))
        if int(fz.get('k', k)) != int(k):
            raise ValueError('lab_folds.json holds %s folds, not %s' % (fz.get('k'), k))
        return {m: int(f) for m, f in fz['folds'].items()}
    mice = sorted({(r['project'], r['mouse']) for r in lab_table().values()})
    return {m: i % k for i, (_, m) in enumerate(mice)}


def lab_index(k=4, root=None):
    root = root or cfg.SHARDS
    folds = lab_folds(k)
    out = []
    for (src, unit), r in sorted(lab_table().items()):
        d = os.path.join(root, src, unit)
        mp = os.path.join(d, 'meta.json')
        if not os.path.exists(mp):
            continue
        if exclusions().get((src, unit)) in ('excluded', 'pending'):
            continue
        if r['mouse'] not in folds:  # not in the frozen folds: out of the lab track until they are re-made
            continue
        m = json.load(open(mp))
        out.append({'dir': d, 'source': src, 'unit': unit, 'subject': 'lab/' + r['mouse'], 'pretrain_only': False,
                    'tier': 'A', 'n_rows': m['n_rows'], 'n_windows': m.get('n_windows', 0),
                    'n_fast': m.get('n_fast', 0), 'lfp': m.get('lfp', True), 'nyquist': m.get('nyquist_hz', 625.0),
                    'error_um': LAB_ERROR_UM, 'precision': None, 'family': family(m), 'flags': [], 'test': False,
                    'fold': folds[r['mouse']], 'lab': True, 'mouse': r['mouse'], 'project': r['project'],
                    'mouse_key': mouse_key(r['project'], r['mouse'])})
    # one recording per mouse: two sessions of a mouse in different folds would put the mouse on both sides
    keys = [x['mouse_key'] for x in out]
    if len(keys) != len(set(keys)):
        raise ValueError('lab_labels.json holds more than one recording of a mouse: %s' %
                         sorted({k for k in keys if keys.count(k) > 1}))
    return out


def check_allowed(source, unit, purpose='train'):
    """Raise unless this recording may be read for this purpose ('train' covers everything that shapes a model;
    'score' only scores a frozen one, and is allowed only for score_only recordings)."""
    st = exclusions().get((source, unit))
    if st in ('excluded', 'pending'):
        raise ExcludedRecording('%s/%s is %s in EXCLUDED_MUTANTS.csv and may not be read' % (source, unit, st))
    if purpose == 'lab':
        if (source, unit) not in lab_table():
            raise ExcludedRecording('%s/%s has no curated lab placement' % (source, unit))
        return
    if st == 'score_only' and purpose != 'score':
        raise ExcludedRecording('%s/%s is score_only: it may only score a finished model' % (source, unit))
    if st == 'pretrain_ok' and purpose != 'pretrain':
        raise ExcludedRecording('%s/%s is confirmed for no-label pretraining only' % (source, unit))


def build_index(root=None, include_never=False):
    """include_never: also list the never-train sources (for scoring them with a finished model only).
    Recordings on the exclusion list are never listed (excluded, pending), or only with include_never
    (score_only)."""
    root = root or cfg.SHARDS
    excl = exclusions()
    test = set()
    tp = os.path.join(cfg.V3, 'test_set.json')
    if os.path.exists(tp):
        test = set(json.load(open(tp))['all_mice'])
    out = []
    for src in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        if src in NEVER_TRAIN and not include_never:
            continue
        d = os.path.join(root, src)
        for u in sorted(os.listdir(d)):
            if u.endswith('.partial'):
                continue
            mp = os.path.join(d, u, 'meta.json')
            if not os.path.exists(mp):
                continue
            m = json.load(open(mp))
            st = excl.get((src, m['unit']))
            if st in ('excluded', 'pending') or (st == 'score_only' and not include_never):
                continue
            spec = m.get('spec', {})
            subj = spec.get('subject', src + '/' + u)
            flags = spec.get('flags', []) or []
            out.append({'dir': os.path.join(d, u), 'source': src, 'unit': m['unit'], 'subject': subj,
                        'pretrain_only': 'pretrain-only' in flags or st == 'pretrain_ok',
                        'tier': spec.get('tier', 'D'), 'n_rows': m['n_rows'], 'n_windows': m.get('n_windows', 0),
                        'n_fast': m.get('n_fast', 0), 'lfp': m.get('lfp', True), 'nyquist': m.get('nyquist_hz', 625.0),
                        'error_um': float(spec.get('error_um') or 150.0), 'precision': spec.get('precision'),
                        'family': family(m), 'flags': spec.get('flags', []), 'test': subj in test,
                        'fold': mouse_fold(subj)})
    return out


def soft_layer_targets(layer, depth, error_um, n_cls=N_LAYER):
    """Each labeled row's target spreads over rows within the label error: a Gaussian along depth."""
    R = len(layer)
    T = np.zeros((R, n_cls), np.float32)
    lab = layer >= 0
    if not lab.any():
        return T, np.zeros(R, np.float32)
    sig = max(10.0, 0.5 * float(error_um))
    dd = depth[:, None] - depth[None, lab]
    w = np.exp(-0.5 * (dd / sig) ** 2)
    oh = np.zeros((lab.sum(), n_cls), np.float32)
    oh[np.arange(lab.sum()), layer[lab]] = 1.0
    T = w @ oh
    s = T.sum(axis=1, keepdims=True)
    T = np.where(s > 0, T / np.maximum(s, 1e-9), 0)
    # rows far from every labeled row get no layer target
    near = np.min(np.abs(dd), axis=1) <= 2 * sig
    return T.astype(np.float32), near.astype(np.float32)


class Unit:
    def __init__(self, rec, purpose='train'):
        check_allowed(rec['source'], rec['unit'], purpose)  # the hard check, whatever listed this recording
        self.rec = rec
        d = rec['dir']
        self.meta = json.load(open(os.path.join(d, 'meta.json')))
        r = np.load(os.path.join(d, 'rows.npz'))
        self.depth = np.asarray(r['depth_um'], np.float32)
        self.bad = np.asarray(r['bad'], bool)
        self.layer = np.asarray(r['layer'], int)
        self.sub = np.asarray(r['subfield'], int)
        self.reg = np.asarray(r['region'], int)
        self.grid_row = np.asarray(r['grid_row'], int)
        if rec.get('lab'):  # our lab's curated layers replace the shard's (empty) labels
            C = labels.common()
            names = lab_table()[(rec['source'], rec['unit'])]['layers']
            n = len(self.layer)
            self.layer = np.full(n, -1, int)
            self.sub = np.full(n, -1, int)
            self.reg = np.full(n, -1, int)
            for i, nm in enumerate(names[:n]):
                if nm is None:
                    continue
                self.layer[i] = C.CI[nm]
                s_ = labels.CLASS_TO_SUB[nm]
                self.sub[i] = labels.SI[s_]
                self.reg[i] = labels.RI[labels.SUB_TO_REGION[s_]]
        # a probe-level region claim ("CA1", "dentate gyrus": the probe passes through it somewhere), used only
        # where no row has a subfield label (multiple-instance loss in model.losses)
        rc = self.meta.get('region_claim') or {}
        cs = rc.get('subfield')
        self.claim_sub = int(cs) if (cs is not None and int(cs) >= 0 and not (self.sub >= 0).any()) else -1
        self.soft, self.soft_w = soft_layer_targets(self.layer, self.depth, rec['error_um'])
        # the window arrays are memory maps opened lazily in whichever process reads them: Python 3.14 starts
        # DataLoader workers with forkserver, which pickles the dataset, and a pickled memmap carries the whole
        # file (that filled 128 GB on 2026-12-14)
        self._lfp_path = os.path.join(d, 'win_lfp.npy') if rec['lfp'] else None
        fp = os.path.join(d, 'win_fast.npy')
        self._fast_path = fp if os.path.exists(fp) else None
        self._lfp = self._fast = None
        # candidate tracks of an atlas-labelled probe (tools/candidate_tracks.py; TRACK_ANCHORED.md 1a), loaded
        # lazily like the windows
        tp = os.path.join(cfg.ROOT, 'tracks', rec['source'], rec['unit'] + '.npz')
        self._tracks_path = tp if (rec.get('tier') in ('B', 'C') and os.path.exists(tp)) else None
        self._tracks = None
        w = np.load(os.path.join(d, 'windows.npz'))
        self.fast_index = np.asarray(w['fast_index'], int)
        self.feat = None
        self.lm = {}
        self.anchors = {}
        fpth = os.path.join(d, 'features.npz')
        if os.path.exists(fpth):
            z = np.load(fpth, allow_pickle=False)
            F = np.asarray(z['F'], np.float32)
            names = [str(n) for n in z['names']]
            self.feat_names = names
            g = np.clip(self.grid_row, 0, len(F) - 1)
            self.feat = F[g]
            info = json.loads(str(z['info']))
            gd = np.asarray(z['depth'], float)
            # extra markers (sexton/enrich.py: theta-nested gamma and ICA loadings), per native row; NaN when
            # a shard has not been enriched, so the feature set has the same width everywhere
            from .enrich import NAMES as EXTRA_NAMES
            ep = os.path.join(d, 'extra.npz')
            Fx = np.full((len(self.depth), len(EXTRA_NAMES)), np.nan, np.float32)
            if os.path.exists(ep):
                ze = np.load(ep)
                if [str(n) for n in ze['names']] == EXTRA_NAMES and ze['F'].shape[0] == len(self.depth):
                    Fx = np.asarray(ze['F'], np.float32)
            # spike-sorted units per row (sexton/units_feats.py), NaN where the source published no sort
            from .units_feats import NAMES as UNIT_NAMES
            up = os.path.join(d, 'units.npz')
            Fu = np.full((len(self.depth), len(UNIT_NAMES)), np.nan, np.float32)
            if os.path.exists(up):
                zu = np.load(up)
                if [str(n) for n in zu['names']] == UNIT_NAMES and zu['F'].shape[0] == len(self.depth):
                    Fu = np.asarray(zu['F'], np.float32)
            # sharp-wave and theta waveforms per row (sexton/enrich.py, wave.npz)
            from .enrich import WAVE_NAMES
            wp = os.path.join(d, 'wave.npz')
            Fw = np.full((len(self.depth), len(WAVE_NAMES)), np.nan, np.float32)
            if os.path.exists(wp):
                zw = np.load(wp)
                if [str(n) for n in zw['names']] == WAVE_NAMES and zw['F'].shape[0] == len(self.depth):
                    Fw = np.asarray(zw['F'], np.float32)
            self.feat = np.concatenate([self.feat, Fx, Fu, Fw], axis=1)
            self.feat_names = names + list(EXTRA_NAMES) + list(UNIT_NAMES) + list(WAVE_NAMES)
            if VIEW_OPTS.get('extra2'):  # round 6: more markers from the literature (sexton/enrich2.py)
                from .enrich2 import NAMES as E2_NAMES
                e2 = os.path.join(d, 'extra2.npz')
                F2 = np.full((len(self.depth), len(E2_NAMES)), np.nan, np.float32)
                if os.path.exists(e2):
                    z2 = np.load(e2)
                    if [str(n) for n in z2['names']] == list(E2_NAMES) and z2['F'].shape[0] == len(self.depth):
                        F2 = np.asarray(z2['F'], np.float32)
                self.feat = np.concatenate([self.feat, F2], axis=1)
                self.feat_names = self.feat_names + list(E2_NAMES)
            for k, gr in (info.get('landmarks') or {}).items():
                if k in LANDMARKS and gr is not None and 0 <= gr < len(gd):
                    self.lm[k] = int(np.argmin(np.abs(self.depth - gd[gr])))
            # physiological anchors (sexton/anchors.py): landmark depth (um from the top row) and confidence,
            # v2's landmarks plus the ones found in the enrichment columns (A02, A14, A15)
            from .anchors import detect_extra, unit_anchors
            lm_um = {k: float(gd[gr]) for k, gr in (info.get('landmarks') or {}).items()
                     if gr is not None and 0 <= gr < len(gd)}
            self.anchors = unit_anchors(info, gd, detect_extra(self.depth, self.feat_names, self.feat, lm_um))

    @property
    def lfp(self):
        if self._lfp is None and self._lfp_path:
            self._lfp = np.load(self._lfp_path, mmap_mode='r')
        return self._lfp

    @property
    def fast(self):
        if self._fast is None and self._fast_path:
            self._fast = np.load(self._fast_path, mmap_mode='r')
        return self._fast

    @property
    def tracks(self):
        """(seqs (K, R) int8, logprior (K,)) or None. With ANCHOR_DV_GUESS set, each candidate's prior also scores
        how well its layers sit on this probe's detected landmarks (TRACK 3: the anchor-based depth guess)."""
        if self._tracks is None and getattr(self, '_tracks_path', None):
            z = np.load(self._tracks_path)
            seqs, lp = np.asarray(z['seqs'], np.int8), np.asarray(z['logprior'], np.float32)
            if ANCHOR_DV_GUESS and getattr(self, 'anchors', None):
                lp = lp + anchor_track_score(seqs, self.depth, self.anchors, ANCHOR_DV_GUESS)
            self._tracks = (seqs, lp)
        return self._tracks

    def __getstate__(self):
        st = dict(self.__dict__)
        st['_lfp'] = None
        st['_fast'] = None
        st['_tracks'] = None
        return st


def fake_convention(u, cls_name, shift_um, widen, shift_sd_um, rng, C):
    """Hand-label-style fake-error test (TRACK 5a): move one class's band in this unit's labels by shift_um and
    widen it by the factor widen about its centre (taking rows from its neighbours, or giving them back), then
    slide the whole label sequence by a random per-probe shift (SD shift_sd_um, whole rows). Returns the probe
    shift in rows, so a run can be checked against it. Training labels only: development scores use the truth."""
    lay = u.layer.copy()
    depth = u.depth.astype(float)
    k = C.CI[cls_name]
    rows = np.flatnonzero(lay == k)
    if len(rows):
        top, bot = depth[rows[0]], depth[rows[-1]]
        mid, half = 0.5 * (top + bot) + shift_um, 0.5 * (bot - top) * widen
        old = lay.copy()
        inside = (depth >= mid - half) & (depth <= mid + half) & (old >= 0)
        lay[inside] = k
        vac = (old == k) & ~inside  # rows the band left: the class on that side takes them
        for r in np.flatnonzero(vac):
            nb = [j for j in (r - 1, r + 1) if 0 <= j < len(lay) and old[j] not in (k, -1)]
            lay[r] = old[nb[0]] if nb else -1
    sh = int(round(rng.normal(0.0, shift_sd_um) / max(1.0, float(np.median(np.diff(depth)))))) if shift_sd_um else 0
    if sh:
        lay = np.roll(lay, sh)
        if sh > 0:
            lay[:sh] = -1
        else:
            lay[sh:] = -1
    u.layer = lay
    u.soft, u.soft_w = soft_layer_targets(u.layer, u.depth, u.rec['error_um'])
    return sh


def _first_run(mask):
    idx = np.flatnonzero(mask)
    if not len(idx):
        return None
    return np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1)[0]


def shift_labels(u, ca1_um, dg_um, C):
    """Move an atlas probe's labels by its source's physiological offset (tools/source_offsets.py; train.py
    --atlas-offsets): ca1_um at and above the labelled pyramidale centre, dg_um at and below the labelled
    fissure, linear in between (positive = deeper). A probe with only one of the two references takes that
    side's offset throughout; one with neither is left as published. Layer, subfield and region labels move
    together and the soft targets are rebuilt. Training labels only: development units keep the published
    labels. Returns (offset at the top row, offset at the bottom row) in um, or None when nothing moved."""
    depth = u.depth.astype(float)
    lay = u.layer
    sp = _first_run(lay == C.CI['ca1sp'])
    c_sp = float(depth[sp].mean()) if sp is not None else None
    c_fis = None
    slm = _first_run(lay == C.CI['ca1slm'])
    if slm is not None:
        below = np.flatnonzero((lay == C.CI['ml_up']) & (np.arange(len(lay)) > slm[-1]))
        if len(below):
            c_fis = 0.5 * float(depth[slm[-1]] + depth[below[0]])
    if c_sp is None and c_fis is None:
        return None
    if c_sp is not None and c_fis is not None and c_fis > c_sp:
        off = np.interp(depth, [c_sp, c_fis], [ca1_um, dg_um])
    elif c_sp is not None:
        off = np.full(len(depth), float(ca1_um))
    else:
        off = np.full(len(depth), float(dg_um))
    if not np.any(np.abs(off) > 0):
        return None
    pitch = float(np.median(np.diff(depth))) if len(depth) > 1 else 20.0
    src = depth - off  # the published label that now belongs at each row
    j = np.clip(np.searchsorted(depth, src), 1, len(depth) - 1)
    j = np.where(np.abs(depth[j - 1] - src) <= np.abs(depth[j] - src), j - 1, j)
    ok = np.abs(depth[j] - src) <= 0.5 * pitch + 1e-6
    for k in ('layer', 'sub', 'reg'):
        old = getattr(u, k)
        setattr(u, k, np.where(ok, old[j], -1).astype(old.dtype))
    u.soft, u.soft_w = soft_layer_targets(u.layer, u.depth, u.rec['error_um'])
    return float(off[0]), float(off[-1])


class FeatureNorm:
    """Robust per-feature centre and scale of the v2 summary features, from training units."""

    def __init__(self, names=None, med=None, iqr=None):
        self.names, self.med, self.iqr = names, med, iqr

    @staticmethod
    def fit(units, max_units=400, seed=0):
        rng = np.random.default_rng(seed)
        pick = [u for u in units if u.feat is not None]
        if not pick:
            return FeatureNorm()
        pick = [pick[i] for i in rng.permutation(len(pick))[:max_units]]
        names = pick[0].feat_names
        X = np.concatenate([u.feat for u in pick if u.feat_names == names], 0)
        med = np.nanmedian(X, axis=0)
        iqr = np.nanpercentile(X, 75, axis=0) - np.nanpercentile(X, 25, axis=0)
        med = np.where(np.isfinite(med), med, 0).astype(np.float32)
        iqr = np.where(np.isfinite(iqr) & (iqr > 1e-6), iqr, 1.0).astype(np.float32)
        return FeatureNorm(names, med, iqr)

    def apply(self, F, names):
        if self.names is None or names != self.names:
            Z = np.zeros((len(F), len(self.names or [])), np.float32)
            return Z, np.zeros_like(Z)
        m = np.isfinite(F)
        Z = np.where(m, (F - self.med) / self.iqr, 0).astype(np.float32)
        return np.clip(Z, -8, 8), m.astype(np.float32)

    def state(self):
        return {'names': self.names, 'med': None if self.med is None else self.med.tolist(),
                'iqr': None if self.iqr is None else self.iqr.tolist()}

    @staticmethod
    def from_state(s):
        return FeatureNorm(s['names'], None if s['med'] is None else np.asarray(s['med'], np.float32),
                           None if s['iqr'] is None else np.asarray(s['iqr'], np.float32))


_LP = None


def lowpass_1k(X):
    """The 1 kHz view: a 400 Hz low-pass (the band above 500 Hz is then marked absent)."""
    global _LP
    if _LP is None:
        _LP = signal.butter(6, 400.0, fs=cfg.FS, output='sos')
    return signal.sosfiltfilt(_LP, X, axis=-1).astype(np.float32)


def _crop_ca1(u, rows, rng):
    """A CA1-only view (VIEW_OPTS crop_ca1): a sample holding CA1's lacunosum-moleculare and the dentate below it
    is cut 0-2 rows above its first dentate row, so the model also sees probes that stop above the fissure."""
    from .labels import common
    CI = common().CI
    lay = u.layer[rows]
    slm = np.flatnonzero(lay == CI['ca1slm'])
    if not len(slm):
        return rows
    dg = np.flatnonzero(np.isin(lay, [CI['ml_up'], CI['gcl'], CI['hil']]))
    dg = dg[dg > slm[0]]
    if not len(dg):
        return rows
    cut = int(dg[0]) - int(rng.integers(0, 3))
    return rows[:cut] if cut >= 16 else rows


def _resample_pitch(s, rng, r_max, lo=0.7, hi=1.5):
    """Round 6 pitch augmentation (VIEW_OPTS pitch_aug): the sample's rows re-sampled to a new contact spacing
    (x lo to x hi of its own, kept within 10-80 um) from a random offset. The LFP goes through a natural cubic
    spline along depth over the good rows (smooth second derivative, so the model's CSD stays meaningful); the
    fast envelopes are interpolated linearly; labels, features and bad flags take the nearest original row;
    landmark rows, labelled borders and anchors move with the new frame."""
    if len(s.get('cand_lp', [])):
        return s
    d = s['depth'].astype(np.float64)
    n = len(d)
    if n < 8:
        return s
    p = float(np.median(np.diff(d)))
    p2 = float(np.clip(p * np.exp(rng.uniform(np.log(lo), np.log(hi))), 10.0, 80.0))
    off = float(rng.uniform(0.0, p2))
    nd = np.arange(off, d[-1] + 1e-6, p2)
    if len(nd) < 8:
        return s
    if len(nd) > r_max:
        a = int(rng.integers(0, len(nd) - r_max + 1))
        nd = nd[a:a + r_max]
    bad = s['bad'] > 0
    j = np.clip(np.searchsorted(d, nd), 1, n - 1)
    j = np.where(np.abs(d[j - 1] - nd) <= np.abs(d[j] - nd), j - 1, j)
    X = s['lfp']
    if np.any(X):
        if (~bad).sum() < 4:
            return s
        from scipy.interpolate import CubicSpline
        Xn = CubicSpline(d[~bad], X[~bad], axis=0, bc_type='natural', extrapolate=True)(nd).astype(np.float32)
    else:
        Xn = np.zeros((len(nd), X.shape[1]), np.float32)
    i1 = np.clip(np.searchsorted(d, nd), 1, n - 1)
    i0 = i1 - 1
    w = np.clip((nd - d[i0]) / np.maximum(d[i1] - d[i0], 1e-9), 0, 1)
    F = s['fast']
    Fn = (F[i0] * (1 - w)[:, None, None] + F[i1] * w[:, None, None]).astype(np.float32)
    nbad = bad[j]
    Xn[nbad] = 0.0
    out = dict(s)
    out['lfp'], out['fast'] = Xn, Fn
    for k in ('feat', 'fmask', 'soft', 'soft_w', 'layer', 'sub', 'reg'):
        out[k] = s[k][j]
    out['bad'] = nbad.astype(np.float32)
    o = nd[0]
    out['depth'] = (nd - o).astype(np.float32)
    lm = np.full_like(s['lm'], -1)
    for i, r in enumerate(s['lm']):
        if r >= 0:
            k = int(np.argmin(np.abs(nd - d[r])))
            if abs(nd[k] - d[r]) <= p2:
                lm[i] = k
    out['lm'] = lm
    span = nd[-1] - o
    for k in ('cv_bd', 'anc_d'):
        v = s[k] - o
        out[k] = np.where((v >= 0) & (v <= span), v, np.nan).astype(np.float32)
    out['cv_bt'] = np.where(np.isfinite(out['cv_bd']), s['cv_bt'], -1)
    out['anc_w'] = np.where(np.isfinite(out['anc_d']), s['anc_w'], 0.0).astype(np.float32)
    out['meta'] = s['meta'].copy()
    out['meta'][5] = p2 / 50.0
    out['n'] = len(nd)
    if s.get('shift_sd'):
        out['shift_sd'] = s['shift_sd'] * p / p2
    return out


def make_sample(u, wi, rng, train=True, n_feat=0, norm=None, views=True, r_max=R_MAX, no_raw=False, shift_um=None,
                cand=False, layer_tiers=None, labs=None, no_layer_sources=()):
    """One training example as a dict of numpy arrays (rows padded to r_max by the collate step).
    no_raw: hide the LFP and fast streams (the "features only" arm of round 1)."""
    R = len(u.depth)
    rows = np.arange(R)
    view = {'sparse': 1, 'lowpass': False, 'hide_fast': no_raw, 'hide_lfp': no_raw, 'car': False}
    if train and views:
        pitch = float(np.median(np.diff(u.depth))) if R > 1 else 20.0
        p = rng.random()
        if pitch <= 25 and p < 0.15:
            view['sparse'] = 2
        elif pitch <= 25 and p < 0.18:
            view['sparse'] = 10
        view['lowpass'] = rng.random() < 0.12
        view['car'] = rng.random() < 0.3
        view['hide_fast'] = no_raw or rng.random() < 0.3
        view['hide_lfp'] = no_raw or ((u.fast is not None) and rng.random() < 0.1)
    limited = bool(train and views and VIEW_OPTS.get('limited', 0) > 0 and rng.random() < VIEW_OPTS['limited'])
    if limited:
        pitch = float(np.median(np.diff(u.depth))) if R > 1 else 20.0
        view['lowpass'] = True
        view['hide_fast'] = True
        view['car'] = rng.random() < 0.5
        if pitch <= 30 and rng.random() < 0.5:
            view['sparse'] = int(rng.choice([2, 3]))
    if VIEW_OPTS.get('lowpass_all'):
        view['lowpass'] = True
    rows = rows[::view['sparse']]
    # crop to r_max rows, preferring stretches with labeled rows
    n = len(rows)
    if n > r_max:
        if train:
            lab = np.flatnonzero((u.layer[rows] >= 0) | (u.sub[rows] >= 0))
            if len(lab) and rng.random() < 0.8:
                c = int(rng.choice(lab))
                a = int(np.clip(c - rng.integers(0, r_max), 0, n - r_max))
            else:
                a = int(rng.integers(0, n - r_max + 1))
        else:
            a = max(0, (n - r_max) // 2)
        rows = rows[a:a + r_max]
    if train and views and rng.random() < 0.25 and len(rows) > 64:  # the H3 view
        a = int(rng.integers(0, len(rows) - 64 + 1))
        rows = rows[a:a + 64]
    if train and views and VIEW_OPTS.get('crop_ca1', 0) > 0 and rng.random() < VIEW_OPTS['crop_ca1']:
        rows = _crop_ca1(u, rows, rng)
    n = len(rows)
    has_lfp = u.lfp is not None and not view['hide_lfp']
    if has_lfp:
        X = np.asarray(u.lfp[wi][rows], np.float32) * (cfg.LFP_SCALE * 1e6)  # microvolts
        if view['lowpass']:
            X = lowpass_1k(X)
        if view['car']:
            X = X - X.mean(axis=0, keepdims=True)
        X[u.bad[rows]] = 0.0
        amp = float(np.median(np.abs(X[~u.bad[rows]]))) if (~u.bad[rows]).any() else 1.0
        amp = max(amp, 1e-3)
        if train:
            X = X * float(np.exp(rng.normal(0, 0.2)))
        X = X / amp
    else:
        X = np.zeros((n, cfg.WIN_N), np.float32)
        amp = 1.0
    # the band the LFP stream carries: a source band-limited below our 1,250 Hz stream keeps its own limit;
    # anything recorded faster (IBL's 2.5 kHz LF band, raw 30 kHz) went through the same anti-alias step and is
    # the same input, so the value is capped at 1,250 (12-14: raw 30 kHz PTEN files gave 24 against a training
    # range of 0.8-2, and every PTEN reading came out as noise)
    nyq = 500.0 if view['lowpass'] else min(float(u.rec.get('nyquist') or 625.0), 1250.0)
    fast = np.zeros((n, 2, cfg.WIN_FAST_N), np.float32)
    has_fast = False
    if u.fast is not None and not view['hide_fast']:
        j = np.flatnonzero(u.fast_index == wi) if u.lfp is not None else np.array([wi])
        if len(j):
            Fw = np.asarray(u.fast[int(j[0])][:, rows], np.float32)  # (2, n, T)
            fast = np.log1p(np.maximum(Fw, 0)).transpose(1, 0, 2).astype(np.float32)
            has_fast = True
    if norm is not None and u.feat is not None:
        feat, fmask = norm.apply(u.feat[rows], u.feat_names)
        if train and views and (limited or rng.random() < 0.5):
            # half the time, no spike sort: most sources (and our own recordings) have none, so the model must
            # not lean on one where it happens to exist
            uc = [i for i, nm in enumerate(u.feat_names) if nm.startswith('units_')]
            feat[:, uc] = 0.0
            fmask[:, uc] = 0.0
    else:
        feat = np.zeros((n, n_feat), np.float32)
        fmask = np.zeros((n, n_feat), np.float32)
    depth = u.depth[rows] - u.depth[rows][0]
    # the sample's labelled borders (depth in the sample frame, type = upper class x 16 + lower class): TRACK 1b
    cv_bd = np.full(MAX_BORDERS, np.nan, np.float32)
    cv_bt = np.full(MAX_BORDERS, -1, np.int64)
    ls = u.layer[rows]
    nbd = 0
    for i in range(len(ls) - 1):
        if ls[i] >= 0 and ls[i + 1] >= 0 and ls[i] != ls[i + 1] and nbd < MAX_BORDERS:
            cv_bd[nbd] = 0.5 * (depth[i] + depth[i + 1])
            cv_bt[nbd] = int(ls[i]) * N_LAYER + int(ls[i + 1])
            nbd += 1
    from .anchors import ORDER as ANC
    anc_d = np.full(len(ANC), np.nan, np.float32)
    anc_w = np.zeros(len(ANC), np.float32)
    lo_d, hi_d = float(u.depth[rows][0]), float(u.depth[rows][-1])
    e_um = float(VIEW_OPTS.get('anchor_edge_rows', 0) or 0) * (float(np.median(np.diff(u.depth[rows])))
                                                              if len(rows) > 1 else 20.0)
    for aid, (dd, ww) in getattr(u, 'anchors', {}).items():
        if lo_d + e_um <= dd <= hi_d - e_um:  # only landmarks inside the sample's rows (and off its ends)
            anc_d[ANC.index(aid)] = dd - lo_d
            anc_w[ANC.index(aid)] = ww
    lm = np.full(len(LANDMARKS), -1, int)
    for k, r in u.lm.items():
        hit = np.flatnonzero(rows == r)
        if len(hit):
            lm[LANDMARKS.index(k)] = int(hit[0])
    tw = TIER_W.get(u.rec['tier'], 0.0)
    if u.rec['tier'] == 'B' and str(u.rec.get('precision')) == 'Absolute':
        tw = 1.0
    lw = u.meta.get('spec', {}).get('label_weight')
    if lw is not None:  # a source-specific weight (e.g. the Buzsaki lab's channel calls: 0.6)
        tw = float(lw)
    if layer_tiers is not None and u.rec['tier'] not in layer_tiers:
        tw = 0.0  # arm A: this tier trains the subfield and region heads only
    if no_layer_sources and u.rec['source'] in no_layer_sources:
        tw = 0.0  # this lab's layer borders are left out; its subfield and region labels still train
    s = _sample_dict(u, rows, X, fast, feat, fmask, depth, lm, tw, has_lfp, has_fast, nyq, amp, R, view, shift_um,
                     anc_d, anc_w, labs, cv_bd, cv_bt, cand, n)
    if train and views and VIEW_OPTS.get('pitch_aug', 0) > 0 and rng.random() < VIEW_OPTS['pitch_aug']:
        s = _resample_pitch(s, rng, r_max)
    return s


def _sample_dict(u, rows, X, fast, feat, fmask, depth, lm, tw, has_lfp, has_fast, nyq, amp, R, view, shift_um,
                 anc_d, anc_w, labs, cv_bd, cv_bt, cand, n):
    return {'lfp': X.astype(np.float32), 'fast': fast, 'feat': feat, 'fmask': fmask,
            'depth': depth.astype(np.float32), 'bad': u.bad[rows].astype(np.float32),
            'soft': u.soft[rows], 'soft_w': u.soft_w[rows] * tw, 'layer': u.layer[rows],
            'sub': u.sub[rows], 'reg': u.reg[rows], 'lm': lm,
            'meta': np.array([float(has_lfp), float(has_fast), nyq / 625.0, np.log(amp + 1.0) / 6.0,
                              float(u.rec['family']), np.median(np.diff(depth)) / 50.0 if n > 1 else 0.4],
                             np.float32),
            # the claim holds only when every row of the probe is in the sample
            'claim': int(u.claim_sub) if (n == R and view['sparse'] == 1) else -1,
            # how far (rows, one SD) this sample's labels may slide in the shift-tolerant loss: atlas labels
            # carry each probe's registration error; hand labels never slide
            'shift_sd': (float((shift_um or {}).get(u.rec['tier'], 0.0)) /
                         max(1.0, float(np.median(np.diff(depth))) if n > 1 else 20.0)),
            'anc_d': anc_d, 'anc_w': anc_w,
            'lab': (labs.index(u.rec['source']) if (labs and u.rec['source'] in labs and u.rec['tier'] == 'A') else -1),
            'cv_bd': cv_bd, 'cv_bt': cv_bt,
            # candidate label sequences for this sample's rows (atlas probes, with --cand-tracks)
            'cand': (u.tracks[0][:, rows] if (cand and getattr(u, 'tracks', None) is not None)
                     else np.zeros((0, n), np.int8)),
            'cand_lp': (u.tracks[1] if (cand and getattr(u, 'tracks', None) is not None)
                        else np.zeros(0, np.float32)),
            # the training source, for the domain head (train.py --dann); -1 = not a training source
            'src': SRC_IDS.get(u.rec['source'], -1),
            'n': n}


def collate(samples, r_max=R_MAX):
    B = len(samples)
    nf = samples[0]['feat'].shape[1]
    out = {'lfp': np.zeros((B, r_max, cfg.WIN_N), np.float32),
           'fast': np.zeros((B, r_max, 2, cfg.WIN_FAST_N), np.float32),
           'feat': np.zeros((B, r_max, nf), np.float32), 'fmask': np.zeros((B, r_max, nf), np.float32),
           'depth': np.zeros((B, r_max), np.float32), 'rowmask': np.zeros((B, r_max), np.float32),
           'bad': np.ones((B, r_max), np.float32), 'soft': np.zeros((B, r_max, N_LAYER), np.float32),
           'soft_w': np.zeros((B, r_max), np.float32), 'layer': np.full((B, r_max), -1, np.int64),
           'sub': np.full((B, r_max), -1, np.int64), 'reg': np.full((B, r_max), -1, np.int64),
           'lm': np.full((B, len(LANDMARKS)), -1, np.int64), 'meta': np.zeros((B, 6), np.float32),
           'claim': np.full(B, -1, np.int64), 'shift_sd': np.zeros(B, np.float32), 'lab': np.full(B, -1, np.int64),
           'src': np.full(B, -1, np.int64),
           'cv_bd': np.full((B, MAX_BORDERS), np.nan, np.float32), 'cv_bt': np.full((B, MAX_BORDERS), -1, np.int64)}
    from .anchors import ORDER as ANC
    out['anc_d'] = np.full((B, len(ANC)), np.nan, np.float32)
    out['anc_w'] = np.zeros((B, len(ANC)), np.float32)
    kmax = max(1, max(len(s.get('cand_lp', [])) for s in samples))
    out['cand'] = np.full((B, kmax, r_max), -1, np.int64)
    out['cand_lp'] = np.full((B, kmax), -1e4, np.float32)
    for i, s in enumerate(samples):
        n = s['n']
        for k in ('lfp', 'fast', 'feat', 'fmask', 'depth', 'bad', 'soft', 'soft_w', 'layer', 'sub', 'reg'):
            out[k][i, :n] = s[k]
        if n < r_max:  # edge padding keeps the CSD of the last real row clean (padded rows are masked)
            out['lfp'][i, n:] = s['lfp'][n - 1]
            step = float(np.median(np.diff(s['depth']))) if n > 1 else 20.0
            out['depth'][i, n:] = s['depth'][n - 1] + step * np.arange(1, r_max - n + 1)
        out['rowmask'][i, :n] = 1.0
        out['lm'][i] = s['lm']
        out['meta'][i] = s['meta']
        out['claim'][i] = s.get('claim', -1)
        out['shift_sd'][i] = s.get('shift_sd', 0.0)
        out['lab'][i] = s.get('lab', -1)
        out['src'][i] = s.get('src', -1)
        if 'cv_bd' in s:
            out['cv_bd'][i] = s['cv_bd']
            out['cv_bt'][i] = s['cv_bt']
        if 'anc_d' in s:
            out['anc_d'][i] = s['anc_d']
            out['anc_w'][i] = s['anc_w']
        k = len(s.get('cand_lp', []))
        if k:
            out['cand'][i, :k, :n] = s['cand']
            out['cand_lp'][i, :k] = s['cand_lp']
    return out
