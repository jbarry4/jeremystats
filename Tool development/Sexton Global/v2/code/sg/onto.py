# -*- coding: utf-8 -*-
"""Allen mouse brain ontology for Sexton Global: every atlas id mapped to the levels the model learns.

Levels
  division  15 classes: outside the brain, the 12 Allen divisions (Isocortex, OLF, HPF, CTXsp, STR, PAL, TH,
            HY, MB, P, MY, CB), fiber tracts and the ventricles. 'root' (997) and anything that does not fall
            under one of them is unassigned (-1) and carries no loss.
  cosmos    IBL's Cosmos mapping (iblatlas): 10 regions, STR + PAL = CNU and P + MY = HB.
  beryl     IBL's Beryl mapping (iblatlas): 308 summary structures (the level IBL's Brain Wide Map reports).
  layer     isocortex layer L1, L2/3, L4, L5, L6a, L6b (-1 outside the isocortex).
Atlas ids are Allen structure ids (CCFv3 2017); negative (right hemisphere) ids are folded to positive, except -1,
which is this program's "no label" mark (an unknown acronym such as SHIELD's 'No Area', or a missing id). Until
2026-12-25 01:05 -1 was folded too and read as id 1 (TMv, hypothalamus): 3,440 SHIELD rows (the contacts at the top
of 434 of 458 probes), 291 OpenScope rows and 3 PFC-map rows were labelled hypothalamus.
"""
import re
from functools import lru_cache

import numpy as np

DIVISIONS = [('outside', 0), ('Isocortex', 315), ('OLF', 698), ('HPF', 1089), ('CTXsp', 703), ('STR', 477),
             ('PAL', 803), ('TH', 549), ('HY', 1097), ('MB', 313), ('P', 771), ('MY', 354), ('CB', 512),
             ('fiber tracts', 1009), ('VS', 73)]
DIV_NAMES = [d[0] for d in DIVISIONS]
DIV_OF_ID = {d[1]: i for i, d in enumerate(DIVISIONS) if d[1]}
LAYERS = ['L1', 'L2/3', 'L4', 'L5', 'L6a', 'L6b']
_LAYER_RE = re.compile(r'(1|2/3|2|3|4|5|6a|6b)$')


@lru_cache(1)
def regions():
    from iblatlas.regions import BrainRegions
    return BrainRegions()


@lru_cache(1)
def tables():
    """Lookup arrays for every level, aligned with 'keys' (the sorted non-negative Allen ids), built once.
    (Until 2026-12-25 these were dense arrays indexed by id: Allen ids reach 614,454,277, so that took about
    12 GB and a Python pass over 614 million entries for every class list.)"""
    br = regions()
    idx = {}
    for i, a in enumerate(br.id):
        if a >= 0 and int(a) not in idx:
            idx[int(a)] = i
    parent = {}
    for i, a in enumerate(br.id):
        if a >= 0:
            p = br.parent[i]
            parent[int(a)] = int(p) if np.isfinite(p) else None
    keys = np.array(sorted(idx), np.int64)
    n = len(keys)
    div = np.full(n, -1, np.int16)
    layer = np.full(n, -1, np.int16)
    beryl = np.full(n, -1, np.int64)
    cosmos = np.full(n, -1, np.int64)
    acr = {}
    for j, a in enumerate(keys.tolist()):
        i = idx[a]
        acr[a] = str(br.acronym[i])
        # walk up to the first division
        x, d, iso = a, -1, False
        seen = 0
        while x is not None and seen < 40:
            if x in DIV_OF_ID and d < 0:
                d = DIV_OF_ID[x]
            if x == 315:
                iso = True
            x = parent.get(x)
            seen += 1
        div[j] = d
        if iso:
            m = _LAYER_RE.search(acr[a])
            if m:
                s_ = m.group(1)
                s_ = {'2': '2/3', '3': '2/3'}.get(s_, s_)
                layer[j] = LAYERS.index('L' + s_)
        beryl[j] = int(br.id[br.mappings['Beryl'][i]])
        cosmos[j] = int(br.id[br.mappings['Cosmos'][i]])
    if n and keys[0] == 0:
        div[0] = 0
        beryl[0] = 0
        cosmos[0] = 0
    return {'keys': keys, 'div': div, 'layer': layer, 'beryl': beryl, 'cosmos': cosmos, 'acr': acr, 'parent': parent}


def acronym(a):
    a = int(a)
    if a == -1:
        return '?'
    return tables()['acr'].get(abs(a), '?')


def levels(atlas_ids):
    """(division, beryl id, cosmos id, layer) arrays for an array of Allen ids (NaN or <0 handled)."""
    t = tables()
    a = np.asarray(atlas_ids, float).ravel()
    ok = np.isfinite(a) & (a != -1)          # -1 = no label (never folded to id 1, TMv)
    ai = np.where(ok, np.abs(np.nan_to_num(a)), -1).astype(np.int64)
    keys = t['keys']
    pos = np.clip(np.searchsorted(keys, ai), 0, len(keys) - 1)
    ok &= (ai >= 0) & (keys[pos] == ai)
    out = []
    for k in ('div', 'beryl', 'cosmos', 'layer'):
        v = np.full(len(ai), -1, np.int64)
        v[ok] = t[k][pos[ok]]
        out.append(v)
    return tuple(out)


@lru_cache(1)
def _beryl_classes():
    t = tables()
    return tuple(sorted({int(v) for v in t['beryl'] if v >= 0} | {0}))


@lru_cache(1)
def _cosmos_classes():
    t = tables()
    return tuple(sorted({int(v) for v in t['cosmos'] if v >= 0} | {0}))


def beryl_classes():
    """Sorted Beryl ids (the 308 summary structures plus void 0), the class order of the beryl head."""
    return np.array(_beryl_classes(), np.int64)


def cosmos_classes():
    return np.array(_cosmos_classes(), np.int64)


def from_acronym(acrs):
    """Allen ids for acronym strings (unknown -> -1)."""
    br = regions()
    look = {}
    for i, a in enumerate(br.id):
        if a >= 0:
            look.setdefault(str(br.acronym[i]), int(a))
    return np.array([look.get(str(x).strip(), -1) for x in acrs], np.int64)
