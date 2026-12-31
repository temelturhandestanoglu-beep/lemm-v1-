"""Matched frozen-meter comparison on the three development collections."""
from pathlib import Path
import gzip,sys
import numpy as np
import torch
import radiance
from game.proof import codes,floats
from identity import sha,encode,read
from benefit.diagnostic import meter
from . import fit


def summary(net,samples,valid,target):
    z=net.measure(samples.reshape(-1,1024,3)).reshape(*samples.shape[:2])
    gate=(.5+z).clamp(0,1).numpy()
    swing=np.ptp(gate[2:],axis=0)[valid]
    crossings=(gate[2:].min(0)<.5)&(gate[2:].max(0)>=.5)
    return dict(n=int(valid.sum()),error=float(abs(gate[0]-target).mean()),
         twin=float(abs(gate[0]-gate[1]).mean()),swing=float(swing.mean()),
         p95=float(np.percentile(swing,95)),peak=float(swing.max()),
         flip=float(crossings[valid].mean()))


@torch.no_grad()
def run(root):
    torch.set_num_threads(1)
    paths={"r17":fit.PARENT,"r26":root/"r26/model.lnr","r27":root/"r27/model.lnr"}
    nets={k:radiance.load(p) for k,p in paths.items()}
    if len({fit.frozen(m) for m in nets.values()})!=1:
        raise ValueError("changed expert weights")
    if read(root/"r26/result.json")["order"]!=read(root/"r27/result.json")["order"]:
        raise ValueError("mismatched draws")
    rows=dict(fp32={},srgb8={})
    for domain,scene,d,num in meter.sources():
        q,valid=meter.inputs(d,num)
        # Confirm that training and independent evaluation interventions match.
        actual=fit.rotate(fit.pack(d,num)[:len(d["x"])]).transpose(0,1)
        if not torch.allclose(actual,q,atol=1e-6,rtol=0):raise ValueError("recolor mismatch")
        for mode in rows:
            samples=q if mode=="fp32" else torch.from_numpy(floats(codes(q.numpy())))
            rows[mode].setdefault(domain,{})[scene]={
               name:summary(m,samples,valid,int(domain=="ray2")) for name,m in nets.items()}
    results={}
    for mode,domains in rows.items():
        results[mode]={}
        for domain,values in domains.items():
            for name in nets:
                result={k:float(np.mean([r[name][k] for r in values.values()]))
                  for k in next(iter(values.values()))[name]}
                results[mode].setdefault(domain,{})[name]=result
                print(mode,domain,name,*[round(result[k],6) for k in ("error","twin","swing","p95","flip")])
    return dict(sha={k:sha(v) for k,v in paths.items()},script=sha(__file__),probe=sha(meter.__file__),
                results=results,rows=rows)


if __name__=="__main__":
    result=run(Path(sys.argv[1]))
    with Path(sys.argv[2]).open("xb") as f:
        f.write(gzip.compress(encode(result),mtime=0))
