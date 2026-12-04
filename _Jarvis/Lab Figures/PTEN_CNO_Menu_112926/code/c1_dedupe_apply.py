"""PTEN CNO supplement, step 1c: the PTEN duplicate-stamp rule (2026-11-19) applied to the CNO Lock sets (the user,
2026-11-29: "Dedupe in the bank"). Spike neighbors under 10 ms apart are one event; in each run the stamp with the
deepest CSD sink (+-2 ms, measured on the VACC by vacc/c1_sinks.py) stays a Spike and the other becomes Garbage, in a new
version of the Confluence set tagged "dedupe". Nothing moves or is deleted. Dry run unless --apply.

Written as this computer's shard (Jarvis_MACHINE=home-14fe, the name every earlier record from this laptop carries), so
Jarvis's sync carries the new versions to the other computers.

  python c1_dedupe_apply.py              dry run: what would change
  python c1_dedupe_apply.py --apply      write the new versions
"""
import json
import os
import sys

os.environ.setdefault("Jarvis_MACHINE", "home-14fe")
APP = r"c:\Users\info\Desktop\JeremyStats\_Jarvis\app"
sys.path.insert(0, APP)
from backend import eventbank, store as storemod  # noqa: E402

APPLY = "--apply" in sys.argv
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
logs = os.path.join(APP, "GUI_logs")
STORE = storemod.Store(logs, auto_stage=False)
B = eventbank.EventBank(logs, STORE)
pairs = {p["entry"]: p for p in json.load(open(os.path.join(HERE, "dedupe_pairs.json")))}
sinks = {s["entry"]: s for s in json.load(open(os.path.join(DATA, "dedupe_sinks.json")))}

report, total = [], 0
for eid, p in pairs.items():
    s = sinks[eid]
    assert s["covered"] == s["n_spike"] == p["n_spike"], (p["lab"], s["covered"], s["n_spike"])
    rec = B.get(eid)
    ev = rec["events"]
    sp = sorted([i for i, e in enumerate(ev) if e.get("label_id") == "spike"], key=lambda i: float(ev[i]["start"]))
    assert len(sp) == p["n_spike"], p["lab"]
    drop = set()
    for run_idx, run_t, rs in zip(p["runs"], p["run_times"], s["runs"]):
        assert [round(t, 6) for t in run_t] == [round(t, 6) for t in rs["times"]], p["lab"]
        for k, i in enumerate(run_idx):
            assert abs(float(ev[i]["start"]) - run_t[k]) < 1e-6
            if k != rs["keep"]:
                drop.add(i)
        report.append({"lab": p["lab"], "entry": eid, "times": run_t,
                       "gaps_ms": [round((b - a) * 1000, 3) for a, b in zip(run_t, run_t[1:])],
                       "sink": [round(x, 3) for x in rs["sink"]], "kept": run_t[rs["keep"]], "tie": rs["tie"]})
    total += len(drop)
    print("%-7s %s runs %2d -> %2d stamps to Garbage (spikes %4d -> %4d)%s" % (
        p["lab"], eid, len(p["runs"]), len(drop), len(sp), len(sp) - len(drop), "" if APPLY or not drop else "  [dry run]"))
    if APPLY and drop:
        new = []
        for i, e in enumerate(ev):
            e = dict(e)
            if i in drop:
                e["label_id"], e["label"] = "garbage", "Garbage"
            new.append(e)
        entry = {k: v for k, v in rec.items() if k not in ("events", "versions", "history", "_sync", "n", "by_label")}
        entry.update(events=new, curated=True, pipeline=(rec.get("source") or {}).get("pipeline") or "The Confluence",
                     added_by="Shahriar Tafti", by_label=None,
                     version_note=("Duplicate stamps marked Garbage (2026-11-29, the PTEN rule of 2026-11-19): %d Spike "
                                   "stamp(s) under 10 ms from a neighbouring Spike were one event written twice. In each "
                                   "run the stamp with the deepest CSD sink (+-2 ms) stays a Spike. No stamp moved." % len(drop)),
                     version_tag="dedupe")
        entry.pop("by_label")
        out = B.add(entry)
        chk = B.get(eid)
        print("     wrote v%s; newest is aligned: %s; spikes now %d" % (
            out.get("version"), bool(chk.get("aligned")),
            sum(1 for e in chk["events"] if e.get("label_id") == "spike")))
json.dump(report, open(os.path.join(DATA, "dedupe_report.json"), "w"), indent=1)
print("runs", len(report), "stamps to Garbage", total, "ties", sum(r["tie"] for r in report), "(applied)" if APPLY else "(dry run)")
