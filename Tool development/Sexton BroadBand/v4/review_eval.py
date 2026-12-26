"""Probe-level review flags derived without labels from the held-out mouse or source."""
import argparse
from collections import defaultdict
import numpy as np
import torch

from cohort import load,ROOT,split
from expanded import field_views
from forecast import cache,load_models,evaluate_part,groups,HOLD
from io4 import digest,code,write,read,quota
from support import flags,thresholds,quantify,LABELS

DEST=ROOT/"forecasts"


def report(seq,cuts):
    t={key:np.zeros((2,4),int) for key in LABELS}
    for r in seq:
        a=r["assessment"]
        f=flags(a["value"],a["call"],cuts[r["split"]])
        for key in LABELS:
            i=int(a["truth"][key])
            j=("weak","review","supported").index(f[key])
            t[key][i,j]+=1
            t[key][i,3]+=int(a["call"][key])
    out={}
    for key,table in t.items():
        n,m=table[:,:3].sum(1).tolist()
        neg,pos=table.tolist()
        out[key]=dict(negative=n,positive=m,fp_before=neg[3],fp_supported=neg[2],
                      tp_before=pos[3],tp_supported=pos[2],false_weak=pos[0],true_weak=neg[0],
                      review=neg[1]+pos[1])
    return dict(records=len(seq),mice=len({r["mouse"] for r in seq}),counts=out)


def run(arm,scheme):
    print("Usage",quota())
    torch.set_num_threads(2)
    orig=load()
    if arm=="shape":
        from later import rows_later
        from spectra import EXTRA
        extra=rows_later(orig,extra=True)
        orig=[dict(r,x=np.pad(r["x"],((0,0),(0,0),(0,EXTRA)))) for r in orig]
    else:
        extra=field_views(orig)
    out=dict(code=code(),arm=arm,scheme=scheme,inputs={},cutoffs={},groups={})
    results=[]
    for name in (("ibl","allen") if scheme=="source" else [f"f{i}" for i in range(5)]):
        models,ids=load_models(arm,name)
        out["inputs"].update(ids)
        t=models[0].w["transition"]
        base=(orig+[r for r in extra if not r.get("random")] if arm=="shape" else
              orig+extra if arm=="terrain" else orig)
        fit,cal,dev=split(base,name)
        cfg=read(ROOT/"runs"/arm/(name+"_0")/"config.json")
        if [r["key"] for r in cal]!=cfg["units"]["cal"]:
            raise ValueError("Calibration split changed")
        # Use only the public atlas-labelled sources. The 16-class vocabulary is incomplete
        # for other author-specific conventions, so absence could be ambiguous there.
        cal=[r for r in cal if r["source"] in HOLD["ibl"]+HOLD["allen"] and r["source"]!="ibl_agg"]
        posterior=cache(arm,name,cal,models,ids,"review_cal")
        stats=[quantify(evaluate_part(r,p,t)) for r,p in zip(cal,posterior,strict=True)]
        out["cutoffs"][name]=thresholds(stats)
        def held(r):
            return r["source"] in HOLD[name] if scheme=="source" else r["fold"]==int(name[1])
        test=[r for r in extra if held(r)]+([] if arm=="shape" else dev)
        if {r["mouse"] for r in fit+cal}&{r["mouse"] for r in test}:
            raise ValueError("Mouse leakage")
        targets=cache(arm,name,test,models,ids,"later" if arm=="shape" else "all_plus")
        for r,p in zip(test,targets,strict=True):
            a=quantify(evaluate_part(r,p,t))
            results.append(dict(r,assessment=a,split=name))
        print(name,len(stats),len(test),out["cutoffs"][name]["hippocampus"])
    if arm=="shape":
        from later import partitions
        organize=partitions
    else:
        organize=groups
    for k,part in organize(results).items():
        out["groups"][k]=report(part,out["cutoffs"])
    print(out["groups"]["new_no_hippocampus"])
    write(DEST/(arm+"_"+scheme+"_review.json"),out)


if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--scheme",choices=("source","folds"),required=True)
    ap.add_argument("--arm",default="terrain",choices=("terrain","depth1","shape"))
    a=ap.parse_args()
    run(a.arm,a.scheme)
