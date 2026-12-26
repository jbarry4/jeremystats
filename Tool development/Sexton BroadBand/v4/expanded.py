"""Shared admission path for the broader, authenticated development views.
Each additional record inherits its approved session's fold and mouse.
"""
from collections import Counter
import hashlib

import numpy as np

from cohort import ROOT
from field import MAP, D, SOURCE, approved
from io4 import digest, read
from policy import mouse
from span import extend


def provenance(arm):
    names=["field_"+s+".json" for s in SOURCE]+["wide.json","mappings.json"]
    if arm=="mixed":
        names.extend(["fast.json","aux.json"])
    return {k:digest(ROOT/k) for k in names}


def ledger(k):
    path=ROOT/("field_"+k+".json")
    doc=read(path)
    if doc["mapping"]!=MAP or not doc["complete"] or doc["pilot"]:
        raise ValueError("Incomplete field streams "+k)
    return doc


def add_fields(plans,keys,short=True):
    subs=np.array([6,7,7,0,0,0,0,3,3,3,3,2,1,4,8,9])
    result=[]
    for k in keys:
        records=ledger(k)
        expect={uid:p for uid,p in plans.items() if p["source"]==SOURCE[k] and
                 not (k=="vc" and p["existing"])}
        if set(records["states"])!=set(expect):
            raise ValueError("Unmatched source")
        for uid,p in expect.items():
            state=records["states"][uid]
            if state["state"]=="absent":
                continue
            f=D/(uid+".npz")
            if state["state"]!="done" or f.is_symlink() or digest(f)!=state["sha256"]:
                raise ValueError("Changed field features")
            with np.load(f,allow_pickle=False) as z:
                j=z["kept"].astype(int)
                d=z["depth"]
                bad=z["bad"]
                y=np.asarray(p["y"])[j]
                a=np.asarray(p["axial"])[j]
                if (not np.array_equal(d,a[0]-a) or not np.isin(y,np.arange(16)).all() or
                        len(d)!=state["rows"] or len(bad)!=len(d) or len(j)!=len(np.unique(j))):
                    raise ValueError("Field geometry changed")
                segments=z["ranges"]
                for view,(lo,hi) in enumerate(segments):
                    if view and not short:
                        break
                    x=z["x"+str(view)][None].astype("f")
                    index=slice(lo,hi)
                    if len(d[index])!=x.shape[1] or not np.isfinite(x).all():
                        raise ValueError("Invalid short view")
                    h=hashlib.sha256((state["sha256"]+":"+str(view)).encode()).hexdigest()
                    # CCF coordinates and acquisition labels never enter the network.
                    result.append(dict(subject=p["subject"],mouse=mouse(p["subject"]),fold=p["fold"],
                        tier="B",source=p["source"],unit=uid,y=y[index],sub=subs[y[index]],
                        depth=d[index]-d[lo],bad=bad[index],x=x,digest=state["sha256"],key=h,
                        crossing=False,wide=True,short=bool(view),segment=view,neg_sibling=not p["existing"],
                        nyquist=state["fs"]/2,weight=.25 if view else 1.5,channel_indices=j[index]))
    return result


def field_views(rows):
    wide=extend(rows)[len(rows):]
    keys=tuple(SOURCE)
    plans=approved()
    wide=[dict(r,short=False,segment=0,neg_sibling=False,weight=1.5,
               channel_indices=np.arange(len(r["depth"]))) for r in wide]
    extra=add_fields(plans,keys)
    views=wide+extra
    if {r["mouse"] for r in views}-{r["mouse"] for r in rows}:
        raise ValueError("Previously unknown subject")
    print("Broad and short views",Counter((r["source"],r["short"],r["neg_sibling"]) for r in views))
    return views


def join(rows,arm):
    views=field_views(rows)
    if arm in ("terrain","transfer","rankfield"):
        return rows+views
    if arm=="mixed":
        from fastcheck import join as spikes
        from cohort import experiment
        weak=experiment(rows,"weak")
        def missing(r):
            return dict(r,x=np.pad(r["x"],((0,0),(0,0),(0,11))))
        return spikes(rows)+[missing(r) for r in views+weak if r.get("wide") or r["tier"]=="D"]
    raise ValueError(arm)
