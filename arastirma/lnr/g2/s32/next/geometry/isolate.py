"""C7-only causal probe. Read frozen weights, remove one feature in memory."""
import json
from pathlib import Path
import hashlib

import numpy as np
import torch
import phase2
import contextnet
import radiance


@torch.no_grad()
def isolate():
    torch.set_num_threads(1)
    path=radiance.HERE/"models/c7.lnr"
    h=hashlib.sha256(path.read_bytes()).hexdigest()
    model=radiance.load(path)
    if model.version!=7 or h!="16623d60e07b49bd64e25b65fc3731ace8408db83860aeb33e6cbde29d894a73":
        raise ValueError("C7 required")
    names,x,_=phase2._cases(128)
    report=dict(label="c7",sha256=h,feature_weights=model.cast.weight[0].tolist(),cases={},
                synthetic=True,training=False,modified_weights=False)
    for label in ("gray:x:1","gray:x:-1","dark:x:-1","gray:diag:-1"):
        i=names.index(label)
        raw=x[i:i+1].copy()
        f=contextnet.stencil(radiance.tensor(raw),7).permute(0,2,3,1)
        output=radiance.pre(model,raw)[0]
        variants={}
        for key,channel in (("full",None),("no_dip",25),("no_dark",26)):
            q=f.clone()
            if channel:
                q[...,channel]=0
            response=model.predict(q)[-1].numpy()
            if channel is None:
                np.testing.assert_allclose(output,response,atol=1e-6,rtol=0)
            variants[key]=dict(peak=float(abs(response).max()),minimum=float(response.min()),
                               over=int((abs(response).max(-1)>.001).sum()))
        report["cases"][label]=dict(results=variants,features={k:float(f[...,j].abs().max())
            for j,k in enumerate(("confidence","dip","dark"),24)})
    return report


if __name__=="__main__":
    print(json.dumps(isolate(),allow_nan=False,indent=2))
