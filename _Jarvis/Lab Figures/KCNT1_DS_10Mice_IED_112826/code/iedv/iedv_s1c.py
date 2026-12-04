"""Variant B, step 1 (2026-11-29), in its own private copy of Jarvis on the VACC (JAPP=<iedvB>/app; never syncs): the KCNT1 IED
border drawn from the hand-sorted IEDs that iedv_sweepB.py chose by the WT rule (the most WT-distant ones, as many as keep the WT
mice at 2% BT or less and 0.5% IED class or less), then the Halo and Strict sets with that border, on the pool without any of
the 87 hand-sorted IEDs (KDROP87), banked, with an X-ray Many folder each.

  KDROP87=<ied87.json> JAPP=<iedvB>/app python iedv_s1c.py <sweep.json> <ids.json>
"""
import json
import sys

import vaccpatch as V

assert V.DROP87, "KDROP87 must be set"
A = V.A
c = A.app.test_client()
SW = json.load(open(sys.argv[1]))
IDS = sys.argv[2]
OLD = json.load(open("/gpfs2/scratch/sakhava1/kcnt1_n10/prelude/k1_ids.json"))
D = dict(OLD)
K = SW["chosen_k"]
D["variant"] = "Variant B: KCNT1 IED border from %d of the 87 hand-sorted IEDs, chosen by the WT rule; the 87 removed from the pool" % K
FOLDER = ["KCNT1 10 mice", "Variant B (WT-calibrated KCNT1 IED border)"]
TAG = "KCNT1 10 mice (3 WT, 4 Het, 3 Hom)"

pool = A.ARTIFACTS.payload(OLD["pool_all"], None)
allev = V._orig_pool_events(pool)
pick = []
for want in SW["chosen"]:
    best = min((e for e in allev if e["gid"] == want["gid"]), key=lambda e: abs(float(e["t"]) - want["t"]))
    assert abs(float(best["t"]) - want["t"]) < 1e-3, want
    pick.append(dict(best, cls_pool="ied", cls_single="ied"))
assert len(pick) == K, (len(pick), K)
by_gid = {}
for e in pick:
    by_gid.setdefault(e["gid"], []).append(e)
labels = {m["gid"]: m.get("session_label") for m in pool["members"]}
FAKE = {"kiedB_%s" % g[:8]: {"id": "kiedB_%s" % g[:8], "gid": g, "session_label": labels[g], "n": len(v), "project": "KCNT1",
                             "mouse": labels[g].split()[1].lstrip("m")} for g, v in by_gid.items()}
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
body = {"kind": "pspike", "nickname": "KCNT1 IEDs, WT-calibrated (%d of the 87 hand-sorted; Optimized parameters/Snap)" % K,
        "grace": 0.05, "shape": "hull", "folder": FOLDER, "target": {"artifact_id": OLD["pool_all"]},
        "source": {"entries": [{"entry_id": k, "version": "curated-round3-wt-calibrated"} for k in sorted(FAKE)]}}
s = c.post("/api/rootcanal/workflow/save", json=body).get_json()
print("IED border saved", s, flush=True)
assert s.get("ok"), s
D["kied"] = s["artifact_id"]
r = c.post("/api/rootcanal/workflow/%s/run" % D["kied"], json={"bank": False}).get_json()
assert r.get("ok"), r
D["kied_v"] = r["version"]
lv = A.rcborder.level_of(r["run"]["border"], 0.05)["edges"]
print("IED border run v%s: %d source events; 5%% edges %s" % (r["version"], len(pick),
                                                             {k: (round(v["lo"], 2), round(v["hi"], 2)) for k, v in lv.items()}), flush=True)
for key, ver in (("halo", 3), ("strict", 2)):
    defn = A.ARTIFACTS.payload(OLD[key], ver)["definition"]
    nick = (A.ARTIFACTS.get(OLD[key]).get("nickname") or key).replace("PTEN P-spike border", "KCNT1 IED border, WT-calibrated")
    body = {"kind": "ambiguous", "nickname": nick + " (variant B)", "folder": FOLDER, "uses": {"ds": dict(defn["uses"]["ds"]),
            "pspike": {"artifact_id": D["kied"], "version": D["kied_v"]}}, "target": dict(defn["target"]), "artifact_id": OLD[key]}
    if defn.get("halo"):
        body["halo"] = defn["halo"]
    s = c.post("/api/rootcanal/workflow/save", json=body).get_json()
    assert s.get("ok"), s
    r = c.post("/api/rootcanal/workflow/%s/run" % OLD[key], json={}).get_json()
    assert r.get("ok"), r
    D[key + "_run_v"] = r["version"]
    print(key, "saved v%s, run v%s, counts %s, target n %s" % (s["version"], r["version"], r["run"].get("counts"),
                                                               (r["run"].get("target") or {}).get("n")), flush=True)
    for row in r["run"].get("by_mouse") or []:
        print("   ", row.get("label"), {k: v for k, v in row.items() if k not in ("key", "label", "mouse_type")}, flush=True)
for key in ("halo", "strict"):
    r = c.post("/api/rootcanal/workflow/%s/bank" % OLD[key],
               json={"version": D[key + "_run_v"], "labels": ["ds", "pspike", "twilight", "outside"],
                     "name": "Root Canal bundle · %s %s set, variant B (WT-calibrated KCNT1 IED border)" % (TAG, key.capitalize()),
                     "note": "%s, 2026-11-29. Borders: WT DS border (Snap) and a KCNT1 IED border from %d of the user's 87 hand-sorted "
                             "Hom IEDs (the most WT-distant, chosen by the WT mice alone); the 87 left out of the pool. Private copy of "
                             "Jarvis on the VACC." % (TAG, K)}).get_json()
    print(key, "bank", r.get("ok"), r.get("error"), {k: r.get(k) for k in ("entry_id", "n", "type")}, flush=True)
    assert r.get("ok"), r
    D[key + "_bank"] = r.get("entry_id")
    r = c.post("/api/dspca/many/folder", json={"name": "%s %s set, variant B" % (TAG, key.capitalize()),
                                                "source": {"artifact_id": OLD[key], "version": D[key + "_run_v"]}}).get_json()
    fid = r.get("id") or (r.get("folder") or {}).get("id") or r.get("folder_id")
    print(key, "folder", r.get("ok"), r.get("error"), fid, r.get("n"), flush=True)
    assert fid, r
    D["xm_" + key] = fid
json.dump(D, open(IDS, "w"), indent=1)
print("S1C DONE", json.dumps(D), flush=True)
