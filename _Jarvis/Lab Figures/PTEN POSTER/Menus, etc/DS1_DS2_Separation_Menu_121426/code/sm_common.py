"""The DS1 / DS2 separation menu (12-14): the battery menu's data and panels, pointed at a new folder, with the
separation measures of sep0_measures.py added to the per-mouse table and to the lenses."""
import os

import pandas as pd

import bm_common as B
from bm_common import F

B.OUT = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc\DS1_DS2_Separation_Menu_121426"
B.PAGES = os.path.join(B.OUT, "pages")
F.FOOTER = "DS1 and DS2 in controls and PTEN mice \u00b7 story menu \u00b7 exploratory, P values uncorrected \u00b7 2026-12-14"
SP = pd.read_csv(os.path.join(B.D, "sep_permouse.csv"), index_col=0)
SR = pd.read_csv(os.path.join(B.D, "sep_results.csv")).set_index("measure")
for c in SP.columns:
    B.PER[c] = SP[c].reindex(B.PER.index)
B.RES = pd.concat([B.RES, SR[[c for c in SR.columns if c in B.RES.columns]]])
B.RES = B.RES[~B.RES.index.duplicated(keep="last")]
