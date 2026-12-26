"""Exploratory blind CA1 point localization. Eligible development crossings only.
Compare raw ripple power, coupling to deeper negative deflection and a fixed
reweighting of the held-out CA1 posterior. No anatomy is used to pick contacts.
"""
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
import multiprocessing
import os

import numpy as np
from scipy.fft import rfft, irfft

from audit import BASE, bootstrap, members
from cohort import ROOT, SRC, load, split
from features import FS, FREQ, SAMPLES, GROUP, neighbors
from io4 import atomic, digest, code, quota, read, write
from policy import frozen, reject

DEST=ROOT/"swr"
NAMES=("ripple","paired","model","fused")


def coupling(x,d):
    x = x.astype("f")
    x -= x.mean(1,keepdims=True)
    z = rfft(x,axis=2)
    def band(a,b):
        return irfft(z*((FREQ>=a)&(FREQ<b)),axis=2)[:,:,128:-128]
    # 12.8 ms bins, trim 102.4 ms at either boundary. Positive where deeper
    # sharp waves are negative relative to the candidate CA1 contact.
    def bins(v):
        return v.reshape(len(v),len(d),-1,16).mean(-1).transpose(1,0,2).reshape(len(d),-1)
    power = bins(band(125,230)**2)
    low = bins(band(8,40))
    ripple = np.log(np.maximum(power.mean(1),1.e-6))
    rp = np.log(np.maximum(power,1.e-6))
    def zscore(v):
        return ((v-v.mean(1,keepdims=True))/np.maximum(v.std(1,keepdims=True),1.e-5)).clip(-4,4)
    intensity = np.maximum(zscore(rp)-1.5,0)
    links=[]
    for shift in (120,200,280):
        j=neighbors(d,shift)
        link = (intensity*zscore(low-low[j])).mean(1)
        links.append(np.where(d[j]-d >= shift*.7,link,0))
    return np.stack((ripple,np.mean(links,axis=0)))


def one(r):
    f = DEST/(r["key"]+".npz")
    folder=SRC/"shards"/r["source"]/r["unit"]
    meta=folder/"meta.json"
    if (digest(meta)!=r["meta"] or reject(r["source"],r["unit"],read(meta),rules)
            or (folder/"win_lfp.npy").is_symlink()):
        raise RuntimeError("Changed cohort")
    with np.load(ROOT/"tokens"/(r["key"]+".npz"),allow_pickle=False) as a:
        indices=a["indices"]
    raw=np.load(folder/"win_lfp.npy",allow_pickle=False,mmap_mode="r")
    ok=~r["bad"]
    if raw.shape!=(r["nwin"],len(ok),SAMPLES) or raw.dtype!=np.int16:
        raise ValueError("Changed schema")
    estimates=[coupling(raw[j][:,ok]*np.float32(.25),r["depth"][ok])
               for j in np.split(indices,len(indices)//GROUP)]
    with atomic(f) as stream:
        np.savez_compressed(stream,features=np.median(estimates,axis=0))
    return digest(f)


def init():
    global rules
    rules=frozen()


def evaluate(r,models):
    ok=~r["bad"]
    d=r["depth"]
    truth=np.mean(d[r["y"]==4])
    p=np.mean([m.predict(r["x"],d,r["bad"])[0][ok,4] for m in models],0)
    with np.load(DEST/(r["key"]+".npz"),allow_pickle=False) as a:
        rp,link=a["features"]
    def z(v):
        return ((v-v.mean())/max(v.std(),1.e-6)).clip(-3,3)
    q=np.log(np.maximum(p,1.e-7))
    return np.array([abs(float(d[ok][np.argmax(v)]-truth))
                     for v in (rp,z(rp)+z(link),q,q+.35*z(link))])


def summary(rows,models):
    err=np.stack([evaluate(r,models) for r in rows])
    result=dict(records=len(rows),mice=len(set(r["mouse"] for r in rows)))
    for i,k in enumerate(NAMES):
        e=err[:,i]
        result[k]=dict(median=float(np.median(e)),p90=float(np.percentile(e,90)),within80=float((e<=80).mean()))
    for i,j,key in [(0,1,"paired_minus_ripple"),(2,3,"fused_minus_model")]:
        data=defaultdict(list)
        for r,delta in zip(rows,(err[:,j]<=80).astype(float)-(err[:,i]<=80)):
            data[r["mouse"]].append(delta)
        v=[np.mean(g) for g in data.values()]
        result[key]=dict(mean=float(np.mean(v)),ci=bootstrap(v))
    return result


def main():
    print("Quota",quota())
    base=load()
    groups={k:[r for r in split(base,k)[2] if r["nyquist"]>=230] for k in ("ibl","allen")}
    rows=sum(groups.values(),[])
    ledger=ROOT/"swr.json"
    old=read(ledger) if ledger.exists() else {}
    version=digest(__file__)
    hashes=old.get("hashes",{}) if old.get("version")==version else {}
    todo=[r for r in rows if r["key"] not in hashes or
          digest(DEST/(r["key"]+".npz"))!=hashes[r["key"]]]
    rec=dict(hashes=hashes,version=version,complete=False)
    with ProcessPoolExecutor(int(os.getenv("SLURM_CPUS_PER_TASK","2")),
            mp_context=multiprocessing.get_context("fork"),initializer=init) as pool:
        for i in range(0,len(todo),64):
            quota()
            batch=todo[i:i+64]
            hashes.update({r["key"]:h for r,h in zip(batch,pool.map(one,batch))})
            print("Features",len(hashes))
            write(ledger,rec)
    rec["complete"]=True
    write(ledger,rec)
    out=dict(code=code(),hash=digest(ledger),report=digest(BASE/"report.json"),groups={})
    for k,part in groups.items():
        out["groups"][k]=summary(part,members(k))
        print(k,out["groups"][k])
    write(BASE/"swr.json",out)


if __name__=="__main__":
    main()
