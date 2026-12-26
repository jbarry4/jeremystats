"""Small native-spacing point detector for 8–32 contact views.
Three heads learn the probability of a target somewhere on the visible shank
and the distribution of one representative contact conditional on its presence.
"""
from collections import Counter,defaultdict
import argparse
import hashlib

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

from audit import bootstrap
from cohort import ROOT,split
from forecast import HOLD,DEST
from io4 import code,digest,read,write,atomic,quota
from narrow import load_views
from short_signals import OUT,parents,signature,LEDGER

LABELS=(4,8,9)
NAMES=("CA1sp","GCL","Hilus")
VARIANTS={"lfp":85,"shape":109,"all":120}
ART=ROOT/"point"
STEPS=520


def dataset():
    base,dense,weak=parents()
    info=read(LEDGER)
    current=code()
    if (not info["complete"] or info["parents"]!=signature() or
            any(current[k]!=v for k,v in info["version"].items())):
        raise ValueError("Short feature provenance changed")
    controls=load_views(base)
    registry=defaultdict(list)
    for r in controls+weak:
        registry[(r["source"],r["unit"])].append(r)
    for r in dense+weak:
        key=r["key"]
        rec=info["states"][key]
        file=OUT/(key+".npz")
        if rec["state"]!="done" or file.is_symlink() or digest(file)!=rec["sha256"]:
            raise ValueError("Corrupt short evidence")
        rows=registry[(r["source"],r["unit"])]
        if len(rows)!=rec["views"]:
            raise ValueError("Crops mismatch")
        with np.load(file,allow_pickle=False) as z:
            for j,item in enumerate(rows):
                v=z["a"+str(j)].astype("f")
                if v.shape!=(*item["x"].shape[:2],35) or not np.isfinite(v).all():
                    raise ValueError("Incomplete auxiliary features")
                item["x"]=np.concatenate((item["x"],v),axis=-1)
    print("Data",len(controls),len(weak))
    return base,controls,weak


def prepare(seq):
    # All inputs are local to the actually visible contacts. No dataset or target given to the detector.
    n=len(seq)
    x=np.zeros((n,2,32,120),np.float32)
    mask=np.zeros((n,32),bool)
    y=np.zeros((n,3,32),np.float32)
    for i,r in enumerate(seq):
        v=r["x"]
        t=len(r["y"])
        if t>32:
            raise ValueError("Unexpected number of sites")
        x[i,0,:t]=v.mean(0)
        x[i,1,:t]=v[0]
        mask[i,:t]=~r["bad"]
        y[i,:,:t]=(r["y"][None]==np.array(LABELS)[:,None])&(~r["bad"])[None]
    return tuple(torch.from_numpy(t) for t in (x,mask,y))


class PointNet(nn.Module):
    def __init__(self,channels):
        super().__init__()
        self.embed=nn.Linear(channels,40)
        self.convs=nn.ModuleList(nn.Conv1d(40,40,kernel_size=5,padding=2*r,dilation=r) for r in (1,2))
        self.ln=nn.ModuleList(nn.LayerNorm(40) for _ in self.convs)
        self.drop=nn.Dropout(.15)
        self.where=nn.Linear(40,3)
        self.band=nn.Linear(80,3)

    def forward(self,x,mask):
        v=mask.unsqueeze(-1)
        h=F.gelu(self.embed(x))*v
        for conv,norm in zip(self.convs,self.ln):
            z=conv((norm(h)*v).transpose(1,2)).transpose(1,2)
            h=(h+self.drop(F.gelu(z)))*v
        m=h.masked_fill(~v,-1.e4).amax(1)
        features=torch.cat([m,h.sum(1)/v.sum(1)],-1)
        return self.where(h).transpose(1,2).masked_fill(~mask[:,None],-1.e4),self.band(self.drop(features))


def learn(features,index,seq,channels,seed,out):
    x,mask,y=features
    torch.manual_seed(seed)
    rng=np.random.default_rng(seed)
    model=PointNet(channels)
    optim=torch.optim.AdamW(model.parameters(),lr=.0015,weight_decay=.05)
    sched=torch.optim.lr_scheduler.OneCycleLR(optim,.002,total_steps=STEPS,pct_start=.08)
    mice=Counter(seq[j]["mouse"] for j in index)
    weights=np.array([mice[seq[j]["mouse"]]**-.65 for j in index])
    batches=rng.choice(index,(STEPS,64),p=weights/weights.sum())
    for step,rows in enumerate(batches):
        a=x[rows,(torch.rand(len(rows))<.32).long(),:,:channels].clone()
        if channels>=109:
            a[:,:,106]+=torch.randn(len(rows),1)*.4*a[:,:,108]
        a*=1+torch.randn(len(rows),1,channels)*.075
        a*=torch.rand(len(rows),1,channels)>.06
        goal=y[rows]
        denom=goal.sum(2)
        present=(denom>0).float()
        site,band=model(a,mask[rows])
        distribution=goal/denom.clamp_min(1)[:,:,None]
        rank=-(distribution*F.log_softmax(site,dim=-1)).sum()/present.sum().clamp_min(1)
        yes=F.binary_cross_entropy_with_logits(band,present)
        loss=rank+1.6*yes
        optim.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(),1.)
        optim.step()
        sched.step()
    if not torch.isfinite(loss):
        raise ValueError("Nonfinite training")
    with atomic(out) as stream:
        np.savez_compressed(stream,**{k:v.detach().numpy() for k,v in model.state_dict().items()})
    return model


@torch.no_grad()
def prediction(model,features,index,channels):
    x,mask,y=features
    model.eval()
    allq=[]
    for start in range(0,len(index),256):
        rows=index[start:start+256]
        site,exists=model(x[rows,0,:,:channels],mask[rows])
        allq.append((site.softmax(2)*exists.sigmoid()[:,:,None]).numpy())
    return np.concatenate(allq)


def fit_models(features,controls,train,test,scheme,variant,metadata):
    channels=VARIANTS[variant]
    trace=code()
    keys=[controls[j]["key"] for j in train]
    inputs=hashlib.sha256(",".join(keys).encode()).hexdigest()
    result=[]
    for seed in range(3):
        prefix=ART/variant/(scheme+"_"+str(seed))
        out=prefix/"model.npz"
        file=prefix/"receipt.json"
        config=dict(inputs=inputs,version=trace["v4/point.py"],seed=seed,channels=channels,steps=STEPS,
                    ledger=metadata["ledger"],split=scheme,torch=str(torch.__version__))
        if file.exists():
            rec=read(file)
            if rec["config"]!=config or rec["sha256"]!=digest(out):
                raise RuntimeError("Point artifact changed")
            model=PointNet(channels)
            with np.load(out,allow_pickle=False) as w:
                model.load_state_dict({k:torch.from_numpy(v) for k,v in w.items()})
        else:
            model=learn(features,train,controls,channels,seed,out)
            write(file,dict(config=config,state="done",sha256=digest(out),bytes=out.stat().st_size))
        metadata["models"][prefix.name]=digest(file)
        result.append(prediction(model,features,test,channels))
    return np.stack(result)


def observations(index,seq,preds,weak=False):
    values=defaultdict(list)
    for i,j in enumerate(index):
        r=seq[j]
        y=r["y"]
        n=len(y)
        for h,target in enumerate(LABELS):
            claimed=bool(r["claim"]==0 if h==0 else r["claim"]==3) if weak else bool(
                 np.isin(y,range(3,7) if h==0 else range(7,11)).any())
            if not claimed:
                continue
            q=preds[:,i,h,:n]
            p=q.mean(0)
            mask=r["bad"]
            local=(np.pad(p,(1,1))[:-2]+p+np.pad(p,(1,1))[2:])
            # Prefer an actual interior row when a peak is tied.
            score=np.where(mask,-1.,local+.0001*p)
            b=int(score.argmax())
            sites=np.flatnonzero(y==target)
            center=(n-1)//2
            def ok(k):
                return bool(np.abs(sites-k).min(initial=99)<=1)
            vals=dict(mouse=r["mouse"],fold=r["fold"],w=n,id=r["unit"],row=b+1,source=r["source"],
                   best=float(local[b]),present=bool(len(sites)),exact=bool(y[b]==target),near=ok(b),
                   middle=ok(center),mass=float(p.sum()),chance=float(np.mean([ok(k) for k in range(n)])),
                   seed=[ok(int(np.convolve(u,np.ones(3),"same").argmax())) for u in q])
            if weak:
                vals.update(pitch=float(np.median(np.diff(r["depth"]))),known=[int(k+1) for k in np.flatnonzero(y==9)])
            values[NAMES[h]].append(vals)
    return values


def stats(records,threshold):
    chosen=[v for v in records if v["best"]>=threshold]
    bymouse=defaultdict(list)
    for v in chosen:
        bymouse[v["mouse"]].append(v["near"])
    scores=[np.mean(v) for v in bymouse.values()]
    n=sum(v["present"] for v in records)
    present=[r for r in chosen if r["present"]]
    def rate(rows,k):
        return float(np.mean([r[k] for r in rows])) if rows else None
    return dict(available=len(records),present=n,chosen=len(chosen),mice=len(scores),
                correct=sum(v["near"] for v in chosen),within1=rate(chosen,"near"),exact=rate(chosen,"exact"),
                given_present=rate(present,"near"),central=rate(present,"middle"),uniform=rate(present,"chance"),
                seed_given_present=np.mean([v["seed"] for v in present],axis=0).tolist() if present else None,
                mouse_rate=float(np.mean(scores)) if scores else None,interval=bootstrap(scores),
                recovery=sum(v["near"] for v in chosen)/n if n else None,
                fp=sum(not v["present"] for v in chosen))


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--variant",required=True,choices=VARIANTS)
    a=ap.parse_args()
    torch.set_num_threads(1)
    print("Usage",quota())
    base,controls,weak=dataset()
    combined=controls+weak
    features=prepare(combined)
    out=dict(code=code(),variant=a.variant,ledger=digest(LEDGER),models={},measurements={},train_labels_added=0)
    novel=defaultdict(list)
    thresholds={}
    for scheme in ("source","folds"):
        scores=defaultdict(list)
        for name in (("ibl","allen") if scheme=="source" else ("f0","f1","f2","f3","f4")):
            train,cal,_=split(base,name)
            fit={r["mouse"] for r in train}
            held=set(HOLD[name]) if scheme=="source" else None
            take=lambda r:r["source"] in held if held else r["fold"]==int(name[1])
            train_index=np.array([i for i,r in enumerate(controls) if r["mouse"] in fit])
            test=np.array([i for i,r in enumerate(controls) if take(r)])
            additional=[i+len(controls) for i,r in enumerate(weak) if scheme=="folds" and take(r)]
            if fit&{combined[j]["mouse"] for j in list(test)+additional}:
                raise RuntimeError("Mouse overlap")
            allrows=np.array(list(test)+additional)
            pred=fit_models(features,controls,train_index,allrows,name,a.variant,out)
            for k,v in observations(test,combined,pred).items():
                scores[k].extend(v)
            if additional:
                for k,v in observations(additional,combined,pred[:,len(test):],weak=True).items():
                    novel[k].extend(v)
            print(name,len(test),len(additional))
        info={}
        for k,seq in scores.items():
            dev=[v for v in seq if v["fold"]<2]
            report=[v for v in seq if v["fold"]>=2]
            grid=[dict(threshold=t,**stats(dev,t)) for t in (0.,.1,.2,.3,.4,.5,.6,.7,.8)]
            if scheme=="source":
                good=[r for r in grid if r["mice"]>=10 and r["mouse_rate"]>=.8]
                thresholds[k]=good[0]["threshold"] if good else None
            t=thresholds[k]
            info[k]=dict(tuning=grid,all_report=stats(report,0.),selected=stats(report,t) if t is not None else None,
                       threshold=t,by_width={str(w):stats([r for r in report if r["w"]==w],0.)
                                                for w in (8,10,11,16,32)})
            print(scheme,k,t,info[k]["all_report"]["given_present"],info[k]["all_report"]["within1"])
        out["measurements"][scheme]=info
    # A source's own supplied hilar landmark can verify only a hilar contact.
    real=[r for r in novel["Hilus"] if r["present"]]
    out["author_hilus"]=stats(real,0.)
    print("Author channel",out["author_hilus"])
    out["proposals"]=[]
    for k in ("CA1sp","GCL"):
        t=thresholds[k]
        q=out["measurements"]["source"][k]["selected"]
        if t is None or q["mice"]<10 or q["mouse_rate"]<.8 or q["interval"][0]<.65:
            continue
        for r in novel[k]:
            if (r["best"]>=t and np.isclose(r["pitch"],20.) and
                    r["row"] not in r["known"] and not (r["source"]=="buzsaki_dandi" and k=="GCL")):
                out["proposals"].append(dict(unit=r["id"],contact=r["row"],candidate=k,score=r["best"]))
    write(DEST/("points_"+a.variant+".json"),out)


if __name__=="__main__":
    main()
