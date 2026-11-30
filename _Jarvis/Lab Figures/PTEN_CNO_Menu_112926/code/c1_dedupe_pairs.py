"""PTEN CNO supplement, step 1a: the duplicate-stamp runs in each CNO Lock set (the PTEN rule of 2026-11-19: Spike
neighbors under 10 ms apart are one event), and the Root Canal read each set was read into (made 2026-11-05 or earlier
on the lab PC, on the VACC shelf). Read only: writes dedupe_pairs.json beside this file for c1_dedupe_sinks.py (VACC).
"""
import glob
import json
import os
import sys

import numpy as np

APP = r"c:\Users\info\Desktop\JeremyStats\_Jarvis\app"
sys.path.insert(0, APP)
from backend import shards  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
LOGS = os.path.join(APP, "GUI_logs")
GAP = 0.010
CM = json.load(open(os.path.join(HERE, "cmice.json")))["mice"]
book = shards.Book(os.path.join(LOGS, "event_bank"), {"events": shards.LWW, "added": shards.FIRST, "history": shards.BYID,
                                                       "versions": shards.BYID}, None)
bank = {r["id"]: r for r in book.all()}
# the newest Root Canal read of each entry
reads = {}
for f in glob.glob(os.path.join(LOGS, "rootcanal", "results", "*.json")):
    d = json.load(open(f, encoding="utf-8"))
    if d.get("kind") != "read":
        continue
    at = (d.get("created") or {}).get("at") or ""
    k = d.get("entry_id")
    if k and (k not in reads or at > reads[k]["at"]):
        reads[k] = {"at": at, "gid": d.get("gid"), "rh": d.get("params_hash"), "n": d.get("n_events"),
                    "from_version": d.get("from_version"), "stamps_hash": (d.get("params") or {}).get("stamps_hash")}
out = []
for m in CM:
    e = bank[m["entry"]]
    ev = e["events"]
    sp = sorted([i for i, x in enumerate(ev) if x.get("label_id") == "spike"], key=lambda i: float(ev[i]["start"]))
    t = np.array([float(ev[i]["start"]) for i in sp])
    runs, cur = [], [0]
    for k in range(1, len(sp)):
        if t[k] - t[k - 1] < GAP:
            cur.append(k)
        else:
            if len(cur) > 1:
                runs.append(cur)
            cur = [k]
    if len(cur) > 1:
        runs.append(cur)
    labels = {}
    for x in ev:
        labels[x.get("label_id")] = labels.get(x.get("label_id"), 0) + 1
    r = reads.get(m["entry"])
    out.append({"lab": m["lab"], "entry": m["entry"], "gid": e["gid"], "n_events": len(ev), "labels": labels,
                "n_spike": len(sp), "read": r, "spike_times": t.tolist(),
                "runs": [[int(sp[k]) for k in rr] for rr in runs], "run_times": [[float(t[k]) for k in rr] for rr in runs]})
    print("%-7s %s spikes %4d  runs %3d (stamps in runs %3d)  read %s n=%s at %s" % (
        m["lab"], m["entry"], len(sp), len(runs), sum(len(rr) for rr in runs), r and r["rh"], r and r["n"], r and r["at"][:16]))
json.dump(out, open(os.path.join(HERE, "dedupe_pairs.json"), "w"))
print("saved")
