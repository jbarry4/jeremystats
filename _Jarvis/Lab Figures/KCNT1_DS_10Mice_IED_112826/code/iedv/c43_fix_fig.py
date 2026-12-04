"""The contact 43 check as one figure: each recording's average CSD (every Lock event) as recorded, with contact 43 divided by
its gain, and with contact 43 made again from its neighbours, plus the depth profiles at the peak. Light (plots only).

  python c43_fix_fig.py <c43fix folder> <out.png>
"""
import json
import os
import sys

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

SRC, OUT = sys.argv[1], sys.argv[2]
CMAP = LinearSegmentedColormap.from_list("csd", ["#0B3C7A", "#2F79B9", "#A9CCE6", "#FAFAFA", "#F0B49A", "#CC4B37", "#7A0F1C"])
LABS = [("m1619", "WT"), ("m526", "WT"), ("m531", "WT"), ("m1606", "Het"), ("m1609", "Het"), ("m530", "Het"), ("m576", "Het"),
        ("m1603", "Hom"), ("m1604", "Hom"), ("m306", "Hom")]
plt.rcParams.update({"font.family": "Arial", "font.size": 7, "axes.spines.top": False, "axes.spines.right": False})
fig, axs = plt.subplots(len(LABS), 4, figsize=(9.5, 2.05 * len(LABS)), gridspec_kw={"width_ratios": [1, 1, 1, 0.9]})
rows = []
for i, (lab, g) in enumerate(LABS):
    Z = np.load(os.path.join(SRC, lab + ".npz"))
    J = json.load(open(os.path.join(SRC, lab + ".json")))
    gn = J["gains"]["43"]["median_gain"]
    v = np.percentile(np.abs(Z["csd_gain"]), 99)
    k0 = Z["csd_raw"].shape[1] // 2
    for j, (key, ttl) in enumerate((("csd_raw", "as recorded"), ("csd_gain", "43 divided by its gain (%.3f)" % gn),
                                    ("csd_fill", "43 made from its neighbours"))):
        ax = axs[i, j]
        ax.imshow(Z[key], aspect="auto", cmap=CMAP, vmin=-v, vmax=v, extent=[-50, 50, 64.5, 0.5], interpolation="bilinear")
        ax.axhline(43, color="#e08a1e", lw=0.5, ls=(0, (2, 2)))
        ax.set_title(("%s %s · " % (lab, g) if j == 0 else "") + ttl, fontsize=7, loc="left")
        ax.set_yticks([1, 16, 32, 43, 48, 64])
        if i == len(LABS) - 1:
            ax.set_xlabel("ms")
    ax = axs[i, 3]
    for key, col, lw in (("csd_raw", "#9aa1ad", 1.2), ("csd_gain", "#154734", 1.0), ("csd_fill", "#c0392b", 0.8)):
        p = Z[key][:, k0 - 3:k0 + 4].mean(1)
        ax.plot(p, np.arange(1, 65), color=col, lw=lw)
    ax.axhline(43, color="#e08a1e", lw=0.5, ls=(0, (2, 2)))
    ax.axvline(0, color="#ccc", lw=0.5)
    ax.set_ylim(64.5, 0.5)
    ax.set_title("peak profile: grey recorded, green gain, red filled", fontsize=6.5, loc="left")
    pr, pg = Z["csd_raw"][:, k0 - 3:k0 + 4].mean(1), Z["csd_gain"][:, k0 - 3:k0 + 4].mean(1)
    rows.append((lab, g, gn, pr[41:44].round(3).tolist(), pg[41:44].round(3).tolist()))
fig.tight_layout()
fig.savefig(OUT, dpi=130)
for r in rows:
    print(r)
