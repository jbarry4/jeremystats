"""Load Jarvis in-process on a VACC compute node, with each KCNT1 recording opened from a read-only copy on scratch.

Jarvis on a desk finds a recording through the registry's `here` (the folders that machine can reach). On a compute
node none of the desk paths exist, so `_braces_session` is pointed at the cluster's copy of the same folder. Every
read below is still Jarvis's own (dspca.read, rootcanal.read, braces.screen); only where the files are is changed.

Nothing here syncs (Jarvis_CLOUD_SYNC is not set and this copy has no key) and nothing is written to netfiles.
The mice and their netfiles folders are in kmice.json (beside this file).
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.environ.get("JAPP", "/gpfs2/scratch/sakhava1/kcnt1_n10/app")
KM = json.load(open(os.environ.get("KMICE", os.path.join(HERE, "kmice.json")), encoding="utf-8"))["mice"]
os.chdir(APP)
sys.path.insert(0, APP)
import logging  # noqa: E402

logging.getLogger("werkzeug").setLevel(logging.ERROR)
from backend import app as A  # noqa: E402

NET = "/netfiles/bigdata_jbarry/Jeremy3/KCNT1/"
PATHS = {m["gid"]: NET + m["net"] for m in KM}

# Read-only copies on GPFS scratch (stage.sbatch): the X-ray reader seeks every channel per event, and over the NFS
# mount that re-read 115 GB for one 11 GB recording in an hour. Same files, so the same recording identity.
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

# KBAD_CONTACTS="43" (the contact 43 check, 2026-11-28): these contacts are treated as bad in THIS process only, as if they
# were marked on the session record, so every read here repairs them the way Jarvis repairs a marked contact. The shared
# session records are not touched; this copy of Jarvis never syncs.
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
