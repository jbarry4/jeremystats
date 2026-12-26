# -*- coding: utf-8 -*-
"""Space guards: VACC temp quota (mmlsquota) and local free space (Constitution 5.4)."""
import os
import shutil
import subprocess
import time

from . import cfg

_CACHE = {'t': 0.0, 'gb': None}


def temp_used_gb(max_age_s=300.0):
    """Group usage of gpfs3tmp in GB, or None off the VACC. Cached for 5 minutes."""
    if time.time() - _CACHE['t'] < max_age_s:
        return _CACHE['gb']
    gb = None
    try:
        out = subprocess.run(['mmlsquota', '-g', 'pi-jbarry4', '-Y', 'gpfs3tmp'],
                             capture_output=True, text=True, timeout=60).stdout
        lines = [ln.split(':') for ln in out.splitlines() if ln.strip()]
        head = next((ln for ln in lines if 'HEADER' in ln), None)
        row = next((ln for ln in lines if 'HEADER' not in ln and len(ln) > 10), None)
        if head and row:
            # the machine-readable form (-Y) reports KiB whatever --block-size says (measured 2026-12-14)
            gb = float(row[head.index('blockUsage')]) / 1048576.0
    except (OSError, subprocess.SubprocessError, ValueError, StopIteration):
        gb = None
    _CACHE.update(t=time.time(), gb=gb)
    return gb


def room_ok(need_gb=5.0):
    """True when writing need_gb more keeps us under the quota stop line and the local disk has room."""
    used = temp_used_gb()
    if used is not None and used + need_gb > cfg.QUOTA_STOP_GB:
        return False, 'temp quota %.0f GB used (stop at %.0f)' % (used, cfg.QUOTA_STOP_GB)
    try:
        free = shutil.disk_usage(cfg.ROOT).free / 1e9
        if free < need_gb + 20:
            return False, 'only %.0f GB free at %s' % (free, cfg.ROOT)
    except OSError:
        pass
    return True, 'ok'


def scratch_free_gb():
    try:
        os.makedirs(cfg.TMP, exist_ok=True)
        return shutil.disk_usage(cfg.TMP).free / 1e9
    except OSError:
        return None
