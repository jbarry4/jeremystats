"""Independent continuous slice at 15 minutes. Same eligible insertions and no new sessions.
One full view, predetermined proximal, central and distal views, and two blind interior views.
"""
import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor,as_completed
import hashlib
import multiprocessing
import os
import signal
import time
import traceback

import numpy as np
from scipy.signal import resample_poly
from cohort import SRC,ROOT
from features import block_features,GROUP,SAMPLES
from field import approved,views,MAP,SOURCE
from rangeio import ibl_read, vb_read, limited, Absent
from wide import URL, N
from spectra import contrast
from io4 import digest, code, write, read, atomic, quota

OUT=ROOT/"second"
T0=900
STOP=False


def raw(p):
    if p["source"]=="ibl":
        folder=SRC/"shards"/p["source"]/p["parent"]
        if digest(folder/"meta.json")!=p["meta"]:
            raise ValueError("Parent changed")
        return ibl_read(p,read(folder/"meta.json"),start=T0)
    if p["source"]=="allen_vbn":
        return vb_read(p,start=T0)
    start=T0*2500*768
    data,size=limited(URL.format(p["session"],p["insertion"]),start,start+768*N)
    if size<start+768*N+768*2500*300:
        raise Absent("Insufficient awake duration")
    x=np.frombuffer(data,"<i2").reshape(-1,384)
    ab=np.asarray([[c[0],c[-1]] for c in p["cols"]])
    v=(x.T[ab[:,0]].astype("f")+x.T[ab[:,1]])*.0975
    return v,np.arange(len(ab)),x.nbytes,2500


def interior(uid,d):
    rng=np.random.default_rng(int(hashlib.sha256(("random_shank"+uid).encode()).hexdigest()[:12],16))
    for width in (1240,600):
        if d[-1]<width+120:
            continue
        start=rng.uniform(40,d[-1]-width-40)
        idx=np.flatnonzero((d>=start)&(d<=start+width))
        if len(idx)>=8:
            yield int(idx[0]),int(idx[-1]+1)


def transform(p,uv,j,fs):
    if fs>2000:
        uv=resample_poly(uv,1,2,axis=1)
    if uv.shape!=(len(j),SAMPLES*GROUP) or not np.isfinite(uv).all():
        raise ValueError("Recording integrity")
    a=np.asarray(p["axial"],"f")[j]
    d=a[0]-a
    std=uv.std(1)
    if not .1<np.median(std)<5000:
        raise ValueError("Inspect scale")
    bad=(std<.1)|(std>10*np.median(std))|(np.abs(uv).max(1)>50000)
    windows=uv.reshape(len(d),GROUP,SAMPLES).transpose(1,0,2)
    buffers=dict(kept=j,depth=d,bad=bad)
    items=[]
    # Wide gaps form separate, usable stretches. No training interpolation across them.
    parts=np.split(np.arange(len(d)),np.flatnonzero(np.diff(d)>240)+1)
    for indices in parts:
        if len(indices)<8 or (~bad[indices]).sum()<6:
            continue
        section=d[indices]-d[indices[0]]
        spans=[(lo,hi,0 if i==0 and len(parts)==1 else 1)
               for i,(lo,hi) in enumerate(views(section))]
        spans.extend((lo,hi,2) for lo,hi in interior(p["uid"],section))
        for lo,hi,kind in spans:
            l,h=indices[0]+lo,indices[0]+hi
            if (~bad[l:h]).sum()<4 or any(r[0]==l and r[1]==h for r in items):
                continue
            block=windows[:,l:h]
            x=block_features(block,d[l:h],bad[l:h],625)
            fresh=contrast(block,d[l:h],bad[l:h],625)
            buffers["x"+str(len(items))]=np.column_stack([x,fresh]).astype("e")
            items.append((l,h,kind))
    if not items:
        raise Absent("Sparse")
    return dict(buffers,ranges=np.array(items))


def one(p):
    f=OUT/(p["uid"]+".npz")
    t=time.time()
    try:
        uv,j,size,fs=raw(p)
        data=transform(p,uv,j,fs)
        with atomic(f) as stream:
            np.savez_compressed(stream,**data)
        return dict(state="done",sha256=digest(f),rows=len(j),fs=fs,streamed=size,
                    bytes=f.stat().st_size,views=len(data["ranges"]),elapsed=time.time()-t)
    except Absent as e:
        return dict(state="absent",reason=str(e))
    except Exception as e:
        line=traceback.extract_tb(e.__traceback__)[-1]
        return dict(state="error",reason=type(e).__name__,site=os.path.basename(line.filename)+":"+str(line.lineno),
                    limited="Rate limit" in str(e) or getattr(getattr(e,"response",None),"status_code",None)==429)


def stop(*_):
    global STOP
    STOP=True


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--source",choices=["allen","ibl"],required=True)
    ap.add_argument("--workers",type=int,required=True)
    ap.add_argument("--pilot",action="store_true")
    a=ap.parse_args()
    if not 1<=a.workers<=(1 if a.source=="ibl" else 8):
        raise ValueError("Stream count")
    print("Quota",quota())
    signal.signal(signal.SIGUSR1,stop)
    signal.signal(signal.SIGTERM,stop)
    plans=[p for p in approved().values() if (p["source"]=="ibl")== (a.source=="ibl")]
    # Spread sequential reads across sessions, preserving all eligible records.
    plans.sort(key=lambda p:hashlib.sha256(p["uid"].encode()).digest())
    trace=code()
    version={k:v for k,v in trace.items() if k in ["v4/"+s+".py" for s in ("second","rangeio","spectra","features","field")]}
    ledger=ROOT/("second_"+a.source+".json")
    old=read(ledger) if ledger.exists() else {}
    if old and not old["pilot"] and old["version"]!=version:
        raise ValueError("Version changed")
    states=old.get("states",{}) if version==old.get("version") else {}
    rec=dict(complete=False,pilot=a.pilot,version=version,code=trace,states=states,plan=MAP,start=T0)
    todo=[]
    for p in plans:
        uid=p["uid"]
        v=states.get(uid,{})
        f=OUT/(uid+".npz")
        if v.get("state")=="absent" or (v.get("state")=="done" and f.is_file() and digest(f)==v["sha256"]):
            continue
        todo.append(p)
    if a.pilot:
        todo=todo[:4]
    print("Pending",len(todo))
    write(ledger,rec)
    with ProcessPoolExecutor(a.workers,mp_context=multiprocessing.get_context("fork")) as pool:
        step=max(4,a.workers*3)
        for i in range(0,len(todo),step):
            if STOP:
                raise SystemExit(75)
            quota()
            jobs={pool.submit(one,p):p for p in todo[i:i+step]}
            pause=False
            for future in as_completed(jobs):
                p=jobs[future]
                result=future.result()
                uid=p["uid"]
                result["attempts"]=states.get(uid,{}).get("attempts",0)+1
                states[uid]=result
                if result["state"]=="error" or a.pilot:
                    print(uid[:10],result)
                pause=pause or result.get("limited",False)
                write(ledger,rec)
            print(i,Counter(x["state"] for x in states.values()))
            if pause or not any(v["state"]=="done" for v in states.values()):
                raise RuntimeError("Paused after host limit or repeated errors")
    rec["complete"]=(not a.pilot and len(states)==len(plans) and not any(v["state"]=="error" for v in states.values()))
    write(ledger,rec)


if __name__=="__main__":
    main()
