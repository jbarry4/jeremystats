"""Four borders, step 1 (2026-11-29): an X-ray Many folder of EVERY event of the 10-mouse pool, all four labels of the 11-28 run's
Halo workflow (DS, P-spike, Twilight Zone, outside: nothing removed), so every event is read, extracted and measured once with
contacts 42 and 43 made again. Which border then calls an event what is decided later, on the measured events.

  JAPP=<b4>/app KFILL43=1 python b4_folder.py <ids.json>
"""
import json
import sys

import vaccpatch as V
from backend import xraymany as XM

A = V.A
c = A.app.test_client()
IDS = sys.argv[1]
D = json.load(open(IDS))
LABELS = ["ds", "pspike", "twilight", "outside"]
src = {"artifact_id": D["halo"], "version": D["halo_run_v"]}
run = A._wf_run_of(src)
mem = XM.members_of(src["artifact_id"], src["version"], run, LABELS)
tot = sum(m["n"] for m in mem)
print("the run's events in all four labels:", [(m.get("session_label"), m["n"]) for m in mem], "total", tot, flush=True)
assert tot == 4708, tot
r = c.post("/api/dspca/many/folder", json={"name": "KCNT1 10 mice, every event (four IED borders, 2026-11-29)", "source": src,
                                            "labels": LABELS}).get_json()
print(json.dumps({k: v for k, v in r.items() if k != "carried"})[:600], flush=True)
fid = r.get("id")
assert r.get("ok") and fid, r
D["xm_all"] = fid
D["variant"] = "Four IED borders: every event read with contacts 42 and 43 made again; no IED removed from the pool"
json.dump(D, open(IDS, "w"), indent=1)
print("FOLDER DONE", fid, flush=True)
