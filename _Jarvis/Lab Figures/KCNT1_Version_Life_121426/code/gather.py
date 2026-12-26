"""Collect each KCNT1 10-mouse recording's version life from the bank, Braces,
Root Canal and the workflow artifacts, merged across every machine's shard."""
import glob
import json
import os
import sys

APP = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\app\GUI_logs"
OUT = sys.argv[1]

MICE = [  # (mouse, session, genotype, pooled entry, gid, rc read)
    ("m1619", "s1", "WT", "ac407abaa569", "sdcedca6715fb", "64b4d692a7b8"),
    ("m526", "s1", "WT", "22749a284641", "s44851809ecd5", "4c2d452a245b"),
    ("m531", "s1", "WT", "41ef63b03da9", "s69cf561a98cf", "e72784c718ce"),
    ("m1609", "s1", "Het", "aa1d581d5f7e", "se0c7b6ba6d5a", "bee0870818f4"),
    ("m576", "s1", "Het", "ef5031882809", "s6d234609d2c2", "b00f4dc80779"),
    ("m1606", "s1", "Het", "eda040008abc", "s9a8f6138b49e", "af613e82f06d"),
    ("m530", "s1", "Het", "9a278b61c252", "sbe6942b19db2", "46ff2f037b24"),
    ("m1603", "s2", "Hom", "9a12a5c1afaa", "s655a06b22296", "a1ec92e8a2a4"),
    ("m306", "s1", "Hom", "a1eb8aa0f5d1", "s9619387fd35c", "2ce99d200901"),
    ("m1604", "s2", "Hom", "8cc894d8c161", "s7581e004cecd", "b4241ccd3c78"),
]


def load(p):
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def entry(eid):
    """Every shard of one bank entry, versions merged by id."""
    head, vers, hist = None, {}, []
    for f in glob.glob(os.path.join(APP, "event_bank", "*_%s@*.json" % eid)):
        j = load(f)
        if head is None or (j.get("added") or {}).get("at"):
            head = head or j
        for v in j.get("versions") or []:
            v = {k: v.get(k) for k in ("id", "v", "at", "by", "machine", "n",
                                        "by_label", "note", "tag", "imported")}
            vers.setdefault(v["id"], v)
        hist += j.get("history") or []
    if head is None:
        return None
    return {"id": eid, "name": head.get("name"), "type": head.get("type"),
            "added": head.get("added"), "source": head.get("source"),
            "versions": sorted(vers.values(), key=lambda v: (v.get("at") or "")),
            "history": hist}


def lock(gid, eid):
    out = []
    for f in glob.glob(os.path.join(APP, ".cache", "cloudshards", "braces", "%s_*.json" % gid)):
        j = load(f)
        if j.get("entry_id") != eid:
            continue
        out.append({"set_id": j.get("set_id") or os.path.basename(f).split("_")[1].split("@")[0],
                    "created": j.get("created"), "from_version": j.get("from_version"),
                    "n": len(j.get("rows") or []), "name": j.get("name")})
    uniq = {}
    for o in out:
        uniq.setdefault((o["set_id"], (o["created"] or {}).get("at")), o)
    return list(uniq.values())


def rc_read(gid, rh):
    for f in glob.glob(os.path.join(APP, "rootcanal", "results", "%s__%s@*.json" % (gid, rh))):
        j = load(f)
        return {"created": j.get("created"), "n": j.get("n_events"),
                "entry_id": j.get("entry_id"), "computed_on": (j.get("computed_on") or {}).get("kind")}
    return None


def artifact(kind, aid):
    for f in glob.glob(os.path.join(APP, "artifacts", kind, "%s@*.json" % aid)):
        j = load(f)
        return {"id": aid, "nickname": j.get("nickname"), "added": j.get("added"),
                "versions": [{"v": v.get("v"), "at": v.get("at"), "by": v.get("by"),
                              "note": v.get("note")} for v in (j.get("versions") or [])]}
    return None


data = {"mice": [], "artifacts": {}}
for m, s, g, eid, gid, rh in MICE:
    pe = entry(eid)
    src = (pe.get("source") or {}).get("parameters") or {}
    ds = entry(src.get("ds_entry")) if src.get("ds_entry") else None
    ied = entry(src.get("ied_entry")) if src.get("ied_entry") else None
    data["mice"].append({
        "mouse": m, "session": s, "genotype": g, "gid": gid, "entry": pe,
        "junction": {k: src.get(k) for k in ("ds_entry", "ds_version", "ied_entry",
                                              "ied_version", "stats", "keep")},
        "incisor": ds, "doppler": ied,
        "lock": lock(gid, eid), "rc": rc_read(gid, rh),
    })
for kind, ids in (("rootcanal_pool", ["fdfa5c615419", "39840b662391", "34e475a1f176", "de9c0c173b91"]),
                  ("rootcanal_workflow", ["da17cac45862", "7fe4bbb98833", "3b70472fd070", "702bfb1e0a44",
                                          "e3dd4e2f2259", "1d38d19d9e00", "dc508a37b24a", "5296fb36b6d1"])):
    for a in ids:
        data["artifacts"][a] = artifact(kind, a)

with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(data, fh, indent=1, default=str)
print("ok")
