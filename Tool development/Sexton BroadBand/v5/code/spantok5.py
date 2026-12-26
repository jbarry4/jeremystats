# -*- coding: utf-8 -*-
"""Training tokens of random shorter spans of every record, with the features computed on the span alone.

    python spantok5.py [--spans 4] [--lmin 700] [--lmax 2200] [--workers 32] [--limit N] [--name spantok]

Why (2026-12-24, /loop tick 7): h3true5.py showed on public probes that v5 collapses when a probe records only a
short span: cut to the 1,260 um of a 64-contact, 20 um probe with its features computed on that span alone, IBL
held out falls from 68 to 36% within one contact (Allen 75 to 58, known lab 82 to 52-58) and labeled CA1 is called
cortex, white matter or alveus on 12 to 61% of its contacts, the pattern of the lab check (49% on the older lab
recordings). v4's features take a common-average reference over the window's good rows and express power
relative to the window's median row, and every training window held the hippocampus with 500 um above and below
it, so the networks only ever saw features of that one window extent.

For every record, `--spans` random spans: length uniform in [lmin, lmax] um (capped at the window), top uniform
over the positions that fit, drawn by a generator seeded with the record key (never from the labels). A span needs
8 good rows. The record's own 48 windows (Visual Coding raw from vcfix5's right-order windows) are cut to the span's
rows and v4's features computed on those rows only (features.stream_blocks, 48 windows at a time).
train5.py --spantok reads them as extra training records (rows, depth, labels and bad flags sliced to the span,
depth restarting at zero); calibration and evaluation rows are untouched.

Writes SEXTON5_ROOT/spantok/tokens/<key>.npz (x1..xK float16, lo, hi row bounds) and ledger.json.

--name (2026-12-24, /loop tick 7, s37): another store (SEXTON5_ROOT/<name>) for other span settings; its spans are
drawn with the store name in the generator's seed, and train5.py --spanstore <name> reads it.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import multiprocessing
import os
import signal as sig
import time

import numpy as np

import v5path  # noqa: F401
from v5path import OUT, HERE
from cohort import load, ROOT as V4ROOT
from features import BLOCKS, GROUP, stream_blocks
from io4 import atomic, digest, quota, read, write
import retoken5 as R
import vcfix5
from augtok5 import own_windows

DEST = OUT / "spantok"
STOP = False
_CACHE = {}


def interrupt(*_):
    global STOP
    STOP = True


def spans_for(key, d, bad, k, lmin, lmax, salt=""):
    """k (lo, hi) row bounds, hi exclusive, drawn from the record key (and the store name) only."""
    seed = f"spantok5|{key}" if not salt else f"spantok5|{salt}|{key}"
    g = np.random.default_rng(int.from_bytes(hashlib.sha256(seed.encode()).digest()[:8], "little"))
    out, tries = [], 0
    total = float(d[-1] - d[0])
    while len(out) < k and tries < 50 * k:
        tries += 1
        L = min(float(g.uniform(lmin, lmax)), total)
        top = d[0] + float(g.uniform(0, total - L))
        lo = int(np.searchsorted(d, top - 1e-3))
        hi = int(np.searchsorted(d, top + L + 1e-3))
        if hi - lo >= 8 and np.count_nonzero(~bad[lo:hi]) >= 8:
            out.append((lo, hi))
    return out


def span_features(W, d, bad, nyquist):
    blocks = []
    step = BLOCKS * GROUP
    for k in range(0, len(W), step):
        blocks.extend(stream_blocks((x.astype("f") * 0.25 for x in W[k:k + step]), d, bad, nyquist))
    return np.stack(blocks)


def build(args):
    r, k, lmin, lmax, vc_states, salt, dest = args
    try:
        t = time.time()
        with np.load(R.shard(r) / "rows.npz", allow_pickle=False) as z:
            d, bad = z["depth_um"].astype("f"), z["bad"].astype(bool)
        d_rec = np.asarray(r["depth"], float)
        if len(d_rec) != len(d) or not np.allclose(d_rec - d_rec[0], d - d[0], atol=1e-3):
            raise RuntimeError("record rows differ from shard rows")
        sp = spans_for(r["key"], d.astype(float), bad, k, lmin, lmax, salt)
        if len(sp) < k:
            return dict(state="skipped", reason="window too short for %d spans" % k, unit=r["unit"],
                        source=r["source"])
        W = own_windows(r, vc_states)
        out = {}
        for j, (lo, hi) in enumerate(sp, 1):
            x = span_features(W[:, lo:hi], d[lo:hi], bad[lo:hi], r["nyquist"])
            if x.shape[1:] != (hi - lo, np.asarray(r["x"]).shape[-1]):
                raise RuntimeError("span token shape")
            out["x%d" % j] = x.astype("e")
        out["lo"] = np.asarray([s[0] for s in sp])
        out["hi"] = np.asarray([s[1] for s in sp])
        f_ = dest / "tokens" / (r["key"] + ".npz")
        with atomic(f_) as fh:
            np.savez_compressed(fh, **out)
        return dict(state="done", unit=r["unit"], source=r["source"], file=f_.name, sha256=digest(f_),
                    spans=[[int(a), int(b)] for a, b in sp], seconds=round(time.time() - t, 1))
    except Exception as exc:  # noqa: BLE001
        return dict(state="error", unit=r["unit"], source=r["source"], error=repr(exc))


ROWS = ("bad", "y", "sub")


def span_records(fit, k, weight, store="spantok"):
    """train5 --spantok k: for every training record, its first k span tokens as extra training records, rows,
    labels and bad flags sliced to the span and depth restarting at zero, weight `weight` each. Every file is
    checked against the ledger's digest. A record whose window was too short for k spans gets copies of its
    own token instead (so every record carries k extra records and the sampling masses stay as they were)."""
    dest = OUT / store
    led = _CACHE.get(("ledger", store))
    if led is None:
        led = _CACHE[("ledger", store)] = read(dest / "ledger.json")
        if not led.get("complete"):
            raise RuntimeError("The span-token build is incomplete")
        if led["cohort"] != digest(V4ROOT / "ledger.json"):
            raise RuntimeError("The v4 cohort changed after the span-token build")
        if led["spans"] < k:
            raise RuntimeError("The build holds %d spans, %d asked" % (led["spans"], k))
    extra, short = [], 0
    for r in fit:
        s = led["states"].get(r["key"])
        if s is None or s.get("state") not in ("done", "skipped"):
            raise RuntimeError("No span tokens for " + r["unit"])
        if s["state"] == "skipped":
            short += 1
            extra.extend(dict(r, weight=r.get("weight", 1.) * weight) for _ in range(k))
            continue
        ck = (store, r["key"], k)
        if ck not in _CACHE:
            f = dest / "tokens" / s["file"]
            if f.is_symlink() or digest(f) != s["sha256"]:
                raise RuntimeError("Unverified span token for " + r["unit"])
            with np.load(f, allow_pickle=False) as z:
                _CACHE[ck] = [(int(z["lo"][j]), int(z["hi"][j]), z["x%d" % (j + 1)].astype("f")) for j in range(k)]
        d = np.asarray(r["depth"])
        for lo, hi, x in _CACHE[ck]:
            if x.shape[1] != hi - lo or x.shape[-1] != np.asarray(r["x"]).shape[-1]:
                raise RuntimeError("Span token does not match its record " + r["unit"])
            q = dict(r, x=x, depth=(d[lo:hi] - d[lo]).astype(d.dtype), weight=r.get("weight", 1.) * weight)
            for f_ in ROWS:
                q[f_] = np.asarray(r[f_])[lo:hi]
            extra.append(q)
    return extra, short


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spans", type=int, default=4)
    ap.add_argument("--lmin", type=float, default=700.)
    ap.add_argument("--lmax", type=float, default=2200.)
    ap.add_argument("--workers", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 4)))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--name", default="spantok", help="store folder under SEXTON5_ROOT")
    a = ap.parse_args()
    global DEST
    DEST = OUT / a.name
    salt = "" if a.name == "spantok" else a.name
    print("Group usage", quota(), flush=True)
    rows = load()
    vc_states = read(vcfix5.DEST / "ledger.json")["states"]
    ledger_file = DEST / "ledger.json"
    code = {p.name: digest(p) for p in (HERE / "spantok5.py", HERE / "augtok5.py", HERE / "retoken5.py",
                                        HERE / "vcfix5.py")}
    led = read(ledger_file) if ledger_file.exists() else {}
    same = (led.get("code") == code and led.get("cohort") == digest(V4ROOT / "ledger.json")
            and led.get("spans") == a.spans and led.get("lmin") == a.lmin and led.get("lmax") == a.lmax
            and led.get("name", "spantok") == a.name)
    states = led.get("states", {}) if same else {}
    todo = []
    for r in rows[:a.limit or None]:
        s = states.get(r["key"], {})
        if s.get("state") == "skipped" or (s.get("state") == "done" and (DEST / "tokens" / s["file"]).exists()
                                           and digest(DEST / "tokens" / s["file"]) == s["sha256"]):
            continue
        todo.append((r, a.spans, a.lmin, a.lmax, vc_states, salt, DEST))
    run = dict(code=code, cohort=digest(V4ROOT / "ledger.json"), spans=a.spans, lmin=a.lmin, lmax=a.lmax, name=a.name,
               vcfix=digest(vcfix5.DEST / "ledger.json"), states=states, complete=False)
    write(ledger_file, run)
    sig.signal(sig.SIGUSR1, interrupt)
    sig.signal(sig.SIGTERM, interrupt)
    t0 = time.time()
    with ProcessPoolExecutor(a.workers, mp_context=multiprocessing.get_context("fork")) as pool:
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
            done = sum(v.get("state") in ("done", "skipped") for v in states.values())
            print("%d of %d done, %.0f s" % (done, len(rows[:a.limit or None]), time.time() - t0), flush=True)
    keys = {r["key"] for r in rows}
    run["complete"] = (not STOP) and not a.limit and all(states.get(k, {}).get("state") in ("done", "skipped")
                                                         for k in keys)
    write(ledger_file, run)
    by = {}
    for v in states.values():
        by.setdefault(v.get("source", "?"), {}).setdefault(v.get("state"), 0)
        by[v.get("source", "?")][v.get("state")] += 1
    print("States by source", by)
    print("Complete", run["complete"], "usage", quota(), flush=True)


if __name__ == "__main__":
    main()
