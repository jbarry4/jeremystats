# -*- coding: utf-8 -*-
"""Prospector v2, step 2: read the new measurements (features_v2.py) for
every training event, PTEN and KCNT1, in the same event order as step 1.

    python extract_v2.py     -> out/feat2/<recording>.npz (cached per recording)

Reads only; netfiles is read, never written. A KCNT1 recording Jarvis opens
off the VACC is read from the same files on netfiles instead.
"""
import json
import os
import re
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(os.path.join(HERE, "..", "..", "_Jarvis", "app"))
sys.path.insert(0, APP)
sys.path.insert(0, HERE)
OUT = os.path.join(HERE, "out")
FEAT = os.path.join(OUT, "feat2")
os.makedirs(FEAT, exist_ok=True)
T0 = time.time()
PROCESSES = 6
WINDOW_MS = 1300.0      # +-1 s for the surround and PAC, + filter margin
PAD_S = 0.35


def log(m):
    print("[%6.0f s] %s" % (time.time() - T0, m), flush=True)


def safe(name):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", name)


def unc(p):
    """A cluster path on netfiles, as this computer reaches it."""
    if isinstance(p, str) and p.startswith("/netfiles/"):
        return "\\\\netfiles03.uvm.edu\\" + p[len("/netfiles/"):].replace("/", "\\")
    return p


def work(task):
    """One recording. Module level, so a worker process can run it."""
    os.chdir(APP)
    import features_v2 as F2
    from backend import aibeta, braces, continuity, dspca
    if task.get("logs_dir") and not continuity.CACHE_DIR:
        continuity.configure(task["logs_dir"])
    t0 = time.time()
    rec = task["rec"]
    sess = rec["session"]
    times = task.get("times")
    if times is None:                       # PTEN: onto the recording's clock
        report = None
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
    out = {f: np.full((n, len(F2.NAMES[f])), np.nan, np.float32)
           for f in F2.NAMES}
    idx = [i for i, t in enumerate(times) if t is not None]
    stamps = [times[i] for i in idx]
    runs = braces.spans(stamps, window_ms=WINDOW_MS, pad_s=PAD_S)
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
        if abs(fs - F2.FS) > 1e-6:
            raise RuntimeError("read at %g Hz, not %g" % (fs, F2.FS))
        clean = braces.repair(clean, chans, bad)
        bands = F2.bands_of(clean)
        for i in mine:
            i0 = int(round((times[i] - anchor) * fs))
            try:
                r = F2.extract(clean, bands, i0)
            except Exception:                            # noqa: BLE001
                r = None
            if r:
                for f in out:
                    out[f][i] = r[f]
    np.savez_compressed(task["path"] + ".part.npz", **out)
    os.replace(task["path"] + ".part.npz", task["path"])
    ok = int(np.isfinite(out["pac"][:, 0]).sum())
    return task["label"], n, ok, time.time() - t0


def main():
    os.chdir(APP)
    log("loading Jarvis")
    from backend import app as A
    from backend import aibeta, retime
    from backend import toothfairy as tf
    tasks = []
    # KCNT1, in step 1's order
    with open(os.path.join(OUT, "kcnt1_dataset.json"), encoding="utf-8") as fh:
        K = json.load(fh)
    for s in K:
        rec = aibeta.subset_channels(A._tf_open(s["gid"]), "even")
        sess = dict(rec["session"])
        if sess.get("source") == "vacc":
            sess["path"] = unc(sess["remote"])
            sess["source"] = "ncs"
            rec["channels"] = [dict(c, file=unc(c.get("file")))
                               for c in rec["channels"]]
            sess["channels"] = [dict(c, file=unc(c.get("file")))
                                for c in (sess.get("channels") or [])]
        rec["session"] = sess
        cur = A.CURATE.get(s["gid"], s["kind"])
        basis, _from = tf.set_basis(cur, A.BANK, s["gid"], s["kind"])
        if basis == retime.CONCAT:
            raise SystemExit("%s is on the joined-up clock" % s["label"])
        tasks.append({"label": s["label"], "rec": rec,
                      "times": [r["t"] for r in s["rows"]],
                      "path": os.path.join(FEAT, "K_" + safe(s["label"]) + ".npz")})
    # PTEN, in Prospector's training order
    with open(os.path.join(A.LOGS_DIR, ".cache", "prospector", "dataset.json"),
              encoding="utf-8") as fh:
        pds = json.load(fh)
    for e in pds["entries"]:
        rec = aibeta.subset_channels(A._aibeta_open(e), "even")
        tasks.append({"label": e["label"], "rec": rec, "entry": e,
                      "logs_dir": A.LOGS_DIR,
                      "path": os.path.join(FEAT, "P_" + safe(e["label"]) + ".npz")})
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
                lab, n, ok, secs = fut.result()
                log("read %d/%d  %-30s %5d of %5d events  %5.0f s"
                    % (done, len(todo), lab, ok, n, secs))
            except Exception as exc:                     # noqa: BLE001
                log("read %d/%d  %-30s FAILED: %s"
                    % (done, len(todo), futs[fut]["label"], exc))
    log("done")


if __name__ == "__main__":
    main()
