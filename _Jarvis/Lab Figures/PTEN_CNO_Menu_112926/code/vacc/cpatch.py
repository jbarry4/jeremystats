"""Load Jarvis in-process on a VACC compute node for the PTEN CNO run, with each CNO recording opened from its read-only
copy on scratch (stage.sbatch), falling back to /netfiles.

Jarvis on a desk finds a recording through the registry's `here` (the folders that machine can reach). On a compute
node none of the desk paths exist, so `_braces_session` is pointed at the cluster's copy of the same folder. Every read
is still Jarvis's own (dspca.read, rootcanal.read, braces.screen); only where the files are is changed.

A private Extraction Room, "dentate_spike_cno", is added to this process's room list (never to the shared code), so the
CNO reads are frozen the way PTEN's were without a version of the PTEN room.

Nothing here syncs (Jarvis_CLOUD_SYNC is not set and this copy has no cloud key). Records are written under
Jarvis_MACHINE (home-14fe); the Root Canal artifacts are copied home by hand, nothing else is.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.environ.get("JAPP", "/gpfs2/scratch/sakhava1/pten_cno/app")
CM = json.load(open(os.environ.get("CMICE", os.path.join(HERE, "cmice.json")), encoding="utf-8"))["mice"]
os.chdir(APP)
sys.path.insert(0, APP)
import logging  # noqa: E402

logging.getLogger("werkzeug").setLevel(logging.ERROR)
from backend import extraction as _ex  # noqa: E402

ROOM = "dentate_spike_cno"
if ROOM not in dict(_ex.ROOMS):
    _ex.ROOMS = tuple(_ex.ROOMS) + ((ROOM, "Dentate Spike CNO (private copy on the VACC)"),)
from backend import app as A  # noqa: E402

NET = "/netfiles/bigdata_jbarry/"
STAGED = "/gpfs2/scratch/sakhava1/pten_cno/rec/"
PATHS = {}
for m in CM:
    g = m["cno_gid"]
    PATHS[g] = STAGED + g if os.path.isdir(STAGED + g) and os.listdir(STAGED + g) else NET + m["net"]
LAB_OF = {m["cno_gid"]: m["lab"] for m in CM}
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

# The record of the recording (bad channels, probe). Jarvis finds it by the session's identity (`_stored_for`), which a
# copy in a folder named by its gid does not carry, so every channel would arrive good. Here it is found by the gid
# instead; `_braces_channels`, Root Canal and X-ray then mark the bad channels exactly as they do on a desk.
_orig_stored = A._stored_for


def _stored_for(sess):
    g = sess.get("gid")
    rec = A.REG.by_gid(g) if g else None
    return rec if rec else _orig_stored(sess)


A._stored_for = _stored_for


def marked_of(gid):
    """The contacts marked bad on this recording's record (what a desk's read files as `marked`)."""
    rec = A.REG.by_gid(gid) or {}
    return sorted(int(b) for b in (rec.get("bad_channels") or []))
