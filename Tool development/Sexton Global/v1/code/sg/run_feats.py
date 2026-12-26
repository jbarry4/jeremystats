# -*- coding: utf-8 -*-
"""Array-task runner: stream and featurize every planned unit once (VACC only).

    python -m sg.run_feats --sources ibl,allen_vc --task $SLURM_ARRAY_TASK_ID --ntasks 20 --minutes 160

Idempotent: a unit whose npz exists is skipped; failures are written to the ledger with the error and retried
at most twice. Stops taking new units on SIGUSR1/SIGTERM or when the time budget or the quota stop is reached.
"""
import argparse
import json
import os
import re
import signal as sig
import time
import traceback

import numpy as np

from . import cfg
from .feats import extract
from .readers import load_plan, open_reader

STOP = {'flag': False}


def _stop(*_):
    STOP['flag'] = True


def safe(s):
    return re.sub(r'[^A-Za-z0-9_.-]+', '_', str(s))


def log(*a):
    print(time.strftime('%H:%M:%S'), *a, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--sources', required=True)
    ap.add_argument('--task', type=int, default=0)
    ap.add_argument('--ntasks', type=int, default=1)
    ap.add_argument('--minutes', type=float, default=150.0)
    ap.add_argument('--limit', type=int, default=0)
    a = ap.parse_args()
    sig.signal(sig.SIGUSR1, _stop)
    sig.signal(sig.SIGTERM, _stop)
    cfg.ensure()
    t_end = time.time() + 60 * a.minutes
    units = []
    for s in a.sources.split(','):
        units += load_plan(s)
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
        out_dir = os.path.join(cfg.FEATS, src)
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, uid + '.npz')
        led_p = os.path.join(cfg.LEDGER, '%s__%s.json' % (src, uid))
        if os.path.exists(out):
            continue
        led = json.load(open(led_p)) if os.path.exists(led_p) else {'attempts': 0}
        if led.get('state') == 'missing' or led.get('attempts', 0) >= 2:
            continue
        if k % 10 == 0:
            q = cfg.quota_gb()
            if q is not None and q > cfg.QUOTA_STOP_GB:
                log('quota stop', q)
                break
        t0 = time.time()
        led['attempts'] = led.get('attempts', 0) + 1
        try:
            r = open_reader(u)
            try:
                res = extract(u, r, log=log)
            finally:
                try:
                    r.close()
                except Exception:  # noqa: BLE001
                    pass
            meta = res.pop('meta')
            cfg.atomic_save_npz(out, meta=np.array(json.dumps(meta, default=str)), **res)
            led.update({'state': 'done', 'seconds': round(time.time() - t0, 1), 'bytes': meta['bytes_read'],
                        'n_bins': int(len(res['y'])), 'error': None})
            done += 1
            log('done', src, uid, len(res['y']), 'bins', round(time.time() - t0), 's',
                round(meta['bytes_read'] / 1e6), 'MB')
        except Exception as e:  # noqa: BLE001
            msg = '%s: %s' % (type(e).__name__, e)
            st = getattr(e, 'status', None)
            led.update({'state': 'missing' if st == 404 else 'failed', 'error': msg[:500],
                        'trace': traceback.format_exc()[-1500:]})
            log('FAILED', src, uid, msg[:300])
        cfg.atomic_json(led_p, led)
    log('task finished', done, 'units')


if __name__ == '__main__':
    main()
