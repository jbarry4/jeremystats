"""Strict matched-session expanded field-of-view streams and simulated shortened probes."""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
import multiprocessing
import os
import re
import signal
import time
import traceback

import numpy as np
from scipy.signal import resample_poly

from cohort import ROOT,SRC
from features import block_features, GROUP, SAMPLES
from io4 import code, read, write, digest, quota, atomic
from policy import PIN,catalog,reject,frozen,legacy,mouse
from rangeio import vb_read,ibl_read,Absent
from wide import URL,take

D=ROOT/"field"
MAP="490cbc09fc17cee2612bbff5f5bf4a8d3b9d64fd5658cabd4396f940f95a67b5"
STOP=False
SOURCE={"ibl":"ibl","vb":"allen_vbn","vc":"allen_vc_raw"}


def stop(*_):
    global STOP
    STOP=True


def approved():
    mappings=ROOT/"mappings.json"
    inv=read(ROOT/"inventory.json")
    if digest(mappings)!=MAP or inv["policy"]!=PIN or catalog(SRC)[0]!=inv["rows"]:
        raise ValueError("Inventory or mapping changed")
    files=read(mappings)
    if files["policy"]!=PIN:
        raise ValueError("Mapping policy changed")
    rules=frozen()
    test,sealed,banned=rules
    records={(r["source"],r["unit"]):r for r in inv["rows"]}
    result={}
    for p in files["plans"]:
        s,uid,sid,sub=p["source"],p["uid"],p["session"],p["subject"]
        parent=p["parent"]
        r=records[(s,parent)]
        folder=SRC/"shards"/s/parent
        meta=read(folder/"meta.json")
        spec=meta["spec"]
        if (p["meta"]!=r["meta"] or digest(folder/"meta.json")!=p["meta"] or reject(s,parent,meta,rules)
            or s not in SOURCE.values() or p["insertion"] in sealed or uid in sealed or (s,uid) in banned
            or (s,p["insertion"]) in banned or sub!=spec["subject"] or mouse(sub) in test
            or str(spec["session"])!=sid or r["fold"]!=p["fold"] or not re.fullmatch(r"[A-Za-z0-9_-]+",uid)):
            raise ValueError("Unverified sibling or session")
        if p["existing"]:
            if uid!=parent:
                raise ValueError("Unexpected primary record")
            col_field="channels" if s=="allen_vbn" else "cols"
            old={q["axial_um"]:q[col_field] for q in spec["rows"]}
            if any(a in old and not set(c).issubset(old[a]) for a,c in zip(p["axial"],p["cols"])):
                raise ValueError("Unexpected geometry")
        elif (s,uid) in records or uid==parent or not 0<=p["n_hpf"]<10:
            raise ValueError("Unexpected additional insertion")
        legacy.check_allowed(s,uid,"train")
        if uid in result:
            raise ValueError("Repeated insertion")
        if not (len(p["cols"])==len(p["axial"])==len(p["ccf"])==len(p["y"])):
            raise ValueError("Inconsistent lengths")
        result[uid]=p
    return result


def views(d):
    """Crops imitate an unknown linear shank. Labels never determine the span."""
    yield 0,len(d)
    seen={(0,len(d))}
    for width,centers in ((1260,(0.,.5,1.)),(620,(0.,1.))):
        if d[-1]<=width+60:
            continue
        for f in centers:
            start=round((d[-1]-width)*f)
            j=np.flatnonzero((d>=start)&(d<=start+width))
            if len(j)<8:
                continue
            pair=int(j[0]),int(j[-1]+1)
            if pair not in seen:
                yield pair
                seen.add(pair)


def features(p,uv,j,fs):
    if fs>2000:
        uv=resample_poly(uv,1,2,axis=1)
    if uv.shape!=(len(j),GROUP*SAMPLES) or not np.isfinite(uv).all():
        raise ValueError("Incorrect length or nonfinite")
    std=uv.std(1)
    if not .1<np.median(std)<5000:
        raise ValueError("Inspect signal units")
    bad=(std<.1)|(std>10*np.median(std))|(np.abs(uv).max(1)>50000)
    a=np.asarray(p["axial"],"f")[j]
    d=a[0]-a
    if len(a)<8 or np.diff(d).max()>240 or np.sum(~bad)<6:
        raise Absent("Sparse recording")
    ok=~bad
    cube=uv.reshape(len(j),GROUP,SAMPLES).transpose(1,0,2)
    result=dict(kept=j,bad=bad,depth=d)
    ranges=[]
    for lo,hi in views(d):
        if ok[lo:hi].sum()<4:
            continue
        value=block_features(cube[:,lo:hi],d[lo:hi],bad[lo:hi],625)
        result[f"x{len(ranges)}"]=value.astype("e")
        ranges.append((lo,hi))
    if not ranges or ranges[0]!=(0,len(d)):
        raise ValueError("Full view missing")
    result["ranges"]=np.asarray(ranges)
    return result


def open_record(p):
    source=p["source"]
    folder=SRC/"shards"/source/p["parent"]
    if digest(folder/"meta.json")!=p["meta"]:
        raise ValueError("Parent changed")
    m=read(folder/"meta.json")
    if source=="ibl":
        return ibl_read(p,m)
    if source=="allen_vbn":
        return vb_read(p)
    raw=take(URL.format(p["session"],p["insertion"]))
    cols=np.array([[c[0],c[-1]] for c in p["cols"]])
    uv=(raw.T[cols[:,0]].astype("f")+raw.T[cols[:,1]])*.0975
    return uv,np.arange(len(cols)),raw.nbytes,2500


def one(p):
    file=D/(p["uid"]+".npz")
    start=time.time()
    try:
        uv,j,size,fs=open_record(p)
        result=features(p,uv,j,fs)
        with atomic(file) as f:
            np.savez_compressed(f,**result)
        return dict(state="done",sha256=digest(file),rows=len(j),views=len(result["ranges"]),
                    bytes=file.stat().st_size,streamed=size,fs=fs,elapsed=time.time()-start)
    except Absent as exc:
        return dict(state="absent",reason=str(exc))
    except Exception as exc:
        line=traceback.extract_tb(exc.__traceback__)[-1]
        reason=str(exc)[:125] if isinstance(exc,(ValueError,KeyError,TypeError,RuntimeError,AttributeError)) else ""
        if any(t in reason.lower() for t in ("http","password","token")):
            reason=""
        return dict(state="error",error=type(exc).__name__,site=os.path.basename(line.filename)+":"+str(line.lineno),
                    http_status=getattr(getattr(exc,"response",None),"status_code",None),reason=reason)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--source",choices=SOURCE,required=True)
    ap.add_argument("--pilot",action="store_true")
    ap.add_argument("--workers",default=4,type=int)
    ap.add_argument("--retry",action="store_true")
    a=ap.parse_args()
    if not 1<=a.workers<=(6 if a.source=="ibl" else 8):
        raise ValueError("Invalid stream count")
    print("Quota",quota())
    all_plans=approved()
    plans=[p for p in all_plans.values() if p["source"]==SOURCE[a.source]]
    if a.source=="vc":
        plans=[p for p in plans if not p["existing"]]
    print("Eligible",Counter(p["existing"] for p in plans))
    ledger=ROOT/("field_"+a.source+".json")
    old=read(ledger) if ledger.exists() else {}
    trace=code()
    version={k:v for k,v in trace.items() if k in ("v4/features.py","v4/field.py","v4/rangeio.py")}
    states=old.get("states",{})
    if old and old["version"]!=version and not old.get("pilot"):
        raise RuntimeError("Immutable completed configuration")
    if old.get("version")!=version:
        states={}
    current=dict(mapping=MAP,states=states,version=version,code=trace,complete=False,pilot=a.pilot)
    if a.pilot:
        plans=sum(([p for p in plans if p["existing"]==value][:2] for value in (True,False)),[])
    todo=[]
    for p in plans:
        uid=p["uid"]
        rec=states.get(uid,{})
        f=D/(uid+".npz")
        if rec.get("state")=="done" and f.exists() and digest(f)==rec["sha256"]:
            continue
        if rec.get("state")=="absent" and not a.retry:
            continue
        todo.append(p)
    print("Pending",len(todo))
    signal.signal(signal.SIGUSR1,stop)
    signal.signal(signal.SIGTERM,stop)
    write(ledger,current)
    n=a.workers
    with ProcessPoolExecutor(n,mp_context=multiprocessing.get_context("fork")) as pool:
        for i in range(0,len(todo),max(8,n*4)):
            if STOP:
                raise SystemExit(75)
            quota()
            tasks={pool.submit(one,p):p for p in todo[i:i+max(8,n*4)]}
            pause=False
            for future in as_completed(tasks):
                p=tasks[future]
                uid=p["uid"]
                rec=future.result()
                rec.update(new=not p["existing"],attempts=states.get(uid,{}).get("attempts",0)+1)
                states[uid]=rec
                if a.pilot or rec["state"]=="error":
                    print(uid[:10],rec)
                write(ledger,current)
                if "Rate limit" in rec.get("reason",""):
                    pause=True
            print(i,Counter(s["state"] for s in states.values()))
            if pause or (not a.pilot and len(states)>=8 and all(s["state"]=="error" for s in states.values())):
                raise RuntimeError("Paused due to host limit or repeated failures")
    current["complete"]=not a.pilot and all(states[p["uid"]]["state"] in ("done","absent") for p in plans)
    write(ledger,current)


if __name__=="__main__":
    main()
