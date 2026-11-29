"""The contact 43 check, inside a private copy of Jarvis on the VACC (JAPP=app3, KBAD_CONTACTS=43): read the Halo folder
again with contact 43 treated as bad (force, so every recording is read again), then extract it into the KCNT1 room as
that copy's next version. Nothing here syncs: app3 has no cloud key and is never copied back.

  KBAD_CONTACTS=43 JAPP=<app3> python c43_read_extract.py <folder id>
"""
import json
import sys
import time

import vaccpatch as V

A = V.A
fid = sys.argv[1]
c = A.app.test_client()
print("extra bad contacts:", sorted(V.EXTRA_BAD), flush=True)
r = c.post("/api/dspca/many/read", json={"folder": fid, "force": True})
out = r.get_json()
print("read start", r.status_code, json.dumps({k: v for k, v in (out or {}).items() if k != "job"})[:400], flush=True)
job = (out or {}).get("job")
t0 = time.time()
last = None
while job and job.get("state") not in ("done", "failed", "canceled", "error"):
    time.sleep(10)
    job = c.get("/api/cfc/job/" + job["id"]).get_json().get("job") or {}
    now = [(m.get("id"), m.get("status")) for m in job.get("members") or []]
    if now != last:
        print(round(time.time() - t0), now, flush=True)
        last = now
    if job.get("state") is None and all(m.get("status") in ("done", "error", "stopped") for m in job.get("members") or [{}]):
        break
print("read end", job.get("state") if job else None, flush=True)
e = c.post("/api/extraction/extract", json={"room": "dentate_spike_kcnt1", "folder": fid, "direct": True}).get_json()
print("extract", e.get("ok"), e.get("error"), {k: e.get(k) for k in ("artifact_id", "version", "n", "left")}, flush=True)
room = A._er_rooms()["dentate_spike_kcnt1"]
j = c.get("/api/extraction/%s?version=%d" % (room["id"], int(e.get("version")))).get_json()
for rr in j["payload"]["recordings"]:
    print(rr["session_label"], "bad", rr.get("bad") or (rr.get("read_bad") if "read_bad" in rr else ""), "band", rr.get("band"),
          {k: rr.get(k) for k in ("n", "read")}, flush=True)
json.dump({"version": e.get("version")}, open("c43_room.json", "w"))
