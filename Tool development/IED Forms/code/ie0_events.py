"""IED FORMS 0 (12-17). What Jarvis knows about the events the DS story menu used, pulled into plain files.

  python ie0_events.py      -> data/rc_events.pkl, data/layers.json, data/borders.json

The events are the Root Canal Halo run of the 18 baseline recordings (6fa7fef7b7a3 v5), the same run the DS story
menu (Menus, etc/DS_Story_Menu_112326) classed its DSs, borderline transients and IEDs with; this adds nothing and
changes nothing, it only writes them out. Classes: pspike / halo_pspike = IED, both / halo_amb = borderline
transient (the Twilight Zone), ds / halo_ds = DS, neither = far.

Layers are StrataScope's per-recording labels (contact number -> region), which is how a CA1 contact can be told
from a dentate one in each mouse. Read only: nothing is written inside Jarvis.
"""
import json
import os
import sys
import warnings

warnings.filterwarnings("ignore")
APP = r"c:\Users\Z390\Desktop\jeremystats\_Jarvis\app"
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data")
os.makedirs(OUT, exist_ok=True)
os.chdir(APP)
sys.path.insert(0, APP)
import logging  # noqa: E402
logging.getLogger("werkzeug").setLevel(logging.ERROR)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from backend import app as A  # noqa: E402

GIDS = {
    "m2": "s79ba9ba163c4", "m6": "s9eb56573e0b4", "m21": "s37c7c8edfe10", "m22": "s0a9e96cf1739",
    "m26": "s016e132432c8", "m51": "sd94396e874c7", "m59": "sd42a6992b76c", "m60": "s8d7f397b9708",
    "m61": "s43b16cd74bcb", "m8": "sba57286bdee3", "m33": "s6cdd64d005c4", "m1": "s45bae70722f2",
    "m13": "s38b9e61c5684", "m28": "s4a67210fc7ac", "m7": "s500a5aec223e", "m3": "sd0d0bded958b",
    "m5": "sc74c98b2495d", "m34": "s14510e30e1bd",
}
LAB_OF = {g: lab for lab, g in GIDS.items()}
KIND = {"ds": "DS", "halo_ds": "DS", "both": "BT", "halo_amb": "BT", "pspike": "IED", "halo_pspike": "IED",
        "neither": "far"}

frames, borders = [], {}
for wf, ver, name in (("6fa7fef7b7a3", 5, "halo"), ("a7eee6a6ca9f", 4, "strict")):
    run = A.ARTIFACTS.payload(wf, ver)["run"]
    c = run["cols"]
    gids = c["gids"]
    df = pd.DataFrame({"wf": name, "i": c["i"], "gid": [gids[k] for k in c["g"]], "mouse": c["mouse"], "amp": c["amp"],
                       "hf": c["hf"], "hw": c["hw"], "cls": c["cls"], "t": c["t"], "ga": c["ga"], "gb": c["gb"]})
    df["lab"] = df["gid"].map(LAB_OF)
    df["kind"] = df["cls"].map(KIND).fillna("none")
    frames.append(df)
    borders[name] = {k: run.get(k) for k in ("borders", "halo", "halo_centres", "counts", "target", "measure")}
    print(name, len(df), dict(df.kind.value_counts()))
rc = pd.concat(frames, ignore_index=True)
rc.to_pickle(os.path.join(OUT, "rc_events.pkl"))
json.dump(borders, open(os.path.join(OUT, "borders.json"), "w"),
          default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o))

lay = {}
for lab, g in GIDS.items():
    rec = A.LAYERS.get(g) or {}
    labels = {str(k): v for k, v in (rec.get("labels") or {}).items()}
    lay[lab] = {"gid": g, "labels": labels}
    print("%-4s %3d contacts labelled: %s" % (lab, len(labels), sorted(set(labels.values()))))
json.dump(lay, open(os.path.join(OUT, "layers.json"), "w"))

h = rc[(rc.wf == "halo") & (rc.kind == "IED")]
print("\nIEDs in the Halo run: %d, in %d recordings" % (len(h), h.lab.nunique()))
print(h.groupby("lab").size().sort_values(ascending=False).to_string())
print("saved to", OUT)
