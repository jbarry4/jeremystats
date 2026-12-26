"""Prospective contiguous 24.576–294.912 s comparison with a stable denominator.
One Visual Coding development probe per mouse, favoring crossings. No raw outputs.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import defaultdict
import hashlib
import threading
import time
import re

import numpy as np
from scipy.signal import resample_poly
import requests

from cohort import ROOT
from io4 import quota, atomic, code, digest, read, write
from features import GROUP, SAMPLES, block_features
from wide import verified, OFFSET, N, PIN_FULL
from ripple import coupling

STATE = threading.local()
LAST=12
DST=ROOT/"duration"


def read_range(url,index):
    if not hasattr(STATE,"http"):
        STATE.http=requests.Session()
    a=(OFFSET+index*N)*768
    b=a+N*768-1
    headers={"Range":f"bytes={a}-{b}","Accept-Encoding":"identity","User-Agent":"sexton-broadband/0.3"}
    for retry in range(6):
        try:
            with STATE.http.get(url,headers=headers,stream=True,timeout=(10,60),allow_redirects=False) as r:
                if r.status_code==429:
                    raise RuntimeError("Rate limit. Pause streaming.")
                if r.status_code>=500:
                    r.raise_for_status()
                cr=re.fullmatch(fr"bytes {a}-{b}/(\d+)",r.headers.get("Content-Range",""))
                if r.status_code!=206 or not cr or int(cr[1])<b+1+300*2500*768 or r.url!=url:
                    raise ValueError("Unverified or too short")
                raw=r.raw.read(b-a+1)
                if len(raw)==N*768:
                    return np.frombuffer(raw,"<i2").reshape(-1,384)
        except (requests.RequestException,OSError):
            pass
        time.sleep(2**retry)
    raise ValueError("Range read failed")


def sample(plans):
    mice=defaultdict(list)
    for uid,p in plans.items():
        mice[p["mouse"]].append(uid)
    def order(uid):
        y=plans[uid]["y"]
        return (not (4 in y and 8 in y),hashlib.sha256(("duration|"+uid).encode()).digest())
    return sorted(min(g,key=order) for g in mice.values())


def process(uid,p,index,d,bad):
    cols=np.array([[c[0],c[-1]] for c in p["cols"]])
    raw=read_range(p["url"],index)
    signal=(raw.T[cols[:,0]].astype("f")+raw.T[cols[:,1]])*.0975
    uv=resample_poly(signal,1,2,axis=1).reshape(len(cols),GROUP,SAMPLES).transpose(1,0,2)
    x=block_features(uv,d,bad,625)
    peaks=coupling(uv[:,~bad],d[~bad])
    key=uid+"_"+str(index)
    with atomic(DST/(key+".npz")) as f:
        np.savez_compressed(f,x=x,peaks=peaks)
    return digest(DST/(key+".npz"))


def main():
    print("Quota",quota())
    plans=verified()
    units=sample(plans)
    wide=read(ROOT/"wide.json")
    if not wide["complete"] or wide["plan"]!=PIN_FULL:
        raise ValueError("Unverified parent")
    ledger=ROOT/"duration.json"
    old=read(ledger) if ledger.exists() else {}
    trace=code()
    version={k:v for k,v in trace.items() if k.split("/")[-1] in ("duration.py","wide.py","features.py","ripple.py")}
    hashes=old.get("hashes",{}) if old.get("version")==version else {}
    rec=dict(complete=False,units=units,hashes=hashes,code=trace,version=version,wide=digest(ROOT/"wide.json"))
    write(ledger,rec)
    todo=[]
    for index in range(LAST):
        for uid in units:
            key=uid+"_"+str(index)
            file=DST/(key+".npz")
            if key in hashes and file.exists() and digest(file)==hashes[key]:
                continue
            f=ROOT/"wide"/(uid+".npz")
            if digest(f)!=wide["states"][uid]["sha256"]:
                raise ValueError("Wide token changed")
            with np.load(f,allow_pickle=False) as z:
                todo.append((key,(uid,plans[uid],index,z["depth"],z["bad"])))
    print("Probes",len(units),"blocks",len(todo))
    # First block is re-read for the paired sharp-wave measure and exact timestamp verification.
    with ThreadPoolExecutor(8) as pool:
        for start in range(0,len(todo),48):
            quota()
            jobs={pool.submit(process,*args):key for key,args in todo[start:start+48]}
            for future in as_completed(jobs):
                key=jobs[future]
                hashes[key]=future.result()
                if len(hashes)%8==0:
                    write(ledger,rec)
                    print("Done",len(hashes))
            write(ledger,rec)
    rec["complete"]=True
    write(ledger,rec)


if __name__=="__main__":
    main()
