# -*- coding: utf-8 -*-
"""Prospector v2, step 1: the KCNT1 training set.

Every Locked KCNT1 pool except the exclusions in
_Jarvis/app/tools/PROSPECTOR_TRAINING_NOTES.md (m310). For each pool:
  - the pooled curation set's events and the people's final labels
    (spike = 1, garbage = 0; flags and anything else left out);
  - both of Prospector's reads of every event, through the same sweep path
    Panning uses (so a pool already swept on this machine costs nothing);
  - the shipped Prospector's score and call for every event, and who made
    each final label (a person, or Prospector's call left standing).
Nothing here writes a label, a set or a bank version.

    python build_kcnt1.py      -> out/kcnt1_dataset.json (+ the read paths)
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
APP = os.path.abspath(os.path.join(HERE, "..", "..", "_Jarvis", "app"))
sys.path.insert(0, APP)
os.chdir(APP)
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace",
                           line_buffering=True)
except Exception:                                        # noqa: BLE001
    pass
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
T0 = time.time()
EXCLUDE_MICE = {"310"}          # PROSPECTOR_TRAINING_NOTES.md, 2026-11-27


def log(m):
    print("[%6.0f s] %s" % (time.time() - T0, m), flush=True)


class QuietJob:
    """A job nobody watches: a cluster read (vaccrun) needs one."""
    _cancel = False
    _stop = False
    id = "prospector-v2-build"

    def check(self):
        return None

    def cancel(self):
        return None

    def __getattr__(self, name):
        return lambda *a, **k: None


def main():
    log("loading Jarvis")
    from backend import app as A
    from backend import prospector as P
    from backend import versions as V
    from backend import curation as C
    from backend import cfc

    # The read each sweep uses: catch the path it looks for.
    seen = {}
    real_load = P.load_block

    def spy(path, read_fams):
        seen["path"] = path
        return real_load(path, read_fams)
    P.load_block = spy

    locked = {}
    for rec in A.BANK.all():
        if (rec.get("type") or "") != "pooled":
            continue
        if not str(rec.get("project") or "").startswith("KCNT1"):
            continue
        if str(rec.get("mouse")) in EXCLUDE_MICE:
            continue
        named = V.label_rows(rec.get("versions") or [])
        if any(v.get("aligned") for v, _ in named):
            locked[rec.get("gid")] = rec
    log("%d Locked KCNT1 pools after exclusions" % len(locked))

    sets = [s for s in A.CURATE.all()
            if C.kind_of(s.get("kind")) == "pooled" and s.get("gid") in locked]
    out = []
    for s in sorted(sets, key=lambda s: str(s.get("session_label") or s.get("name"))):
        gid, kind = s["gid"], s["kind"]
        cur = A.CURATE.get(gid, kind)
        prog = C.Curation.progress(cur) if hasattr(C, "Curation") else None
        label = cur.get("session_label") or cur.get("name")
        log("sweep (read if needed) %s" % label)
        seen.clear()
        t1 = time.time()
        sw = P.sweep(A.PROSPECTOR, A.CURATE, A.BANK, A._tf_open, gid, kind,
                     cfc.Job({"tool": "prospector-v2-build"}, []),
                     read_remote=A._pr_read_vacc(gid))
        vocab = {l["id"]: l for l in C.vocabulary("pooled")}
        vocab.update({l["id"]: l for l in (cur.get("labels") or [])})
        events = sorted(cur.get("events") or [], key=lambda e: float(e["start"]))
        rows = []
        for e, r in zip(events, sw["rows"]):
            assert e["id"] == r["id"]
            lab = e.get("label")
            v = vocab.get(lab) or {}
            y = 1 if lab == "spike" or (v.get("good") and not v.get("flagged")) \
                else 0 if lab == "garbage" else None
            rows.append({"id": e["id"], "t": float(e["start"]), "label": lab,
                         "y": y, "by": e.get("by"),
                         "origin": e.get("origin"),
                         "shipped_p": r["p"], "shipped_call": r["label"],
                         "readable": r["readable"]})
        n1 = sum(1 for r in rows if r["y"] == 1)
        n0 = sum(1 for r in rows if r["y"] == 0)
        log("  %d events, %d spike, %d garbage, %d other; read %s in %.0f s"
            % (len(rows), n1, n0, len(rows) - n1 - n0,
               "from cache" if sw.get("cached") else "fresh", time.time() - t1))
        out.append({"gid": gid, "kind": kind, "label": label,
                    "mouse": locked[gid].get("mouse"),
                    "entry_id": locked[gid]["id"],
                    "read_path": seen.get("path"), "families": sw["families"],
                    "t_spike": sw["policy"]["t_spike"],
                    "run_id": sw["run_id"], "rows": rows})
    with open(os.path.join(OUT, "kcnt1_dataset.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh)
    log("saved %d pools" % len(out))


if __name__ == "__main__":
    main()
