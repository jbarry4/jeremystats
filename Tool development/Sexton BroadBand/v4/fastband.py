"""Optional fast-band evidence. Each feature uses the matching, eligible awake intervals."""
import numpy as np
from features import neighbors


def summarize(v,depth,bad):
    """Input shape (windows, 2, rows, time), HF and MUA envelope in microvolts."""
    out=np.zeros((len(depth),11),"f")
    if v is None or len(v)<2:
        return out
    if v.shape[1:3]!=(2,len(depth)) or not np.isfinite(v).all():
        raise ValueError("Fast-band shape or scale")
    x=v.astype("f")[:,:,:,16:-16]
    x=x.transpose(1,2,0,3).reshape(2,len(depth),-1)
    major=np.median(x,axis=2)
    ok=(~bad)&(major.min(0)>1.e-4)&(major.max(0)<500)
    if ok.sum()<5:
        return out
    def standard(z):
        return np.clip((z-np.median(z,axis=-1,keepdims=True))*3,-5,5)
    y=x[:,ok].clip(1.e-6,1.e4)
    med=np.log(np.median(y,axis=2))
    mean=np.log(y.mean(2))
    high=np.log(np.quantile(y,.995,axis=2))
    width=high-med
    centered=y-y.mean(2,keepdims=True)
    rms=(centered**2).mean(2)**.5
    peak=(centered>4*rms[:,:,None]).mean(2)
    excess=standard(np.log(peak+.00025))
    d=depth[ok]
    i,j=neighbors(d,-120),neighbors(d,120)
    local=mean-(mean[:,i]+mean[:,j])*.5
    out[ok,:10]=np.column_stack([*standard(mean),*standard(med),*standard(width),
                        excess[1],standard(med[1]-med[0]),*np.clip(4*local,-5,5)])
    out[ok,10]=1.
    return out


def at_rate(v,fs):
    """New external recording only. Avoid storing the high-rate voltage."""
    if fs<12500:
        return None
    from sexton.prep import envelopes
    return np.concatenate([envelopes(v[j:j+16],fs,is_ap_band=False)
                           for j in range(0,len(v),16)],axis=1)*1.e6


def profiles(blocks):
    x=np.stack(blocks)
    ok=x[:,:,-1]>.5
    n=ok.sum(0)
    def values(index):
        y=(x[:,:,index]*ok).sum(0)/np.maximum(n,1)
        return [round(float(v),3) if count else None for v,count in zip(y,n)]
    return [values(0),values(1)]
