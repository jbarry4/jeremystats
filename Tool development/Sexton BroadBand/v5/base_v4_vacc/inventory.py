"""Inventory only. No recording is opened by this command."""
from collections import Counter
import os
from pathlib import Path

from io4 import code, quota, write
from policy import PIN, catalog

if __name__ == "__main__":
    print("Quota used", quota())
    rows, skipped = catalog(Path(os.environ["SEXTON3_ROOT"]))
    counts = Counter(r["source"] for r in rows)
    print(counts, skipped)
    for src in sorted(counts):
        print(src, "mice", len({r["mouse"] for r in rows if r["source"] == src}),
              "rows", sorted(Counter(r["n"] for r in rows if r["source"] == src).items())[-6:])
    write(Path(os.environ["SEXTON4_ROOT"]) / "inventory.json",
          dict(rows=rows, skipped=skipped, policy=PIN, code=code()))
