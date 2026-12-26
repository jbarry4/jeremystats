"""Mirror finished models to E: and bring back aggregate reports. No raw inputs or shards."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile

from io4 import HERE, atomic, write


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--jarvis", required=True)
    ap.add_argument("--key", default=Path.home()/".ssh/id_ed25519", type=Path)
    ap.add_argument("--research", action="store_true", help="Mirror the six additional development experiments")
    ap.add_argument("--span", action="store_true", help="Mirror the full-shank development models")
    ap.add_argument("--arm", choices=["spikes","terrain","mixed","transfer","shape","revisit","landmark","rankfield"])
    ap.add_argument("--folds",action="store_true",help="Include the validated deployment folds and review thresholds")
    ap.add_argument("--models", type=Path, default=Path(r"E:\Sexton Data\v4\depth1"))
    args = ap.parse_args()
    if not re.fullmatch(r"/[a-zA-Z0-9/_-]+/Jarvis_temp", args.jarvis):
        raise ValueError("Expected Jarvis_temp")
    if not re.fullmatch(r"[a-zA-Z0-9_.]+@login\.vacc\.uvm\.edu", args.host):
        raise ValueError("Expected a VACC login host")
    if args.arm:
        export(args,args.arm)
    elif args.span:
        export(args,"span")
    elif args.research:
        for experiment in ("gamma", "events", "both", "weak", "joint", "align"):
            export(args, experiment)
    else:
        export(args, "depth1")


def export(args, name):
    main_run = name == "depth1"
    folder_name = args.models if main_run else args.models.parent / name
    splits = ("ibl", "allen") + (("f0", "f1", "f2", "f3", "f4") if main_run else ())
    runs = [f"{s}_{seed}" for s in splits for seed in range(3)]
    reports = [prefix+suffix+".json" for prefix in ("report", "replay_ibl", "replay_allen")
               for suffix in ("", "_calibrated")]
    if name == "span":
        splits = tuple(f"f{i}" for i in range(5))
        runs = [f"{s}_{seed}" for s in splits for seed in range(3)]
        reports = ["cross.json"]
    elif not main_run:
        reports = ["cross.json"]
    if args.folds:
        if name not in ("terrain","shape"):
            raise ValueError("The extra fold export requires a survey model")
        runs.extend([f"f{i}_{j}" for i in range(5) for j in range(3)])
        reports+=[name+"_folds_review.json",name+"_source_review.json"]
    names = reports + [f"{run}/{name}" for run in runs for name in ("model.npz", "done.json", "config.json")]
    command = "cd " + args.jarvis + "/sexton_v4/store/runs/" + name + " && tar cf - " + " ".join(names)
    if args.folds:
        command = ("cd "+args.jarvis+"/sexton_v4/store/runs/"+name+" && tar cf - "+
                   " ".join(f for f in names if "review.json" not in f)+
                   " -C ../../forecasts "+" ".join(reports[-2:]))
    result = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
                             "-i", str(args.key), args.host, command], check=True, stdout=subprocess.PIPE)
    files = {}
    with tarfile.open(fileobj=io.BytesIO(result.stdout), mode="r:") as tar:
        for member in tar:
            if member.name not in names or not member.isfile() or member.size > 5_000_000:
                raise ValueError("Unexpected export")
            files[member.name] = tar.extractfile(member).read()
    if sorted(files) != sorted(names):
        raise RuntimeError("Incomplete archive")
    hashes = {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}
    report = json.loads(files["report.json" if main_run else "cross.json"])
    if args.folds:
        source=json.loads(files[name+"_source_review.json"])
        folds=json.loads(files[name+"_folds_review.json"])
        if (source["scheme"]!="source" or source["arm"]!=name or
                {k:report["inputs"][k] for k in runs if not k.startswith("f")}!=source["inputs"]):
            raise ValueError("Unmatched source review")
        if (folds["scheme"]!="folds" or folds["arm"]!=name or
                set(folds["inputs"])!={k for k in runs if k.startswith("f")}):
            raise ValueError("Unmatched fold review")
        report["inputs"].update(folds["inputs"])
    if main_run and report["inputs"] != json.loads(files["report_calibrated.json"])["inputs"]:
        raise RuntimeError("Comparison inputs changed")
    for run in runs:
        done = json.loads(files[run+"/done.json"])
        if done["state"] != "complete" or report["inputs"][run] != hashes[run+"/done.json"]:
            raise ValueError("Run receipt mismatch")
        for artifact in ("config.json", "model.npz"):
            if hashes[run+"/"+artifact] != done["artifacts"][artifact]["sha256"]:
                raise ValueError("Artifact mismatch")
    for k, data in files.items():
        folder = HERE / "results" if k in reports else folder_name
        output = "cross_"+name+".json" if k=="cross.json" else k
        with atomic(folder/output) as stream:
            stream.write(data)
    write(folder_name/"manifest.json", hashes)
    if main_run:
        write(HERE/"results"/"manifest.json", hashes)
    if not main_run:
        write(HERE/"results"/("manifest_"+name+".json"), hashes)
    print(name, "verified", len(runs), "model exports and", len(reports), "reports")


if __name__ == "__main__":
    main()
