# -*- coding: utf-8 -*-
"""Prospector v2, step 5d, on the VACC: read +-5 s around every event,
straight from netfiles (read only; nothing is written there).

Each task (tasks.json, from prep_vacc.py) is one recording: its session and
channel files as the cluster sees them, probe settings, event times and the
stretches to keep. The signal is the one Prospector reads -- every other
channel, decimated to 1 kHz, 60 Hz notched, bad channels repaired -- through
a copy of Jarvis's own reading code (code/backend), read in pieces of at most
60 s with 2 s of margin so the filters settle. Saved as float16:

  x        [channels x samples]  every kept stretch, end to end
  ev_pos   for each event, the sample of x where it sits (-1: not read)
  stretch  [start sample in x, length, start time] of each stretch

    python vacc_read.py <job index> <jobs>     -> data/<key>.npz
"""
import json
import os
import sys
import time

import numpy as np

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "code"))
DATA = os.path.join(ROOT, "data")
PIECE_S, MARGIN_S = 60.0, 2.0
T0 = time.time()


def log(m):
    print("[%6.0f s] %s" % (time.time() - T0, m), flush=True)


def read(task):
    from backend import aibeta, braces
    sess = dict(task["session"])
    sess["channels"] = task["session"].get("channels") or []
    chans = task["channels"]
    bad = {int(b): "marked" for b in task["bad"]}
    spec = task["spec"]
    pieces, info, at = [], [], 0
    for a, b in task["spans"]:
        parts, s = [], a
        while s < b - 1e-9:
            e = min(b, s + PIECE_S)
            got = aibeta._read_matrix(sess, chans, s - MARGIN_S, e + MARGIN_S,
                                      spec, task["lfp_fs"])
            if not got:
                parts = None
                break
            clean, _band, anchor, fs = got
            if abs(fs - 1000.0) > 1e-6:
                raise RuntimeError("read at %g Hz" % fs)
            clean = braces.repair(clean, chans, bad)
            i0 = int(round((s - anchor) * fs))
            n = int(round((e - s) * fs))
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
    times = task["times"]
    pos = np.full(len(times), -1, np.int64)
    for i, t in enumerate(times):
        if t is None:
            continue
        for st, ln, ta in info:
            j = st + int(round((t - ta) * 1000.0))
            if st + 5000 <= j <= st + ln - 5001:
                pos[i] = j
                break
    path = os.path.join(DATA, task["key"] + ".npz")
    np.savez(path + ".part.npz", x=x, ev_pos=pos,
             stretch=np.array(info, np.float64).reshape(-1, 3),
             ev_t=np.array([np.nan if t is None else t for t in times]))
    os.replace(path + ".part.npz", path)
    return len(times), int((pos >= 0).sum()), x.shape[1] / 1000.0


def main():
    job, jobs = int(sys.argv[1]), int(sys.argv[2])
    with open(os.path.join(ROOT, "tasks.json"), encoding="utf-8") as fh:
        tasks = json.load(fh)
    # Largest first, dealt round-robin, so the jobs finish together.
    order = sorted(range(len(tasks)), key=lambda i: -tasks[i]["seconds"])
    mine = [tasks[i] for k, i in enumerate(order) if k % jobs == job]
    for t in mine:
        if os.path.exists(os.path.join(DATA, t["key"] + ".npz")):
            continue
        t1 = time.time()
        try:
            n, ok, kept = read(t)
            log("%-40s %5d of %5d events, %6.0f s kept, %4.0f s"
                % (t["label"], ok, n, kept, time.time() - t1))
        except Exception as exc:                         # noqa: BLE001
            log("%-40s FAILED: %r" % (t["label"], exc))
    log("done")


if __name__ == "__main__":
    main()
