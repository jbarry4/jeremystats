# -*- coding: utf-8 -*-
"""Who is working on which unit, and what became of every unit (plain files; safe on GPFS).

claims/<source>/<unit>.lock   created with O_EXCL by the worker that owns the unit; its mtime is the
                              heartbeat (refreshed every minute by a thread while the unit runs)
status/<source>/<unit>.json   written atomically when a unit ends: state done | failed | missing | skipped,
                              attempts, error, timings, bytes, digests

SQLite is not used: locking on a parallel file system is unreliable (SEXTON_V3_PLAN.md 4.1).
"""
import json
import os
import socket
import threading
import time

from . import cfg
from .util import read_json, safe, write_json

MAX_ATTEMPTS = 3
STALE_S = 1800.0


def _paths(source, unit):
    c = os.path.join(cfg.CLAIMS, safe(source))
    s = os.path.join(cfg.STATUS, safe(source))
    os.makedirs(c, exist_ok=True)
    os.makedirs(s, exist_ok=True)
    u = safe(unit)
    return os.path.join(c, u + '.lock'), os.path.join(s, u + '.json')


def status(source, unit):
    return read_json(_paths(source, unit)[1])


def should_run(source, unit, redo_failed=False, redo_all=False, redo_missing=False):
    st = status(source, unit)
    if st is None or redo_all:
        return True
    if st.get('state') == 'missing' and redo_missing:
        return True
    if st.get('state') in ('done', 'missing', 'skipped'):
        return False
    if st.get('state') == 'failed':
        return redo_failed or st.get('attempts', 0) < MAX_ATTEMPTS
    return True


def claim(source, unit):
    lock, _ = _paths(source, unit)
    owner = {'host': socket.gethostname(), 'pid': os.getpid(), 'job': os.environ.get('SLURM_JOB_ID'),
             'task': os.environ.get('SLURM_ARRAY_TASK_ID'), 'time': time.strftime('%Y-%m-%d %H:%M:%S')}
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return False
    with os.fdopen(fd, 'w') as f:
        json.dump(owner, f)
    return True


def release(source, unit):
    lock, _ = _paths(source, unit)
    try:
        os.remove(lock)
    except OSError:
        pass


def finish(source, unit, state, **info):
    _, st = _paths(source, unit)
    old = read_json(st, {}) or {}
    attempts = int(old.get('attempts', 0)) + (1 if state == 'failed' else 0)
    rec = dict(info, source=source, unit=unit, state=state, attempts=attempts,
               finished=time.strftime('%Y-%m-%d %H:%M:%S'), host=socket.gethostname(),
               job=os.environ.get('SLURM_JOB_ID'))
    if old.get('history') or old.get('state'):
        rec['history'] = (old.get('history') or []) + [{k: old.get(k) for k in ('state', 'finished', 'error')}]
        rec['history'] = rec['history'][-5:]
    write_json(st, rec)
    return rec


class Heartbeat:
    """Touch the lock every 60 s while a unit runs."""

    def __init__(self, source, unit, every=60.0):
        self.lock, _ = _paths(source, unit)
        self.every = every
        self._stop = threading.Event()
        self._t = threading.Thread(target=self._run, daemon=True)

    def _run(self):
        while not self._stop.wait(self.every):
            try:
                os.utime(self.lock, None)
            except OSError:
                pass

    def __enter__(self):
        self._t.start()
        return self

    def __exit__(self, *a):
        self._stop.set()


def janitor(stale_s=STALE_S, verbose=True):
    """Free locks whose heartbeat stopped (a crashed node or a killed job)."""
    freed = 0
    if not os.path.isdir(cfg.CLAIMS):
        return 0
    now = time.time()
    for src in os.listdir(cfg.CLAIMS):
        d = os.path.join(cfg.CLAIMS, src)
        for fn in os.listdir(d):
            p = os.path.join(d, fn)
            try:
                if now - os.path.getmtime(p) > stale_s:
                    os.remove(p)
                    freed += 1
            except OSError:
                pass
    if verbose and freed:
        print('janitor: freed %d stale claims' % freed, flush=True)
    return freed


def summary(source=None):
    """Counts of unit states per source."""
    out = {}
    if not os.path.isdir(cfg.STATUS):
        return out
    for src in sorted(os.listdir(cfg.STATUS)):
        if source and src != safe(source):
            continue
        d = os.path.join(cfg.STATUS, src)
        cnt = {}
        for fn in os.listdir(d):
            st = read_json(os.path.join(d, fn), {}) or {}
            k = st.get('state', '?')
            cnt[k] = cnt.get(k, 0) + 1
        nlock = len(os.listdir(os.path.join(cfg.CLAIMS, src))) if os.path.isdir(os.path.join(cfg.CLAIMS, src)) else 0
        cnt['running'] = nlock
        out[src] = cnt
    return out
