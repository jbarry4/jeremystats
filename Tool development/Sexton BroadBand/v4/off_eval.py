"""Frozen model evaluation on new sessions. The fully blind path uses no in-brain mask."""
from collections import Counter,defaultdict
import hashlib

import numpy as np
import torch

from cohort import ROOT,load
from forecast import cache,evaluate_part,load_models,compact,difference,DEST
from io4 import code,digest,quota,read,write
from offsite import LEDGER,OUT,PIN_OFFSITE,allowed
from review_eval import report
from support import presence,quantify


def load_external():
    manifest=read(LEDGER)
    local=code()
    if not manifest["complete"] or manifest["map"]!=PIN_OFFSITE or any(
           local[k]!=v for k,v in manifest["version"].items()):
        raise ValueError("Incomplete admission")
    plans=allowed()
    if set(plans)!=set(manifest["states"]):
        raise ValueError("Different study")
    rows=[]
    for uid,p in plans.items():
        st=manifest["states"][uid]
        if st["state"]=="absent":
            continue
        f=OUT/(uid+".npz")
        if f.is_symlink() or st["state"]!="done" or digest(f)!=st["sha256"]:
            raise ValueError("Unverified outside sample")
        with np.load(f,allow_pickle=False) as z:
            y=np.asarray(p["y"],int)
            if not np.array_equal(z["mask"],np.flatnonzero(y>=0)):
                raise ValueError("Wrong mask")
            for kind in ("whole","inside"):
                if kind not in z:
                    continue
                j=np.arange(192) if kind=="whole" else z["mask"]
                x=z[kind].astype("f")
                if x.shape!=(len(j),109) or not np.isfinite(x).all():
                    raise ValueError("Invalid features")
                key=hashlib.sha256((st["sha256"]+":"+kind).encode()).hexdigest()
                d=j*20
                rows.append(dict(mouse=p["subject"],source="ibl",unit=uid,session=p["session"],kind=kind,
                       new_mouse=p["new_mouse"],fold=p["fold"],tier="B",x=x[None],depth=d-d[0],
                       bad=z["bad"][j],y=y[j],sub=np.full(len(j),-1),key=key,quality=p["qc"]))
    return rows


def group(samples):
    out=defaultdict(list)
    for r in samples:
        key=r["kind"]
        out[key].append(r)
        if r["new_mouse"]:
            out[key+"_unseen"].append(r)
        if not presence(r["y"])["hippocampus"]:
            out[key+"_negative"].append(r)
            out[key+("_negative_new" if r["new_mouse"] else "_negative_known")].append(r)
            if r["quality"]=="PASS":
                out[key+"_negative_pass"].append(r)
        if 14 in r["y"]:
            out[key+"_thalamus"].append(r)
    return out


def trimmed(seq):
    out=[]
    for r in seq:
        valid=r["y"]>=0
        out.append(dict(r,**{key:r[key][valid] for key in ("bad","depth","prob","pred","y")}))
    return out


def measures(part,cuts):
    section=compact(trimmed(part))
    section.update(sessions=len({r["session"] for r in part}),
        negative_anywhere=sum(bool(presence(r["pred"])["hippocampus"] and not
                                  presence(r["y"])["hippocampus"]) for r in part),
        contacts_above_or_unassigned=sum(int((r["y"]<0).sum()) for r in part),
        cell_unassigned=sum(int(np.isin(r["pred"][r["y"]<0],[4,8]).sum()) for r in part),
        hip_unassigned=sum(int(np.isin(r["pred"][r["y"]<0],np.arange(3,14)).sum()) for r in part))
    if cuts is not None:
        section.update(review=report(part,cuts))
    return section


def evaluate(rows,arm,scheme):
    out=[]
    default=read(DEST/(arm+"_"+scheme+"_review.json")) if arm!="depth1" else None
    cuts=default["cutoffs"] if default else None
    receipts={}
    for name in (["ibl"] if scheme=="source" else ["f"+str(i) for i in range(5)]):
        models,ids=load_models(arm,name)
        receipts.update(ids)
        if default and any(default["inputs"][k]!=v for k,v in ids.items()):
            raise RuntimeError("Model changed")
        seq=[dict(r,x=r["x"][:,:,:models[0].channels]) for r in rows if name=="ibl" or int(name[1])==r["fold"]]
        if not seq:
            continue
        values=cache(arm,name,seq,models,ids,"offsite")
        t=models[0].w["transition"]
        for r,p in zip(seq,values,strict=True):
            item=evaluate_part(r,p,t)
            item.update(split=name,assessment=quantify(item))
            out.append(item)
    return dict(groups={k:measures(part,cuts) for k,part in group(out).items()},inputs=receipts),group(out)


def main():
    print(quota())
    torch.set_num_threads(2)
    rows=load_external()
    base=load()
    for r in rows:
        if r["new_mouse"] and r["mouse"] in {q["mouse"] for q in base}:
            raise RuntimeError("Mouse identity")
        if any(r["mouse"]==q["mouse"] and q["fold"]!=r["fold"] for q in base):
            raise RuntimeError("Mismatch with previous folds")
    manifest=read(LEDGER)
    doc=dict(code=code(),map=PIN_OFFSITE,ledger=digest(LEDGER),states=dict(Counter(
        x["state"] for x in manifest["states"].values())),public_bytes=sum(
        x.get("streamed",0) for x in manifest["states"].values()),results={})
    for scheme in ("source","folds"):
        study={}
        ref=None
        for arm in ("depth1","terrain","shape"):
            stats,parts=evaluate(rows,arm,scheme)
            if ref is None:
                ref=parts
            else:
                for k,part in parts.items():
                    stats["groups"][k]["paired"]=difference(trimmed(ref[k]),trimmed(part))
            study[arm]=stats
            for key in ("whole_negative","inside_negative","whole_negative_new","inside_negative_new"):
                if key in stats["groups"]:
                    a=stats["groups"][key]
                    print(scheme,arm,key,a["probes"],a["mice"],round(a["within1"],3),a["counts"]["false_hip"],
                          a["negative_anywhere"],a["counts"]["false_cell"])
        doc["results"][scheme]=study
    write(DEST/"offsite.json",doc)


if __name__=="__main__":
    main()
