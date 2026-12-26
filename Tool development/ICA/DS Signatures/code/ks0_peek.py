"""KS 0. A first look at the four matched Kilosort sorts (geometry, clock, labels) against the battery recordings."""
import os
import sys

import h5py
import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sigcommon as C  # noqa: E402

KS = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "ks_cache")
MAP = {"m2": "M2_s3", "m21": "M21_s2", "m22": "M22_s3", "m26": "M26_s2"}
for lab, s in MAP.items():
    d = os.path.join(KS, s)
    r = C.R[lab]
    cm = np.load(os.path.join(d, "channel_map.npy"))
    cp = np.load(os.path.join(d, "channel_positions.npy"))
    st = np.load(os.path.join(d, "spike_times.npy"))
    sc = np.load(os.path.join(d, "spike_clusters.npy"))
    lab_ = pd.read_csv(os.path.join(d, "cluster_KSLabel.tsv"), sep="\t")
    with h5py.File(os.path.join(d, "timestamps.mat"), "r") as f:
        print(lab, s, "timestamps keys", list(f.keys()), f[list(f.keys())[0]].shape)
        tv = f[list(f.keys())[0]][:].ravel()
    dt = np.diff(tv)
    gaps = np.where(dt > 2.0 / 30000)[0]
    print("  channels", cm.size, "map head", cm[:6], "pos y head", cp[:6, 1], "pos y tail", cp[-3:, 1])
    print("  spikes", st.size, "last sample s", st.max() / 3e4, "n samples clock", tv.size, "clock span s", tv[-1] - tv[0],
          "first", tv[0], "gaps >2 samples", gaps.size, "biggest gap s", dt.max())
    print("  clusters", np.unique(sc).size, lab_.KSLabel.value_counts().to_dict())
    print("  battery: dur", r.dur_s, "n", r.n, "times_s head", np.round(r.times_s[:5], 3), "tail", np.round(r.times_s[-2:], 3),
          "contacts head", r.contacts[:4], "bad", r.bad)
    for k in ("lab_field", "sheet_note", "session", "conv", "interp", "det_peak"):
        v = getattr(r, k, None)
        print("   ", k, v if not hasattr(v, "shape") else v.shape)
