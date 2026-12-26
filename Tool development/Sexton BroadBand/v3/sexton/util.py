# -*- coding: utf-8 -*-
"""Small helpers: logging, atomic writes, hashes, safe names."""
import hashlib
import json
import os
import re
import shutil
import time

import numpy as np


def log(*a):
    print(time.strftime('%Y-%m-%d %H:%M:%S'), *a, flush=True)


def safe(name):
    """A file-system-safe version of a unit id."""
    return re.sub(r'[^A-Za-z0-9._+-]+', '_', str(name))[:180]


def write_json(path, obj):
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(obj, f, indent=1, default=_jsonable)
    os.replace(tmp, path)


def read_json(path, default=None):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _jsonable(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return str(o)


def save_npy(path, arr):
    """np.save to a temporary name, then rename (never a half-written file under the real name)."""
    tmp = path + '.tmp.npy'
    np.save(tmp, arr)
    os.replace(tmp, path)


def sha256_file(path, block=1 << 22):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(block)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sha256_array(a):
    a = np.ascontiguousarray(a)
    h = hashlib.sha256()
    h.update(str(a.dtype).encode())
    h.update(str(a.shape).encode())
    h.update(memoryview(a).cast('B'))
    return h.hexdigest()


def code_hashes():
    """Hashes of the v3 package files and the v2 files it reuses (Constitution 6.6)."""
    from . import cfg
    out = {}
    for d, names in ((os.path.join(cfg.V3, 'sexton'), None), (cfg.V2, ['features.py', 'paths.py']),
                     (cfg.V1, ['common.py'])):
        if not os.path.isdir(d):
            continue
        for root, _, files in os.walk(d):
            for fn in files:
                if not fn.endswith('.py') or (names and fn not in names):
                    continue
                p = os.path.join(root, fn)
                rel = os.path.relpath(p, cfg.SB).replace('\\', '/')
                out[rel] = sha256_file(p)[:16]
    return out


def rmtree_quiet(path):
    shutil.rmtree(path, ignore_errors=True)
