# -*- coding: utf-8 -*-
"""Build queue_buzsaki.json: whole NWB files from the Buzsaki Lab DANDI sets.

    python -I queue_buzsaki.py [--budget-gb 170]

Uses buzsaki.py's survey (raw/buzsaki/plan.parquet). Order: every mouse's
first session across 000003 (Senzai, DG), 000552 (Huszar, CA1) and 000568
(Valero), then every mouse's second session, and so on, until the budget.
Files whose bytes are mostly the 20 kHz raw signal (LFP-and-metadata share
under 80%) are skipped; for the rest, a plain download is faster than
copying the HDF5 groups out over range requests and costs only a few percent
more disk (measured 2026-12-11: 8 MB/s per copy vs 20-50 MB/s per stream).
"""
import argparse
import json
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data'
ORDER = ['000003', '000552', '000568']


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--budget-gb', type=float, default=170.0)
    a = ap.parse_args()
    pl = pd.read_parquet(os.path.join(ROOT, 'raw', 'buzsaki', 'plan.parquet'))
    pl = pl[pl['lfp_path'].notna() & (pl['extract_bytes'] >= 0.8 * pl['size'])].copy()
    pl['set_rank'] = pl['dandiset'].map({k: i for i, k in enumerate(ORDER)})
    pl = pl.sort_values(['dandiset', 'subject_id', 'path'])
    pl['round'] = pl.groupby(['dandiset', 'subject_id']).cumcount()
    pl = pl.sort_values(['round', 'set_rank', 'subject_id'])
    q, tot = [], 0
    for _, r in pl.iterrows():
        if tot + r['size'] > a.budget_gb * 1e9:
            continue
        tot += r['size']
        q.append({'url': 'https://api.dandiarchive.org/api/assets/%s/download/' % r['asset_id'],
                  'dest': 'raw/buzsaki/dandi_%s/%s' % (r['dandiset'], r['path']), 'size': int(r['size']),
                  'group': 'buzsaki_' + r['dandiset'], 'dataset': 'buzsaki_' + r['dandiset'],
                  'why': 'Buzsaki Lab mouse hippocampus, round %d, %s, %d ch LFP' % (
                      r['round'] + 1, r['subject_id'], r['lfp_channels'])})
    json.dump(q, open(os.path.join(HERE, 'queue_buzsaki.json'), 'w'), indent=1)
    df = pd.DataFrame(q)
    print(df.groupby('group')['size'].agg(['count', 'sum']).assign(GB=lambda t: (t['sum'] / 1e9).round(1)))
    print('total %.1f GB, %d files' % (tot / 1e9, len(q)))


if __name__ == '__main__':
    main()
