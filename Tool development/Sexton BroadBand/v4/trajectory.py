"""Coordinate-assisted controls. All atlas coordinates use literal CCF AP, DV, LR micrometers.
Histology is only joined after a path has been estimated. Approved in-brain extent is known.
"""
from collections import Counter,defaultdict
import argparse

import numpy as np
import torch
from scipy.special import softmax

from anatomical import ATLAS,Atlas,BREGMA
from audit import bootstrap
from cohort import ROOT,load
from compare import signflip
from engine import path
from expanded import field_views
from field import approved,MAP
from forecast import ballots,DEST
from io4 import code,digest,quota,read,write
from score import hit,metrics,per_probe

PLAN="426180e64c9c96ce8d12f61861ad3e99a48c411f989335d92fe834530fe090ea"
VOXELS="8936b408ee58871aad67912c4dc77fcbc81e5b2a47be69020b2eed2d70fbb19b"
TILT=np.arange(-300.,301.,100.)
SLIDE=np.arange(-600.,601.,50.)
SHIFT=np.stack(np.meshgrid(TILT,SLIDE,TILT,indexing="ij"),axis=-1).reshape(-1,3)
PRIOR=-.5*np.sum((SHIFT/[175.,300.,175.])**2,axis=1)


def straight_geometry(atlas,plan,axial):
    # Public IBL Insertion convention. Needle direction is opposite the vector
    # from tip to entry in right/anterior/dorsal coordinates. Tip gap is 200 um.
    theta,phi=np.deg2rad([plan["theta"],plan["phi"]])
    u=np.array([np.sin(phi)*np.sin(theta),np.cos(theta),-np.cos(phi)*np.sin(theta)])
    ap,_,lr=BREGMA+[-plan["y"],0.,plan["x"]]
    start=atlas.top(ap,lr)
    entry=np.array([ap,start,lr])
    return entry+(plan["depth"]-200.-axial[:,None])*u


def geometry(atlas,plan,axial):
    """IBL Needles in-vivo frame to Allen. Both endpoints precede interpolation.
    A planned or manipulator target uses the axial contact coordinate directly.
    No observed track is used, including for the three missing trajectories.
    """
    theta,phi=np.deg2rad([plan["theta"],plan["phi"]])
    pitch=np.deg2rad(-5.)
    ap=5400.-plan["y"]/1.087
    lr=5739.+plan["x"]
    entry=np.array([ap,atlas.top(ap,lr),lr])
    a,b,c=np.sin(theta)*np.cos(phi),np.sin(theta)*np.sin(phi),np.cos(theta)
    direction=np.array([(b*np.cos(pitch)-c*np.sin(pitch))/1.087,
                        (b*np.sin(pitch)+c*np.cos(pitch))/.952,-a])
    end=entry+plan["depth"]*direction
    end=np.clip(end,0,(np.asarray(atlas.ccf.shape)-1)*25)
    distance=np.linalg.norm(end-entry)
    if distance<1:
        raise ValueError("No trajectory")
    return end+(entry-end)*np.clip(np.asarray(axial)[:,None]/distance,0,1)


def marginal(c,w):
    z=np.zeros((c.shape[1],17))
    j=np.arange(c.shape[1])
    np.add.at(z,(j[None],c),w[:,None])
    return z


def register(atlas,nominal,bad,evidence,depth):
    """Score only with the planned path, usable geometry and the layer likelihoods.
    The geometry-only comparator sees exactly the same anatomy and in-brain extent.
    """
    xyz=nominal[None,:,:]+SHIFT[:,None,:]
    c=atlas.classes(xyz)
    observed=np.arange(len(bad))[~bad]
    v=c[:,~bad]
    scores={}
    for kind,(prob,trans) in evidence.items():
        p=np.pad(prob,((0,0),(0,1)))
        ll=np.log(.02+p)
        # Downweight spatially correlated contacts. A single isolated missing point
        # cannot force the entire probe away from a putative track.
        signal=ll[observed[None],v].sum(1)/12
        scores[kind]=PRIOR+signal
    scores["envelope"]=PRIOR+(v==16).sum(1)*np.log(.02/(.02+1/16))/12
    res={}
    for k,score in scores.items():
        w=softmax(score)
        offset=w@SHIFT
        best=np.argmax(w)
        z=marginal(c,w)
        cdf=np.cumsum(w.reshape(len(TILT),len(SLIDE),len(TILT)).sum((0,2)))
        lo,hi=SLIDE[np.searchsorted(cdf,[.05,.95])]
        res[k]=dict(offset=offset,best=SHIFT[best],candidates=z,map=c[best],lo=lo,hi=hi)
    predictions=dict(nominal=atlas.classes(nominal),geometry=res["envelope"]["candidates"].argmax(1))
    for k,(prob,trans) in evidence.items():
        z=res[k]["candidates"][:,:16]
        predictions[k+"_electrical"]=path(prob,depth,trans)
        predictions[k+"_track"]=res[k]["map"]
        predictions[k+"_atlas"]=z.argmax(1)
        # Fixed blend. Marginalization over trajectories can blur thin structures.
        predictions[k+"_blend"]=path(.55*prob+.45*z,depth,trans)
    return predictions,res


def assess(r,p,nominal,predictions,res):
    truth=np.asarray(p["ccf"])[r["channel_indices"]]
    ref=np.asarray(p["y"])[r["channel_indices"]]
    if not np.array_equal(ref,r["y"]):
        raise ValueError("Mismatched reference")
    def distance(points):
        shift=truth-points
        return dict(absolute=float(np.median(np.linalg.norm(shift,axis=1))),
                    ap=float(np.abs(shift[:,0]).mean()),ml=float(np.abs(shift[:,2]).mean()),
                    depth=float(np.abs(shift[:,1]).mean()),dv_bias=float(shift[:,1].mean()))
    physical=dict(nominal=distance(nominal))
    for k,entry in res.items():
        dp=truth[:,1]-nominal[:,1]
        measured=(dp>=entry["lo"])&(dp<=entry["hi"])
        physical[k]=dict(distance(nominal+entry["offset"]),coverage=float(measured.mean()),
                         width=float(entry["hi"]-entry["lo"]))
    cross=4 in ref and 8 in ref
    neg=not np.any((ref>=3)&(ref<=13))
    measured={}
    for name,pred in predictions.items():
        measured[name]=dict(exact=float((pred==ref).mean()),within1=float(hit(pred,ref,1).mean()),
                within2=float(hit(pred,ref,2).mean()),false_hip=int(neg and np.any((pred>=3)&(pred<=13))),
                false_cell=int(neg and np.isin(pred,[4,8]).any()),
                layers=metrics(pred,ref,r["depth"]) if cross else None)
    return dict(mouse=r["mouse"],fold=r["fold"],cross=bool(cross),negative=bool(neg),
                contacts=len(r["depth"]),physical=physical,measured=measured)


def effect(records,fn):
    groups=defaultdict(list)
    for r in records:
        groups[r["mouse"]].append(fn(r))
    z=[np.mean(g) for g in groups.values()]
    return dict(delta=float(np.mean(z)),ci=bootstrap(z),p=signflip(z),mice=len(z))


def summarize(records):
    if not records:
        return None
    first=records[0]
    cross=[r for r in records if r["cross"]]
    out=dict(probes=len(records),mice=len({r["mouse"] for r in records}),crossings=len(cross),
            negative=sum(r["negative"] for r in records),contacts=sum(r["contacts"] for r in records),
            physical={},scores={})
    for key in first["physical"]:
        a=[r["physical"][key] for r in records]
        result={k:float(np.median([s[k] for s in a])) for k in ("absolute","ap","ml","depth","dv_bias")}
        if key!="nominal":
            for k in ("width","coverage"):
                result[k]=float(np.mean([v[k] for v in a]))
            for k in ("absolute","depth"):
                result[k+"_effect"]=effect(records,lambda r:r["physical"][key][k]-r["physical"]["nominal"][k])
        out["physical"][key]=result
    for key in first["measured"]:
        a=[r["measured"][key] for r in records]
        result={k:float(np.mean([s[k] for s in a])) for k in ("exact","within1","within2")}
        result.update(false_hip=sum(s["false_hip"] for s in a),false_cell=sum(s["false_cell"] for s in a),
                      cell=per_probe([s["layers"] for s in a if s["layers"]]) if cross else None)
        if key.endswith("_blend"):
            prefix=key.split("_")[0]
            for base in ("nominal","geometry",prefix+"_electrical"):
                result["vs_"+base]=effect(records,lambda r:r["measured"][key]["within1"]-
                                                     r["measured"][base]["within1"])
        out["scores"][key]=result
    return out


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--pilot",action="store_true")
    args=parser.parse_args()
    torch.set_num_threads(2)
    print("Usage",quota())
    if digest(ROOT/"targets.json")!=PLAN or digest(ROOT/ATLAS)!=VOXELS:
        raise ValueError("Changed target metadata or atlas")
    plans=read(ROOT/"targets.json")
    if plans["map"]!=MAP or not plans["complete"]:
        raise ValueError("Incomplete targets")
    base=load()
    extra=field_views(base)
    allowed=approved()
    targets={k:p for k,p in allowed.items() if p["source"]=="ibl"}
    if set(targets)!=set(plans["rows"]):
        raise ValueError("Unexpected insertion")
    atlas=Atlas(ROOT/ATLAS)
    records=defaultdict(dict)
    inputs={}
    for kind in ("source","folds"):
        results,ids=ballots(base,extra,"terrain",kind,"all",True)
        inputs.update(ids)
        for r in results:
            if r["source"]=="ibl" and r.get("wide") and not r["short"]:
                records[r["unit"]][kind]=r
        del results
    groups=defaultdict(list)
    missing=Counter()
    for i,(uid,combined) in enumerate(records.items()):
        r=combined["source"]
        if r["key"]!=combined["folds"]["key"]:
            raise ValueError("Unpaired input")
        p=targets[uid]
        evidence={k:(v["prob"],v["prior"]) for k,v in combined.items()}
        for category in ("Planned","Micro-manipulator"):
            recs=[v for v in plans["rows"][uid] if v["provenance"]==category]
            if len(recs)!=1:
                missing[category+"_missing_or_multiple"]+=1
                continue
            q=recs[0]
            if not 0<q["depth"]<15000 or not 0<=q["theta"]<90:
                missing[category+"_implausible"]+=1
                continue
            try:
                nominal=geometry(atlas,q,np.asarray(p["axial"])[r["channel_indices"]])
            except ValueError:
                missing[category+"_exterior"]+=1
                continue
            predictions,post=register(atlas,nominal,r["bad"],evidence,r["depth"])
            for name in evidence:
                if not np.array_equal(combined[name]["pred"],predictions[name+"_electrical"]):
                    raise ValueError("Unassisted reference changed")
            groups[category].append(assess(r,p,nominal,predictions,post))
        if i%50==0:
            print("Compared",i+1)
        if args.pilot and i>=8:
            break
    out=dict(code=code(),metadata=PLAN,map=MAP,volume=VOXELS,inputs=inputs,
             tracks=len(records),excluded=dict(missing),groups={})
    for k,v in groups.items():
        out["groups"][k]=dict(all=summarize(v),report=summarize([r for r in v if r["fold"]>=2]),
                              crossing=summarize([r for r in v if r["cross"]]))
        z=out["groups"][k]["all"]
        print(k,z["probes"],{a:round(s["within1"],4) for a,s in z["scores"].items()})
        print(k,{a:round(s["absolute"],1) for a,s in z["physical"].items()})
    print("Missing",missing)
    if not args.pilot:
        write(DEST/"trajectory_needles.json",out)


if __name__=="__main__":
    main()
