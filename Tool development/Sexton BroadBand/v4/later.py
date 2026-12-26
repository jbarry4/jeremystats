"""Held-out second-interval validation, repeated depths, and unseen partial spans.
No optimization, calibration or threshold selection on these measurements.
"""
from collections import Counter,defaultdict
import argparse
import hashlib

import numpy as np
import torch

from audit import bootstrap
from cohort import ROOT,load,split
from engine import N_FEATURES
from expanded import field_views
from field import approved,MAP
from forecast import ballots,compact,groups,difference,DEST,HOLD
from io4 import code,read,write,digest,quota
from policy import mouse
from review_eval import report
from score import hit
from second import OUT,T0
from spectra import EXTRA
from support import quantify,presence


def receipts():
    return {name:digest(ROOT/name) for name in ("second_ibl.json","second_allen.json","mappings.json")}


def rows_later(base,extra=False):
    plans=approved()
    rows=[]
    subs=np.array([6,7,7,0,0,0,0,3,3,3,3,2,1,4,8,9])
    subjects={(r["mouse"],r["fold"]) for r in base}
    local=code()
    for site in ("ibl","allen"):
        rec=read(ROOT/("second_"+site+".json"))
        if (not rec["complete"] or rec["pilot"] or rec["plan"]!=MAP or rec["start"]!=T0
                or any(local[k]!=v for k,v in rec["version"].items())):
            raise ValueError("Incomplete or changed second interval")
        allowed={k:p for k,p in plans.items() if (p["source"]=="ibl")== (site=="ibl")}
        if set(allowed)!=set(rec["states"]):
            raise ValueError("Incomplete coverage")
        for uid,p in allowed.items():
            state=rec["states"][uid]
            if state["state"]=="absent":
                continue
            f=OUT/(uid+".npz")
            if state["state"]!="done" or f.is_symlink() or digest(f)!=state["sha256"]:
                raise ValueError("Unverified additional interval")
            m=mouse(p["subject"])
            if (m,p["fold"]) not in subjects:
                raise ValueError("New mouse or different fold")
            with np.load(f,allow_pickle=False) as z:
                j=z["kept"]
                d,bad=z["depth"],z["bad"]
                if (len(j)!=state["rows"] or np.any(j<0) or np.any(np.diff(j)<=0) or
                        bad.dtype!=bool or len(bad)!=len(j) or np.any(np.diff(d)<=0)):
                    raise ValueError("Invalid spacing or dimensions")
                a=np.asarray(p["axial"])[j]
                y=np.asarray(p["y"],dtype=np.int64)[j]
                if not np.array_equal(a[0]-a,d) or not np.isin(y,np.arange(16)).all():
                    raise ValueError("Wrong labels or coordinates")
                for k,(lo,hi,kind) in enumerate(z["ranges"]):
                    v=slice(lo,hi)
                    x=z["x"+str(k)].astype("f")
                    if (x.shape!=(hi-lo,N_FEATURES+EXTRA) or not np.isfinite(x).all() or
                            hi>len(y) or lo<0 or np.max(np.diff(d[v]))>240 or (~bad[v]).sum()<4 or
                            kind not in (0,1,2) or (kind==0 and (lo!=0 or hi!=len(y)))):
                        raise ValueError("Invalid derived view")
                    h=hashlib.sha256(("later:"+state["sha256"]+":"+str(k)).encode()).hexdigest()
                    rows.append(dict(subject=p["subject"],mouse=m,fold=p["fold"],tier="B",
                        source=p["source"],unit=uid,y=y[v],sub=subs[y[v]],depth=d[v]-d[lo],
                        bad=bad[v],x=x[None] if extra else x[None,:,:N_FEATURES].copy(),
                        digest=state["sha256"],key=h,crossing=False,wide=True,short=bool(kind),
                        segment=k,random=kind==2,neg_sibling=not p["existing"],nyquist=state["fs"]/2,
                        weight=.25 if kind else 1.5,channel_indices=j[v]))
    print("Additional time",Counter((r["source"],r["short"],r["random"]) for r in rows))
    return rows


def view_key(r):
    return r["unit"],tuple(r["channel_indices"])


def compare_time(earlier,later):
    # Join on actual channel indices. A shifted crop, filtered reference or gap is not a repeat.
    paired=defaultdict(list)
    idx={view_key(r):r for r in earlier}
    if len(earlier)!=len(idx):
        raise ValueError("Duplicate view")
    for r in later:
        a=idx.get(view_key(r))
        if a is None or r.get("random"):
            continue
        if (a["split"]!=r["split"] or a["mouse"]!=r["mouse"] or
                not np.array_equal(a["y"],r["y"]) or not np.array_equal(a["depth"],r["depth"])):
            raise ValueError("Mismatched repeat")
        group="short" if r["short"] else "new" if r["neg_sibling"] else "full"
        paired[r["source"]+"_"+group].append((a,r))
        paired[group].append((a,r))
    out={}
    for k,seq in paired.items():
        v=defaultdict(list)
        for a,b in seq:
            def correct(r):
                return hit(r["pred"],r["y"],1).mean()
            pa,pb=a["pred"],b["pred"]
            v[a["mouse"]].append([correct(a),correct(b),correct(b)-correct(a),
                    np.mean(pa==pb),np.mean(hit(pa,pb,1)),presence(pa)["hippocampus"]!=presence(pb)["hippocampus"],
                    (4 in pa)!=(4 in pb),(8 in pa)!=(8 in pb)])
        values=np.stack([np.mean(data,0) for data in v.values()])
        scores={label:float(t) for label,t in zip(
            ("first","second","change","same","within_one","hip_flip","pyramidal_flip","granule_flip"),
            values.mean(0))}
        out[k]=dict(scores,ci=bootstrap(values[:,2]),mice=len(v),views=len(seq))
    return out


def partitions(samples):
    # Predetermined shortened spans and fresh, randomly placed interior spans are reported separately.
    out={}
    for mode,subset in (("",[r for r in samples if not r["random"]]),
                         ("random_",[r for r in samples if r["random"]])):
        for k,part in groups(subset).items():
            out[mode+k]=part
        if mode:
            out["random_all"]=subset
            for fam,sources in HOLD.items():
                out["random_"+fam+"_negative"]=[r for r in subset if r["source"] in sources
                                                and not presence(r["y"])["hippocampus"]]
    return {k:v for k,v in out.items() if v}


def validate_training(rows,arm,scheme):
    # The base keys are unchanged. Include every *earlier* field when checking who trained.
    for name in (("ibl","allen") if scheme=="source" else [f"f{i}" for i in range(5)]):
        parts=split(rows,name)
        keys={k:[r["key"] for r in v] for k,v in zip(("train","cal","dev"),parts)}
        for seed in range(3):
            cfg=read(ROOT/"runs"/arm/(name+"_"+str(seed))/"config.json")
            if cfg["units"]!=keys:
                raise ValueError("Mismatched fit, calibration or dev mice")


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--scheme",choices=["source","folds"],required=True)
    a=p.parse_args()
    print(quota())
    torch.set_num_threads(2)
    orig=load()
    existing=field_views(orig)
    later=rows_later(orig)
    out=dict(code=code(),features=receipts(),scheme=a.scheme,start=T0,arms={})
    baseline=None
    for arm in ("depth1","terrain"):
        validate_training(orig+existing if arm=="terrain" else orig,arm,a.scheme)
        samples,ids=ballots(orig,later,arm,a.scheme,"later")
        cases=partitions(samples)
        results={}
        entry=dict(inputs=ids,groups=results)
        if arm=="terrain":
            review=read(DEST/("terrain_"+a.scheme+"_review.json"))
            if ids!=review["inputs"]:
                raise ValueError("Wrong review threshold source")
            for r in samples:
                r["assessment"]=quantify(r)
            # Read the original predictions from the matching split.
            before,ids_first=ballots(orig,existing,arm,a.scheme,"all",True)
            if ids!=ids_first:
                raise ValueError("Changed ensemble")
            entry["repeat"]=compare_time([r for r in before if r.get("wide")],samples)
            print("Repeat full",entry["repeat"].get("full"))
        for k,part in cases.items():
            scores=compact(part)
            if baseline is not None:
                scores.update(paired=difference(baseline[k],part),review=report(part,review["cutoffs"]))
            results[k]=scores
            if k in ("random_all","random_short_no_hippocampus","new_no_hippocampus"):
                print(arm,k,len(part),round(scores["within1"],4),scores["counts"]["false_hip"])
        out["arms"][arm]=entry
        if baseline is None:
            baseline=cases
    write(DEST/("later_"+a.scheme+".json"),out)


if __name__=="__main__":
    main()
