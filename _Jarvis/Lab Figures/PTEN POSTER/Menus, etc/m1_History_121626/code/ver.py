import os, sys, json
from collections import Counter
APP = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\app"
sys.path.insert(0, APP)
from backend import eventbank, store
S = os.path.dirname(os.path.abspath(__file__))
L = os.path.join(S, "logs")
B = eventbank.EventBank(L, store.Store(L, auto_stage=False))
out = {}
for eid in sys.argv[1:]:
    rec = B.get(eid)
    vs = []
    for ver in rec.get("versions") or []:
        key = ver.get("id") or B.version_key(ver)
        try:
            ev, _ = B.events_at(rec, key)
        except Exception as e:
            print(eid, ver.get("v"), key, "ERR", str(e)[:100]); continue
        vs.append({"v": ver.get("v"), "key": key, "at": ver.get("at"), "by": ver.get("by"), "machine": ver.get("machine"),
                   "note": (ver.get("note") or "")[:200], "from_v": ver.get("from_v"), "from_id": ver.get("from_id"),
                   "events": [(e["start"], e.get("label")) for e in ev]})
    vs.append({"v": "live", "events": [(e.get("start"), e.get("label")) for e in rec.get("events") or []]})
    out[eid] = {"name": rec.get("name"), "gid": rec.get("gid"), "versions": vs}
    for x in vs:
        print(eid, x["v"], x.get("key"), (x.get("at") or "")[:16], x.get("machine"), "from", x.get("from_v"), len(x["events"]), dict(Counter(l for _, l in x["events"])))
json.dump(out, open(os.path.join(S, "vers.json"), "w"))
