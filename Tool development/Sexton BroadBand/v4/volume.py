"""Build a portable class atlas for angled inspection. No recording, subject or study information."""
import base64
import gzip
from pathlib import Path

import numpy as np

from anatomical import Atlas,ATLAS,ROOT,BREGMA
from io4 import HERE,write,digest,read


def main():
    source=ROOT/ATLAS
    manifest=read(HERE/"results"/"anatomy.json")
    if manifest["sha256"]!=digest(source):
        raise ValueError("Atlas checksum")
    a=Atlas(source)
    # Use the full mediolateral axis. Preserve asymmetries in the Allen base.
    start=[3500,0,0]
    block=a.ccf[140:457,:281].copy()
    dv,lr=np.meshgrid(np.arange(block.shape[1])*25,np.arange(block.shape[2])*25,indexing="ij")
    for i in range(len(block)):
        ap=start[0]+i*25
        xyz=np.stack([np.full_like(dv,ap),dv,lr],-1)
        block[i]=a.classes(xyz)
    if block.max()!=16:
        raise RuntimeError("Unknown region")
    encoded=base64.b64encode(gzip.compress(block.tobytes(),compresslevel=7,mtime=0)).decode("ascii")
    print("Viewer anatomy shape",block.shape,"embedded bytes",len(encoded))
    write(HERE/"results"/"volume.json",dict(origin=start,um=25,bregma=BREGMA.tolist(),shape=list(block.shape),
          data=encoded,atlas=manifest["sha256"],code=digest(Path(__file__))))


if __name__=="__main__":
    main()
