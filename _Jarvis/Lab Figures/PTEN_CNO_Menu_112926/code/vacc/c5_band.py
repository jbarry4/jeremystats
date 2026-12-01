"""PTEN CNO supplement, step 5b (VACC, private copy): m61's CNO card. The room's default band (the two bottom sinks of
the average, contacts 29 to 49) cut off its lower blade, so its landmarks could not be found; the band the user drew by
hand on m61's baseline card (contacts 23 to 54, Shahriar Tafti, 2026-11-12) is carried to its CNO card (same probe, the
same day). No other card is changed.

  ./py crun.py c5_band.py
"""
import json

import cpatch as V

A = V.A
D = json.load(open("/gpfs2/scratch/sakhava1/pten_cno/data/c3_ids.json"))
c = A.app.test_client()
r = c.post("/api/extraction/band", json={"artifact_id": D["room"], "version": D["room_v"], "gid": "s110a7941c417",
                                         "sel_lo": 23, "sel_hi": 54, "t_lo_ms": 0.0, "t_hi_ms": 0.0}).get_json()
print("band", r.get("ok"), r.get("error"), {k: (r.get("rec") or r).get(k) for k in ("band", "n")})
j = c.get("/api/extraction/%s?version=%d" % (D["room"], D["room_v"])).get_json()
for rr in j["payload"]["recordings"]:
    print(V.LAB_OF.get(rr["gid"]), "band", rr.get("band"))
