"""Spike-sorted units per contact row as extra token columns (train5.py --units).

v3 (`sexton/units_feats.py`) wrote, for every shard of the sources that publish a spike sort (IBL, Allen Visual
Coding raw, Visual Behavior, OpenScope), the units whose peak site lies within 15 um of each row: log1p(number of
good units), log1p(their summed firing rate), the fraction of narrow-spiking units, and their median log amplitude
(units.npz, F with one row per shard row). SHIELD, Aery Jones and Shuman published no sort (no units.npz).

Here each record gets five columns after its 85 LFP columns, the same for every block: the four unit measures,
each standardized over the probe's own rows (so a sorter's overall yield or threshold does not carry over, only
the shape along the shank), and a flag that the probe has a sort. Records without a sort get zeros and flag 0.
These are physiology from the recording (the sorts' brain-area columns are never read). In training, train5
hides the columns on a share of probes (--unitdrop), because a new lab may have no sort.
"""
from collections import Counter

import numpy as np

from cohort import SRC

COLUMNS = 5


def shard(r):
    return SRC / "shards" / r["source"] / r["unit"]


def unit_columns(F, n_units):
    """(rows, 4) v3 unit measures -> (rows, 5) standardized columns plus the sort flag."""
    out = np.zeros((len(F), COLUMNS), "f")
    if n_units <= 0:
        return out
    F = np.asarray(F, "f")
    for c in range(4):
        v = F[:, c]
        ok = np.isfinite(v)
        if c == 3:
            # amplitude exists only where a unit sits; elsewhere the column says nothing (0 after standardizing)
            if ok.sum() >= 2:
                mu, sd = np.median(v[ok]), v[ok].std() + 1e-3
                out[:, c] = np.where(ok, (v - mu) / sd, 0.)
            continue
        v = np.where(ok, v, 0.)
        sd = v.std()
        out[:, c] = (v - v.mean()) / sd if sd > 1e-6 else 0.
    out[:, 4] = 1.
    return np.clip(out, -6, 6)


def apply_units(rows):
    """Each record with its unit columns appended (copies; shared rows stay as they are). Counts by source."""
    out, counts = [], Counter()
    for r in rows:
        f = shard(r) / "units.npz"
        n = len(np.asarray(r["depth"]))
        cols = np.zeros((n, COLUMNS), "f")
        tag = "no sort"
        if f.exists():
            with np.load(f, allow_pickle=False) as z:
                F, n_units = z["F"], int(z["n_units"])
            if len(F) != n:
                raise RuntimeError("units.npz of %s has %d rows for %d" % (r["unit"], len(F), n))
            cols = unit_columns(F, n_units)
            tag = "sort" if n_units > 0 else "sort, no units"
        x = np.asarray(r["x"], "f")
        x = np.concatenate([x, np.broadcast_to(cols, (x.shape[0],) + cols.shape)], -1)
        out.append(dict(r, x=x))
        counts[(r["source"], tag)] += 1
    return out, {"%s: %s" % k: v for k, v in sorted(counts.items())}
