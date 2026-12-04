"""KCNT1 10-mouse run, steps K1 and K2 through the running Jarvis (http://127.0.0.1:8733). The Root Canal reads were made
on the VACC by Root Canal's own batch (where: vacc); the X-ray reads are made on the VACC by vacc/k2.sbatch.

  python k1_rootcanal.py pools      fit and save the WT pool and the all-genotype pool
  python k1_rootcanal.py borders    DS borders (Snap, 5% and 10% grace) around the WT pool, applied to the all pool
  python k1_rootcanal.py sets       the Halo set (5% DS + PTEN P-spike border + halo 2 / 1.5) and the Strict set
  python k1_rootcanal.py bank       both sets banked as Root Canal bundles
  python k1_rootcanal.py folders    an X-ray Many folder per set
  python k1_rootcanal.py extract    both folders extracted into the KCNT1 room (after the X-ray reads are home)
  python k1_rootcanal.py report     counts per mouse and genotype

The mice are in kmice.json beside this file; ids are kept in k1_ids.json.
"""
import json
import os
import sys
import urllib.request

BASE = "http://127.0.0.1:8733"
HERE = os.path.dirname(os.path.abspath(__file__))
IDS = os.path.join(HERE, "k1_ids.json")
KM = json.load(open(os.path.join(HERE, "kmice.json"), encoding="utf-8"))["mice"]

# entry id -> (label, genotype, Root Canal read made on the VACC)
MICE = {m["entry"]: (m["lab"], m["geno"], m["rc_read"]) for m in KM}
# The PTEN pools' "Optimized parameters" (pool 3561fc988afd), copied exactly: the reused P-spike border only means
# something if KCNT1 events are measured the way its events were.
MEMBER_PARAMS = {"band_hi": 420.0, "band_lo": 240.0, "centres": None, "cluster_calls": {}, "cluster_names": {},
                 "complete_only": False, "cross_ms": 75.0, "drawn": [], "filt": "custom", "flank_ms": [30.0, 60.0],
                 "flips": [], "hi_hz": 150.0, "k": 2, "lo_hz": 10.0, "mains_out": True, "margin": None, "n_init": 10,
                 "order": 3, "retry": [], "seed": 0, "win_ms": 33.0}
MEASURE = {"band_hi": 420.0, "band_lo": 240.0, "cross_ms": 75.0, "filt": "custom", "hi_hz": 150.0, "lo_hz": 10.0,
           "mains_out": True, "order": 3, "win_ms": 33.0}
PSPIKE = {"artifact_id": "4e5ce690d4b1", "version": 2}   # PTEN's P-spike (IED) border, reused unchanged (user, 11-27)
NWT = sum(1 for m in KM if m["geno"] == "WT")
NHET = sum(1 for m in KM if m["geno"] == "Het")
NHOM = sum(1 for m in KM if m["geno"] == "Hom")
TAG = "KCNT1 10 mice (%d WT, %d Het, %d Hom)" % (NWT, NHET, NHOM)
FOLDER = ["KCNT1 10 mice"]


def call(path, body=None, timeout=3600):
    req = urllib.request.Request(BASE + path, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"},
                                 method="GET" if body is None else "POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return json.loads(e.read().decode())


def ids():
    return json.load(open(IDS)) if os.path.exists(IDS) else {}


def save_ids(d):
    json.dump(d, open(IDS, "w"), indent=1)


def pool_body(entries):
    return {"members": [{"key": "u:%s:%s" % (e, MICE[e][2]), "params": dict(MEMBER_PARAMS)} for e in entries],
            "mouse_types": {}, "focus": None, "measure": dict(MEASURE), "k": 2, "complete_only": False,
            "cluster_calls": {}, "cluster_names": {}, "margin": None, "border": None, "drawn": [], "all_ds": None}


def counts_by_mouse(run):
    out = {}
    for row in run.get("by_mouse") or []:
        out[row.get("label")] = {k: v for k, v in row.items() if k not in ("key", "label", "mouse_type")}
    return out


step = sys.argv[1]
D = ids()
if step == "pools":
    missing = [MICE[e][0] for e in MICE if not MICE[e][2]]
    if missing:
        print("no Root Canal read yet for", missing)
        sys.exit(1)
    wt = [e for e in MICE if MICE[e][1] == "WT"]
    for key, ents, nick in (("pool_wt", wt, "KCNT1 10 mice WT Baseline (Optimized parameters)"),
                            ("pool_all", list(MICE), "KCNT1 10 mice WT, Het and Hom Baseline (Optimized parameters)")):
        b = pool_body(ents)
        got = call("/api/rootcanal/pool/fit", b)
        if not got.get("ok"):
            print(key, "FIT FAILED", got.get("error"))
            sys.exit(1)
        print(key, "fit:", got.get("counts"), "n", got.get("n"))
        b.update(nickname=nick, note="%s. Reads made on the VACC (Root Canal batch), measured with the PTEN pools' "
                                     "Optimized parameters." % TAG)
        if D.get(key):
            b["artifact_id"] = D[key]
        s = call("/api/rootcanal/pool/save", b)
        print("   saved:", s.get("ok"), s.get("error"), s.get("artifact_id"), "v", s.get("version"))
        if s.get("ok") and s.get("artifact_id"):
            D[key] = s.get("artifact_id")
            save_ids(D)
        elif s.get("ok"):
            # the save answers without the id on some versions: find the pool by its name
            pools = call("/api/rootcanal/pools")
            for p in pools.get("pools") or pools.get("items") or []:
                if (p.get("nickname") or p.get("name")) == nick:
                    D[key] = p.get("id") or p.get("artifact_id")
            save_ids(D)
            print("   found:", D.get(key))
elif step == "borders":
    for key, grace, nick in (("ds5", 0.05, "KCNT1 10 mice WT DS border (Optimized parameters/Snap/5% grace)"),
                             ("ds10", 0.10, "KCNT1 10 mice WT DS border (Optimized parameters/Snap/10% grace)")):
        body = {"kind": "ds", "nickname": nick, "grace": grace, "shape": "hull",
                "source": {"artifact_id": D["pool_wt"], "type": "pool"},
                "target": {"artifact_id": D["pool_all"]}, "folder": FOLDER}
        if D.get(key):
            body["artifact_id"] = D[key]
        s = call("/api/rootcanal/workflow/save", body)
        print(key, "saved", s.get("ok"), s.get("error"), s.get("artifact_id"), "v", s.get("version"))
        if not s.get("ok"):
            sys.exit(1)
        D[key] = s["artifact_id"]
        save_ids(D)
        r = call("/api/rootcanal/workflow/%s/run" % D[key], {"bank": False})
        if not r.get("ok"):
            print("   RUN FAILED", r.get("error"))
            sys.exit(1)
        run = r["run"]
        print("   run v%s counts %s kept %s" % (r["version"], run.get("counts"), run.get("kept")))
        for lab, c in counts_by_mouse(run).items():
            print("     ", lab, c)
elif step == "sets":
    for key, ds, halo, nick in (
            ("halo", "ds5", True, "KCNT1 10 mice Ambiguous Halo set (Optimized Parameters/Snap; PTEN P-spike border)"),
            ("strict", "ds10", False, "KCNT1 10 mice Ambiguous Strict set (Optimized Parameters/Snap/10% Grace; "
                                      "PTEN P-spike border)")):
        body = {"kind": "ambiguous", "nickname": nick, "folder": FOLDER,
                "uses": {"ds": {"artifact_id": D[ds]}, "pspike": dict(PSPIKE)},
                "target": {"artifact_id": D["pool_all"]}}
        if D.get(key):
            body["artifact_id"] = D[key]
        s = call("/api/rootcanal/workflow/save", body)
        print(key, "saved", s.get("ok"), s.get("error"), s.get("artifact_id"), "v", s.get("version"))
        if not s.get("ok"):
            sys.exit(1)
        D[key] = s["artifact_id"]
        save_ids(D)
        r = call("/api/rootcanal/workflow/%s/run" % D[key], {})
        if not r.get("ok"):
            print("   RUN FAILED", r.get("error"))
            sys.exit(1)
        print("   run v%s counts %s kept %s" % (r["version"], r["run"].get("counts"), r["run"].get("kept")))
        D[key + "_run_v"] = r["version"]
        if halo:
            h = call("/api/rootcanal/workflow/%s/halo" % D[key], {"version": r["version"], "reach": 2, "margin": 1.5})
            print("   halo:", h.get("ok"), h.get("error"), "v", h.get("version"),
                  (h.get("run") or {}).get("counts"))
            if h.get("ok"):
                D[key + "_run_v"] = h.get("version")
        save_ids(D)
elif step == "bank":
    for key, nm in (("halo", "Root Canal bundle · %s Halo set (DS, Twilight Zone, P-spike, outside)" % TAG),
                    ("strict", "Root Canal bundle · %s Strict set (DS, Twilight Zone, P-spike, outside)" % TAG)):
        r = call("/api/rootcanal/workflow/%s/bank" % D[key],
                 {"version": D[key + "_run_v"], "labels": ["ds", "pspike", "twilight", "outside"], "name": nm,
                  "note": "%s, 2026-11-28. Borders: WT DS border (Snap) and the PTEN P-spike border 4e5ce690d4b1 v2, "
                          "reused unchanged." % TAG})
        print(key, r.get("ok"), r.get("error"), {k: r.get(k) for k in ("entry_id", "version", "n", "type")})
        if r.get("ok"):
            D[key + "_bank"] = r.get("entry_id")
    save_ids(D)
elif step == "folders":
    for key, nm in (("halo", "%s Halo set" % TAG), ("strict", "%s Strict set" % TAG)):
        r = call("/api/dspca/many/folder", {"name": nm, "source": {"artifact_id": D[key], "version": D[key + "_run_v"]}})
        print(key, r.get("ok"), r.get("error"), json.dumps({k: v for k, v in r.items() if k not in ("members",)})[:400])
        f = r.get("folder") or {}
        fid = r.get("id") or f.get("id") or r.get("folder_id")
        if fid:
            D["xm_" + key] = fid
    save_ids(D)
elif step == "extract":
    for key in ("halo", "strict"):
        r = call("/api/extraction/extract", {"room": "dentate_spike_kcnt1", "folder": D["xm_" + key], "direct": True})
        print(key, r.get("ok"), r.get("error"), {k: r.get(k) for k in ("artifact_id", "version", "n", "left")})
        if r.get("ok"):
            D["room"] = r.get("artifact_id")
            D["room_v_" + key] = r.get("version")
    save_ids(D)
elif step == "report":
    for key in ("halo", "strict"):
        d = call("/api/rootcanal/workflow/%s" % D[key])
        a, p = d["artifact"], d["payload"]
        run = p.get("run") or {}
        print("==", key, a.get("nickname"), "v", a.get("version"), run.get("counts"))
        for lab, c in counts_by_mouse(run).items():
            print("   ", lab, c)
