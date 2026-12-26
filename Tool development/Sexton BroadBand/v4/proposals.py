"""Predict review candidates from broad CA1 or DG evidence.
Never write to any label ledger. The point is to measure how rarely a broad label licenses a layer.
"""
from collections import Counter,defaultdict
import argparse

import numpy as np
import torch

from audit import bootstrap
from cohort import ROOT,SRC,load,experiment
from engine import path
from forecast import load_models,cache,DEST,HOLD
from io4 import code,digest,read,write,quota
from narrow import load_views

ARMS=("terrain","depth1")
CLAIMS={0:("CA1",4,"CA1sp",tuple(range(3,7))),3:("DG",8,"GCL",tuple(range(7,11)))}


def nominate(p,q,labels,depth,bad,target):
    """Require support from two separately trained ensembles. No access to evaluation labels."""
    a=p.mean(0)[:,target]
    b=q.mean(0)[:,target]
    eligible=~bad
    score=np.where(eligible,np.minimum(a,b),-1.)
    j=int(score.argmax())
    nearby=np.abs(np.arange(len(bad))-j)<=1
    same=bool(all(np.any((v==target)&eligible&nearby) for v in labels))
    return dict(contact=j+1,um=float(depth[j]-depth[0]),minimum=float(score[j]),
            terrain=float(a[j]),depth1=float(b[j]),consensus=same,
            end=bool(j==0 or j==len(bad)-1),valid=bool(same and 0<j<len(bad)-1))


def judge(sample,c):
    selected=[r for r in sample if r["valid"] and r["minimum"]>=c]
    def summarize(positives):
        return sum(r["near"] for r in positives)/len(positives) if positives else None
    bymouse=defaultdict(list)
    for r in selected:
        bymouse[r["mouse"]].append(r["near"])
    mouse_rates=[np.mean(t) for t in bymouse.values()]
    n=sum(r["present"] for r in sample)
    return dict(eligible=len(sample),mice=len({r["mouse"] for r in sample}),has_band=n,
        proposed=len(selected),proposed_mice=len(bymouse),precision=summarize(selected),
        exact=sum(r["exact"] for r in selected)/len(selected) if selected else None,
        mouse_precision=float(np.mean(mouse_rates)) if mouse_rates else None,interval=bootstrap(mouse_rates),
        sensitivity=sum(r["near"] for r in selected)/n if n else None,
        hallucinated=sum(not r["present"] for r in selected))


def pooled(seq,weak,scheme,receipts):
    out=[]
    known=defaultdict(list)
    for name in ([f"f{i}" for i in range(5)] if scheme=="folds" else ("ibl","allen")):
        part=[r for r in seq if (r["fold"]==int(name[1]) if scheme=="folds" else r["source"] in HOLD[name])]
        if not part:
            continue
        scores=[]
        priors=[]
        for arm in ARMS:
            models,ids=load_models(arm,name)
            receipts.setdefault(arm,{}).update(ids)
            priors.append(models[0].w["transition"])
            scores.append(cache(arm,name,part,models,ids,"coarse" if weak else "narrow"))
        print("Scoring",name,len(part))
        for r,p,q in zip(part,*scores,strict=True):
            y,d,bad=r["y"],r["depth"],r["bad"]
            labels=[path(v.mean(0),d,t) for v,t in zip((p,q),priors)]
            for claim,(region,target,layer,group) in CLAIMS.items():
                if (r["claim"]!=claim if weak else not np.isin(y,group).any()):
                    continue
                v=nominate(p,q,labels,d,bad,target)
                j=v["contact"]-1
                data=dict(v,region=region,layer=layer,source=r["source"],fold=r["fold"],
                          rows=len(d),mouse=r["mouse"],pitch=float(np.median(np.diff(d))))
                if weak:
                    data.update(id=r["unit"],known_hilus=[int(i+1) for i in np.flatnonzero(y==9)])
                    if 9 in y:
                        hint=nominate(p,q,labels,d,bad,9)
                        i=hint["contact"]-1
                        known[r["mouse"]].append(dict(error=float(np.abs(d[y==9]-d[i]).min()),
                                  near=bool(np.min(abs(np.flatnonzero(y==9)-i))<=1),agree=hint["consensus"]))
                else:
                    data.update(near=bool(target in y[max(0,j-1):j+2]),exact=bool(target==y[j]),
                                present=bool(target in y))
                out.append(data)
    return out,known


def main():
    print(quota())
    torch.set_num_threads(2)
    base=load()
    ref=load_views(base)
    weak=[r for r in experiment(base,"weak") if r["tier"]=="D"]
    for tag in ("mouse","digest","unit"):
        if {r[tag] for r in weak}&{r[tag] for r in base}:
            raise ValueError("Unexpected overlap")
    doc=dict(code=code(),controls=digest(ROOT/"narrow.json"),aux=digest(ROOT/"aux.json"),inputs={},
             by_target={},review={},weak_mice=len({r["mouse"] for r in weak}),controls_count=len(ref))
    controls={}
    for scheme in ("folds","source"):
        controls[scheme],_=pooled(ref,False,scheme,doc["inputs"])
    new,hints=pooled(weak,True,"folds",doc["inputs"])
    raw=sum(hints.values(),[])
    doc["independent_hilus"]=dict(probes=len(raw),mice=len(hints),
        near=float(np.mean([r["near"] for r in raw])),median_um=float(np.median([r["error"] for r in raw])),
        consensus=sum(r["agree"] for r in raw))
    screen=[]
    for key,(region,target,layer,group) in CLAIMS.items():
        # Candidate thresholds selected only on tuning mice in the stronger (same-source) regime.
        tuning=[v for v in controls["folds"] if v["region"]==region and v["fold"]<2]
        rules=[dict(minimum=t,**judge(tuning,t)) for t in (.0,.1,.2,.3,.4,.5,.6,.7,.8)]
        sufficient=[r for r in rules if r["proposed_mice"]>=10 and r["mouse_precision"]>=.80]
        cutoff=sufficient[0]["minimum"] if sufficient else None
        result=dict(tuning=rules,cutoff=cutoff)
        for scheme,records in controls.items():
            held=[v for v in records if v["region"]==region and v["fold"]>=2]
            result[scheme]=dict(all=judge(held,0.),selected=judge(held,cutoff) if cutoff is not None else None,
               by_width={str(w):judge([r for r in held if r["rows"]==w],0.) for w in (8,10,11,16,32)})
        doc["by_target"][region]=result
        print(region,cutoff,result["source"]["all"])
        for v in new:
            if v["region"]!=region:
                continue
            group=v["source"]+"_"+region
            summary=doc["review"].setdefault(group,dict(total=0,consensus=0,eligible=0,review_only=0))
            summary["total"]+=1
            summary["consensus"]+=int(v["consensus"])
            summary["eligible"]+=int(v["valid"])
            if not v["valid"]:
                continue
            # A peak on an assumed geometry or a conflicting known hilus is not admitted to the queue.
            if (not np.isclose(v["pitch"],20) or v["contact"] in v["known_hilus"] or
                    (v["source"]=="buzsaki_dandi" and region=="DG")):
                continue
            selection=result["source"]["selected"]
            if (cutoff is not None and v["minimum"]>=cutoff and selection["proposed_mice"]>=10 and
                    selection["mouse_precision"]>=.80 and selection["interval"][0]>=.65):
                summary["review_only"]+=1
                screen.append({k:val for k,val in v.items() if k!="mouse"})
    print(doc["review"],doc["independent_hilus"])
    doc.update(queue=screen,training_labels_added=0)
    write(DEST/"proposals.json",doc)


if __name__=="__main__":
    main()
