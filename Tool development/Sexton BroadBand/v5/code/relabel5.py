"""Label frames (constitution 3.2): move each atlas source's labels into the physiological frame.

The atlas labels of different sources sit in different depth frames: the same layer is registered 50 to 150 um
deeper in the Allen pipeline than the recording's own physiology says, and not in IBL (v5/code/frames5.py,
v3/STATUS.md 2026-12-14 22:05). Constitution 3.2 allows one offset per source, measured on development data.

The offsets are v3's pre-registered table (v3 tools/source_offsets.py, 2026-12-14, before any v4 or v5 run):
ripple and unit peaks against the labelled pyramidale centre, theta peak and hilus landmark against the labelled
fissure and hilus, median over mice of development folds 1 to 4, test mice out. A source moves only by a plain
shift, when both sides agree: Allen Visual Behavior 50 um shallower, Allen Visual Coding 150 um shallower,
OpenScope 40 um shallower. IBL, SHIELD, Steinmetz and the hand-labelled sources stay as published.

Layer and subfield labels move together. A contact whose moved label would come from outside the recording
becomes unlabelled. The probes scored, their signals and their folds do not change.
"""
import hashlib
import json
import os
from pathlib import Path

import numpy as np

FILE = Path(os.environ["SEXTON3_ROOT"]).resolve() / "atlas_offsets.json"
PIN = "0b9a735f02d22b5fb08afe594f10f14bd6841e7bd2c172b695f674b216085863"
FRAMES = ("published", "physio")


def offsets():
    raw = FILE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != PIN:
        raise RuntimeError("The pre-registered offset table changed")
    table = json.loads(raw)["sources"]
    out = {}
    for src, e in table.items():
        if e["apply_ca1_um"] != e["apply_dg_um"]:
            raise ValueError("Only plain shifts are pre-registered")
        if e["apply_ca1_um"]:
            out[src] = float(e["apply_ca1_um"])
    return out


def moved(labels, depth, off):
    """Labels moved by off um (positive = deeper): each contact takes the published label found off um above it."""
    depth = np.asarray(depth, float)
    src = depth - off
    j = np.clip(np.searchsorted(depth, src), 1, len(depth) - 1)
    j = np.where(np.abs(depth[j - 1] - src) <= np.abs(depth[j] - src), j - 1, j)
    pitch = float(np.median(np.diff(depth))) if len(depth) > 1 else 20.
    out = np.asarray(labels)[j].copy()
    out[(src < depth[0] - pitch / 2) | (src > depth[-1] + pitch / 2)] = -1
    return out


def frame(rows, name="published"):
    """The rows in the named label frame; the published frame returns them untouched."""
    if name == "published":
        return rows
    if name != "physio":
        raise ValueError(name)
    table = offsets()
    out = []
    for r in rows:
        off = table.get(r["source"], 0.)
        if not off:
            out.append(r)
            continue
        if np.any(np.diff(np.asarray(r["depth"], float)) <= 0):
            raise ValueError("Depths must increase down the probe")
        out.append(dict(r, y=moved(r["y"], r["depth"], off), sub=moved(r["sub"], r["depth"], off), frame_um=off))
    return out
