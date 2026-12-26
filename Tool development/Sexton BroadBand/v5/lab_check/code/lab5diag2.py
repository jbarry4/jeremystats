"""Lab check diagnostic 2 (2026-12-24): does the v5 reading of an older lab recording depend on the brain state of the
windows read, or on line noise? Reading only.

    job5.sh lab5diag2.py --list <recordings.json> --root <Jarvis_temp> --bundle <export> --keys k1 k2 ...

For each recording: every 2.048 s window's theta ratio (6-10 Hz over 1-4 Hz power, mean over good contacts after
the common average), then v5 read on the 48 windows of highest theta, the 48 of lowest, and 48 spread evenly; and
the mains harmonics (60-420 Hz peaks over their neighbours) in the extract.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.signal import welch

import lab5 as L
from features import FS, GROUP, SAMPLES, block_features
from decode5 import decode
from engine import CLASSES

AB = {"ctx": "x", "wm": "w", "alv": "a", "ca1so": "o", "ca1sp": "P", "ca1sr": "r", "ca1slm": "l", "ml_up": "m",
      "gcl": "G", "hil": "H", "ml_lo": "n", "ca3": "3", "ca2": "2", "sub": "s", "th": "t", "other": "."}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", type=Path, required=True)
    ap.add_argument("--root", type=Path, required=True)
    ap.add_argument("--bundle", type=Path, required=True)
    ap.add_argument("--keys", nargs="+", required=True)
    a = ap.parse_args()
    recs = {r["key"]: r for r in json.load(open(a.list, encoding="utf-8"))}
    models, _, _ = L.members(a.bundle)
    transition = np.mean([m.w["transition"] for m in models], 0)
    depth = np.arange(64, dtype="f") * 20.
    for key in a.keys:
        rec = recs[key]
        d = a.root / rec["data_dir"]
        info = json.load(open(d / "info.json"))
        lfp = np.load(d / "lfp.npy", mmap_mode="r")
        res_dir = "dsreview/results" if rec["ds_reading"] == "dsreview" else "labcheck5/results"
        R = json.load(open(a.root / res_dir / key / "result.json"))
        found = [b["csc"] if isinstance(b, dict) else b for b in (R.get("auto_bad") or [])]
        badc = sorted({int(c) for c in list(R.get("lab_bad") or []) + found})
        bad = np.zeros(64, bool)
        bad[[c - 1 for c in badc]] = True
        nyq = float(info["fs_raw"]) / 2
        n = lfp.shape[1]
        starts = np.arange(int(30 * FS), n - SAMPLES - int(10 * FS), SAMPLES)
        ratio = np.empty(len(starts))
        good = np.flatnonzero(~bad)
        for i, s in enumerate(starts):
            x = np.asarray(lfp[good, s:s + SAMPLES], "f")
            x = x - x.mean(0, keepdims=True)
            f, p = welch(x, FS, nperseg=1024, axis=-1)
            p = p.mean(0)
            ratio[i] = p[(f >= 6) & (f <= 10)].sum() / max(p[(f >= 1) & (f <= 4)].sum(), 1e-12)
        mid = n // 2
        x = np.asarray(lfp[good, mid:mid + int(60 * FS)], "f") * 0.25
        f, p = welch(x, FS, nperseg=2500, axis=-1)
        p = p.mean(0)
        harm = []
        for h in (60, 120, 180, 240, 300, 360, 420):
            pk = p[(f >= h - 1) & (f <= h + 1)].max()
            nb = np.median(p[((f >= h - 12) & (f <= h - 4)) | ((f >= h + 4) & (f <= h + 12))])
            harm.append("%d Hz x%.1f" % (h, pk / max(nb, 1e-12)))
        print("\n%s  %.0f s  windows %d  theta ratio median %.2f, 10th %.2f, 90th %.2f" % (
            key, n / FS, len(starts), np.median(ratio), np.percentile(ratio, 10), np.percentile(ratio, 90)))
        print("   mains peaks over neighbours:", ", ".join(harm))
        order = np.argsort(ratio)
        picks = {"high theta": np.sort(starts[order[-48:]]), "low theta": np.sort(starts[order[:48]]),
                 "spread": starts[np.linspace(0, len(starts) - 1, 48).astype(int)]}
        for name, ss in picks.items():
            blocks = []
            for g in range(4):
                grp = np.stack([np.asarray(lfp[:, s:s + SAMPLES], "f") * 0.25 for s in ss[g * GROUP:(g + 1) * GROUP]])
                grp[:, bad] = 0
                blocks.append(block_features(grp, depth, bad, nyq).astype("e").astype("f"))
            blocks = np.stack(blocks)
            prob = np.mean([m.predict(blocks, depth, bad)[0] for m in models], 0)
            y = decode(prob, depth, transition, 0., "order")
            sel = ratio[np.searchsorted(starts, ss)]
            print("   %-10s (theta ratio %.2f): %s" % (name, np.median(sel), "".join(AB[CLASSES[j]] for j in y)), flush=True)


if __name__ == "__main__":
    main()
