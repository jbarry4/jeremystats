"""Measured layers can support a within-probe location objective as well as a class loss."""
import torch
from torch.nn import functional as F


def location(logits,target):
    """Rank the correct CA1 and DG band against the other measured depths on the same probe.

    Each positive band gets the same weight regardless of thickness. An absent band is not
    fabricated. Its negative rows remain part of the original classification loss. No direct
    location loss for sparse author landmarks or incomplete coverage.
    """
    valid=target>=0
    layer=torch.stack((target==4,target==8),1).float()
    # A narrow triangular kernel preserves both blades and accommodates one 40-um token of noise.
    z=F.pad(layer,(1,1))
    spread=(.2*z[:,:,:-2]+.6*layer+.2*z[:,:,2:])*valid[:,None]
    logp=logits.float().log_softmax(-1)[:,:,(4,8)].transpose(1,2)
    conditional=F.log_softmax(logp.masked_fill(~valid[:,None],-1.e4),-1)
    supported=((layer.sum(-1)>0)&(valid.sum(-1,keepdim=True)>=12)).float()
    loss=-(spread*conditional).sum(-1)/spread.sum(-1).clamp_min(.6)
    return (loss*supported).sum()/supported.sum().clamp_min(4.)
