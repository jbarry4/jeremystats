# -*- coding: utf-8 -*-
"""Craniotomy and insertion plans, turned into a soft prior for the track search through the Allen CCF.

Give what you know; everything else stays unknown and unconstrained:
  ap_mm, ml_mm      craniotomy / entry point from bregma (AP + anterior; ML + right, - left)
  depth_mm          how far the tip went below the brain surface, along the track
  tip_dv_mm         or the tip's depth below bregma (skull), if that is how the plan was written
  ap_tilt_deg       tilt in the sagittal plane, + = the tip points posterior
  ml_tilt_deg       tilt in the coronal plane, + = the tip points away from the midline (lateral)
  ccf_tip_um        or the tip directly in Allen CCF um (AP, DV, LR), e.g. from Pinpoint, HERBS, brainreg or
  ccf_entry_um      SHARP-Track; with both, the direction comes from them
  tip_sd_um, angle_sd_deg   how good the plan is (defaults 500 um and 5 degrees: the setting the track search was
                    tuned for; a larger sd lets the recording move the track further from the plan)

Bregma in CCF um is taken as (AP 5400, DV 332, LR 5739), the International Brain Laboratory's convention. The CCF
brain is not scaled to a stereotaxic atlas here; differences of a few hundred um between stereotaxic and CCF
coordinates are within the default sd. A plan with no depth constrains AP and ML only.
"""
import csv
import json
import math
import os
from dataclasses import asdict, dataclass, field
from typing import List, Optional

import numpy as np

BREGMA_CCF = (5400.0, 332.0, 5739.0)   # AP, DV, LR in CCF um
MID_LR = 5700.0                        # midline of the 25 um annotation volume
VOX = 25.0


@dataclass
class Plan:
    ap_mm: Optional[float] = None
    ml_mm: Optional[float] = None
    depth_mm: Optional[float] = None
    tip_dv_mm: Optional[float] = None
    ap_tilt_deg: float = 0.0
    ml_tilt_deg: float = 0.0
    ccf_tip_um: Optional[List[float]] = None
    ccf_entry_um: Optional[List[float]] = None
    tip_sd_um: float = 500.0
    angle_sd_deg: float = 5.0
    note: str = ''
    warnings: List[str] = field(default_factory=list)

    def known(self):
        return any(v is not None for v in (self.ap_mm, self.ml_mm, self.ccf_tip_um))

    def to_dict(self):
        return asdict(self)

    def direction(self):
        """Unit vector from the tip toward the top of the shank, CCF (ap, dv, lr)."""
        if self.ccf_tip_um is not None and self.ccf_entry_um is not None:
            v = np.asarray(self.ccf_entry_um, float) - np.asarray(self.ccf_tip_um, float)
            return v / np.linalg.norm(v)
        side = 1.0
        if self.ml_mm is not None and self.ml_mm < 0:
            side = -1.0
        elif self.ccf_tip_um is not None and self.ccf_tip_um[2] < MID_LR:
            side = -1.0
        d = np.array([math.tan(math.radians(self.ap_tilt_deg)), 1.0,
                      side * math.tan(math.radians(self.ml_tilt_deg))])
        d /= np.linalg.norm(d)
        return -d

    def to_search(self, div_volume=None):
        """{'tip': CCF um with NaN for unknown coordinates, 'u': tip -> top, 'sd_um', 'sd_deg'} for the search."""
        u = self.direction()
        if self.ccf_tip_um is not None:
            tip = np.asarray(self.ccf_tip_um, float)
        else:
            if self.ap_mm is None or self.ml_mm is None:
                raise ValueError('a plan needs ap_mm and ml_mm (from bregma), or ccf_tip_um')
            ap = BREGMA_CCF[0] - 1000.0 * self.ap_mm
            lr = BREGMA_CCF[2] + 1000.0 * self.ml_mm
            if self.tip_dv_mm is not None:
                tip = np.array([ap, BREGMA_CCF[1] + 1000.0 * self.tip_dv_mm, lr])
                if self.ap_tilt_deg or self.ml_tilt_deg:
                    self.warnings.append('tilted plan with a tip DV: AP and ML are taken at the tip')
            elif self.depth_mm is not None:
                surf = surface_dv(div_volume, ap, lr)
                if surf is None:
                    raise ValueError('the plan (AP %.2f, ML %.2f mm) is outside the atlas brain' % (self.ap_mm, self.ml_mm))
                entry = np.array([ap, surf, lr])
                tip = entry - 1000.0 * self.depth_mm * u
            else:
                tip = np.array([ap, np.nan, lr])
                self.warnings.append('no depth in the plan: the search is constrained in AP and ML only')
        return {'tip': tip, 'u': u, 'sd_um': float(self.tip_sd_um), 'sd_deg': float(self.angle_sd_deg)}


def surface_dv(div_volume, ap_um, lr_um):
    """CCF DV (um) of the first brain voxel on the vertical line through (AP, LR)."""
    if div_volume is None:
        return None
    i, k = int(round(ap_um / VOX)), int(round(lr_um / VOX))
    if not (0 <= i < div_volume.shape[0] and 0 <= k < div_volume.shape[2]):
        return None
    col = np.asarray(div_volume[i, :, k])
    hit = np.flatnonzero(col > 0)
    return float(hit[0] * VOX) if len(hit) else None


_FIELDS = {f for f in Plan.__dataclass_fields__} - {'warnings'}


def from_dict(d):
    d = {k: v for k, v in d.items() if k in _FIELDS and v not in (None, '')}
    for k in ('ap_mm', 'ml_mm', 'depth_mm', 'tip_dv_mm', 'ap_tilt_deg', 'ml_tilt_deg', 'tip_sd_um', 'angle_sd_deg'):
        if k in d:
            d[k] = float(d[k])
    for k in ('ccf_tip_um', 'ccf_entry_um'):
        if k in d and isinstance(d[k], str):
            d[k] = [float(v) for v in d[k].replace(';', ',').split(',')]
    return Plan(**d)


def load(path, key=None):
    """A plan from a .json file (one plan, or {name: plan}) or a .csv (one row per recording; 'key' picks the row by
    its 'recording' column)."""
    if path.lower().endswith('.json'):
        with open(path, encoding='utf-8') as fh:
            d = json.load(fh)
        if key and key in d:
            d = d[key]
        return from_dict(d)
    with open(path, encoding='utf-8-sig') as fh:
        rows = list(csv.DictReader(fh))
    if key:
        rows = [r for r in rows if os.path.basename(r.get('recording', '')) == os.path.basename(key)
                or r.get('recording') == key] or rows
    if len(rows) != 1:
        raise ValueError('%s: %d plan rows match; give one row or a recording column' % (path, len(rows)))
    return from_dict(rows[0])
