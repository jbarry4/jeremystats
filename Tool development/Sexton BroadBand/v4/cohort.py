"""Verify adjudication again at the token boundary. Split by mouse before fitting."""
from collections import Counter
import os
from pathlib import Path
import hashlib

import numpy as np

from policy import IBL, ALLEN, PIN, MAIN, catalog
from io4 import digest, read
from prepare import token_id

ROOT = Path(os.environ.get("SEXTON4_ROOT", ".")).resolve()
SRC = Path(os.environ.get("SEXTON3_ROOT", ".")).resolve()


def load():
    inv = read(ROOT / "inventory.json")
    ledger = read(ROOT / "ledger.json")
    if not ledger["complete"] or inv["policy"] != PIN or digest(ROOT / "inventory.json") != ledger["inventory"]:
        raise RuntimeError("Incomplete or changed cohort")
    if inv["rows"] != catalog(SRC)[0]:
        raise RuntimeError("Current store or policy changed")
    result = []
    for row in inv["rows"]:
        k = token_id(row, ledger["version"])
        rec = ledger["states"][k]
        if rec["state"] == "skipped":
            continue
        file = ROOT / "tokens" / (k + ".npz")
        if rec["state"] != "done" or file.is_symlink() or digest(file) != rec["sha256"]:
            raise RuntimeError("Invalid cached token")
        with np.load(file, allow_pickle=False) as f:
            result.append(dict(row, key=k, depth=f["depth"], x=f["x"].astype("f"),
                               bad=f["bad"], y=f["y"], sub=f["sub"], crossing=rec["crossing"]))
    print("Admitted", Counter(r["source"] for r in result))
    return result


def split(rows, name):
    if name not in ("ibl", "allen", "f0", "f1", "f2", "f3", "f4"):
        raise ValueError("Only development splits are implemented")
    group = {"ibl": IBL, "allen": ALLEN}.get(name)
    def held(r):
        return r["source"] in group if group else r["fold"] == int(name[1])
    def calibrate(r):
        h = hashlib.sha256(("cal-v4|" + r["mouse"]).encode()).digest()
        return int.from_bytes(h[:4], "big") % 10 == 0
    fit = [r for r in rows if not held(r) and not calibrate(r)]
    cal = [r for r in rows if not held(r) and calibrate(r) and r["tier"] != "D"]
    dev = [r for r in rows if held(r) and r["source"] in MAIN and r["crossing"]]
    # Multiple views must remain together even across source aliases.
    for field in ("mouse", "digest", "unit"):
        a, b, c = ({r[field] for r in part} for part in (fit, cal, [r for r in rows if held(r)]))
        if a & b or b & c or a & c:
            raise RuntimeError(f"Split crosses {field}")
    if not fit or not cal or not dev:
        raise RuntimeError("Empty partition")
    return fit, cal, dev


ARMS = ("depth1", "gamma", "events", "both", "weak", "joint")


def experiment(rows, arm):
    """Only join run-local feature arrays after checking the current admission policy."""
    if arm in ("depth1", "align","landmark"):
        return rows
    if arm == "span":
        from span import extend
        return extend(rows)
    if arm == "spikes":
        from fastcheck import join
        return join(rows)
    if arm in ("terrain","mixed","transfer","rankfield"):
        from expanded import join
        return join(rows,arm)
    if arm in ("shape","revisit"):
        from later import rows_later
        from spectra import EXTRA
        new=rows_later(rows,extra=arm=="shape")
        original=[dict(r,x=np.pad(r["x"],((0,0),(0,0),(0,EXTRA)))) for r in rows] if arm=="shape" else rows
        # The last feature is a measured/not-measured flag. Hide all randomly placed
        # spans from training, calibration and model selection.
        return original+[r for r in new if not r["random"]]
    if arm not in ARMS:
        raise ValueError(arm)
    from augment import candidates
    aux = read(ROOT/"aux.json")
    if (not aux["complete"] or aux["rows"] != candidates() or aux["policy"] != PIN
            or aux["ledger"] != digest(ROOT/"ledger.json")):
        raise RuntimeError("Incomplete or changed auxiliary cohort")
    original = {r["key"]: r for r in rows}
    result = []
    for r in aux["rows"]:
        weak = r["tier"] == "D"
        rec = aux["states"][r["key"]]
        if weak and (arm not in ("weak", "joint") or rec["state"] == "skipped"):
            continue
        f = ROOT/"aux"/(r["key"]+".npz")
        if rec["state"]!="done" or f.is_symlink() or digest(f)!=rec["sha256"]:
            raise RuntimeError("Unverified auxiliary evidence")
        with np.load(f, allow_pickle=False) as z:
            if weak:
                r = dict(r, depth=z["depth"], x=z["x"].astype("f"), bad=z["bad"],
                         y=z["y"], sub=z["sub"], crossing=False)
            else:
                r = original[r["key"]].copy()
            if arm != "weak":
                a = z["aux"].astype("f")
                if arm == "gamma":
                    a[:, :, 6:] = 0
                if arm == "events":
                    a[:, :, :6] = 0
                r["x"] = np.concatenate([r["x"], a], -1)
            result.append(r)
    print(arm, Counter(r["source"] for r in result))
    return result
