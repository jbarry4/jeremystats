"""Extract auxiliary features only on the approved shard clock. Skip unpaired windows."""
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
import multiprocessing
import os
from pathlib import Path
import signal

import numpy as np
from cohort import ROOT,SRC,load
from fastband import summarize
from features import GROUP
from io4 import digest,code,read,write,atomic,quota
from policy import PIN,reject,frozen

DIR=ROOT/"fast"
LEDGER=ROOT/"fast.json"


def init():
    global rules
    rules=frozen()


def task(r):
    folder=SRC/"shards"/r["source"]/r["unit"]
    meta=read(folder/"meta.json")
    if reject(r["source"],r["unit"],meta,rules) or digest(folder/"meta.json")!=r["meta"]:
        raise ValueError("Admission changed")
    k=r["key"]
    file=folder/"win_fast.npy"
    if meta.get("n_fast",0)<2 or meta.get("fast_fs",0)<12500:
        return dict(state="absent",reason="no matching high-rate view")
    if not file.is_file() or file.is_symlink() or (folder/"windows.npz").is_symlink():
        raise ValueError("Bad fast-band input")
    if meta["fast_fs_stored"]!=250 or meta["win_fast_n"]!=512:
        raise ValueError("Wrong envelope clock")
    with np.load(folder/"windows.npz",allow_pickle=False) as z:
        source=z["fast_index"]
    with np.load(ROOT/"tokens"/(k+".npz"),allow_pickle=False) as z:
        windows=z["indices"]
    if len(source)!=len(set(source)) or source.max()>=r["nwin"] or source.min()<0:
        raise ValueError("Unpaired window")
    raw=np.load(file,allow_pickle=False,mmap_mode="r")
    if raw.shape!=(len(source),2,r["n"],512) or raw.dtype!=np.float16:
        raise ValueError("Incorrect fast-band shape")
    data=[]
    for indices in windows.reshape(-1,GROUP):
        v=raw[np.isin(source,indices)]
        data.append(summarize(v,r["depth"],r["bad"]))
    aux=np.stack(data)
    if not aux[:,:,-1].any():
        return dict(state="absent",reason="insufficient pairs")
    out=DIR/(k+".npz")
    with atomic(out) as f:
        np.savez_compressed(f,x=aux.astype("e"))
    return dict(state="done",sha256=digest(out),bytes=out.stat().st_size,
            blocks=int((aux[:,:,10]>0).any(1).sum()),observed=int(np.isin(source,windows).sum()))


def join(rows):
    rec=read(LEDGER)
    if not rec["complete"] or rec["policy"]!=PIN or rec["ledger"]!=digest(ROOT/"ledger.json"):
        raise ValueError("Invalid fast cohort")
    result=[]
    for r in rows:
        v=rec["states"][r["key"]]
        if v["state"]=="done":
            f=DIR/(r["key"]+".npz")
            if digest(f)!=v["sha256"] or f.is_symlink():
                raise ValueError("Incorrect auxiliary features")
            with np.load(f,allow_pickle=False) as z:
                x=z["x"].astype("f")
        elif v["state"]=="absent":
            x=np.zeros((*r["x"].shape[:2],11),"f")
        else:
            raise ValueError("Fast pass incomplete")
        result.append(dict(r,x=np.concatenate((r["x"],x),axis=-1)))
    return result


def main():
    print("Usage",quota())
    rows=load()
    trace=code()
    version={k:v for k,v in trace.items() if k in ("v4/fastband.py","v4/fastcheck.py")}
    old=read(LEDGER) if LEDGER.exists() else {}
    states=old.get("states",{}) if old.get("version")==version else {}
    rec=dict(complete=False,version=version,code=trace,states=states,ledger=digest(ROOT/"ledger.json"),policy=PIN)
    todo=[]
    for r in rows:
        k=r["key"]
        prior=states.get(k,{})
        if prior.get("state")=="absent":
            continue
        if prior.get("state")!="done" or digest(DIR/(k+".npz"))!=prior["sha256"]:
            todo.append({j:r[j] for j in ("key","source","unit","meta","depth","bad","n","nwin")})
    write(LEDGER,rec)
    n=int(os.getenv("SLURM_CPUS_PER_TASK",2))
    with ProcessPoolExecutor(n,mp_context=multiprocessing.get_context("fork"),initializer=init) as pool:
        for i in range(0,len(todo),96):
            quota()
            batch=todo[i:i+96]
            tasks=[(r,pool.submit(task,r)) for r in batch]
            for r,future in tasks:
                k=r["key"]
                try:
                    state=future.result()
                except Exception as exc:
                    state=dict(state="error",reason=repr(exc))
                    print("FAILED",r["source"],r["unit"],state)
                state["attempts"]=states.get(k,{}).get("attempts",0)+1
                states[k]=state
            write(LEDGER,rec)
    rec["complete"]=not any(v["state"]=="error" for v in states.values())
    rec["counts"]=dict(Counter(r["source"] for r in rows if states[r["key"]]["state"]=="done"))
    print(rec["counts"],Counter(v["state"] for v in states.values()))
    write(LEDGER,rec)
    if not rec["complete"]:
        raise RuntimeError("Review missing pairs")


if __name__=="__main__":
    main()
