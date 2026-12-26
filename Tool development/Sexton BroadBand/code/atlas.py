# -*- coding: utf-8 -*-
"""Allen CCFv3 (2017) at 25 um, the structure tree, and the hippocampal
classes the catalogue and the heat map count in.

The annotation and ontology are the copies Seahorse already downloaded into
%LOCALAPPDATA%/Jarvis/seahorse_raw (tools/seahorse/common.py); nothing is
fetched here. CCF axes are (AP, DV, LR) in um: AP grows posterior, DV grows
ventral, LR grows to the right (PIR); the midline is LR 5700.
"""
import gzip
import json
import os

import numpy as np

RAW = os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'),
                   'Jarvis', 'seahorse_raw')
RES = 25.0
SHAPE_UM = (13200.0, 8000.0, 11400.0)
MIDLINE_LR = 5700.0

# Hippocampal classes, finest first: a voxel takes the first class whose
# structure contains it. Ids from structure_graph_1 (CCFv3 2017).
CLASSES = [
    ('CA1', [382]),
    ('CA2', [423]),
    ('CA3', [463]),
    ('DG-mo', [10703]),
    ('DG-sg', [632]),
    ('DG-po', [10704]),
    ('DG', [726]),
    ('FC/IG', [982, 19]),
    ('SUB/ProS', [502, 484682470]),
    ('PRE/POST/PAR', [1084, 1037, 843]),
    ('ENT', [909]),
    ('HPF other', [1089]),
]
HPF_FIBERS = [  # fiber tracts that live inside the hippocampus' outline
    'alv', 'fi', 'df', 'hc', 'dhc', 'vhc', 'amc', 'fxs', 'fxprg', 'fxpo', 'fx', 'mct']


def read_nrrd(path):
    with open(path, 'rb') as f:
        hdr = {}
        f.readline()
        while True:
            line = f.readline()
            if line in (b'\n', b'\r\n', b''):
                break
            s = line.decode('ascii', 'replace').strip()
            if s.startswith('#') or ':' not in s:
                continue
            k, v = s.split(':', 1)
            hdr[k.strip().lower()] = v.lstrip('=').strip()
        data = f.read()
    if hdr.get('encoding') in ('gzip', 'gz'):
        data = gzip.decompress(data)
    t = hdr['type'].lower()
    dt = {'unsigned int': '<u4', 'uint32': '<u4', 'uint': '<u4', 'unsigned short': '<u2',
          'uint16': '<u2', 'ushort': '<u2', 'unsigned char': 'u1', 'uint8': 'u1', 'uchar': 'u1',
          'float': '<f4', 'short': '<i2', 'int16': '<i2'}[t]
    sizes = [int(x) for x in hdr['sizes'].split()]
    a = np.frombuffer(data, dtype=dt).reshape(sizes[::-1]).transpose()
    return np.ascontiguousarray(a), hdr


class Atlas:
    def __init__(self):
        self.ann, _ = read_nrrd(os.path.join(RAW, 'annotation_25.nrrd'))  # (528, 320, 456)
        g = json.load(open(os.path.join(RAW, 'structure_graph_1.json'), 'rb'))
        root = g['msg'][0] if 'msg' in g else g
        self.s = {}  # id -> dict(acronym, name, parent, color, path)

        def walk(n, path):
            p = path + [n['id']]
            self.s[n['id']] = {'acronym': n['acronym'], 'name': n['name'],
                               'parent': n.get('parent_structure_id'),
                               'color': n.get('color_hex_triplet'), 'path': p}
            for c in n.get('children', []):
                walk(c, p)
        walk(root, [])
        self.by_acr = {v['acronym']: k for k, v in self.s.items()}
        # class per structure id
        self.cls_names = [c[0] for c in CLASSES]
        self.cls_of = {}
        for sid, v in self.s.items():
            for ci, (_, ids) in enumerate(CLASSES):
                if any(i in v['path'] for i in ids):
                    self.cls_of[sid] = ci
                    break
        fib = {self.by_acr[a] for a in HPF_FIBERS if a in self.by_acr}
        self.fiber_ids = set()
        for sid, v in self.s.items():
            if any(i in v['path'] for i in fib):
                self.fiber_ids.add(sid)

    def ids_at(self, ap, dv, lr):
        ap, dv, lr = (np.asarray(x, float) for x in (ap, dv, lr))
        i = np.round(ap / RES).astype(int)
        j = np.round(dv / RES).astype(int)
        k = np.round(lr / RES).astype(int)
        ok = (i >= 0) & (i < self.ann.shape[0]) & (j >= 0) & (j < self.ann.shape[1]) & \
             (k >= 0) & (k < self.ann.shape[2]) & np.isfinite(ap) & np.isfinite(dv) & np.isfinite(lr)
        out = np.zeros(ap.shape, np.int64)
        out[ok] = self.ann[i[ok], j[ok], k[ok]]
        return out

    def acronym(self, sid):
        v = self.s.get(int(sid))
        return v['acronym'] if v else ('outside' if int(sid) == 0 else str(sid))

    def cls_index(self, sids):
        return np.array([self.cls_of.get(int(s), -1) for s in sids], int)

    def in_hpf(self, sids):
        return np.array([1089 in self.s.get(int(s), {'path': []})['path'] for s in sids], bool)

    def same_branch(self, a, b):
        """True when one structure contains the other (or they are equal)."""
        a, b = int(a), int(b)
        if a == b:
            return True
        pa = self.s.get(a, {'path': []})['path']
        pb = self.s.get(b, {'path': []})['path']
        return a in pb or b in pa

    def class_mask(self):
        """(528, 320, 456) int8 volume of class index, -1 outside the hippocampus."""
        ids = np.unique(self.ann)
        lut = {int(s): self.cls_of.get(int(s), -1) for s in ids}
        flat = np.vectorize(lambda s: lut[int(s)], otypes=[np.int8])(ids)
        idx = np.searchsorted(ids, self.ann)
        return flat[idx]
