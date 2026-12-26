"""Calculate full in-brain coverage from Jarvis catalogue metadata on the lab PC.
Only approved development probe mappings travel back to VACC. No signal here.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess

import numpy as np
import pyarrow.parquet as pq

import policy
from sexton import cfg, labels


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", required=True)
    ap.add_argument("--jarvis", required=True)
    a = ap.parse_args()
    if (not re.fullmatch(r"/[a-zA-Z0-9/_-]+/Jarvis_temp", a.jarvis)
            or not re.fullmatch(r"[a-zA-Z0-9_.]+@login\.vacc\.uvm\.edu", a.host)):
        raise ValueError("Expected VACC host and Jarvis_temp")
    ssh = ["ssh","-o","BatchMode=yes","-o","IdentitiesOnly=yes","-i",
           str(Path.home()/".ssh/id_ed25519"),a.host]
    cd = "cd "+a.jarvis+"/sexton_v4/store && "
    inv = json.loads(subprocess.check_output(ssh+[cd+"cat inventory.json"]))
    test, sealed, banned = policy.frozen()
    if inv["policy"] != policy.PIN:
        raise ValueError("Policy mismatch")
    rows = {r["unit"]:r for r in inv["rows"] if r["source"]=="allen_vc_raw" and
            r["unit"] not in sealed and r["mouse"] not in test and (r["source"],r["unit"]) not in banned}
    df = pq.read_table(Path(cfg.CAT)/"sites.parquet",filters=[
        ("dataset","=","allen_vc"),("insertion","in",[i.split("_")[1] for i in rows]),
        ("in_brain","=",True)],columns=["subject","session","insertion","channel","axial_um",
                                      "ap","dv","lr"]).to_pandas().dropna()
    df["uid"] = df.session.astype(str)+"_"+df.insertion.astype(str)
    df = df[df.uid.isin(rows)].copy()
    for uid, g in df.groupby("uid"):
        if {"allen/"+str(s) for s in g.subject.unique()}!={rows[uid]["mouse"]}:
            raise ValueError("Mouse mismatch")
    g = df.groupby(["uid","axial_um"])
    sites = g[["ap","dv","lr"]].mean()
    sites["cols"] = g.channel.apply(lambda c:sorted(int(i) for i in c))
    sites["y"] = labels.from_ccf(sites[["ap","dv","lr"]].to_numpy())[0]
    out = {}
    for uid, s in sites.reset_index().groupby("uid"):
        s = s.sort_values("axial_um",ascending=False)
        if len(s)<6:
            continue
        out[uid] = dict(meta=rows[uid]["meta"],axial=s.axial_um.tolist(),cols=s.cols.tolist(),y=s.y.tolist())
    if len(out)<40:
        raise ValueError("Incomplete mappings")
    b = json.dumps(dict(policy=policy.PIN,plans=out),allow_nan=False,sort_keys=True).encode()
    print("In-brain development probes",len(out),"mapping digest",policy.sha(b),flush=True)
    subprocess.run(ssh+[cd+"(set -eu; umask 077; f=$(mktemp full.XXXXXX); cat > $f; "
                            "test $(sha256sum $f | cut -c1-64) = "+policy.sha(b)+"; "
                            "mv -n $f full.json; test $(sha256sum full.json | cut -c1-64) = "+policy.sha(b)+")"],
                   input=b,check=True)


if __name__=="__main__":
    main()
