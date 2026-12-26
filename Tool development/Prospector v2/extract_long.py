# -*- coding: utf-8 -*-
"""Prospector v2, step 5d: +-5 s around every event, for the recording-level
transformer on the VACC.

Same recordings, same signal and same event order as extract_raw.py, but
the stretch kept is +-5.5 s around every event, joined where events are
close. It is read in pieces of at most 60 s (with 2 s of margin either side
so the filters settle) and stored at 1 kHz as float16:

  x        [channels x samples]  every kept stretch, end to end
  ev_pos   for each event, the sample of x where it sits (-1: not read)
  stretch  [start sample in x, length, start time] of each stretch

    python extract_long.py    -> out/long/<recording>.npz
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import extract_raw as XR  # noqa: E402

LONG = os.path.join(XR.OUT, "long")
os.makedirs(LONG, exist_ok=True)
HALF_S = 5.5
PIECE_S = 60.0
MARGIN_S = 2.0
PROCESSES = 6
log = XR.log


def stretches(times):
    out = []
    for t in sorted(times):
        a, b = t - HALF_S, t + HALF_S
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def work(task):
    os.chdir(XR.APP)
    from backend import aibeta, braces, continuity, dspca
    if task.get("logs_dir") and not continuity.CACHE_DIR:
        continuity.configure(task["logs_dir"])
    t0 = time.time()
    rec = task["rec"]
    sess = rec["session"]
    times = task.get("times")
    if times is None:
        try:
            report = continuity.check(sess.get("path"))
        except Exception:                                # noqa: BLE001
            report = None
        times = aibeta.true_times(task["entry"], report)
    p = dspca.Params(probe=rec["probe"], spacing=rec.get("spacing"),
                     invert=True, bad=sorted(int(b) for b in (rec["bad"] or [])))
    if p.spacing is None:
        p.spacing = dspca.spacing_for(p.probe)
    spec = p.spec()
    bad = {int(b): "marked" for b in (rec["bad"] or [])}
    chans = rec["channels"]
    pieces, info = [], []
    at = 0
    for a, b in stretches([t for t in times if t is not None]):
        parts = []
        s = a
        while s < b - 1e-9:
            e = min(b, s + PIECE_S)
            got = aibeta._read_matrix(sess, chans, s - MARGIN_S, e + MARGIN_S,
                                      spec, p.lfp_fs)
            if not got:
                parts = None
                break
            clean, _band, anchor, fs = got
            clean = braces.repair(clean, chans, bad)
            i0 = int(round((s - anchor) * fs))
            n = int(round((e - s) * fs))
            # At a recording's start or end the read comes back short: the
            # missing part is zeros (a window there is mostly real signal).
            lo, hi = max(0, i0), min(clean.shape[1], i0 + n)
            piece = np.zeros((clean.shape[0], n), np.float16)
            if hi > lo:
                piece[:, lo - i0:hi - i0] = clean[:, lo:hi]
            parts.append(piece)
            s = e
        if not parts:
            continue
        x = np.concatenate(parts, 1)
        pieces.append(x)
        info.append([at, x.shape[1], a])
        at += x.shape[1]
    x = np.concatenate(pieces, 1) if pieces else np.zeros((len(chans), 0), np.float16)
    pos = np.full(len(times), -1, np.int64)
    for i, t in enumerate(times):
        if t is None:
            continue
        for st, ln, ta in info:
            j = st + int(round((t - ta) * 1000.0))
            if st + 5000 <= j <= st + ln - 5001:
                pos[i] = j
                break
    np.savez(task["path"] + ".part.npz", x=x, ev_pos=pos,
             stretch=np.array(info, np.float64).reshape(-1, 3),
             ev_t=np.array([np.nan if t is None else t for t in times]))
    os.replace(task["path"] + ".part.npz", task["path"])
    return task["label"], len(times), int((pos >= 0).sum()), x.shape[1] / 1000.0, \
        time.time() - t0


def main():
    os.chdir(XR.APP)
    import extract_v2 as E
    log("loading Jarvis")
    from backend import app as A
    from backend import aibeta, retime
    from backend import curation as C
    from backend import toothfairy as tf
    tasks = []
    with open(os.path.join(XR.OUT, "kcnt1_dataset.json"), encoding="utf-8") as fh:
        K = json.load(fh)
    test = {s["gid"] for s in K}
    for s in K:
        rec = XR.vacc_to_netfiles(aibeta.subset_channels(A._tf_open(s["gid"]), "even"), E)
        tasks.append({"label": s["label"], "rec": rec, "times": [r["t"] for r in s["rows"]],
                      "path": os.path.join(LONG, "K_" + E.safe(s["label"]) + ".npz")})
    with open(os.path.join(A.LOGS_DIR, ".cache", "prospector", "dataset.json"),
              encoding="utf-8") as fh:
        pds = json.load(fh)
    for e in pds["entries"]:
        rec = aibeta.subset_channels(A._aibeta_open(e), "even")
        tasks.append({"label": e["label"], "rec": rec, "entry": e, "logs_dir": A.LOGS_DIR,
                      "path": os.path.join(LONG, "P_" + E.safe(e["label"]) + ".npz")})
    bank = {r.get("gid"): r for r in A.BANK.all() if r.get("type") == "pooled"}
    seen = set()
    for s in A.CURATE.all():
        gid = s.get("gid")
        if C.kind_of(s.get("kind")) != "pooled" or gid in test or gid in seen:
            continue
        b = bank.get(gid) or {}
        if str(b.get("mouse")) in XR.EXCLUDE_MICE and \
                str(b.get("project") or "").startswith("KCNT1"):
            continue
        cur = A.CURATE.get(gid, s["kind"])
        ev = cur.get("events") or []
        if not ev:
            continue
        try:
            basis, _f = tf.set_basis(cur, A.BANK, gid, s["kind"])
            if basis == retime.CONCAT:
                continue
            rec = XR.vacc_to_netfiles(aibeta.subset_channels(A._tf_open(gid), "even"), E)
        except Exception:                                # noqa: BLE001
            continue
        seen.add(gid)
        label = str(cur.get("session_label") or cur.get("name"))
        tasks.append({"label": label, "rec": rec,
                      "times": sorted(float(e["start"]) for e in ev),
                      "path": os.path.join(LONG, "U_" + E.safe(label) + "_" + str(gid)[:8] + ".npz")})
    todo = [t for t in tasks if not os.path.exists(t["path"])]
    log("%d recordings, %d to read" % (len(tasks), len(todo)))
    from concurrent.futures import ProcessPoolExecutor, as_completed
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[k] = "1"
    done = 0
    with ProcessPoolExecutor(max_workers=PROCESSES) as pool:
        futs = {pool.submit(work, t): t for t in todo}
        for fut in as_completed(futs):
            done += 1
            try:
                lab, n, ok, secs_kept, secs = fut.result()
                log("read %d/%d  %-34s %5d of %5d events, %5.0f s kept  %4.0f s"
                    % (done, len(todo), lab, ok, n, secs_kept, secs))
            except Exception as exc:                     # noqa: BLE001
                log("read %d/%d  %-34s FAILED: %s" % (done, len(todo), futs[fut]["label"], exc))
    log("done")


if __name__ == "__main__":
    main()
