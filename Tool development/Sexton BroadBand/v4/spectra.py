"""Signal-only spectral contrasts retained even on short single-region probes."""
import numpy as np
from scipy.fft import rfft

from features import FREQ,TAPER,BANDS,neighbors,validate

EXTRA=24
MASKS=[(FREQ>=a)&(FREQ<b)&(abs(FREQ-50*np.round(FREQ/50))>1.5)&
       (abs(FREQ-60*np.round(FREQ/60))>1.5) for a,b in BANDS]


def contrast(uv,d,bad,nyquist):
    """Complement shank-median normalization with per-contact spectral shape.
    The same filters work for held-out labs. Each view computes its own reference.
    """
    validate(d,bad)
    result=np.zeros((len(d),EXTRA),"f")
    if nyquist<300:
        return result
    depth=d[~bad]
    x=np.asarray(uv[:,~bad],dtype=np.float32)
    x-=x.mean(2,keepdims=True)
    x-=x.mean(1,keepdims=True)
    a,b=neighbors(depth,-80),neighbors(depth,80)
    y=rfft(x*TAPER,axis=-1)
    dist=depth[b]-depth[a]
    z=(y[:,b]-y[:,a])*(160/np.maximum(dist,40))[None,:,None]
    def powers(v):
        p=(v.real**2+v.imag**2)
        return np.stack([np.median(p[:,:,k].mean(2),0) for k in MASKS],1)
    p,w=powers(y),powers(z)
    def logpower(v):
        return np.log(np.maximum(v,1.e-8))
    def shape(v):
        l=logpower(v)
        # Remove one common scale per site. Apply an approximate fixed slope adjustment.
        center=np.array([2.9,2.5,1.5,.5,-.9,-2.3,-3.2])
        return ((l-l.mean(1,keepdims=True)-center)*.6).clip(-4,4)
    relative=(logpower(w)-logpower(p)).clip(-6,6)*.5
    # Aggregate power in physical units is deliberately low weight. It can help tell a
    # flat cortical segment from a flat deep segment but changes with the front end.
    total=np.sqrt(np.maximum((x*x).mean(2),1.e-6))
    absolute=np.log(np.maximum(np.median(total,0),1.e-4)/40.).clip(-4,4)
    dispersion=np.log(np.maximum(np.percentile(total,80,axis=0),1.e-4)/
                      np.maximum(np.percentile(total,20,axis=0),1.e-4)).clip(0,4)
    result[~bad]=np.column_stack([shape(p),shape(w),relative,absolute,dispersion,np.ones(len(depth))])
    if not np.isfinite(result).all():
        raise ValueError("Invalid spectral features")
    return result
