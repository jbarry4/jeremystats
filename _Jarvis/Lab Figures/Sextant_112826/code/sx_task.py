"""One Sextant recording on a VACC compute node, end to end.

    py sx_task.py <index into cohort_vacc.json>

Stage the recording read-only from netfiles onto scratch (unless a copy is
there), StrataScope's scan, Sextant's evidence and placement (tools/sextant/run.py
one()), the normal-range fit for a control, then the staged copy is removed
(the kcnt1_prelim copies are left). Also notes which Cheetah config the
recording names, so the H3 check can be read off the files.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import time
import traceback

ROOT = "/gpfs2/scratch/sakhava1/sextant_112826"
APP = os.path.join(ROOT, "app")
os.environ["SEXTANT_COHORT"] = os.path.join(ROOT, "cohort_vacc.json")
os.environ["SEXTANT_LFP_KEEP_GB"] = "100000"
sys.path.insert(0, APP)
sys.path.insert(0, os.path.join(APP, "tools", "sextant"))
os.chdir(APP)


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def main(i):
    recs = json.load(open(os.environ["SEXTANT_COHORT"], encoding="utf-8"))["recordings"]
    r = recs[i]
    mouse, gid, path = r["mouse"], r["gid"], r["path"]
    status = {"i": i, "mouse": mouse, "gid": gid, "project": r["project"], "section": r["section"]}
    out = os.path.join(ROOT, "status", "%s_%s.json" % (r["project"], mouse))
    os.makedirs(os.path.dirname(out), exist_ok=True)
    staged = False
    try:
        if not os.path.isdir(path) or not glob.glob(os.path.join(path, "*.ncs")) + glob.glob(os.path.join(path, "*.NCS")):
            t0 = time.time()
            os.makedirs(path, exist_ok=True)
            # the CSC files and the small text beside them only (no video, no binary folder)
            subprocess.run(["rsync", "-a", "--include=*.ncs", "--include=*.NCS", "--include=*.txt", "--include=*.nev",
                            "--include=*.cfg", "--exclude=*", r["netfiles"].rstrip("/") + "/", path + "/"], check=True)
            staged = True
            log(mouse, "staged in %.0f s" % (time.time() - t0))
        files = os.listdir(path)
        status["n_ncs"] = sum(1 for f in files if f.lower().endswith(".ncs"))
        cfg = []
        for f in files:
            if f.lower().endswith((".txt", ".log", ".cfg", ".nde")) and os.path.getsize(os.path.join(path, f)) < 5e6:
                try:
                    txt = open(os.path.join(path, f), encoding="latin-1").read()
                except OSError:
                    continue
                for line in txt.splitlines():
                    if "Processing Filename" in line and ".cfg" in line.lower():
                        name = line.replace(chr(92), "/").split("Filename:")[-1].strip().split("/")[-1]
                        cfg.append(name[:120])
        status["cfg_lines"] = sorted(set(cfg))[:8]
        # the CSC header's own description of the first channel
        try:
            ncs = sorted(f for f in files if f.lower().endswith(".ncs"))[0]
            with open(os.path.join(path, ncs), "rb") as fh:
                status["ncs_header"] = [l for l in fh.read(16384).decode("latin-1").splitlines()
                                        if any(k in l for k in ("-AcqEntName", "-ADChannel", "-ApplicationName", "-ReferenceChannel"))][:6]
        except Exception:
            pass
        import scan
        scan.main([mouse])
        import run
        status["placed"] = run.one(mouse)
        log(status["placed"])
        if r["group"] == "CTL":
            status["normal"] = run.one(mouse, normal=True)
            log(status["normal"])
        status["ok"] = True
    except Exception:
        status["ok"] = False
        status["error"] = traceback.format_exc()[-3000:]
        log("FAILED", mouse, status["error"])
    finally:
        if staged and path.startswith(ROOT + "/rec/"):
            shutil.rmtree(path, ignore_errors=True)
        json.dump(status, open(out, "w"), indent=1)


if __name__ == "__main__":
    main(int(sys.argv[1]))
