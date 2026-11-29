"""The KCNT1 machine-learning battery (Extraction Room 2.0), out of the Jarvis process, as the PTEN DS-type program ran
(Beyond Lock Steps/code/pipeline_scratch/er2_types_driver.py). Makes the runs in order, submits each to the VACC when the
queue has room (the account takes about 1,000 jobs), brings the answers home, resubmits failed tasks once, and writes
each leaderboard. State in k_ml_state.json beside this file; safe to restart (it picks up where it was).

  python k_ml.py shuffles <amber version>   label-shuffled copies of a bundle (the yardstick for its all-event runs)
  python k_ml.py                            submit and follow every run

Bundles (%LOCALAPPDATA%/Jarvis/er2/amber, built on the VACC from the KCNT1 battery, with the raw event):
  v1 Halo and v2 Strict as recorded (what Jarvis holds);  the contact 43 bundle (k_ml_c43.json) = the Halo set read again
  with contact 43 treated as bad (its gain fault) and classified again, outside the shared records.
Targets: engine.KCNT1_TARGETS (gene dose; WT against Het, WT against Hom, Het against Hom, WT against mutant; WT / Het /
Hom). Testing: leave one mouse out, or one mouse of each group for a two-group target.
"""
import json
import os
import shutil
import sys
import time

import numpy as np

APP = r"c:\Users\info\Desktop\JeremyStats\_Jarvis\app"
os.chdir(APP)
sys.path.insert(0, APP)
from backend import vacc, er2run as R  # noqa: E402
from backend.er2 import engine as E, typed as TY, amber as AMB  # noqa: E402

S = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(S, "k_ml_state.json")
SHUF = os.path.join(S, "k_ml_shuffles.json")
QUEUE_CAP = 950
R.CONCURRENCY = 120        # tasks of one array running at once (Jarvis's default is 60)
HALO, STRICT = 15, 16        # round 2 (contacts 42 and 43 made again; tight layers): v10-v14 were round 1's, v1 / v2 the PTEN-border run's
N_SHUF = 3
KT = E.KCNT1_TARGETS


def fetch_checked(cfg, rid):
    """Bring home a run's answers, keeping only those that are this run's own: the same target, view and model as the
    task of that number, on this run's bundle. Runs r001 to r007 of this laptop were filed in the cluster folders the work
    PC's PTEN runs r001 to r007 had used (run ids are numbered per machine), so an answer still sitting there from PTEN must
    never be taken for a KCNT1 one. The missing answers come home as a tar sent as base64 text (the runner reads text only),
    120 at a time, and are written only where missing."""
    import base64
    import io as _io
    import tarfile
    run = R.read_run(rid)
    tasks = {t["i"]: t for t in run["tasks"]}
    have = set(R.answered(rid))
    labs = {m["lab"] for m in AMB.load(run["amber_version"])[0]["mice"]}
    r = vacc._runner(cfg)
    miss = sorted(i for i in tasks if i not in have)
    got = foreign = 0
    for k0 in range(0, len(miss), 120):
        names = " ".join("result_%d.json" % i for i in miss[k0:k0 + 120])
        cmd = "cd %s && ls %s 2>/dev/null | tar -cf - -T - 2>/dev/null | base64 -w0; true" % (vacc.q(run["rdir"]), names)
        txt = "".join((r("bash -c %s" % vacc.q(cmd), timeout=900) or "").split())
        if not txt:
            continue
        try:
            tar = tarfile.open(fileobj=_io.BytesIO(base64.b64decode(txt)), mode="r")
        except (tarfile.TarError, ValueError):
            continue
        with tar:
            for m in tar.getmembers():
                nm = os.path.basename(m.name)
                if not (nm.startswith("result_") and nm.endswith(".json")):
                    continue
                i = int(nm[len("result_"):-5])
                if i in have or i not in tasks:
                    continue
                data = tar.extractfile(m).read()
                try:
                    d = json.loads(data.decode("utf-8"))
                except ValueError:
                    continue
                t = tasks[i]
                mine = (d.get("target") == t["target"] and d.get("view") == t["view"] and d.get("model") == t["model"]
                        and d.get("amber_version") in (None, run["amber_version"])
                        and {c.get("lab") for c in d.get("calls") or []} <= labs)
                if not mine and not ("skipped" in d and d.get("target") in (None, t["target"])):
                    foreign += 1
                    continue
                path = os.path.join(R._dir(rid), "results", "%d.json" % i)
                with open(path + ".part", "wb") as fh:
                    fh.write(data)
                os.replace(path + ".part", path)
                got += 1
    n = len(R.answered(rid))
    if n == run["n"] and run.get("state") != "answered":
        run["state"] = "answered"
        R.save_run(run)
    return {"fetched": got, "foreign": foreign, "answered": n, "n": run["n"]}


def resubmit_here(cfg, rid, miss):
    """Run a run's missing tasks again, in this machine's own cluster folder (er2/<machine>/rNNN). A run first filed in
    the old shared folder (er2/rNNN, where the work PC's PTEN run of the same number lives) moves its missing tasks out,
    so nothing more is written there; its answers already home stay as they are."""
    run = R.read_run(rid)
    new = R.remote_dir(cfg, rid)
    if run["rdir"] == new:
        return R.resubmit_vacc(cfg, rid, APP, miss)
    r = vacc._runner(cfg)
    vacc.push_code(cfg, APP)
    v = run["amber_version"]
    ad = os.path.join(AMB.AMBER, "v%d" % v)
    files = [("amber/v%d/manifest.json" % v, open(os.path.join(ad, "manifest.json"), "rb").read()),
             ("amber/v%d/amber.npz" % v, open(os.path.join(ad, "amber.npz"), "rb").read())]
    for t in run["tasks"]:
        if t["i"] in miss:
            files.append(("spec_%d.json" % t["i"], json.dumps({"rid": "%s_%d" % (rid, t["i"]), "tool": "er2",
                                                               "spec": R.spec_of(run, t, amber_root=new + "/amber")})))
    files.append(("submit.sh", R.submit_script(cfg, new, rid, run["n"], indices=sorted(miss), partition=run.get("partition"),
                                               time_limit=run.get("time_limit"))))
    code = vacc._remote_path(cfg.get("workspace") or ".", "code")
    script = ("set -e; mkdir -p %(rd)s; cd %(rd)s; tar -xf -; mkdir -p logs; rm -rf code; cp -r %(code)s code; "
              "sbatch --parsable submit.sh" % {"rd": vacc.q(new), "code": vacc.q(code)})
    out = r("bash -c %s" % vacc.q(script), stdin=R._tar(files), timeout=600)
    aid = next((ln.strip().split(";")[0] for ln in reversed((out or "").strip().splitlines())
                if ln.strip().split(";")[0].strip().isdigit()), None)
    if not aid:
        raise RuntimeError("The cluster did not return an array job id: %s" % (out or "nothing")[:300])
    run["old_rdir"] = run["rdir"]
    run["rdir"] = new
    run["arrays"].append({"id": aid, "indices": sorted(miss), "at": R.now_iso()})
    R.save_run(run)
    return run


def c43():
    p = os.path.join(S, "k_ml_c43.json")
    return json.load(open(p))["version"] if os.path.isfile(p) else None


def shuffles(base):
    man, _ = AMB.load(base)
    d0 = os.path.join(AMB.AMBER, "v%d" % base)
    have = sorted(int(d[1:]) for d in os.listdir(AMB.AMBER) if d.startswith("v") and d[1:].isdigit())
    made = []
    rng = np.random.default_rng(20261128 + base)
    groups = [(m["group"], m["subgroup"], m["ko"]) for m in man["mice"]]
    seen = {tuple(g[0] for g in groups)}
    while len(made) < N_SHUF:
        p = rng.permutation(len(groups))
        key = tuple(groups[i][0] for i in p)
        if key in seen:
            continue
        seen.add(key)
        v = max(have + made) + 1
        d = os.path.join(AMB.AMBER, "v%d" % v)
        os.makedirs(d)
        shutil.copy2(os.path.join(d0, "amber.npz"), os.path.join(d, "amber.npz"))
        m2 = json.loads(json.dumps(man))
        for i, mm in enumerate(m2["mice"]):
            g, sg, ko = groups[p[i]]
            mm["group"], mm["subgroup"], mm["ko"] = g, sg, ko
            mm["true_group"] = groups[i][0]
        m2["version"] = v
        m2["fingerprint"] = man["fingerprint"] + "-shuffle%d" % (len(made) + 1)
        m2["study"] = "ds_kcnt1"
        m2["note"] = "YARDSTICK: amber v%d with the genotype labels shuffled across mice (group sizes kept), shuffle %d" % (base, len(made) + 1)
        json.dump(m2, open(os.path.join(d, "manifest.json"), "w"), indent=1)
        made.append(v)
        print("v%d" % v, [mm["group"] for mm in m2["mice"]], "true", [g[0] for g in groups])
    allv = json.load(open(SHUF)) if os.path.isfile(SHUF) else {}
    allv[str(base)] = made
    json.dump(allv, open(SHUF, "w"), indent=1)


def plan():
    sv = json.load(open(SHUF)) if os.path.isfile(SHUF) else {}
    allv = E.VIEWS + ("raw",)
    out = [
        {"name": "Halo · all events, with the raw event", "amber": HALO, "tasks": E.grid(KT, allv, E.MODELS), "explain": True, "drop": True,
         "part": "general", "time": "12:00:00"},
        {"name": "Strict · all events, with the raw event", "amber": STRICT, "tasks": E.grid(KT, allv, E.MODELS), "explain": True, "drop": True,
         "part": "general", "time": "12:00:00"},
    ]
    for i, v in enumerate(sv.get(str(HALO), [])):
        out.append({"name": "Halo · all events, labels shuffled %d (yardstick)" % (i + 1), "amber": v, "tasks": E.grid(KT, allv, E.MODELS),
                    "explain": False, "drop": False, "part": "short", "time": "03:00:00"})
    # Round 2 (2026-11-28 night, the user's answers in code/iedv/next_run_answers.md): the DS-type runs on BOTH sets, as the
    # PTEN program did, plus DS3 against DS1 and DS2 together (DS3 alone for genotype is the "@ds3" subset of the type runs).
    for nm, av in (("Halo", HALO), ("Strict", STRICT)):
        out += [
            {"name": "%s · DS1 vs DS2" % nm, "amber": av, "tasks": TY.grid_type12(), "explain": True, "drop": True, "part": "general",
             "time": "12:00:00"},
            {"name": "%s · DS3 vs DS1 and DS2" % nm, "amber": av, "tasks": TY.grid_type12(target="ds3_vs_ds12"), "explain": True,
             "drop": True, "part": "general", "time": "12:00:00"},
            {"name": "%s · DS1 minus DS2 per mouse" % nm, "amber": av, "tasks": TY.grid_contrast(KT, E.MODELS), "explain": True,
             "drop": True, "part": "general", "time": "12:00:00"},
            {"name": "%s · one DS type at a time" % nm, "amber": av, "tasks": TY.grid_types(KT, E.MODELS), "explain": True, "drop": False,
             "part": "general", "time": "12:00:00"},
            {"name": "%s · random twins (yardstick)" % nm, "amber": av, "tasks": TY.grid_types(KT, E.MODELS, subsets=TY.TWINS),
             "explain": False, "drop": False, "part": "short", "time": "03:00:00"},
        ]
    return out
    cv = c43()
    if cv:
        out.append({"name": "Contact 43 · all events, with the raw event", "amber": cv, "tasks": E.grid(KT, allv, E.MODELS), "explain": True,
                    "drop": True, "part": "general", "time": "12:00:00"})
        for i, v in enumerate(sv.get(str(cv), [])):
            out.append({"name": "Contact 43 · all events, labels shuffled %d (yardstick)" % (i + 1), "amber": v,
                        "tasks": E.grid(KT, allv, E.MODELS), "explain": False, "drop": False, "part": "short", "time": "03:00:00"})
        out += [
            {"name": "Contact 43 · DS1 vs DS2", "amber": cv, "tasks": TY.grid_type12(), "explain": True, "drop": True, "part": "general",
             "time": "12:00:00"},
            {"name": "Contact 43 · DS1 minus DS2 per mouse", "amber": cv, "tasks": TY.grid_contrast(KT, E.MODELS), "explain": True, "drop": True,
             "part": "general", "time": "12:00:00"},
            {"name": "Contact 43 · one DS type at a time", "amber": cv, "tasks": TY.grid_types(KT, E.MODELS), "explain": True, "drop": False,
             "part": "general", "time": "12:00:00"},
            {"name": "Contact 43 · random twins (yardstick)", "amber": cv, "tasks": TY.grid_types(KT, E.MODELS, subsets=TY.TWINS),
             "explain": False, "drop": False, "part": "short", "time": "03:00:00"},
        ]
    return out


def say(*a):
    print(time.strftime("%m-%d %H:%M"), *a, flush=True)


def queued(r):
    try:
        return int((r("bash -c %s" % vacc.q("squeue -u sakhava1 -h -r | wc -l"), timeout=120) or "0").strip().splitlines()[-1])
    except Exception:                                      # noqa: BLE001
        return 10 ** 6


if __name__ == "__main__":
    if sys.argv[1:2] == ["shuffles"]:
        shuffles(int(sys.argv[2]))
        sys.exit(0)
    st = json.load(open(STATE)) if os.path.exists(STATE) else {"runs": []}
    cfg = vacc.load_config(os.path.join(APP, "GUI_logs"))
    r = vacc._runner(cfg)
    while True:
        P = plan()                     # read again each round: the contact 43 runs join when their bundle exists
        done_names = {x["name"] for x in st["runs"]}
        for p in P:
            if p["name"] in done_names:
                continue
            q = queued(r)
            if q + len(p["tasks"]) > QUEUE_CAP:
                break
            run = R.new_run(tasks=p["tasks"], amber_version=p["amber"], where="vacc", explain=p["explain"], drop=p["drop"],
                            note="KCNT1 10-mouse ML battery, KCNT1 IED border, 2026-11-28: " + p["name"])
            run.update(partition=p["part"], time_limit=p["time"])
            R.save_run(run)
            R.submit_vacc(cfg, run["rid"], APP)
            st["runs"].append({"name": p["name"], "rid": run["rid"], "n": run["n"], "amber": p["amber"], "resubmitted": False, "done": False})
            json.dump(st, open(STATE, "w"), indent=1)
            say("submitted", run["rid"], p["name"], run["n"], "tasks; queue was", q)
            done_names.add(p["name"])
        for x in st["runs"]:
            if x["done"]:
                continue
            try:
                f = fetch_checked(cfg, x["rid"])
                pol = R.poll_vacc(cfg, x["rid"])
            except Exception as exc:                       # noqa: BLE001
                say("retry", x["rid"], exc)
                continue
            tally = pol.get("tally") or {}
            line = "%s %s: %d/%d answered %s%s" % (x["rid"], x["name"], f["answered"], f["n"], tally, (" (%d foreign answers left on the cluster)" % f["foreign"]) if f.get("foreign") else "")
            if line != x.get("last"):
                say(line)
                x["last"] = line
            if f["answered"] >= f["n"]:
                R.leaderboard(x["rid"])
                x["done"] = True
                say("DONE", x["rid"], x["name"])
            elif not pol.get("active") and tally.get("running", 0) == 0 and tally.get("queued", 0) == 0:
                have = set(R.answered(x["rid"]))
                miss = [t["i"] for t in R.read_run(x["rid"])["tasks"] if t["i"] not in have]
                if miss and not x["resubmitted"]:
                    resubmit_here(cfg, x["rid"], miss)
                    x["resubmitted"] = True
                    say("resubmitted", len(miss), "tasks of", x["rid"])
                elif miss:
                    R.leaderboard(x["rid"])
                    x["done"] = True
                    say("DONE WITH GAPS", x["rid"], x["name"], "missing", len(miss))
            json.dump(st, open(STATE, "w"), indent=1)
        P = plan()
        if len(st["runs"]) == len(P) and all(x["done"] for x in st["runs"]):
            say("ALL RUNS DONE")
            break
        time.sleep(240)
