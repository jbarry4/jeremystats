# -*- coding: utf-8 -*-
"""Set the status column of sources_v3.csv:  python -I set_source_status.py key="text" [key="text" ...]"""
import csv
import os
import sys

P = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'sources_v3.csv')
rows = list(csv.DictReader(open(P, encoding='utf-8')))
upd = dict(a.split('=', 1) for a in sys.argv[1:])
for r in rows:
    if r['key'] in upd:
        r['status'] = upd.pop(r['key'])
if upd:
    print('unknown keys:', list(upd))
tmp = P + '.tmp'
with open(tmp, 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)
os.replace(tmp, P)
print('updated', P)
