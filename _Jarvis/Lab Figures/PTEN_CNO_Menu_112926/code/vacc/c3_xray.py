"""PTEN CNO supplement, step 3 (VACC, private copy of Jarvis): the CNO Halo set's DS through X-ray Many and the
Extraction Room, the way PIPELINE_PTEN.md step 2 put the baseline through them.

  ./py c3_xray.py folder                 an X-ray Many folder from the CNO Halo run (ds + halo_ds, as for PTEN)
  ./py c3_xray.py read <gid> [<gid> ...] X-ray's read of those members (several jobs side by side, one per group)
  ./py c3_xray.py extract                every read extracted into the private room "dentate_spike_cno" (direct, the
                                         room's default depth band on every card: nobody has set CNO bands by hand)

Ids go to data/c3_ids.json. Nothing here syncs.
"""
import json
import os
import sys
import time

import cpatch as V

A = V.A
W = "/gpfs2/scratch/sakhava1/pten_cno"
IDS = os.path.join(W, "data", "c3_ids.json")
C2 = json.load(open(os.path.join(W, "data", "c2_ids.json")))
c = A.app.test_client()
D = json.load(open(IDS)) if os.path.exists(IDS) else {}
step = sys.argv[1]


def follow(job, t0):
    last = None
    while job and job.get("state") not in ("done", "failed", "canceled", "error"):
        time.sleep(10)
        job = c.get("/api/cfc/job/" + job["id"]).get_json().get("job") or {}
        now = [(m.get("id"), m.get("status"), m.get("step")) for m in job.get("members") or []]
        if now != last:
            print(round(time.time() - t0), now, flush=True)
            last = now
        if job.get("state") is None and all(m.get("status") in ("done", "error", "stopped")
                                            for m in job.get("members") or [{}]):
            break
    return job


if step == "folder":
    r = c.post("/api/dspca/many/folder", json={"name": "CTL & PTEN CNO Halo set (private, VACC)",
                                               "source": {"artifact_id": C2["halo"], "version": C2["halo_run_v"]}}).get_json()
    print(json.dumps({k: v for k, v in r.items() if k != "members"})[:800], flush=True)
    if not r.get("ok"):
        raise SystemExit(1)
    D["folder"] = r["id"]
    f, wf, v, mem = A._xm_folder(r["id"])
    D["members"] = {m["gid"]: {"n": m["n"], "lab": V.LAB_OF.get(m["gid"])} for m in mem}
    for m in mem:
        print(V.LAB_OF.get(m["gid"]), m["gid"], m["n"], flush=True)
    json.dump(D, open(IDS, "w"), indent=1)
elif step == "read":
    gids = sys.argv[2:]
    t0 = time.time()
    r = c.post("/api/dspca/many/read", json={"folder": D["folder"], "gids": gids}).get_json()
    print("read start", json.dumps({k: v for k, v in (r or {}).items() if k != "job"})[:600], flush=True)
    job = follow((r or {}).get("job"), t0)
    print("read end", (job or {}).get("state"), json.dumps((job or {}).get("result"))[:2000], flush=True)
elif step == "extract":
    e = c.post("/api/extraction/extract", json={"room": V.ROOM, "folder": D["folder"], "direct": True}).get_json()
    print("extract", e.get("ok"), e.get("error"), {k: e.get(k) for k in ("artifact_id", "version", "n", "left")}, flush=True)
    if not e.get("ok"):
        raise SystemExit(1)
    room = A._er_rooms()[V.ROOM]
    D["room"] = room["id"]
    D["room_v"] = int(e.get("version"))
    j = c.get("/api/extraction/%s?version=%d" % (room["id"], D["room_v"])).get_json()
    for rr in j["payload"]["recordings"]:
        print(V.LAB_OF.get(rr["gid"]), rr["session_label"], "band", rr.get("band"), {k: rr.get(k) for k in ("n", "read")},
              flush=True)
    json.dump(D, open(IDS, "w"), indent=1)
print("C3 %s DONE" % step)
