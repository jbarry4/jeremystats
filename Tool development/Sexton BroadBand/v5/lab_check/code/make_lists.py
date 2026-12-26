"""Lab check (2026-12-24): which recordings the v5 placement decks cover, and where their data are.

    python -I make_lists.py

The user's request (2026-12-24): a PowerPoint with v5 showing the final DS profile of the PTEN mice in the most recent
ICA menus and where Sexton v5 thinks they are, then the PTEN mice that have not been processed; then the same for the
KCNT1 mice, the green and yellow ones on the curation grid first (Locked, Panning done, RY Review), then the rest;
compare what v3 and v5 say. Reading only: nothing here trains or tunes anything (constitution 2.6: mutants are read
with frozen models only, at the user's request; see GOAHEAD).

Writes ../data/recordings.json (every recording in the decks) and ../data/new16.json (the KCNT1 recordings that have
no DS reading yet, for the Miss check v2 extract and analyze steps on the VACC).
"""
import csv
import json
import os

import openpyxl

HERE = os.path.dirname(os.path.abspath(__file__))
V5 = os.path.dirname(os.path.dirname(HERE))
SB = os.path.dirname(V5)
DSR = os.path.join(SB, "v3", "ds_review", "data", "list_full.json")
KCSV = os.path.join(SB, "v3", "miss_check", "data", "kcnt1.csv")
ROOT = os.path.dirname(SB)
SURVEY = os.path.join(os.path.dirname(ROOT), "KCNT1 Post Jarvis Analysis", "Age Based EEG analysis",
                      "Recording Age Survey", "KCNT1_H3_Curation_Priority_121026.xlsx")
OUT = os.path.join(os.path.dirname(HERE), "data")
GOAHEAD = ("the user, 2026-12-24: v5 placement decks for the PTEN mice of the ICA menus, the PTEN mice not yet "
           "processed and the KCNT1 H3 grid, compared with v3; reading with frozen models only, nothing trains")

# The 16 mice of the ICA menus (DS Signatures: 7 controls, 9 PTEN KO; m6 out), each with the session the menus used.
ICA = {"m26": "s2", "m61": "s1", "m60": "s1", "m59": "s4", "m22": "s3", "m21": "s2", "m2": "s3",
       "m8": "s2", "m33": "s4", "m1": "s2", "m13": "s2", "m28": "s2", "m7": "s2", "m3": "s2", "m5": "s2", "m34": "s5"}
ICA_ORDER = ["m26", "m61", "m60", "m59", "m22", "m21", "m2", "m8", "m33", "m1", "m13", "m28", "m7", "m3", "m5", "m34"]
# PTEN mice on the DS sheet that no ICA menu holds (their baseline session). m6 stays out (the lab, 2026-11-17).
UNPROCESSED = ["m51", "m23", "m24", "m46", "m47", "m10", "m11", "m29", "m30", "m41", "m44", "m53", "m56", "m48", "m55"]
STATUS_RANK = {"Locked": 0, "Panning done": 1, "RY Review": 2, "Curating": 3, "Listed, not started": 4,
               "Not on sheet": 5}


def unc(vacc_path):
    return "\\\\netfiles03.uvm.edu\\bigdata_jbarry\\" + vacc_path.split("/netfiles/bigdata_jbarry/", 1)[1].replace("/", "\\")


def vacc(unc_path):
    return "/netfiles/bigdata_jbarry/" + unc_path.split("bigdata_jbarry\\", 1)[1].replace("\\", "/")


def main():
    dsr = {r["key"]: r for r in json.load(open(DSR, encoding="utf-8"))}
    by_ms = {(r["mouse"], r["session"]): r for r in dsr.values()}
    bad = {}
    with open(KCSV, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            try:
                m, s = "m%d" % int(float(row["Mouse ID"])), "s%d" % int(float(row["Session"]))
            except (TypeError, ValueError):
                continue
            b = (row.get("Bad Channel") or "").strip()
            bad[(m, s)] = sorted({int(float(x)) for x in b.replace(";", ",").split(",") if x.strip()}) if b else []
    recs = []

    def from_dsr(r, deck, part, order, extra=None):
        d = {"key": r["key"], "deck": deck, "part": part, "order": order, "project": r["project"],
             "genotype": r["genotype"], "group": r["group"], "mouse": r["mouse"], "session": r["session"],
             "cond": r["cond"], "vacc_path": r["vacc_path"], "unc_path": unc(r["vacc_path"]),
             "lab_bad": r.get("lab_bad") or [], "sheet": r.get("sheet"), "listing": r.get("listing"),
             "v3_call": None if r.get("call_missing") else r.get("call"), "v3_source": r.get("call_source"),
             "ds_reading": "dsreview", "data_dir": "dsreview/data/" + r["key"]}
        d.update(extra or {})
        return d

    for i, m in enumerate(ICA_ORDER):
        r = by_ms[(m, m + ICA[m])]
        recs.append(from_dsr(r, "PTEN", "ica", i, {"ica_group": "control" if i < 7 else "PTEN KO"}))
    for i, m in enumerate(UNPROCESSED):
        cands = [r for (mm, s), r in by_ms.items() if mm == m and r["project"] == "PTEN" and r["cond"] == "base"]
        if len(cands) != 1:
            raise SystemExit("expected one baseline session for %s, found %d" % (m, len(cands)))
        recs.append(from_dsr(cands[0], "PTEN", "unprocessed", i))

    wb = openpyxl.load_workbook(SURVEY, read_only=True, data_only=True)
    grid = []
    for name in ("Locked now", "Priority order"):
        rows = list(wb[name].iter_rows(values_only=True))
        head = list(rows[0])
        for row in rows[1:]:
            if not row or row[head.index("Mouse")] is None:
                continue
            g = dict(zip(head, row))
            grid.append(g)
    seen = set()
    new16 = []
    for g in grid:
        m = "m%s" % str(g["Mouse"]).strip()
        s = str(g["Session"]).strip()
        s = "nan" if s in ("None", "", "nan") else s
        if (m, s) in seen:
            continue
        seen.add((m, s))
        status = g.get("Current status") or "Locked"
        status = "Curating" if status.startswith("Curating") else status
        geno = str(g["Genotype"]).strip()
        extra = {"grid_status": status, "grid_rank": STATUS_RANK[status], "age_wk": float(g["Age (wk)"]),
                 "age_bin": g["Age bin"]}
        part = "green_yellow" if STATUS_RANK[status] <= 2 else "rest"
        r = by_ms.get((m, m + s))
        if r is not None:
            d = from_dsr(r, "KCNT1", part, 0, extra)
        else:
            path = g["Path"]
            key = "kcnt1_%s_%s_%s" % (geno.lower(), m, s)
            d = {"key": key, "deck": "KCNT1", "part": part, "order": 0, "project": "KCNT1", "genotype": geno,
                 "group": "KCNT1 " + geno, "mouse": m, "session": m + s, "cond": "awake", "vacc_path": vacc(path),
                 "unc_path": path, "lab_bad": bad.get((m, s), []), "sheet": None, "listing": status,
                 "v3_call": None, "v3_source": None, "ds_reading": "labcheck5", "data_dir": "labcheck5/data/" + key}
            d.update(extra)
            new16.append({k: d[k] for k in ("key", "project", "genotype", "cond", "mouse", "session", "vacc_path",
                                             "lab_bad")} | {"name": "KCNT1 %s %s %s" % (geno, m, s)})
        recs.append(d)
    gk = [r for r in recs if r["deck"] == "KCNT1"]
    gk.sort(key=lambda r: (r["grid_rank"], ["WT", "Het", "Hom"].index(r["genotype"]), r["age_wk"]))
    for i, r in enumerate(gk):
        r["order"] = i
    for r in recs:
        r["goahead"] = GOAHEAD
    os.makedirs(OUT, exist_ok=True)
    json.dump(recs, open(os.path.join(OUT, "recordings.json"), "w", encoding="utf-8"), indent=1)
    json.dump(new16, open(os.path.join(OUT, "new16.json"), "w", encoding="utf-8"), indent=1)
    n = {}
    for r in recs:
        n[(r["deck"], r["part"])] = n.get((r["deck"], r["part"]), 0) + 1
    print(n, "new for the VACC:", len(new16))
    print("no v3 reading:", [r["key"] for r in recs if r["v3_call"] is None])


if __name__ == "__main__":
    main()
