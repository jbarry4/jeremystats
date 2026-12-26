# -*- coding: utf-8 -*-
"""Phase 2: how the frozen v2 model does against human layer calls (tier A), development mice only.

    python -I score_v2_tierA.py [--model-dir E:\\Sexton Data\\v2_runs\\final]

For every tier A shard (DANDI 000638 hippocampal shanks of the 11 control mice; DANDI 000165 linear-probe
sessions) whose mouse is NOT in test_set.json: v2's per-row layer probabilities (its 64-row windows slid 8
rows at a time and averaged), the per-contact reading (argmax), and the authors' layer for each contact.
Scores: exact layer, within one and within two contacts, raw and after one depth shift per source (the
same "frame correction" v2's own numbers use: a single offset for the whole source, chosen on these
data, so it is an upper bound). Entorhinal shanks of 000638 are scored by how many rows v2 calls
hippocampal (they are outside the hippocampus). Writes v3/scans/v2_vs_tierA.json and prints a table.
"""
import argparse
import glob
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg  # noqa: E402

for p in (cfg.V2, cfg.V1):
    if p not in sys.path:
        sys.path.insert(0, p)
import engine as E  # noqa: E402
import rounds  # noqa: E402,F401  (Models must be importable for unpickling)
import common as C  # noqa: E402

OUT = os.path.join(cfg.V3, 'scans', 'v2_vs_tierA.json')
HIP = [C.CI[c] for c in C.HIPPO]


def predict_probe(M, pr):
    G = pr['G']
    K = len(C.CLASSES)
    P = np.zeros((G, K))
    cnt = np.zeros(G)
    if G <= E.WIN:
        starts = [0]
    else:
        starts = list(range(0, G - E.WIN + 1, 8))
        if starts[-1] != G - E.WIN:
            starts.append(G - E.WIN)
    for r0 in starts:
        it = M.inputs(pr, r0)
        Pw = M.predict([it])[0]
        n = it[3]
        P[r0:r0 + n] += Pw
        cnt[r0:r0 + n] += 1
    return P / np.maximum(cnt, 1)[:, None]


def score(pred, truth, tol):
    ok = truth >= 0
    if not ok.any():
        return None
    return float(np.mean(E.tol_hits(pred, truth, tol)[ok]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model-dir', default=r'E:\Sexton Data\v2_runs\final')
    a = ap.parse_args()
    ts = os.path.join(cfg.V3, 'test_set.json')
    if not os.path.exists(ts):
        print('test_set.json is not frozen yet: freeze it first (tools/freeze_test.py --write)')
        return
    test = set(json.load(open(ts))['all_mice'])
    print('loading v2 model (7.6 GB)...', flush=True)
    M = pickle.load(open(os.path.join(a.model_dir, 'model.pkl'), 'rb'))
    res = []
    for src in ('shuman_000638', 'aeryjones2021_000165'):
        units = {json.loads(ln)['unit']: json.loads(ln) for ln in open(os.path.join(cfg.UNITS, src + '.jsonl'))}
        for d in sorted(glob.glob(os.path.join(cfg.SHARDS, src, '*'))):
            meta = json.load(open(os.path.join(d, 'meta.json')))
            u = meta['spec']
            if u['subject'] in test:
                continue
            pr = E.load_probe(os.path.join(d, 'features.npz'), with_labels=False)
            P = predict_probe(M, pr)
            rz = np.load(os.path.join(d, 'rows.npz'))
            g = rz['grid_row']
            truth = rz['layer']
            pred = P[g].argmax(1)
            rec = {'source': src, 'unit': meta['unit'], 'subject': u['subject'], 'rows': int(len(truth)),
                   'labeled_rows': int((truth >= 0).sum()), 'region': u.get('shank_region', 'HPC'),
                   'P': P.tolist(), 'grid_row': g.tolist(), 'truth': truth.tolist()}
            if rec['region'] == 'EC':
                rec['called_hippocampal'] = float(np.isin(pred, HIP).mean())
            else:
                for k in (0, 1, 2):
                    rec['tol%d' % k] = score(pred, truth, k)
            res.append(rec)
            print('%-22s %-30s %s' % (src, meta['unit'], {k: (round(v, 3) if isinstance(v, float) else v)
                                                        for k, v in rec.items() if k.startswith(('tol', 'called'))}),
                  flush=True)
    # one depth shift per source (frame correction), chosen on these data
    summary = {}
    for src in ('shuman_000638', 'aeryjones2021_000165'):
        rr = [r for r in res if r['source'] == src and r['region'] != 'EC']
        if not rr:
            continue
        best = None
        for s in range(-15, 16):
            tot = {0: [], 1: [], 2: []}
            for r in rr:
                P = np.array(r['P'])
                gg = np.clip(np.array(r['grid_row']) + s, 0, len(P) - 1)
                pred = P[gg].argmax(1)
                truth = np.array(r['truth'])
                for k in tot:
                    v = score(pred, truth, k)
                    if v is not None:
                        tot[k].append(v)
            m = {k: float(np.mean(v)) for k, v in tot.items() if v}
            if best is None or m.get(0, 0) > best[1].get(0, 0):
                best = (s, m)
        raw = {k: float(np.mean([r['tol%d' % k] for r in rr if r.get('tol%d' % k) is not None])) for k in (0, 1, 2)}
        ec = [r['called_hippocampal'] for r in res if r['source'] == src and r['region'] == 'EC']
        summary[src] = {'units': len(rr), 'mice': len({r['subject'] for r in rr}), 'raw': raw,
                        'frame_shift_grid_rows': best[0], 'frame_corrected': best[1],
                        'ec_rows_called_hippocampal': float(np.mean(ec)) if ec else None}
    for r in res:
        r.pop('P', None)
    with open(OUT, 'w', encoding='utf-8') as f:
        json.dump({'summary': summary, 'units': res}, f, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == '__main__':
    main()
