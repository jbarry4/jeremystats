"""Detector of origin (Incisor / Doppler / both) for every mouse's DS2s in the final report, and how each
origin's DS2s sit against the control pattern."""
import json, os, glob
import numpy as np, pandas as pd
D = r"C:\Users\Z390\Desktop\jeremystats\Tool development\ICA\DS Signatures\data"
G = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\app\GUI_logs"
E = pd.read_pickle(os.path.join(D, "fu_compass.pkl"))
CTL = ["m26", "m61", "m60", "m59", "m22", "m21", "m2"]
PTEN = ["m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]
pool = None
for f in glob.glob(os.path.join(G, "artifacts", "rootcanal_pool", "3561fc988afd@*.json")):
    j = json.load(open(f, encoding="utf-8"))
    if pool is None or len(j["versions"]) > len(pool["versions"]): pool = j
ent = {}
for i in pool["versions"][-1]["inputs"]:
    fs = glob.glob(os.path.join(G, "event_bank", "*_%s@*.json" % i["entry_id"]))
    lab = os.path.basename(fs[0]).split("_")[1]
    ent[lab] = fs
def nearest(ts, q):
    k = np.clip(np.searchsorted(ts, q), 1, ts.size - 1)
    k = np.where(np.abs(ts[k - 1] - q) <= np.abs(ts[k] - q), k - 1, k)
    return k, np.abs(ts[k] - q)
rows = []
for lab in CTL + PTEN:
    shards = [json.load(open(f, encoding="utf-8"))["events"] for f in ent[lab]]
    orig = [s for s in shards if any("origin" in e for e in s)]
    if not orig:
        print(lab, "no shard keeps the origin"); continue
    # pre-Lock time -> origin, from any shard that keeps it
    pre = {}
    for s in orig:
        for e in s:
            if e.get("origin"):
                pre[round(e.get("from_t") or e["start"], 4)] = e["origin"]
                pre[round(e["start"], 4)] = e["origin"]
    pt = np.array(sorted(pre)); po = [pre[t] for t in pt]
    # final stamp -> pre-Lock time, from any shard that keeps from_t
    back = {}
    for s in shards:
        for e in s:
            if e.get("from_t") is not None:
                back[round(e["start"], 4)] = e["from_t"]
    sub = E[E.lab == lab]
    got = []
    for t in sub.t.values:
        t0 = back.get(round(t, 4))
        if t0 is None:
            bt = np.array(sorted(back)) if back else np.array([])
            if bt.size:
                k, d = nearest(bt, np.array([t]))
                if d[0] < 0.001: t0 = back[bt[k[0]]]
        q = t0 if t0 is not None else t
        k, d = nearest(pt, np.array([q]))
        got.append(po[k[0]] if d[0] < 0.002 else None)
    sub = sub.assign(origin=got)
    for _, r in sub.iterrows():
        rows.append(dict(lab=lab, origin=r.origin, a=r.a, b=r.b, h=r.h, x=r.x, y=r.y))
    vc = sub.origin.value_counts(dropna=False).to_dict()
    print("%-4s DS2 %3d  %s" % (lab, len(sub), vc))
df = pd.DataFrame(rows)
df.to_pickle(os.path.join(os.path.dirname(os.path.abspath(__file__)), "origin_all.pkl"))
print()
print(df.groupby(["lab", "origin"])[["a", "b", "h"]].median().round(2).to_string())
