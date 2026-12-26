# -*- coding: utf-8 -*-
"""Localization jobs (one thread each, one at a time) and the library of saved localizations.

A saved localization is a folder localizations/<id>/ holding localization.json (everything the page draws: the
probe, the model, the per-contact probabilities and calls, the bands and borders, the evidence, the markers'
agreement) and calls.csv (one row per contact, for spreadsheets). The built shard stays in the workspace, so a
localization can be read again with another model without reading the raw files again.
"""
import csv
import datetime as dt
import json
import os
import threading
import time
import traceback

import numpy as np

from . import evidence, guard, localize, readers


def _now():
    return dt.datetime.now().isoformat(timespec='seconds')


class Job(threading.Thread):
    daemon = True

    def __init__(self, app, req):
        super().__init__()
        self.app = app
        self.req = req
        self.id = 'job%d' % int(time.time() * 1000)
        self.stage, self.frac, self.msg = 'queued', 0.0, 'Waiting to start'
        self.log = []
        self.error = None
        self.result_id = None
        self.started = time.time()
        self.stop_flag = threading.Event()

    def progress(self, stage, frac, msg):
        self.stage, self.frac, self.msg = stage, float(frac), msg
        if not self.log or self.log[-1][2] != msg:
            self.log.append((round(time.time() - self.started, 1), stage, msg))

    def state(self):
        return {'id': self.id, 'stage': self.stage, 'frac': self.frac, 'msg': self.msg, 'error': self.error,
                'result': self.result_id, 'elapsed_s': round(time.time() - self.started, 1),
                'log': self.log[-40:], 'done': self.result_id is not None or self.error is not None}

    def run(self):
        try:
            self.result_id = run_localization(self.app, self.req, self.progress, self.stop_flag.is_set)
            self.progress('done', 1.0, 'Saved')
        except Exception as e:  # noqa: BLE001
            self.error = '%s: %s' % (type(e).__name__, e)
            self.log.append((round(time.time() - self.started, 1), 'error', traceback.format_exc()[-1500:]))
            self.stage = 'error'


def run_localization(app, req, progress, stop):
    cfg = app.cfg
    path = req['path']
    det = readers.detect(path)
    if det['kind'] in ('missing', 'unknown', 'folder'):
        raise ValueError(det['text'])
    g = guard.resolve(det['path'], cfg['exclusions_csv'])  # a shard is judged as the recording it was built from
    if g['status'] == 'listed-mutant' and not cfg.get('allow_listed_mutants'):
        raise PermissionError(g['text'])
    probe = dict(cfg['probe'])
    probe.update(req.get('probe') or {})
    opts = dict(req.get('options') or {})
    if g['status'] == 'listed-mutant':
        # read only because mutants may be scored with a frozen bundle once the user says so (constitution 2.6); the
        # localization keeps who said so, and it is never training data
        ok = opts.get('goahead') or 'allow_listed_mutants is on in localizer.json'
        g = dict(g, goahead=ok, text=g['text'] + ' Read anyway, for scoring only: ' + ok)
    t0 = time.time()
    progress('read', 0.0, 'Starting')
    shard_dir = localize.build(det, probe, opts, progress, stop)
    t_build = time.time() - t0
    with open(os.path.join(shard_dir, 'meta.json')) as f:
        meta = json.load(f)
    spec_rows = (meta.get('spec') or {}).get('rows') or []
    rz = np.load(os.path.join(shard_dir, 'rows.npz'))
    depth = np.asarray(rz['depth_um'], float)
    bad = np.asarray(rz['bad'], bool)
    rows = [{'row': i, 'channel': int(spec_rows[i]['channel']) if i < len(spec_rows) and 'channel' in spec_rows[i]
             else i + 1, 'depth_um': float(depth[i]), 'bad': bool(bad[i])} for i in range(len(depth))]
    bname = opts.get('bundle') or cfg['default_bundle']
    bl = {b['name']: b for b in localize.bundles(cfg['models'])}
    if bname not in bl:
        raise ValueError('model bundle %s is not in %s' % (bname, cfg['models']))
    bundle = bl[bname]
    members = bundle['members'][:1] if opts.get('mode') == 'quick' else bundle['members']
    # Our lab track (12-16): a bundle trained on our curated WT in leave-mice-out folds reads one of those recordings
    # only with the member that never saw that mouse, so its reading stays honest.
    chosen, lab_note = lab_choice(bundle, g)
    if chosen is not None:
        members = chosen if opts.get('mode') != 'quick' else chosen[:1]
    if lab_note and g.get('status') == 'wt-score-only':
        g = dict(g, text=g['text'].replace('localized only, never trained on',
                                           'never trained on by the public models; the lab bundle trained on it only '
                                           'in the folds that do not read it'))
    nwin = 12 if opts.get('mode') == 'quick' else 24
    t1 = time.time()
    Pm, used, fam_note = localize.predict(shard_dir, bundle, n_windows=nwin, members=members, progress=progress,
                                          stop=stop)
    t_model = time.time() - t1
    bundle_used = dict(bundle, members=used)
    dec = localize.decode(Pm, bundle_used, depth)
    C = localize.classes()
    progress('evidence', 0.2, 'Computing the evidence: depth curves, theta CSD, sharp-wave CSD')
    from sexton import data as D
    u = D.Unit(localize.shard_rec(shard_dir), purpose='score')
    ev = evidence.compute(shard_dir, unit=u, depth=depth)
    agr = evidence.agreement(u, dec['P'], depth, C)
    anchored = any((localize.load_member(os.path.join(bundle['path'], r))['args'].get('anchors') or '') not in ('', 'none')
                   for r in used)
    for a in agr:
        a['in_training_loss'] = bool(anchored and a['anchor'] in ('A01', 'A03', 'A04'))
    progress('evidence', 0.7, 'Reading the dentate spikes (both blades?)')
    ds = None
    try:
        ds = ds_call(shard_dir, depth, bad, Pm, bundle_used, rows)
    except Exception as e:  # noqa: BLE001 - the DS reading is extra evidence; a failure never loses the localization
        ds = {'ok': False, 'why': 'the reading failed: %s' % e}
    try:  # Hit or Miss for dentate-spike work (engine/misscheck.py, 12-17)
        from . import misscheck
        ds['miss_check'] = misscheck.check(shard_dir, ds)
    except Exception as e:  # noqa: BLE001
        ds['miss_check'] = {'verdict': None, 'why': 'the check failed: %s' % e}
    progress('evidence', 0.9, 'Writing the localization')
    rid = localize.safe_id((req.get('name') or os.path.basename(det['path'].rstrip('\\/'))) + '_' +
                           dt.datetime.now().strftime('%Y%m%d-%H%M%S'))
    out = {
        'id': rid, 'name': req.get('name') or os.path.basename(det['path'].rstrip('\\/')), 'created': _now(),
        'source_path': det['path'], 'kind': det['kind'], 'detected': det, 'guard': g,
        'probe': {'rows': rows, 'pitch_um': float(dec['pitch']), 'settings': probe},
        'model': {'bundle': bname, 'title': bundle.get('title'), 'members': used, 'what': bundle.get('what'),
                  'family_note': fam_note, 'windows_per_member': nwin, 'anchored': bool(anchored),
                  'lab_note': lab_note},
        'options': opts,
        'result': {'classes': C, 'short': localize.SHORT, 'names': localize.CLASS_LONG,
                   'P': np.round(dec['P'], 4).tolist(), 'path': [int(x) for x in dec['path']],
                   'argmax': [int(x) for x in dec['argmax']], 'agree': np.round(dec['agree'], 3).tolist(),
                   'entropy': np.round(dec['entropy'], 3).tolist(),
                   'member_calls': Pm.argmax(2).astype(int).tolist(), 'bands': dec['bands'],
                   'borders': dec['borders'],
                   'sentence': localize.sentence(dec['bands'], dec['borders'], depth, rows)},
        'evidence': ev, 'agreement': agr, 'ds': ds,
        'timing': {'build_s': round(t_build, 1), 'model_s': round(t_model, 1), 'total_s': round(time.time() - t0, 1)},
        'shard': shard_dir,
    }
    save(cfg, out)
    return rid


def lab_choice(bundle, g):
    """Our lab track (12-16): which members of a bundle may read this recording. A bundle trained on our curated WT in
    leave-mice-out folds reads a recording of one of those mice (any session of it) only with the member that held the
    mouse out; a curated mouse no member held out is refused. Returns (members or None for 'all', note or None).
    The mouse comes from the lab list row the guard resolved (guard.resolve: raw folder, the folder a shard was built
    from, or a store shard's own source and unit)."""
    infos = [m for m in bundle.get('members_info', []) if m.get('lab')]
    if not infos:
        return None, None
    key = guard.identity(g.get('row'))
    held = [m['run'] for m in infos if key and key in (m['lab'].get('held_out_keys') or [])]
    seen = {k for m in infos for k in (m['lab'].get('trained_keys') or [])}
    if held:
        return held, ('This mouse (%s) is one of our curated WT. The bundle trained on our lab in leave-mice-out folds, so '
                      'only the member that never saw this mouse reads it (%s).' % (key, held[0]))
    if key and key in seen:
        raise PermissionError('Every member of %s trained on this mouse (%s): it cannot read it honestly. Use a public '
                              'bundle for this recording.' % (bundle.get('title') or bundle.get('name'), key))
    if key is None:
        return None, ('Read by every member of a bundle trained on our curated WT. This recording could not be matched to '
                      'a mouse on the lab list; if it is one of our 24 curated mice, the reading is not a fair test.')
    return None, 'Read by every member of a bundle trained on our curated WT (this mouse, %s, was not among them).' % key


DS_BETA = 4.0  # strength of the dentate-spike prior: the leave-mice-out folds of our WT chose 4 on a 0-4 grid (8-16 score
# the same). It was chosen with all 24 curated mice, so on those mice the DS-informed call is not a fair test of it (12-16)


def ds_call(shard_dir, depth, bad, Pm, bundle, rows):
    """The DS reading, and the call again with it as a prior (the model's probabilities times exp(prior), then the same
    anatomical-order decoding)."""
    from sexton import dsblades as DSB
    from . import localize
    s = evidence.ds_reading(shard_dir, depth, bad)
    s.pop('sel', None)
    s['text'] = evidence.ds_text(s, rows)
    if not s.get('ok') or not any(z is not None for z in s.get('zones') or []):
        return s
    C = localize.classes()
    pitch = float(np.median(np.diff(depth))) if len(depth) > 1 else 20.0
    L = DSB.prior(s, len(depth), {c: i for i, c in enumerate(C)}, pitch, beta=DS_BETA, below_penalty=0.75 * DS_BETA)
    Q = Pm * np.exp(L)[None]
    Q = Q / Q.sum(2, keepdims=True)
    d2 = localize.decode(Q, bundle, depth)
    s['call'] = {'beta': DS_BETA, 'path': [int(x) for x in d2['path']], 'bands': d2['bands'], 'borders': d2['borders'],
                 'sentence': localize.sentence(d2['bands'], d2['borders'], depth, rows)}
    return s


def clean(o):
    """NaN and infinity become null, numpy values plain Python, so the file is strict JSON."""
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, np.ndarray):
        return clean(o.tolist())
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (float, np.floating)):
        return float(o) if np.isfinite(o) else None
    return o


def save(cfg, loc):
    loc = clean(loc)
    d = os.path.join(cfg['localizations'], loc['id'])
    os.makedirs(d, exist_ok=True)
    tmp = os.path.join(d, 'localization.json.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(loc, f, allow_nan=False, default=_json_default)
    os.replace(tmp, os.path.join(d, 'localization.json'))
    C = loc['result']['classes']
    with open(os.path.join(d, 'calls.csv'), 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['row', 'channel', 'depth_um_from_top', 'bad', 'layer', 'layer_name', 'probability',
                    'models_agreeing', 'most_likely_alone'])
        for i, r in enumerate(loc['probe']['rows']):
            c = loc['result']['path'][i]
            w.writerow([i, r['channel'], round(r['depth_um'], 1), int(r['bad']), C[c], loc['result']['names'].get(C[c], C[c]),
                        loc['result']['P'][i][c], loc['result']['agree'][i], C[loc['result']['argmax'][i]]])


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


def library(cfg):
    out = []
    root = cfg['localizations']
    for name in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        p = os.path.join(root, name, 'localization.json')
        if not os.path.exists(p):
            continue
        try:
            with open(p, encoding='utf-8') as f:
                L = json.load(f)
        except (OSError, ValueError):
            continue
        r = L.get('result', {})
        out.append({'id': L['id'], 'name': L.get('name'), 'created': L.get('created'), 'kind': L.get('kind'),
                    'model': (L.get('model') or {}).get('title'), 'sentence': r.get('sentence'),
                    'borders': r.get('borders'), 'guard': (L.get('guard') or {}).get('status'),
                    'n_rows': len((L.get('probe') or {}).get('rows', [])),
                    'mean_agree': float(np.mean(r.get('agree') or [0])) if r.get('agree') else None,
                    'bands': [b['short'] for b in r.get('bands', [])], 'review': L.get('review'),
                    'band_rows': [{'cls': b['cls'], 'first': b['first'], 'last': b['last']} for b in r.get('bands', [])]})
    out.sort(key=lambda x: x.get('created') or '', reverse=True)
    return out


def load(cfg, rid):
    p = os.path.join(cfg['localizations'], os.path.basename(rid), 'localization.json')
    with open(p, encoding='utf-8') as f:
        return json.load(f)
