"""Full-span field-of-view study. Preserve the original folds for every added view."""
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
import hashlib

import numpy as np
from audit import BASE, extent, infer, members, bootstrap, partition
from cohort import ROOT, load, split
from engine import Model
from io4 import code,digest,quota,read,write
from reading import replay
from score import hit, metrics, per_probe
from wide import PIN_FULL, verified

OUT = ROOT/"runs"/"span"


def extend(rows):
    ledger = read(ROOT/"wide.json")
    if not ledger["complete"] or ledger["plan"]!=PIN_FULL:
        raise RuntimeError("Incomplete wide cohort")
    result = rows.copy()
    plans = verified()
    by_id = {r["unit"]:r for r in rows if r["source"]=="allen_vc_raw"}
    for uid,p in plans.items():
        s = ledger["states"][uid]
        f = ROOT/"wide"/(uid+".npz")
        if s["state"]!="done" or f.is_symlink() or digest(f)!=s["sha256"]:
            raise ValueError("Changed features")
        with np.load(f,allow_pickle=False) as z:
            r = by_id[uid]
            y = z["y"]
            sub = np.array([6,7,7,0,0,0,0,3,3,3,3,2,1,4,8,9])[y]
            if ((r["mouse"],r["fold"])!=(p["mouse"],p["fold"]) or not np.isin(y,np.arange(16)).all()
                    or not np.array_equal(y,p["y"])):
                raise ValueError("Wrong split or label table")
            result.append(dict(r,x=z["x"],y=y,sub=sub,bad=z["bad"],depth=z["depth"],crop=z["crop"],
                               j=z["j"],key=s["sha256"],crossing=False,wide=True))
    return result


def cropped(r):
    j = r["j"]
    return dict(r,x=r["crop"],y=r["y"][j],depth=r["depth"][j],bad=r["bad"][j])


def restrict(r):
    return dict(cropped(r),pred=r["pred"][r["j"]])


def delta(x,y):
    samples=defaultdict(list)
    def acc(r):
        return hit(r["pred"],r["y"],1)[r["y"]>=0].mean()
    for a,b in zip(x,y,strict=True):
        if a["unit"]!=b["unit"] or not np.array_equal(a["y"],b["y"]):
            raise ValueError("Unmatched rows")
        samples[a["mouse"]].append(acc(b)-acc(a))
    v = [np.mean(vals) for vals in samples.values()]
    return dict(mean=float(np.mean(v)),ci=bootstrap(v),mice=len(v))


def evaluate():
    print("Quota",quota())
    orig = load()
    rows = extend(orig)
    wide = rows[len(orig):]
    test = members("allen")
    out = dict(inputs={},code=code(),ledger=digest(ROOT/"wide.json"),
               raw_bytes=sum(s["bytes"] for s in read(ROOT/"wide.json")["states"].values()))
    def classify(seq,models):
        with ThreadPoolExecutor(3) as pool:
            return [dict(r,pred=p) for r,p in zip(seq,pool.map(lambda r:infer(r,models),seq))]
    full = classify(wide,test)
    crop = classify(list(map(cropped,wide)),test)
    limited = list(map(restrict,full))
    out.update(source_out=partition(full),cropped=extent(crop),overlap=extent(limited),
               crop_effect=delta(crop,limited))
    print("Full vs cropped on common contacts",out["crop_effect"])
    base, expanded, before, after = [],[],[],[]
    for i in range(5):
        name = "f"+str(i)
        fit,cal,dev=split(rows,name)
        a=members(name)
        b=[]
        for seed in range(3):
            folder=OUT/f"{name}_{seed}"
            cfg=read(folder/"config.json")
            rec=read(folder/"done.json")
            if (rec["state"]!="complete" or cfg["wide"]!=out["ledger"] or
                cfg["units"]!={k:[r["key"] for r in v] for k,v in zip(("train","cal","dev"),(fit,cal,dev))}):
                raise ValueError("Wrong split")
            for k in ("model.npz","config.json"):
                if digest(folder/k)!=rec["artifacts"][k]["sha256"]:
                    raise ValueError("Model changed")
            out["inputs"][folder.name]=digest(folder/"done.json")
            b.append(Model(folder/"model.npz"))
        sample=[r for r in wide if r["fold"]==i]
        base.extend(classify(sample,a))
        expanded.extend(classify(sample,b))
        before.extend(classify(dev,a))
        after.extend(classify(dev,b))
        print(name,len(sample),len(dev))
    def cell(seq):
        return per_probe([metrics(r["pred"],r["y"],r["depth"]) for r in seq])
    out.update(fold_base=partition(base),fold_span=partition(expanded),span_effect=delta(base,expanded),
               crossing_base=cell(before),crossing_span=cell(after),original_effect=delta(before,after))
    for key,v in (("base",base),("span",expanded)):
        out[key+"_outside"]=extent([dict(r,y=np.where(np.isin(np.arange(len(r["y"])),r["j"]),-1,r["y"]))
                  for r in v if len(r["j"])<len(r["y"])])
    print("Span",out["span_effect"],"original",out["original_effect"])
    write(OUT/"cross.json",out)
    # Predefined display subset. No predictions involved in selection.
    eligible=[r for r in wide if 0 in r["y"] and 14 in r["y"] and len(r["y"])>=120]
    example=min(eligible,key=lambda r:hashlib.sha256(r["unit"].encode()).digest())
    write(OUT/"example.json",replay(example,[BASE/f"allen_{s}" for s in range(3)],1.))


if __name__=="__main__":
    evaluate()
