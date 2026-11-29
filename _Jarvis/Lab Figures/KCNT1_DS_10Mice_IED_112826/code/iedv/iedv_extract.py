"""The KCNT1 IED-border variant: extract the Halo and Strict X-ray folders into the private copy's KCNT1 room (as
k1_rootcanal.py extract did), then set the user's band on every recording in both sets, through the room's own band route
(/api/extraction/band, as drawn by hand on the room's page). The room versions go into ids.json and the prelude's k1_ids.json.

  JAPP=<iedv>/app python iedv_extract.py <ids.json> <prelude k1_ids.json> <bands.json>
"""
import json
import sys

import vaccpatch as V

A = V.A
c = A.app.test_client()
D = json.load(open(sys.argv[1]))
B = {k: v for k, v in json.load(open(sys.argv[3])).items() if not k.startswith("_")}
for key in ("halo", "strict"):
    r = c.post("/api/extraction/extract", json={"room": "dentate_spike_kcnt1", "folder": D["xm_" + key], "direct": True}).get_json()
    print(key, r.get("ok"), r.get("error"), {k: r.get(k) for k in ("artifact_id", "version", "n", "left")}, flush=True)
    assert r.get("ok"), r
    D["room"] = r.get("artifact_id")
    D["room_v_" + key] = r.get("version")
    for gid, b in B.items():
        rb = c.post("/api/extraction/band", json={"artifact_id": D["room"], "version": D["room_v_" + key], "gid": gid,
                                                   "sel_lo": int(b["sel_lo"]), "sel_hi": int(b["sel_hi"]), "t_lo_ms": 0.0,
                                                   "t_hi_ms": 0.0}).get_json()
        rec = rb.get("rec") or {}
        print("   band", b["lab"], b["sel_lo"], "-", b["sel_hi"], rb.get("ok"), rb.get("error"), "| card now:",
              (rec.get("box") or {}).get("sel_lo"), "-", (rec.get("box") or {}).get("sel_hi"), rec.get("counts"),
              rec.get("band_error") or "", flush=True)
        assert rb.get("ok"), rb
D["bands"] = {b["lab"]: [b["sel_lo"], b["sel_hi"]] for b in B.values()}
D["contact43"] = "made again from contacts 41, 42, 44 and 45 (cubic) in every read"
json.dump(D, open(sys.argv[1], "w"), indent=1)
json.dump(D, open(sys.argv[2], "w"), indent=1)
print("EXTRACT DONE", D["room_v_halo"], D["room_v_strict"], flush=True)
