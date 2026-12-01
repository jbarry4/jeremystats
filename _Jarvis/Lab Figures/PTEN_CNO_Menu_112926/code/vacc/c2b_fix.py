"""PTEN CNO supplement, step 2b (VACC): file each deduped set's Root Canal read with the bad contacts on its recording's
record (the first pass filed `marked: []`, because this copy opened the staged folders without the session's identity;
fixed in cpatch.py), check that Jarvis calls every CNO set read, and put each new read on the VACC shelf
(/gpfs2/scratch/sakhava1/Jarvis Data/_answers/rootcanal/<gid>__<read>.npz.gz) the way the app does, so every computer
can open the pool without reading anything again.

  ./py c2b_fix.py
"""
import gzip
import json
import os
import shutil

import cpatch as V

A = V.A
W = "/gpfs2/scratch/sakhava1/pten_cno"
SHELF = "/gpfs2/scratch/sakhava1/Jarvis Data/_answers/rootcanal/"
D = json.load(open(os.path.join(W, "data", "c2_ids.json")))
PAIRS = {p["entry"]: p for p in json.load(open(os.path.join(V.HERE, "dedupe_pairs.json")))}
for m in V.CM:
    e = m["entry"]
    gid = m["cno_gid"]
    rec = A.BANK.get(e)
    sess, chans, stamps, prm, marked = A._rootcanal_prepare(rec, None)
    rh = prm.read_hash()
    assert rh == D["reads"][e], (m["lab"], rh, D["reads"][e])
    old = PAIRS[e]["read"]["rh"]
    done = A.ROOTCANAL.get(gid, rh) or {}
    fixed = False
    if rh != old:
        assert done.get("subset_of") == old, (m["lab"], done.get("subset_of"))
        if sorted(done.get("marked") or []) != sorted(marked):
            done = dict(done)
            done["marked"] = sorted(marked)
            for k in ("_at", "_shard", "_keys", "created", "updated"):
                done.pop(k, None)
            A.ROOTCANAL.put(done)
            fixed = True
        src = os.path.join(A.ROOTCANAL.cache, "%s__%s.npz" % (gid, rh))
        dst = SHELF + "%s__%s.npz.gz" % (gid, rh)
        if not os.path.exists(dst):
            with open(src, "rb") as fi, gzip.open(dst + ".part", "wb", compresslevel=5) as fo:
                shutil.copyfileobj(fi, fo, 1 << 24)
            os.replace(dst + ".part", dst)
    ok = A._rootcanal_is_read(gid, rh, marked, stamps)
    print("%-7s read %s marked %s%s  is read: %s  shelf: %s" % (
        m["lab"], rh, sorted(marked), " (record fixed)" if fixed else "", ok,
        os.path.exists(SHELF + "%s__%s.npz.gz" % (gid, rh))), flush=True)
    assert ok, m["lab"]
print("C2B DONE")
