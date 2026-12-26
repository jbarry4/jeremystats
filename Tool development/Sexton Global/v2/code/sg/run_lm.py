# -*- coding: utf-8 -*-
"""Array-task runner for the v2 landmarks (VACC only): stream every featurized shank once more, run the LF
landmark detectors on 6 x 30 s of its LF band and summarize its published spike sort.

    python -m sg.run_lm --sources ibl,allen_vc --task $SLURM_ARRAY_TASK_ID --ntasks 40 --minutes 160

Writes <store>/lm/<source>/<unit>.npz (y: v1's bin centres, L: bins x landmarks, names, meta). Idempotent and
restartable like sg.run_feats; a shank without v1 features is skipped (v2 adds to v1, it never replaces it).
"""
import argparse
import json
import os
import signal as sig
import time
import traceback

import numpy as np

from . import cfg
from .feats import bins_of
from .landmarks import LM_LF, LM_NAMES, LM_U, lf_landmarks, unit_landmarks
from .lmunits import load_units
from .readers import load_plan, open_reader
from .run_feats import safe

STOP = {'flag': False}


def _stop(*_):
    STOP['flag'] = True


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def _retry(f, *args, tries=4, wait=60.0):
    """Call f, retrying server-side failures (IBL's database answered 500 for some minutes on 12-25)."""
    for i in range(tries):
        try:
            return f(*args)
        except Exception as e:  # noqa: BLE001
            msg = str(e)
            transient = any(k in msg for k in ('500', '502', '503', '504', 'schema', 'timed out', 'Connection',
                                                'Temporary', 'reset'))
            if not transient or i == tries - 1:
                raise
            log('transient failure, retry in', wait * (i + 1), 's:', msg[:160])
            time.sleep(wait * (i + 1))


def one_unit(u, do_lf=True, do_units=True):
    t0 = time.time()
    info = {'unit': u['unit'], 'source': u['source']}
    r = _retry(open_reader, u)
    try:
        ub, members, centre, atlas, ccf, nch = bins_of(r.rows)
        L = np.full((len(centre), len(LM_NAMES)), np.nan, np.float32)
        if do_lf and getattr(r, 'fs', 0) and getattr(r, 'n_samples', 0):
            t1 = time.time()
            try:
                L[:, :len(LM_LF)], inf = lf_landmarks(r, u, centre, members, log)
                info.update(inf)
            except Exception as e:  # noqa: BLE001
                info['lf_error'] = '%s: %s' % (type(e).__name__, str(e)[:300])
                info['lf_trace'] = traceback.format_exc()[-1200:]
                log('LF landmarks failed', u['unit'], info['lf_error'])
            info['lf_seconds'] = round(time.time() - t1, 1)
        info['bytes_lf'] = int(getattr(r, 'bytes_read', 0) or 0)
    finally:
        try:
            r.close()
        except Exception:  # noqa: BLE001
            pass
    if do_units:
        t1 = time.time()
        try:
            U = _retry(load_units, u, log)
            L[:, len(LM_LF):], inf = unit_landmarks(U, centre)
            info.update(inf)
            info['units_source'] = None if U is None else U.get('collection', u['source'])
            info['bytes_units'] = 0 if U is None else int(U.get('bytes', 0))
        except Exception as e:  # noqa: BLE001
            info['units_error'] = '%s: %s' % (type(e).__name__, str(e)[:300])
            log('units failed', u['unit'], info['units_error'])
        info['units_seconds'] = round(time.time() - t1, 1)
    info['seconds'] = round(time.time() - t0, 1)
    return {'y': centre.astype(np.float32), 'L': L, 'names': np.array(LM_NAMES)}, info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sources', required=True)
    ap.add_argument('--task', type=int, default=0)
    ap.add_argument('--ntasks', type=int, default=1)
    ap.add_argument('--minutes', type=float, default=150.0)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--units', default='', help='only these unit ids (comma list), for smoke tests')
    ap.add_argument('--out', default='', help='store sub-folder instead of lm (smoke tests)')
    a = ap.parse_args()
    sig.signal(sig.SIGUSR1, _stop)
    sig.signal(sig.SIGTERM, _stop)
    cfg.ensure()
    root = os.path.join(cfg.ROOT, a.out or 'lm')
    led_root = os.path.join(cfg.ROOT, (a.out or 'lm') + '_ledger')
    os.makedirs(led_root, exist_ok=True)
    t_end = time.time() + 60 * a.minutes
    units = []
    for s in a.sources.split(','):
        units += load_plan(s)
    if a.units:
        want = set(a.units.split(','))
        units = [u for u in units if u['unit'] in want]
    units = [u for u in units if os.path.exists(os.path.join(cfg.FEATS, u['source'], safe(u['unit']) + '.npz'))]
    # mix the sources across tasks (fixed order by hash), so that IBL's database sees about a third of the tasks at
    # any moment instead of all of them (it rate-limited 48 tasks on 12-25)
    import hashlib
    units.sort(key=lambda u: hashlib.sha1(('%s/%s' % (u['source'], u['unit'])).encode()).hexdigest())
    mine = [u for i, u in enumerate(units) if i % a.ntasks == a.task]
    log('task', a.task, 'of', a.ntasks, ':', len(mine), 'units')
    done = 0
    for k, u in enumerate(mine):
        if STOP['flag'] or time.time() > t_end:
            log('stopping (signal or time)')
            break
        if a.limit and done >= a.limit:
            break
        src, uid = u['source'], safe(u['unit'])
        out_dir = os.path.join(root, src)
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, uid + '.npz')
        led_p = os.path.join(led_root, '%s__%s.json' % (src, uid))
        if os.path.exists(out):
            continue
        led = json.load(open(led_p)) if os.path.exists(led_p) else {'attempts': 0}
        if led.get('attempts', 0) >= 2:
            continue
        if k % 10 == 0:
            q = cfg.quota_gb()
            if q is not None and q > cfg.QUOTA_STOP_GB:
                log('quota stop', q)
                break
        led['attempts'] = led.get('attempts', 0) + 1
        try:
            res, info = one_unit(u)
            cfg.atomic_save_npz(out, meta=np.array(json.dumps(info, default=str)), **res)
            led.update({'state': 'done', 'error': None, **{k2: info.get(k2) for k2 in (
                'seconds', 'lf_seconds', 'units_seconds', 'bytes_lf', 'bytes_units', 'units_good', 'units_error',
                'lf_error')}})
            done += 1
            log('done', src, uid, len(res['y']), 'bins', info['seconds'], 's', 'units', info.get('units_good'),
                'rip', info.get('rip_events'), 'pos', info.get('pos_events'))
        except Exception as e:  # noqa: BLE001
            msg = '%s: %s' % (type(e).__name__, e)
            led.update({'state': 'failed', 'error': msg[:500], 'trace': traceback.format_exc()[-1500:]})
            log('FAILED', src, uid, msg[:300])
        cfg.atomic_json(led_p, led)
    log('task finished', done, 'units')


if __name__ == '__main__':
    main()
