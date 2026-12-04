"""The KCNT1 IED-border variant, step 1, inside a private copy of Jarvis on the VACC (JAPP=<iedv>/app; never syncs, never
copied back): everything as the 10-mouse run (k1_rootcanal.py) did it, with ONE change, the IED (P-spike) border.

  1. The KCNT1 IED border: a P-spike workflow (Snap, 5% grace, target the all-genotype pool), Root Canal's own run, drawn
     around the 87 IEDs the user passed in round 3 (ied87.json). A hand-sorted set is a Bank entry this copy cannot make, so
     the run's set reader is handed those 87 events with the numbers the pool measured them with (the read and settings a
     set would be measured with); rcworkflow.define then draws the border exactly as for any set.
  2. The Halo set and the Strict set: the definitions of dc508a37b24a v3 and 5296fb36b6d1 v2 with the P-spike border swapped,
     saved as their next versions here, and run (the Halo's halo, reach 2 / margin 1.5, is in its definition).
  3. Both banked as Root Canal bundles, and an X-ray Many folder for each.
Writes ids to <iedv>/ids.json.

  JAPP=<iedv>/app python iedv_s1.py <ied87.json> <ids.json>
"""
import json
import os
import sys

import vaccpatch as V

A = V.A
c = A.app.test_client()
IED = json.load(open(sys.argv[1]))
IDS = sys.argv[2]
OLD = json.load(open("/gpfs2/scratch/sakhava1/kcnt1_n10/prelude/k1_ids.json"))
D = dict(OLD)
D["variant"] = "KCNT1 IED border (87 curated IEDs, round 3)"
FOLDER = ["KCNT1 10 mice", "KCNT1 IED border"]
TAG = "KCNT1 10 mice (3 WT, 4 Het, 3 Hom)"

# --- 1. the KCNT1 IED border
pool = A.ARTIFACTS.payload(OLD["pool_all"], None)
evs = A.rcworkflow.pool_events(pool)
pick = []
for want in IED:
    best = min((e for e in evs if e["gid"] == want["gid"]), key=lambda e: abs(float(e["t"]) - want["t"]))
    assert abs(float(best["t"]) - want["t"]) < 1e-3, want
    assert abs(float(best["amp_uV"]) - want["amp"]) < 0.05, (want, best["amp_uV"])
    pick.append(dict(best, cls_pool="ied", cls_single="ied"))
by_gid = {}
for e in pick:
    by_gid.setdefault(e["gid"], []).append(e)
labels = {m["gid"]: m.get("session_label") for m in pool["members"]}
FAKE = {"kied_%s" % g[:8]: {"id": "kied_%s" % g[:8], "gid": g, "session_label": labels[g], "n": len(v),
                            "project": "KCNT1", "mouse": labels[g].split()[1].lstrip("m")} for g, v in by_gid.items()}
_get = A.BANK.get
A.BANK.get = lambda eid, *a, **k: FAKE.get(eid) or _get(eid, *a, **k)
_orig_set = A._wf_set_events


def _sets(entries, measure):
    if not all((it or {}).get("entry_id") in FAKE for it in entries or []):
        return _orig_set(entries, measure)
    out, members = [], []
    for it in entries:
        rec = FAKE[it["entry_id"]]
        m_i = len(members)
        members.append({"key": "wf:%s" % rec["id"], "gid": rec["gid"], "entry_id": rec["id"], "session_label": rec["session_label"],
                        "mouse_key": by_gid[rec["gid"]][0].get("mouse_key"), "from_version": it.get("version")})
        for e in by_gid[rec["gid"]]:
            out.append(dict(e, j=len(out), m=m_i, key="wf:%s" % rec["id"], entry_id=rec["id"]))
    return out, members


A._wf_set_events = _sets
body = {"kind": "pspike", "nickname": "KCNT1 curated IEDs (87, round 3; Optimized parameters/Snap)", "grace": 0.05, "shape": "hull",
        "folder": FOLDER, "target": {"artifact_id": OLD["pool_all"]},
        "source": {"entries": [{"entry_id": k, "version": "curated-round3"} for k in sorted(FAKE)]}}
s = c.post("/api/rootcanal/workflow/save", json=body).get_json()
print("IED border saved", s, flush=True)
assert s.get("ok"), s
D["kied"] = s["artifact_id"]
r = c.post("/api/rootcanal/workflow/%s/run" % D["kied"], json={"bank": False}).get_json()
assert r.get("ok"), r
D["kied_v"] = r["version"]
run = r["run"]
lv = A.rcborder.level_of(run["border"], 0.05)["edges"]
print("IED border run v%s: %d source events; 5%% edges %s; target counts %s" % (
    r["version"], len(pick), {k: (round(v["lo"], 2), round(v["hi"], 2)) for k, v in lv.items()}, run.get("counts")), flush=True)

# --- 2. the Halo and Strict sets, the old definitions with the IED border swapped
for key, ver in (("halo", 3), ("strict", 2)):
    defn = A.ARTIFACTS.payload(OLD[key], ver)["definition"]
    nick = A.ARTIFACTS.get(OLD[key]).get("nickname").replace("PTEN P-spike border", "KCNT1 IED border")
    body = {"kind": "ambiguous", "nickname": nick, "folder": FOLDER, "uses": {"ds": dict(defn["uses"]["ds"]),
            "pspike": {"artifact_id": D["kied"], "version": D["kied_v"]}}, "target": dict(defn["target"]), "artifact_id": OLD[key]}
    if defn.get("halo"):
        body["halo"] = defn["halo"]
    s = c.post("/api/rootcanal/workflow/save", json=body).get_json()
    assert s.get("ok"), s
    r = c.post("/api/rootcanal/workflow/%s/run" % OLD[key], json={}).get_json()
    assert r.get("ok"), r
    D[key + "_run_v"] = r["version"]
    print(key, "saved v%s, run v%s, counts %s" % (s["version"], r["version"], r["run"].get("counts")), flush=True)
    for row in r["run"].get("by_mouse") or []:
        print("   ", row.get("label"), {k: v for k, v in row.items() if k not in ("key", "label", "mouse_type")}, flush=True)

# --- 3. bank and folders
for key, nm in (("halo", "Root Canal bundle · %s Halo set, KCNT1 IED border (DS, Twilight Zone, P-spike, outside)" % TAG),
                ("strict", "Root Canal bundle · %s Strict set, KCNT1 IED border (DS, Twilight Zone, P-spike, outside)" % TAG)):
    r = c.post("/api/rootcanal/workflow/%s/bank" % OLD[key],
               json={"version": D[key + "_run_v"], "labels": ["ds", "pspike", "twilight", "outside"], "name": nm,
                     "note": "%s, 2026-11-28. Borders: WT DS border (Snap) and the KCNT1 IED border (%s v%s, the user's 87 "
                             "curated IEDs). Private copy of Jarvis on the VACC." % (TAG, D["kied"], D["kied_v"])}).get_json()
    print(key, "bank", r.get("ok"), r.get("error"), {k: r.get(k) for k in ("entry_id", "version", "n", "type")}, flush=True)
    assert r.get("ok"), r
    D[key + "_bank"] = r.get("entry_id")
    r = c.post("/api/dspca/many/folder", json={"name": "%s %s set, KCNT1 IED border" % (TAG, key.capitalize()),
                                                "source": {"artifact_id": OLD[key], "version": D[key + "_run_v"]}}).get_json()
    f = r.get("folder") or {}
    fid = r.get("id") or f.get("id") or r.get("folder_id")
    print(key, "folder", r.get("ok"), r.get("error"), fid, flush=True)
    assert fid, r
    D["xm_" + key] = fid
json.dump(D, open(IDS, "w"), indent=1)
print("S1 DONE", json.dumps(D), flush=True)
