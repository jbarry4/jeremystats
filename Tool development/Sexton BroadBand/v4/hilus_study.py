"""Does a blind, signed LFP contrast distinguish which end carries the paper's hilar reference?
Use the already admitted awake windows only. No anatomical claim beyond the author contact.
"""
from collections import defaultdict,Counter
import numpy as np
from scipy import signal
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import minimize
from scipy.special import expit

from audit import bootstrap
from augment import optional
from cohort import ROOT,SRC,load,experiment
from compare import signflip
from features import FS,GROUP,SAMPLES,PER_BAND
from io4 import code,digest,read,write,quota
from policy import frozen
from forecast import DEST


def signed_events(uv,d,bad):
    """No known reference or blade labels. All contacts take turns as the positive site."""
    okay=np.flatnonzero(~bad)
    v=uv[:,okay].astype("d")
    if len(okay)<4:
        raise ValueError("Insufficient contacts")
    # Protect the spatial contrast by deriving the event time on a smoothed shank.
    result=[]
    for low,high in ((2.,50.),(5.,100.)):
        filt=signal.butter(3,[low,high],btype="band",fs=FS,output="sos")
        lf=signal.sosfiltfilt(filt,v,axis=2)
        smooth=gaussian_filter1d(lf,.75,axis=1,mode="nearest")
        diff=np.ptp(smooth,axis=1)
        values=diff[:,100:-100].ravel()
        base=np.median(values)
        scale=np.median(abs(values-base))*1.4826
        cut=max(base+4.5*scale,1.e-4)
        profiles=[]
        for block,env in enumerate(diff):
            peaks,props=signal.find_peaks(env,height=cut,distance=100,width=(5,58))
            for j in peaks:
                if j<120 or j>SAMPLES-100:
                    continue
                across=lf[block,:,j-3:j+4].mean(1)-lf[block,:,j-46:j-25].mean(1)
                profile=across-across.mean()
                if np.ptp(across)<cut*.6:
                    continue
                profiles.append(profile/np.ptp(across))
        x=lf[:,:,100:-100].transpose(1,0,2).reshape(len(okay),-1)
        x=x-x.mean(axis=0)
        tails=np.percentile(x,[.2,99.8],axis=1)
        scale=np.maximum(x.std(1),1.e-6)
        # A high differential event is not necessarily a dentate spike. Rate all candidate contrasts.
        scores=np.stack([np.mean(profiles,0) if profiles else np.zeros(len(okay)),
                   tails[1],(tails[1]+tails[0])/scale,(x**3).mean(1)/scale**3,
                   -scale],1)
        out=np.zeros((len(d),5))
        out[okay]=scores
        result.append((out,len(profiles)))
    return result


def record(r,rules):
    folder=SRC/"shards"/r["source"]/r["unit"]
    if (r["source"]!="buzsaki_dandi" or digest(folder/"meta.json")!=r["meta"] or
            optional(r["source"],r["unit"],read(folder/"meta.json"),rules)!=3 or
            (folder/"win_lfp.npy").is_symlink()):
        raise ValueError("Unapproved source")
    with np.load(ROOT/"aux"/(r["key"]+".npz"),allow_pickle=False) as z:
        frames=z["indices"]
        gamma=z["aux"].astype("f").mean(0)
    raw=np.load(folder/"win_lfp.npy",allow_pickle=False,mmap_mode="r")
    if raw.shape[1:]!=(len(r["depth"]),SAMPLES) or raw.dtype!=np.int16:
        raise ValueError("Malformed signal")
    observations=[]
    for part in frames.reshape(-1,GROUP):
        observations.append(signed_events(raw[part].astype("f")*.25,r["depth"],r["bad"]))
    f={}
    counts={}
    for col,key in enumerate(("narrow","broad")):
        values=np.mean([s[col][0] for s in observations],axis=0)
        counts[key]=sum(s[col][1] for s in observations)
        for i,stat in enumerate(("event","positive_tail","asymmetry","skew","quiet")):
            f[key+"_"+stat]=values[:,i]
    mean=r["x"].mean(0)
    f.update(theta=mean[:,PER_BAND],ripple=mean[:,5*PER_BAND],gamma_slow=gamma[:,0],
           gamma_medium=gamma[:,1],gamma_fast=gamma[:,2])
    return dict(mouse=r["mouse"],fold=r["fold"],bad=r["bad"],site=int(np.flatnonzero(r["y"]==9)[0]),
                count=counts,signals=f)


def review(data,fn):
    bymouse=defaultdict(list)
    for r in data:
        j=fn(r)
        n=len(r["bad"])
        if j is None:
            continue
        correct=int(j==r["site"])
        bymouse[r["mouse"]].append([correct,int(abs(j-r["site"])<=1),abs(j-r["site"]),
                correct-int(r["site"]==0),correct-int(r["site"]==n-1)])
    if not bymouse:
        return None
    allp=np.array(sum(bymouse.values(),[]))
    means=np.stack([np.mean(v,0) for v in bymouse.values()])
    return dict(n=len(allp),mice=len(means),exact=float(allp[:,0].mean()),within1=float(allp[:,1].mean()),
               mouse_exact=float(means[:,0].mean()),median_rows=float(np.median(allp[:,2])),
               ci=bootstrap(means[:,0]),vs_first=float(means[:,3].mean()),p_first=signflip(means[:,3]),
               vs_last=float(means[:,4].mean()),p_last=signflip(means[:,4]))


def main():
    print(quota())
    rules=frozen()
    rows=[r for r in experiment(load(),"weak") if r["tier"]=="D" and 9 in r["y"]]
    if not all(np.sum(r["y"]==9)==1 for r in rows):
        raise ValueError("Expected one author contact")
    data=[record(r,rules) for r in rows]
    groups={"all":data,"ends":[r for r in data if r["site"] in (0,len(r["bad"])-1)]}
    doc=dict(code=code(),parent=digest(ROOT/"aux.json"),count=len(data),groups={},
             median_events={k:float(np.median([r["count"][k] for r in data])) for k in ("narrow","broad")})
    for label,seq in groups.items():
        def fixed(r):
            return len(r["bad"])-1
        results=dict(first=review(seq,lambda r:0),last=review(seq,fixed))
        for key in data[0]["signals"]:
            def choose(r):
                i=np.flatnonzero(~r["bad"])
                x=r["signals"][key][i]
                if not np.isfinite(x).all() or np.ptp(x)<1.e-8:
                    return None
                return int(i[np.argmax(x)])
            def ends(r):
                if r["bad"][0] or r["bad"][-1]:
                    return None
                x=r["signals"][key]
                if abs(x[0]-x[-1])<1.e-8:
                    return None
                return 0 if x[0]>x[-1] else len(x)-1
            results[key]=dict(any=review(seq,choose),ends=review(seq,ends))
        for k in ("narrow_event","broad_event","narrow_asymmetry","theta"):
            print(label,k,results[k]["ends"])
        doc["groups"][label]=results
    write(DEST/"hilus_events.json",doc)


if __name__=="__main__":
    main()
