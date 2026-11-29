"""Four borders: extract the every-event X-ray folder into the private copy's KCNT1 room (as iedv_extract.py did for the Halo and
Strict folders), then set the user's hand-drawn band on every recording through the room's own band route. The room version goes
into ids.json as room_v_all.

  JAPP=<b4>/app KFILL43=1 python b4_extract.py <ids.json> <bands.json>
"""
import json
import sys

import vaccpatch as V

A = V.A
c = A.app.test_client()
D = json.load(open(sys.argv[1]))
B = {k: v for k, v in json.load(open(sys.argv[2])).items() if not k.startswith("_")}
r = c.post("/api/extraction/extract", json={"room": "dentate_spike_kcnt1", "folder": D["xm_all"], "direct": True}).get_json()
print("all", r.get("ok"), r.get("error"), {k: r.get(k) for k in ("artifact_id", "version", "n", "left")}, flush=True)
assert r.get("ok"), r
D["room"] = r.get("artifact_id")
D["room_v_all"] = r.get("version")
for gid, b in B.items():
    rb = c.post("/api/extraction/band", json={"artifact_id": D["room"], "version": D["room_v_all"], "gid": gid,
                                               "sel_lo": int(b["sel_lo"]), "sel_hi": int(b["sel_hi"]), "t_lo_ms": 0.0,
                                               "t_hi_ms": 0.0}).get_json()
    rec = rb.get("rec") or {}
    print("   band", b["lab"], b["sel_lo"], "-", b["sel_hi"], rb.get("ok"), rb.get("error"), "| card now:",
          (rec.get("box") or {}).get("sel_lo"), "-", (rec.get("box") or {}).get("sel_hi"), rec.get("counts"),
          rec.get("band_error") or "", flush=True)
    assert rb.get("ok"), rb
D["bands"] = {b["lab"]: [b["sel_lo"], b["sel_hi"]] for b in B.values()}
D["contacts"] = "42 and 43 made again from contacts 40, 41, 44 and 45 (cubic) in every read"
json.dump(D, open(sys.argv[1], "w"), indent=1)
print("EXTRACT DONE", D["room_v_all"], flush=True)
