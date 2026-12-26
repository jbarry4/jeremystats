import json, os, glob
import numpy as np
S = os.path.dirname(os.path.abspath(__file__))
V = json.load(open(os.path.join(S, "vers.json")))
inc = {x.get("key"): x for x in V["852640a8846a"]["versions"]}
j = json.load(open(r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\app\GUI_logs\event_bank\pten_m1_s2_bfa98498290b@barrylab-d8e8.json", encoding="utf-8"))
ev = j["events"]
ds = np.array(sorted(e.get("stamp", e["start"]) if e.get("origin") == "incisor" else e.get("pair_t") or e["start"] for e in ev if e.get("origin") in ("incisor", "both")))
ds2 = np.array(sorted(e["start"] for e in ev if e.get("origin") in ("incisor", "both")))
print("junction DS-side stamps", ds.size, "both pair_t sample", [ (e.get('start'), e.get('stamp'), e.get('pair_t')) for e in ev if e.get('origin')=='both'][:3])
def near(a, b):
    b = np.sort(b); j = np.clip(np.searchsorted(b, a), 1, b.size - 1)
    return np.minimum(np.abs(b[j - 1] - a), np.abs(b[j] - a))
for k, x in inc.items():
    if k is None: continue
    st = np.array(sorted(t for t, l in x["events"] if l and l.startswith("Dentate")))
    if st.size == 0: continue
    for nm, arr in (("start", ds2),):
        d = near(arr, st) * 1000
        print("v%-3s %-18s DS=%3d  junction-DS matched <1ms: %d/%d" % (x["v"], k, st.size, (d < 1).sum(), arr.size))
