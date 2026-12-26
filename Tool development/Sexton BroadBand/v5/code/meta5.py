"""Per-probe facts from each admitted shard's own meta.json, keyed like the v4 tokens.

    python meta5.py            # writes <SEXTON5_ROOT>/bench/meta5.json

Read only: the v4 inventory and ledger, and the v3 shard meta files. No labels, inputs or scores are read.
The fields are the ones each source's ingest wrote into the shard spec (for IBL: the insertion id, the
probe model, and the catalogue's stated position error, 75 um for a resolved alignment, 125 um otherwise).
"""
import json
import math
import os
from pathlib import Path

import v5path
from v5path import OUT
from io4 import read, write
from prepare import token_id

ROOT = Path(os.environ["SEXTON4_ROOT"]).resolve()
SRC = Path(os.environ["SEXTON3_ROOT"]).resolve()
KEEP = ("pid", "probe", "probe_model", "np2", "error_um", "precision", "session", "state", "label_kind",
        "subject", "tier", "pitch_um", "flags")


def clean(v):
    """JSON-safe: NaN and infinities become None."""
    if isinstance(v, float) and not math.isfinite(v):
        return None
    return v


def main():
    inv = read(ROOT / "inventory.json")
    ledger = read(ROOT / "ledger.json")
    out = {}
    for row in inv["rows"]:
        k = token_id(row, ledger["version"])
        rec = ledger["states"].get(k, {})
        if rec.get("state") != "done":
            continue
        meta = json.loads((SRC / "shards" / row["source"] / row["unit"] / "meta.json").read_text())
        spec = meta.get("spec", {})
        out[k] = dict(source=row["source"], unit=row["unit"], mouse=row["mouse"], fold=row["fold"],
                      **{f: clean(spec[f]) for f in KEEP if f in spec})
    (OUT / "bench").mkdir(parents=True, exist_ok=True)
    write(OUT / "bench" / "meta5.json", out)
    print("Wrote", len(out), "probes")


if __name__ == "__main__":
    main()
