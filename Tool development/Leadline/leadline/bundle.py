# -*- coding: utf-8 -*-
"""The model bundle: where it is, whether it is intact, and fetching it once.

Search order: the bundle= argument, $LEADLINE_MODELS, ~/.leadline/models. A bundle holds manifest.json (sha256 of
every file), brain/ and hippocampus/. `leadline models --fetch URL` downloads a release archive (.tar.gz or .zip),
checks it against the sha256 given with --sha256 (or in a URL.sha256 file next to it) and unpacks it.
"""
import hashlib
import json
import os
import shutil
import tarfile
import tempfile
import urllib.request
import zipfile

DEFAULT = os.path.join(os.path.expanduser('~'), '.leadline', 'models')
UA = 'leadline/1.0 (model bundle download)'


def locate(path=None):
    for p in (path, os.environ.get('LEADLINE_MODELS'), DEFAULT):
        if p and os.path.exists(os.path.join(p, 'manifest.json')):
            return os.path.abspath(p)
    raise FileNotFoundError('no Leadline model bundle found (looked at the bundle argument, $LEADLINE_MODELS and %s). '
                            'Get it with: leadline models --fetch <release URL>' % DEFAULT)


def _sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


_VERIFIED = {}


def verify(path, full=False):
    """The manifest; with full=True every file's sha256 is checked (the hippocampus models are always checked when
    they load). Missing files always raise."""
    man = json.load(open(os.path.join(path, 'manifest.json'), encoding='utf-8'))
    key = (path, full)
    if key in _VERIFIED:
        return man
    bad = []
    for rel, dig in man.get('files', {}).items():
        p = os.path.join(path, rel)
        if not os.path.exists(p):
            bad.append(rel + ' (missing)')
        elif full and _sha(p) != dig:
            bad.append(rel + ' (checksum)')
    if bad:
        raise RuntimeError('model bundle %s is incomplete or changed: %s' % (path, ', '.join(bad[:5])))
    _VERIFIED[key] = True
    return man


def fetch(url, dest=DEFAULT, sha256=None):
    os.makedirs(dest, exist_ok=True)
    if sha256 is None:
        try:
            req = urllib.request.Request(url + '.sha256', headers={'User-Agent': UA})
            sha256 = urllib.request.urlopen(req, timeout=60).read().decode().split()[0]
        except Exception:  # noqa: BLE001
            sha256 = None
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=os.path.basename(url))
    req = urllib.request.Request(url, headers={'User-Agent': UA})
    with urllib.request.urlopen(req, timeout=600) as r:
        shutil.copyfileobj(r, tmp)
    tmp.close()
    if sha256 and _sha(tmp.name) != sha256:
        os.remove(tmp.name)
        raise RuntimeError('download checksum mismatch: not unpacked')
    if url.endswith('.zip'):
        with zipfile.ZipFile(tmp.name) as z:
            z.extractall(dest)
    else:
        with tarfile.open(tmp.name) as t:
            t.extractall(dest, filter='data') if hasattr(tarfile, 'data_filter') else t.extractall(dest)
    os.remove(tmp.name)
    inner = [d for d in os.listdir(dest) if os.path.exists(os.path.join(dest, d, 'manifest.json'))]
    if not os.path.exists(os.path.join(dest, 'manifest.json')) and len(inner) == 1:
        for f in os.listdir(os.path.join(dest, inner[0])):
            shutil.move(os.path.join(dest, inner[0], f), os.path.join(dest, f))
        os.rmdir(os.path.join(dest, inner[0]))
    return verify(dest, full=True)
