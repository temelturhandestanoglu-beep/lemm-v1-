"""Post-training only. Frozen meter comparisons and twelve public development frames."""
from pathlib import Path
import sys,gzip
import numpy as np
import torch
import radiance as r
from identity import read,sha,encode
from chroma.diagnose import summary,meter
from game.proof import codes,floats
from routepick import routes as rp
from .fit import PARENTS,legacy

@torch.no_grad()
def audit(root):
    torch.set_num_threads(1)
    paths={p:r.HERE/"models"/(p+".lnr") for p,_ in PARENTS.values()}
    paths.update({k:root/k/"model.lnr" for k in PARENTS})
    nets={k:r.load(p) for k,p in paths.items()}
    for k,(p,_) in PARENTS.items():
        if legacy.frozen(nets[k])!=legacy.frozen(nets[p]):raise ValueError("wrong experts")
    rows=dict(fp32={},srgb8={})
    for domain,scene,d,num in meter.sources():
        q,valid=meter.inputs(d,num)
        for mode in rows:
            samples=q if mode=="fp32" else torch.from_numpy(floats(codes(q.numpy())))
            rows[mode].setdefault(domain,{})[scene]={
               name:summary(m,samples,valid,int(domain=="ray2")) for name,m in nets.items()}
    results={}
    for mode,domains in rows.items():
        results[mode]={}
        for domain,values in domains.items():
            for name in nets:
                result={k:float(np.mean([v[name][k] for v in values.values()]))
                  for k in next(iter(values.values()))[name]}
                results[mode].setdefault(domain,{})[name]=result
                print(mode,domain,name,*[round(result[k],6) for k in ("error","twin","swing","p95","flip")],flush=True)
    path=Path(rp.route6.__file__).parent/"evidence/taa.json"
    if sha(path)!=rp.PIN:raise ValueError("manifest")
    groups=read(path)["groups"]
    games={}
    for g in rp.SOURCES:
        examples=[]
        for level in rp.LEVELS:
            rec=groups[g]["levels"][level]
            folder=rp.locate(g,level,rec)
            for f in rec["frames"]:
                x,t,edge=rp.inputs(folder,f)
                q=r.tensor(x[None])
                scores={}
                for k,m in nets.items():
                    gate=m.weight(q).item()
                    y=floats(codes(r.infer(m,x[None])[0]))
                    scores[k]=dict(gate=gate,**rp.metric(y,t,x,edge))
                examples.append(dict(level=level,frame=f["frame"],x=f["hashes"]["X"],scores=scores))
        avg=rp.route6.average([row["scores"] for row in examples])
        games[g]=dict(mean=avg,examples=examples)
        for k,v in avg.items():print(g,k,v['mae'],[round(row["scores"][k]["gate"],3) for row in examples],flush=True)
    return dict(sha={k:sha(v) for k,v in paths.items()},script=sha(__file__),probe=sha(meter.__file__),
                results=results,rows=rows,games=games,manifest=rp.PIN)

if __name__=="__main__":
    result=audit(Path(sys.argv[1]))
    with Path(sys.argv[2]).open("xb") as f:
        f.write(gzip.compress(encode(result),mtime=0))
