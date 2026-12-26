"""Count hippocampal probes (CCF labels) per Allen OpenScope dandiset, reading only electrodes tables.

For sets with per-probe files (probe-N_ecephys.nwb) the session file (no 'probe-') holds the electrodes
of all probes; for one-file-per-session sets that file is used. A probe counts as hippocampal when
>= 10 of its channels carry CA1/CA2/CA3/DG labels.
"""
import sys, json
import requests

sys.path.insert(0, r'c:\Users\Z390\Desktop\jeremystats\Tool development\Sexton BroadBand\code')
from nwb_electrodes import electrodes, open_remote  # noqa: E402

API = 'https://api.dandiarchive.org/api'
S = requests.Session()
S.headers['User-Agent'] = 'dandi-scan/0.1'
HPC = ('CA1', 'CA2', 'CA3', 'DG')

out = {}
for did in sys.argv[1:]:
    ds = S.get(f'{API}/dandisets/{did}/', timeout=60).json()
    ver = (ds.get('most_recent_published_version') or ds.get('draft_version'))['version']
    url = f'{API}/dandisets/{did}/versions/{ver}/assets/?page_size=1000'
    al = []
    while url:
        r = S.get(url, timeout=60).json()
        al += r['results']
        url = r.get('next')
    al = [a for a in al if a['path'].endswith('.nwb') and 'probe-' not in a['path']]
    n_sess = n_hpc = n_probes = 0
    mice = set()
    for a in al:
        try:
            h, f = open_remote(f'{API}/assets/{a["asset_id"]}/download/')
            e = electrodes(h)
        except Exception as ex:  # noqa: BLE001
            print(did, a['path'], 'ERR', ex, flush=True)
            continue
        n_sess += 1
        g = e.groupby('group_name')['location'].apply(lambda s: int(sum(str(x).startswith(HPC) for x in s)))
        n_probes += len(g)
        k = int((g >= 10).sum())
        n_hpc += k
        if k:
            mice.add(a['path'].split('/')[0])
        print(did, a['path'].split('/')[-1], 'probes', len(g), 'hpc', k, 'MB', round(f.n_bytes / 1e6, 1), flush=True)
        h.close()
    out[did] = dict(sessions=n_sess, probes=n_probes, hpc_probes=n_hpc, hpc_mice=len(mice))
    print('TOTAL', did, out[did], flush=True)
print(json.dumps(out, indent=1))
