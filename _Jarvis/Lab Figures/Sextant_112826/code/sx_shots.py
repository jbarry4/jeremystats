"""Seahorse's Sextant section ("The layers on each contact") for every placed
recording, shot from the real app in headless Chromium on a VACC node.

    py sx_shots.py [gid ...]     -> shots/slice_<mouse>_<gid>@1600x900.png
"""
import json
import os
import subprocess
import sys

ROOT = "/gpfs2/scratch/sakhava1/sextant_112826"
APPW = os.path.join(ROOT, "appw")
recs = json.load(open(os.path.join(ROOT, "cohort_vacc.json"), encoding="utf-8"))["recordings"]
only = set(sys.argv[1:])
todo = [r for r in recs if os.path.exists(os.path.join(APPW, "web", "seahorse", "sextant", r["gid"] + ".json"))
        and (not only or r["gid"] in only or r["mouse"] in only)]
SH = "BARRY.views.seahorse"
# the section alone: no dock card, no theta raster over it (the 2026-11-28 page's look)
CSS = ("(() => { const s = document.createElement('style'); s.textContent = "
       "'.sh-dock{display:none!important} canvas.sh-sext-theta{display:none!important}'; "
       "document.head.appendChild(s); return 1; })()")
steps = [["setView('seahorse')", "!!%s._state.stage" % SH, 4], [CSS, "1", 0.3]]
for n, r in enumerate(todo):
    g = r["gid"]
    go = "%s._do.startSextant('%s', {at: 7}); 1" % (SH, g)
    done = ("(() => { const P = %s._state.play; return !!(P && P.gid === '%s' && P.stop && P.stop.id === 'answer' "
            "&& !P.moving && %s._state.mode === 'slice'); })()" % (SH, g, SH))
    if n == 0:
        steps.append([go, done, 6])          # the first one loads the section's volumes
    steps.append([go, done, 3, "slice_%s_%s" % (r["mouse"], g)])
json.dump(steps, open(os.path.join(ROOT, "shot_steps.json"), "w"))
env = dict(os.environ, EDGE=os.path.join(ROOT, "chrome"), Jarvis_MACHINE="vacc-shots")
os.chdir(APPW)
sys.exit(subprocess.call([os.path.join(ROOT, "py"), "tools/ui_shots.py", "--size", "1600x900", "--out", os.path.join(ROOT, "shots"),
                          "--query", "theme=dark", "--steps", "@" + os.path.join(ROOT, "shot_steps.json"), "--name", "last"], env=env))
