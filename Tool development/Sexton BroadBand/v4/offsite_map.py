"""Find omitted IBL sessions for an independent specificity check. No signal access.
Require known identity, a BWM task and original raw index alignment at every site.
"""
from collections import Counter
import argparse
import gzip
import json
import re
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

import policy
from sexton import cfg,labels
from io4 import digest,write,HERE

SOURCE=Path(r"E:\Sexton Data\raw\ibl")


def plan():
    frozen,selected,banned=policy.frozen()
    names={s.split("/")[-1] for s in frozen if s.startswith("ibl/")}
    table=pd.read_csv(Path(cfg.CAT)/"insertions.csv",low_memory=False)
    table=table[(table.dataset=="ibl")&table.subject.notna()&table.session.notna()]
    table=table[~table.insertion.isin(selected)&~("ibl/"+table.subject).isin(frozen)]
    # Entire sessions, not the secondary shank of an eligible existing experiment.
    excluded=set(table[table.n_hpf>=10].session)
    table=table[~table.session.isin(excluded)&table.lfp_available&(table.n_in_brain>=24)]
    with gzip.open(SOURCE/"alyx_insertions.json.gz","rt",encoding="utf8") as file:
        records={r["id"]:r for r in json.load(file)}
    candidates={}
    skips=Counter()
    for r in table.itertuples():
        uid=r.insertion
        sub="ibl/"+r.subject
        session=r.session
        if uid in selected or sub in frozen or ("ibl",uid) in banned or uid not in records:
            raise ValueError("Ineligible cohort")
        ref=records[uid]
        info=ref["session_info"]
        if (ref["session"]!=session or info["id"]!=session or info["lab"]+"/"+info["subject"]!=r.subject
                or info["subject"] in names or not info["subject"] or info["subject"].lower() in ("unknown","nan")
                or len(sub.split("/"))!=3 or r.n_hpf>=10):
            raise ValueError("Unmatched subject")
        if (info["projects"]!=["ibl_neuropixel_brainwide_01"] or ref["chronic_insertion"] is not None
                or not re.fullmatch(r"_iblrig_tasks_ephysChoiceWorld[.0-9]*",info["task_protocol"])):
            skips["protocol"]+=1
            continue
        qc=ref["json"].get("qc")
        if qc not in ("PASS","WARNING"):
            skips["qc_"+str(qc)]+=1
            continue
        policy.legacy.check_allowed("ibl",uid,"train")
        candidates[uid]=dict(uid=uid,subject=sub,session=session,probe=ref["name"],qc=qc,
                    task=info["task_protocol"],project=info["projects"][0],n_hpf=int(r.n_hpf),
                    precision=r.precision,source="ibl",existing=False)
    print("Before geometry",len(candidates),skips)
    if not candidates:
        raise ValueError("No eligible cases")
    # Do not read target coordinates, physiology, spike trains or full feature tables.
    raw=pq.read_table(SOURCE/"ephys_atlas_2026_W50"/"channels.pqt",
        columns=["pid","channel","rawInd","axial_um"],filters=[("pid","in",list(candidates))]).to_pandas().reset_index()
    pos=pq.read_table(Path(cfg.CAT)/"sites.parquet",filters=[("insertion","in",list(candidates))],
                 columns=["insertion","channel","in_brain","ap","dv","lr","axial_um"]).to_pandas()
    p=pos.merge(raw,left_on=["insertion","channel"],right_on=["pid","channel"],validate="one_to_one")
    atlas=labels.atlas()
    plans=[]
    for uid,cand in candidates.items():
        v=p[p.insertion==uid].sort_values("rawInd")
        if (len(v)!=384 or not np.array_equal(v.rawInd.to_numpy(),np.arange(384))
            or not np.array_equal(v.axial_um_x,v.axial_um_y)
            or not np.array_equal(v.rawInd,v.channel)):
            skips["geometry"]+=1
            continue
        grouped=v.groupby("axial_um_x",sort=True)
        cols=np.stack([np.array(arr.rawInd,dtype=int) for k,arr in grouped])[::-1]
        axial=np.array(list(grouped.groups.keys()))[::-1]
        if cols.shape!=(192,2) or not np.all(np.diff(axial)==-20):
            raise ValueError("Unexpected physical pitch")
        brain=v[v.in_brain & v.ap.notna() & v.dv.notna() & v.lr.notna()]
        c=brain.groupby("axial_um_x")[["ap","dv","lr"]].mean().reindex(axial)
        y=np.full(len(c),-1,dtype=int)
        good=c.ap.notna().to_numpy()
        y[good]=atlas.classes_at(*c.to_numpy()[good].T)
        if good.sum()<12:
            skips["insufficient"]+=1
            continue
        plans.append(dict(cand,cols=cols.tolist(),axial=axial.tolist(),y=y.tolist()))
    if not plans:
        raise ValueError("Missing channel geometry")
    print("Planned",len(plans),"mice",len({r["subject"] for r in plans}),"sessions",len({r["session"] for r in plans}),skips)
    return dict(plans=plans,skipped=dict(skips),policy=policy.PIN,input_hash=digest(SOURCE/"alyx_insertions.json.gz"),
                version=digest(Path(__file__)))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--host",required=True)
    ap.add_argument("--jarvis",required=True)
    args=ap.parse_args()
    if (not re.fullmatch(r"/[a-zA-Z0-9/_-]+/Jarvis_temp",args.jarvis)
            or not re.fullmatch(r"[a-zA-Z0-9_.]+@login\.vacc\.uvm\.edu",args.host)):
        raise ValueError("Expected VACC scratch")
    study=plan()
    data=json.dumps(study,sort_keys=True,separators=(",",":"),allow_nan=False).encode()
    sha=policy.sha(data)
    print("Study digest",sha)
    command=("set -eu; umask 077; cd "+args.jarvis+"/sexton_v4/store; "
      "used=$(mmlsquota -g pi-jbarry4 --block-size 1G gpfs3tmp | awk '/^gpfs3tmp /{print $3}'); "
      'test "$used" -lt 895; f=$(mktemp .omitted.XXXXXX); cat > "$f"; test $(sha256sum "$f" | cut -c1-64) = '
      +sha+'; mv -n "$f" offsite_map.json; test $(sha256sum offsite_map.json | cut -c1-64) = '+sha)
    subprocess.run(["ssh","-o","BatchMode=yes","-o","IdentitiesOnly=yes","-i",str(Path.home()/".ssh/id_ed25519"),
                   args.host,command],input=data,check=True)
    write(HERE/"results"/"offsite_map_receipt.json",dict(sha256=sha,skips=study["skipped"],count=len(study["plans"])))


if __name__=="__main__":
    main()
