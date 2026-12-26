"""Sexton v5, label trust: scores split by whether each probe's published labels agree with its own physiology.

    python -B trust5.py <results dir> <bench label> [published|physio] [out.json]

Inference results only (a bench5 per-probe file), no model is run and nothing is trained or tuned.
Per probe, frames5.py measured landmark minus label on the published labels (+ = the physiology sits deeper):
  CA1 side      ripple-power peak and sorted-unit peak against the labelled pyramidale centre
  dentate side  theta-power peak against the labelled fissure, hilus landmark against the labelled hilus centre
These detectors sit within 15 um of the expert's layers on the hand-labelled 000638 probes (v3 anchors_measured).
In the physiological frame the scored labels were moved by the pre-registered offset of relabel5.py, so the
disagreement that remains is the measured value minus that offset.

Groups (each probe in exactly one):
  agree       both sides measured, both within 100 um
  partial     measured sides within 150 um, but not "agree"
  gross       a measured side more than 150 um away
  unmeasured  no landmark found on either side
Constitution 3.4: these detectors never become ground truth. The split is a diagnostic for the user's choice of
yardstick; the reported protocols still score every probe.
"""
import json
from pathlib import Path
import sys

import numpy as np

# relabel5.py: v3's pre-registered table (sha256 0b9a735f...), labels moved this many um (negative = shallower)
PHYSIO = {"allen_vbn": -50., "allen_vc_raw": -150., "openscope_dandi": -40.}
SPLITS = ("ibl", "allen", "f0", "f1", "f2", "f3", "f4")
GROUPS = ("agree", "partial", "gross", "unmeasured")


def group(ca1, dg):
    sides = [abs(v) for v in (ca1, dg) if v is not None]
    if not sides:
        return "unmeasured"
    if max(sides) > 150:
        return "gross"
    if len(sides) == 2 and max(sides) <= 100:
        return "agree"
    return "partial"


def summary(rows):
    if not rows:
        return None
    return dict(probes=len(rows), mice=len({r["mouse"] for r in rows}),
                within1=round(100 * float(np.mean([r["within1"] for r in rows])), 2),
                within40=round(100 * float(np.mean([r["within40"] for r in rows])), 2))


def main(argv):
    res, label = Path(argv[0]), argv[1]
    frame = argv[2] if len(argv) > 2 else "physio"
    bench = json.loads((res / f"{label}_probes.json").read_text())
    meta = json.loads((res / "meta5.json").read_text())
    fr = json.loads((res / "frames" / "frames5.json").read_text())
    probes = {p["unit"]: p for p in fr["probes"]}
    out = dict(made_by="trust5.py", bench=label, frame=frame, physio_offsets=PHYSIO, splits={})
    for split in SPLITS:
        rows = []
        for r in bench.get(split, []):
            p = probes.get(meta[r["key"]]["unit"], {})
            off = PHYSIO.get(r["source"], 0.) if frame == "physio" else 0.
            ca1 = None if p.get("ca1") is None else float(p["ca1"]) - off
            dg = None if p.get("dg") is None else float(p["dg"]) - off
            rows.append(dict(r, ca1=ca1, dg=dg, group=group(ca1, dg)))
        block = {}
        halves = dict(all=rows, tune=[r for r in rows if r["fold"] in (0, 1)],
                      report=[r for r in rows if r["fold"] in (2, 3, 4)])
        for half, hr in halves.items():
            for src in sorted({r["source"] for r in hr}) + ["all"]:
                g = [r for r in hr if src == "all" or r["source"] == src]
                block.setdefault(half, {})[src] = dict(
                    every=summary(g), trusted=summary([r for r in g if r["group"] != "gross"]),
                    **{k: summary([r for r in g if r["group"] == k]) for k in GROUPS})
        out["splits"][split] = block
    return out


def show(out):
    print(f"{out['bench']} ({out['frame']} frame): within one contact / within 40 um, probes")
    for split, block in out["splits"].items():
        for half in ("report", "all"):
            for src, v in block.get(half, {}).items():
                cells = []
                for k in ("every", "agree", "partial", "gross", "unmeasured", "trusted"):
                    s = v[k]
                    cells.append(f"{k} {s['within1']:5.1f}/{s['within40']:5.1f} n={s['probes']:3d}" if s else f"{k}   -")
                print(f"{split:5s} {half:6s} {src[:15]:15s} " + " | ".join(cells))
        print()


if __name__ == "__main__":
    result = main(sys.argv[1:])
    show(result)
    if len(sys.argv) > 4:
        Path(sys.argv[4]).write_text(json.dumps(result, indent=1))
