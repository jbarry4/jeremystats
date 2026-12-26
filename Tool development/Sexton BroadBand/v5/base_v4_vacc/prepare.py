"""Stream approved memory-mapped windows into compact per-probe tokens on VACC."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import signal

import numpy as np

from features import GROUP, BLOCKS, SAMPLES, stream_blocks
from io4 import atomic, code, digest, quota, read, write
from policy import PIN, catalog, reject, frozen

ROOT = Path(os.environ.get("SEXTON3_ROOT", ".")).resolve()
OUT = Path(os.environ.get("SEXTON4_ROOT", ".")).resolve()
STOP = False


def interrupt(*_):
    global STOP
    STOP = True


def token_id(r, version):
    return hashlib.sha256((r["meta"] + version).encode()).hexdigest()


def extract(args):
    r, version, attempt = args
    src, uid = r["source"], r["unit"]
    folder = ROOT / "shards" / src / uid
    file = OUT / "tokens" / (token_id(r, version) + ".npz")
    try:
        meta = read(folder / "meta.json")
        if digest(folder / "meta.json") != r["meta"] or reject(src, uid, meta, rules):
            raise RuntimeError("Admission changed")
        if any((folder / f).is_symlink() for f in ("rows.npz", "win_lfp.npy", "windows.npz")):
            raise ValueError("Linked signal")
        with np.load(folder / "rows.npz", allow_pickle=False) as z:
            d, bad = z["depth_um"].astype("f"), z["bad"].astype(bool)
            y, sub = z["layer"].astype("i"), z["subfield"].astype("i")
        if not (y >= 0).any() or len(d) < 6 or (~bad).sum() < 4:
            return dict(state="skipped", reason="no layer labels or too few usable rows", attempts=attempt)
        if d.shape != (r["n"],) or y.shape != d.shape or not np.isin(y, np.arange(-1, 16)).all():
            raise ValueError("Unexpected layer schema")
        with np.load(folder / "windows.npz", allow_pickle=False) as z:
            starts = z["start_pack"]
        raw = np.load(folder / "win_lfp.npy", mmap_mode="r", allow_pickle=False)
        if raw.shape != (r["nwin"], len(d), SAMPLES) or raw.dtype != np.int16 or len(starts) != len(raw):
            raise ValueError("Unexpected window schema")
        # Chronological, distinct intervals from the already awake-selected v3 store.
        indices, last = [], -SAMPLES
        for i in np.argsort(starts):
            if starts[i] >= last + SAMPLES:
                indices.append(int(i))
                last = int(starts[i])
            if len(indices) == GROUP * BLOCKS:
                break
        n = len(indices) // GROUP * GROUP
        if not n:
            return dict(state="skipped", reason="too few nonoverlapping windows", attempts=attempt)
        indices = indices[:n]
        windows = (raw[i].astype("f") * 0.25 for i in indices)
        x = np.stack(list(stream_blocks(windows, d, bad, r["nyquist"])))
        with atomic(file) as f:
            np.savez_compressed(f, x=x.astype("e"), depth=d, y=y, sub=sub, bad=bad, indices=indices)
        return dict(state="done", sha256=digest(file), file=file.name, bytes=file.stat().st_size,
                    blocks=len(x), attempts=attempt, crossing=bool(4 in y and 8 in y))
    except Exception as exc:
        return dict(state="error", error=repr(exc), attempts=attempt)


def initialize():
    global rules
    rules = frozen()


def main():
    print("Group usage", quota())
    manifest = read(OUT / "inventory.json")
    rows, skipped = catalog(ROOT)
    if manifest["policy"] != PIN or manifest["rows"] != rows or manifest["skipped"] != skipped:
        raise RuntimeError("Inventory changed")
    files = code()
    version = hashlib.sha256(json.dumps({k: v for k, v in files.items()
                               if k.endswith(("prepare.py", "policy.py", "features.py"))},
                               sort_keys=True).encode()).hexdigest()
    ledger = OUT / "ledger.json"
    old = read(ledger) if ledger.exists() else {}
    states = old.get("states", {}) if old.get("version") == version else {}
    todo = []
    for r in rows:
        key = token_id(r, version)
        record = states.get(key, {})
        if record.get("state") == "done":
            file = OUT / "tokens" / record["file"]
            if file.exists() and digest(file) == record["sha256"]:
                continue
        todo.append((r, version, record.get("attempts", 0) + 1))
    run = dict(inventory=digest(OUT / "inventory.json"), version=version, code=files,
               config=dict(group=GROUP, blocks=BLOCKS), states=states, complete=False)
    write(ledger, run)
    signal.signal(signal.SIGUSR1, interrupt)
    signal.signal(signal.SIGTERM, interrupt)
    n = int(os.environ.get("SLURM_CPUS_PER_TASK", 1))
    with ProcessPoolExecutor(n, mp_context=multiprocessing.get_context("fork"), initializer=initialize) as pool:
        for i in range(0, len(todo), 8*n):
            if STOP:
                print("Stopping at batch boundary")
                break
            quota()
            batch = todo[i:i+8*n]
            for (r, _, _), entry in zip(batch, pool.map(extract, batch)):
                states[token_id(r, version)] = entry
                if entry["state"] == "error":
                    print(r["source"], r["unit"], entry["error"])
            write(ledger, run)
            print(i+len(batch), "of", len(todo), Counter(v["state"] for v in states.values()))
    if STOP or len(states) != len(rows) or any(v["state"] == "error" for v in states.values()):
        raise SystemExit(1)
    run["complete"] = True
    write(ledger, run)
    print("Token bytes", sum(v.get("bytes", 0) for v in states.values()))


if __name__ == "__main__":
    main()
