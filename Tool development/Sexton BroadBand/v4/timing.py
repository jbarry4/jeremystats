"""Paired stationary duration audit. No fitting, model selection, or target editing."""
from collections import defaultdict
from pathlib import Path
import hashlib
import numpy as np

from audit import BASE, bootstrap, members, extent, infer
from cohort import ROOT, load, split
from compare import signflip
from duration import LAST, DST, sample
from engine import Model, path
from features import SAMPLES, GROUP, FS
from io4 import code, digest, read, write, quota
from reading import replay
from score import metrics, per_probe, hit
from span import extend, OUT, restrict
from wide import verified

STEPS=(1,2,4,8,12)


def verified_span(i):
    name="f"+str(i)
    rec=read(OUT/"cross.json")
    m=[]
    for s in range(3):
        folder=OUT/f"{name}_{s}"
        f=folder/"done.json"
        model=folder/"model.npz"
        if (rec["inputs"][folder.name]!=digest(f) or
                digest(model)!=read(f)["artifacts"]["model.npz"]["sha256"]):
            raise RuntimeError("Changed full-span model")
        m.append(Model(model))
        if m[-1].split!=name:
            raise RuntimeError("Wrong fold")
    return m


def diff(a,b):
    samples=defaultdict(list)
    for x,y in zip(a,b,strict=True):
        if x["unit"]!=y["unit"] or not np.array_equal(x["y"],y["y"]):
            raise ValueError("Unpaired")
        samples[x["mouse"]].append(y["scores"]["within1"]-x["scores"]["within1"])
    changes=[np.mean(v) for v in samples.values()]
    return dict(mean=float(np.mean(changes)),ci=bootstrap(changes),p=signflip(changes),n=len(changes))


def predict(r,models,b):
    d,y=r["depth"],r["y"]
    outputs=[m.predict(r["x"][:b],d,r["bad"])[0] for m in models]
    transition=models[0].w["transition"]
    prob=np.mean(outputs,0)
    a=path(prob,d,transition)
    ok=y>=0
    seed_hits=[float(hit(path(v,d,transition),y,1)[ok].mean()) for v in outputs]
    valid=~r["bad"]
    peaks={}
    if 4 in y and "peaks" in r:
        v=np.median(r["peaks"][:b],axis=0)[1]
        z=((v-v.mean())/max(v.std(),1.e-6)).clip(-3,3)
        q=np.log(np.maximum(prob[valid,4],1.e-7))
        for name,t in (("ca1",q),("coupled",q+.35*z)):
            peaks[name]=float(abs(d[valid][np.argmax(t)]-d[y==4].mean()))
    return dict(r,pred=a,scores=dict(exact=float((a[ok]==y[ok]).mean()),within1=float(hit(a,y,1)[ok].mean()),
               within2=float(hit(a,y,2)[ok].mean())),seeds=seed_hits,point=peaks)


def summarize(cur,ref=None):
    cross=[metrics(r["pred"],r["y"],r["depth"]) for r in cur if 4 in r["y"] and 8 in r["y"]]
    extra={}
    for k in ("ca1","coupled"):
        v=np.array([r["point"][k] for r in cur if k in r["point"]])
        if len(v):
            extra[k]=dict(count=len(v),within80=float((v<=80).mean()),median=float(np.median(v)))
    return dict(scores={k:float(np.mean([r["scores"][k] for r in cur])) for k in cur[0]["scores"]},
                seeds=np.mean([r["seeds"] for r in cur],0).tolist(),probes=len(cur),crossings=len(cross),
                crossing=per_probe(cross) if cross else None,point=extra,
                change_vs_first=diff(ref,cur) if ref is not None else None,
                regions=extent(cur)["regions"])


def timed_rows(rows):
    ledger=read(ROOT/"duration.json")
    if (not ledger["complete"] or ledger["wide"]!=digest(ROOT/"wide.json")
            or ledger["units"]!=sample(verified())):
        raise ValueError("Unverified duration sample")
    source={r["unit"]:r for r in rows if r.get("wide")}
    timed=[]
    for uid in ledger["units"]:
        r=source[uid]
        x,p=[],[]
        for j in range(LAST):
            key=uid+"_"+str(j)
            f=DST/(key+".npz")
            if f.is_symlink() or digest(f)!=ledger["hashes"][key]:
                raise ValueError("Damaged timing data")
            with np.load(f,allow_pickle=False) as z:
                x.append(z["x"])
                p.append(z["peaks"])
        if not np.array_equal(x[0],r["x"][0]):
            raise RuntimeError("Time zero does not reproduce the single-block read")
        timed.append(dict(r,x=np.stack(x),peaks=np.stack(p)))
    if len(timed)!=len({r["mouse"] for r in timed}):
        raise RuntimeError("More than one probe per mouse")
    return timed


def main():
    print("Quota",quota())
    orig=load()
    rows=extend(orig)
    wide=rows[len(orig):]
    timed=timed_rows(rows)
    print("Verified",len(timed),"independent development probes")
    base={i:members(f"f{i}") for i in range(5)}
    span={i:verified_span(i) for i in range(5)}
    for i in range(5):
        fit,cal,_=split(rows,"f"+str(i))
        all_mice={r["mouse"] for r in fit+cal}
        if any(r["mouse"] in all_mice for r in wide if r["fold"]==i):
            raise ValueError("Held-out probe leaked")
    out=dict(code=code(),parent=digest(OUT/"cross.json"),timing=digest(ROOT/"duration.json"))
    first=[predict(r,base[r["fold"]],1) for r in wide]
    second=[predict(r,span[r["fold"]],1) for r in wide]
    out["single"]={"base":summarize(first),"span":summarize(second,first)}
    out["overlap"]={key:extent([restrict(r) for r in group]) for key,group in (("base",first),("span",second))}
    print("Span effect",out["single"]["span"]["change_vs_first"])
    out["time"]={}
    for k,family in (("span",span),("base",base)):
        out["time"][k]=[]
        seqs=[]
        for b in STEPS:
            sequence=[predict(r,family[r["fold"]],b) for r in timed]
            seqs.append(sequence)
            entry=summarize(sequence,seqs[0])
            entry["seconds"]=b*GROUP*SAMPLES/FS
            print(k,b,entry["scores"],entry["change_vs_first"])
            out["time"][k].append(entry)
        out["time"][k][-1]["change_vs_98"]=diff(seqs[2],seqs[-1])
    eligible=[r for r in wide if 0 in r["y"] and 14 in r["y"] and len(r["y"])>=120]
    example=min(eligible,key=lambda r:hashlib.sha256(r["unit"].encode()).digest())
    for k,folder in (("base",BASE),("span",OUT)):
        demo=replay(example,[folder/f"f{example['fold']}_{s}" for s in range(3)],1.)
        demo["arm"]=k
        write(OUT/f"example_{k}.json",demo)
    write(OUT/"timing.json",out)


if __name__=="__main__":
    main()
