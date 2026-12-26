# -*- coding: utf-8 -*-
"""From a recording to a localization: build (the Sexton shard builder, exactly as training recordings were built),
enrich, read with a model bundle, decode in anatomical order, and describe the result.

Bundles live in models/<name>/ (manifest.json and one folder per member: weights.pt, args.json, feature_norm.json,
transitions.npy, member.json). A bundle of five fold models is read as an ensemble: the per-contact probabilities
are averaged and each member's own call is kept, so disagreement between them is visible.
"""
import json
import os
import time

import numpy as np

CLASS_LONG = {'ctx': 'neocortex', 'wm': 'white matter', 'alv': 'alveus', 'ca1so': 'CA1 oriens',
              'ca1sp': 'CA1 pyramidal layer', 'ca1sr': 'CA1 radiatum', 'ca1slm': 'CA1 lacunosum-moleculare',
              'ml_up': 'dentate molecular layer (upper blade)', 'gcl': 'dentate granule layer', 'hil': 'hilus',
              'ml_lo': 'dentate molecular layer (lower blade)', 'ca3': 'CA3', 'ca2': 'CA2', 'sub': 'subiculum',
              'th': 'thalamus', 'other': 'other / outside'}
SHORT = {'ctx': 'ctx', 'wm': 'wm', 'alv': 'alv', 'ca1so': 'so', 'ca1sp': 'sp', 'ca1sr': 'sr', 'ca1slm': 'slm',
         'ml_up': 'ml', 'gcl': 'gcl', 'hil': 'hil', 'ml_lo': 'ml2', 'ca3': 'CA3', 'ca2': 'CA2', 'sub': 'sub',
         'th': 'th', 'other': 'oth'}


def classes():
    from sexton import labels
    return list(labels.common().CLASSES)


# ------------------------------------------------------------------------------------------------ build
def safe_id(text):
    import re
    s = re.sub(r'[^A-Za-z0-9_.-]+', '_', str(text)).strip('_')
    return s[:120] or 'recording'


def build(det, probe, opts, progress=lambda *a: None, stop=lambda: False):
    """Build the shard for a dropped recording in the workspace. Returns the shard folder."""
    from sexton import cfg, shard, enrich, enrich2
    from . import readers
    if det['kind'] == 'shard':
        return det['path']
    uid = opts.get('uid') or safe_id(os.path.basename(det['path'].rstrip('\\/')) + '_' + time.strftime('%Y%m%d-%H%M%S'))
    reader = readers.make_reader(det, probe)
    if opts.get('find_awake'):
        reader.state_filter = 'lfp_emg'
    quick = opts.get('mode') == 'quick'
    old = (cfg.STREAM_S, cfg.N_WIN)
    cfg.STREAM_S = 300.0 if quick else 1200.0
    cfg.N_WIN = 60 if quick else 160
    n_fast = 40 if quick else 120
    is_h3 = int(len(reader.rows)) == 64 and abs(float(probe.get('pitch_um', 20)) - 20.0) < 0.5
    unit = {'unit': uid, 'source': 'localizer', 'tier': 'none', 'subject': 'localizer/' + uid, 'session': uid,
            'probe': probe.get('name', 'probe'), 'label_kind': 'none', 'error_um': None, 'precision': None,
            'probe_model': ('Cambridge H3 64 x 20 um' if is_h3 else
                            'linear silicon %d x %g um' % (len(reader.rows), float(probe.get('pitch_um', 20)))),
            'state': 'awake (assumed)' if not opts.get('find_awake') else 'awake by the LFP/EMG rule',
            'include': True, 'flags': ['localizer'], 'n_fast': n_fast, 'rows': reader.rows,
            'origin': det['path']}
    # progress: count the chunks the builder reads
    orig_read = reader.read
    plan = shard.plan_chunks(reader.awake, reader.fs, total_s=cfg.STREAM_S * (2 if opts.get('find_awake') else 1))
    done = {'n': 0}

    def counted(s0, s1):
        done['n'] += 1
        progress('read', min(0.95, done['n'] / max(1, len(plan))),
                 'Reading and filtering the signal: piece %d of %d' % (done['n'], len(plan)))
        return orig_read(s0, s1)
    reader.read = counted
    try:
        progress('read', 0.0, 'Reading the recording')
        shard.build(unit, reader, stop=stop)
    finally:
        cfg.STREAM_S, cfg.N_WIN = old
    d = os.path.join(cfg.SHARDS, 'localizer', unit['unit'])
    progress('features', 0.5, 'Adding the theta-gamma, ICA and waveform markers')
    enrich.enrich(d)
    progress('features', 0.8, 'Adding the theta CSD, gamma coherence and spectral-slope markers')
    enrich2.enrich2(d)
    return d


def shard_rec(d):
    """The index entry data.Unit needs, for one shard folder."""
    from sexton import data as D
    m = json.load(open(os.path.join(d, 'meta.json')))
    spec = m.get('spec', {})
    return {'dir': d, 'source': m.get('source', 'localizer'), 'unit': m['unit'],
            'subject': spec.get('subject', 'localizer/' + m['unit']), 'pretrain_only': False,
            'tier': spec.get('tier', 'none'), 'n_rows': m['n_rows'], 'n_windows': m.get('n_windows', 0),
            'n_fast': m.get('n_fast', 0), 'lfp': m.get('lfp', True), 'nyquist': m.get('nyquist_hz', 625.0),
            'error_um': 150.0, 'precision': None, 'family': D.family(m), 'flags': spec.get('flags', []),
            'test': False, 'fold': -1}


# ------------------------------------------------------------------------------------------------ models
def bundles(models_dir):
    out = []
    for name in sorted(os.listdir(models_dir)) if os.path.isdir(models_dir) else []:
        mp = os.path.join(models_dir, name, 'manifest.json')
        if os.path.exists(mp):
            m = json.load(open(mp))
            m['path'] = os.path.join(models_dir, name)
            out.append(m)
    return out


_LOADED = {}


def load_member(mdir):
    if mdir in _LOADED:
        return _LOADED[mdir]
    import torch
    from sexton import runload
    torch.set_num_threads(max(1, (os.cpu_count() or 4) - 1))
    R = runload.load(mdir, 'weights.pt', dev=torch.device('cpu'))
    R['member'] = json.load(open(os.path.join(mdir, 'member.json')))
    R['trans'] = np.load(os.path.join(mdir, 'transitions.npy'))
    _LOADED[mdir] = R
    return R


def predict(shard_dir, bundle, n_windows=24, members=None, progress=lambda *a: None, stop=lambda: False):
    """Per-contact probabilities from each member and their mean."""
    from sexton import data as D, runload
    from sexton.train import predict_unit
    names = bundle['members'] if members is None else members
    Ps, used = [], []
    rec0 = shard_rec(shard_dir)
    fam_note = None
    for i, run in enumerate(names):
        if stop():
            raise InterruptedError('stopped')
        progress('model', i / max(1, len(names)), 'Reading with model %d of %d (%s)' % (i + 1, len(names), run))
        R = load_member(os.path.join(bundle['path'], run))
        fams = set(R['member'].get('trained_families') or [])
        rec = dict(rec0)
        fam = runload.family_for(rec['family'], fams) if fams else rec['family']
        if fam != rec['family']:
            fam_note = ('probe family %s never trained; read as %s' %
                        (D.FAMILIES[rec['family']], D.FAMILIES[fam]))
        rec['family'] = fam
        u = D.Unit(rec, purpose='score')  # the hard check (EXCLUDED_MUTANTS.csv) runs here too
        P = predict_unit(R['model'], u, R['norm'], R['n_feat'], R['dev'], n_windows=n_windows,
                         no_raw=R['args'].get('no_raw', False))
        Ps.append(P.astype(np.float32))
        used.append(run)
    progress('model', 1.0, 'Models done')
    return np.stack(Ps, 0), used, fam_note


def decode(P_members, bundle, depth):
    """Ensemble mean, the anatomical-order path (Viterbi with the members' own transition matrices, averaged),
    the bands along the path and the borders the lab reads."""
    from sexton import decode as DEC
    C = classes()
    P = P_members.mean(0)
    trans = np.mean([load_member(os.path.join(bundle['path'], r))['trans'] for r in bundle['members']
                     if os.path.join(bundle['path'], r) in _LOADED], axis=0)
    pitch = float(np.median(np.diff(depth))) if len(depth) > 1 else 20.0
    vp = DEC.viterbi(P, DEC.for_spacing(trans, pitch))
    call = P.argmax(1)
    member_calls = P_members.argmax(2)
    agree = (member_calls == vp[None, :]).mean(0)
    ent = -(P * np.log(np.maximum(P, 1e-9))).sum(1) / np.log(P.shape[1])
    bands = []
    i = 0
    while i < len(vp):
        j = i
        while j + 1 < len(vp) and vp[j + 1] == vp[i]:
            j += 1
        c = C[int(vp[i])]
        bands.append({'cls': c, 'name': CLASS_LONG.get(c, c), 'short': SHORT.get(c, c), 'first': i, 'last': j,
                      'top_um': float(depth[i] - pitch / 2), 'bottom_um': float(depth[j] + pitch / 2),
                      'centre_um': float(depth[i:j + 1].mean()), 'mean_p': float(P[i:j + 1, int(vp[i])].mean())})
        i = j + 1
    bd = borders(vp, depth, C)
    return {'P': P, 'path': vp, 'argmax': call, 'agree': agree, 'entropy': ent, 'bands': bands, 'borders': bd,
            'pitch': pitch}


def borders(vp, depth, C):
    CI = {c: i for i, c in enumerate(C)}
    pitch = float(np.median(np.diff(depth))) if len(depth) > 1 else 20.0
    out = {}

    def run_of(cls, first=True):
        rows = np.flatnonzero(vp == CI[cls])
        if not len(rows):
            return None
        runs = np.split(rows, np.flatnonzero(np.diff(rows) > 1) + 1)
        return runs[0] if first else max(runs, key=len)
    sp = run_of('ca1sp', first=False)
    out['sp_centre'] = None if sp is None else float(depth[sp].mean())
    f = [i for i in range(len(vp) - 1) if vp[i] == CI['ca1slm'] and vp[i + 1] in (CI['ml_up'], CI['gcl'])]
    out['fissure'] = float(0.5 * (depth[f[0]] + depth[f[0] + 1])) if f else None
    g = run_of('gcl')
    out['gcl_top'] = None if g is None else float(depth[g[0]] - pitch / 2)
    out['gcl_centre'] = None if g is None else float(depth[g].mean())
    h = run_of('hil', first=False)
    out['hilus_centre'] = None if h is None else float(depth[h].mean())
    return out


# ------------------------------------------------------------------------------------------------ summary text
def sentence(bands, borders_, depth, rows):
    """One plain sentence on where the probe is."""
    if not bands:
        return 'No layers were found.'
    top, bot = bands[0], bands[-1]

    def contact(um):
        if um is None:
            return None
        i = int(np.argmin(np.abs(depth - um)))
        return rows[i].get('channel', i + 1)
    parts = ['The probe runs from the %s (top) to the %s (tip).' % (top['name'], bot['name'])]
    if borders_.get('sp_centre') is not None:
        parts.append('CA1 pyramidal layer centred at %.0f um from the top contact (contact %s).'
                     % (borders_['sp_centre'], contact(borders_['sp_centre'])))
    if borders_.get('fissure') is not None:
        parts.append('Hippocampal fissure at %.0f um (contact %s).' % (borders_['fissure'], contact(borders_['fissure'])))
    if borders_.get('gcl_centre') is not None:
        parts.append('Granule layer centred at %.0f um (contact %s).' % (borders_['gcl_centre'],
                                                                         contact(borders_['gcl_centre'])))
    return ' '.join(parts)
