# -*- coding: utf-8 -*-
"""Tokens from other windows of the same records: the next windows in time, or windows chosen by brain state.

    python retoken5.py --mode next  [--workers 16] [--limit N] [--skip-vc]
    python retoken5.py --mode state [--per 24] [--workers 16] [--limit N]
    python retoken5.py --mode next --check 3      # rebuild each token's own windows, compare, write nothing

Why: every v4 token averages the first 48 non-overlapping windows (98 s) of its v3 shard, whatever the
animal was doing; the shards hold about 160 windows.
  next   the 48 windows after the token's own (same chronological, non-overlapping rule as v4 prepare.py),
         then the 48 after those: sets 2 and 3, each cut to whole blocks of 12 windows.
  state  among all non-overlapping windows, the 24 (--per) with the highest theta/delta (v3 windows.npz
         theta_delta) and the 24 with the lowest; theta blocks first, then quiet blocks, each in time order. The
         token then mixes the two states in the same proportion in every lab. --per 72 uses 144 windows
         (stored as state72).
Visual Coding raw records read from lfp_band.dat are read again from the public file in the right channel
order (vcfix5.py: same reader, resample, notch and int16 scale); every other record uses its v3 shard windows.
Same features as v4 (features.stream_blocks). Depth, labels and bad flags are the v4 token's own.
Writes SEXTON5_ROOT/retoken/<mode>/tokens/<key>.npz and ledger.json (code and cohort digests, one state per
record). train5.py --more (next) and --retoken state read them after checking digests.
"""
import argparse
from concurrent.futures import ProcessPoolExecutor
import multiprocessing
import os
import signal as sig
import time

import numpy as np

import v5path
from v5path import OUT, HERE
from cohort import load, SRC, ROOT as V4ROOT
from features import SAMPLES, GROUP, BLOCKS, stream_blocks
from io4 import atomic, digest, quota, read, write
import vcfix5
from vcfix5 import col_of, prep, PAD, NCH, FS_SRC, cfg

STOP = False


def interrupt(*_):
    global STOP
    STOP = True


def shard(r):
    return SRC / "shards" / r["source"] / r["unit"]


def is_raw_vc(r):
    if r["source"] != "allen_vc_raw":
        return False
    return read(shard(r) / "meta.json")["provenance"].get("lfp_url", "").endswith("lfp_band.dat")


def chronological(starts):
    """v4 prepare.py's rule without its cap: windows in time order, each starting at least one window after the
    previous one kept."""
    out, last = [], -SAMPLES
    for i in np.argsort(starts, kind="stable"):
        if starts[i] >= last + SAMPLES:
            out.append(int(i))
            last = int(starts[i])
    return out


def whole(idx):
    return list(idx[:len(idx) // GROUP * GROUP])


def http_windows(r, idx):
    """vcfix5.windows_for with the window indices given: right channel order, v3's resample, notch and scale."""
    folder = shard(r)
    meta = read(folder / "meta.json")
    url = meta["provenance"]["lfp_url"]
    bitv = float(meta["provenance"].get("bit_volts", 0.195e-6))
    cols = [col_of(np.asarray(s["cols"], int)).tolist() for s in meta["spec"]["rows"]]
    with np.load(folder / "windows.npz", allow_pickle=False) as z:
        t_src = z["t_source_s"].astype(np.float64)
    f = vcfix5.HttpFile(url, block=1 << 22)
    n_src = f.size // (2 * NCH)
    out = np.empty((len(idx), len(cols), SAMPLES), np.int16)
    for j, i in enumerate(idx):
        s = int(round(t_src[i] * FS_SRC))
        a, b = s - 2 * PAD, s + 2 * (SAMPLES + PAD)
        a0, b0 = max(a, 0), min(b, n_src)
        raw = np.frombuffer(f.read_range(a0 * 2 * NCH, b0 * 2 * NCH), "<i2").reshape(-1, NCH).astype(np.float32)
        if a0 > a or b0 < b:
            raw = np.pad(raw, ((a0 - a, b - b0), (0, 0)), mode="edge")
        X = np.stack([raw[:, c].mean(axis=1) for c in cols], 0) * np.float32(bitv)
        Y = prep.notch_mains(prep.to_fs(X, FS_SRC, cfg.FS), cfg.FS)[:, PAD:PAD + SAMPLES]
        if Y.shape[1] != SAMPLES:
            raise ValueError("short window")
        out[j] = np.clip(np.rint(Y / cfg.LFP_SCALE), -32767, 32767).astype(np.int16)
    return out


def windows(r, idx, raw_vc):
    if raw_vc:
        return http_windows(r, idx)
    w = np.load(shard(r) / "win_lfp.npy", mmap_mode="r", allow_pickle=False)
    return np.stack([np.asarray(w[i]) for i in idx])


def tokens(r, W):
    """v4's features of every whole block of 12 windows. features.stream_blocks stops after 4 blocks (98.304 s,
    v4's cap), so the windows go to it 48 at a time; each block is computed from its own 12 windows only, so
    this equals one uncapped stream. (Until 2026-12-24 12:30 the windows went in one call, and --per 72 kept only
    its first 48 windows, all of them theta: that build is kept as retoken/state72_capped.)"""
    with np.load(shard(r) / "rows.npz", allow_pickle=False) as z:
        d, bad = z["depth_um"].astype("f"), z["bad"].astype(bool)
    step, out = BLOCKS * GROUP, []
    for k in range(0, len(W), step):
        out.extend(stream_blocks((w.astype("f") * 0.25 for w in W[k:k + step]), d, bad, r["nyquist"]))
    if len(out) != len(W) // GROUP:
        raise RuntimeError("expected %d blocks, got %d" % (len(W) // GROUP, len(out)))
    return np.stack(out)


def plan(r, mode, per=24):
    with np.load(shard(r) / "windows.npz", allow_pickle=False) as z:
        starts, td = np.asarray(z["start_pack"]), np.asarray(z["theta_delta"], float)
    with np.load(V4ROOT / "tokens" / (r["key"] + ".npz"), allow_pickle=False) as z:
        own = [int(i) for i in z["indices"]]
    order = chronological(starts)
    if order[:len(own)] != own:
        raise RuntimeError("the v4 window rule did not reproduce the token's windows")
    if mode == "own":
        return dict(own=own)
    if mode == "next":
        rest = order[len(own):]
        sets = {}
        for k, part in ((2, rest[:48]), (3, rest[48:96])):
            part = whole(part)
            if part:
                sets[k] = part
        return sets
    # state: highest and lowest theta/delta among the non-overlapping windows, 24 each (fewer if short)
    ok = [i for i in order if np.isfinite(td[i])]
    half = min(per, len(ok) // 2) // GROUP * GROUP
    if half < GROUP:
        raise RuntimeError("too few windows with a theta/delta value")
    ranked = sorted(ok, key=lambda i: td[i])
    quiet, theta = sorted(ranked[:half], key=lambda i: starts[i]), sorted(ranked[-half:], key=lambda i: starts[i])
    return dict(state=theta + quiet, theta_windows=len(theta), td_theta=float(np.median(td[theta])),
                td_quiet=float(np.median(td[quiet])))


def build(args):
    r, mode, dest, check, per = args
    try:
        t = time.time()
        raw_vc = is_raw_vc(r)
        p = plan(r, "own" if check else mode, per)
        if check:
            x = tokens(r, windows(r, p["own"], raw_vc))
            ref = (vcfix5.DEST / "tokens" / (r["key"] + ".npz")) if raw_vc else (V4ROOT / "tokens" / (r["key"] + ".npz"))
            with np.load(ref, allow_pickle=False) as z:
                old = z["x"].astype(np.float64)
            return dict(state="checked", unit=r["unit"], source=r["source"], raw_vc=raw_vc,
                        corr=float(np.corrcoef(old.ravel(), x.astype(np.float64).ravel())[0, 1]),
                        max_abs=float(np.max(np.abs(old - x))), seconds=round(time.time() - t, 1))
        out = {}
        if mode == "next":
            for k, idx in p.items():
                out["x%d" % k] = tokens(r, windows(r, idx, raw_vc)).astype("e")
                out["idx%d" % k] = np.asarray(idx, int)
            if not out:
                return dict(state="skipped", reason="no windows after the token's own", unit=r["unit"])
        else:
            out["x"] = tokens(r, windows(r, p["state"], raw_vc)).astype("e")
            out["idx"] = np.asarray(p["state"], int)
            out["theta_windows"] = np.asarray(p["theta_windows"])
        f = dest / "tokens" / (r["key"] + ".npz")
        with atomic(f) as fh:
            np.savez_compressed(fh, **out)
        res = dict(state="done", unit=r["unit"], source=r["source"], raw_vc=raw_vc, file=f.name, sha256=digest(f),
                   seconds=round(time.time() - t, 1))
        if mode == "next":
            res["sets"] = sorted(int(k[1:]) for k in out if k.startswith("x"))
            res["blocks"] = {k: int(v.shape[0]) for k, v in out.items() if k.startswith("x")}
        else:
            res.update(td_theta=p["td_theta"], td_quiet=p["td_quiet"], blocks=int(out["x"].shape[0]))
        return res
    except Exception as exc:
        return dict(state="error", unit=r["unit"], source=r["source"], error=repr(exc))


def state_cat(x, theta_windows):
    """A state token (theta blocks, then quiet blocks) as blocks of [theta values | quiet values | bad flag]:
    169 columns. Pairs (theta block k, quiet block k), then (k, k + 1): with two blocks of each state 00, 11,
    01, 10. Every block of a state appears equally often, so the mean over blocks is [mean theta | mean quiet],
    and each single-block training view holds one block of each state."""
    nt = max(1, int(theta_windows) // GROUP)
    th, qu = x[:nt], x[nt:]
    if not len(qu):
        raise RuntimeError("state token without quiet blocks")
    m = max(len(th), len(qu))
    pairs = []
    for i, j in [(k, k) for k in range(m)] + [(k, k + 1) for k in range(m)]:
        p = (i % len(th), j % len(qu))
        if p not in pairs:
            pairs.append(p)
    return np.stack([np.concatenate([th[i][:, :-1], qu[j][:, :-1], th[i][:, -1:]], -1) for i, j in pairs])


def apply_retoken(rows, mode):
    """train5 --retoken state|statecat / --more: tokens from retoken5's store in place of (state, statecat) or
    added to (next) each record's own. Every token read is checked against the ledger's digest and the record's
    row count; records without one (left out, skipped or failed) keep their own token (statecat: none may), and
    the counts are returned by source. "statetheta72" and "statequiet72" read the state72 build and keep only its
    theta or only its quiet blocks (one state, 72 windows), to compare the states."""
    cat = mode.startswith("statecat")
    if cat:
        mode = mode.replace("statecat", "state")
    only = next((s for s in ("theta", "quiet") if mode.startswith("state" + s)), None)
    if only:
        mode = mode.replace("state" + only, "state")
    dest = OUT / "retoken" / mode
    led = read(dest / "ledger.json")
    if not led.get("complete"):
        raise RuntimeError("The %s re-token is incomplete" % mode)
    if led["cohort"] != digest(V4ROOT / "ledger.json"):
        raise RuntimeError("The v4 cohort changed after the %s re-token" % mode)
    states = led["states"]
    out, counts = [], {}
    for r in rows:
        s = states.get(r["key"])
        tag = "own"
        if s is not None and s.get("state") == "done":
            f = dest / "tokens" / s["file"]
            if f.is_symlink() or digest(f) != s["sha256"]:
                raise RuntimeError("Unverified %s token for %s" % (mode, r["unit"]))
            with np.load(f, allow_pickle=False) as z:
                if mode.startswith("state"):
                    x = z["x"].astype("f")
                    tw = int(z["theta_windows"])
                    if x.shape[1:] != r["x"].shape[1:]:
                        raise RuntimeError("State token does not match its record " + r["unit"])
                    if len(x) != 2 * tw // GROUP:
                        raise RuntimeError("State token of %s holds %d blocks for %d theta windows (a capped "
                                           "build?)" % (r["unit"], len(x), tw))
                    if cat:
                        x = state_cat(x, tw)
                    elif only:
                        x = x[:tw // GROUP] if only == "theta" else x[tw // GROUP:]
                    elif len(x) > 4:
                        # v4's pack shows blocks 0 to 3 as the single-block training views: alternate the states
                        # (theta 0, quiet 0, theta 1, quiet 1, ...) so that those views stay half and half
                        nt = tw // GROUP
                        th, qu = x[:nt], x[nt:]
                        x = np.stack([b for k in range(max(len(th), len(qu)))
                                      for b in ([th[k]] if k < len(th) else []) + ([qu[k]] if k < len(qu) else [])])
                    r = dict(r, x=x)
                    tag = "statecat" if cat else ("state" + (only or ""))
                else:
                    sets = [np.asarray(r["x"], "f")] + [z[k].astype("f") for k in ("x2", "x3") if k in z.files]
                    if any(s_.shape[1:] != sets[0].shape[1:] for s_ in sets):
                        raise RuntimeError("Next-window token does not match its record " + r["unit"])
                    # interleave so that the first blocks come from different sets (single-block training views)
                    blocks = [s_[b] for b in range(max(len(s_) for s_ in sets)) for s_ in sets if b < len(s_)]
                    r = dict(r, x=np.stack(blocks))
                    tag = "sets%d" % len(sets)
        if cat and tag == "own":
            raise RuntimeError("statecat needs a state token for every record; missing for " + r["unit"])
        counts.setdefault(r["source"], {}).setdefault(tag, 0)
        counts[r["source"]][tag] += 1
        out.append(r)
    return out, counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("next", "state"), required=True)
    ap.add_argument("--workers", type=int, default=int(os.environ.get("SLURM_CPUS_PER_TASK", 4)) * 2)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--check", type=int, default=0, help="records per source rebuilt from their own windows")
    ap.add_argument("--skip-vc", action="store_true", help="leave Visual Coding raw (public-file reads) out")
    ap.add_argument("--per", type=int, default=24, help="state mode: windows per state (multiple of 12)")
    a = ap.parse_args()
    print("Group usage", quota(), flush=True)
    rows = load()
    if a.per % GROUP or a.per < GROUP:
        ap.error("--per must be a multiple of 12")
    dest = OUT / "retoken" / (a.mode if a.mode == "next" or a.per == 24 else "state%d" % a.per)
    ctx = multiprocessing.get_context("fork")
    if a.check:
        pick, seen = [], {}
        for r in rows:
            if seen.get(r["source"], 0) < a.check:
                pick.append(r)
                seen[r["source"]] = seen.get(r["source"], 0) + 1
        with ProcessPoolExecutor(min(a.workers, len(pick)), mp_context=ctx) as pool:
            for res in pool.map(build, [(r, a.mode, dest, True, a.per) for r in pick]):
                print(res, flush=True)
        return
    if a.skip_vc:
        rows = [r for r in rows if r["source"] != "allen_vc_raw"]
    ledger_file = dest / "ledger.json"
    code = {p.name: digest(p) for p in (HERE / "retoken5.py", HERE / "vcfix5.py", HERE / "vcraw_chan5.py")}
    led = read(ledger_file) if ledger_file.exists() else {}
    if led.get("code") != code or led.get("cohort") != digest(V4ROOT / "ledger.json"):
        led = {}
    states = led.get("states", {})
    todo = []
    for r in rows[:a.limit or None]:
        s = states.get(r["key"], {})
        if s.get("state") == "skipped" or (s.get("state") == "done" and (dest / "tokens" / s["file"]).exists()
                                           and digest(dest / "tokens" / s["file"]) == s["sha256"]):
            continue
        todo.append((r, a.mode, dest, False, a.per))
    run = dict(code=code, mode=a.mode, per=a.per, cohort=digest(V4ROOT / "ledger.json"), skip_vc=a.skip_vc, states=states,
               complete=False)
    write(ledger_file, run)
    sig.signal(sig.SIGUSR1, interrupt)
    sig.signal(sig.SIGTERM, interrupt)
    t0 = time.time()
    with ProcessPoolExecutor(a.workers, mp_context=ctx) as pool:
        step = a.workers * 4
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
    n_ok = sum(states.get(k, {}).get("state") in ("done", "skipped") for k in keys)
    run["complete"] = (not STOP) and n_ok == len(rows) and not a.limit
    write(ledger_file, run)
    by = {}
    for v in states.values():
        by.setdefault(v.get("source", "?"), {}).setdefault(v.get("state"), 0)
        by[v.get("source", "?")][v.get("state")] += 1
    print("States by source", by)
    print("Complete", run["complete"], "usage", quota(), flush=True)


if __name__ == "__main__":
    main()
