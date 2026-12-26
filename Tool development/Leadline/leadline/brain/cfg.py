# -*- coding: utf-8 -*-
"""The fixed numbers of Leadline Brain, as Sexton Global v2 sg/cfg.py set them for training. Do not change: the
networks were trained on features computed with these values."""
BIN_UM = 40.0              # every shank is put on one 40 um grid
LF_WIN_S = 8.0             # LF windows: LF_K x 8 s spread over the usable part of the recording
LF_K = 8
AP_WIN_S = 1.0             # spike-band windows: 1 s each, at the starts of the LF windows
AP_K = 6
