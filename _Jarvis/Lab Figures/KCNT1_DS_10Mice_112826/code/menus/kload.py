"""Load the menu's results (kres2.pkl as recorded, kres2_c43.pkl with contact 43 treated as bad) with every test made
again on the nine mice that have 20 Lock events or more: m531 (10 events) is drawn, open, but sits every test out, as in
the frozen battery (PTEN's m51 rule). The retested results are cached beside the originals (*_t9.pkl).
"""
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "vacc"))
os.environ.setdefault("KMICE", os.path.join(HERE, "..", "kmice.json"))
import kmice  # noqa: E402
import kstats as K  # noqa: E402

OUT_OF_TESTS = ("m531",)
VERSION = 2          # 2 (2026-11-28): DS2's share is missing, not 0, for a mouse with no DS types


def no_types_missing(R):
    """A mouse with no winning classifier has no DS1 or DS2, so its DS2 share is unknown, not 0 (the battery wrote 0: m1619 and
    m1606 with contact 43 treated as bad, and m531). Which mice: those with no separation index (q2|si)."""
    si = (R["m"].get("q2|si") or {}).get("values") or {}
    none_ = [l for l, x in si.items() if not np.isfinite(x)]
    for k in [k for k in R["m"] if k.startswith("q2|ds2_share")]:
        for l in none_:
            if l in R["m"][k]["values"]:
                R["m"][k]["values"][l] = np.nan
    return R


def retest(R):
    R = no_types_missing(R)
    for k, m in R["m"].items():
        v = {l: (np.nan if l in OUT_OF_TESTS else x) for l, x in m["values"].items()}
        R["t"][k] = K.run(v, kmice.GENO, kmice.DOSE, kmice.SEX)
    for r in R.get("aa_link") or []:
        ev = R["m"].get(r["ephys"], {}).get("values", {})
    return R


def load(name):
    src = os.path.join(HERE, name)
    if not os.path.isfile(src):
        return None
    cache = src.replace(".pkl", "_t9.pkl")
    if os.path.isfile(cache) and os.path.getmtime(cache) >= os.path.getmtime(src):
        R = pickle.load(open(cache, "rb"))
        if R.get("_kload_version") == VERSION:
            return R
    R = retest(pickle.load(open(src, "rb")))
    R["_kload_version"] = VERSION
    pickle.dump(R, open(cache, "wb"), protocol=4)
    return R
