"""Batch prediction for honest cross-source and held-out-mouse field studies.
Only derived probabilities, aggregate results and model receipts leave the job.
"""
import argparse
from collections import defaultdict,Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import torch
from audit import extent,bootstrap
from cohort import ROOT,load,split
from compare import signflip
from engine import Model,grid,interp,path,probabilities
from expanded import add_fields,approved,field_views,provenance
from io4 import atomic,code,read,write,digest,quota
from network import Transformer
from policy import MAIN,IBL,ALLEN
from score import metrics,per_probe,hit
from span import extend
from train import predict

HOLD={"ibl":IBL,"allen":ALLEN}
DEST=ROOT/"forecasts"


def load_models(arm,name):
    models=[]
    receipt={}
    for seed in range(3):
        folder=ROOT/"runs"/arm/f"{name}_{seed}"
        cfg=read(folder/"config.json")
        done=read(folder/"done.json")
        if (done["state"]!="complete" or cfg["split"]!=name or cfg["seed"]!=seed
                or cfg["ledger"]!=digest(ROOT/"ledger.json")):
            raise RuntimeError("Run metadata changed")
        for k in ("model.npz","config.json"):
            if digest(folder/k)!=done["artifacts"][k]["sha256"]:
                raise RuntimeError("Trained artifact changed")
        if arm in ("terrain","mixed","transfer","rankfield") and cfg["resources"]!=provenance(arm):
            raise RuntimeError("Broader study changed")
        if arm in ("shape","revisit"):
            from later import receipts
            if cfg["resources"]!=receipts():
                raise ValueError("Spectral study changed")
        model=Model(folder/"model.npz")
        if model.arm!=arm or model.split!=name or int(model.w["seed"])!=seed:
            raise RuntimeError("Unexpected model")
        if str(model.w["provenance"])!=digest(folder/"config.json"):
            raise RuntimeError("Provenance mismatch")
        receipt[folder.name]=digest(folder/"done.json")
        models.append(model)
    return models,receipt


def forecast(rows,models):
    # Only features and geometry feed the network. Verify portable logits on three held-out examples.
    if not rows:
        return []
    xrows=[]
    for r in rows:
        x=r["x"]
        delta=models[0].channels-x.shape[-1]
        if delta<0:
            raise ValueError("Model narrower than the supplied evidence")
        xrows.append(dict(r,x=np.pad(x,((0,0),(0,0),(0,delta))) if delta else x))
    z=[]
    for m in models:
        net=Transformer(m.channels)
        missing,extra=net.load_state_dict({k:torch.from_numpy(v) for k,v in m.w.items()
            if k.endswith((".weight",".bias"))},strict=False)
        if sorted(missing)!=["subfield.bias","subfield.weight"] or extra:
            raise ValueError("Unexpected tensor keys")
        z.append(predict(net,xrows,torch.device("cpu")))
    result=[]
    for i,r in enumerate(xrows):
        d=r["depth"]
        length=len(grid(d))
        p=np.stack([probabilities(v[i,:length],d,float(m.w["temperature"])) for v,m in zip(z,models)])
        if i<3:
            for m,q in zip(models,p):
                test,_=m.predict(r["x"],d,r["bad"])
                np.testing.assert_allclose(q,test,atol=3.e-5)
        result.append(p)
    return result


def more_rows(base,choice):
    if choice=="all":
        return field_views(base)
    if choice=="vc":
        return extend(base)[len(base):]+add_fields(approved(),["vc"])
    if choice in ("vb","ibl"):
        return add_fields(approved(),[choice])
    raise ValueError(choice)


def evaluate_part(r,p,t):
    prob=p.mean(0)
    a=path(prob,r["depth"],t)
    return dict(r,pred=a,prob=prob)


def cache(arm,name,rows,models,receipts,choice):
    dst=DEST/arm/(name+"_"+choice+".npz")
    doc=dst.with_suffix(".json")
    if dst.is_file() and doc.is_file():
        old=read(doc)
        if old["receipt"]==receipts and digest(dst)==old["sha256"]:
            with np.load(dst,allow_pickle=False) as z:
                if list(z["keys"])==[r["key"] for r in rows]:
                    return np.split(z["predictions"],z["ends"][:-1],axis=1)
    values=forecast(rows,models)
    if not values:
        return []
    with atomic(dst) as f:
        np.savez_compressed(f,keys=[r["key"] for r in rows],ends=np.cumsum([v.shape[1] for v in values]),
                            predictions=np.concatenate(values,axis=1))
    write(doc,dict(receipt=receipts,sha256=digest(dst),count=len(rows),code=code()))
    return values


def ballots(base,views,arm,scheme,choice="all",original=False):
    results=[]
    ids={}
    for name in (("ibl","allen") if scheme=="source" else ("f0","f1","f2","f3","f4")):
        _,_,dev=split(base+views,name)
        def held(r):
            return r["source"] in HOLD[name] if scheme=="source" else r["fold"]==int(name[1])
        probes=[r for r in views if held(r)]
        if original:
            probes+=dev
        if not probes:
            continue
        models,receipt=load_models(arm,name)
        ids.update(receipt)
        # Confirm all additional views have the proper fold and the parent mouse is absent from fit/cal.
        config=read(ROOT/"runs"/arm/(name+"_0")/"config.json")
        fit=set(config["units"]["train"]+config["units"]["cal"])
        partition={r["key"] for r in base+views if held(r)}
        if fit&partition:
            raise RuntimeError("Held-out view entered fitting")
        values=cache(arm,name,probes,models,receipt,choice+("_plus" if original else ""))
        t=models[0].w["transition"]
        if any(not np.array_equal(m.w["transition"],t) for m in models):
            raise ValueError("Ensemble priors differ")
        results.extend(dict(evaluate_part(r,p,t),split=name,posterior=p,prior=t)
                       for r,p in zip(probes,values,strict=True))
        print(arm,name,len(probes))
    return results,ids


def groups(records):
    parts=defaultdict(list)
    for r in records:
        cor="ibl" if r["source"]=="ibl" else "allen"
        y=r["y"]
        if not r.get("wide"):
            parts[cor+"_original"].append(r)
            continue
        short=r.get("short",False)
        sibling=r.get("neg_sibling",False)
        target=np.isin(y,(4,8))
        tissue=(y>=3)&(y<=13)
        kind="short" if short else "new" if sibling else "full"
        parts[cor+"_"+kind].append(r)
        if not short:
            parts[r["source"]+"_"+kind+"_source"].append(r)
        if 4 in y and 8 in y:
            parts[kind+"_crossing"].append(r)
        if not tissue.any():
            parts[kind+"_no_hippocampus"].append(r)
        if short and np.all(y==0):
            parts["cortex_only"].append(r)
        if short and np.all(y==14):
            parts["thalamus_only"].append(r)
        if short and target.any():
            parts["short_at_least_one"].append(r)
    return parts


def compact(seq):
    if not seq:
        return None
    out=extent(seq)
    cross=[]
    five=[]
    for r in seq:
        d,y,a=r["depth"],r["y"],r["pred"]
        if 4 in y and 8 in y:
            cross.append(metrics(a,y,d))
        ok=y>=0
        cells=np.isin(y,(4,8))
        predicted=np.isin(a,(4,8))&ok
        tissue=(y>=3)&(y<=13)
        anyhip=(a>=3)&(a<=13)&ok
        confident=(r["prob"][np.arange(len(y)),a]>=.5)&~r["bad"]
        five.append([int(cells.any()),int(predicted.any() and not cells.any()),
          int((confident&predicted).any() and not cells.any()),int(tissue.any()),
          int(anyhip.any() and not tissue.any()),int((confident&anyhip).any() and not tissue.any()),
          int(cells.sum()),int((cells&hit(y,a,1)).sum()),int(predicted.sum()),
          int((predicted&hit(a,y,1)).sum()),float((a[ok]==y[ok]).mean()),
          float(hit(a,y,2)[ok].mean())])
    sums=np.stack(five).sum(0)
    totals=dict(zip(("has_cell","false_cell","false_confident_cell","has_hip","false_hip","false_confident_hip",
                     "targets","found","called","correct"),map(int,sums[:10])))
    return dict(out,exact=float(sums[10]/len(seq)),within2=float(sums[11]/len(seq)),counts=totals,
               crossings=len(cross),cross_scores=per_probe(cross) if cross else None)


def difference(a,b):
    bymouse=defaultdict(list)
    for u,v in zip(a,b,strict=True):
        if u["key"]!=v["key"]:
            raise ValueError("Unpaired records")
        def acc(r):
            return hit(r["pred"],r["y"],1)[r["y"]>=0].mean()
        bymouse[u["mouse"]].append(acc(v)-acc(u))
    z=[np.mean(v) for v in bymouse.values()]
    return dict(delta=float(np.mean(z)),ci=bootstrap(z),p=signflip(z),mice=len(z))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--arms",nargs="+",required=True)
    ap.add_argument("--scheme",choices=["source","folds"],default="source")
    ap.add_argument("--choice",choices=["all","vb","vc","ibl"],default="all")
    ap.add_argument("--original",action="store_true")
    a=ap.parse_args()
    print("Usage",quota())
    torch.set_num_threads(2)
    orig=load()
    rows=more_rows(orig,a.choice)
    comparisons=dict(arms=a.arms,code=code(),scheme=a.scheme,choice=a.choice,original=a.original,results={})
    reference=None
    for arm in a.arms:
        samples,receipts=ballots(orig,rows,arm,a.scheme,a.choice,a.original)
        data=groups(samples)
        report={}
        for k,part in data.items():
            t=compact(part)
            report[k]=dict(t,paired=difference(reference[k],part) if reference else None)
            if k in ("ibl_full","allen_full","cortex_only","thalamus_only","new_no_hippocampus","ibl_original","allen_original"):
                print(k,len(part),round(t["within1"],4),t["counts"]["false_cell"])
        comparisons["results"][arm]=dict(inputs=receipts,groups=report)
        if reference is None:
            reference=data
    title=a.choice+"_"+a.scheme+"_"+"_".join(a.arms)
    write(DEST/(title+".json"),comparisons)


if __name__=="__main__":
    main()
