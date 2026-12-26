# -*- coding: utf-8 -*-
"""Our own unlabeled recordings for no-label pretraining only (decision D1, 2026-12-14).

barry_kcnt1       KCNT1 H3 sessions (the 2026-12-10 survey workbook's "H3 recordings": 156 sessions, 46 mice)
barry_pten_other  every PTEN-project recording folder on D:\\PTEN except the 12 WT baselines and mouse m6
Both: Neuralynx CSC1..CSC64 at 30 kHz read as the H3 (contact 1 at the top, 20 um apart), as StrataScope
reads them; the app's own reader (nlx.py, true polarity). No labels, never scored, never in supervised
training (data.py drops 'pretrain-only' units unless --pretrain). Awake only (D2): these recordings have
no behavior file or lab scoring here, so the shard builder keeps the stretches the delta/theta/EMG rule
calls awake (prep.awake_runs) from twice the usual streamed time.
"""
import json
import os
import re

import numpy as np

from .. import cfg
from ..util import log
from .pten import PtenReader, COHORT, STRATA

KCNT1_SURVEY = os.path.join(cfg.SB, '..', '..', 'KCNT1 Post Jarvis Analysis', 'Age Based EEG analysis',
                            'Recording Age Survey', 'Recording_Age_Survey_121026.xlsx')
PTEN_ROOT = os.environ.get('SEXTON_PTEN_ROOT') or r'D:\PTEN'
NETFILES_UNC = '\\\\netfiles03.uvm.edu\\bigdata_jbarry'
NETFILES_VACC = '/netfiles/bigdata_jbarry'


def _rows():
    return [{'axial_um': float((64 - k) * 20.0), 'ccf': [np.nan] * 3, 'csc': 'CSC%d.ncs' % k, 'bad': False}
            for k in range(1, 65)]


def _unit(source, uid, mouse, path, fs=30000.0, extra=None):
    u = {'unit': uid, 'source': source, 'tier': 'none', 'mouse': mouse, 'raw_dir': path, 'gid': uid, 'rows': _rows(),
         'fs': fs, 'subject': '%s/%s' % (source, mouse), 'dedupe': '%s/%s' % (source, uid), 'session': uid,
         'probe': 'H3', 'probe_model': 'Cambridge H3 64 x 20 um', 'label_kind': 'none', 'error_um': None,
         'precision': None, 'state': 'awake by the LFP/EMG rule', 'state_filter': 'lfp_emg', 'include': True,
         'flags': ['pretrain-only', 'never-score'], 'n_fast': 60}
    u.update(extra or {})
    return u


def plan_kcnt1():
    import pandas as pd
    d = pd.read_excel(os.path.normpath(KCNT1_SURVEY), sheet_name='H3 recordings')
    units = []
    for _, r in d.iterrows():
        path = str(r.get('Path') or '')
        if not path or str(r.get('Probe (final)')) != 'H3':
            continue
        mouse = str(int(r['Mouse'])) if pd.notna(r['Mouse']) else 'unknown'
        uid = 'kcnt1_m%s_%s_%s' % (mouse, r['Session'], os.path.basename(path.rstrip('\\/')))
        units.append(_unit('barry_kcnt1', uid, 'kcnt1_' + mouse, path,
                           extra={'genotype': str(r.get('Genotype (YH)')), 'vacc_path': path.replace(
                               NETFILES_UNC, NETFILES_VACC).replace('\\', '/')}))
    log('planned barry_kcnt1', len(units), 'sessions')
    return units


def plan_pten_other():
    base = {r['gid'] for r in json.load(open(COHORT))['recordings'] if r.get('condition') == 'base'}
    base_paths = set()
    for g in base:
        mp = os.path.join(STRATA, g, 'meta.json')
        if os.path.exists(mp):
            base_paths.add(os.path.normcase(os.path.normpath(json.load(open(mp))['path'])))
    units = []
    for root, dirs, files in os.walk(PTEN_ROOT):
        if 'CSC1.ncs' not in files:
            continue
        dirs[:] = []  # a recording folder: do not descend further
        p = os.path.normcase(os.path.normpath(root))
        if p in base_paths:
            continue
        low = root.lower()
        m = re.search(r'\\(m\d+)[^\\]*\\', low + '\\')
        mouse = m.group(1) if m else 'unknown'
        if mouse == 'm6':
            continue  # m6 stays out of PTEN work (user's rule)
        if os.path.getsize(os.path.join(root, 'CSC1.ncs')) < 50e6:
            continue  # short or aborted
        uid = 'pten_%s_%s' % (mouse, os.path.basename(root))
        units.append(_unit('barry_pten_other', uid, 'pten_' + mouse, root,
                           extra={'group': 'CTL' if '\\ctl\\' in low else 'PTEN' if '\\pten\\pten' in low else 'other'}))
    log('planned barry_pten_other', len(units), 'recordings')
    return units


class BarryReader(PtenReader):
    def __init__(self, unit):
        u = dict(unit)
        if os.name != 'nt' and unit.get('vacc_path'):
            u['raw_dir'] = unit['vacc_path']
        super().__init__(u)
        self.state_filter = 'lfp_emg'
        self.awake = [(int(60 * self.fs), self.n_samples - int(60 * self.fs))]


SOURCES = {'barry_kcnt1': (plan_kcnt1, lambda u: BarryReader(u)),
           'barry_pten_other': (plan_pten_other, lambda u: BarryReader(u))}
