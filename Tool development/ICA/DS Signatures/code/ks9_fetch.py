"""KS 9. Copy the lab's Kilosort sorts of the battery's own sessions (m6 and the 9 PTEN mice) into ks_cache.

  python ks9_fetch.py   -> %LOCALAPPDATA%/Jarvis/ks_cache/<session>/  (sort files + timestamps.mat), prints a check

A sort matches when its session folder (M<n>_s<k>) and date are the battery's, and its Neuralynx clock spans the
battery's duration. Only the files kscommon.Sort reads are copied.
"""
import glob
import os
import shutil
import sys

import h5py
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402

NET = r"\\netfiles03.uvm.edu\bigdata_jbarry\Kilosort Data"
KS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ks_cache")
FILES = ["spike_times.npy", "spike_clusters.npy", "spike_positions.npy", "amplitudes.npy", "cluster_KSLabel.tsv",
         "cluster_ContamPct.tsv", "channel_map.npy", "channel_positions.npy", "kilosort4.log", "params.py"]
WANT = {"m6": ("Control", "M6_s4"), "m8": ("PTEN", "M8_s2"), "m33": ("PTEN", "M33_s4"), "m1": ("PTEN", "M1_s2"),
        "m13": ("PTEN", "M13_s2"), "m28": ("PTEN", "M28_s2"), "m7": ("PTEN", "M7_s2"), "m3": ("PTEN", "M3_s2"),
        "m5": ("PTEN", "M5_s2"), "m34": ("PTEN", "M34_s5")}
for lab, (grp, sess) in WANT.items():
    r = C.R[lab]
    date = r.label.split()[-1]
    dirs = [d for d in glob.glob(os.path.join(NET, grp, sess, date + "_*"))]
    if not dirs:
        print(lab, sess, "NO folder for", date); continue
    kd = glob.glob(os.path.join(dirs[0], "binary", "kilosort_*"))
    if not kd:
        print(lab, sess, "NO kilosort folder"); continue
    out = os.path.join(KS, sess)
    os.makedirs(out, exist_ok=True)
    for f in FILES:
        src = os.path.join(kd[0], f)
        if os.path.exists(src) and not os.path.exists(os.path.join(out, f)):
            shutil.copy2(src, out)
    ts = os.path.join(dirs[0], "binary", "timestamps.mat")
    if not os.path.exists(os.path.join(out, "timestamps.mat")):
        shutil.copy2(ts, out)
    with h5py.File(os.path.join(out, "timestamps.mat"), "r") as f:
        tv = f["timestamps"][:].ravel()
    st = np.load(os.path.join(out, "spike_times.npy")).ravel()
    log = open(os.path.join(out, "kilosort4.log"), encoding="utf-8", errors="ignore").read()
    nb = "nblocks = 0" in log or "skipping drift" in log
    print("%-4s %-7s clock %.1f s vs battery %.1f s | spikes %d | drift correction %s | %s" % (
        lab, sess, tv[-1] - tv[0], r.dur_s, st.size, "OFF" if nb else "on?", os.path.basename(kd[0])))
