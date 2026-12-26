"""Negative and positive short shank controls made from already admitted awake voltage.
Blind crop locations, fresh common average, amplitude and phase features per short shank.
"""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
import multiprocessing
import signal

import numpy as np

from cohort import ROOT,SRC,load
from features import SAMPLES,GROUP,block_features
from io4 import atomic,code,read,write,digest,quota
from policy import frozen,reject,MAIN

OUT=ROOT/"narrow"
WIDTHS=(8,10,11,16,32)
STOP=False


def stop(*_):
    global STOP
    STOP=True


def candidates(base):
    return [r for r in base if r["source"] in MAIN and r["tier"]=="B" and r["nyquist"]>=230
        and len(r["depth"])>=16 and np.isclose(np.median(np.diff(r["depth"])),20)]


def make(r):
    src,uid,k=r["source"],r["unit"],r["key"]
    file=OUT/(k+".npz")
    folder=SRC/"shards"/src/uid
    meta=read(folder/"meta.json")
    if (digest(folder/"meta.json")!=r["meta"] or reject(src,uid,meta,rules) or
             (folder/"win_lfp.npy").is_symlink()):
        raise RuntimeError("Unexpected source")
    d,bad=r["depth"],r["bad"]
    with np.load(ROOT/"tokens"/(k+".npz"),allow_pickle=False) as z:
        frames=z["indices"]
    raw=np.load(folder/"win_lfp.npy",mmap_mode="r",allow_pickle=False)
    if raw.dtype!=np.int16 or raw.shape!=(r["nwin"],len(d),SAMPLES):
        raise RuntimeError("Unexpected input geometry")
    rng=np.random.default_rng(int(k[:12],16))
    cuts=[]
    for w in WIDTHS:
        allowed=[i for i in range(len(d)-w+1) if not bad[i:i+w].any() and
                 np.all(np.diff(d[i:i+w])==20)]
        if not allowed:
            continue
        for lo in sorted(rng.choice(allowed,size=min(4,len(allowed)),replace=False)):
            cuts.append((lo,lo+w))
    blocks=[[] for _ in cuts]
    for ids in frames.reshape(-1,GROUP):
        x=raw[ids].astype("f")*.25
        for i,(lo,hi) in enumerate(cuts):
            blocks[i].append(block_features(x[:,lo:hi],d[lo:hi]-d[lo],bad[lo:hi],r["nyquist"]))
    with atomic(file) as stream:
        np.savez_compressed(stream,cuts=np.asarray(cuts,dtype=np.int16).reshape(-1,2),
                             **{"x"+str(i):np.stack(b).astype("e") for i,b in enumerate(blocks)})
    return dict(state="done",count=len(cuts),sha256=digest(file),bytes=file.stat().st_size)


def verify():
    global rules
    rules=frozen()


def load_views(base):
    ledger=read(ROOT/"narrow.json")
    if (not ledger["complete"] or ledger["parent"]!=digest(ROOT/"ledger.json") or
            any(code()[k]!=v for k,v in ledger["version"].items())):
        raise RuntimeError("Short view study changed")
    seq=candidates(base)
    if {r["key"] for r in seq}!=set(ledger["states"]):
        raise RuntimeError("Different subjects")
    out=[]
    for r in seq:
        rec=ledger["states"][r["key"]]
        f=OUT/(r["key"]+".npz")
        if rec["state"]!="done" or f.is_symlink() or digest(f)!=rec["sha256"]:
            raise ValueError("Unverified views")
        with np.load(f,allow_pickle=False) as z:
            for i,(lo,hi) in enumerate(z["cuts"]):
                x=z["x"+str(i)].astype("f")
                part=slice(lo,hi)
                if not np.isfinite(x).all() or x.shape[1:]!=(hi-lo,85) or hi-lo not in WIDTHS:
                    raise ValueError("Unexpected features")
                key=hashlib.sha256((rec["sha256"]+":"+str(i)).encode()).hexdigest()
                out.append(dict(r,depth=r["depth"][part]-r["depth"][lo],x=x,y=r["y"][part],
                       key=key,bad=r["bad"][part],sub=r["sub"][part],crossing=False))
    return out


def main():
    print(quota())
    seq=candidates(load())
    print("Dense reference",Counter(r["source"] for r in seq))
    trace=code()
    version={k:v for k,v in trace.items() if k in ("v4/features.py","v4/narrow.py","v4/policy.py")}
    ledger=ROOT/"narrow.json"
    prior=read(ledger) if ledger.exists() else {}
    if prior and (prior["version"]!=version or prior["parent"]!=digest(ROOT/"ledger.json")):
        raise ValueError("Different study")
    states=prior.get("states",{})
    todo=[]
    for r in seq:
        k=r["key"]
        f=OUT/(k+".npz")
        if k not in states or not f.is_file() or digest(f)!=states[k]["sha256"]:
            todo.append(r)
    doc=dict(states=states,version=version,code=trace,parent=digest(ROOT/"ledger.json"),complete=False)
    if todo:
        write(ledger,doc)
    signal.signal(signal.SIGUSR1,stop)
    signal.signal(signal.SIGTERM,stop)
    with ProcessPoolExecutor(6,mp_context=multiprocessing.get_context("fork"),initializer=verify) as pool:
        for i in range(0,len(todo),24):
            if STOP:
                raise SystemExit(75)
            quota()
            batch=todo[i:i+24]
            for r,t in zip(batch,pool.map(make,batch),strict=True):
                key=r["key"]
                states[key]=dict(t,attempts=states.get(key,{}).get("attempts",0)+1)
            write(ledger,doc)
            print(len(states),"parents")
    doc["complete"]=True
    write(ledger,doc)
    print("Complete",sum(v["count"] for v in states.values()))


if __name__=="__main__":
    main()
