"""Off-target demonstration picked by identifier, prior to inspecting its calls."""
import hashlib
import numpy as np
from cohort import ROOT,load
from expanded import field_views
from forecast import load_models,DEST
from io4 import read,write,quota,digest
from policy import IBL
from reading import summarize
from support import strength,flags,presence


def demo(r,arm):
    name="ibl" if r["source"] in IBL else "allen"
    models,receipts=load_models(arm,name)
    s=summarize(r["x"],r["depth"],r["bad"],models,1.)
    if arm=="terrain":
        ref=read(DEST/"terrain_source_review.json")
        if any(ref["inputs"][k]!=v for k,v in receipts.items()):
            raise ValueError("Unmatched thresholds")
        power=strength(np.array(s["probability"]),r["depth"],r["bad"])
        s["support"]=flags(power,presence(np.array([s["classes"].index(k) for k in s["layers"]])),
                           ref["cutoffs"][name])
    return dict(steps=[s],unit=r["unit"],source=r["source"],arm=arm,split=name,
                reference=[s["classes"][v] for v in r["y"]],receipt=receipts)


def main():
    print(quota())
    rows=field_views(load())
    sample=[r for r in rows if r["neg_sibling"] and not r["short"] and not presence(r["y"])["hippocampus"]]
    r=min(sample,key=lambda a:hashlib.sha256(a["unit"].encode()).digest())
    out=dict(count=len(sample),cases=[demo(r,k) for k in ("terrain","depth1")])
    print("Eligible",len(sample),"rows",len(r["y"]))
    write(DEST/"offtarget.json",out)


if __name__=="__main__":
    main()
