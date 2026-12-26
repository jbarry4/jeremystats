# -*- coding: utf-8 -*-
"""The v2 feature set: v1's 63 features per bin, then the LF landmarks, then the unit landmarks (sg.landmarks)."""
from .feats import FNAMES as V1_NAMES, N_LF
from .landmarks import LM_LF, LM_U

FNAMES = list(V1_NAMES) + list(LM_LF) + list(LM_U)
N_V1 = len(V1_NAMES)
G_LF = slice(0, N_LF)                                    # v1 LF features
G_AP = slice(N_LF, N_V1)                                 # v1 spike-band features
G_LMLF = slice(N_V1, N_V1 + len(LM_LF))                  # LF landmarks
G_LMU = slice(N_V1 + len(LM_LF), len(FNAMES))            # unit landmarks (published sorts)
LM_GROUPS = {'none': ('lm_',), 'lf': ('lm_u_',), 'units': tuple(LM_LF), 'all': ()}
