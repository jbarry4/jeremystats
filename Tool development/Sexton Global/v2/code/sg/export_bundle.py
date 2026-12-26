# -*- coding: utf-8 -*-
"""Write the Leadline model bundle (VACC, CPU): the frozen networks and atlas tables the package needs, with no
pickles, no VACC paths and a sha256 manifest.

    python -m sg.export_bundle --tag L3 --hpc <sexton_v5 export folder, e.g. store/export/pspl> --out <folder>

Layout of <out>:
  brain/model_s<k>.npz      Global v2 final networks (every development mouse, one per seed): weights as arrays
  brain/model.json          architecture, feature names, normalisation, heads, class lists, feature groups dropped
  brain/atlas_25um.npz      Allen CCF 25 um volumes: division index (int8) and Beryl class index (int16)
  brain/ontology.json       division names, Beryl and Cosmos ids with acronyms and names, isocortex layers
  hippocampus/*.npz         Sexton v5 pspl fold models (f0-f4, 10 seeds each), unchanged files
  hippocampus/manifest.json their v5 manifest (sha256 per model)
  manifest.json             sha256 of every file above, versions, provenance
The sealed test mice never trained any of these models (sg.train asserts it); no lab recording did either.
"""
import argparse
import glob
import hashlib
import json
import os
import shutil

import numpy as np
import torch

from . import onto
from .traj import load_volumes


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', default='L3')
    ap.add_argument('--hpc', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--version', default='1.0.0')
    ap.add_argument('--stats', default='', help='sg.paper stats output with the fold-0 calibration temperatures '
                    '(default: <out>/../paper/stats.json, which must be for the same tag)')
    a = ap.parse_args()
    from . import cfg
    os.makedirs(os.path.join(a.out, 'brain'), exist_ok=True)
    os.makedirs(os.path.join(a.out, 'hippocampus'), exist_ok=True)
    meta = None
    for p in sorted(glob.glob(os.path.join(cfg.RUNS, a.tag, 'final_s*', 'model.pt'))):
        ck = torch.load(p, map_location='cpu', weights_only=False)
        seed = os.path.basename(os.path.dirname(p)).split('_s')[-1]
        # the sealed-test hash lives in the run's metrics.json (sg.train), not in the checkpoint
        mj = os.path.join(os.path.dirname(p), 'metrics.json')
        th = ck.get('test_hash') or (json.load(open(mj)).get('test_hash') if os.path.exists(mj) else None)
        if not th:
            raise RuntimeError('no sealed-test hash recorded for ' + p)
        np.savez_compressed(os.path.join(a.out, 'brain', 'model_s%s.npz' % seed),
                            **{k: v.numpy() for k, v in ck['state'].items()},
                            med=np.asarray(ck['med'], np.float32), iqr=np.asarray(ck['iqr'], np.float32))
        m = {'width': ck['args']['width'], 'heads': ck['heads'], 'fnames': list(ck['fnames']),
             'lm': ck['args'].get('lm', 'all'), 'drop_feats': ck['args'].get('drop_feats') or '',
             'frame': ck['args'].get('frame'), 'beryl_classes': [int(v) for v in ck['beryl_classes']],
             'cosmos_classes': [int(v) for v in ck['cosmos_classes']], 'test_hash': th,
             'sources': ck['args'].get('sources'), 'steps': ck['args'].get('steps')}
        if meta is None:
            meta = m
        elif {k: v for k, v in m.items()} != meta:
            raise RuntimeError('final models disagree on their architecture or inputs')
    from .featset import LM_GROUPS
    meta['dropped_prefixes'] = [x for x in meta['drop_feats'].split(',') if x] + list(LM_GROUPS[meta['lm']])
    # review round 2: the fused readout needs the training share of each division (logit adjustment, as
    # sg.regions.load_split, here over the final split = every development mouse) and its fold-0 settings, with the
    # calibration temperature fitted on fold 0 (sg.paper stats)
    from . import dataset as D
    from .paper import _srcs
    srcs, frame, _ = _srcs(a.tag, 'final_s0')
    shanks = D.load_all(srcs, frame=frame)
    dev = [s for s in shanks if not D.is_test(s.mouse)]
    C = len(onto.DIV_NAMES)
    cnt = np.ones(C)
    for s in dev:
        cnt += np.bincount(s.div[s.div >= 0], minlength=C)[:C]
    meta['div_log_prior'] = [float(v) for v in np.log(cnt / cnt.sum())]
    meta['div_prior_bins'] = int(cnt.sum() - C)
    fz = json.load(open(os.path.join(cfg.RUNS, a.tag, 'regions_fuse_folds1to4.json')))
    T = {'planned': 2.0, 'blind': 1.25}
    sp = a.stats or os.path.join(os.path.dirname(a.out.rstrip('/')), 'paper', 'stats.json')
    if os.path.exists(sp):
        js = json.load(open(sp))
        if js.get('tag') not in (None, a.tag):
            raise RuntimeError('%s holds calibration for tag %s, not %s' % (sp, js.get('tag'), a.tag))
        st = js['splits']['folds1to4']
        T = {m: st[m + '_calibration']['scaled']['T'] for m in ('planned', 'blind')}
    else:
        print('no stats file at %s: default temperatures %s' % (sp, T), flush=True)
    meta['fuse'] = {m: {**{k: float(v) for k, v in fz[m]['settings'].items()}, 'T': float(T[m])}
                    for m in ('planned', 'blind')}
    with open(os.path.join(a.out, 'brain', 'model.json'), 'w') as f:
        json.dump(meta, f, indent=1)
    div, ber, shape = load_volumes('cpu')
    np.savez_compressed(os.path.join(a.out, 'brain', 'atlas_25um.npz'), div=div.numpy().astype(np.int8),
                        ber=ber.numpy().astype(np.int16), vox_um=np.float32(25.0))
    t = onto.tables()
    bcls = onto.beryl_classes()
    ccls = onto.cosmos_classes()
    br = onto.regions()
    name_of = {int(i): str(n) for i, n in zip(br.id, br.name)}
    ont = {'divisions': list(onto.DIV_NAMES), 'division_allen_ids': [d[1] for d in onto.DIVISIONS],
           'layers': list(onto.LAYERS),
           'beryl': [{'id': int(v), 'acronym': onto.acronym(int(v)), 'name': name_of.get(abs(int(v)), '')}
                     for v in bcls],
           'cosmos': [{'id': int(v), 'acronym': onto.acronym(int(v)), 'name': name_of.get(abs(int(v)), '')}
                      for v in ccls]}
    json.dump(ont, open(os.path.join(a.out, 'brain', 'ontology.json'), 'w'), indent=1)
    del t
    man5 = json.load(open(os.path.join(a.hpc, 'manifest.json')))
    keep = {}
    for key, dig in man5.items():
        split = key.split('/')[0].rsplit('_', 1)[0]
        if split in ('f0', 'f1', 'f2', 'f3', 'f4'):
            src = os.path.join(a.hpc, key)
            if sha(src) != dig:
                raise RuntimeError('v5 checksum mismatch ' + key)
            dst = os.path.join(a.out, 'hippocampus', key.replace('/', '__'))
            shutil.copyfile(src, dst)
            keep[os.path.basename(dst)] = dig
    if len(keep) != 50:
        raise RuntimeError('expected 50 hippocampus fold models, found %d' % len(keep))
    json.dump(keep, open(os.path.join(a.out, 'hippocampus', 'manifest.json'), 'w'), indent=1)
    files = {}
    for root, _, fs in os.walk(a.out):
        for f in sorted(fs):
            if f == 'manifest.json' and root == a.out:
                continue
            p = os.path.join(root, f)
            files[os.path.relpath(p, a.out).replace(os.sep, '/')] = sha(p)
    man = {'bundle': 'leadline-models', 'version': a.version,
           'brain': {'from': 'Sexton Global v2 %s final_s* (development mice only; sealed test hash %s)'
                             % (a.tag, meta['test_hash'])},
           'hippocampus': {'from': 'Sexton v5 pspl f0-f4 (public data only; Steinmetz out; physiological frame)'},
           'files': files}
    json.dump(man, open(os.path.join(a.out, 'manifest.json'), 'w'), indent=1)
    print(json.dumps({k: v for k, v in man.items() if k != 'files'}, indent=1), len(files), 'files', flush=True)


if __name__ == '__main__':
    main()
