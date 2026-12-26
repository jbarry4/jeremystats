# -*- coding: utf-8 -*-
"""Freeze the v3 test set (Constitution 4.2; SEXTON_V3_PLAN.md 9.1). Run once, before any v3 training.

    python -I freeze_test.py [--write]

Rule: from each rich source (tier A or B labels with full LFP), about 5% of its mice, at least one when the
source has 8 or more mice; mice whose probes cross CA1 pyramidale and the granule layer are preferred.
The order is a SHA-256 of "sexton-v3-test|<mouse>", so the draw is fixed and reproducible. v2's 42
held-out probes (whole mice) stay held out. Every unit of a chosen mouse, in every source, is test data.
Writes v3/test_set.json with the list's own hash; without --write it only prints what it would choose.
"""
import argparse
import hashlib
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg, labels  # noqa: E402

RICH = ['shuman_000638', 'aeryjones2021_000165', 'ibl', 'allen_vc_raw', 'allen_vbn', 'openscope_dandi',
        'shield_001051']
OUT = os.path.join(cfg.V3, 'test_set.json')
V2_HOLDOUT = os.environ.get('SEXTON_V2_HOLDOUT') or r'E:\Sexton Data\v2_runs\holdout.json'


def load(source):
    p = os.path.join(cfg.UNITS, source + '.jsonl')
    if not os.path.exists(p):
        return None
    return [json.loads(ln) for ln in open(p, encoding='utf-8') if ln.strip()]


def crosses(u):
    """True when the unit's labels hold both CA1 pyramidale and the granule layer."""
    C = labels.common()
    if u.get('label_kind') == 'ccf':
        ccf = np.array([r['ccf'] for r in u['rows']], float)
        lay, _, _ = labels.from_ccf(ccf)
    elif u.get('label_kind') == 'author':
        lay, _, _, _ = labels.from_author(u['labels'], u.get('label_scheme', 'aery'))
    else:
        return False
    return bool((lay == C.CI['ca1sp']).any() and (lay == C.CI['gcl']).any())


def order_key(m):
    return hashlib.sha256(('sexton-v3-test|' + m).encode()).hexdigest()


def v2_holdout_mice():
    import pandas as pd
    if not os.path.exists(V2_HOLDOUT):
        return {}
    keys = json.load(open(V2_HOLDOUT))['keys']
    s = pd.read_parquet(os.path.join(cfg.CAT, 'sites.parquet'), columns=['dataset', 'subject', 'session', 'insertion'])
    s = s.drop_duplicates(['dataset', 'session', 'insertion'])
    out = {}
    for k in keys:
        ds, rid = k.split('/', 1)
        if ds == 'ibl':
            g = s[(s.dataset == 'ibl') & (s.insertion == rid)]
            if len(g):
                out.setdefault('ibl', set()).add('ibl/' + str(g.subject.iloc[0]))
        elif ds in ('allen_vc', 'allen_vbn'):
            ses = rid.split('_')[0]
            g = s[(s.dataset == ds) & (s.session.astype(str) == ses)]
            if len(g):
                src = 'allen_vc_raw' if ds == 'allen_vc' else 'allen_vbn'
                out.setdefault(src, set()).add('%s/%s' % ('allen_vc' if ds == 'allen_vc' else 'allen_vbn',
                                                           g.subject.iloc[0]))
        elif ds == 'openscope':
            sub = rid.split('_')[0].replace('sub-', '')
            out.setdefault('openscope_dandi', set()).add('openscope_dandi/' + sub)
        elif ds == 'steinmetz':
            out.setdefault('steinmetz', set()).add('steinmetz/' + rid.split('_')[0])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true')
    ap.add_argument('--frac', type=float, default=0.05)
    a = ap.parse_args()
    if os.path.exists(OUT) and a.write:
        print('test_set.json already exists: frozen sets are never redrawn (delete it only with the user)')
        return
    chosen, units_out, report = {}, {}, {}
    for src in RICH:
        U = load(src)
        if U is None:
            print('MISSING unit list for', src, '- plan it before freezing')
            if a.write:
                return
            continue
        U = [u for u in U if u.get('include', True)]
        if src == 'aeryjones2021_000165':
            U = [u for u in U if u.get('probe_model') == 'A1x32-6mm-50']  # the linear probes are the rich part
        mice = sorted({u['subject'] for u in U})
        cross = sorted({u['subject'] for u in U if crosses(u)})
        n = len(mice)
        k = max(1, int(round(a.frac * n))) if n >= 8 else 0
        pool = sorted(cross, key=order_key) + sorted(set(mice) - set(cross), key=order_key)
        pick = pool[:k]
        chosen[src] = pick
        report[src] = {'mice': n, 'crossing': len(cross), 'test': k}
    for src, ms in v2_holdout_mice().items():
        chosen.setdefault(src, [])
        for m in sorted(ms):
            if m not in chosen[src]:
                chosen[src].append(m)
        report.setdefault(src, {})['v2_holdout_mice'] = len(ms)
    all_mice = sorted({m for v in chosen.values() for m in v})
    for src in list(chosen) + [s for s in RICH if s not in chosen]:
        U = load(src) or []
        units_out[src] = sorted(u['unit'] for u in U if u['subject'] in all_mice)
    digest = hashlib.sha256(json.dumps(all_mice).encode()).hexdigest()
    rec = {'made': time.strftime('%Y-%m-%d %H:%M'), 'rule': __doc__.strip().splitlines()[2:7], 'frac': a.frac,
           'mice': chosen, 'all_mice': all_mice, 'units': units_out, 'report': report, 'hash': digest,
           'note': 'scored once, at the end (phase P7). Every view of these units is test data.'}
    for src, r in report.items():
        print('%-22s %s' % (src, r))
    print('test mice %d; units %d; hash %s' % (len(all_mice), sum(len(v) for v in units_out.values()), digest[:16]))
    if a.write:
        tmp = OUT + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(rec, f, indent=1)
        os.replace(tmp, OUT)
        print('written', OUT)


if __name__ == '__main__':
    main()
