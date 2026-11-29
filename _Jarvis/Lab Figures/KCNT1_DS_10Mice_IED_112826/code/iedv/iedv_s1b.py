"""Round 3, step 1 (2026-11-29), inside the private copy of Jarvis on the VACC (JAPP=<iedv>/app; never syncs): the user's
request, "remove all the IEDs I hand sorted to make the distribution comparable to PTEN".

  1. The Halo set and the Strict set made again with the 10-mouse run's own definitions (dc508a37b24a v3, 5296fb36b6d1 v2):
     the WT DS border (Snap, 5% / 10% grace) and PTEN's IED border, as PTEN was classified; the KCNT1 IED border is not used.
     They are saved as the next versions here and run with KDROP87 set, so the pool they classify has the user's 87
     hand-sorted Hom IEDs left out (vaccpatch.py).
  2. Both banked as Root Canal bundles, and an X-ray Many folder for each.
Writes ids to <ids.json> (the round 2 ids are kept beside it by the chain).

  KDROP87=<ied87.json> JAPP=<iedv>/app python iedv_s1b.py <ids.json>
"""
import json
import os
import sys

import vaccpatch as V

assert V.DROP87, "KDROP87 must be set"
A = V.A
c = A.app.test_client()
IDS = sys.argv[1]
OLD = json.load(open("/gpfs2/scratch/sakhava1/kcnt1_n10/prelude/k1_ids.json"))
D = dict(OLD)
D["variant"] = "Round 3: PTEN's borders (as PTEN), the user's 87 hand-sorted IEDs removed"
FOLDER = ["KCNT1 10 mice", "Round 3 (87 hand-sorted IEDs removed)"]
TAG = "KCNT1 10 mice (3 WT, 4 Het, 3 Hom)"

for key, ver in (("halo", 3), ("strict", 2)):
    defn = A.ARTIFACTS.payload(OLD[key], ver)["definition"]
    nick = (A.ARTIFACTS.get(OLD[key]).get("nickname") or key).replace("KCNT1 IED border", "PTEN P-spike border")
    nick += ", the 87 hand-sorted IEDs removed"
    body = {"kind": "ambiguous", "nickname": nick, "folder": FOLDER, "uses": {"ds": dict(defn["uses"]["ds"]),
            "pspike": dict(defn["uses"]["pspike"])}, "target": dict(defn["target"]), "artifact_id": OLD[key]}
    if defn.get("halo"):
        body["halo"] = defn["halo"]
    print(key, "the definition of v%d: uses %s, halo %s" % (ver, json.dumps(body["uses"]), json.dumps(body.get("halo"))), flush=True)
    s = c.post("/api/rootcanal/workflow/save", json=body).get_json()
    assert s.get("ok"), s
    r = c.post("/api/rootcanal/workflow/%s/run" % OLD[key], json={}).get_json()
    assert r.get("ok"), r
    D[key + "_run_v"] = r["version"]
    print(key, "saved v%s, run v%s, counts %s, target n %s" % (s["version"], r["version"], r["run"].get("counts"),
                                                               (r["run"].get("target") or {}).get("n")), flush=True)
    for row in r["run"].get("by_mouse") or []:
        print("   ", row.get("label"), {k: v for k, v in row.items() if k not in ("key", "label", "mouse_type")}, flush=True)

for key, nm in (("halo", "Root Canal bundle · %s Halo set, round 3 (PTEN borders, 87 hand-sorted IEDs removed)" % TAG),
                ("strict", "Root Canal bundle · %s Strict set, round 3 (PTEN borders, 87 hand-sorted IEDs removed)" % TAG)):
    r = c.post("/api/rootcanal/workflow/%s/bank" % OLD[key],
               json={"version": D[key + "_run_v"], "labels": ["ds", "pspike", "twilight", "outside"], "name": nm,
                     "note": "%s, 2026-11-29. Borders: WT DS border (Snap) and PTEN's IED border, as the 10-mouse run; the user's 87 "
                             "hand-sorted Hom IEDs left out of the pool. Private copy of Jarvis on the VACC." % TAG}).get_json()
    print(key, "bank", r.get("ok"), r.get("error"), {k: r.get(k) for k in ("entry_id", "version", "n", "type")}, flush=True)
    assert r.get("ok"), r
    D[key + "_bank"] = r.get("entry_id")
    r = c.post("/api/dspca/many/folder", json={"name": "%s %s set, round 3 (87 hand-sorted IEDs removed)" % (TAG, key.capitalize()),
                                                "source": {"artifact_id": OLD[key], "version": D[key + "_run_v"]}}).get_json()
    f = r.get("folder") or {}
    fid = r.get("id") or f.get("id") or r.get("folder_id")
    print(key, "folder", r.get("ok"), r.get("error"), fid, r.get("n"), flush=True)
    assert fid, r
    D["xm_" + key] = fid
json.dump(D, open(IDS, "w"), indent=1)
print("S1B DONE", json.dumps(D), flush=True)
