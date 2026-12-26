"""Collect the v3 Localizer readings of the lab check (2026-12-24) into data/v3_new.json. Reading only.

The 19 KCNT1 recordings with no v3 reading were read by the Sexton Localizer (bundle Lab-S-4fold, mode full, the
reading the 12-17 Miss check used; localize_batch.py with the user's go-ahead). This maps each batch row back to its
recording key and stores the call (one class per contact, CSC1 first).

    python v3_collect.py
"""
import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
LOC = Path(__file__).resolve().parents[3] / "Sexton Localizer" / "localizations"


def main():
    todo = {t["name"]: t["key"] for t in json.load(open(HERE / "data" / "v3_todo.json", encoding="utf-8"))}
    out = {}
    for f in sorted(LOC.glob("batch_20261224-*.csv")):
        for row in csv.DictReader(open(f, encoding="utf-8")):
            key = todo.get(row["name"])
            rid = (row.get("result_id") or "").strip()
            if not key or not rid:
                continue
            p = LOC / rid / "localization.json"
            if not p.exists():
                continue
            d = json.load(open(p, encoding="utf-8"))
            r = d["result"]
            call = [r["classes"][i] for i in r["path"]]
            if len(call) != 64:
                continue
            out[key] = dict(call=call, result_id=rid, sentence=row.get("sentence"),
                            source="Sexton v3, our-lab model (Lab-S-4fold, every member; this KCNT1 mouse was not "
                                   "among its training mice; Localizer 12-24)",
                            goahead=(d.get("options") or {}).get("goahead"))
    tmp = HERE / "data" / "v3_new.tmp"
    tmp.write_text(json.dumps(out, indent=1), encoding="utf-8")
    tmp.replace(HERE / "data" / "v3_new.json")
    print(len(out), "of", len(todo), "v3 readings collected")


if __name__ == "__main__":
    main()
