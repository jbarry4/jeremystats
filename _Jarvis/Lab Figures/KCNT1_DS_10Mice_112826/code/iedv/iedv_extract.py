"""The KCNT1 IED-border variant: extract the Halo and Strict X-ray folders (read by k2_xray_read.py) into the private copy's
KCNT1 room, as k1_rootcanal.py extract did; the room versions go into ids.json and the prelude's k1_ids.json.

  JAPP=<iedv>/app python iedv_extract.py <ids.json> <prelude k1_ids.json>
"""
import json
import sys

import vaccpatch as V

A = V.A
c = A.app.test_client()
D = json.load(open(sys.argv[1]))
for key in ("halo", "strict"):
    r = c.post("/api/extraction/extract", json={"room": "dentate_spike_kcnt1", "folder": D["xm_" + key], "direct": True}).get_json()
    print(key, r.get("ok"), r.get("error"), {k: r.get(k) for k in ("artifact_id", "version", "n", "left")}, flush=True)
    assert r.get("ok"), r
    D["room"] = r.get("artifact_id")
    D["room_v_" + key] = r.get("version")
json.dump(D, open(sys.argv[1], "w"), indent=1)
json.dump(D, open(sys.argv[2], "w"), indent=1)
print("EXTRACT DONE", D["room_v_halo"], D["room_v_strict"], flush=True)
