# -*- coding: utf-8 -*-
"""Re-read Allen Visual Coding raw LFP in the right channel order and rebuild its v4 tokens.

    python vcfix5.py --check 2            # identity order on 2 records, compared with v3 and v4
    python vcfix5.py [--workers 16]       # every admitted Visual Coding raw record, right order

Why: the public lfp_band.dat files store each block of 24 probe channels as its 12 even channels and
then its 12 odd channels (vcraw_chan5.py: in every session checked the ten silent columns are 30, 85,
104, 159, 178, 233, 264, 307, 338 and 381, which are the phase 3a reference channels 36, 75, ..., 379
under that order, and nearby contacts correlate only under it). v3 read column c as channel c, so each
row of every Visual Coding raw shard averaged contacts from up to 120 um away and every 240 um of
shank was read as two squeezed copies of itself.

What: for each admitted record of the v4 cohort from allen_vc_raw whose shard was read from the raw
file, the same 48 windows its v4 token used (same source start times, windows.npz t_source_s) are
read again with 1 s of padding, the right columns are averaged per row, v3's resample (2,500 to
1,250 Hz) and mains notch are applied, the window is cut and stored in v3's int16 scale, and v4's
features (features.stream_blocks) make the token. Nothing else changes: depth, labels, bad flags and
window choice are the v4 token's own. Output under SEXTON5_ROOT/vcfix: tokens/<key>.npz,
win/<key>.npy (48 windows, int16) and ledger.json (digests). Records read from an NWB file are kept
as they are (that path maps channels by number).
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import hashlib
import multiprocessing
import os
from pathlib import Path
import signal as sig
import time

import numpy as np

import v5path
from v5path import OUT, HERE
from cohort import load, SRC, ROOT as V4ROOT
from features import SAMPLES, stream_blocks
from io4 import atomic, digest, quota, read, write
from sexton import cfg
from sexton.httpfile import HttpFile
from vcraw_chan5 import col_of


def _v3_prep():
    """v3's own prep.py (resample and notch exactly as the shards were built). The v4 copy of the sexton
    package has no prep.py, so the v3 file is loaded by path as sexton.prep; its only relative import is
    cfg, whose v4 copy is byte-identical to v3's."""
    import importlib.util
    import sys
    path = SRC.parent / "code" / "v3" / "sexton" / "prep.py"
    spec = importlib.util.spec_from_file_location("sexton.prep", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sexton.prep"] = mod
    spec.loader.exec_module(mod)
    return mod


prep = _v3_prep()

NCH = 384
FS_SRC = 2500.0
PAD = 1250  # output samples of padding on each side (1 s at 1,250 Hz)
DEST = OUT / "vcfix"
STOP = False


def interrupt(*_):
    global STOP
    STOP = True


def shard(r):
    return SRC / "shards" / r["source"] / r["unit"]


def windows_for(r, order):
    """The record's v4 windows read again from the raw file: (48, rows, 2560) int16 and window indices."""
    folder = shard(r)
    meta = read(folder / "meta.json")
    url = meta["provenance"]["lfp_url"]
    bitv = float(meta["provenance"].get("bit_volts", 0.195e-6))
    spec_rows = meta["spec"]["rows"]
    with np.load(folder / "rows.npz", allow_pickle=False) as z:
        depth = z["depth_um"].astype("f")
    if len(spec_rows) != len(depth):
        raise ValueError("shard rows and spec rows differ")
    with np.load(folder / "windows.npz", allow_pickle=False) as z:
        t_src = z["t_source_s"].astype(np.float64)
    with np.load(V4ROOT / "tokens" / (r["key"] + ".npz"), allow_pickle=False) as z:
        idx = z["indices"].astype(int)
    if order == "fixed":
        cols = [col_of(np.asarray(s["cols"], int)).tolist() for s in spec_rows]
    else:
        cols = [list(map(int, s["cols"])) for s in spec_rows]
    f = HttpFile(url, block=1 << 22)
    n_src = f.size // (2 * NCH)
    out = np.empty((len(idx), len(spec_rows), SAMPLES), np.int16)
    for j, i in enumerate(idx):
        s = int(round(t_src[i] * FS_SRC))
        a, b = s - 2 * PAD, s + 2 * (SAMPLES + PAD)
        a0, b0 = max(a, 0), min(b, n_src)
        raw = np.frombuffer(f.read_range(a0 * 2 * NCH, b0 * 2 * NCH), "<i2").reshape(-1, NCH).astype(np.float32)
        if a0 > a or b0 < b:
            raw = np.pad(raw, ((a0 - a, b - b0), (0, 0)), mode="edge")
        X = np.stack([raw[:, c].mean(axis=1) for c in cols], 0) * np.float32(bitv)
        Y = prep.notch_mains(prep.to_fs(X, FS_SRC, cfg.FS), cfg.FS)
        Y = Y[:, PAD:PAD + SAMPLES]
        if Y.shape[1] != SAMPLES:
            raise ValueError("short window")
        out[j] = np.clip(np.rint(Y / cfg.LFP_SCALE), -32767, 32767).astype(np.int16)
    return out, idx, f.n_bytes


def token(r, W):
    folder = shard(r)
    with np.load(folder / "rows.npz", allow_pickle=False) as z:
        d, bad = z["depth_um"].astype("f"), z["bad"].astype(bool)
    x = np.stack(list(stream_blocks((w.astype("f") * 0.25 for w in W), d, bad, r["nyquist"])))
    return x


def build(args):
    r, order = args
    try:
        t = time.time()
        W, idx, nbytes = windows_for(r, order)
        x = token(r, W)
        with np.load(V4ROOT / "tokens" / (r["key"] + ".npz"), allow_pickle=False) as z:
            old = {k: z[k] for k in ("x", "depth", "y", "sub", "bad", "indices")}
        if x.shape != old["x"].shape:
            raise ValueError("token shape %s, v4 %s" % (x.shape, old["x"].shape))
        res = dict(state="done", unit=r["unit"], mouse=r["mouse"], rows=int(W.shape[1]), windows=int(len(W)),
                   mb=round(nbytes / 1e6, 1), seconds=round(time.time() - t, 1))
        if order == "identity":
            # compare with v3's stored windows and v4's token
            v3 = np.load(shard(r) / "win_lfp.npy", mmap_mode="r", allow_pickle=False)
            ref = np.stack([np.asarray(v3[i], np.float64) for i in idx])
            new = W.astype(np.float64)
            res["v3_window_corr"] = float(np.corrcoef(ref.ravel(), new.ravel())[0, 1])
            res["v3_window_rel_rms"] = float(np.sqrt(np.mean((ref - new) ** 2) / np.mean(ref ** 2)))
            ox = old["x"].astype(np.float64)
            res["v4_token_corr"] = float(np.corrcoef(ox.ravel(), x.astype(np.float64).ravel())[0, 1])
            res["v4_token_mad"] = float(np.median(np.abs(ox - x)))
            res["v4_token_max"] = float(np.max(np.abs(ox - x)))
            return res
        ox = old["x"].astype(np.float64)
        res["changed_token_corr"] = float(np.corrcoef(ox.ravel(), x.astype(np.float64).ravel())[0, 1])
        tfile = DEST / "tokens" / (r["key"] + ".npz")
        with atomic(tfile) as fh:
            np.savez_compressed(fh, x=x.astype("e"), depth=old["depth"], y=old["y"], sub=old["sub"],
                                bad=old["bad"], indices=old["indices"])
        wfile = DEST / "win" / (r["key"] + ".npy")
        with atomic(wfile) as fh:
            np.save(fh, W)
        res.update(sha256=digest(tfile), file=tfile.name, win_sha256=digest(wfile))
        return res
    except Exception as exc:
        return dict(state="error", unit=r["unit"], error=repr(exc))


def apply_fix(rows):
    """train5 --vcfix: the right-order tokens in place of the v4 ones for Visual Coding raw records.

    Call on the v4 cohort rows before any label frame is applied. Every swapped token is checked
    against the ledger's digest, and its depth, labels and bad flags against the v4 record."""
    led = read(DEST / "ledger.json")
    if not led.get("complete"):
        raise RuntimeError("The Visual Coding raw re-read is incomplete")
    if led["cohort"] != digest(V4ROOT / "ledger.json"):
        raise RuntimeError("The v4 cohort changed after the re-read")
    states = led["states"]
    out, n = [], 0
    for r in rows:
        s = states.get(r["key"]) if r["source"] == "allen_vc_raw" else None
        if s is not None:
            f = DEST / "tokens" / s["file"]
            if s.get("state") != "done" or f.is_symlink() or digest(f) != s["sha256"]:
                raise RuntimeError("Unverified re-read token for " + r["unit"])
            with np.load(f, allow_pickle=False) as z:
                same = all(np.array_equal(z[k], r[k]) for k in ("depth", "y", "sub", "bad"))
                if not same or z["x"].shape != r["x"].shape:
                    raise RuntimeError("Re-read token does not match its record " + r["unit"])
                r = dict(r, x=z["x"].astype("f"))
            n += 1
        out.append(r)
    return out, n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", type=int, default=0, help="identity order on this many records, compared only")
    ap.add_argument("--workers", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 4)) * 2)
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args()
    print("Group usage", quota(), flush=True)
    rows = [r for r in load() if r["source"] == "allen_vc_raw"]
    raw = []
    for r in rows:
        url = read(shard(r) / "meta.json")["provenance"].get("lfp_url", "")
        (raw if url.endswith("lfp_band.dat") else []).append(r)
    print("Visual Coding raw records", len(rows), "read from lfp_band.dat", len(raw), flush=True)
    if a.check:
        with ProcessPoolExecutor(min(a.workers, a.check), mp_context=multiprocessing.get_context("fork")) as pool:
            for res in pool.map(build, [(r, "identity") for r in raw[:a.check]]):
                print(res, flush=True)
        return
    ledger_file = DEST / "ledger.json"
    code = {p.name: digest(p) for p in (HERE / "vcfix5.py", HERE / "vcraw_chan5.py")}
    led = read(ledger_file) if ledger_file.exists() else {}
    if led.get("code") != code:
        led = {}
    states = led.get("states", {})
    todo = []
    for r in raw[:a.limit or None]:
        s = states.get(r["key"], {})
        if s.get("state") == "done" and (DEST / "tokens" / s["file"]).exists() \
                and digest(DEST / "tokens" / s["file"]) == s["sha256"]:
            continue
        todo.append((r, "fixed"))
    raw_keys = {r["key"] for r in raw}
    run = dict(code=code, order="24-block: column 24b+k holds channel 24b+2k (k<12), 24b+12+k holds 24b+2k+1",
               cohort=digest(V4ROOT / "ledger.json"), states=states, complete=False,
               kept_nwb=[r["key"] for r in rows if r["key"] not in raw_keys])
    write(ledger_file, run)
    sig.signal(sig.SIGUSR1, interrupt)
    sig.signal(sig.SIGTERM, interrupt)
    t0 = time.time()
    with ProcessPoolExecutor(a.workers, mp_context=multiprocessing.get_context("fork")) as pool:
        for i in range(0, len(todo), a.workers):
            if STOP:
                print("Stopping at batch boundary", flush=True)
                break
            quota()
            batch = todo[i:i + a.workers]
            for (r, _), res in zip(batch, pool.map(build, batch)):
                states[r["key"]] = res
                if res["state"] == "error":
                    print(r["unit"], res["error"], flush=True)
            write(ledger_file, run)
            done = sum(v.get("state") == "done" for v in states.values())
            print("%d of %d done, %.0f s" % (done, len(raw[:a.limit or None]), time.time() - t0), flush=True)
    n_ok = sum(states.get(k, {}).get("state") == "done" for k in raw_keys)
    run["complete"] = (not STOP) and n_ok == len(raw) and not a.limit
    write(ledger_file, run)
    corr = [v["changed_token_corr"] for v in states.values() if v.get("state") == "done"]
    if corr:
        print("Token correlation, new against v4: median %.3f, 10th percentile %.3f" % (np.median(corr), np.percentile(corr, 10)))
    print("Complete", run["complete"], "usage", quota(), flush=True)


if __name__ == "__main__":
    main()
