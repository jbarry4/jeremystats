"""Clipping on the raw samples for the user's passed Hom IEDs (as wt_check.py measures it for the WT events): per contact, the
largest |sample| within +-100 ms of the peak over the amplifier's rail, and the share of samples within 1% of it.

  python hom_clip.py <hom.json> <times.json> <out.json>      (times.json: {"<card id>": [lab, t_peak], ...})
"""
import json
import os
import sys

import numpy as np

APP = os.environ.get("JAPP", "/gpfs2/scratch/sakhava1/kcnt1_n10/app")
sys.path.insert(0, APP)
from backend import csc  # noqa: E402

cfg = {m["lab"]: m for m in json.load(open(sys.argv[1]))["mice"]}
T = json.load(open(sys.argv[2]))
out = {}
for lab in sorted({v[0] for v in T.values()}):
    S = csc.open_session(cfg[lab]["path"], invert=True)
    rail = 32767.0 * float(S["adbitvolts"]) * 1e6
    CH = {int(c["number"]): c for c in S["channels"] if 1 <= int(c["number"]) <= 64}
    for k, (lb, t) in T.items():
        if lb != lab:
            continue
        mx, fr = [], []
        for c in range(1, 65):
            r = np.abs(np.asarray(csc._read_channel_window(S, CH[c], t - 0.1, t + 0.1)[0], np.float64)) if c in CH else np.zeros(1)
            mx.append(float(r.max() / rail))
            fr.append(float(np.mean(r >= 0.99 * rail)))
        out[k] = {"rail_uv": rail, "clip_max": mx, "clip_frac": fr}
    print(lab, "done", flush=True)
json.dump(out, open(sys.argv[3], "w"))
