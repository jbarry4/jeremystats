# -*- coding: utf-8 -*-
"""Words for the v5 hit-check decks (2026-12-24): two slides per recording in the Miss check's layout, for the final
v5 (pspl). Reads summary_v3.json (labfigs.py), the v5 maps (map5.py), the DS readings and the v3 and v5 calls, and
writes ../data/hit_items_v3.json, which hitdeck.js reads. Reading only; nothing trains.

    python hitprep.py
"""
import json
import re
import sys
from pathlib import Path

import numpy as np

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import labfigs as LF  # noqa: E402

BASE = Path(r"E:\Sexton Data\v5\lab_check")
SUMM = json.load(open(BASE / "summary_v3.json", encoding="utf-8"))
RECS = {r["key"]: r for r in json.load(open(HERE / "data" / "recordings.json", encoding="utf-8"))}
V3NEW = json.load(open(HERE / "data" / "v3_new.json", encoding="utf-8"))
MAPS = BASE / "maps_v5"
NAME = {"CA1": "CA1", "upper": "upper blade", "hilus": "hilus", "lower": "lower blade", "CA3": "CA3/CA2",
        "cortex": "cortex", "wm": "white matter", "other": "other"}


def load(p):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return None


def runs(layers):
    """Regions down the probe as runs: 'CA1 1-24, upper blade 25-41, ...' (thalamus and subiculum named)."""
    if not layers:
        return None
    reg = LF.regions(layers)
    lab = []
    for x, r in zip(layers, reg):
        lab.append("thalamus" if x == "th" else "subiculum" if x == "sub" else NAME[r])
    out, s = [], 0
    for i in range(1, 65):
        if i == 64 or lab[i] != lab[s]:
            out.append("%s %d" % (lab[s], s + 1) if i - 1 == s else "%s %d-%d" % (lab[s], s + 1, i))
            s = i
    return ", ".join(out)


def sinks_short(sk):
    """labfigs.sink_check's answer in a few words: does a call put each DS sink in the matching blade? A sink the DS
    reading did not find is None (not a miss)."""
    if not sk or (sk.get("up") is None and sk.get("lo") is None):
        return None
    up, lo = sk.get("up"), sk.get("lo")
    if up is not None and lo is not None:
        if up and lo:
            return "both sinks in the matching blades"
        if up:
            return "only the upper sink in its blade"
        if lo:
            return "only the lower sink in its blade"
        return "neither sink in a matching blade"
    name = "upper" if up is not None else "lower"
    ok = up if up is not None else lo
    return "the one sink (%s) %s" % (name, "in its blade" if ok else "outside its blade")


def plural(n, word):
    return "%s %s%s" % ("{:,}".format(n), word, "" if n == 1 else "s")


def clean(s):
    """The DS check's reason as one readable clause: no negative zero."""
    return re.sub(r"-0%", "0%", (s or "").strip())


PNAME = {"no hippocampus": "no CA fields or dentate"}


def pname(p):
    return PNAME.get(p, p) if p else p


def why_text(it):
    """The verdict's reason (labfigs.together's logic, reworded: one level of parentheses, a Miss described by its
    own reason, never 'without clean DSs')."""
    call = it["together"]["call"]
    ds = it.get("ds") or {}
    pl = {k: (it.get(k) or {}).get("placement") for k in ("v5", "v3", "sextant")}
    say = {"v5": "v5", "v3": "v3", "sextant": "Sextant"}
    both = [k for k in ("v5", "v3", "sextant") if pl[k] == "both blades"]
    others = [say[k] for k in both if k != "v5"]
    verb = lambda names: "places" if len(names) == 1 else "place"  # noqa: E731
    if call == "Hit, v5 agrees":
        sk = sinks_short((it.get("v5") or {}).get("sinks"))
        t = "The DS has a sink in each blade and v5 places both blades" + (
            " (its call puts %s)" % sk if sk else "")
        if others:
            t += "; %s %s" % (" and ".join(others), "agrees" if len(others) == 1 else "agree")
        return t + "."
    if call == "Hit, v5 disagrees":
        return "The DS has a sink in each blade and %s %s both blades, but v5's call says %s." % (
            " and ".join(others), verb(others), pname(pl["v5"]) or "nothing")
    if call == "Hit by the DS only":
        return "The DS has a sink in each blade, but no reader places both blades (v5's call: %s)." % (
            pname(pl["v5"]) or "none")
    if call == "Unclear":
        names = [say[k] for k in both]
        return ("The DS check says Miss: %s. But %s %s both blades: the probe may cross the dentate even though its "
                "DSs fail the check." % (clean(ds.get("why")), " and ".join(names), verb(names)))
    if call == "Miss":
        return "The DS check says Miss: %s. No reader places both blades (v5's call: %s)." % (
            clean(ds.get("why")), pname(pl["v5"]) or "none")
    return it["together"].get("why") or ""


FOLDS = json.load(open(HERE.parent.parent / "v3" / "lab_folds.json"))["folds"]


def v3_model(it, rec):
    src = it.get("v3_source") or rec.get("v3_source") or ""
    if "public model" in src:
        return "public"
    return "lab_heldout" if it["mouse"] in FOLDS else "lab_all"


def contacts(xs):
    xs = sorted(set(int(x) for x in xs))
    if not xs:
        return "none"
    return ", ".join(str(x) for x in xs[:-1]) + (" and " if len(xs) > 1 else "") + str(xs[-1])


def ds_lines(it, rec):
    ds = it.get("ds") or {}
    sub = "dsreview" if rec.get("ds_reading") == "dsreview" else "labcheck5"
    sep = load(BASE / "ds" / sub / "sep" / it["key"] / "sep.json") or {}
    res = load(BASE / "ds" / sub / "results" / it["key"] / "result.json") or {}
    out = []
    rows = ds.get("rows") or {}
    where = []
    if rows.get("src") is not None:
        where.append("source at contact %d" % round(rows["src"]))
    sk = [("upper", rows.get("up")), ("lower", rows.get("lo"))]
    sk = [(a, b) for a, b in sk if b is not None]
    if sk:
        where.append("sinks at " + " and ".join("%d (%s)" % (round(b), a) for a, b in sk))
    mp = (sep.get("mua_peak") or {}).get("mua_all") if sep.get("found") else None
    if mp:
        where.append("cells fire most at contact %d" % mp)
    # a Miss can be "not DSs at all": then the events that passed cleaning are candidates, not DSs
    events = "clean DSs" if (ds.get("verdict") or "").startswith("Hit") else "clean candidate events"
    if ds.get("kind") == "ica" and ds.get("ica"):
        ic = ds["ica"]
        out.append("DS profile: the ICA menus' step 3, %s%s%s; %s." % (
            plural(ic["n_ds2"], "DS2"), "; DS1s set aside (4 or fewer)" if ic.get("ds1_rule") else
            ", " + plural(ic["n_ds1"], "DS1"), (", %s kept apart" % plural(ic["n_ds3"], "DS3")) if ic.get("n_ds3") else "",
            "; ".join(where) if where else "no sinks marked"))
        if ds.get("verdict"):
            out.append("DS check (the Miss check DS reading of the whole recording): %s, %s; %s %s over %.0f "
                       "minutes." % (ds["verdict"], clean(ds.get("why")), "{:,}".format(ds.get("n_clean") or 0), events,
                                     ds.get("minutes") or 0))
    elif ds.get("verdict"):
        mins = ds.get("minutes") or (res.get("seconds") or 0) / 60.0
        n = ds.get("n_clean") or 0
        out.append("DS check: %s, %s; %s %s over %.0f minutes%s." % (
            ds["verdict"], clean(ds.get("why")), "{:,}".format(n), events, mins,
            ("; " + "; ".join(where)) if where else ""))
        if sep.get("split"):
            out.append("The DSs split into types: %s, %s and %s (DS2 drawn too)." % (
                plural(sep.get("n_ds1") or 0, "DS1"), plural(sep.get("n_ds2") or 0, "DS2"),
                plural(sep.get("n_ds3") or 0, "DS3")))
    else:
        out.append("No DS reading.")
    lab_bad = sep.get("lab_bad") or res.get("lab_bad") or rec.get("lab_bad") or []
    auto = sep.get("auto_bad") or [a.get("csc") if isinstance(a, dict) else a for a in (res.get("auto_bad") or [])]
    if lab_bad:
        out.append("Bad contacts (x on the picture): the lab list %s%s." % (
            contacts(lab_bad), ("; also found here " + contacts(auto)) if auto else "; no others found"))
    else:
        out.append("Bad contacts (x on the picture): none on the lab list%s." % (
            ("; found here " + contacts(auto)) if auto else "; none found here either"))
    rj = sep.get("rejected") or res.get("rejected") or {}
    if rj:
        out.append("Events dropped before averaging: " + "; ".join("%s (%d)" % (k, n) for k, n in sorted(rj.items()))
                   + ".")
    return out


def main():
    out = {}
    for k, it in SUMM.items():
        rec = RECS[k]
        v5 = load(BASE / "v5pspl" / (k + ".json")) or {}
        v3 = rec.get("v3_call") or (V3NEW.get(k) or {}).get("call")
        mp = load(MAPS / (k + ".json"))
        found = ds_lines(it, rec)
        vm = v3_model(it, rec)
        found.append("v5 (final) down the probe: %s." % (runs(v5.get("layers")) or "not read"))
        found.append("v3 down the probe: %s." % (runs(v3) or "not read"))
        if vm == "public":
            found.append("v3 here is its public model (L-plain-5fold, read December 15): the our-lab model has not "
                         "read this recording.")
        sk5 = sinks_short((it.get("v5") or {}).get("sinks"))
        sk3 = sinks_short((it.get("v3") or {}).get("sinks"))
        if sk5 or sk3:
            found.append("Where the DS sinks fall (within 40 um): v5's call puts %s; v3's puts %s." % (
                sk5 or "nothing measurable", sk3 or "nothing measurable"))
        sx = it.get("sextant")
        found.append(("Sextant (the lab's estimate for this session, not a label): %s." % pname(sx["placement"])) if sx else
                     "No Sextant placement of this session.")
        if it.get("v5"):
            found.append("On average %.0f%% of v5's 50 models give a contact the same layer as their combined call "
                         "(mean probability of the called layer %.0f%%)." % (
                             100 * it["v5"]["agreement"], 100 * it["v5"]["confidence"]))
        # v3 against v5
        a = it.get("v3_vs_v5")
        p3 = (it.get("v3") or {}).get("placement")
        p5 = (it.get("v5") or {}).get("placement")
        if a:
            if p3 == p5 and a["region"] >= 0.5:
                same = "v3 and v5 agree: %s." % pname(p5)
            elif p3 == p5:
                same = "v3 and v5 both say %s, but at different depths." % pname(p5)
            else:
                same = "v3 says %s; v5 says %s." % (pname(p3), pname(p5))
            v3v5 = "%s Same region on %.0f%% of good contacts, same layer on %.0f%%." % (
                same, 100 * a["region"], 100 * a["layer"])
        else:
            v3v5 = "v5 says %s; v3 has no reading of this recording." % pname(p5)
        m = None
        rec_line = None
        if mp:
            b = mp["blades"]
            mm = mp["map"]
            m = dict(p_upper=b["p_upper"], p_lower=b["p_lower"], p_both=b["p_both2"], p_hilus=b["p_hilus"],
                     ap=mm["ap_mm"], ml=mm["ml_mm"], depth=mm["top_depth_mm"],
                     gcl=mp["cell_layers"]["gcl"]["p_cross"], ca1=mp["cell_layers"]["ca1sp"]["p_cross"],
                     png=str(MAPS / (k + ".png")))
            dsv = (it.get("ds") or {}).get("verdict")
            dsw = clean((it.get("ds") or {}).get("why"))
            pb = b["p_both2"]
            both = pb >= 0.5
            if dsv is None:
                rec_line = "No DS reading: the map stands alone."
            elif dsv.startswith("Hit") and both:
                rec_line = "The v5 map and the DS check agree: both blades (map %.0f%%)." % (100 * pb)
            elif dsv.startswith("Hit") and pb >= 0.2:
                rec_line = ("The v5 map is unsure (both blades %.0f%%) where the DSs show a sink in each blade. The DSs "
                            "decide." % (100 * pb))
            elif dsv.startswith("Hit"):
                rec_line = ("They disagree: the DSs show a sink in each blade, but the v5 map gives both blades only "
                            "%.0f%%. For DS work the DSs decide." % (100 * pb))
            elif both:
                # a colon, not parentheses: the reason often carries its own parentheses
                rec_line = ("They disagree. The v5 map puts the probe through both blades (%.0f%%), but the DS check says "
                            "Miss: %s. For DS work the DSs decide." % (100 * pb, dsw))
            else:
                rec_line = ("Neither calls it a hit. The v5 map gives both blades %.0f%%, and the DS check says Miss: "
                            "%s." % (100 * pb, dsw))
            if (p5 == "both blades") != both:
                rec_line += (" The v5 call (slide before) and the map differ here: the call reads each contact, the map "
                             "fits one straight probe through the atlas to all 64 readings.")
            found.append("v5 map: contact 1 at AP %.2f, ML %.2f mm, %.2f mm below bregma; the granule layer crossed with "
                         "%.0f%% probability, the CA1 pyramidal layer with %.0f%%." % (m["ap"], m["ml"], m["depth"],
                                                                                    100 * m["gcl"], 100 * m["ca1"]))
        out[k] = dict(found=found, v3v5=v3v5, map=m, reconcile=rec_line, why=why_text(it), v3_model=vm)
    p = HERE / "data" / "hit_items_v3.json"
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)
    n_map = sum(1 for v in out.values() if v["map"])
    print("wrote", p, len(out), "recordings,", n_map, "with a map")
    for k in list(out)[:2]:
        print(k, json.dumps(out[k], indent=1, ensure_ascii=False)[:2500])


if __name__ == "__main__":
    main()
