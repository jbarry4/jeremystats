"""Verify insertion trajectory provenance before testing coordinate-assisted estimates.
Metadata only. Query only admitted IBL insertions in small batches. No event data.
"""
import argparse
from collections import Counter
import time

from cohort import ROOT
from field import approved,MAP
from io4 import code,read,write,quota


def main():
    from sexton.sources import ibl
    from sexton import cfg
    cfg.TMP=str(ROOT/"ibl_metadata")
    args=argparse.ArgumentParser()
    args.add_argument("--pilot",action="store_true")
    a=args.parse_args()
    print("Quota",quota())
    selected=sorted(u for u,r in approved().items() if r["source"]=="ibl")
    api=ibl.one().alyx
    path=ROOT/"targets.json"
    old=read(path) if path.exists() else {}
    if old and old["map"]!=MAP:
        raise ValueError("Changed parent cohort")
    data=old.get("rows",{})
    todo=[k for k in selected if k not in data]
    rec=dict(rows=data,complete=False,map=MAP,code=code())
    for start in range(len(todo)):
        group=todo[start:start+1]
        sample=api.rest("trajectories","list",probe_insertion=group[0])
        temp={k:[] for k in group}
        for v in sample:
            uid=v["probe_insertion"]
            if uid not in temp:
                raise ValueError("Metadata query did not honor the insertion filter")
            kind=v["provenance"]
            if kind in ("Micro-manipulator","Planned"):
                temp[uid].append({k:v[k] for k in ("provenance","x","y","z","depth","theta","phi")})
        print("Verified",len(temp),Counter(v["provenance"] for recs in temp.values() for v in recs))
        data.update(temp)
        write(path,rec)
        if a.pilot:
            return
        time.sleep(4)
    rec["complete"]=set(data)==set(selected)
    write(path,rec)


if __name__=="__main__":
    main()
