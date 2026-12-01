"""Figure 6C-D at every other filter and band (fv5, 2026-11-30).

The user, on v4's Figure 6 (amplitude at 10-150 Hz, fast power at 240-420 Hz): "Why at the filter? Did we check the others? If
not, check em, if yes and nothing significant leave it as is, but yea need a rationale to why 10-150." and, on fast power,
"Similar issue as the amplitude here."

ampband.py (VACC, Root Canal's own reads with contacts 42 and 43 rebuilt, Root Canal's own code) measured every event of the
pool again at 17 amplitude filters (none, and every pair of corners 1/5/10/20 Hz x 50/100/150/300 Hz; the half-width comes with
each) and 17 fast-power bands. This takes the Tight border's DS of the nine tested mice (the poster's Figure 6 events), checks
that the base setting gives the pool's own numbers, and runs Figure 6's own test on each setting: kstory_tight's mixed model of
every DS (the mouse as a random intercept; gene dose and the three pairs; half-width on the log, as Figure 6A).

  python ampband_stats.py            -> data/ampband_stats.json, and a table on the screen
"""
import json
import os
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
KROOT = os.path.normpath(os.path.join(HERE, "..", "..", "..", "KCNT1_DS_10Mice_IED_112826"))
sys.path.insert(0, os.path.join(KROOT, "code", "story"))
os.environ.setdefault("KSTORY_OUT", os.path.join(HERE, "out", "_menu_scratch"))
import kstory_tight as KT  # noqa: E402
import b4data as BD  # noqa: E402

Z = np.load(os.path.join(KROOT, "story", "data", "b4", "ampband.npz"))
FILTERS, BANDS = [str(f) for f in Z["filters"]], [str(b) for b in Z["bands"]]
BASE_F, BASE_B = "custom_10_150", "240_420"
E = BD.events()
kind = BD.kind(KT.MAIN)


def per_mouse(field, key):
    """{lab: values over the Tight border's DS} for one measure at one setting, matched to the pool's events by time."""
    out, err = {}, []
    for l in KT.TESTED:
        m = np.where((E["lab"] == l) & (kind == "DS"))[0]
        tr = Z[l + "|t"]
        j = BD.match(E["t"][m], tr, tol=0.0005)
        ok = j >= 0
        v = np.full(m.size, np.nan)
        v[ok] = Z["%s|%s|%s" % (l, field, key)][j[ok]]
        out[l] = v[np.isfinite(v)]
        if key in (BASE_F, BASE_B):
            ref = {"amp": E["amp"], "hw": E["hw"], "hf": E["hf"]}[field][m][ok]
            d = np.abs(v[ok] - ref)
            err.append((l, int(ok.sum()), int(m.size), float(np.nanmax(d)) if d.size else 0.0))
    return out, err


res = {"amp": {}, "hw": {}, "hf": {}, "check": {}}
for field, keys in (("amp", FILTERS), ("hw", FILTERS), ("hf", BANDS)):
    for key in keys:
        per, err = per_mouse(field, key)
        if err:
            res["check"][field] = err
        mi = KT.mixed(per, log=(field == "hw"))
        med = {l: float(np.nanmedian(v)) for l, v in per.items() if v.size}
        r_, p_ = KT.exact_rho(med)
        res[field][key] = {"dose": mi.get("dose"), "WT_Het": mi.get("WT_Het"), "WT_Hom": mi.get("WT_Hom"),
                           "Het_Hom": mi.get("Het_Hom"), "rho": r_, "rho_p": p_, "n": int(sum(v.size for v in per.values())),
                           "geno_median": {g: float(np.median([med[l] for l in KT.TESTED if KT.GENO[l] == g])) for g in ("WT", "Het", "Hom")}}

print("check, base setting against the pool (lab, matched, DS, largest difference):")
for f, e in res["check"].items():
    print("  ", f, e)
for field, keys, unit in (("amp", FILTERS, "uV"), ("hw", FILTERS, "ms"), ("hf", BANDS, "dB")):
    print("\n%s by setting: gene dose P, WT-Het, WT-Hom, Het-Hom, mice rho (P); genotype medians (%s)" % (field, unit))
    for key in keys:
        r = res[field][key]
        star = " <" if (r["dose"] is not None and r["dose"] < 0.05) or any(
            r[k] is not None and r[k] < 0.05 for k in ("WT_Het", "WT_Hom", "Het_Hom")) else ""
        print("  %-16s dose %-7s pairs %-6s %-6s %-6s rho %+.2f (%.3f)  med %s%s" % (
            key, KT.pq(r["dose"]), KT.pq(r["WT_Het"]), KT.pq(r["WT_Hom"]), KT.pq(r["Het_Hom"]), r["rho"], r["rho_p"],
            " / ".join("%.1f" % r["geno_median"][g] for g in ("WT", "Het", "Hom")), star))
json.dump(res, open(os.path.join(HERE, "data", "ampband_stats.json"), "w"), indent=1, default=float)
print("\nwrote data/ampband_stats.json")
