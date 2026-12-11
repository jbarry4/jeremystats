"""Which CSC channel sits at each depth contact: the X-ray read's own channel list (got['nums']), as around_read.py uses."""
import os
import sys
import warnings

warnings.filterwarnings("ignore")
APP = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\app"
os.chdir(APP)
sys.path.insert(0, APP)
import numpy as np  # noqa: E402
from backend import app as A  # noqa: E402

D = r"C:\Users\Z390\Desktop\jeremystats\Tool development\ICA\Recording by Recording\data"
for lab in sys.argv[1:]:
    L = np.load(os.path.join(D, lab + "_labels.npz"))
    gid = str(L["gid"])
    reads = [r for r in A.DSPCA.list() if r.get("gid") == gid] if hasattr(A.DSPCA, "list") else []
    print(lab, gid, "dspca reads:", [(r.get("read") or r.get("id"), r.get("entry_id")) for r in reads][:5])
    ent = A._dspca_entry(str(L["entry_id"]))
    sess, _ = A._braces_session(ent)
    ch = A._braces_channels(sess)
    print("  session", sess.get("path"), "fs", sess.get("fs"), "dur", sess.get("duration_s"))
    print("  first channels", [(c["number"], c["label"], c["index"], c["bad"]) for c in ch[:6]])
