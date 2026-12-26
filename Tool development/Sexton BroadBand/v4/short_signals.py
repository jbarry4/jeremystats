"""Independent profile features on blind short controls and admitted region-only rows.
No values from unobserved contacts at either end of a crop enter its features.
"""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import multiprocessing
import signal

import numpy as np

from augment import optional
from cohort import SRC,ROOT,load,experiment
from features import GROUP,SAMPLES
from io4 import digest,code,atomic,write,quota,read
from narrow import candidates,OUT as CROPS
from physiology import evidence
from policy import frozen,reject
from spectra import contrast

STOP=False
OUT=ROOT/"short_signals"
LEDGER=ROOT/"short_signals.json"


def stop(*_):
    global STOP
    STOP=True


def setup():
    global rules
    rules=frozen()


def data(r):
    src,uid,k=r["source"],r["unit"],r["key"]
    weak=r["tier"]=="D"
    folder=SRC/"shards"/src/uid
    if digest(folder/"meta.json")!=r["meta"] or (folder/"win_lfp.npy").is_symlink():
        raise ValueError("Ineligible recording")
    m=read(folder/"meta.json")
    if (optional(src,uid,m,rules)!=r["claim"] if weak else reject(src,uid,m,rules)):
        raise ValueError("Rejected by policy")
    d,bad=r["depth"],r["bad"]
    with np.load(ROOT/"aux"/(k+".npz"),allow_pickle=False) as z:
        ids=z["indices"]
        if weak:
            aux=z["aux"]
    if weak:
        cuts=np.array([[0,len(d)]])
    else:
        file=CROPS/(k+".npz")
        if file.is_symlink() or digest(file)!=r["cuts_hash"]:
            raise ValueError("Crops changed")
        with np.load(file,allow_pickle=False) as z:
            cuts=z["cuts"]
        with np.load(ROOT/"tokens"/(k+".npz"),allow_pickle=False) as z:
            if not np.array_equal(z["indices"],ids):
                raise ValueError("Time mismatch")
    raw=np.load(folder/"win_lfp.npy",allow_pickle=False,mmap_mode="r")
    if raw.dtype!=np.int16 or raw.shape!=(m["n_windows"],len(d),SAMPLES):
        raise ValueError("Unexpected input")
    features=[[] for _ in cuts]
    for b,j in enumerate(ids.reshape(-1,GROUP)):
        uv=raw[j].astype("f")*.25
        for i,(lo,hi) in enumerate(cuts):
            x=uv[:,lo:hi]
            depth=d[lo:hi]-d[lo]
            mask=bad[lo:hi]
            shape=contrast(x,depth,mask,r["nyquist"])
            phys=aux[b] if weak else evidence(x,depth,mask,r["nyquist"])[0]
            features[i].append(np.column_stack([shape,phys]))
    file=OUT/(k+".npz")
    with atomic(file) as f:
        np.savez_compressed(f,**{"a"+str(i):np.asarray(v,"e") for i,v in enumerate(features)})
    return dict(state="done",sha256=digest(file),bytes=file.stat().st_size,views=len(features))


def parents():
    root=load()
    aux=experiment(root,"weak")
    weak=[r for r in aux if r["tier"]=="D"]
    if {r["mouse"] for r in weak}&{r["mouse"] for r in root}:
        raise ValueError("Weak/base overlap")
    narrow=read(ROOT/"narrow.json")
    if not narrow["complete"] or narrow["parent"]!=digest(ROOT/"ledger.json"):
        raise ValueError("Incomplete narrow study")
    selected=[dict(r,cuts_hash=narrow["states"][r["key"]]["sha256"]) for r in candidates(root)]
    return root,selected,weak


def signature():
    return {k:digest(ROOT/k) for k in ("ledger.json","aux.json","narrow.json")}


def main():
    print("Usage",quota())
    signal.signal(signal.SIGUSR1,stop)
    signal.signal(signal.SIGTERM,stop)
    base,dense,extra=parents()
    seq=dense+extra
    meta=code()
    version={k:v for k,v in meta.items() if k in ["v4/"+f+".py" for f in
           ("short_signals","narrow","physiology","features","spectra","augment","policy")]}
    old=read(LEDGER) if LEDGER.exists() else {}
    if old and (old["parents"]!=signature() or old["version"]!=version):
        raise ValueError("Inputs changed")
    states=old.get("states",{})
    tasks=[]
    for r in seq:
        key=r["key"]
        f=OUT/(key+".npz")
        if not f.is_file() or key not in states or digest(f)!=states[key]["sha256"]:
            tasks.append(r)
    print("Pending",Counter(r["source"] for r in tasks))
    doc=dict(complete=False,version=version,code=meta,parents=signature(),states=states)
    if tasks:
        write(LEDGER,doc)
    with ProcessPoolExecutor(8,mp_context=multiprocessing.get_context("fork"),initializer=setup) as pool:
        for i in range(0,len(tasks),32):
            if STOP:
                raise SystemExit(75)
            quota()
            items=tasks[i:i+32]
            for r,v in zip(items,pool.map(data,items),strict=True):
                k=r["key"]
                states[k]=dict(v,attempts=states.get(k,{}).get("attempts",0)+1)
            write(LEDGER,doc)
            print("Complete",len(states))
    doc["complete"]=True
    write(LEDGER,doc)


if __name__=="__main__":
    main()
