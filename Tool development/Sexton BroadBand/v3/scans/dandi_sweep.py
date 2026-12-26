"""Sweep every DANDI dandiset with mouse + electrophysiology for hippocampal probe data.

For each dandiset (minus the ones already examined by hand): metadata (name, subjects, size, related
papers), then up to two NWB files: electrode-group locations (cheap attributes), the electrodes table's
location / coordinate columns (first 4,000 rows, skipped for files over 60 GB where strings are costly),
and the voltage arrays it holds (shape, rate) found among acquisition / processing/ecephys entries.
Appends one JSON line per dandiset to dandi_sweep.jsonl (resumable).
"""
import json, os, re, sys, time
import numpy as np
import requests
import h5py

sys.path.insert(0, r'c:\Users\Z390\Desktop\jeremystats\Tool development\Sexton BroadBand\code')
from httpfile import HttpFile  # noqa: E402

API = 'https://api.dandiarchive.org/api'
S = requests.Session()
S.headers['User-Agent'] = 'dandi-scan/0.1'
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'dandi_sweep.jsonl')
DONE_BY_HAND = set('000003 000552 000568 000690 000021 000022 000713 000409 001701 001695 001051 000638 001880 '
                   '001775 000165 002096 000253 000248 000563 001191 001417 001637 001568 000363 001260 001326'.split())
HPC = re.compile(r'(?i)(\bCA[123]\b|\bCA[123][a-z]|\bDG|dentate|hippoc|\bHPC\b|\bHPF\b|\bHIP\b|subicul|\bSUB\b|ProS|'
                 r'\bhil|stratum|\bpyr|\brad\b|\bSLM\b|\bLM\b|\bGC\b|granul|\bdCA1|vCA1)')


def get(url, **kw):
    for i in range(5):
        try:
            r = S.get(url, timeout=60, **kw)
            if r.status_code == 200:
                return r.json()
        except requests.RequestException:
            pass
        time.sleep(2 * (i + 1))
    return None


def s(v):
    return v.decode('utf-8', 'replace') if isinstance(v, bytes) else str(v)


def list_sets():
    url = f'{API}/dandisets/?page_size=200&draft=true&empty=false&embargoed=false'
    out = []
    while url:
        d = get(url)
        if not d:
            break
        out += d['results']
        url = d.get('next')
    return out


def scan_file(a):
    res = {'path': a['path'], 'gb': round(a['size'] / 1e9, 2)}
    f = HttpFile(f'{API}/assets/{a["asset_id"]}/download/')
    h = h5py.File(f, 'r')
    try:
        ee = h.get('general/extracellular_ephys')
        if ee is None:
            res['note'] = 'no extracellular_ephys'
            return res
        groups = {}
        for k in ee.keys():
            if k == 'electrodes':
                continue
            o = ee[k]
            groups[k] = s(o.attrs.get('location', ''))[:80] + ' | ' + s(o.attrs.get('description', ''))[:60]
        res['groups'] = groups
        devs = {}
        if 'general/devices' in h:
            for k, o in h['general/devices'].items():
                devs[k] = s(o.attrs.get('description', ''))[:100]
        res['devices'] = devs
        el = ee.get('electrodes')
        if el is not None:
            cols = [k for k in el.keys() if not k.endswith('_index')]
            res['el_cols'] = cols
            n = el['id'].shape[0] if 'id' in el else None
            res['n_el'] = n
            if a['size'] < 60e9:
                for c in ('location', 'brain_region', 'brain_area', 'region'):
                    if c in el and el[c].ndim == 1:
                        v = el[c][:4000]
                        vals, cnt = np.unique(np.array([s(x) for x in v]), return_counts=True)
                        order = np.argsort(-cnt)
                        res['loc_' + c] = {str(vals[i])[:60]: int(cnt[i]) for i in order[:25]}
            for c in ('x', 'y', 'z', 'rel_x', 'rel_y', 'rel_z', 'AP', 'ML', 'DV', 'ccf_x', 'ccf_y', 'ccf_z'):
                if c in el and el[c].ndim == 1 and el[c].dtype.kind in 'fiu':
                    v = el[c][:4000].astype(float)
                    res['coord_' + c] = [float(np.nanmin(v)) if np.isfinite(v).any() else None,
                                         float(np.nanmax(v)) if np.isfinite(v).any() else None,
                                         int(np.isnan(v).sum())]
        series = []
        for top in ('acquisition', 'processing/ecephys', 'processing/ecephys/LFP', 'processing/ecephys/lfp'):
            if top not in h:
                continue
            keys = list(h[top].keys())
            if len(keys) > 60:
                keys = [k for k in keys if re.search(r'(?i)lfp|electrical|ecephys|raw|probe|ephys|wide|broad', k)]
            for k in keys[:60]:
                o = h[top][k]
                if not isinstance(o, h5py.Group):
                    continue
                if 'data' in o and isinstance(o['data'], h5py.Dataset) and o['data'].ndim == 2:
                    rate = o['starting_time'].attrs.get('rate') if 'starting_time' in o else None
                    series.append([f'{top}/{k}', list(o['data'].shape), None if rate is None else float(rate),
                                   s(o.attrs.get('filtering', ''))[:60]])
                else:
                    for k2 in list(o.keys())[:20]:
                        o2 = o[k2]
                        if isinstance(o2, h5py.Group) and 'data' in o2 and isinstance(o2['data'], h5py.Dataset) \
                                and o2['data'].ndim == 2:
                            rate = o2['starting_time'].attrs.get('rate') if 'starting_time' in o2 else None
                            series.append([f'{top}/{k}/{k2}', list(o2['data'].shape),
                                           None if rate is None else float(rate),
                                           s(o2.attrs.get('filtering', ''))[:60]])
        res['series'] = series[:12]
    finally:
        res['http_mb'] = round(f.n_bytes / 1e6, 1)
        try:
            h.close()
        except Exception:  # noqa: BLE001
            pass
    return res


def main():
    done = set()
    if os.path.exists(OUT):
        for line in open(OUT, encoding='utf-8'):
            try:
                done.add(json.loads(line)['id'])
            except Exception:  # noqa: BLE001
                pass
    sets = list_sets()
    print('dandisets listed', len(sets), flush=True)
    n = 0
    for ds in sets:
        ident = ds['identifier']
        if ident in done or ident in DONE_BY_HAND:
            continue
        v = ds.get('most_recent_published_version') or ds.get('draft_version')
        if not v:
            continue
        meta = get(f'{API}/dandisets/{ident}/versions/{v["version"]}/')
        if not meta:
            continue
        summ = meta.get('assetsSummary', {}) or {}
        species = ' '.join(x.get('name', '') for x in summ.get('species', []) or [])
        approach = ' '.join(x.get('name', '') for x in summ.get('approach', []) or [])
        if 'Mus' not in species and 'mouse' not in species.lower():
            continue
        if 'electro' not in approach.lower():
            continue
        rec = {'id': ident, 'ver': v['version'], 'name': meta.get('name'), 'subjects': summ.get('numberOfSubjects'),
               'files': summ.get('numberOfFiles'), 'gb': round((summ.get('numberOfBytes') or 0) / 1e9, 1),
               'species': species, 'approach': approach,
               'related': [r.get('url') or r.get('identifier') for r in (meta.get('relatedResource') or [])][:4],
               'desc': (meta.get('description') or '')[:600]}
        url = f'{API}/dandisets/{ident}/versions/{v["version"]}/assets/?page_size=200'
        d = get(url)
        al = [x for x in (d or {}).get('results', []) if x['path'].endswith('.nwb')]
        al.sort(key=lambda x: (('ecephys' not in x['path']), x['size']))
        pick = [x for x in al if x['size'] > 2e6][:2] or al[:1]
        rec['scans'] = []
        for a in pick:
            try:
                rec['scans'].append(scan_file(a))
            except Exception as ex:  # noqa: BLE001
                rec['scans'].append({'path': a['path'], 'err': str(ex)[:200]})
        text = json.dumps(rec['scans']) + ' ' + rec['name'] + ' ' + rec['desc']
        rec['hpc_hits'] = sorted(set(m.group(0) for m in HPC.finditer(text)))[:20]
        with open(OUT, 'a', encoding='utf-8') as fh:
            fh.write(json.dumps(rec) + '\n')
        n += 1
        print(n, ident, rec['subjects'], rec['gb'], 'GB', 'hits', rec['hpc_hits'][:8], '|', (rec['name'] or '')[:70], flush=True)
    print('DONE', n, flush=True)


if __name__ == '__main__':
    main()
