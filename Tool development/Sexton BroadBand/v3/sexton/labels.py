# -*- coding: utf-8 -*-
"""Labels for every row, whatever kind of label a source has (Constitution Article 3).

Three heads share one vocabulary:
  layer     v1/v2's 16 classes (model/common.py CLASSES) from the Seahorse laminae; -1 = no claim
  subfield  CA1, CA2, CA3, DG, SUB, HPF (other hippocampal formation), CTX, WM, TH, OTHER, OUT; -1 = no claim
  region    HIP (hippocampus proper), HPF, CTX, WM, TH, OTHER, OUT; -1 = no claim
Atlas labels come from each row's CCF position through common.LabelAtlas (the same code v2 used).
Author labels (tier A) and region names (tier D) are mapped by the tables below; anything unknown is -1
and is logged, never guessed.
"""
import os
import re
import sys

import numpy as np

from . import cfg

SUBFIELDS = ['CA1', 'CA2', 'CA3', 'DG', 'SUB', 'HPF', 'CTX', 'WM', 'TH', 'OTHER', 'OUT']
REGIONS = ['HIP', 'HPF', 'CTX', 'WM', 'TH', 'OTHER', 'OUT']
SI = {s: i for i, s in enumerate(SUBFIELDS)}
RI = {s: i for i, s in enumerate(REGIONS)}
SUB_TO_REGION = {'CA1': 'HIP', 'CA2': 'HIP', 'CA3': 'HIP', 'DG': 'HIP', 'SUB': 'HPF', 'HPF': 'HPF', 'CTX': 'CTX',
                 'WM': 'WM', 'TH': 'TH', 'OTHER': 'OTHER', 'OUT': 'OUT'}

_C = None


def common():
    """v1's common module (CLASSES, CI, LabelAtlas)."""
    global _C
    if _C is None:
        if cfg.V1 not in sys.path:
            sys.path.insert(0, cfg.V1)
        import common as C  # noqa: E402
        _C = C
    return _C


def classes():
    return list(common().CLASSES)


CLASS_TO_SUB = {'ctx': 'CTX', 'wm': 'WM', 'alv': 'WM', 'ca1so': 'CA1', 'ca1sp': 'CA1', 'ca1sr': 'CA1',
                'ca1slm': 'CA1', 'ml_up': 'DG', 'gcl': 'DG', 'hil': 'DG', 'ml_lo': 'DG', 'ca3': 'CA3', 'ca2': 'CA2',
                'sub': 'SUB', 'th': 'TH', 'other': 'OTHER'}

_ATLAS = None


def atlas():
    global _ATLAS
    if _ATLAS is None:
        _ATLAS = common().LabelAtlas()
    return _ATLAS


def from_ccf(ccf):
    """(layer, subfield, region) int arrays for rows with CCF (AP, DV, LR) in um; NaN rows get -1."""
    C = common()
    ccf = np.asarray(ccf, float)
    n = len(ccf)
    layer = np.full(n, -1, int)
    ok = np.isfinite(ccf).all(axis=1)
    if ok.any():
        A = atlas()
        layer[ok] = A.classes_at(ccf[ok, 0], ccf[ok, 1], ccf[ok, 2])
        # outside the brain: the coarse 'other' class covers it; mark OUT for the subfield head
        sid = A.A.ids_at(ccf[ok, 0], ccf[ok, 1], ccf[ok, 2])
    sub = np.full(n, -1, int)
    reg = np.full(n, -1, int)
    for i in np.flatnonzero(ok):
        cname = C.CLASSES[layer[i]]
        s = CLASS_TO_SUB[cname]
        if cname == 'other':
            j = int(np.flatnonzero(np.flatnonzero(ok) == i)[0])
            sid_i = int(sid[j])
            if sid_i == 0:
                s = 'OUT'
            elif A.A.in_hpf([sid_i])[0]:
                s = 'HPF'
        sub[i] = SI[s]
        reg[i] = RI[SUB_TO_REGION[s]]
    return layer, sub, reg


# ------------------------------------------------------------------ author labels (tier A)
def _norm(t):
    return re.sub(r'\s+', ' ', str(t).strip().lower())


# DANDI 000638 (Feng, Dong, Shuman): one label per channel
SHUMAN = {'or': 'ca1so', 'pyr': 'ca1sp', 'rad': 'ca1sr', 'lm': 'ca1slm', 'mol': 'ml_up', 'gc': 'gcl', 'hil': 'hil',
          'ca3sp': 'ca3', 'ca3sr': 'ca3', 'ca3so': 'ca3'}
SHUMAN_SUB = {'lb': 'DG', 'mec1': 'HPF', 'mec2': 'HPF', 'mec3': 'HPF', 'mec5': 'HPF', 'lec2': 'HPF', 'lec3': 'HPF'}

# DANDI 000165 (Aery Jones 2021): one label per site; 'mua' and number suffixes are notes
AERY = {'cortex': 'ctx', 'cc': 'wm', 'alv': 'alv', 'ca1-so': 'ca1so', 'ca1-pyr': 'ca1sp', 'ca1-sr': 'ca1sr',
        'ca1-slm': 'ca1slm', 'dg-mol': 'ml_up', 'dg-low mol': 'ml_lo', 'dg-hil': 'hil', 'hil': 'hil',
        'ca3-pyr': 'ca3', 'ca3-so': 'ca3', 'ca3-sr': 'ca3', 'ca3-slu': 'ca3', 'ca2-pyr': 'ca2'}
AERY_SUB = {'dg-gc': 'DG', 'dg-low gc': 'DG', 'dg-up gc': 'DG'}   # granule layer of either blade: DG, no layer claim
AERY_GC = {'dg-gc', 'dg-up gc', 'dg-low gc'}


def from_author(names, scheme):
    """Map author layer names to (layer, subfield, region); returns the arrays and the unknown names."""
    C = common()
    n = len(names)
    layer = np.full(n, -1, int)
    sub = np.full(n, -1, int)
    reg = np.full(n, -1, int)
    unknown = set()
    for i, t in enumerate(names):
        k = _norm(t)
        if scheme == 'buzsaki':  # names already mapped to v1 classes by the planner
            if k in C.CI:
                layer[i] = C.CI[k]
                s = CLASS_TO_SUB[k]
                sub[i] = SI[s]
                reg[i] = RI[SUB_TO_REGION[s]]
            continue
        if scheme == 'aery':
            k = re.sub(r'\s*(mua|\d+)$', '', k).strip()
            k = re.sub(r'\s*(mua|\d+)$', '', k).strip()
            table, subt = AERY, AERY_SUB
        else:
            table, subt = SHUMAN, SHUMAN_SUB
        if k in table:
            layer[i] = C.CI[table[k]]
            s = CLASS_TO_SUB[table[k]]
        elif k in subt:
            s = subt[k]
        elif scheme == 'aery' and k in AERY_GC:
            layer[i] = C.CI['gcl']
            s = 'DG'
        elif k in ('n/a', 'na', '', 'deep-deep', 'unknown'):
            continue
        else:
            unknown.add(t)
            continue
        if scheme == 'aery' and k in AERY_GC:
            layer[i] = C.CI['gcl']
        sub[i] = SI[s]
        reg[i] = RI[SUB_TO_REGION[s]]
    return layer, sub, reg, sorted(unknown)


# ------------------------------------------------------------------ Allen acronyms (atlas labels without positions)
def from_acronyms(acrs):
    """(subfield, region) per row from Allen structure acronyms (no layer claim: no position is given)."""
    A = atlas().A
    want = [('CA1', [382]), ('CA2', [423]), ('CA3', [463]), ('DG', [726]), ('SUB', [502, 484682470]),
            ('HPF', [1089]), ('CTX', [315, 698, 703]), ('WM', [1009, 73]), ('TH', [549])]
    sub = np.full(len(acrs), -1, int)
    reg = np.full(len(acrs), -1, int)
    for i, a in enumerate(acrs):
        t = str(a).strip()
        if t.lower() in ('out_of_the_brain', 'root', 'void', 'outside', ''):
            if t.lower() in ('out_of_the_brain', 'outside'):
                sub[i], reg[i] = SI['OUT'], RI['OUT']
            continue
        sid = A.by_acr.get(t)
        if sid is None:
            continue
        path = A.s[sid]['path']
        s = 'OTHER'
        for name, ids in want:
            if any(x in path for x in ids):
                s = name
                break
        sub[i], reg[i] = SI[s], RI[SUB_TO_REGION[s]]
    return sub, reg


# ------------------------------------------------------------------ region names (tier D)
REGION_WORDS = [(r'\bca1\b|field ca1|dca1|vca1', 'CA1'), (r'\bca2\b', 'CA2'), (r'\bca3\b', 'CA3'),
                (r'dentate|\bdg\b', 'DG'), (r'subicul|\bsub\b|pros', 'SUB'),
                (r'postsubic|presubic|parasubic|entorhinal|\bmec\b|\blec\b|\bent', 'HPF'),
                (r'hippoc|\bhpc\b|\bhpf\b|dhpc|vhpc', None), (r'thalam|\bth\b', 'TH'),
                (r'cortex|\bctx\b|\bvis|\bmo[sp]\b|\bss', 'CTX')]


def from_region_name(name):
    """(subfield, region) codes for a free-text region name; -1 when it says nothing usable."""
    t = _norm(name)
    for pat, s in REGION_WORDS:
        if re.search(pat, t):
            if s is None:
                return -1, RI['HIP']
            return SI[s], RI[SUB_TO_REGION[s]]
    return -1, -1
