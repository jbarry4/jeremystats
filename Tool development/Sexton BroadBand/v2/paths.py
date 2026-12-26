# -*- coding: utf-8 -*-
"""Where things live for the v2 placement program (2026-12-12 decisions).

IBL (aggregate and raw 2.5 kHz LF) is on the local E: drive. The rest of the
public pool was copied to the VACC's temp space and is read from netfiles
until the packs are built. Packs, features and model runs are on E:;
summaries and reports go to netfiles beside the v1 model.

On the VACC the same code runs with SEXTON_EROOT (a node-local or temp
folder) and SEXTON_NETROOT (/netfiles/...) set in the environment.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
V1 = os.environ.get('SEXTON_V1') or os.path.join(os.path.dirname(HERE), 'model')
sys.path.insert(0, V1)

NETROOT = os.environ.get('SEXTON_NETROOT') or r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data'
NETRAW = os.path.join(NETROOT, 'raw')
CAT = os.path.join(NETROOT, 'catalogue')
EROOT = os.environ.get('SEXTON_EROOT') or r'E:\Sexton Data'
IBL_RAW = os.path.join(EROOT, 'raw', 'ibl_raw_lf')
IBL_DIR = os.path.join(EROOT, 'raw', 'ibl')
PACKS = os.environ.get('SEXTON_PACKS') or os.path.join(EROOT, 'packs')
FEATS = os.environ.get('SEXTON_FEATS') or os.path.join(EROOT, 'v2_features')
RUNS = os.path.join(EROOT, 'v2_runs')
OUTNET = os.path.join(NETROOT, 'model_v2')
APP = os.path.normpath(os.path.join(HERE, '..', '..', '..', '_Jarvis', 'app'))
for _d in (PACKS, FEATS, RUNS):
    os.makedirs(_d, exist_ok=True)

FS = 1250.0          # every pack's LFP rate
MARGIN_UM = 500.0    # rows kept above and below the hippocampus
MAX_SECONDS = 2400   # at most 40 min of awake LFP per pack
GRID_UM = 20.0       # the common row pitch features are computed on
