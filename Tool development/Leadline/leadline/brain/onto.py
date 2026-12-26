# -*- coding: utf-8 -*-
"""Atlas names for Leadline Brain, read from the model bundle (brain/ontology.json, written by Sexton Global's
sg.export_bundle from iblatlas and the Allen CCF 2017 structure tree)."""
import json
import os

import numpy as np

DIVISIONS = [('outside', 0), ('Isocortex', 315), ('OLF', 698), ('HPF', 1089), ('CTXsp', 703), ('STR', 477),
             ('PAL', 803), ('TH', 549), ('HY', 1097), ('MB', 313), ('P', 771), ('MY', 354), ('CB', 512),
             ('fiber tracts', 1009), ('VS', 73)]
DIV_NAMES = [d[0] for d in DIVISIONS]
DIV_LONG = {'outside': 'outside the brain', 'Isocortex': 'isocortex', 'OLF': 'olfactory areas',
            'HPF': 'hippocampal formation', 'CTXsp': 'cortical subplate', 'STR': 'striatum', 'PAL': 'pallidum',
            'TH': 'thalamus', 'HY': 'hypothalamus', 'MB': 'midbrain', 'P': 'pons', 'MY': 'medulla',
            'CB': 'cerebellum', 'fiber tracts': 'fiber tracts', 'VS': 'ventricles'}
LAYERS = ['L1', 'L2/3', 'L4', 'L5', 'L6a', 'L6b']
_DIR = {'path': None}
_CACHE = {}


def set_bundle(brain_dir):
    _DIR['path'] = str(brain_dir)
    _CACHE.clear()


def bundle_file(name):
    if not _DIR['path']:
        raise RuntimeError('Leadline Brain: no model bundle set (leadline.bundle.locate)')
    return os.path.join(_DIR['path'], name)


def ontology():
    if 'ont' not in _CACHE:
        _CACHE['ont'] = json.load(open(bundle_file('ontology.json'), encoding='utf-8'))
    return _CACHE['ont']


def beryl_classes():
    return np.array([b['id'] for b in ontology()['beryl']], np.int64)


def beryl(i):
    return ontology()['beryl'][int(i)]


def cosmos(i):
    return ontology()['cosmos'][int(i)]
