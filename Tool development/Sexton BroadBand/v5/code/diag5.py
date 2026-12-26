"""Sexton v5 error anatomy, in either label frame.

    python -B diag5.py --arms phys10 --splits ibl allen f0 f1 --frame physio --label d_phys10 [--tgain 0 --tmode order]

Per probe: within one contact overall and by region (CA1 side, dentate side, CA3/CA2, outside the hippocampus),
the best single shift of the calls (an upper bound for any per-probe offset correction), and the probe's own
landmark-minus-label offsets from frames5.json (CA1 and dentate side). Per source: confusion matrix, region scores,
the per-probe oracle, and how the best shift follows the landmark offset (does the model follow the physiology
where the label departs from it?). Reads runs and labels; writes only under the v5 store.
"""
import argparse
from collections import defaultdict
import json

import numpy as np

import v5path
from v5path import OUT
from cohort import load, split
from score import metrics
from io4 import write
from bench5 import probs, shifted
from decode5 import decode
from relabel5 import FRAMES, frame

SHIFTS = np.arange(-200, 201, 20)
REGIONS = {"ca1_side": (2, 3, 4, 5, 6), "dentate_side": (7, 8, 9, 10), "ca3_ca2": (11, 12), "outside": (0, 1, 13, 14, 15)}


def refs(seq, d):
    """Pyramidale centre (first run of class 4) and fissure (between the first slm run and the ml_up below it)."""
    out = {}
    sp = np.flatnonzero(seq == 4)
    if len(sp):
        run = np.split(sp, np.where(np.diff(sp) > 1)[0] + 1)[0]
        out["sp"] = float(d[run].mean())
    slm = np.flatnonzero(seq == 6)
    if len(slm):
        run = np.split(slm, np.where(np.diff(slm) > 1)[0] + 1)[0]
        below = np.flatnonzero((seq == 7) & (np.arange(len(seq)) > run[-1]))
        if len(below):
            out["fissure"] = .5 * float(d[run[-1]] + d[below[0]])
    return out


def hit(p, y, k=1):
    i = np.arange(len(y))
    return np.logical_or.reduce([p == y[np.clip(i + d, 0, len(y) - 1)] for d in range(-k, k + 1)])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", nargs="+", required=True)
    ap.add_argument("--splits", nargs="+", required=True)
    ap.add_argument("--frame", choices=FRAMES, default="published")
    ap.add_argument("--label", required=True)
    ap.add_argument("--tgain", type=float, default=0.)
    ap.add_argument("--tmode", choices=("scale", "order"), default="order")
    a = ap.parse_args()
    rows = frame(load(), a.frame)
    land, anchors = {}, {}
    fr = OUT / "frames" / "frames5.json"
    if fr.exists():
        for p in json.loads(fr.read_text())["probes"]:
            land[(p["source"], p["unit"])] = (p["ca1"], p["dg"])
            anchors[(p["source"], p["unit"])] = p["anchors"]
    out = dict(arms=a.arms, frame=a.frame, tgain=a.tgain, tmode=a.tmode, splits={})
    for name in a.splits:
        _, _, dev = split(rows, name)
        p, trans, n = probs(a.arms, name, dev)
        conf = defaultdict(lambda: np.zeros((16, 16), int))
        recs = []
        for r in dev:
            d, y = r["depth"], r["y"]
            pred = decode(p[r["key"]], d, trans, a.tgain, a.tmode)
            ok = y >= 0
            np.add.at(conf[r["source"]], (y[ok], pred[ok]), 1)
            near = hit(pred, y)
            reg = {k: (float(near[ok & np.isin(y, v)].mean()) if (ok & np.isin(y, v)).any() else None)
                   for k, v in REGIONS.items()}
            table = [metrics(decode(shifted(p[r["key"]], d, s), d, trans, a.tgain, a.tmode), y, d)["within1"]
                     for s in SHIFTS]
            ca1, dg = land.get((r["source"], r["unit"]), (None, None))
            anc = anchors.get((r["source"], r["unit"]), {})
            rp, rl = refs(pred, d), refs(y, d)
            versus = {}
            for ref, aid in (("sp", "A01"), ("sp", "A14"), ("fissure", "A04")):
                if aid in anc:
                    if ref in rp:
                        versus[f"call_{ref}_minus_{aid}"] = rp[ref] - anc[aid]
                    if ref in rl:
                        versus[f"label_{ref}_minus_{aid}"] = rl[ref] - anc[aid]
            recs.append(dict(source=r["source"], unit=r["unit"], mouse=r["mouse"], fold=r["fold"],
                             within1=float(near[ok].mean()), regions=reg, best_shift=int(SHIFTS[int(np.argmax(table))]),
                             oracle=float(max(table)), table=[round(t, 4) for t in table],
                             landmark_ca1=ca1, landmark_dg=dg, frame_um=r.get("frame_um", 0.), versus=versus,
                             contacts=int(ok.sum()), pitch=float(np.median(np.diff(d)))))
        info = {}
        for src in sorted({x["source"] for x in recs}) + ["all"]:
            g = [x for x in recs if src in ("all", x["source"])]
            t = np.array([x["table"] for x in g])
            e = dict(probes=len(g), within1=float(np.mean([x["within1"] for x in g])),
                     oracle_probe=float(np.mean([x["oracle"] for x in g])),
                     oracle_source=float(t.mean(0).max()), oracle_source_shift=int(SHIFTS[int(t.mean(0).argmax())]),
                     regions={k: float(np.mean([x["regions"][k] for x in g if x["regions"][k] is not None]))
                              for k in REGIONS if any(x["regions"][k] is not None for x in g)})
            # Does the best shift of the calls follow the probe's landmark offset? A positive landmark offset L
            # means the physiology sits L um deeper than the (moved) label. Calls that follow the physiology sit
            # L um deeper too, so they are best read shifted by +L (bench5.shifted reads the calls s um further
            # down): a slope near 1 means the model follows the physiology where the label departs from it.
            for side in ("landmark_ca1", "landmark_dg"):
                pairs = [(x[side] - x["frame_um"], x["best_shift"]) for x in g
                         if x[side] is not None and abs(x[side]) < 300]
                if len(pairs) >= 8:
                    u, v = np.array(pairs, float).T
                    e[side] = dict(n=len(pairs), corr=float(np.corrcoef(u, v)[0, 1]),
                                   slope=float(np.polyfit(u, v, 1)[0]), median_landmark=float(np.median(u)),
                                   median_best_shift=float(np.median(v)))
            # Who sits closer to the recording's own landmarks, the calls or the labels? Median absolute
            # difference over probes where both exist (detector outliers beyond 300 um left out).
            for key in ("sp_minus_A01", "sp_minus_A14", "fissure_minus_A04"):
                pairs = [(x["versus"]["call_" + key], x["versus"]["label_" + key]) for x in g
                         if "call_" + key in x["versus"] and "label_" + key in x["versus"]
                         and abs(x["versus"]["label_" + key]) < 300 and abs(x["versus"]["call_" + key]) < 300]
                if len(pairs) >= 8:
                    c, l = np.array(pairs, float).T
                    e["versus_" + key] = dict(n=len(pairs), call_mad=float(np.median(np.abs(c))),
                                              label_mad=float(np.median(np.abs(l))),
                                              call_median=float(np.median(c)), label_median=float(np.median(l)),
                                              call_label_mad=float(np.median(np.abs(c - l))))
            if src != "all":
                e["confusion"] = conf[src].tolist()
            info[src] = e
            print(f"{a.label} {name:5s} {src:16s} n={e['probes']:4d} w1={100*e['within1']:.1f} "
                  f"oracle_probe={100*e['oracle_probe']:.1f} oracle_source={100*e['oracle_source']:.1f}"
                  f"@{e['oracle_source_shift']} regions " +
                  " ".join(f"{k}={100*v:.1f}" for k, v in e["regions"].items()) +
                  "".join(f" | {s}: r={e[s]['corr']:.2f} slope={e[s]['slope']:.2f} n={e[s]['n']}"
                          for s in ("landmark_ca1", "landmark_dg") if s in e) +
                  "".join(f" | {k[8:]}: call {e[k]['call_mad']:.0f} label {e[k]['label_mad']:.0f} (median call "
                          f"{e[k]['call_median']:.0f}, label {e[k]['label_median']:.0f}) n={e[k]['n']}"
                          for k in ("versus_sp_minus_A01", "versus_sp_minus_A14", "versus_fissure_minus_A04")
                          if k in e), flush=True)
        out["splits"][name] = dict(members=n, sources=info, probes=recs)
    write(OUT / "bench" / f"{a.label}.json", out)


if __name__ == "__main__":
    main()
