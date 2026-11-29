"""The four KCNT1 Hom recordings with Lock done, for the IED candidate read on the VACC (hom.json beside this file):
each recording's staged folder, bad contacts, the Lock set's DS band channels and every Lock event (time, which detector
found it, and Root Canal's class and numbers where the 10-mouse run measured it).

  python make_hom_json.py
"""
import glob
import json
import os
import pickle

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BRACES = r"c:\Users\info\Desktop\JeremyStats\_Jarvis\app\GUI_logs\braces"
STAGED = "/gpfs2/scratch/sakhava1/kcnt1_prelim/rec/"
HOM = [("m1603", "s2", "s655a06b22296", "breeed991f37"), ("m306", "s1", "s9619387fd35c", "br6980af8388"),
       ("m1604", "s2", "s7581e004cecd", "bre1fa5fb2eb"), ("m310", "s2", "s979147ba0040", "br240ee4eb80")]
D = pickle.load(open(os.path.join(HERE, "..", "prelude", "prelude.pkl"), "rb"))
rc = pd.DataFrame(D["rc"])
rc = rc[rc.wf == "halo"]
KIND = {"ds": "DS", "halo_ds": "DS", "both": "BT", "halo_amb": "BT", "pspike": "IED class", "halo_pspike": "IED class", "neither": "outside"}
out = []
for lab, ses, gid, sid in HOM:
    a = json.load(open(sorted(glob.glob(os.path.join(BRACES, "%s_%s@*.json" % (gid, sid))))[0], encoding="utf-8"))
    r_ = rc[rc.gid == gid].sort_values("t").reset_index(drop=True)
    tt = r_["t"].to_numpy(float)
    ev = []
    for row in a["rows"]:
        t = float(row["was"])
        m = None
        for tq in (float(row["was"]), float(row.get("now") or row["was"])):      # Root Canal keeps one of the two
            j = int(abs(tt - tq).argmin()) if len(tt) else -1
            if j >= 0 and abs(tt[j] - tq) < 0.002:
                m, t = r_.iloc[j], tq
                break
        ev.append({"t": t, "origin": row.get("origin") or "unknown",
                   "rc_class": KIND.get(m["cls"], "outside") if m is not None else None,
                   "rc_amp": None if m is None else float(m["amp"]), "rc_hf": None if m is None else float(m["hf"]),
                   "rc_hw": None if m is None else float(m["hw"])})
    out.append({"lab": lab, "session": ses, "gid": gid, "set_id": sid, "name": a["name"], "path": STAGED + gid,
                "bad": [59, 43], "band": a["params"]["channels"], "events": ev})
    print(lab, len(ev), "events;", sum(e["rc_class"] is not None for e in ev), "with Root Canal numbers; band", a["params"]["channels"][:3], "...")
json.dump({"mice": out}, open(os.path.join(HERE, "hom.json"), "w"), indent=0)
