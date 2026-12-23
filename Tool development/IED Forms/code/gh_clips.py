"""PTEN GREATEST HITS (12-23): where every panel comes from. One entry per panel: source PDF, page, clip (points).

The clips are vector crops of the pages the lab already accepted ('ECD lab PTEN greatest hits album.pptx'); the old
titles and page-number references are left outside the crop and rewritten in the report's legends.
  python gh_clips.py  -> greatest_hits/sheet/<panel>.png, one image per clip, for checking the crops by eye
"""
import os

import fitz

HERE = os.path.dirname(os.path.abspath(__file__))
GH = os.path.join(os.path.dirname(HERE), "greatest_hits")
MENUS = r"C:\Users\Z390\Desktop\jeremystats\_Jarvis\Lab Figures\PTEN POSTER\Menus, etc"
D = os.path.join(MENUS, "IED_State_121826")
SRC = {
    "ds2": os.path.join(D, "Fig_DS2_PTEN_v2.pdf"),
    "io": os.path.join(D, "IO_battery_v2.pdf"),
    "v6": os.path.join(D, "IED_State_Final_Answer_v6.pdf"),
    "j": os.path.join(D, "J_two_sinks.pdf"),
    "pool": os.path.join(D, "IED_Firing_Before_Pooled.pdf"),
    "mua": os.path.join(D, "IED_State_MUA.pdf"),
    "ca1": os.path.join(MENUS, "CA1_Clean_z45_121826", "CA1_clean.pdf"),
    "tc": os.path.join(GH, "parts", "IED_MUA_TimeCourse_panels.pdf"),
    "dec": os.path.join(GH, "parts", "IED_Peak_Decoupling_panels.pdf"),
}
# name: (source, page (1-based), clip x0, y0, x1, y1)
CLIPS = {
    "fig1": ("ds2", 1, (0, 0, 518.7, 667)),
    "io_heat": ("io", 1, (36, 104, 576, 560)),
    "io_call": ("io", 1, (36, 578, 576, 634)),
    "spec": ("io", 4, (36, 113, 576, 326)),
    "band": ("io", 4, (36, 339, 300, 533)),
    "circ_up": ("v6", 3, (36, 110, 335, 308)),
    "circ_lo": ("v6", 3, (36, 349, 335, 546)),
    "circ_e": ("v6", 3, (418, 577, 576, 714)),
    "j_b": ("j", 2, (36, 401, 576, 667)),
    "quad": ("v6", 10, (36, 108, 302, 347)),
    "units_tc": ("pool", 4, (20, 117, 576, 357)),
    "mua_tc": ("tc", 1, None),
    "ca1_heat": ("ca1", 1, (14, 101, 576, 304)),
    "ca1_typ": ("ca1", 1, (14, 346, 576, 510)),
    "ca1_band": ("ca1", 2, (14, 118, 402, 328)),
    "ca1_who": ("ca1", 2, (404, 121, 590, 272)),
    "ca1_ex": ("ca1", 2, (14, 350, 592, 650)),
    "ca1_hyp": ("ca1", 3, (36, 118, 576, 296)),
    "ca1_forest": ("ca1", 3, (36, 580, 306, 722)),
    "roc": ("v6", 15, (36, 109, 576, 338)),
    "auc_tab": ("v6", 15, (28, 351, 576, 536)),
    "mua_auc": ("mua", 2, (36, 520, 576, 703)),
    "ied_quad": ("v6", 17, (36, 126, 305, 330)),
    "small_csd": ("v6", 11, (36, 150, 312, 348)),
    "small_fast": ("v6", 11, (314, 150, 580, 348)),
    "r_win": ("mua", 6, (36, 153, 576, 337)),
    "r_drop": ("mua", 6, (36, 359, 576, 566)),
    "decoup": ("dec", 1, (0, 40, 518.4, 277.2)),
}
_DOCS = {}


def doc(key):
    if key not in _DOCS:
        _DOCS[key] = fitz.open(SRC[key])
    return _DOCS[key]


def clip_of(name):
    k, p, c = CLIPS[name]
    d = doc(k)
    r = d[p - 1].rect if c is None else fitz.Rect(*c)
    return d, p - 1, r


if __name__ == "__main__":
    out = os.path.join(GH, "sheet")
    os.makedirs(out, exist_ok=True)
    for n in CLIPS:
        d, pno, r = clip_of(n)
        d[pno].get_pixmap(dpi=110, clip=r).save(os.path.join(out, n + ".png"))
        print(n, round(r.width), round(r.height))
