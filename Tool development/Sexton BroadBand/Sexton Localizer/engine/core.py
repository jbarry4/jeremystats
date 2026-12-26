# -*- coding: utf-8 -*-
"""Where the Sexton code and the localizer's own folders live.

The localizer runs the same code the model was trained with (Sexton v3: shard building, v2 features, the
enrichment, the model), so a recording read here is read exactly as the training recordings were. That code is
found in one of two places:
  vendor/          a self-contained copy (tools/make_standalone.py), for a computer without the lab repository
  ../v3, ../v2, ../model, ../code   the repository itself (Tool development/Sexton BroadBand)
setup() must run before any sexton module is imported: it points the Sexton store at the localizer's workspace, so
recordings built here never mix with the training store.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.dirname(HERE)
SB = os.path.dirname(PKG)
CONFIG = os.path.join(PKG, 'localizer.json')

DEFAULTS = {
    'http_port': 8771,
    'workspace': os.path.join(PKG, 'workspace'),
    'models': os.path.join(PKG, 'models'),
    'localizations': os.path.join(PKG, 'localizations'),
    'default_bundle': 'L-plain-5fold',
    'stream_bundle': 'S-plain-fast',
    'lucidify_config': os.path.join(SB, '..', '..', '_Jarvis', 'Operation Lucidify', 'Lucidify Beta', 'lucidify.json'),
    'exclusions_csv': os.path.join(SB, 'v3', 'EXCLUDED_MUTANTS.csv'),
    'probe': {'name': 'Cambridge H3', 'n_channels': 64, 'pitch_um': 20.0, 'csc1_at_top': True, 'bad_channels': []},
}

_DONE = {}


def load_config():
    cfg = json.loads(json.dumps(DEFAULTS))
    try:
        with open(CONFIG, encoding='utf-8') as f:
            user = json.load(f)
        for k, v in user.items():
            if isinstance(v, dict) and isinstance(cfg.get(k), dict):
                cfg[k].update(v)
            else:
                cfg[k] = v
    except FileNotFoundError:
        pass
    for k in ('workspace', 'models', 'localizations', 'lucidify_config', 'exclusions_csv'):
        cfg[k] = os.path.normpath(cfg[k] if os.path.isabs(cfg[k]) else os.path.join(PKG, cfg[k]))
    return cfg


def code_roots():
    v = os.path.join(PKG, 'vendor')
    if os.path.isdir(os.path.join(v, 'v3', 'sexton')):
        return {k: os.path.join(v, k) for k in ('v3', 'v2', 'model', 'code')}, 'vendored copy'
    return {k: os.path.join(SB, k) for k in ('v3', 'v2', 'model', 'code')}, 'repository'


def setup(cfg):
    """Point the Sexton code at the localizer's workspace and put it on the path (once)."""
    if _DONE:
        return _DONE
    roots, where = code_roots()
    ws = cfg['workspace']
    os.makedirs(ws, exist_ok=True)
    os.environ['SEXTON3_ROOT'] = ws
    os.environ['SEXTON3_TMP'] = os.path.join(ws, '_tmp')
    os.environ['SEXTON_V2'] = roots['v2']
    os.environ['SEXTON_V1'] = roots['model']
    os.environ['SEXTON_CODE1'] = roots['code']
    os.makedirs(os.environ['SEXTON3_TMP'], exist_ok=True)
    # the atlas files travel in vendor/ when Jarvis's own copy is not on this computer
    va = os.path.join(PKG, 'vendor', 'LOCALAPPDATA')
    real = os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Jarvis', 'seahorse_raw', 'hip10_labels.npy')
    if os.path.isdir(va) and not os.path.exists(real):
        os.environ['LOCALAPPDATA'] = va
    for p in (roots['v3'],):
        if p not in sys.path:
            sys.path.insert(0, p)
    import sexton.cfg as scfg  # noqa: F401  (reads the environment now)
    _DONE.update({'roots': roots, 'where': where, 'workspace': ws})
    return _DONE
