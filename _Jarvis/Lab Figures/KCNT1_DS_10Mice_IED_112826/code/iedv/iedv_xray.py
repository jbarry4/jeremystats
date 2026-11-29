"""X-ray Many's read of one folder in the KCNT1 IED-border variant, on a compute node, as k2_xray_read.py, but with force:
every recording read again (with contact 43 made again from its neighbours, KFILL43=1), so nothing from the cancelled first
reads is kept.

  JAPP=<iedv>/app KFILL43=1 python iedv_xray.py <ids.json> <halo | strict>
"""
import json
import sys
import time

import vaccpatch as V

A = V.A
fid = json.load(open(sys.argv[1]))["xm_" + sys.argv[2]]
c = A.app.test_client()
r = c.post("/api/dspca/many/read", json={"folder": fid, "force": True})
out = r.get_json()
print("start", fid, r.status_code, json.dumps({k: v for k, v in (out or {}).items() if k != "job"})[:600], flush=True)
job = (out or {}).get("job")
t0 = time.time()
last = None
while job and job.get("state") not in ("done", "failed", "canceled", "error"):
    time.sleep(10)
    job = c.get("/api/cfc/job/" + job["id"]).get_json().get("job") or {}
    now = [(m.get("id"), m.get("status"), m.get("done"), m.get("of")) for m in job.get("members") or []]
    if now != last:
        print(round(time.time() - t0), now, flush=True)
        last = now
    if job.get("state") is None and all(m.get("status") in ("done", "error", "stopped") for m in job.get("members") or [{}]):
        break
st = [m.get("status") for m in (job or {}).get("members") or []]
print("end", job.get("state") if job else None, st, flush=True)
assert st and all(s == "done" for s in st), "not every recording was read"
