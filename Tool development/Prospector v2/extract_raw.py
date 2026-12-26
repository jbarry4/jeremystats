# -*- coding: utf-8 -*-
"""Prospector v2, step 5: the raw signal around every event, for the
transformer.

For each event: every other channel, 1 kHz, 60 Hz removed, bad channels
repaired (the signal Prospector reads), +-250 ms -> [channels x 501], saved
as float16 per recording.

  labeled    the 10 locked KCNT1 sessions and the PTEN training recordings,
             in the same event order as steps 1-4 (out/raw/K_*, P_*)
  unlabeled  every other pooled curation set's events (KCNT1 sessions still
             in progress or not finished, other PTEN pools), for
             pretraining without labels (out/raw/U_*). The 10 test
             sessions are never in it, and m310 is left out as everywhere.

    python extract_raw.py    -> out/raw/<recording>.npz
"""
import json
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(os.path.join(HERE, "..", "..", "_Jarvis", "app"))
sys.path.insert(0, APP)
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "out")
RAW = os.path.join(OUT, "raw")
os.makedirs(RAW, exist_ok=True)
T0 = time.time()
PROCESSES = 6
HALF = 250              # samples either side at 1 kHz
WINDOW_MS = 800.0       # read stretch per event: +-250 ms + filter margin
PAD_S = 0.3
EXCLUDE_MICE = {"310"}


def log(m):
    print("[%6.0f s] %s" % (time.time() - T0, m), flush=True)


def work(task):
    """One recording -> [n x channels x 501] float16. Module level."""
    os.chdir(APP)
    import extract_v2 as E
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
    n = len(times)
    x = None
    ok = np.zeros(n, bool)
    idx = [i for i, t in enumerate(times) if t is not None]
    runs = braces.spans([times[i] for i in idx], window_ms=WINDOW_MS, pad_s=PAD_S)
    by_time = sorted(idx, key=lambda i: times[i])
    at = 0
    for a, b in runs:
        mine = []
        while at < len(by_time) and times[by_time[at]] <= b - PAD_S:
            mine.append(by_time[at])
            at += 1
        if not mine:
            continue
        got = aibeta._read_matrix(sess, chans, a, b, spec, p.lfp_fs)
        if not got:
            continue
        clean, _band, anchor, fs = got
        if abs(fs - 1000.0) > 1e-6:
            raise RuntimeError("read at %g Hz" % fs)
        clean = braces.repair(clean, chans, bad)
        if x is None:
            x = np.zeros((n, clean.shape[0], 2 * HALF + 1), np.float16)
        for i in mine:
            i0 = int(round((times[i] - anchor) * fs))
            if i0 - HALF < 0 or i0 + HALF + 1 > clean.shape[1]:
                continue
            x[i] = clean[:, i0 - HALF:i0 + HALF + 1]
            ok[i] = True
    if x is None:
        x = np.zeros((n, 0, 2 * HALF + 1), np.float16)
    np.savez(task["path"] + ".part.npz", x=x, ok=ok,
             probe=str(rec.get("probe")))
    os.replace(task["path"] + ".part.npz", task["path"])
    return task["label"], n, int(ok.sum()), x.shape[1], time.time() - t0


def vacc_to_netfiles(rec, E):
    sess = dict(rec["session"])
    if sess.get("source") == "vacc":
        sess["path"] = E.unc(sess["remote"])
        sess["source"] = "ncs"
        rec["channels"] = [dict(c, file=E.unc(c.get("file"))) for c in rec["channels"]]
        sess["channels"] = [dict(c, file=E.unc(c.get("file")))
                            for c in (sess.get("channels") or [])]
    rec["session"] = sess
    return rec


def main():
    os.chdir(APP)
    import extract_v2 as E
    log("loading Jarvis")
    from backend import app as A
    from backend import aibeta, retime
    from backend import curation as C
    from backend import toothfairy as tf
    tasks = []
    with open(os.path.join(OUT, "kcnt1_dataset.json"), encoding="utf-8") as fh:
        K = json.load(fh)
    test = {s["gid"] for s in K}
    for s in K:
        rec = vacc_to_netfiles(aibeta.subset_channels(A._tf_open(s["gid"]), "even"), E)
        tasks.append({"label": s["label"], "rec": rec,
                      "times": [r["t"] for r in s["rows"]],
                      "path": os.path.join(RAW, "K_" + E.safe(s["label"]) + ".npz")})
    with open(os.path.join(A.LOGS_DIR, ".cache", "prospector", "dataset.json"),
              encoding="utf-8") as fh:
        pds = json.load(fh)
    for e in pds["entries"]:
        rec = aibeta.subset_channels(A._aibeta_open(e), "even")
        tasks.append({"label": e["label"], "rec": rec, "entry": e,
                      "logs_dir": A.LOGS_DIR,
                      "path": os.path.join(RAW, "P_" + E.safe(e["label"]) + ".npz")})
    # Unlabeled: every other pooled set, one per recording.
    bank = {r.get("gid"): r for r in A.BANK.all() if r.get("type") == "pooled"}
    seen = set()
    unl = []
    for s in A.CURATE.all():
        gid = s.get("gid")
        if C.kind_of(s.get("kind")) != "pooled" or gid in test or gid in seen:
            continue
        if str((bank.get(gid) or {}).get("mouse")) in EXCLUDE_MICE and \
                str((bank.get(gid) or {}).get("project") or "").startswith("KCNT1"):
            continue
        cur = A.CURATE.get(gid, s["kind"])
        ev = cur.get("events") or []
        if not ev:
            continue
        try:
            basis, _f = tf.set_basis(cur, A.BANK, gid, s["kind"])
            if basis == retime.CONCAT:
                log("skip %s: joined-up clock" % cur.get("session_label"))
                continue
            rec = vacc_to_netfiles(aibeta.subset_channels(A._tf_open(gid), "even"), E)
        except Exception as exc:                         # noqa: BLE001
            log("skip %s: %s" % (cur.get("session_label"), exc))
            continue
        seen.add(gid)
        label = str(cur.get("session_label") or cur.get("name"))
        unl.append({"label": label, "gid": gid, "n": len(ev)})
        tasks.append({"label": label, "rec": rec,
                      "times": sorted(float(e["start"]) for e in ev),
                      "path": os.path.join(RAW, "U_" + E.safe(label) + "_" + str(gid)[:8] + ".npz")})
    with open(os.path.join(RAW, "unlabeled.json"), "w", encoding="utf-8") as fh:
        json.dump(unl, fh, indent=1)
    todo = [t for t in tasks if not os.path.exists(t["path"])]
    log("%d recordings (%d unlabeled, %d events), %d to read"
        % (len(tasks), len(unl), sum(u["n"] for u in unl), len(todo)))
    from concurrent.futures import ProcessPoolExecutor, as_completed
    for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[k] = "1"
    done = 0
    with ProcessPoolExecutor(max_workers=PROCESSES) as pool:
        futs = {pool.submit(work, t): t for t in todo}
        for fut in as_completed(futs):
            done += 1
            try:
                lab, n, ok, nch, secs = fut.result()
                log("read %d/%d  %-34s %5d of %5d events, %2d channels  %4.0f s"
                    % (done, len(todo), lab, ok, n, nch, secs))
            except Exception as exc:                     # noqa: BLE001
                log("read %d/%d  %-34s FAILED: %s"
                    % (done, len(todo), futs[fut]["label"], exc))
    log("done")


if __name__ == "__main__":
    main()
