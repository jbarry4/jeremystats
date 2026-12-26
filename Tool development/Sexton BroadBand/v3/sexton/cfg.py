# -*- coding: utf-8 -*-
"""Where things live and the fixed numbers of the v3 data layer.

Everything can be moved with environment variables, so the same code runs on the lab PC (E:) and on the
VACC (temp space, node-local scratch):
  SEXTON3_ROOT  store root (shards, claims, status, units, logs)     default E:\\Sexton Data\\v3
  SEXTON3_TMP   scratch for one unit's work in progress               default $TMPDIR or <root>/_tmp
  SEXTON_V2     v2 code (features.py is reused)                      default ../v2 beside this folder
  SEXTON_V1     v1 code (common.LabelAtlas for atlas labels)         default ../model
  SEXTON_NETROOT  the v1/v2 catalogue root (netfiles, or a copy)
v2's paths.py makes folders when imported, so its roots are pointed at scratch before it is imported.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
V3 = os.path.dirname(HERE)
SB = os.path.dirname(V3)
V2 = os.environ.get('SEXTON_V2') or os.path.join(SB, 'v2')
V1 = os.environ.get('SEXTON_V1') or os.path.join(SB, 'model')
CODE1 = os.environ.get('SEXTON_CODE1') or os.path.join(SB, 'code')

ROOT = os.environ.get('SEXTON3_ROOT') or r'E:\Sexton Data\v3'
TMP = os.environ.get('SEXTON3_TMP') or os.environ.get('TMPDIR') or os.path.join(ROOT, '_tmp')
SHARDS = os.path.join(ROOT, 'shards')
CLAIMS = os.path.join(ROOT, 'claims')
STATUS = os.path.join(ROOT, 'status')
UNITS = os.path.join(ROOT, 'units')
LOGS = os.path.join(ROOT, 'logs')
NETROOT = os.environ.get('SEXTON_NETROOT') or r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data'
CAT = os.path.join(NETROOT, 'catalogue')

# v2's paths.py creates PACKS/FEATS/RUNS on import: send them to scratch
os.environ.setdefault('SEXTON_EROOT', os.path.join(TMP, 'v2root'))
os.environ.setdefault('SEXTON_PACKS', os.path.join(TMP, 'v2root', 'packs'))
os.environ.setdefault('SEXTON_FEATS', os.path.join(TMP, 'v2root', 'feats'))
os.environ.setdefault('SEXTON_V1', V1)

FS = 1250.0            # stored LFP rate (Hz)
WIN_N = 2560           # LFP samples per window (2.048 s)
FAST_FS = 250.0        # stored rate of the fast-band envelopes (they are smoothed below 100 Hz)
WIN_FAST_N = 512       # envelope samples per window
N_WIN = 160            # LFP windows kept per unit (5.5 min; about 80 MB for 100 rows)
N_WIN_FAST = 120       # of which this many also get the fast streams (about 4 min)
STREAM_S = 1200.0      # awake seconds streamed per unit (features use all of it)
CHUNK_S = 60.0         # seconds per streamed chunk
MARGIN_UM = 500.0      # rows kept above and below the hippocampus
GRID_UM = 20.0
LFP_SCALE = 0.25e-6    # volts per stored count (+-8.2 mV range)
MAINS = (50.0, 60.0)   # both are notched (labs on both continents), with two harmonics
UA = 'sexton-broadband/0.3 (research data; public datasets)'
QUOTA_STOP_GB = 900.0  # VACC temp: stop writing above this (Constitution 5.4)


def ensure_dirs():
    for d in (ROOT, TMP, SHARDS, CLAIMS, STATUS, UNITS, LOGS):
        os.makedirs(d, exist_ok=True)
