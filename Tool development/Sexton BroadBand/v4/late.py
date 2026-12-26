"""Use spike envelopes only as a local landmark likelihood when recorded.
A missing envelope cannot alter any output. Fit only on the other source family.
"""
from collections import Counter,defaultdict
import numpy as np
from scipy.optimize import minimize
from scipy.special import softmax, log_softmax
from scipy.ndimage import gaussian_filter1d

from engine import path
from features import neighbors, N_FEATURES
from io4 import code,read,quota,digest,write,atomic
from score import metrics,per_probe,hit


def descriptors(x,d):
    fast=x[:,:,N_FEATURES:]
    mask=fast[:,:,-1]>.5
    raw=(fast[:,:,:-1]*mask[:,:,None]).sum(0)/np.maximum(mask.sum(0)[:,None],1)
    ok=mask.any(0)
    # Include symmetric center-to-surround differences, with no input from identity or location.
    out=np.zeros((len(d),30))
    if ok.sum()>=4:
        v=raw[ok]
        z=d[ok]
        levels=[v]
        for width in (80,200):
            a,b=neighbors(z,-width),neighbors(z,width)
            levels.append(v-.5*(v[a]+v[b]))
        out[ok]=np.column_stack(levels)
    return out,ok


def fit(rows):
    values,targets,weights=[],[],[]
    nmouse=Counter(r["mouse"] for r in rows)
    for r in rows:
        f,ok=descriptors(r["x"],r["depth"])
        y=r["y"]
        sel=(y>=0)&ok
        if sel.sum()<8:
            continue
        # Broad labels permit translation noise in either direction. Train a likelihood ratio
        # for each of two cell layers, keeping missing or noncell contacts out of the target.
        dv=r["depth"][:,None]-r["depth"][None,:]
        w=np.exp(-.5*(dv/55)**2)*(y>=0)
        w/=np.maximum(w.sum(1,keepdims=True),1.e-8)
        probability=w@np.stack([y==4,y==8,~np.isin(y,(4,8))],1)
        values.append(f[sel])
        targets.append(probability[sel])
        weights.extend([1./(sel.sum()*nmouse[r["mouse"]])]*sel.sum())
    x=np.concatenate(values)
    q=np.concatenate(targets)
    mass=np.array(weights)
    mass/=mass.sum()
    avg=mass@x
    scale=np.maximum((mass@(x-avg)**2)**.5,.15)
    z=np.column_stack([np.clip((x-avg)/scale,-5,5),np.ones(len(x))])
    def objective(w):
        b=w.reshape(z.shape[1],3)
        l=log_softmax(z@b,axis=1)
        loss=-mass@(l*q).sum(1)+.002*(b[:-1]**2).sum()
        g=z.T@((np.exp(l)-q)*mass[:,None])
        g[:-1]+=.004*b[:-1]
        return loss,g.ravel()
    m=minimize(objective,np.zeros(z.shape[1]*3),jac=True,method="L-BFGS-B")
    if not m.success:
        raise ValueError("Landmark fit did not converge")
    return dict(avg=avg,scale=scale,coef=m.x.reshape(z.shape[1],3),prior=np.log(mass@q))


def modifier(r,model):
    x,ok=descriptors(r["x"],r["depth"])
    z=np.column_stack([np.clip((x-model["avg"])/model["scale"],-5,5),np.ones(len(x))])
    scores=log_softmax(z@model["coef"],axis=1)-model["prior"]
    lr=(scores[:,:2]-scores[:,2:]).clip(-2.,2.)
    lr[~ok]=0
    return lr


def fuse(p,lr,amount):
    if not amount or not lr.any():
        return p
    q=p.copy()
    q[:,(4,8)]*=np.exp(amount*lr)
    return q/q.sum(1,keepdims=True)


def run():
    from cohort import ROOT,load,split
    from fastcheck import join
    from forecast import forecast,load_models
    from audit import bootstrap
    from compare import signflip
    from torch import set_num_threads
    from policy import IBL,ALLEN
    set_num_threads(2)
    print("Usage",quota())
    raw=load()
    rows=join(raw)
    source={r["key"]:r for r in raw}
    summary=dict(code=code(),parent=digest(ROOT/"fast.json"),groups={})
    folder=ROOT/"runs"/"late"
    for family in ("ibl","allen"):
        fitrows,cal,dev=split(rows,family)
        models,receipt=load_models("depth1",family)
        t=models[0].w["transition"]
        head=fit([r for r in fitrows if r["source"] in ("ibl","allen_vc_raw")])
        full=dev
        chosen={}
        for segment,probe in (("cal",cal),("full",dev)):
            active=[r for r in probe if np.any(r["x"][:,:,-1]) and r["crossing"]]
            preds=forecast([source[r["key"]] for r in active],models)
            likelihoods=[modifier(r,head) for r in active]
            def evaluate(amount,seed=None):
                scores=[]
                for r,p,lr in zip(active,preds,likelihoods):
                    q=fuse(p.mean(0) if seed is None else p[seed],lr,amount)
                    a=path(q,r["depth"],t)
                    scores.append(metrics(a,r["y"],r["depth"]))
                return scores
            if not active:
                raise ValueError("No calibration sample for fast evidence")
            ref=evaluate(0)
            if segment=="cal":
                grid=[dict(gain=v,**per_probe(evaluate(v))) for v in (0.,.25,.5,1.,1.5)]
                choices=[v for v in grid if v["within1"]>=grid[0]["within1"]-.005]
                best=max(choices,key=lambda v:v["cell_recall"]*v["cell_precision"]/
                            (v["cell_recall"]+v["cell_precision"]+.0001))
                chosen.update(fit_mice=len({r["mouse"] for r in fitrows if np.any(r["x"][:,:,-1])}),
                              calibration_mice=len({r["mouse"] for r in active}),calibration=grid,
                              amount=best["gain"],calibration_probes=len(active))
                continue
            gain=chosen["amount"]
            after=evaluate(gain)
            paired={}
            for metric in ("within1","cell_recall"):
                diffs=defaultdict(list)
                for r,x,y in zip(active,ref,after):
                    diffs[r["mouse"]].append(y[metric]-x[metric])
                z=[np.mean(v) for v in diffs.values()]
                paired[metric]=dict(delta=float(np.mean(z)),ci=bootstrap(z),p=signflip(z))
            full_strength=per_probe(evaluate(1.))
            chosen.update(probes=len(active),mice=len({r["mouse"] for r in active}),
                          original=per_probe(ref),adjusted=per_probe(after),fixed_gain_1=full_strength,
                          paired=paired,untouched=len(full)-len(active),models=receipt,
                          seeds=[dict(original=per_probe(evaluate(0.,s)),
                                      adjusted=per_probe(evaluate(gain,s))) for s in range(3)])
        out=folder/(family+".npz")
        with atomic(out) as f:
            np.savez_compressed(f,**head,gain=chosen["amount"])
        chosen.update(hash=digest(out))
        summary["groups"][family]=chosen
        print(family,chosen["amount"],chosen["paired"])
    write(folder/"late.json",summary)


if __name__=="__main__":
    run()
