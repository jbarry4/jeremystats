# -*- coding: utf-8 -*-
"""Cross-sections for the v5 hit-check decks, drawn with Sexton v4's atlas projection (2026-12-24, the user: "generate
a newer version of the slides where you have the probe in a crosssection visualized ... using the more modern
visualizer").

Step 1, --paths: for every recording, the v5 map's posterior over straight probes (map5.posterior: the same
candidates, scores and weights as the maps and the decks' numbers), summarized for the viewer:
  - the most likely line and its 64 contacts (CCF um, contact 1 at the top, v2's line_points geometry);
  - the competing paths, aggregated per view the way the viewer aggregates its own haze (one stroke per position
    across the view and top depth: coronal, lateral position; sagittal, AP position; tilt and stretch averaged by
    weight), keeping paths above 0.2% of the best one as the viewer does (the share of the posterior kept is logged);
  - an atlas check: the classes of the viewer's 25 um volume at the best line's contacts against the map's own atlas.
Step 2, --render: one page composed from v4's viewer files (atlas.js, anatomy.html, results/volume.json; read only,
never changed) draws each recording's coronal and sagittal reslices along the line with the viewer's own section
code, and Playwright saves the panel. The page adds what a static slide needs: the recording's DS sinks, DS source
and cell firing on the line, contact numbers at the ends, and a color key.

Reading only, frozen models, nothing trains (the user's 12-24 go-ahead for the lab-check decks).

    python xsec5.py --paths [--keys k1,k2] [--jobs 6] [--redo]
    <miniconda python> xsec5.py --render [--keys k1,k2]      (needs Playwright)
Writes E:\\Sexton Data\\v5\\lab_check\\xsec_v5\\<key>.json and <key>.png.
"""
import argparse
import base64
import gzip
import json
import sys
import time
from pathlib import Path

import numpy as np

CODE = Path(__file__).resolve().parent
HERE = CODE.parent
SB = Path(__file__).resolve().parents[3]
V4 = SB / "v4"
BASE = Path(r"E:\Sexton Data\v5\lab_check")
MAPS = BASE / "maps_v5"
OUT = BASE / "xsec_v5"
SUMMARY = BASE / "summary_v3.json"
PITCH = 20.0
CAP = 6000          # competing paths per view
KEEP = 0.002        # the viewer keeps paths above 0.2% of the best one


def volume():
    """The viewer's 25 um class volume (v4/results/volume.json), as drawn."""
    v = json.load(open(V4 / "results" / "volume.json", encoding="utf-8"))
    a = np.frombuffer(gzip.decompress(base64.b64decode(v["data"])), np.uint8).reshape(v["shape"])
    return v, a


_VOL = {}


def classes_at(pts):
    if not _VOL:
        _VOL["v"], _VOL["a"] = volume()
    v, a = _VOL["v"], _VOL["a"]
    i = np.rint((pts[:, 0] - v["origin"][0]) / v["um"]).astype(int)
    j = np.rint(pts[:, 1] / v["um"]).astype(int)
    k = np.rint(pts[:, 2] / v["um"]).astype(int)
    out = np.full(len(pts), 16, np.uint8)
    ok = (i >= 0) & (i < a.shape[0]) & (j >= 0) & (j < a.shape[1]) & (k >= 0) & (k < a.shape[2])
    out[ok] = a[i[ok], j[ok], k[ok]]
    return out


def line_dir(ta, tm):
    """v2's line_points step per contact (DV component 1), so contact j sits at top + j * PITCH * stretch * u."""
    return np.array([np.tan(np.deg2rad(ta)), 1.0, np.tan(np.deg2rad(tm))])


def aggregate(pos, dv, tilt_deg, stretch, w):
    """One stroke per position across the view and top depth, as the viewer keys its own haze (screen x and depth):
    the weights summed, the in-plane tilt and the stretch averaged by weight. Heaviest first."""
    keys = np.stack([np.rint(pos), np.rint(dv)], 1).astype(np.int64)
    u, inv = np.unique(keys, axis=0, return_inverse=True)
    inv = inv.ravel()
    m = np.bincount(inv, weights=w)
    t = np.bincount(inv, weights=w * np.tan(np.deg2rad(tilt_deg))) / m
    s = np.bincount(inv, weights=w * stretch) / m
    o = np.argsort(-m)
    return [[int(a), int(b), round(float(tt), 4), round(float(ss), 4), float(mm)]
            for (a, b), tt, ss, mm in zip(u[o].tolist(), t[o], s[o], m[o])]


def summarize(k):
    sys.path.insert(0, str(CODE))
    import map5
    J, tops, tilts, st, cls, w = map5.posterior(k)
    i = int(np.argmax(w))
    mj = json.load(open(MAPS / (k + ".json"), encoding="utf-8"))
    # the map's JSON and this posterior must be the same one (same code, same reading)
    if [round(x, 3) for x in mj["map"]["top_ccf_um"]] != [round(float(x), 3) for x in tops[i]]:
        raise RuntimeError("%s: the posterior's best line differs from the map's" % k)
    u = line_dir(tilts[i, 0], tilts[i, 1])
    pts = tops[i][None, :] + (np.arange(64) * PITCH * st[i])[:, None] * u[None, :]
    keep = w >= KEEP * w.max()
    wk = w[keep]
    tk, tl, sk = tops[keep], tilts[keep], st[keep]
    per = {}
    # coronal: across = LR (tops column 2), in-plane tilt = ML (tilts column 1); sagittal: across = AP, tilt = AP.
    # Each stroke: [position across, top depth (CCF um), tan(in-plane tilt), stretch, weight]
    for view, col, tcol in (("cor", 2, 1), ("sag", 0, 0)):
        p = aggregate(tk[:, col], tk[:, 1], tl[:, tcol], sk, wk)
        per[view] = {"paths": p[:CAP], "strokes": len(p), "kept_mass": float(sum(q[4] for q in p[:CAP]))}
    v4c = classes_at(pts)
    mapc = cls[i].astype(int)
    from map5 import PM
    names = PM.C.CLASSES
    up, lo = names.index("ml_up"), names.index("ml_lo")
    rec = {"key": k, "title": mj["mouse"], "map": mj["map"], "blades": mj["blades"],
           "range90": mj["range90"], "marks": mj["marks"], "bad_contacts": mj.get("bad_contacts") or [],
           "best": {"top": [float(x) for x in tops[i]], "tilt_ap": float(tilts[i, 0]), "tilt_ml": float(tilts[i, 1]),
                    "stretch": float(st[i]), "step": [float(x) for x in (PITCH * st[i] * u)]},
           "contacts": np.round(pts, 1).tolist(),
           "posterior_mass_kept": float(wk.sum()), "lines_kept": int(keep.sum()), "lines": int(len(w)),
           "cor": per["cor"], "sag": per["sag"],
           "check": {"v4_classes": v4c.tolist(), "map_classes": mapc.tolist(),
                     "agree": float(np.mean(v4c == mapc)),
                     "both_blades_map_atlas": bool((mapc == up).sum() >= 2 and (mapc == lo).sum() >= 2),
                     "both_blades_v4_atlas": bool((v4c == up).sum() >= 2 and (v4c == lo).sum() >= 2)},
           "note": "Reading only, frozen models; nothing trains on this recording (the user's 12-24 go-ahead)."}
    OUT.mkdir(parents=True, exist_ok=True)
    tmp = OUT / (k + ".json.tmp")
    tmp.write_text(json.dumps(rec, separators=(",", ":")), encoding="utf-8")
    tmp.replace(OUT / (k + ".json"))
    return rec


def _job(k):
    t0 = time.time()
    r = summarize(k)
    c = r["check"]
    return "%-22s agree %3.0f%%  both blades map atlas %-5s v4 atlas %-5s  strokes %d/%d  kept %.0f%%; %.0f s" % (
        k, 100 * c["agree"], c["both_blades_map_atlas"], c["both_blades_v4_atlas"], r["cor"]["strokes"],
        r["sag"]["strokes"], 100 * r["posterior_mass_kept"], time.time() - t0)


def keys_of(a):
    summ = json.load(open(SUMMARY, encoding="utf-8"))
    return [k for k in (a.keys.split(",") if a.keys else sorted(summ)) if k]


def paths(a):
    todo = [k for k in keys_of(a) if a.redo or not (OUT / (k + ".json")).exists()]
    print(time.strftime("%H:%M:%S"), "%d recordings" % len(todo), flush=True)
    if a.jobs > 1:
        from multiprocessing import Pool
        with Pool(a.jobs) as pool:
            for line in pool.imap_unordered(_job, todo):
                print(time.strftime("%H:%M:%S"), line, flush=True)
    else:
        for k in todo:
            print(time.strftime("%H:%M:%S"), _job(k), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--paths", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--keys", default="")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--redo", action="store_true")
    a = ap.parse_args()
    if a.paths:
        paths(a)
    if a.render:
        import xsec5_render
        xsec5_render.render(keys_of(a))


if __name__ == "__main__":
    main()
