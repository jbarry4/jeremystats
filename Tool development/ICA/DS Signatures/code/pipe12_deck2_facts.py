"""PIPE 12. Numbers for the deck's second version: %LOCALAPPDATA%/Jarvis/deckbuild/facts2.json.

  python pipe12_deck2_facts.py   (after pipe9_source_drift.py, pipe10a/b/c)

Adds to facts.json (pipe3): the m26 source-anchored drift check (pipe9), the threshold sweep, the m22 trim path, the
drift block-size check, the explain-figure numbers.

The m26 check compares step 3 (ICA + Kilosort), the step the slide could disturb. Step 4 is not compared mouse by mouse:
m26 is one of the template controls, so re-aligning its DSs changes the templates and the floor for every mouse.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import sigcommon as C  # noqa: E402
from drift1_estimate import correct  # noqa: E402
from sinkpanel import index_of  # noqa: E402

D = os.path.join(os.path.dirname(HERE), "data")
WORK = os.path.join(os.environ["LOCALAPPDATA"], "Jarvis", "deckbuild")
EA = np.load(os.path.join(D, "pipe_ev4_ks_m26+m61_s30.npz"))
EB = np.load(os.path.join(D, "pipes_ev4_ks_m26+m61_s30.npz"))
DS = json.load(open(os.path.join(D, "drift_src.json")))
DR = np.load(os.path.join(D, "drift1.npz"))
PJ, PJS = json.load(open(os.path.join(D, "pipe.json"))), json.load(open(os.path.join(D, "pipes.json")))


def at0(lab, d):
    r = C.R[lab]
    tm = np.asarray(r.t_ms, float)
    X = np.moveaxis(C.dsdata.fill_bad(np.moveaxis(np.asarray(r.csd, float), 1, -1), list(r.bad_rows)), -1, 1)
    return correct(X[:, :, np.abs(tm) <= 3.0].mean(axis=2), d)


lab = "m26"
r = C.R[lab]
rows = C.dentate_rows(r)
a, b = np.asarray(EA["tB|" + lab], int), np.asarray(EB["tB|" + lab], int)
out = {"m26_source": dict(range_um=DS["range_um"], max_abs_um=DS["max_abs_um"],
                          spikes=dict(ds1=int((a == 1).sum()), ds2=int((a == 2).sum()), ds3=int((a == 3).sum()),
                                      sep=index_of(at0(lab, DR["d|" + lab]), a, rows)),
                          source=dict(ds1=int((b == 1).sum()), ds2=int((b == 2).sum()), ds3=int((b == 3).sum()),
                                      sep=index_of(at0(lab, np.asarray(DS["d"])), b, rows)),
                          same_label=float((a == b).mean()), ds1_both=int(((a == 1) & (b == 1)).sum()),
                          floor_spikes=PJ["floor"], floor_source=PJS["floor"])}
out["sweep"] = json.load(open(os.path.join(D, "garbage_sweep.json")))
tr = json.load(open(os.path.join(D, "m22_trim_order.json")))
out["m22_trim"] = dict(dropped=len(tr["order"]), path={str(k): tr["path"][k][1] for k in (0, 50, 100, 150, len(tr["order"]))})
out["drift_blocks"] = json.load(open(os.path.join(D, "drift_blocks.json")))
out["explain"] = json.load(open(os.path.join(D, "deck2_facts_a.json")))
json.dump(out, open(os.path.join(WORK, "facts2.json"), "w"), indent=1, default=float)
print(json.dumps({k: v for k, v in out.items() if k not in ("sweep", "explain")}, indent=1, default=float))
