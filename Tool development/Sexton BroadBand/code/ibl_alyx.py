# -*- coding: utf-8 -*-
"""Pull every probe insertion from IBL's public Alyx (subject, lab, session,
probe model, histology picks, alignment QC) into raw/ibl/.

    python -I ibl_alyx.py

Uses the public read-only login IBL documents for openalyx
(intbrainlab / international); no account of ours is involved.
"""
import gzip
import json
import os

import pandas as pd
import requests

ROOT = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data'
BASE = 'https://openalyx.internationalbrainlab.org'


def main():
    s = requests.Session()
    tok = s.post(BASE + '/auth-token', data={'username': 'intbrainlab', 'password': 'international'},
                 timeout=60).json()['token']
    s.headers['Authorization'] = 'Token ' + tok
    import time
    out, url = [], BASE + '/insertions?limit=100&offset=0'
    while url:
        for k in range(8):
            try:
                r = s.get(url, timeout=300).json()
                if 'results' in r:
                    break
                print('retry', str(r)[:200], flush=True)
            except Exception as e:  # noqa: BLE001
                print('retry', e, flush=True)
            time.sleep(5 * (k + 1))
        out += r['results']
        url = r.get('next')
        print(len(out), 'of', r['count'], flush=True)
    d = os.path.join(ROOT, 'raw', 'ibl')
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, 'alyx_insertions.json.gz'), 'wb') as f:
        f.write(gzip.compress(json.dumps(out).encode('utf-8')))
    rows = []
    for x in out:
        si = x.get('session_info') or {}
        j = x.get('json') or {}
        eq = j.get('extended_qc') or {}
        rows.append({'pid': x['id'], 'eid': x.get('session'), 'probe': x.get('name'), 'model': x.get('model'),
                     'subject': si.get('subject'), 'lab': si.get('lab'), 'start_time': si.get('start_time'),
                     'projects': ' '.join(si.get('projects') or []), 'qc': j.get('qc'),
                     'n_units': j.get('n_units'), 'has_picks': bool(j.get('xyz_picks')),
                     'alignment_resolved': eq.get('alignment_resolved'),
                     'alignment_count': eq.get('alignment_count'),
                     'tracing_exists': eq.get('tracing_exists')})
    pd.DataFrame(rows).to_parquet(os.path.join(d, 'alyx_insertions.parquet'), index=False)
    print('wrote', len(rows))


if __name__ == '__main__':
    main()
