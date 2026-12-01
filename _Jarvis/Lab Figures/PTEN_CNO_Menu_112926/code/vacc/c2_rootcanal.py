"""PTEN CNO supplement, step 2 (VACC, in a private copy of Jarvis): every locked CNO recording into Root Canal.

  1. Each CNO Lock set's Root Canal read (made on the lab PC, 2026-10-30 / 11-05, from the VACC shelf) is put in this
     copy's cache. After the dedupe (step 1) each set's Spike stamps are a subset of that read, which Jarvis itself
     accepts as read (`_rootcanal_covering`); the subset is saved under the deduped version's own read name and filed,
     so any computer can open it.
  2. One pool, "CTL & PTEN CNO (Optimized parameters)": every CNO set, measured with the PTEN pools' Optimized
     parameters (copied exactly from pool 3561fc988afd, as the KCNT1 run did).
  3. The two event sets, with the borders the user named (2026-11-29): the DS border is the normal control (WT) border
     drawn around the baseline control pool, the IED border is the existing hand-sorted IED (P-spike) border:
       Halo   = DS 178daabb125c v4 (5% grace Snap) + P-spike 4e5ce690d4b1 v2 + halo reach 2 / margin 1.5
       Strict = DS 4a29af93e601 v4 (10% grace Snap) + P-spike 4e5ce690d4b1 v2, no halo
     the same pins as the baseline Halo (6fa7fef7b7a3 v5) and Strict (a7eee6a6ca9f v4) runs, now on the CNO pool.
  4. Every event's numbers and classes, both runs, to data/rc_cno_events.pkl (the baseline's rc_events.pkl layout).

  ./py c2_rootcanal.py
"""
import gzip
import json
import os
import shutil
import sys

import cpatch as V

A = V.A
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

W = "/gpfs2/scratch/sakhava1/pten_cno"
SHELF = "/gpfs2/scratch/sakhava1/Jarvis Data/_answers/rootcanal/"
OUT = os.path.join(W, "data")
IDS = os.path.join(OUT, "c2_ids.json")
c = A.app.test_client()
CM = V.CM
PAIRS = {p["entry"]: p for p in json.load(open(os.path.join(V.HERE, "dedupe_pairs.json")))}

MEMBER_PARAMS = {"band_hi": 420.0, "band_lo": 240.0, "centres": None, "cluster_calls": {}, "cluster_names": {},
                 "complete_only": False, "cross_ms": 75.0, "drawn": [], "filt": "custom", "flank_ms": [30.0, 60.0],
                 "flips": [], "hi_hz": 150.0, "k": 2, "lo_hz": 10.0, "mains_out": True, "margin": None, "n_init": 10,
                 "order": 3, "retry": [], "seed": 0, "win_ms": 33.0}
MEASURE = {"band_hi": 420.0, "band_lo": 240.0, "cross_ms": 75.0, "filt": "custom", "hi_hz": 150.0, "lo_hz": 10.0,
           "mains_out": True, "order": 3, "win_ms": 33.0}
DS5 = {"artifact_id": "178daabb125c", "version": 4}
DS10 = {"artifact_id": "4a29af93e601", "version": 4}
PSPIKE = {"artifact_id": "4e5ce690d4b1", "version": 2}
FOLDER = ["CNO"]
NICK_POOL = "CTL & PTEN CNO (Optimized parameters)"


def ids():
    return json.load(open(IDS)) if os.path.exists(IDS) else {}


def save_ids(d):
    json.dump(d, open(IDS, "w"), indent=1)


def check(r, what):
    if not r.get("ok"):
        raise SystemExit("%s FAILED: %s" % (what, r.get("error")))
    return r


D = ids()
# ------------------------------------------------------------------ 1. reads
cache = A.ROOTCANAL.cache
os.makedirs(cache, exist_ok=True)
reads = {}
for m in CM:
    e = m["entry"]
    p = PAIRS[e]
    old = p["read"]["rh"]
    gid = m["cno_gid"]
    dst = os.path.join(cache, "%s__%s.npz" % (gid, old))
    if not os.path.exists(dst):
        with gzip.open(SHELF + "%s__%s.npz.gz" % (gid, old), "rb") as fi, open(dst + ".part", "wb") as fo:
            shutil.copyfileobj(fi, fo, 1 << 24)
        os.replace(dst + ".part", dst)
    rec = A.BANK.get(e)
    sess, chans, stamps, prm, marked = A._rootcanal_prepare(rec, None)
    rh = prm.read_hash()
    if not A.ROOTCANAL.has_cached(gid, rh, ".npz"):
        got = A._rootcanal_covering(gid, rh, stamps)
        if got is None:
            raise SystemExit("%s: the deduped stamps are not covered by read %s" % (m["lab"], old))
        A._rootcanal_save(gid, rh, got)
        A.ROOTCANAL.put({
            "gid": gid, "params_hash": rh, "kind": "read", "entry_id": e, "from_version": None,
            "session_label": rec.get("session_label"), "params": prm.read_params(), "marked": sorted(marked),
            "screened": {str(k): v for k, v in (got.get("bad") or {}).items()}, "n_events": len(stamps),
            "missed": got.get("missed") or [], "seconds": 0.0, "probe": got.get("probe"),
            "subset_of": old,
            "note": "The deduped version's stamps (2026-11-29), cut from read %s (made on the lab PC) by Jarvis's own "
                    "subset rule; nothing was read again." % old})
    reads[e] = rh
    print("%-7s %s read %s (from %s) n %d, marked bad %s" % (m["lab"], e, rh, old, len(stamps), sorted(marked)),
          flush=True)
D["reads"] = reads
save_ids(D)

# ------------------------------------------------------------------ 2. pool
body = {"members": [{"key": "u:%s:%s" % (m["entry"], reads[m["entry"]]), "params": dict(MEMBER_PARAMS)} for m in CM],
        "mouse_types": {}, "focus": None, "measure": dict(MEASURE), "k": 2, "complete_only": False,
        "cluster_calls": {}, "cluster_names": {}, "margin": None, "border": None, "drawn": [], "all_ds": None}
got = check(c.post("/api/rootcanal/pool/fit", json=body).get_json(), "pool fit")
print("pool fit:", got.get("counts"), "n", got.get("n"), flush=True)
body.update(nickname=NICK_POOL, note=(
    "Every Locked CNO recording of the PTEN study (7 controls, IED- m8 and m33, IED+ m5, m13, m28 and m34; m59 s11 and "
    "m6 pooled too, in no test), deduped 2026-11-29 (the PTEN rule), measured with the PTEN pools' Optimized "
    "parameters. Built on the VACC, 2026-11-29."))
if D.get("pool"):
    body["artifact_id"] = D["pool"]
s = check(c.post("/api/rootcanal/pool/save", json=body).get_json(), "pool save")
D["pool"] = s.get("artifact_id")
D["pool_v"] = s.get("version")
if not D["pool"]:
    for pp in (c.get("/api/rootcanal/pools").get_json() or {}).get("pools") or []:
        if (pp.get("nickname") or pp.get("name")) == NICK_POOL:
            D["pool"] = pp.get("id") or pp.get("artifact_id")
save_ids(D)
print("pool saved:", D["pool"], "v", D.get("pool_v"), flush=True)

# ------------------------------------------------------------------ 3. the two sets
for key, ds, halo, nick in (
        ("halo", DS5, True, "CTL & PTEN CNO Ambiguous Halo set (Optimized Parameters/Snap; CTL DS border, PTEN P-spike "
                            "border)"),
        ("strict", DS10, False, "CTL & PTEN CNO Ambiguous Strict set (Optimized Parameters/Snap/10% Grace; CTL DS "
                                "border, PTEN P-spike border)")):
    wb = {"kind": "ambiguous", "nickname": nick, "folder": FOLDER, "uses": {"ds": dict(ds), "pspike": dict(PSPIKE)},
          "target": {"artifact_id": D["pool"]}}
    if D.get(key):
        wb["artifact_id"] = D[key]
    sv = check(c.post("/api/rootcanal/workflow/save", json=wb).get_json(), key + " save")
    D[key] = sv["artifact_id"]
    save_ids(D)
    r = check(c.post("/api/rootcanal/workflow/%s/run" % D[key], json={}).get_json(), key + " run")
    D[key + "_run_v"] = r["version"]
    print(key, D[key], "run v%s" % r["version"], r["run"].get("counts"), "kept", r["run"].get("kept"),
          "mismatch", r["run"].get("mismatch"), flush=True)
    if halo:
        h = check(c.post("/api/rootcanal/workflow/%s/halo" % D[key],
                         json={"version": r["version"], "reach": 2, "margin": 1.5}).get_json(), "halo")
        D[key + "_run_v"] = h.get("version")
        print("   halo v%s" % h.get("version"), (h.get("run") or {}).get("counts"), flush=True)
    save_ids(D)

# ------------------------------------------------------------------ 4. events
frames = []
for key in ("halo", "strict"):
    pay = A.ARTIFACTS.payload(D[key], D[key + "_run_v"])
    run = pay["run"]
    cc = run["cols"]
    gids = cc["gids"]
    df = pd.DataFrame({"wf": key, "i": cc["i"], "gid": [gids[k] for k in cc["g"]], "mouse": cc["mouse"], "amp": cc["amp"],
                       "hf": cc["hf"], "hw": cc["hw"], "cls": cc["cls"], "cls_plain": cc.get("cls_plain", cc["cls"]),
                       "t": cc["t"], "ga": cc.get("ga"), "gb": cc.get("gb")})
    df["lab"] = df["gid"].map(V.LAB_OF)
    frames.append(df)
    print(key, len(df), run.get("counts"), flush=True)
    json.dump({k: run.get(k) for k in ("borders", "halo", "halo_centres", "counts", "target", "measure", "by_recording",
                                       "by_mouse", "mismatch")},
              open(os.path.join(OUT, "rc_cno_%s_run.json" % key), "w"), default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))
rc = pd.concat(frames, ignore_index=True)
rc.to_pickle(os.path.join(OUT, "rc_cno_events.pkl"))
print(rc.groupby(["wf", "lab"]).cls.value_counts().unstack(fill_value=0).to_string(), flush=True)
print("C2 DONE", json.dumps(D))
