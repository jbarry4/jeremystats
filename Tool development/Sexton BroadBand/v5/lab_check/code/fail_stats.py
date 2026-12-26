"""Where v5 fails on lab recordings, and what it is not (lab check, 2026-12-24). Reading only.

Over the recordings whose DS check says Hit (the probe crosses both blades by the lab's definition): how often v5
and v3 place both blades by recording year; where v3 says CA1 or a blade, what v5 says; whether brain state (theta
ratio), the theta-window reading or the depth of the dentate on the probe separate v5's successes from its failures.
Writes ../data/fail_stats.json for the decks.

Second reading (2026-12-24, /loop tick 7): with LAB_V5 and LAB_TAG set as for labfigs.py, reads summary<TAG>.json and
the LAB_V5 reading, adds the first reading's counts (v5first_both, v3_to_v5first) and writes fail_stats<TAG>.json.
"""
import collections
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from labfigs import BASE, HERE, SUMMARY, TAG, V5DIR, regions  # noqa: E402


def main():
    S = json.load(open(SUMMARY, encoding="utf-8"))
    R = {r["key"]: r for r in json.load(open(HERE / "data" / "recordings.json", encoding="utf-8"))}
    v3new = json.load(open(HERE / "data" / "v3_new.json", encoding="utf-8")) if (HERE / "data" / "v3_new.json").exists() else {}
    hits = {k: it for k, it in S.items() if (it["ds"]["verdict"] or "").startswith("Hit")}
    out = dict(n_hits=len(hits), eras={})
    for era, f in (("2026", lambda it: it["date"] >= "2026"), ("2023 to 2025", lambda it: it["date"] < "2026")):
        sel = [it for it in hits.values() if f(it)]
        e = dict(n=len(sel), v5_both=sum((it["v5"] or {}).get("placement") == "both blades" for it in sel),
                 theta_both=sum((it["v5theta"] or {}).get("placement") == "both blades" for it in sel),
                 v3_both=sum((it["v3"] or {}).get("placement") == "both blades" for it in sel if it["v3"]),
                 v3_n=sum(1 for it in sel if it["v3"]),
                 sx_both=sum((it["sextant"] or {}).get("placement") == "both blades" for it in sel if it["sextant"]),
                 sx_n=sum(1 for it in sel if it["sextant"]))
        if V5DIR != "v5":
            e["v5first_both"] = sum((it.get("v5first") or {}).get("placement") == "both blades" for it in sel)
        conf, tot = collections.Counter(), collections.Counter()
        conf1, tot1 = collections.Counter(), collections.Counter()
        for it in sel:
            a3 = R[it["key"]].get("v3_call") or (v3new.get(it["key"]) or {}).get("call")
            if not a3:
                continue
            a5 = json.load(open(BASE / V5DIR / (it["key"] + ".json"), encoding="utf-8"))["layers"]
            bad = {b - 1 for b in it["bad_contacts"]}
            r3, r5 = regions(a3), regions(a5)
            for i in range(64):
                if i not in bad:
                    tot[r3[i]] += 1
                    conf[(r3[i], r5[i])] += 1
            if V5DIR != "v5":
                r1 = regions(json.load(open(BASE / "v5" / (it["key"] + ".json"), encoding="utf-8"))["layers"])
                for i in range(64):
                    if i not in bad:
                        tot1[r3[i]] += 1
                        conf1[(r3[i], r1[i])] += 1
        e["v3_to_v5"] = {a: dict(n=tot[a], **{b: round(100.0 * conf[(a, b)] / max(tot[a], 1), 1) for b in (
            "CA1", "upper", "hilus", "lower", "CA3", "wm", "cortex", "other")}) for a in ("CA1", "upper", "hilus", "lower")}
        if V5DIR != "v5":
            e["v3_to_v5first"] = {a: dict(n=tot1[a], **{b: round(100.0 * conf1[(a, b)] / max(tot1[a], 1), 1) for b in (
                "CA1", "upper", "hilus", "lower", "CA3", "wm", "cortex", "other")}) for a in ("CA1", "upper", "hilus", "lower")}
        out["eras"][era] = e
    ok = [it for it in hits.values() if (it["v5"] or {}).get("placement") == "both blades"]
    bad = [it for it in hits.values() if (it["v5"] or {}).get("placement") != "both blades"]
    th = lambda L: float(np.median([it["v5theta"]["theta"]["all"]["median"] for it in L]))  # noqa: E731
    up = lambda L: float(np.median([it["ds"]["rows"]["up"] for it in L if it["ds"]["rows"].get("up")]))  # noqa: E731
    out.update(theta_ok=th(ok), theta_fail=th(bad), n_ok=len(ok), n_fail=len(bad), sink_up_ok=up(ok),
               sink_up_fail=up(bad),
               rescued=sorted(it["title"] for it in bad if (it["v5theta"] or {}).get("placement") == "both blades"),
               lost=sorted(it["title"] for it in ok if (it["v5theta"] or {}).get("placement") != "both blades"),
               settings="Cheetah 6.4.2, 30 kHz, 0.1 to 7500 Hz filters, 3000 uV input range and the same channel map "
                        "in a 2024 PTEN recording (m26 s2) and a 2026 KCNT1 recording (m1619 s1)")
    if V5DIR != "v5":
        out["by_deck_era"] = {}
        for it in hits.values():
            g = "%s %s" % (it["deck"], "2026" if it["date"] >= "2026" else "2023 to 2025")
            c = out["by_deck_era"].setdefault(g, dict(n=0, v5_both=0, v5first_both=0, v3_both=0, v3_n=0))
            c["n"] += 1
            c["v5_both"] += (it["v5"] or {}).get("placement") == "both blades"
            c["v5first_both"] += (it.get("v5first") or {}).get("placement") == "both blades"
            if it["v3"]:
                c["v3_n"] += 1
                c["v3_both"] += it["v3"].get("placement") == "both blades"
    (HERE / "data" / ("fail_stats" + TAG + ".json")).write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
