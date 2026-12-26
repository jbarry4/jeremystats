"""Sexton v5, label frames: where each source's published labels sit against the recording's own physiology.

    python -B frames5.py [out.json]

Reads the labels and landmarks of the v3 shards behind every probe v4 admitted (the v4 inventory already refuses
test mice, mutants and manipulated mice). Writes only under the v5 store. Nothing here trains or scores a model.

Per probe (v3 tools/source_offsets.py definitions; on 000638's hand labels these detectors sit within 15 um of the
expert's layers, v3 anchors_measured.csv):
  CA1 side      ripple-power peak (A01) and sorted-unit peak (A14) minus the labelled pyramidale centre
  dentate side  theta-power peak (A04) minus the labelled fissure, hilus landmark (A12) minus the labelled hilus centre
Sign: landmark minus label, so a positive value means the physiology sits deeper than the label says.

Per source: median of mouse medians on the tune half (folds 0 and 1) and on all mice, the spread over probes, and
how well a placement that followed the physiology exactly would agree with the published labels (within one
contact), before and after a per-source correction.
"""
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import sys

import numpy as np

BASE = Path(os.environ["SEXTON4_ROOT"]).resolve().parent.parent
V3CODE = BASE / "sexton_v3" / "code" / "v3"
sys.path.insert(0, str(V3CODE / "tools"))
sys.path.insert(0, str(V3CODE))
from sexton import anchors as ANCH, cfg  # noqa: E402
from anchors_measure import ref_points  # noqa: E402

if cfg.V1 not in sys.path:
    sys.path.insert(0, cfg.V1)
import common as C  # noqa: E402

ROOT4 = Path(os.environ["SEXTON4_ROOT"]).resolve()
SRC3 = Path(os.environ["SEXTON3_ROOT"]).resolve()
OUT = Path(os.environ["SEXTON5_ROOT"]).resolve()
SIDES = {"ca1": (("A01", "sp_center"), ("A14", "sp_center")), "dg": (("A04", "fissure"), ("A12", "hil_center"))}


def admitted():
    inv = json.loads((ROOT4 / "inventory.json").read_text())
    ledger = json.loads((ROOT4 / "ledger.json").read_text())
    out = []
    for r in inv["rows"]:
        k = hashlib.sha256((r["meta"] + ledger["version"]).encode()).hexdigest()
        if ledger["states"][k]["state"] == "done":
            out.append(dict(r, key=k))
    return out


def moved(depth, lay, ca1, dg, refs):
    """Labels moved by ca1 at and above the pyramidale centre and dg at and below the fissure, linear between
    (v3 data.shift_labels); one side's value throughout when only that side has a reference."""
    sp, fis = refs.get("sp_center"), refs.get("fissure")
    if ca1 is None and dg is None:
        return lay.copy()
    if ca1 is None:
        ca1 = dg
    if dg is None:
        dg = ca1
    if sp is not None and fis is not None and fis > sp:
        off = np.interp(depth, [sp, fis], [ca1, dg])
    elif sp is not None:
        off = np.full(len(depth), float(ca1))
    else:
        off = np.full(len(depth), float(dg))
    src = depth - off
    j = np.clip(np.searchsorted(depth, src), 1, len(depth) - 1)
    j = np.where(np.abs(depth[j - 1] - src) <= np.abs(depth[j] - src), j - 1, j)
    pitch = float(np.median(np.diff(depth))) if len(depth) > 1 else 20.
    out = lay[j].copy()
    out[(src < depth[0] - pitch / 2) | (src > depth[-1] + pitch / 2)] = -1
    return out


def hit(p, y, k=1):
    i = np.arange(len(y))
    return np.logical_or.reduce([p == y[np.clip(i + d, 0, len(y) - 1)] for d in range(-k, k + 1)])


def within1(p, y):
    ok = (y >= 0) & (p >= 0)
    return float(hit(p, y)[ok].mean()) if ok.any() else None


def median_of_mice(recs, side):
    per = defaultdict(list)
    for r in recs:
        if r[side] is not None:
            per[r["mouse"]].append(r[side])
    v = np.array([np.median(x) for x in per.values()], float)
    return (float(np.median(v)) if len(v) else None), len(v)


def boot(recs, side, rng, n=2000):
    per = defaultdict(list)
    for r in recs:
        if r[side] is not None:
            per[r["mouse"]].append(r[side])
    v = np.array([np.median(x) for x in per.values()], float)
    if len(v) < 3:
        return None
    b = [np.median(rng.choice(v, len(v))) for _ in range(n)]
    return [float(np.percentile(b, 5)), float(np.percentile(b, 95))]


def main():
    out_file = Path(sys.argv[1]) if len(sys.argv) > 1 else OUT / "frames" / "frames5.json"
    rows = admitted()
    print("admitted", len(rows), flush=True)
    probes = []
    for r in rows:
        d = SRC3 / "shards" / r["source"] / r["unit"]
        with np.load(d / "rows.npz", allow_pickle=False) as z:
            depth, lay = np.asarray(z["depth_um"], float), np.asarray(z["layer"], int)
        refs = ref_points(depth, lay, C.CI)
        try:
            anc = ANCH.anchors_for_dir(str(d))
        except Exception as exc:  # a shard without landmarks counts as missing, never as zero
            print("anchors failed", r["source"], r["unit"], repr(exc), flush=True)
            anc = {}
        rec = dict(source=r["source"], unit=r["unit"], mouse=r["mouse"], fold=int(r["fold"]), tier=r["tier"],
                   pitch=float(np.median(np.diff(depth))) if len(depth) > 1 else None,
                   labelled=int((lay >= 0).sum()), refs=refs,
                   anchors={k: float(v[0]) for k, v in anc.items() if k in ("A01", "A04", "A12", "A14")})
        for side, pairs in SIDES.items():
            got = [rec["anchors"][a] - refs[ref] for a, ref in pairs if a in rec["anchors"] and ref in refs]
            rec[side] = float(np.mean(got)) if got else None
        if "sp_center" in refs and "fissure" in refs:
            rec["label_sp_fissure"] = refs["fissure"] - refs["sp_center"]
        if "A01" in rec["anchors"] and "A04" in rec["anchors"]:
            rec["physio_sp_fissure"] = rec["anchors"]["A04"] - rec["anchors"]["A01"]
        phys = moved(depth, lay, rec["ca1"], rec["dg"], refs)
        rec["agree_published"] = within1(phys, lay) if (rec["ca1"] is not None or rec["dg"] is not None) else None
        rec["_arrays"] = (depth, lay, phys)
        probes.append(rec)
    rng = np.random.default_rng(20261224)
    summary = {}
    for src in sorted({p["source"] for p in probes}):
        group = [p for p in probes if p["source"] == src]
        info = dict(probes=len(group), mice=len({p["mouse"] for p in group}),
                    pitch=float(np.median([p["pitch"] for p in group if p["pitch"]])))
        for half, sel in (("tune", lambda p: p["fold"] <= 1), ("all", lambda p: True)):
            g = [p for p in group if sel(p)]
            for side in ("ca1", "dg"):
                med, n = median_of_mice(g, side)
                vals = [p[side] for p in g if p[side] is not None]
                info[f"{half}_{side}_um"] = med
                info[f"{half}_{side}_mice"] = n
                info[f"{half}_{side}_ci"] = boot(g, side, rng)
                info[f"{half}_{side}_probe_iqr"] = ([float(np.percentile(vals, 25)), float(np.percentile(vals, 75))]
                                                    if vals else None)
                info[f"{half}_{side}_probe_sd"] = float(np.std(vals)) if len(vals) > 1 else None
        both = [p for p in group if p["ca1"] is not None and p["dg"] is not None]
        info["probes_with_both_sides"] = len(both)
        lab = [p["label_sp_fissure"] for p in group if "label_sp_fissure" in p]
        phy = [p["physio_sp_fissure"] for p in group if "physio_sp_fissure" in p]
        info["label_sp_fissure_median"] = float(np.median(lab)) if lab else None
        info["physio_sp_fissure_median"] = float(np.median(phy)) if phy else None
        # A placement that followed each probe's physiology exactly, scored against the published labels and
        # against labels moved by one correction for the whole source (from the tune half).
        ca1_s, dg_s = info["tune_ca1_um"], info["tune_dg_um"]
        agree_pub, agree_src = [], []
        for p in group:
            if p["agree_published"] is None:
                continue
            depth, lay, phys = p["_arrays"]
            agree_pub.append(p["agree_published"])
            src_lab = moved(depth, lay, ca1_s, dg_s, p["refs"])
            a = within1(phys, src_lab)
            if a is not None:
                agree_src.append(a)
        info["physiology_vs_published_within1"] = float(np.mean(agree_pub)) if agree_pub else None
        info["physiology_vs_source_corrected_within1"] = float(np.mean(agree_src)) if agree_src else None
        info["probes_scored"] = len(agree_pub)
        summary[src] = info
        print(f"{src:22s} probes {info['probes']:4d} pitch {info['pitch']:5.1f} | tune CA1 {info['tune_ca1_um']} "
              f"(mice {info['tune_ca1_mice']}, CI {info['tune_ca1_ci']}, probe SD {info['tune_ca1_probe_sd']}) "
              f"DG {info['tune_dg_um']} (mice {info['tune_dg_mice']}, CI {info['tune_dg_ci']}, probe SD "
              f"{info['tune_dg_probe_sd']}) | all CA1 {info['all_ca1_um']} DG {info['all_dg_um']} | sp-fissure "
              f"label {info['label_sp_fissure_median']} physio {info['physio_sp_fissure_median']} | physiology "
              f"vs published {info['physiology_vs_published_within1']} vs source-corrected "
              f"{info['physiology_vs_source_corrected_within1']} ({info['probes_scored']} probes)", flush=True)
    for p in probes:
        p.pop("_arrays")
    out_file.parent.mkdir(parents=True, exist_ok=True)
    tmp = out_file.with_suffix(".tmp")
    tmp.write_text(json.dumps(dict(made_by="v5/code/frames5.py", sign="landmark minus label: + means deeper",
                                   summary=summary, probes=probes), indent=1))
    os.replace(tmp, out_file)
    print("wrote", out_file, flush=True)


if __name__ == "__main__":
    main()
