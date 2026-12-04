"""PTEN CNO supplement: every number behind the pages, as CSV tables in tables/.

  per_mouse_events.csv      every mouse, both recordings: minutes, DS / BT / IED-class counts, rates and shares (Halo and
                            Strict sets), each mouse's own CNO-against-baseline test and rate ratio
  per_mouse_fast_power.csv  every mouse: Root Canal DS fast power (and BT / IED class where there are 5 or more), the fast
                            power for a standard sink, the DS sink, the layer measures; baseline, CNO and the change
  tests.csv                 every measure through every contrast (one number per mouse, generous, uncorrected)
  event_models.csv          the event-level models (every event, each mouse its own baseline)
  duplicates.csv            every duplicate-stamp run the dedupe resolved (times, CSD sinks, the stamp kept)
"""
import csv
import json
import os

import numpy as np

import cno_lib as L

OUT = os.path.join(L.ROOT, "tables")
os.makedirs(OUT, exist_ok=True)
R = json.load(open(os.path.join(L.DATA, "q_rates.json")))
FR = json.load(open(os.path.join(L.DATA, "q_fast_rc.json")))
SLp = os.path.join(L.DATA, "q_sink_layers.json")
SL = json.load(open(SLp)) if os.path.exists(SLp) else None


def w(name, header, rows):
    with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as fh:
        c = csv.writer(fh)
        c.writerow(header)
        for r in rows:
            c.writerow(["" if (isinstance(v, float) and not np.isfinite(v)) else (round(v, 6) if isinstance(v, float) else v)
                        for v in r])
    print("wrote", name, len(rows))


# ---------------------------------------------------------------- events
rows = []
for wf in ("halo", "strict"):
    S = R["sets"][wf]
    for l in L.LABS:
        for sess in ("base", "cno"):
            c = (S["counts_base"] if sess == "base" else S["counts_cno"])[l]
            mins = (L.BASE_MIN if sess == "base" else L.CNO_MIN)[l]
            key = L.MICE[l]["base_key" if sess == "base" else "cno_key"]
            pm = S["kinds"]["IED"]["per_mouse"][l]
            rows.append([wf, l, L.MICE[l]["subgroup"], L.KO[l], sess, key, mins, c["DS"], c["BT"], c["IED"], c["far"], c["n"],
                         c["DS"] / mins, c["BT"] / mins, c["IED"] / mins, 100.0 * c["IED"] / c["n"],
                         100.0 * (c["BT"] + c["IED"]) / c["n"],
                         pm["p"] if sess == "cno" else "", pm["rr"] if sess == "cno" else "", pm["lo"] if sess == "cno" else "",
                         pm["hi"] if sess == "cno" else ""])
w("per_mouse_events.csv", ["set", "mouse", "group", "ko_pct", "recording", "session_key", "minutes", "DS", "BT", "IED_class",
                           "outside", "all_events", "DS_per_min", "BT_per_min", "IED_per_min", "IED_share_pct",
                           "BT_IED_share_pct", "IED_rate_exact_P", "IED_rate_ratio", "ratio_lo95", "ratio_hi95"], rows)

# ---------------------------------------------------------------- fast power and the rest, per mouse
rows = []
for kind in ("DS", "BT", "IED"):
    K = FR["kinds"][kind]
    for l in L.LABS:
        if l in K["base"]:
            rows.append(["root canal fast power, %s median (dB)" % kind, l, L.MICE[l]["subgroup"], L.KO[l], K["base"][l],
                         K["cno"][l], K["diff"][l], K["per_mouse"].get(l, {}).get("p", float("nan"))])
if SL:
    for name, M in SL["measures"].items():
        for l in L.LABS:
            if l in M["base"] or l in M["cno"]:
                rows.append([M["words"], l, L.MICE[l]["subgroup"], L.KO[l], M["base"].get(l, float("nan")),
                             M["cno"].get(l, float("nan")), M["diff"].get(l, float("nan")), ""])
w("per_mouse_fast_power.csv", ["measure", "mouse", "group", "ko_pct", "baseline", "cno", "cno_minus_baseline",
                               "own_test_P (every event)"], rows)

# ---------------------------------------------------------------- tests
rows = []


def tests_of(measure, block):
    for part in ("within", "diff_tests", "base_tests", "cno_tests"):
        for cid, t in (block.get(part) or {}).items():
            if not isinstance(t, dict) or "p" not in t:
                continue
            rows.append([measure, {"within": "baseline to CNO, paired", "diff_tests": "the change (CNO minus baseline)",
                                   "base_tests": "baseline", "cno_tests": "CNO"}[part], cid, t.get("n", t.get("n_a", "")),
                         t["p"], t.get("test", ""), t.get("effect", float("nan"))])


for wf in ("halo", "strict"):
    for kind, K in R["sets"][wf]["kinds"].items():
        for unit, key in (("per minute", "rate"),):
            blk = {"within": K.get("within"), "diff_tests": K.get("diff_tests"), "base_tests": K.get("base_tests"),
                   "cno_tests": K.get("cno_tests")}
            tests_of("%s %s %s (%s set)" % (kind, "events", unit, wf), blk)
        if "ratio_tests" in K:
            tests_of("%s log2 rate ratio (%s set)" % (kind, wf), {"diff_tests": K["ratio_tests"]})
    for kind, K in R["sets"][wf]["share"].items():
        tests_of("%s share of events (%s set)" % (kind, wf), K)
for kind, K in FR["kinds"].items():
    tests_of("Root Canal fast power, %s" % kind, K)
if SL:
    for name, M in SL["measures"].items():
        tests_of(M["words"], M)
w("tests.csv", ["measure", "comparison", "contrast", "n", "P", "test", "effect (Hedges g, rho or paired dz)"], rows)

# ---------------------------------------------------------------- event-level models
rows = []
for wf in ("halo", "strict"):
    for kind, K in R["sets"][wf]["kinds"].items():
        for model, blk in (K.get("events") or {}).items():
            if not isinstance(blk, dict) or model == "mice":
                continue
            for term, t in blk.items():
                rows.append(["%s per minute (%s set)" % (kind, wf), "Poisson, each mouse its own baseline", model, term,
                             t.get("rr"), t.get("lo"), t.get("hi"), t.get("p"), t.get("df"), t.get("scale")])
for kind, K in FR["kinds"].items():
    for model, blk in (K.get("events") or {}).items():
        for term, t in blk.items():
            rows.append(["Root Canal fast power, %s (dB)" % kind, "mixed model, each mouse its own level and CNO change",
                         model, term, t.get("b"), t.get("lo"), t.get("hi"), t.get("p"), t.get("df"), ""])
if SL:
    for model, blk in (SL.get("fast_std_events") or {}).items():
        for term, t in blk.items():
            rows.append(["fast power for a standard sink (dB)", "mixed model with the sink as a covariate", model, term,
                         t.get("b"), "", "", t.get("p"), t.get("df"), ""])
w("event_models.csv", ["measure", "model", "comparison", "term", "estimate (rate ratio or dB)", "lo95", "hi95", "P",
                       "df", "overdispersion"], rows)

# ---------------------------------------------------------------- duplicates
rows = []
for r in json.load(open(os.path.join(L.DATA, "dedupe_report.json"))):
    rows.append([r["lab"], r["entry"], " ".join("%.6f" % t for t in r["times"]), " ".join("%.3f" % g for g in r["gaps_ms"]),
                 " ".join("%.1f" % s for s in r["sink"]), "%.6f" % r["kept"], r["tie"]])
w("duplicates.csv", ["mouse", "lock_set", "stamps_s", "gaps_ms", "csd_sink_each (more negative = deeper)", "kept_s",
                     "tie (the earlier kept)"], rows)
