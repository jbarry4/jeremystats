"""Data for the band picker (bands.html in the review folder): each recording's average CSD over every event and the whole
shank (-50 to +50 ms), its contacts and spacing, its bad contacts, and the band the KCNT1 room drew automatically (room
953d3a5a81a7 v3, the Halo set; v4, the Strict set, has the same bands), from this PC's copy of the room record. Light.

  python make_bands_data.py <review folder>      (writes <review folder>/bands_data.json)
"""
import glob
import json
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REV = sys.argv[1]
ROOM = r"c:\Users\info\Desktop\JeremyStats\_Jarvis\app\GUI_logs\artifacts\snap\953d3a5a81a7"
D = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude.pkl"), "rb"))
out = []
pays = {}
for v in (3, 4):
    f = glob.glob(os.path.join(ROOM, "v%d__*.json" % v))[0]
    d = json.load(open(f, encoding="utf-8"))
    pays[v] = d.get("payload", d)
strict = {r["gid"]: r for r in pays[4]["recordings"]}
for r in pays[3]["recordings"]:
    lab = r["session_label"].split()[1]
    C = np.asarray(r["csd_all"], float)
    b = r.get("box") or {}
    s = strict[r["gid"]].get("box") or {}
    t = r["t_ms"]
    k0 = int(np.argmin(np.abs(np.asarray(t))))
    out.append({"lab": lab, "gid": r["gid"], "label": r["session_label"], "geno": D["geno"][lab], "n": r.get("n"),
                "contacts": r["contacts"], "spacing_um": r.get("spacing_um") or 20.0, "bad": r.get("bad") or [],
                "t_ms": [round(x, 2) for x in t], "csd": [[round(x, 3) for x in row] for row in C.tolist()],
                "profile": [round(x, 4) for x in C[:, k0].tolist()],
                "auto": {"sel_lo": b.get("sel_lo"), "sel_hi": b.get("sel_hi"), "t_lo_ms": b.get("t_lo_ms"), "t_hi_ms": b.get("t_hi_ms"),
                         "why": b.get("why")},
                "auto_strict": {"sel_lo": s.get("sel_lo"), "sel_hi": s.get("sel_hi"), "why": s.get("why")}})
    print(lab, D["geno"][lab], "auto band", b.get("sel_lo"), "-", b.get("sel_hi"), "strict", s.get("sel_lo"), "-", s.get("sel_hi"), "| bad", r.get("bad"), "| CSD at 0 ms, min row",
          int(np.argmin(C[:, k0])) + 1, "max row", int(np.argmax(C[:, k0])) + 1, "| range", round(C.min(), 2), round(C.max(), 2))
order = {"WT": 0, "Het": 1, "Hom": 2}
out.sort(key=lambda x: (order[x["geno"]], x["lab"]))
json.dump({"recordings": out, "room": "953d3a5a81a7", "versions": {"halo": 3, "strict": 4}}, open(os.path.join(REV, "bands_data.json"), "w"))
print("wrote bands_data.json", len(out))
