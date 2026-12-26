"""For each dandiset: description words about histology/atlas, and one NWB's electrodes table + LFP shapes."""
import json, re, sys
import requests

sys.path.insert(0, r'c:\Users\Z390\Desktop\jeremystats\Tool development\Sexton BroadBand\code')
from nwb_electrodes import electrodes, lfp_series, open_remote  # noqa: E402

API = 'https://api.dandiarchive.org/api'
S = requests.Session()
S.headers['User-Agent'] = 'dandi-scan/0.1'
WORDS = re.compile(r'[^.]*\b(histolog\w*|CCF|atlas|track|DiI|reconstruct\w*|coordinates?|SHARP|HERBS|brainreg|lamina\w*|layer)\b[^.]*\.', re.I)


def assets(did, ver):
    url = f'{API}/dandisets/{did}/versions/{ver}/assets/?page_size=1000'
    out = []
    while url:
        r = S.get(url, timeout=60).json()
        out += r['results']
        url = r.get('next')
    return out


def text_of(h, path):
    try:
        v = h[path][()]
        return v.decode() if isinstance(v, bytes) else str(v)
    except Exception:  # noqa: BLE001
        return ''


for did in sys.argv[1:]:
    print('=' * 100)
    ds = S.get(f'{API}/dandisets/{did}/', timeout=60).json()
    v = (ds.get('most_recent_published_version') or ds.get('draft_version'))['version']
    meta = S.get(f'{API}/dandisets/{did}/versions/{v}/', timeout=60).json()
    print(did, v, meta.get('name'))
    for rel in meta.get('relatedResource', []) or []:
        print('  related:', rel.get('relation'), rel.get('url') or rel.get('identifier'))
    desc = meta.get('description') or ''
    hits = [m.group(0).strip() for m in WORDS.finditer(desc)]
    print('  desc mentions:', hits[:6] if hits else 'none')
    al = [a for a in assets(did, v) if a['path'].endswith('.nwb')]
    print('  nwb files:', len(al), 'total GB', round(sum(a['size'] for a in al) / 1e9, 1))
    # prefer an ecephys file of modest size
    al.sort(key=lambda a: (('ecephys' not in a['path']), a['size']))
    pick = [a for a in al if a['size'] > 5e6] or al
    if not pick:
        continue
    a = pick[0]
    try:
        h, f = open_remote(f'{API}/assets/{a["asset_id"]}/download/')
        e = electrodes(h)
        print('  file:', a['path'], round(a['size'] / 1e9, 2), 'GB; electrodes', e.shape, e.columns.tolist())
        for c in ('location', 'brain_area', 'region', 'brain_region', 'acronym', 'structure'):
            if c in e:
                print('  ', c, e[c].value_counts().head(15).to_dict())
        for c in ('x', 'y', 'z', 'rel_x', 'rel_y', 'rel_z', 'ccf_x', 'ccf_y', 'ccf_z', 'AP', 'ML', 'DV'):
            if c in e:
                col = e[c]
                try:
                    print('   %s: %s..%s (nan %d)' % (c, col.min(), col.max(), int(col.isna().sum())))
                except Exception:  # noqa: BLE001
                    print('   %s: %s' % (c, col.iloc[:3].tolist()))
        for s in lfp_series(h)[:6]:
            print('   series', s)
        for p in ('general/surgery', 'general/notes', 'general/experiment_description', 'general/protocol'):
            t = text_of(h, p)
            if t:
                hs = [m.group(0).strip() for m in WORDS.finditer(t)]
                print('  ', p, ':', (hs[:4] if hs else t[:300]))
        print('   http MB', round(f.n_bytes / 1e6, 1))
    except Exception as ex:  # noqa: BLE001
        print('  ERR', a['path'], ex)
    sys.stdout.flush()
