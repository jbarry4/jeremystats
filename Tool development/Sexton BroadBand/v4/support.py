"""Separate probe-level evidence from contact labels. A flagged track keeps all calls visible."""
from collections import Counter,defaultdict
import numpy as np

LABELS=("hippocampus","pyramidal","granule","crossing","cortex","thalamus")


def strength(p,d,bad):
    """Peak evidence with a 160 µm context. Thin bands are allowed one contact."""
    keep=~bad
    q=p[keep]
    z=d[keep]
    if not len(z):
        raise ValueError("No usable contacts")
    radius=abs(z[:,None]-z[None,:])
    around=(radius<=160).astype("f")
    around/=around.sum(1,keepdims=True)
    def peak(col,region):
        return float((q[:,col]*(around@q[:,region].sum(1)).clip(0,1)**.5).max())
    hip=float((around@q[:,3:14].sum(1)).max())
    one=peak(4,slice(3,7))
    two=peak(8,slice(7,11))
    order=z[:,None]<z[None,:]
    pair=np.minimum(q[:,4,None],q[None,:,8])
    cross=float(min(one,two,np.max(pair*order)))
    return dict(hippocampus=hip,pyramidal=one,granule=two,crossing=cross,
                cortex=float((around@q[:,0]).max()),thalamus=float((around@q[:,14]).max()))


def presence(y):
    return dict(hippocampus=bool(np.any((y>=3)&(y<=13))),pyramidal=bool(4 in y),
                granule=bool(8 in y),crossing=bool(4 in y and 8 in y),
                cortex=bool(0 in y),thalamus=bool(14 in y))


def quantify(record):
    return dict(mouse=record["mouse"],value=strength(record["prob"],record["depth"],record["bad"]),
                truth=presence(record["y"]),call=presence(record["pred"]))


def weighted_quantile(pairs,q):
    # Within each group of true positives or negatives, every mouse has the same total weight.
    bymouse=Counter(m for m,_ in pairs)
    mass=0.
    for m,x in sorted(pairs,key=lambda pair:pair[1]):
        mass+=1./bymouse[m]
        if mass>=q*len(bymouse):
            return x
    return max(v for m,v in pairs)


def thresholds(rows):
    """Use exclusively calibration mice. These review flags do not relabel any contact."""
    out={}
    for key in LABELS:
        pos,neg=[[ (r["mouse"],r["value"][key]) for r in rows if r["truth"][key]==truth ]
                 for truth in (True,False)]
        n1=len({m for m,t in pos})
        n0=len({m for m,t in neg})
        if min(n1,n0)<4:
            out[key]=dict(positive=n1,negative=n0,high=1.,low=0.)
            continue
        sensitivity=weighted_quantile(pos,.05)
        specificity=weighted_quantile(neg,.95)
        out[key]=dict(positive=n1,negative=n0,high=max(specificity,sensitivity),
                      low=min(sensitivity,specificity))
    return out


def flags(values,called,cutoffs):
    result={}
    for key in LABELS:
        q,rule=values[key],cutoffs[key]
        if q>rule["high"] and called[key]:
            state="supported"
        elif q<rule["low"] and not called[key]:
            state="weak"
        else:
            state="review"
        result[key]=state
    return result


def mean_thresholds(cuts):
    return {k:{side:float(np.mean([c[k][side] for c in cuts])) for side in ("low","high")} for k in LABELS}
