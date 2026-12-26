import json, os, sys, pickle
import numpy as np
S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, r"C:\Users\Z390\Desktop\DS_PTEN_figures_2026-11-16\battery")
import dsdata
V = json.load(open(os.path.join(S, "vers.json")))
pe = V["bfa98498290b"]["versions"]
def spikes(key):
    for x in pe:
        if x.get("key") == key:
            return np.array(sorted(t for t, l in x["events"] if l == "Spike"))
pan = spikes("vk-e01ad7bd7ba0"); lock = spikes("br-c14cd1ea1c"); fix = spikes("br-a0701425f4"); undo = spikes("025ae64e3ca0")
print("pan", pan.size, "lock", lock.size, "fix", fix.size, "undo", undo.size, "fix==lock", np.allclose(fix, lock), "undo==pan", np.allclose(undo, pan))
def near(a, b):
    j = np.clip(np.searchsorted(b, a), 1, b.size - 1)
    return np.minimum(np.abs(b[j - 1] - a), np.abs(b[j] - a))
for setname in ("v6", "v8"):
    R = dsdata.by_lab(dsdata.load(setname))
    r = R["m1"]
    t = np.sort(np.asarray(r.times_s, float))
    print(setname, "m1 events", t.size, "gid", r.gid)
    for nm, ref in (("Panning (Lock undone)", pan), ("Lock", lock)):
        d = near(t, ref) * 1000
        print("   vs %-22s exact(<1ms) %d  >1ms %d  >20ms %d  median %.2f ms" % (nm, (d < 1).sum(), (d >= 1).sum(), (d > 20).sum(), np.median(d)))
