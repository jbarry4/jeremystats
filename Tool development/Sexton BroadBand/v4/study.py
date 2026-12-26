"""Source transfer on later streams. Contrasts compare the same recordings and three seeds.
No held-out model sees any view of a test subject in fitting or calibration.
"""
import argparse

import numpy as np
import torch

from cohort import ROOT,load,split
from expanded import field_views
from forecast import ballots,compact,difference,DEST,HOLD
from engine import path
from io4 import code,digest,write,quota
from later import rows_later,partitions,receipts,validate_training
from score import hit
from support import presence


def per_seed(seq):
    counts=[[],[],[]]
    for r in seq:
        for i,p in enumerate(r["posterior"]):
            y=r["y"]
            a=path(p,r["depth"],r["prior"])
            c=presence(a)
            t=presence(y)
            counts[i].append([hit(a,y,1).mean(),int(c["hippocampus"] and not t["hippocampus"]),
                              int((c["pyramidal"] or c["granule"]) and not (t["pyramidal"] or t["granule"]))])
    z=np.asarray(counts)
    return dict(within1=z[:,:,0].mean(1).tolist(),false_hip=z[:,:,1].sum(1).astype(int).tolist(),
                false_cell=z[:,:,2].sum(1).astype(int).tolist())


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--arms",nargs="+",required=True)
    ap.add_argument("--scheme",choices=["source","folds"],default="source")
    a=ap.parse_args()
    print("Quota",quota())
    torch.set_num_threads(2)
    orig=load()
    earlier=field_views(orig)
    later=rows_later(orig,extra=True)
    narrow=[dict(r,x=r["x"][:,:,:85].copy()) for r in later]
    out=dict(code=code(),features=receipts(),scheme=a.scheme,arms={})
    baseline=None
    for arm in a.arms:
        samples=later if arm=="shape" else narrow
        fit=(orig+[r for r in samples if not r["random"]] if arm in ("shape","revisit")
             else orig if arm=="depth1" else orig+earlier)
        validate_training(fit,arm,a.scheme)
        preds,ids=ballots(orig,samples,arm,a.scheme,"later")
        split=partitions(preds)
        # Nonoverlapping categories to avoid counting the same view twice when computing seed statistics.
        full=[r for r in preds if not r["short"]]
        random=[r for r in preds if r["random"]]
        measured={}
        for name,rows in (("full",full),("interior",random)):
            scores={r["key"]:[] for r in rows}
            for r in rows:
                for p in r["posterior"]:
                    y=r["y"]
                    labels=path(p,r["depth"],r["prior"])
                    calls=presence(labels)
                    truth=presence(y)
                    scores[r["key"]].append([hit(labels,y,1).mean(),
                       int(calls["hippocampus"] and not truth["hippocampus"]),
                       int((calls["pyramidal"] or calls["granule"]) and not (truth["pyramidal"] or truth["granule"]))])
            measured.update(scores)
        out["arms"][arm]=dict(inputs=ids,groups={})
        for k,part in split.items():
            if not all(r["key"] in measured for r in part):
                continue
            scores=compact(part)
            z=np.asarray([measured[r["key"]] for r in part])
            scores["seeds"]=dict(within1=z[:,:,0].mean(0).tolist(),false_hip=z[:,:,1].sum(0).astype(int).tolist(),
                                 false_cell=z[:,:,2].sum(0).astype(int).tolist())
            if baseline is not None:
                scores.update(paired=difference(baseline[k],part))
                for kind in ("tune","report"):
                    def select(rows):
                        return [r for r in rows if (r["fold"]<2)==(kind=="tune")]
                    subset=select(part)
                    if subset:
                        scores[kind]=difference(select(baseline[k]),subset)
            out["arms"][arm]["groups"][k]=scores
            if k in ("random_all","random_short_no_hippocampus","random_thalamus_only",
                     "new_no_hippocampus","ibl_full","allen_full","full_crossing"):
                print(arm,k,len(part),round(scores["within1"],4),scores["counts"]["false_hip"])
        if baseline is None:
            baseline=split
    write(DEST/("study_"+a.scheme+"_"+"_".join(a.arms)+".json"),out)


if __name__=="__main__":
    main()
