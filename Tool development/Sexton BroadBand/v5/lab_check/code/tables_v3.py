# -*- coding: utf-8 -*-
"""Tables for the version 3 lab-check decks (2026-12-24, after /loop tick 8): the final v5 (pspl). Public data only.

    python tables_v3.py

Writes ../data/coarse_table_v3.json (results/coarse_pspl.json, report half, every source) and
../data/span_table_v3.json (results/h3true_s10_summary_pspl.json from v5/code/h3sum.py, report half; arms pns and
pspl, true and full views, offsets 440, 640 and 840 um), in the formats deck5.js reads for its "_v2" tables.
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
RES = HERE.parent / "results"


def main():
    c = json.loads((RES / "coarse_pspl.json").read_text())
    out = {p: c["protocols"][p]["report"]["all"] for p in ("known_lab", "new_lab_ibl", "new_lab_allen")}
    out["_source"] = ("results/coarse_pspl.json, report half, 10 seeds, physiological frame (pspl, the final v5: "
                      "8 spans of 900 to 1,600 um per public probe + gain and noise copies)")
    (HERE / "data" / "coarse_table_v3.json").write_text(json.dumps(out, indent=1))

    s = json.loads((RES / "h3true_s10_summary_pspl.json").read_text())
    span = {}
    for arm in ("pns", "pspl"):
        for off in (440, 640, 840):
            for view in ("full", "true"):
                for pr in ("known", "ibl", "allen"):
                    v = s["%s|%d|%s|%s|report" % (arm, off, view, pr)]
                    span["%s|%d|%s|%s" % (arm, off, view, pr)] = dict(
                        layers=round(v["l_within1"][0], 1), regions=round(v["r_within1"][0], 1), n=v["l_within1"][1],
                        ca1_top=round(v["ca1_called_top"][0], 1), both=round(v["both_called"][0], 1))
    span["_source"] = ("results/h3true_s10_summary_pspl.json (h3true5.py pooled by v5/code/h3sum.py, 10 seeds, report "
                       "half): public test probes cut to a 64-contact span (1,260 um), the span's top 440, 640 or 840 um "
                       "above the middle of the labeled upper molecular layer; true = features computed on the span "
                       "alone, full = the same contacts read inside the full window")
    (HERE / "data" / "span_table_v3.json").write_text(json.dumps(span, indent=1))
    for k in ("pns|640|true|known", "pspl|640|true|known", "pspl|640|true|ibl", "pspl|640|true|allen"):
        print(k, span[k])
    print({p: (out[p]["r_within1"]["mean"], out[p]["recall|hilus"]["mean"]) for p in ("known_lab", "new_lab_ibl", "new_lab_allen")})


if __name__ == "__main__":
    main()
