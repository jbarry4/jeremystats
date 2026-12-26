"""Training-only robustness to correlated atlas misregistration. The scored labels never move."""
import torch
from torch.nn import functional as F

from engine import PITCH


def marginal(logits,target,valid,weight):
    """Allow a small shared translation instead of blurring each cell layer independently.

    All positions with measured labels contribute at every possible translation.
    Use the end logit for samples that would fall outside the usable segment.
    Keep the unshifted loss for subfield and 40% of the layer objective.
    """
    logits=logits.float()
    width=logits.shape[1]
    d=torch.arange(width,device=target.device)[None,None,:]
    shifts=torch.arange(-3,4,device=d.device)[:,None,None]
    indices=d+shifts
    low=torch.where(valid,d[0],width).amin(-1)
    high=torch.where(valid,d[0],-1).amax(-1)
    indices=torch.minimum(torch.maximum(indices,low[None,:,None]),high[None,:,None]).clamp(0,width-1)
    y=target.clamp_min(0)
    # No direct optimization or label correction with a held-out mouse.
    rows=torch.arange(logits.shape[0],device=target.device)[None,:,None]
    lp=F.log_softmax(logits,dim=-1)
    nll=-lp[rows,indices,y[None]]
    w=(target>=0)*weight[y]
    penalties=(w[None]*nll).sum(-1)/(target>=0).sum(-1).clamp_min(4)
    prior=F.log_softmax(-.5*(shifts[:,0]*PITCH/80.)**2,dim=0)
    tau=.055
    return -tau*torch.logsumexp(prior-penalties/tau,dim=0).mean()
