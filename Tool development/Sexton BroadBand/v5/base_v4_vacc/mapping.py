"""Build full CCF row mappings from Jarvis. Additional probes require an already
admitted, awake, same-mouse and same-session insertion and fewer than ten HPF sites.
No signal is opened. All unlinked sessions stay out.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import subprocess

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

import policy
from sexton import cfg, labels

PREFIX={"ibl":"ibl","allen_vc":"allen_vc_raw","allen_vbn":"allen_vbn"}


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--host",required=True)
    ap.add_argument("--jarvis",required=True)
    a=ap.parse_args()
    if (not re.fullmatch(r"/[a-zA-Z0-9/_-]+/Jarvis_temp",a.jarvis)
            or not re.fullmatch(r"[a-zA-Z0-9_.]+@login\.vacc\.uvm\.edu",a.host)):
        raise ValueError("Expected VACC and Jarvis_temp")
    ssh=["ssh","-o","BatchMode=yes","-o","IdentitiesOnly=yes","-i",
             str(Path.home()/".ssh/id_ed25519"),a.host]
    cd="cd "+a.jarvis+"/sexton_v4/store && "
    inv=json.loads(subprocess.check_output(ssh+[cd+"cat inventory.json"]))
    test,sealed,banned=policy.frozen()
    if inv["policy"]!=policy.PIN:
        raise ValueError("Policy mismatch")
    records={(r["source"],r["unit"]):r for r in inv["rows"]}
    probes=pd.read_csv(Path(cfg.CAT)/"allen_vbn_probes.csv")
    vbn_names=dict(zip(probes.ecephys_probe_id.astype(str),probes.name))
    table=pd.read_csv(Path(cfg.CAT)/"insertions.csv",low_memory=False)
    candidates={}
    sessions={}
    for r in table[table.dataset.isin(PREFIX)].itertuples():
        if not r.lfp_available or r.n_in_brain<12:
            continue
        src=PREFIX[r.dataset]
        sub=r.dataset+"/"+str(r.subject)
        sid=str(r.session)
        ins=str(r.insertion)
        if src=="allen_vbn" and ins not in vbn_names:
            continue
        uid=ins if src=="ibl" else sid+"_"+(vbn_names[ins] if src=="allen_vbn" else ins)
        if (uid in sealed or ins in sealed or policy.mouse(sub) in test or (src,uid) in banned
                or (src,ins) in banned or "/nan" in sub or "/unknown" in sub):
            continue
        old=records.get((src,uid))
        if old is not None:
            if old["subject"]!=sub or old["tier"]!="B":
                raise ValueError("Subject mismatch")
            sessions[(sub,sid)]=old
        elif r.n_hpf>=10:
            continue
        if ins in candidates:
            raise ValueError("Repeated insertion")
        candidates[ins]=dict(source=src,uid=uid,subject=sub,session=sid,insertion=ins,
             n_hpf=int(r.n_hpf),existing=old is not None,precision=r.precision)
    candidates={k:p for k,p in candidates.items() if (p["subject"],p["session"]) in sessions}
    df=pq.read_table(Path(cfg.CAT)/"sites.parquet",filters=[
        ("insertion","in",list(candidates)),("in_brain","=",True)],
        columns=["dataset","subject","session","insertion","channel","axial_um","ap","dv","lr"]).to_pandas().dropna()
    for ins,g in df.groupby("insertion"):
        p=candidates[ins]
        if (set(g.dataset+"/"+g.subject.astype(str))!={p["subject"]} or
                set(g.session.astype(str))!={p["session"]} or g.channel.duplicated().any()):
            raise ValueError("Inconsistent geometry")
    groups=df.groupby(["insertion","axial_um"])
    sites=groups[["ap","dv","lr"]].mean()
    sites["cols"]=groups.channel.apply(lambda c:sorted(int(i) for i in c))
    sites["y"]=labels.atlas().classes_at(*sites[["ap","dv","lr"]].to_numpy().T)
    out=[]
    for ins,s in sites.reset_index().groupby("insertion"):
        p=candidates[ins]
        parent=records.get((p["source"],p["uid"]),sessions[(p["subject"],p["session"])])
        s=s.sort_values("axial_um",ascending=False)
        if len(s)<6 or max(map(len,s.cols))>2 or min(map(min,s.cols))<0 or max(map(max,s.cols))>383:
            continue
        ccf=s[["ap","dv","lr"]].to_numpy().round(1)
        out.append(dict(p,parent=parent["unit"],meta=parent["meta"],fold=parent["fold"],
                axial=s.axial_um.tolist(),ccf=ccf.tolist(),cols=s.cols.tolist(),y=s.y.tolist()))
    print(Counter((r["source"],r["existing"]) for r in out))
    data=json.dumps(dict(plans=out,policy=policy.PIN),sort_keys=True,allow_nan=False,
                    separators=(",",":")).encode("utf8")
    sha=policy.sha(data)
    print("Mapping digest",sha,"bytes",len(data),flush=True)
    subprocess.run(ssh+[cd+"(set -eu; umask 077; f=$(mktemp map.XXXXXX); cat > $f; "
                           "test $(sha256sum $f | cut -c1-64) = "+sha+"; "
                           "mv -n $f mappings.json; test $(sha256sum mappings.json | cut -c1-64) = "+sha+")"],
                   input=data,check=True)


if __name__=="__main__":
    main()
