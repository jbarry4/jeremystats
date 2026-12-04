"""Two shape numbers per candidate that tell an interictal spike from a dentate spike, added to cards_raw.json:

  spread      the share of the shank's contacts (1-64, bad ones filled) whose deflection at the peak (+-2 ms) is at least 30%
              of the largest: a DS is local to the dentate, an IED reaches far along the shank
  after_wave  the measured contact's mean from +50 to +250 ms, against -300 to -150 ms before, in units of the spike, signed
              so that a slow wave opposite to the spike is positive: the spike-and-wave of an IED
  csd_out     the share of CSD power at the peak (+-5 ms) that lies more than 4 contacts outside the DS band

  python shape.py <data folder> <review folder>
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
SRC, REV = sys.argv[1], sys.argv[2]
cards = json.load(open(os.path.join(REV, "cards_raw.json")))
by = {c["id"]: c for c in cards}


def fill_bad(L, bad):
    L = L.astype(np.float64).copy()
    good = [i for i in range(64) if (i + 1) not in bad and np.any(L[i])]
    for b in bad:
        i = b - 1
        lo = max([g for g in good if g < i], default=None)
        hi = min([g for g in good if g > i], default=None)
        if lo is not None and hi is not None:
            L[i] = L[lo] + (L[hi] - L[lo]) * (i - lo) / (hi - lo)
    return L


for f in sorted(os.listdir(SRC)):
    if not f.endswith(".json"):
        continue
    meta = json.load(open(os.path.join(SRC, f)))
    lab = meta["lab"]
    Z = np.load(os.path.join(SRC, lab + ".npz"))
    F2 = meta["fs_out"]
    k0 = Z["lfp"].shape[2] // 2
    ms = lambda v: int(round(v / 1000.0 * F2))
    blo, bhi = min(meta["band"]), max(meta["band"])
    for i, p in enumerate(meta["pick"]):
        L = fill_bad(Z["lfp"][i], set(meta["bad"]))
        base = np.median(L[:, :ms(150)], axis=1, keepdims=True)
        D = L - base
        pk = np.abs(D[:, k0 - ms(2):k0 + ms(2) + 1]).max(1)
        live = np.any(L, axis=1)
        spread = float(np.mean(pk[live] >= 0.3 * pk[live].max()))
        y = D[meta["loud"] - 1]
        spike = y[k0 - ms(3):k0 + ms(3) + 1]
        sp = spike[np.argmax(np.abs(spike))]
        aw = float(np.mean(y[k0 + ms(50):k0 + ms(250)]))
        after = float(-aw / sp) if sp else 0.0
        C = np.zeros_like(L)
        C[1:-1] = -(L[:-2] - 2 * L[1:-1] + L[2:])
        e = (C[:, k0 - ms(5):k0 + ms(5) + 1] ** 2).sum(1)
        out = np.array([(c + 1) < blo - 4 or (c + 1) > bhi + 4 for c in range(64)])
        c_ = by["%s_%03d" % (lab, i)]
        c_.update({"spread": spread, "after_wave": after, "csd_out": float(e[out].sum() / max(1e-12, e.sum()))})
json.dump(cards, open(os.path.join(REV, "cards_raw.json"), "w"), indent=0, default=float)
import pandas as pd  # noqa: E402
df = pd.DataFrame(cards)
print(df.groupby(["lab", "why"])[["spread", "after_wave", "csd_out", "amp_sd", "hf_db", "hw"]].median().round(2).to_string())
for cid in ("m1604_082", "m1604_086", "m1604_031", "m1604_083", "m1604_035", "m1604_084"):
    c = by[cid]
    print(cid, "spread %.2f after %.2f csd_out %.2f" % (c["spread"], c["after_wave"], c["csd_out"]))
