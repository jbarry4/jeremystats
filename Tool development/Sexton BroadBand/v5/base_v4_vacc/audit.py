"""Full development coverage and a diagnostic test of source registration.
Never edit truth. Keep prospective correction and retrospective diagnostics separate.
"""
from collections import defaultdict, Counter
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from cohort import ROOT, SRC, load, split
from engine import Model, path
from features import PER_BAND
from io4 import code, digest, read, write, quota
from policy import MAIN, IBL, ALLEN
from score import hit
from compare import signflip

BASE = ROOT/"runs"/"depth1"
SHIFTS = np.arange(-200,201,20)
ZONES = dict(cortex=(0,), white=(1,2), hip=tuple(range(3,14)),thalamus=(14,))


def members(name):
    report = read(BASE/"report.json")
    models = []
    for seed in range(3):
        folder = BASE/f"{name}_{seed}"
        if (digest(folder/"done.json")!=report["inputs"][folder.name]
                or digest(folder/"model.npz")!=read(folder/"done.json")["artifacts"]["model.npz"]["sha256"]):
            raise ValueError("Model changed")
        models.append(Model(folder/"model.npz"))
    return models


def infer(r,models):
    p = np.mean([m.predict(r["x"], r["depth"], r["bad"])[0] for m in models],0)
    return path(p,r["depth"],models[0].w["transition"])


def rate(a,b):
    return float(a/b) if b else None


def extent(rows):
    if not rows:
        return None
    groups = {}
    for name,ids in ZONES.items():
        counts = Counter()
        edges = []
        for r in rows:
            d,y,a = r["depth"],r["y"],r["pred"]
            valid = y>=0
            truth = np.isin(y,ids)
            pred = np.isin(a,ids)&valid
            counts.update(dict(actual=int(truth.sum()),called=int(pred.sum()),hit=int((truth&pred).sum()),
                 present=int(truth.any()),detected=int(pred.any() and truth.any()),
                 false_presence=int(pred.any() and not truth.any())))
            if truth.any() and pred.any():
                k = -1 if name=="cortex" else 0
                edges.append(abs(float(d[truth][k]-d[pred][k])))
        groups[name] = dict(counts,recall=rate(counts["hit"],counts["actual"]),
                          precision=rate(counts["hit"],counts["called"]),
                          edge_um=float(np.median(edges)) if edges else None)
    def pct(r):
        return hit(r["pred"],r["y"],1)[r["y"]>=0].mean()
    return dict(regions=groups,probes=len(rows),mice=len({r["mouse"] for r in rows}),
         contacts=sum(int((r["y"]>=0).sum()) for r in rows),within1=float(np.mean(list(map(pct,rows)))),
         predicted_cell_when_absent=sum(int(not np.isin(r["y"],(4,8)).any() and
              np.isin(r["pred"][r["y"]>=0],(4,8)).any()) for r in rows))


def partition(rows):
    out = dict(all=extent(rows))
    for desc,sp,gc in [("both",1,1),("sp_only",1,0),("gc_only",0,1),("neither",0,0)]:
        out[desc] = extent([r for r in rows if (4 in r["y"])==sp and (8 in r["y"])==gc])
    return out


def bootstrap(values):
    x = np.array(values)
    if len(x)<2:
        return None
    samples = np.random.default_rng(1231).choice(x,size=(3000,len(x)))
    return np.quantile(samples.mean(1),[.025,.975]).tolist()


def diagnostic(rows):
    # Positive = move the predicted profile deeper to match fixed supplied labels.
    mice = [defaultdict(list),defaultdict(list)]
    ripples = defaultdict(list)
    theta = defaultdict(list)
    for r in rows:
        d,y = r["depth"],r["y"]
        if "pred" in r:
            common = (y>=0)&(d>=d[0]+200)&(d<=d[-1]-200)
            if common.sum()>=10 and len(set(y[common]))>1:
                idx = np.abs((d[None,:,None]-SHIFTS[:,None,None])-d[None,None,:]).argmin(2)
                curves = [hit(p,y,1)[common].mean() for p in r["pred"][idx]]
                mice[int(r["fold"]>=2)][r["mouse"]].append(curves)
        if 4 not in y:
            continue
        border = np.flatnonzero((y[:-1]==6)&(y[1:]==7))
        landmarks = [(5,d[y==4].mean(),ripples)] if r["nyquist"]>=230 else []
        if len(border)==1:
            landmarks.append((1,d[border[0]]+np.diff(d)[border[0]]/2,theta))
        for band,c,output in landmarks:
            near = (abs(d-c)<=300)&~r["bad"]
            if near.sum()<6:
                continue
            peaks = d[near][r["x"][:,near,PER_BAND*band].argmax(1)]
            if np.mean(abs(peaks-np.median(peaks)))<=100:
                output[r["mouse"]].append(float(np.median(peaks)-c))
    def land(v):
        vals = [np.median(i) for i in v.values()]
        if not vals:
            return None
        return dict(mice=len(vals),median=float(np.median(vals)),quartile=np.quantile(vals,[.25,.75]).tolist())
    fit,rep = [np.array([np.mean(v,0) for v in group.values()]) for group in mice]
    report = dict(mice=len({r["mouse"] for r in rows}),probes=len(rows),ca1=land(ripples),fissure=land(theta),
                  tune=len(fit),report=len(rep),tested=False)
    if len(fit)<4 or len(rep)<4:
        return report
    middle = len(SHIFTS)//2
    curve = np.mean(fit,0)
    best = int(np.argmax(curve-1.e-8*np.abs(SHIFTS)))
    delta = rep[:,best]-rep[:,middle]
    ci = bootstrap(delta)
    return dict(report,tested=True,shift=int(SHIFTS[best]),before=float(rep[:,middle].mean()),
                after=float(rep[:,best].mean()),change=float(delta.mean()),ci=ci,p_raw=signflip(delta),
                suggest=bool(len(fit)>=8 and len(rep)>=8 and ci[0]>0 and 0<abs(SHIFTS[best])<200))


def main():
    print("Usage",quota())
    rows = load()
    groups = defaultdict(list)
    out = dict(code=code(),report=digest(BASE/"report.json"),families={},sources={},details={})
    for name,src in (("ibl",IBL),("allen",ALLEN)):
        split(rows,name)
        models = members(name)
        dev = [r for r in rows if r["source"] in src and r["source"] in MAIN]
        with ThreadPoolExecutor(3) as pool:
            for r,a in zip(dev,pool.map(lambda r:infer(r,models),dev)):
                r["pred"]=a
        out["families"][name]=partition(dev)
        print(name,len(dev),out["families"][name]["all"])
    for r in rows:
        src=r["source"]
        if src=="ibl":
            groups["IBL / "+r["subject"].split("/")[1]].append(r)
        if src=="openscope_dandi":
            did=read(SRC/"shards"/src/r["unit"]/"meta.json")["spec"]["dandiset"]
            groups["OpenScope / "+did].append(r)
    for src in sorted({r["source"] for r in rows}):
        sample = [r for r in rows if r["source"]==src]
        out["sources"][src]=diagnostic(sample)
        if src in MAIN:
            out["sources"][src]["extent"]=extent(sample)
    for label,sample in groups.items():
        out["details"][label]=diagnostic(sample)
    aux=read(ROOT/"aux.json")
    if aux["policy"]!=read(ROOT/"inventory.json")["policy"] or not aux["complete"]:
        raise ValueError("Unverified weak cohort")
    for src in sorted({r["source"] for r in aux["rows"] if r["tier"]=="D"}):
        sample=[r for r in aux["rows"] if r["source"]==src and aux["states"][r["key"]]["state"]=="done"]
        out["sources"][src]=dict(mice=len({r["mouse"] for r in sample}),probes=len(sample),weak=True,tested=False)
    write(BASE/"audit_checked.json",out)


if __name__=="__main__":
    main()
