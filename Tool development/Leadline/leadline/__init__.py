# -*- coding: utf-8 -*-
"""Leadline: where is my probe? Brain regions, the track through the Allen CCF, and hippocampal layers, read from
the electrophysiology itself.

    import leadline
    res = leadline.read('recording', probe='neuropixels-1.0', plan={'ap_mm': -2.0, 'ml_mm': 1.5, 'depth_mm': 3.8},
                        out='leadline_out')

Two model families, frozen and trained on public awake mouse recordings only:
  Leadline Brain        whole-brain divisions and Allen regions per 40 um bin, then the track (from Sexton Global v2)
  Leadline Hippocampus  hippocampal layers and dentate blades (from Sexton v5)
"""
__version__ = '1.1.0'


def read(*args, **kwargs):
    from .pipeline import read as _read
    return _read(*args, **kwargs)
