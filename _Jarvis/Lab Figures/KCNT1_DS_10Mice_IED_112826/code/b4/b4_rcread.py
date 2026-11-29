"""Four borders, step R (2026-11-29): Root Canal's reads made again with contacts 42 and 43 rebuilt (KFILL43=1; every earlier
round measured amplitude, fast power and half-width from the 11-28 reads, made before the fix), then the all-genotype pool measured
again exactly as the 10-mouse run measured it (k1_rootcanal.py's pool body: the PTEN pools' Optimized parameters) and saved as the
pool's next version in this private copy. The old and new numbers of every event are written out.

  JAPP=<b4>/apprc KFILL43=1 python b4_rcread.py <ids.json> <out folder>
"""
import json
import os
import sys
import time

import numpy as np

import vaccpatch as V

A = V.A
RW = A.rcworkflow
c = A.app.test_client()
IDS, OUT = sys.argv[1], sys.argv[2]
D = json.load(open(IDS))
assert V.FILL43 and not V.DROP87
KM = json.load(open(os.environ["KMICE"], encoding="utf-8"))["mice"]
MICE = {m["entry"]: (m["lab"], m["geno"], m["rc_read"]) for m in KM}
MEMBER_PARAMS = {"band_hi": 420.0, "band_lo": 240.0, "centres": None, "cluster_calls": {}, "cluster_names": {},
                 "complete_only": False, "cross_ms": 75.0, "drawn": [], "filt": "custom", "flank_ms": [30.0, 60.0],
                 "flips": [], "hi_hz": 150.0, "k": 2, "lo_hz": 10.0, "mains_out": True, "margin": None, "n_init": 10,
                 "order": 3, "retry": [], "seed": 0, "win_ms": 33.0}
MEASURE = {"band_hi": 420.0, "band_lo": 240.0, "cross_ms": 75.0, "filt": "custom", "hi_hz": 150.0, "lo_hz": 10.0,
           "mains_out": True, "order": 3, "win_ms": 33.0}


def pool_body(entries):
    return {"members": [{"key": "u:%s:%s" % (e, MICE[e][2]), "params": dict(MEMBER_PARAMS)} for e in entries],
            "mouse_types": {}, "focus": None, "measure": dict(MEASURE), "k": 2, "complete_only": False,
            "cluster_calls": {}, "cluster_names": {}, "margin": None, "border": None, "drawn": [], "all_ds": None}


def rows_of(version):
    evs = RW.pool_events(A.ARTIFACTS.payload(D["pool_all"], version))
    return [{"gid": e["gid"], "lab": (e.get("session_label") or "? ?").split()[1], "t": e["t"], "amp": e["amp_uV"],
             "hf": e["hf_db"], "hw": e["hw_ms"]} for e in evs]


v_old = A.ARTIFACTS.get(D["pool_all"])["version"]
old = rows_of(v_old)
json.dump(old, open(os.path.join(OUT, "rc_old.json"), "w"))
print("old pool v%s: %d events" % (v_old, len(old)), flush=True)

# 1. every member's read made again, the same read (same entry, version and stamps), with contacts 42 and 43 rebuilt
for e, (lab, geno, rh) in MICE.items():
    rec = A.BANK.get(e)
    src_v = A._rootcanal_version_for(rec, rh)
    sess, chans, stamps, p, marked = A._rootcanal_prepare(rec, src_v)
    assert p.read_hash() == rh, (lab, p.read_hash(), rh)
    t0 = time.time()
    got, rh2, screened = A._rootcanal_do_read(sess, chans, stamps, p, marked, rec, src_v)
    assert rh2 == rh
    print("%-6s %-3s read again: %d events, %d contacts, %.0f s; marked bad %s; screened bad %s; missed %s" % (
        lab, geno, len(stamps), len(chans), time.time() - t0, sorted(marked), screened, got.get("missed")), flush=True)

# 2. the pool measured again from those reads, saved as its next version
b = pool_body(list(MICE))
got = c.post("/api/rootcanal/pool/fit", json=b).get_json()
assert got.get("ok"), got.get("error")
print("pool fit:", got.get("counts"), "n", got.get("n"), flush=True)
b.update(nickname="KCNT1 10 mice WT, Het and Hom Baseline (Optimized parameters)", artifact_id=D["pool_all"],
         note="KCNT1 10 mice (3 WT, 4 Het, 3 Hom), measured again 2026-11-29 from Root Canal reads made again with contacts 42 and "
              "43 rebuilt from 40, 41, 44 and 45. Private copy of Jarvis on the VACC.")
s = c.post("/api/rootcanal/pool/save", json=b).get_json()
assert s.get("ok"), s
v_new = A.ARTIFACTS.get(D["pool_all"])["version"]
assert v_new != v_old, (v_old, v_new)
new = rows_of(v_new)
json.dump(new, open(os.path.join(OUT, "rc_new.json"), "w"))
D["pool_all_v_old"], D["pool_all_v_new"] = v_old, v_new
json.dump(D, open(IDS, "w"), indent=1)

# 3. what the fix changed, per mouse
key = lambda r: (r["gid"], round(r["t"], 4))
O = {key(r): r for r in old}
print("pool v%s -> v%s, %d events; matched %d" % (v_old, v_new, len(new), sum(key(r) in O for r in new)), flush=True)
for lab in sorted({r["lab"] for r in new}):
    pairs = [(O[key(r)], r) for r in new if r["lab"] == lab and key(r) in O]
    out = []
    for f in ("amp", "hf", "hw"):
        d = np.array([(n_[f] - o_[f]) for o_, n_ in pairs if o_[f] is not None and n_[f] is not None], float)
        rel = np.array([(n_[f] - o_[f]) / abs(o_[f]) for o_, n_ in pairs if o_[f] and n_[f] is not None], float)
        out.append("%s: changed in %d of %d, median %+.3f (rel %+.1f%%), 95th pct |rel| %.1f%%" % (
            f, int((np.abs(d) > 1e-9).sum()), d.size, np.median(d) if d.size else np.nan, 100 * np.median(rel) if rel.size else np.nan,
            100 * np.percentile(np.abs(rel), 95) if rel.size else np.nan))
    print("  %-6s %s" % (lab, " | ".join(out)), flush=True)
print("RCREAD DONE", flush=True)
