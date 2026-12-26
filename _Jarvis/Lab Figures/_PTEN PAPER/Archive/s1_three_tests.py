"""THREE TESTS (12-16, exploratory pilot). Every group comparison of the final report under Welch's t-test, Mann-Whitney
(exact) and an exact permutation test of the difference in means; units recruited measured two ways.

  python s1_three_tests.py   -> data/s1_three_tests.json (and a printed table)

Units, old: a unit is recruited when its chance of >= 1 spike in the DS2 window is at least twice its baseline chance.
  A chance cannot pass 1, so a unit whose baseline chance is above 0.5 can never count, however hard it fires.
Units, new: the same rule on spike rate (mean spikes in the DS2 window at least twice the session-average count), which
  has no ceiling. Both from data/u1_units_audit.json (u1_units_audit.py); units inside the DS frame (u -0.6 to 1.6).
"""
import itertools
import json
import os
import sys

import numpy as np
from scipy import stats as st

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import fr1_final as R  # noqa: E402
import bp1_ds2_blades as M  # noqa: E402
from bm_common import F, CTL, PTEN, LABS  # noqa: E402

D = os.path.join(os.path.dirname(HERE), "data")
AU = json.load(open(os.path.join(D, "u1_units_audit.json")))


def units_new():
    out = {}
    for l in LABS:
        us = [u for u in AU[l]["units"] if -0.6 <= u["u"] <= 1.6 and u["rate"] > 0.05]
        out[l] = float(np.mean([u["cw"] >= 2 * u["cb_sess"] for u in us]))
    return out


def perm_exact(a, b):
    """two-sided exact permutation test of the difference in means (every relabelling)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    x = np.r_[a, b]
    n, k = x.size, b.size
    d0 = abs(b.mean() - a.mean())
    tot = x.sum()
    hits = cnt = 0
    for idx in itertools.combinations(range(n), k):
        sb = x[list(idx)].sum()
        d = abs(sb / k - (tot - sb) / (n - k))
        hits += d >= d0 - 1e-12
        cnt += 1
    return hits / cnt


def three(a, b):
    return dict(welch=float(st.ttest_ind(b, a, equal_var=False).pvalue),
                mw=float(st.mannwhitneyu(b, a, alternative="two-sided", method="exact").pvalue),
                perm=float(perm_exact(a, b)))


IEDN = [l for l in PTEN if F.subgroup(l) == "IED-"]
IEDP = [l for l in PTEN if F.subgroup(l) == "IED+"]
LOW = [l for l in PTEN if F.ko(l) < 15]
HIGH = [l for l in PTEN if F.ko(l) >= 15]
GROUPS = [("PTEN", PTEN), ("IED-", IEDN), ("IED+", IEDP), ("Low KO", LOW), ("High KO", HIGH)]

UN_NEW = units_new()
old_units = R.UNITS
R.UNITS = UN_NEW
W4_NEW = R.whole4()
R.UNITS = old_units
MEASURES = [
    ("upper-blade sink", M.UP), ("lower-blade sink", M.LO), ("upper share (balance)", M.SH),
    ("fast power beyond its sink", R.IO["gain"] if "gain" in R.IO else None),
    ("units recruited (old: chance)", R.UNITS), ("units recruited (new: rate)", UN_NEW),
    ("distance, 4 axes (old units)", R.W4["dist"]), ("distance, 4 axes (new units)", W4_NEW["dist"]),
]
res = {}
tally = {"welch": 0, "mw": 0, "perm": 0}
print("%-30s %-8s %8s %8s %8s" % ("measure", "vs Ctrl", "Welch", "M-W", "perm"))
for name, v in MEASURES:
    if v is None:
        continue
    res[name] = {"values": {l: float(v[l]) for l in LABS}}
    for g, mice in GROUPS:
        t = three([v[l] for l in CTL], [v[l] for l in mice])
        res[name][g] = t
        for k_ in tally:
            tally[k_] += t[k_] < 0.05
        print("%-30s %-8s %8.4f %8.4f %8.4f%s" % (name, g, t["welch"], t["mw"], t["perm"],
                                                  "  <-" if min(t.values()) < 0.05 else ""))
res["tally_p_below_0.05"] = tally
res["m26_units_new"] = UN_NEW["m26"]
json.dump(res, open(os.path.join(D, "s1_three_tests.json"), "w"), indent=1)
print("comparisons with P < 0.05:", tally)
