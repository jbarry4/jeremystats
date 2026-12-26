# -*- coding: utf-8 -*-
"""Where Sexton Global keeps things, and its fixed numbers.

Everything heavy runs on the VACC (user, 2026-12-24: "no downloading only streaming. No local heavy processing
only on the VACC"). Public recordings are read by byte range inside VACC jobs; only per-bin features, labels
and summaries are kept.

Environment (set by slurm/env.sh on the VACC):
  SG_ROOT      store root            /gpfs3tmp/.../Jarvis_temp/sexton_global/store
  SG_TMP       scratch for one job   $TMPDIR
  SG_V3CODE    the deployed v3 code  /gpfs3tmp/.../Jarvis_temp/sexton_v3/code/v3 (read and import only)
  SEXTON_NETROOT  the v1 catalogue   /netfiles/bigdata_jbarry/Jarvis Data (Non VACC)/Sexton Data
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
CODE = os.path.dirname(HERE)
ROOT = os.environ.get('SG_ROOT') or '/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_global/store'
TMP = os.environ.get('SG_TMP') or os.environ.get('TMPDIR') or '/tmp'
V3CODE = os.environ.get('SG_V3CODE') or '/gpfs3tmp/pi/jbarry4/sakhava1/Jarvis_temp/sexton_v3/code/v3'
NETROOT = os.environ.get('SEXTON_NETROOT') or '/netfiles/bigdata_jbarry/Jarvis Data (Non VACC)/Sexton Data'
CAT1 = os.path.join(NETROOT, 'catalogue')          # the v1 catalogue (read only)

CONST = os.path.join(ROOT, 'const')                # Allen CCF annotation, structure graph
CATALOG = os.path.join(ROOT, 'catalog')            # global catalogue (insertions, sites, plans)
FEATS = os.path.join(ROOT, 'feats')                # one npz per probe shank
LEDGER = os.path.join(ROOT, 'ledger')              # one json per unit: state, attempts, error, bytes
UNITS = os.path.join(ROOT, 'units')                # sorted-unit tables per source
RUNS = os.path.join(ROOT, 'runs')
LIT = os.path.join(ROOT, 'literature')
IBL_TABLES = os.path.join(ROOT, 'ibl_tables')
LM = os.path.join(ROOT, 'lm')                      # v2: landmark features per shank (sg.run_lm)

UA = 'sexton-global/1.0 (research data; public datasets)'
BIN_UM = 40.0              # every probe is put on one 40 um grid along the shank
LF_WIN_S = 8.0             # LF windows: K x 8 s spread over the usable part of the session
LF_K = 8
AP_WIN_S = 1.0             # AP windows: 1 s each, taken at the starts of the LF windows
AP_K = 6
QUOTA_STOP_GB = 900.0      # VACC temp: stop writing above this (constitution 5.4)


def use_v3():
    """Make the deployed v3 package importable (read and import only; v3 code never changes)."""
    os.environ.setdefault('SEXTON3_ROOT', os.path.join(ROOT, 'v3root'))
    os.environ.setdefault('SEXTON3_TMP', os.path.join(TMP, 'sg_v3tmp'))
    os.environ.setdefault('SEXTON_NETROOT', NETROOT)
    os.makedirs(os.environ['SEXTON3_TMP'], exist_ok=True)
    if V3CODE not in sys.path:
        sys.path.insert(0, V3CODE)


def ensure():
    for d in (ROOT, CONST, CATALOG, FEATS, LEDGER, UNITS, RUNS, LIT):
        os.makedirs(d, exist_ok=True)


def quota_gb():
    """Group usage on gpfs3tmp in GB (mmlsquota field 11, KB); None off the VACC."""
    import subprocess
    try:
        out = subprocess.run(['mmlsquota', '-g', 'pi-jbarry4', '-Y', '--block-size', '1K', 'gpfs3tmp'],
                             capture_output=True, text=True, timeout=60).stdout.strip().splitlines()
        return float(out[1].split(':')[10]) / 1048576.0
    except Exception:  # noqa: BLE001
        return None


def atomic_save_npz(path, **arrays):
    import numpy as np
    tmp = path + '.tmp.npz'
    np.savez_compressed(tmp, **arrays)
    os.replace(tmp, path)


def atomic_json(path, obj):
    import json
    tmp = path + '.tmp'
    with open(tmp, 'w') as f:
        json.dump(obj, f, indent=1, default=str)
    os.replace(tmp, path)
