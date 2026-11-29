"""Load Jarvis in-process on a VACC compute node, with each KCNT1 recording opened from a read-only copy on scratch (as
code/vacc/vaccpatch.py), for the KCNT1 IED-border variant, with ONE addition (2026-11-28, the user: "fill the gap somehow to
prevent a sudden shift in the CSD"):

CONTACT 43 MADE AGAIN FROM ITS NEIGHBOURS (KFILL43=1). Contact 43 (AD channel 116) reads low in 8 of the 10 recordings
(gain 0.88-0.96 against the cubic prediction from its neighbours, steady minute to minute, r^2 0.97-0.99; healthy contact 30
comes out at 1.00), and more so at the dentate spike's fast frequencies, so dividing by one gain leaves a thin false sink at
the DS peak. Here every raw read of CSC43.ncs returns instead the cubic through its two neighbours on each side,
(-V41 + 4 V42 + 4 V44 - V45) / 6, sample for sample, so every read made in this process (X-ray, the room, the per-event, filter
and before / after reads) sees a smooth shank. The files and the shared session records are not touched; this copy never
syncs. Root Canal's reads (made before, on the lab shelf) are not read again here.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.environ.get("JAPP", "/gpfs2/scratch/sakhava1/kcnt1_n10/app")
KM = json.load(open(os.environ.get("KMICE", os.path.join(HERE, "kmice.json")), encoding="utf-8"))["mice"]
os.chdir(APP)
sys.path.insert(0, APP)
import logging  # noqa: E402

logging.getLogger("werkzeug").setLevel(logging.ERROR)
from backend import app as A  # noqa: E402
from backend import nlx  # noqa: E402

NET = "/netfiles/bigdata_jbarry/Jeremy3/KCNT1/"
PATHS = {m["gid"]: NET + m["net"] for m in KM}
STAGED = "/gpfs2/scratch/sakhava1/kcnt1_prelim/rec/"
if os.environ.get("KCNT1_USE_NETFILES") != "1":
    PATHS = {g: (STAGED + g if os.path.isdir(STAGED + g) else p) for g, p in PATHS.items()}

_orig = A._braces_session


def _braces_session(rec):
    gid = rec.get("gid")
    path = PATHS.get(gid)
    if not path:
        return _orig(rec)
    sess, err = A._session_for(path, True)
    if err:
        raise ValueError("could not open %s: %s" % (path, (err or {}).get("error")))
    sess["gid"] = gid
    return sess, (A._session_by_gid(gid) or {})


A._braces_session = _braces_session

EXTRA_BAD = {int(x) for x in os.environ.get("KBAD_CONTACTS", "").split(",") if x.strip()}
if EXTRA_BAD:
    _orig_ch = A._braces_channels

    def _braces_channels(sess):
        out = _orig_ch(sess)
        for c in out:
            if int(c["number"]) in EXTRA_BAD:
                c["bad"] = True
        return out

    A._braces_channels = _braces_channels

FILL43 = os.environ.get("KFILL43") == "1"
if FILL43:
    _orig_range = nlx.read_ncs_range

    def read_ncs_range(path, t0, t1, invert=True, report=None):
        # 2026-11-28 (user review: a faint sink stays at 42/43 in m530, m1606, m1609): contact 42 also reads off, so 42 and 43
        # are both made again, by the cubic through contacts 40, 41, 44 and 45 (weights at 42: -0.3, 1, 0.5, -0.2; at 43 mirrored).
        W = {"CSC42.ncs": (-0.3, 1.0, 0.5, -0.2), "CSC43.ncs": (-0.2, 0.5, 1.0, -0.3)}
        w = W.get(os.path.basename(path))
        if w is None:
            return _orig_range(path, t0, t1, invert=invert, report=report)
        d = os.path.dirname(path)
        parts = [_orig_range(os.path.join(d, "CSC%d.ncs" % n), t0, t1, invert=invert, report=report if n == 41 else None)
                 for n in (40, 41, 44, 45)]
        n = min(len(p[0]) for p in parts)
        y = sum(wi * np.asarray(p[0][:n], np.float64) for wi, p in zip(w, parts))
        return y.astype(np.float32), parts[1][1], parts[1][2]

    nlx.read_ncs_range = read_ncs_range
    print("vaccpatch: contacts 42 and 43 made again from contacts 40, 41, 44 and 45 in every read of this process", flush=True)

# ROUND 3 (2026-11-29, the user: "remove all the IEDs I hand sorted to make the distribution comparable to PTEN"). With
# KDROP87=<ied87.json>, every Root Canal pool read in this process leaves out the user's 87 hand-sorted KCNT1 Hom IEDs (matched
# by recording and time, within 1 ms), so a workflow run on the pool, its bank, its X-ray folder and every count made from it
# are without them. The classes themselves come from PTEN's borders (the user's DS border and PTEN's IED border), as PTEN's
# were; the KCNT1 IED border is not used.
DROP87 = os.environ.get("KDROP87")
if DROP87:
    from backend import rcworkflow as _RW
    _DROP = {}
    for _e in json.load(open(DROP87)):
        _DROP.setdefault(_e["gid"], []).append(float(_e["t"]))
    _orig_pool_events = _RW.pool_events

    def pool_events(pay):
        out = _orig_pool_events(pay)
        keep = [e for e in out if not (e.get("gid") in _DROP and e.get("t") is not None
                                       and min(abs(float(e["t"]) - t0) for t0 in _DROP[e["gid"]]) < 1e-3)]
        return keep

    _RW.pool_events = pool_events
    A.rcworkflow.pool_events = pool_events
    print("vaccpatch: the user's %d hand-sorted IEDs are left out of every Root Canal pool read" % sum(len(v) for v in _DROP.values()),
          flush=True)
