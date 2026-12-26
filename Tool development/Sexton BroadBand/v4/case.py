"""Add summary traces to the two fixed examples. Never transfer a raw window."""
from cohort import ROOT, load
from io4 import code, digest, quota, read, write
from reading import profiles
import numpy as np

if __name__ == "__main__":
    print(quota())
    rows = load()
    ledger = read(ROOT/"aux.json")
    if not ledger["complete"] or ledger["ledger"] != digest(ROOT/"ledger.json"):
        raise RuntimeError("Incomplete evidence")
    result = dict(code=code(), provenance=digest(ROOT/"aux.json"), cases={})
    for split in ("ibl", "allen"):
        probe = read(ROOT/"runs/depth1"/f"replay_{split}.json")
        match = [r for r in rows if r["source"] == probe["source"] and r["unit"] == probe["unit"]]
        r, = match
        file = ROOT/"aux"/(r["key"]+".npz")
        if digest(file) != ledger["states"][r["key"]]["sha256"]:
            raise RuntimeError("Evidence changed")
        with np.load(file, allow_pickle=False) as f:
            summaries = [profiles(f["aux"][:i].astype("f"), f["counts"][:i]) for i in range(1,5)]
        result["cases"][probe["unit"]] = summaries
        print(split, probe["unit"], summaries[-1]["icaBlocks"], summaries[-1]["eventCount"])
    write(ROOT/"runs/depth1"/"evidence.json", result)
