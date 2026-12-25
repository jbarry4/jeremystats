# -*- coding: utf-8 -*-
"""A CA1 chandelier (axo-axonic) cell for the talk's 3D, placed the way
Seahorse places its slice-traced cells (tools/seahorse/cells.py, kind 'slice').

    python place_chandelier.py

The cell: TF35, a rat CA1 axo-axonic cell recorded and labelled in vivo
(juxtacellular), PV+ and ErbB4+, Klausberger archive on NeuroMorpho.Org;
Forro T, Valenti O, Lasztoczi B, Klausberger T (2015) Cereb Cortex 25:1228-1240.
NeuroMorpho has no complete mouse CA1 chandelier with an axon in 3D (the mouse
CA1 ones are 2D, or have no axon), so, as Seahorse does for its other types,
the cell falls back to rat and says so on screen. It is not rescaled.

Placement (Seahorse's rule for slice cells): its soma goes to the oriens /
pyramidale border near Seahorse's CA1 pyramidal cell (MouseLight AA0306), and
it is turned so its arbors fall in the layers named for them: dendrites across
CA1 (oriens to lacunosum-moleculare), axon in the pyramidal layer, where the
pyramidal cells' axon initial segments are. Then, like Seahorse's 'reaches',
it is shifted (at most 60 um) so the axon node nearest AA0306's axon initial
segment touches it: "positioned for the story", flagged in the header.

Reads the Seahorse volumes and cells from _Jarvis/app/web/seahorse/; downloads
the tracing once into %LOCALAPPDATA%/Jarvis/seahorse_raw/swc (as Seahorse does).
Writes ../assets/aac1.shb.gz (Seahorse's blob format, same arrays as
cells.shb.gz: p: t: r: a:) so it can be merged into cells.shb.gz as is.
"""
import gzip
import json
import os
import struct
import sys
import urllib.parse
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(os.path.join(HERE, '..', '..', '..', 'app'))
SEA = os.path.join(APP, 'web', 'seahorse')
RAW = os.path.join(os.environ.get('LOCALAPPDATA') or os.path.expanduser('~'), 'Jarvis', 'seahorse_raw')
OUT = os.path.join(HERE, '..', 'assets', 'aac1.shb.gz')
sys.path.insert(0, os.path.join(APP, 'tools', 'seahorse'))
from common import write_blob  # noqa: E402  (Seahorse's own writer: same format, byte for byte)

NAME = 'TF35-Axo-axonic-cell'
MAX_NUDGE_UM = 60.0      # within the 50-100 um registration error Seahorse allows for its own nudges
UA = {'User-Agent': 'jarvis-seahorse-build/1.0'}


def read_blob(path):
    raw = gzip.open(path).read()
    hl = struct.unpack('<I', raw[4:8])[0]
    h = json.loads(raw[8:8 + hl].decode())
    base = 8 + hl
    arrs = {}
    for a in h['arrays']:
        arrs[a['name']] = np.frombuffer(raw[base + a['offset']: base + a['offset'] + a['nbytes']], np.dtype(a['dtype'])).reshape(a['shape'])
    return h, arrs


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        return r.read()


def tracing():
    d = os.path.join(RAW, 'swc')
    os.makedirs(d, exist_ok=True)
    meta_p = os.path.join(d, NAME + '.meta.json')
    swc_p = os.path.join(d, NAME + '.cng.swc')
    if not os.path.exists(meta_p):
        m = json.loads(get('https://neuromorpho.org/api/neuron/name/' + urllib.parse.quote(NAME)).decode())
        json.dump(m, open(meta_p, 'w'), indent=1)
    m = json.load(open(meta_p))
    if not os.path.exists(swc_p):
        arch = m['archive'].lower().replace(' ', '%20')
        url = 'https://neuromorpho.org/dableFiles/%s/CNG%%20version/%s.CNG.swc' % (arch, urllib.parse.quote(NAME))
        open(swc_p, 'wb').write(get(url))
    rows = []
    for line in open(swc_p, encoding='latin-1'):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        p = line.split()
        rows.append((int(float(p[0])), int(float(p[1])), float(p[2]), float(p[3]), float(p[4]), float(p[5]), int(float(p[6]))))
    ids = {r[0]: i for i, r in enumerate(rows)}
    xyz = np.array([[r[2], r[3], r[4]] for r in rows], float)
    typ = np.array([r[1] for r in rows], np.int16)
    rad = np.array([r[5] for r in rows], np.float32)
    par = np.array([ids.get(r[6], -1) for r in rows], np.int64)
    return m, xyz, typ, rad, par


def simplify(xyz, typ, rad, par, step=6.0):
    """Seahorse's simplify (cells.py): somata, branch points and tips, and a
    point every `step` um along unbranched runs."""
    n = len(xyz)
    kids = np.zeros(n, np.int32)
    for p in par:
        if p >= 0:
            kids[p] += 1
    keep = np.zeros(n, bool)
    keep[(par < 0) | (kids != 1) | (typ == 1)] = True
    run = np.zeros(n)
    for i in range(n):
        p = par[i]
        if p < 0:
            continue
        if typ[i] != typ[p]:
            keep[i] = True
        run[i] = (0.0 if keep[p] else run[p]) + float(np.linalg.norm(xyz[i] - xyz[p]))
        if run[i] >= step:
            keep[i] = True
    new = -np.ones(n, np.int64)
    new[keep] = np.arange(keep.sum())
    npar = -np.ones(keep.sum(), np.int64)
    for i in np.nonzero(keep)[0]:
        p = par[i]
        while p >= 0 and not keep[p]:
            p = par[p]
        npar[new[i]] = new[p] if p >= 0 else -1
    return xyz[keep], typ[keep], rad[keep], npar


def path_len(xyz, par):
    out = np.zeros(len(xyz))
    for i in range(len(xyz)):
        p = par[i]
        if p >= 0:
            out[i] = out[p] + float(np.linalg.norm(xyz[i] - xyz[p]))
    return out


def random_rotations(n, rng):
    q = rng.normal(size=(n, 4))
    q /= np.linalg.norm(q, axis=1, keepdims=True)
    w, x, y, z = q.T
    return np.stack([
        np.stack([1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], -1),
        np.stack([2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], -1),
        np.stack([2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)], -1)], 1)


class Lam:
    """The laminae at 10 um (fine10), 20 um elsewhere (hip20); right side."""
    def __init__(self):
        self.hf, a = read_blob(os.path.join(SEA, 'fine10.shb.gz'))
        self.F = a['labels']
        self.fo = np.array(self.hf['origin_um'], float)
        self.hh, b = read_blob(os.path.join(SEA, 'hip20.shb.gz'))
        self.H = b['labels']
        self.ho = np.array(self.hh['origin_um'], float)
        self.code = {l['key']: l['code'] for l in self.hf['lamina']}
        self.key = {l['code']: l['key'] for l in self.hf['lamina']}

    def __call__(self, um):
        um = np.atleast_2d(um).astype(float).copy()
        um[:, 2] = np.where(um[:, 2] < 5700, 11400 - um[:, 2], um[:, 2])
        out = np.zeros(len(um), np.uint8)
        i = np.floor((um - self.fo) / 10).astype(int)
        ok = np.all((i >= 0) & (i < np.array(self.F.shape)), axis=1)
        out[ok] = self.F[i[ok, 0], i[ok, 1], i[ok, 2]]
        j = np.floor((um - self.ho) / 20).astype(int)
        ok2 = (~ok) & np.all((j >= 0) & (j < np.array(self.H.shape)), axis=1)
        out[ok2] = self.H[j[ok2, 0], j[ok2, 1], j[ok2, 2]]
        return out


def main():
    lam = Lam()
    C = lam.code
    hc, ac = read_blob(os.path.join(SEA, 'cells.shb.gz'))
    ca1 = next(c for c in hc['cells'] if c['key'] == 'ca1')
    P1, T1, A1 = ac['p:ca1'].astype(float), ac['t:ca1'], ac['a:ca1'].astype(np.int64)
    pl1 = path_len(P1, A1)
    ax1 = np.nonzero(T1 == 2)[0]
    ais = int(ax1[int(np.argmin(np.abs(pl1[ax1] - 25.0)))])        # Seahorse's ais_node: 25 um out along the axon
    ais_um = P1[ais]
    soma1 = np.array(ca1['soma_um'], float)
    print('CA1 cell AA0306 soma', soma1.round(), 'AIS', ais_um.round(1), lam.key.get(int(lam(ais_um)[0])))

    m, xyz, typ, rad, par = tracing()
    xyz, typ, rad, par = simplify(xyz, typ, rad, par, 6.0)
    soma = xyz[typ == 1].mean(axis=0)
    local = xyz - soma
    print(NAME, len(xyz), 'points after simplify;', int((typ == 2).sum()), 'axon,', int(np.isin(typ, (3, 4)).sum()), 'dendrite')

    # segment midpoints and lengths, per arbor
    child = np.nonzero(par >= 0)[0]
    mid = (local[child] + local[par[child]]) / 2
    seg = np.linalg.norm(local[child] - local[par[child]], axis=1)
    t = typ[child]
    rng = np.random.default_rng(7)
    D = np.nonzero(np.isin(t, (3, 4)))[0]
    Ax = np.nonzero(t == 2)[0]
    D = D if len(D) <= 1500 else rng.choice(D, 1500, replace=False)
    Ax = Ax if len(Ax) <= 2500 else rng.choice(Ax, 2500, replace=False)
    wD, wA = seg[D] / seg[D].sum(), seg[Ax] / seg[Ax].sum()
    ca1_all = np.zeros(256, float)
    for k in ('ca1so', 'ca1sp', 'ca1sr', 'ca1slm'):
        ca1_all[C[k]] = 1.0
    ax_ok = np.zeros(256, float)
    ax_ok[C['ca1sp']] = 1.0
    ax_ok[C['ca1so']] = 0.45            # cartridges run at the oriens border of the pyramidal layer
    reach = np.zeros(256, float)
    reach[C['ca1slm']] = 1.0
    reach[C['ca1sr']] = 0.5

    # soma candidates: oriens voxels within 40 um of the pyramidal layer, within 160 um of AA0306's soma
    lo = np.floor((soma1 - 200 - lam.fo) / 10).astype(int)
    hi = np.ceil((soma1 + 200 - lam.fo) / 10).astype(int)
    sub = lam.F[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]]
    ii = np.argwhere(sub == C['ca1so'])
    cand = (ii + lo) * 10 + lam.fo + 5
    sp = np.argwhere(sub == C['ca1sp'])
    spum = (sp + lo) * 10 + lam.fo + 5
    from scipy.spatial import cKDTree
    dsp, _ = cKDTree(spum).query(cand)
    cand = cand[(dsp < 40) & (np.linalg.norm(cand - soma1, axis=1) < 160)]
    if len(cand) > 70:
        cand = cand[rng.choice(len(cand), 70, replace=False)]
    print('soma candidates', len(cand))

    def score(R, s):
        q = mid[D] @ R.T + s
        ld = lam(q)
        sd = float((wD * ca1_all[ld]).sum()) + 0.25 * float((wD * reach[ld]).sum())
        qa = mid[Ax] @ R.T + s
        sa = float((wA * ax_ok[lam(qa)]).sum())
        # and its cartridges near AA0306's axon initial segment (the cell it is placed to meet)
        g = float(np.min(np.linalg.norm(qa - ais_um, axis=1)))
        return 0.5 * sd + 0.5 * sa + 0.25 * np.exp(-g / 30.0)

    pool = []
    for R in random_rotations(500, rng):
        for s in cand:
            pool.append((score(R, s), R, s))
    pool.sort(key=lambda x: -x[0])
    print('coarse best %.3f' % pool[0][0])
    # refine the best few: small turns about each, and nearby somata (kept within 150 um of AA0306's)
    axn_all = np.nonzero(typ == 2)[0]

    def refine(sc0, R0, s0):
        for it in range(300):
            ang = np.radians(rng.normal(0, 7))
            axis = rng.normal(size=3)
            axis /= np.linalg.norm(axis)
            K = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
            R = (np.eye(3) + np.sin(ang) * K + (1 - np.cos(ang)) * K @ K) @ R0
            s = s0 + rng.normal(0, 8, 3)
            if lam(s)[0] not in (C['ca1so'], C['ca1sp']) or np.linalg.norm(s - soma1) > 150:
                continue
            sc = score(R, s)
            if sc > sc0:
                sc0, R0, s0 = sc, R, s
        return sc0, R0, s0
    done = [refine(*p) for p in pool[:12]]
    top = max(d[0] for d in done)
    # as Seahorse chooses among good fits (cells.py 'reaches'): of those within 0.06 of the best,
    # the one whose axon passes nearest the pyramidal cell's axon initial segment
    good = [d for d in done if d[0] >= top - 0.06]

    def gap_of(d):
        P = local @ d[1].T + d[2]
        return float(np.min(np.linalg.norm(P[axn_all] - ais_um, axis=1)))
    sc0, R0, s0 = min(good, key=gap_of)
    print('refined best %.3f; chose %.3f' % (top, sc0), 'soma', s0.round(1), lam.key.get(int(lam(s0)[0])), 'gap %.1f um' % gap_of((sc0, R0, s0)))
    placed = local @ R0.T + s0

    # where its arbors fell
    def frac(mask, P):
        L = lam(P)
        out = {}
        for k in ('ca1so', 'ca1sp', 'ca1sr', 'ca1slm'):
            out[k] = round(float((L[mask] == C[k]).mean()), 3)
        out['other'] = round(1 - sum(out.values()), 3)
        return out
    fd, fa = frac(np.isin(typ, (3, 4)), placed), frac(typ == 2, placed)
    print('dendrites', fd)
    print('axon     ', fa)

    # the story: the nearest axon node to AA0306's axon initial segment, closed if within reach
    axn = np.nonzero(typ == 2)[0]
    dd = np.linalg.norm(placed[axn] - ais_um, axis=1)
    k = int(np.argmin(dd))
    gap = float(dd[k])
    shift = ais_um - placed[axn[k]]
    moved = gap <= MAX_NUDGE_UM
    if moved:
        placed = placed + shift
    print('nearest cartridge to the AIS: %.1f um ->' % gap, 'shifted' if moved else 'left (too far)')

    soma_um = placed[typ == 1].mean(axis=0) if (typ == 1).any() else placed[0]
    info = {
        'key': 'aac1', 'type': 'aac', 'n': int(len(placed)),
        'soma_um': [round(float(x), 1) for x in soma_um],
        'soma_lamina': lam.key.get(int(lam(soma_um)[0]), 'none'), 'soma_allen': 'CA1',
        'source': {'kind': 'slice', 'neuron_name': m['neuron_name'], 'neuron_id': m.get('neuron_id'), 'archive': m['archive'],
                   'species': m['species'], 'strain': m.get('strain'), 'brain_region': m.get('brain_region'),
                   'cell_type': m.get('cell_type'), 'domain': m.get('domain'), 'integrity': m.get('physical_Integrity'),
                   'protocol': m.get('protocol'), 'doi': m.get('reference_doi'), 'pmid': m.get('reference_pmid'),
                   'cite': 'Forro T, Valenti O, Lasztoczi B, Klausberger T (2015) Cereb Cortex 25:1228-1240',
                   'url': 'https://neuromorpho.org/neuron_info.jsp?neuron_name=' + urllib.parse.quote(m['neuron_name']),
                   'fit': {'score': round(sc0, 3), 'layers': {'soma': ['ca1so'], 'dend': ['ca1so', 'ca1sp', 'ca1sr', 'ca1slm'], 'axon': ['ca1sp']},
                           'dend_fraction': fd, 'axon_fraction': fa}},
        'story': {'reaches': 'ca1', 'what': 'ais', 'gap_um': round(gap, 1), 'shift_um': [round(float(x), 2) for x in shift],
                  'moved': bool(moved), 'node': int(axn[k]), 'target_node': ais, 'at_um': [round(float(x), 1) for x in ais_um]},
    }
    arrays = [('p:aac1', placed.astype(np.float32)), ('t:aac1', typ.astype(np.uint8)),
              ('r:aac1', rad.astype(np.float32)), ('a:aac1', par.astype(np.int32))]
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    n = write_blob(OUT, {'kind': 'cells', 'unit': 'um', 'order': 'AP,DV,ML', 'cells': [info]}, arrays)
    print('wrote', OUT, n, 'bytes')


if __name__ == '__main__':
    main()
