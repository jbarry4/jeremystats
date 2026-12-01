"""v10: every DS's Root Canal fast power (240-420 Hz) at baseline and after CNO, per mouse, from the CNO supplement's own
reader (PTEN_CNO_Menu_112926/code/cno_lib.events: the Halo set, the local snap payloads) -> data/cno_ds_events.json."""
import json
import os
import sys

import numpy as np

CNO = r"C:\Users\info\Desktop\JeremyStats\_Jarvis\Lab Figures\PTEN_CNO_Menu_112926\code"
sys.path.insert(0, CNO)
os.chdir(CNO)
import cno_lib as L  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
eb, ec = L.events("base", "halo"), L.events("cno", "halo")
out = {"group": {l: L.MICE[l]["subgroup"] for l in L.LABS}, "ko": {l: L.KO[l] for l in L.LABS}, "base": {}, "cno": {}}
for l in L.LABS:
    for key, e in (("base", eb), ("cno", ec)):
        v = e["hf"][(e["lab"] == l) & (e["kind"] == "DS")]
        out[key][l] = [round(float(x), 3) for x in v[np.isfinite(v)]]
json.dump(out, open(os.path.join(HERE, "data", "cno_ds_events.json"), "w"))
print({l: (len(out["base"][l]), len(out["cno"][l]), round(float(np.median(out["base"][l])), 2), round(float(np.median(out["cno"][l])), 2))
       for l in L.LABS})
