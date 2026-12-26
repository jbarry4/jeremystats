"""How well do IBL's own experts agree with each other, scored exactly like Sexton?

Every IBL insertion is aligned (histology track to physiology) by two or more people in IBL's alignment GUI; the
stored (resolved) alignment gave the channel positions behind our labels. Each other alignment moves every channel
along the same traced track. Placing the stored labels at the other expert's channel positions gives "expert B's
labels"; scoring them against the stored labels with Sexton's own rule (within one contact, within 40 um) measures
how consistently humans label these probes. No model, no detector of ours.
"""
import gzip
import json
import sys

import numpy as np
import pandas as pd

RES = r'C:\Users\Z390\Desktop\jeremystats\Tool development\Sexton BroadBand\v5\results'
labels = json.load(open(RES + r'\labels_ibl_allen_vbn_allen_vc_raw_openscope_dandi_shield_001051.json'))
aligns = json.load(open(r'E:\Sexton Data\raw\ibl\alignments_v5.json'))
alyx = {r['id']: r for r in json.load(gzip.open(r'E:\Sexton Data\raw\ibl\alyx_insertions.json.gz'))}
sites = pd.read_parquet(r'\\netfiles03.uvm.edu\bigdata_jbarry\Jarvis Data (Non VACC)\Sexton Data\catalogue\sites.parquet',
                        columns=['dataset', 'insertion', 'axial_um', 'in_hpf'])
sites = sites[sites.dataset == 'ibl']
bench = json.load(open(RES + r'\pnsall_probes.json'))
meta = json.load(open(RES + r'\meta5.json'))
model = {}
for split, rows in bench.items():
    for r in rows:
        if r['source'] == 'ibl':
            model.setdefault(meta[r['key']]['unit'], {})[split] = r


def hits(pred, y, k):
    """Sexton's rule: pred[i] equals a label at i-k .. i+k (labels < 0 are not scored)."""
    n = len(y)
    ok = np.zeros(n, bool)
    for s in range(-k, k + 1):
        lo, hi = max(0, -s), min(n, n - s)
        ok[lo:hi] |= pred[lo:hi] == y[lo + s:hi + s]
    m = (y >= 0) & (pred >= 0)
    return ok[m]


out = []
for pid, lab in labels.items():
    if lab['source'] != 'ibl':
        continue
    g = sites[sites.insertion == pid]
    h = g[g.in_hpf]
    lo, hi = h.axial_um.min() - 500, h.axial_um.max() + 500
    ax = np.array(sorted(g[(g.axial_um >= lo) & (g.axial_um <= hi)].axial_um.unique(), reverse=True), float)
    y = np.array(lab['y'])
    depth = np.array(lab['depth'])
    if len(ax) != len(y) or not np.allclose(ax[0] - ax, depth):
        print('row mismatch', pid, len(ax), len(y))
        continue
    tr = aligns.get(pid) or []
    js = (tr[0].get('json') if tr else None) or {}
    stored = (alyx.get(pid, {}).get('json') or {}).get('extended_qc', {}).get('alignment_stored')
    if stored not in js or len(js) < 2:
        out.append(dict(pid=pid, n_align=len(js), stored=stored in js))
        continue
    fS, tS = np.array(js[stored][0]), np.array(js[stored][1])
    a_m = ax / 1e6
    t_S = np.interp(a_m, fS, tS)
    order = np.argsort(t_S)
    for key, v in js.items():
        if key == stored:
            continue
        fK, tK = np.array(v[0]), np.array(v[1])
        t_K = np.interp(a_m, fK, tK)
        # axial position under the stored alignment that sits where expert K put each row
        a_eq = np.interp(t_K, t_S[order], a_m[order], left=np.nan, right=np.nan) * 1e6
        idx = np.round((ax[0] - a_eq) / 20.).astype(float)
        inside = np.isfinite(idx) & (idx >= 0) & (idx < len(y))
        yk = np.full(len(y), -1)
        yk[inside] = y[idx[inside].astype(int)]
        hp = y >= 0
        shift = (t_K - t_S) * 1e6
        rec = dict(pid=pid, key=key, n_align=len(js), stored=True, is_copy=bool(fK.shape == fS.shape and np.allclose(fK, fS) and np.allclose(tK, tS)),
                   shift_med=float(np.median(np.abs(shift[hp]))), shift_max=float(np.max(np.abs(shift[hp]))),
                   w1=float(hits(yk, y, 1).mean()) if (yk >= 0).any() else np.nan,
                   w2=float(hits(yk, y, 2).mean()) if (yk >= 0).any() else np.nan,
                   cover=float(inside[hp].mean()), fold=lab['fold'])
        m = model.get(pid, {})
        rec['sexton_heldout'] = m.get('ibl', {}).get('within1')
        out.append(rec)

df = pd.DataFrame(out)
pairs = df[df.stored == True].dropna(subset=['w1']).copy(); pairs['is_copy'] = pairs['is_copy'].astype(bool)
print('IBL probes with labels:', sum(1 for v in labels.values() if v['source'] == 'ibl'))
print('probes with 2+ alignments incl. the stored one:', pairs.pid.nunique(), '; pairs:', len(pairs),
      '; identical copies:', int(pairs['is_copy'].sum()))
for name, sub in (('every pair', pairs), ('pairs that differ', pairs[~pairs['is_copy']])):
    per = sub.groupby('pid')[['w1', 'w2', 'shift_med']].mean()
    print(f"{name}: probes {len(per)}  expert-vs-expert within one contact {100*per.w1.mean():.1f}  "
          f"within 40 um {100*per.w2.mean():.1f}  median |shift| {per.shift_med.median():.0f} um")
d = pairs[~pairs['is_copy']]
print('quantiles of per-pair within1 (pairs that differ):', d.w1.quantile([.1, .25, .5, .75, .9]).round(3).to_dict())
print('quantiles of per-pair median |shift| um:', d.shift_med.quantile([.1, .25, .5, .75, .9]).round(0).to_dict())
# held-out probes: experts vs Sexton
held = pairs.dropna(subset=['sexton_heldout'])
per = held.groupby('pid').agg(w1=('w1', 'mean'), sexton=('sexton_heldout', 'first'), is_copy=('is_copy', 'all'))
print(f"held-out IBL probes with a second alignment: {len(per)}; expert-vs-expert w1 {100*per.w1.mean():.1f}; "
      f"Sexton vs stored labels {100*per.sexton.mean():.1f}")
pp = per[~per['is_copy']]
print(f"  of which a differing second alignment: {len(pp)}; expert-vs-expert w1 {100*pp.w1.mean():.1f}; "
      f"Sexton {100*pp.sexton.mean():.1f}")
df.to_json(RES + r'\ibl_experts_vs_experts.json', orient='records', indent=1)
