# -*- coding: utf-8 -*-
"""Training copies of every record with the contacts' gains spread and white noise added, for robustness.

    python augtok5.py [--copies 2] [--smax 0.6] [--fmax 6] [--workers 16] [--limit N]

Why (2026-12-24, /loop tick 7): perturb5.py showed, on public probes, that v5 (pns) is sensitive to a spread of
per-contact gains (log-normal sigma 0.6: layers within one contact 7 to 10 points lower in every protocol, the
upper blade called CA3 or other on 17 to 23% of its contacts) and to white noise (10x the probe's 150-600 Hz RMS:
1 to 5 points), and hardly at all to crosstalk, a 3 Hz high-pass, sign inversion or unflagged dead contacts.
A new lab's probes may differ from the training labs' in exactly these ways.

For every record, its own 48 windows (the v4 token's; Visual Coding raw from vcfix5's right-order windows) are
changed `--copies` times, each copy with its own draw (seeded by the record key): gains log-normal with sigma
uniform in [0, smax] per contact, and white noise at f times the median 150-600 Hz RMS of the probe's good
contacts, f uniform in [0, fmax]. v4's features are computed again (retoken5.tokens). Depth, labels and bad flags
are the record's own. train5.py --augtok reads them as extra training copies (training only, never calibration
or evaluation).

Writes SEXTON5_ROOT/augtok/tokens/<key>.npz (x1..xK float16, sigma, noise) and ledger.json.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import multiprocessing
import os
import signal as sig
import time

import numpy as np
from scipy.signal import butter, sosfiltfilt

import v5path  # noqa: F401
from v5path import OUT, HERE
from cohort import load, ROOT as V4ROOT
from features import FS
from io4 import atomic, digest, quota, read, write
import retoken5 as R
import vcfix5

DEST = OUT / "augtok"
HF = butter(4, 150, "hp", fs=FS, output="sos")
STOP = False
_CACHE = {}


def interrupt(*_):
    global STOP
    STOP = True


def draw(key, k, smax, fmax):
    g = np.random.default_rng(int.from_bytes(hashlib.sha256(f"augtok5|{key}|{k}".encode()).digest()[:8], "little"))
    return g, float(g.uniform(0, smax)), float(g.uniform(0, fmax))


def own_windows(r, vc_states):
    """The record's own 48 windows: Visual Coding raw records read from lfp_band.dat come from vcfix5's
    right-order re-read (the same windows); every other record from its v3 shard."""
    s = vc_states.get(r["key"]) if r["source"] == "allen_vc_raw" else None
    if s is not None:
        if s.get("state") != "done":
            raise RuntimeError("no right-order windows for " + r["unit"])
        return np.load(vcfix5.DEST / "win" / (r["key"] + ".npy"), allow_pickle=False)
    if R.is_raw_vc(r):
        raise RuntimeError("Visual Coding raw record without a right-order re-read: " + r["unit"])
    return R.windows(r, R.plan(r, "own")["own"], False)


def changed(W, bad, g, sigma, f):
    X = W.astype(np.float32)
    good = np.flatnonzero(~bad)
    X = X * np.exp(g.normal(0., sigma, X.shape[1])).astype(np.float32)[None, :, None]
    if f > 0 and len(good):
        rms = np.sqrt((sosfiltfilt(HF, X, axis=-1) ** 2).mean(axis=(0, 2)))
        X = X + g.normal(0., f * float(np.median(rms[good])), X.shape).astype(np.float32)
    return X


def build(args):
    r, copies, smax, fmax, vc_states = args
    try:
        t = time.time()
        W = own_windows(r, vc_states)
        with np.load(R.shard(r) / "rows.npz", allow_pickle=False) as z:
            bad = z["bad"].astype(bool)
        out, sig_, noi = {}, [], []
        for k in range(1, copies + 1):
            g, s, f = draw(r["key"], k, smax, fmax)
            out["x%d" % k] = R.tokens(r, changed(W, bad, g, s, f)).astype("e")
            sig_.append(s)
            noi.append(f)
            if out["x%d" % k].shape != np.asarray(r["x"]).shape:
                raise RuntimeError("copy does not match its record's token shape")
        out["sigma"], out["noise"] = np.asarray(sig_), np.asarray(noi)
        f_ = DEST / "tokens" / (r["key"] + ".npz")
        with atomic(f_) as fh:
            np.savez_compressed(fh, **out)
        return dict(state="done", unit=r["unit"], source=r["source"], file=f_.name, sha256=digest(f_),
                    sigma=sig_, noise=noi, seconds=round(time.time() - t, 1))
    except Exception as exc:  # noqa: BLE001
        return dict(state="error", unit=r["unit"], source=r["source"], error=repr(exc))


def copies_for(fit, k, weight):
    """train5 --augtok k: for every training record, its first k changed copies as extra training records with
    weight `weight` (the record keeps weight 1). Every file is checked against the ledger's digest; a record
    without copies raises (all records must carry them, or the sampling masses would shift)."""
    led = _CACHE.get("ledger")
    if led is None:
        led = _CACHE["ledger"] = read(DEST / "ledger.json")
        if not led.get("complete"):
            raise RuntimeError("The augmented-token build is incomplete")
        if led["cohort"] != digest(V4ROOT / "ledger.json"):
            raise RuntimeError("The v4 cohort changed after the augmented-token build")
        if led["copies"] < k:
            raise RuntimeError("The build holds %d copies, %d asked" % (led["copies"], k))
    extra = []
    for r in fit:
        s = led["states"].get(r["key"])
        if s is None or s.get("state") != "done":
            raise RuntimeError("No augmented copies for " + r["unit"])
        ck = (r["key"], k)
        if ck not in _CACHE:
            f = DEST / "tokens" / s["file"]
            if f.is_symlink() or digest(f) != s["sha256"]:
                raise RuntimeError("Unverified augmented token for " + r["unit"])
            with np.load(f, allow_pickle=False) as z:
                _CACHE[ck] = [z["x%d" % j].astype("f") for j in range(1, k + 1)]
        for x in _CACHE[ck]:
            if x.shape != np.asarray(r["x"]).shape:
                raise RuntimeError("Augmented token does not match its record " + r["unit"])
            extra.append(dict(r, x=x, weight=r.get("weight", 1.) * weight, augmented=True))
    return extra


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--copies", type=int, default=2)
    ap.add_argument("--smax", type=float, default=0.6)
    ap.add_argument("--fmax", type=float, default=6.)
    ap.add_argument("--workers", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 4)))
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    print("Group usage", quota(), flush=True)
    rows = load()
    vled = read(vcfix5.DEST / "ledger.json")
    vc_states = vled["states"]
    ledger_file = DEST / "ledger.json"
    code = {p.name: digest(p) for p in (HERE / "augtok5.py", HERE / "retoken5.py", HERE / "vcfix5.py")}
    led = read(ledger_file) if ledger_file.exists() else {}
    same = (led.get("code") == code and led.get("cohort") == digest(V4ROOT / "ledger.json")
            and led.get("copies") == a.copies and led.get("smax") == a.smax and led.get("fmax") == a.fmax)
    states = led.get("states", {}) if same else {}
    todo = []
    for r in rows[:a.limit or None]:
        s = states.get(r["key"], {})
        if s.get("state") == "done" and (DEST / "tokens" / s["file"]).exists() \
                and digest(DEST / "tokens" / s["file"]) == s["sha256"]:
            continue
        todo.append((r, a.copies, a.smax, a.fmax, vc_states))
    run = dict(code=code, cohort=digest(V4ROOT / "ledger.json"), copies=a.copies, smax=a.smax, fmax=a.fmax,
               vcfix=digest(vcfix5.DEST / "ledger.json"), states=states, complete=False)
    write(ledger_file, run)
    sig.signal(sig.SIGUSR1, interrupt)
    sig.signal(sig.SIGTERM, interrupt)
    t0 = time.time()
    ctx = multiprocessing.get_context("fork")
    with ProcessPoolExecutor(a.workers, mp_context=ctx) as pool:
        step = a.workers * 8
        for i in range(0, len(todo), step):
            if STOP:
                print("Stopping at batch boundary", flush=True)
                break
            quota()  # raises at 895 GB, under the 900 GB stop
            batch = todo[i:i + step]
            for (r, *_), res in zip(batch, pool.map(build, batch)):
                states[r["key"]] = res
                if res["state"] == "error":
                    print(r["source"], r["unit"], res["error"], flush=True)
            write(ledger_file, run)
            done = sum(v.get("state") == "done" for v in states.values())
            print("%d of %d done, %.0f s" % (done, len(rows[:a.limit or None]), time.time() - t0), flush=True)
    keys = {r["key"] for r in rows}
    run["complete"] = (not STOP) and not a.limit and all(states.get(k, {}).get("state") == "done" for k in keys)
    write(ledger_file, run)
    by = {}
    for v in states.values():
        by.setdefault(v.get("source", "?"), {}).setdefault(v.get("state"), 0)
        by[v.get("source", "?")][v.get("state")] += 1
    print("States by source", by)
    print("Complete", run["complete"], "usage", quota(), flush=True)


if __name__ == "__main__":
    main()
