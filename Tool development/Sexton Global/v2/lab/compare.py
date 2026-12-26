# -*- coding: utf-8 -*-
"""Sexton Global v2 (L3) beside Sexton v5 (pspl) on the 77 lab recordings of the v5 lab check (2026-12-25).

The user, 2026-12-25: "can you run our KCNT1 and PTEN mice on the most recent Global and the most recent HIP
focused one? And let me know what the results say?" Reading only; nothing trains on these recordings.

    python compare.py [<global readings folder>] [<v5 lab check folder>]

Inputs: Global readings from sg.labread (one json per recording), the v5 lab check's summary_v3.json (pspl, the
latest v5 reading; DS verdicts and sink rows from the Miss check) and the pspl readings per contact.

Rules, written before the Global readings were looked at:
  * Global cannot tell the two dentate blades apart (its finest level is Allen's Beryl, which has one DG). Its
    check is "dentate at both DS sinks": a bin called DG by the network within 40 um (2 contacts) of each sink.
    v5's check is stricter: the matching blade at each sink ("both blades").
  * "CA1 above": a bin called CA1 above the upper sink.
  * Contact agreement with v5, on four groups: CA1 (ca1so/sp/sr/slm), dentate (ml_up, gcl, hil, ml_lo), CA3/CA2,
    and not hippocampus (ctx, wm, alv, th). Contacts v5 calls 'other' or 'sub' are left out.
  * The planned track (the lab's craniotomy note) is reported beside the network calls: the atlas along the best
    line has DG within 40 um of both sinks.
"""
import json
import os
import sys
from collections import Counter, defaultdict

GLOBAL = sys.argv[1] if len(sys.argv) > 1 else r'E:\Sexton Data\Global\labread\L3'
V5 = sys.argv[2] if len(sys.argv) > 2 else r'E:\Sexton Data\v5\lab_check'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'results')
OUTNAME = sys.argv[3] if len(sys.argv) > 3 else 'lab_compare_L3_pspl.json'

V5_GROUP = {'ca1so': 'CA1', 'ca1sp': 'CA1', 'ca1sr': 'CA1', 'ca1slm': 'CA1', 'ml_up': 'DG', 'gcl': 'DG', 'hil': 'DG',
            'ml_lo': 'DG', 'ca3': 'CA3', 'ca2': 'CA3', 'ctx': 'out', 'wm': 'out', 'alv': 'out', 'th': 'out'}


def g_group(b):
    if b['division'] != 'HPF':
        return 'out'
    return {'CA1': 'CA1', 'DG': 'DG', 'CA3': 'CA3', 'CA2': 'CA3'}.get(b['beryl'], 'HPF other')


def per_contact(bins, key):
    """Global's call per contact (0 = CSC1, top); None where the contact's bin is missing."""
    out = [None] * 64
    for b in bins:
        for c in b['contacts']:
            out[c] = b[key] if not callable(key) else key(b)
    return out


def near(calls, r, want):
    r = int(round(r))
    return any(calls[j] == want for j in range(max(0, r - 2), min(64, r + 3)))


def era(date):
    return '2026' if str(date).startswith('2026') else '2023-25'


def main():
    S = json.load(open(os.path.join(V5, 'summary_v3.json'), encoding='utf-8'))
    rows = []
    for key, it in S.items():
        p = os.path.join(GLOBAL, key + '.json')
        if not os.path.exists(p):
            print('no Global reading', key)
            continue
        G = json.load(open(p))
        bins = G['bins_top_down']
        grp = per_contact(bins, g_group)
        ber = per_contact(bins, lambda b: b['beryl'] if b['division'] == 'HPF' else b['division'])
        v5 = json.load(open(os.path.join(V5, 'v5pspl', key + '.json')))['layers']
        ds = it['ds']
        sk = ds.get('rows') or {}
        r = dict(key=key, title=it['title'], project=it['deck'], genotype=it['genotype'], era=era(it['date']),
                 verdict=ds['verdict'], v5=(it.get('v5') or {}).get('placement'),
                 v3=(it.get('v3') or {}).get('placement'),
                 hpf_share=sum(b['division'] == 'HPF' for b in bins) / len(bins),
                 has_dg=any(g == 'DG' for g in grp), has_ca1=any(g == 'CA1' for g in grp),
                 global_top_down=[g for g in grp])
        if sk.get('up') is not None:
            r['dg_up'] = near(grp, sk['up'], 'DG')
            r['ca1_above'] = any(grp[j] == 'CA1' for j in range(0, max(0, int(round(sk['up'])) - 2)))
        if sk.get('lo') is not None:
            r['dg_lo'] = near(grp, sk['lo'], 'DG')
        if 'dg_up' in r and 'dg_lo' in r:
            r['dg_both'] = r['dg_up'] and r['dg_lo']
        pairs = [(V5_GROUP[a], b) for a, b in zip(v5, grp) if a in V5_GROUP and b is not None]
        r['agree_v5'] = sum(a == b for a, b in pairs) / len(pairs) if pairs else None
        r['agree_n'] = len(pairs)
        r['confusion'] = Counter('%s>%s' % (a, b) for a, b in pairs if a != b).most_common(4)
        tr = (G.get('tracks_planned') or [None])[0]
        if tr:
            path = [b if d == 'HPF' else d for b, d in zip(tr['path_beryl_top_down'], tr['path_division_top_down'])]
            tcalls = [None] * 64
            for b, pb in zip(bins, path):
                for c in b['contacts']:
                    tcalls[c] = pb
            if sk.get('up') is not None and sk.get('lo') is not None:
                r['track_dg_both'] = near(tcalls, sk['up'], 'DG') and near(tcalls, sk['lo'], 'DG')
            r['track_tip'] = tr['tip_bregma_mm']
            r['track_theta'] = round(tr['theta_deg'], 1)
        tb = (G.get('tracks_blind') or [None])[0]
        if tb:
            r['blind_tip'] = tb['tip_bregma_mm']
            r['blind_hpf'] = sum(d == 'HPF' for d in tb['path_division_top_down']) / len(tb['path_division_top_down'])
        r['p_hpf_median'] = sorted(b['p_hpf'] for b in bins)[len(bins) // 2]
        r['global_beryl'] = Counter(b for b in ber if b).most_common(6)
        rows.append(r)

    def tally(sel):
        hits = [r for r in sel if r['verdict'] == 'Hit']
        misses = [r for r in sel if r['verdict'] == 'Miss']
        both = [r for r in hits if 'dg_both' in r]
        ag = [r['agree_v5'] for r in sel if r['agree_v5'] is not None]
        return dict(n=len(sel), hits=len(hits), misses=len(misses),
                    global_dg_both=sum(r['dg_both'] for r in both), measurable=len(both),
                    global_dg_up=sum(r.get('dg_up', False) for r in hits),
                    global_ca1_above=sum(r.get('ca1_above', False) for r in hits),
                    track_dg_both=sum(r.get('track_dg_both', False) for r in both),
                    v5_both_blades=sum(r['v5'] == 'both blades' for r in hits),
                    v5_any_dentate_both=None,
                    v3_both_blades=sum(r['v3'] == 'both blades' for r in hits),
                    miss_global_dg=sum(r['has_dg'] for r in misses),
                    miss_v5_both=sum(r['v5'] == 'both blades' for r in misses),
                    agree_v5_median=sorted(ag)[len(ag) // 2] if ag else None,
                    agree_v5_mean=sum(ag) / len(ag) if ag else None,
                    hpf_share_mean=sum(r['hpf_share'] for r in sel) / len(sel))

    groups = defaultdict(list)
    for r in rows:
        groups['all'].append(r)
        groups['%s %s' % (r['project'], r['era'])].append(r)
    table = {k: tally(v) for k, v in sorted(groups.items())}
    # v5's looser reading: a dentate class (either blade or hilus) at both sinks, to compare like with like
    for k, v in groups.items():
        n = 0
        for r in v:
            it = S[r['key']]
            sk = it['ds'].get('rows') or {}
            if r['verdict'] != 'Hit' or sk.get('up') is None or sk.get('lo') is None:
                continue
            v5 = json.load(open(os.path.join(V5, 'v5pspl', r['key'] + '.json')))['layers']
            g = [V5_GROUP.get(x) for x in v5]
            r['v5_dg_both'] = near(g, sk['up'], 'DG') and near(g, sk['lo'], 'DG')
            n += r['v5_dg_both']
        table[k]['v5_any_dentate_both'] = n
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, OUTNAME), 'w') as f:
        json.dump({'table': table, 'recordings': rows}, f, indent=1)
    for k, t in table.items():
        print(k, json.dumps(t))


if __name__ == '__main__':
    main()
