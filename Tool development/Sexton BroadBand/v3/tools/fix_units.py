# -*- coding: utf-8 -*-
"""Repair planned unit lists in place, without re-reading any remote file.

    python -I fix_units.py            dedupe ids in every list; add known per-source fixes
Fixes applied:
  * duplicate unit ids (SHIELD's missing session ids): run.dedupe_ids, first occurrence keeps its id
  * pfcmap_001260: volts_per_unit 4.6875e-6 (counts stored as 'volts')
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from sexton import cfg  # noqa: E402
from sexton.run import dedupe_ids  # noqa: E402

for fn in sorted(os.listdir(cfg.UNITS)):
    if not fn.endswith('.jsonl'):
        continue
    p = os.path.join(cfg.UNITS, fn)
    U = [json.loads(ln) for ln in open(p, encoding='utf-8') if ln.strip()]
    before = len({u['unit'] for u in U})
    U = dedupe_ids(U)
    if fn.startswith('pfcmap_001260'):
        for u in U:
            u['volts_per_unit'] = 4.6875e-6
    tmp = p + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        for u in U:
            f.write(json.dumps(u, default=str) + '\n')
    os.replace(tmp, p)
    print('%-28s %5d units, %5d unique ids before, %5d after' % (fn, len(U), before, len({u['unit'] for u in U})))
