"""Two matched Light32 training runs. Development diagnostic only, no game loader."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import time
import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

import fit2
import light32 as l
import measure2
import phase2
import spatial

PRE = "b0d192c86e6afa7373c4c8f263b3fd9e47e1f3977c152cff0bdce4f41cc69ccb"
ORIGINAL = "e968499c9ebba05a0369bda249920172aec5b7b23c62c700eec1131950ccc33b"
ROOT = Path(spatial.__file__).resolve().parent


def quadrants(radius):
    if radius not in (2,8):
        raise ValueError("Expected local or broad comparison")
    weight=torch.zeros(12,1,17,17)
    for k in range(12):
        j=8-radius if k%4<2 else 8
        i=8-radius if k%2==0 else 8
        weight[k,0,j:j+radius+1,i:i+radius+1]=1./(radius+1)**2
    return weight


def features(x,weight):
    avg=F.conv2d(F.pad(x,(8,)*4,"replicate"),weight,groups=3)
    return avg-x.repeat_interleave(4,1)


class Wide(nn.Module):
    def __init__(self,radius):
        super().__init__()
        path=ROOT/"models/s32.g2"
        if l.sha(path)!=ORIGINAL:
            raise ValueError("Expected original S32")
        self.base=spatial.decode(path.read_bytes())
        self.register_buffer("average",quadrants(radius))
        self.branch=nn.Sequential(nn.Conv2d(12,8,1,bias=False),nn.ReLU(),nn.Conv2d(8,3,1,bias=False))
        nn.init.zeros_(self.branch[-1].weight)

    def forward(self,x):
        return self.base(x)+self.branch(features(x,self.average))


def digest(m):
    return spatial.sha(nn.utils.parameters_to_vector(m.parameters()).detach().numpy().tobytes())


def train(dataset,radius,folder):
    folder.mkdir()
    torch.manual_seed(391)
    rng=np.random.default_rng(391)
    net=Wide(radius).train()
    init={name:w.detach().clone() for name,w in net.named_parameters()}
    initial=digest(net)
    fixed=spatial.tensor(l.neutral()[:,18:42,36:60])
    if not torch.equal(net(fixed),net.base(fixed)):
        raise ValueError("Perturbed starting model")
    opt=torch.optim.Adam(net.parameters(),lr=.001)
    curve=[]
    order=[]
    grads={k:0. for k in init}
    start=time.monotonic()
    for step in range(1,401):
        x,t,mask,age=fit2.sample(dataset,rng,False)
        order.append(spatial.sha(x.numpy().tobytes()+t.numpy().tobytes()))
        opt.zero_grad()
        main,_=fit2.objective(net(x),t,mask,age,"")
        neutral=(net(fixed)-fixed).abs().mean()
        loss=main+.15*neutral
        loss.backward()
        norm=nn.utils.clip_grad_norm_(net.parameters(),1.,error_if_nonfinite=True)
        for name,w in net.named_parameters():
            grads[name]=max(grads[name],w.grad.abs().max().item())
        opt.step()
        curve.append(dict(step=step,objective=loss.item(),neutral=neutral.item(),norm=float(norm)))
        if step%40==0:
            torch.save(dict(step=step,weights=net.state_dict(),radius=radius,adam=opt.state_dict(),
                            torch=torch.get_rng_state(),rng=rng.bit_generator.state,curve=curve),
                       folder/"next.pt")
            (folder/"next.pt").replace(folder/"last.pt")
    changes={k:(w-init[k]).abs().max().item() for k,w in net.named_parameters()}
    if not all(changes.values()) or not all(grads.values()):
        raise ValueError("Missing updates")
    np.savez(folder/"final.npz",**{k:v.numpy() for k,v in net.state_dict().items()})
    loaded=Wide(radius)
    loaded.load_state_dict({k:torch.from_numpy(v) for k,v in fit2.npz(folder/"final.npz").items()})
    if not torch.equal(loaded(fixed),net(fixed)):
        raise ValueError("Serialization mismatch")
    summary=dict(radius=radius,params=sum(v.numel() for v in net.parameters()),layout="OIHW",
                 initial=initial,final=digest(net),checkpoint=l.sha(folder/"last.pt"),
                 order=spatial.sha("".join(order).encode()),curve=curve[39::40],
                 max_grad=grads,weight_change=changes,seconds=time.monotonic()-start)
    return loaded.eval(),summary


def pair(spec):
    # Reproduce the metal reflectance intervention described in light32_checks.context.
    frames=[]
    for rgb in ([.68,.14,.08],[.08,.2,.73]):
        objects=l.objects(spec,0)
        objects[objects[:,1]==4,9:12]=rgb
        cfg=np.array([*l.config(spec,0),-(l.W-1)*.5,-(l.H-1)*.5,1.],"d")
        out=np.empty((l.H,l.W,24),"f")
        if l._kernel()(objects.ctypes.data,len(objects),cfg.ctypes.data,63,l.W,l.H,out.ctypes.data):
            raise ValueError("Uncovered primary")
        frames.append(out[...,:6])
    x,t=np.split(np.stack(frames),2,-1)
    diff=abs(x[0]-x[1]).max(-1)
    def field(k):
        windows=np.lib.stride_tricks.sliding_window_view(diff,(k,k))
        return np.pad(windows.max((-1,-2)),k//2,constant_values=-1)
    mask=(field(5)==0)&(field(17)>.01)&(abs(t[0]-t[1]).max(-1)>.001)
    return x,t,mask


def response(delta,truth,mask):
    a=delta[mask].astype("d")
    b=truth[mask].astype("d")
    return dict(n=len(a),error=float(abs(a-b).mean()),change=float(abs(a).mean()),
                target=float(abs(b).mean()),gain=float((a*b).sum()/(b*b).sum()),
                energy=float((a*a).sum()/(b*b).sum()),
                disagree=float((abs(a-b).max(1)>.001).mean()))


def interval(values):
    if len(values)!=8 or not np.isfinite(values).all():
        raise ValueError("Eight scene pairs required")
    draws=np.random.default_rng(2027).choice(values,(4000,8)).mean(1)
    ci=np.percentile(draws,[2.5,97.5]).tolist()
    return dict(gain=float(np.mean(values)),ci=ci,worst=min(values),best=max(values),
                improved=ci[0]>.0001,safe=min(values)>=-.001)


def evaluate(paths,nets):
    rows={}
    specs={r["asset"]:r for r in l.recipes("dev")}
    for p in paths:
        d=fit2.npz(p)
        x,t,mask=pair(specs[p.stem])
        if mask.sum()<64:
            raise ValueError("Inadequate support")
        rows[p.stem]={}
        for name,m in nets.items():
            y=spatial.predict(m,d["x"])
            y0=spatial.predict(m,d["x0"])
            ypair=spatial.predict(m,x)
            result=response(ypair[1]-ypair[0],t[1]-t[0],mask)
            if name!="wide" and result["change"]>1e-7:
                raise ValueError("Local prediction changed on identical 5 by 5 input")
            rows[p.stem][name]=dict(context=result,physical=measure2.score(d,y,y0))
    summary={}
    for name in nets:
        summary[name]={}
        for group in ("context","physical"):
            records=[r[name][group] for r in rows.values()]
            summary[name][group]={k:float(np.mean([r[k] for r in records])) for k in records[0]
                                  if all(r[k] is not None for r in records)}
    comparisons={}
    for name in ("local","no_wide"):
        report=dict(context=interval([r[name]["context"]["error"]-r["wide"]["context"]["error"]
                                     for r in rows.values()]))
        for k in ["mae","luma","texture","gradient","chroma","clip","flicker","dark_flicker",
                  "surface_jump23","ghost1","reverse1","ghost1_area","reverse1_area","background1",
                  "ghost2","reverse2","black","shadow","moving_mae","static_mae","hud_mae",
                  "hud_ring_mae","extra_clip_x"]+[f"mat{i}_mae" for i in range(1,7)]:
            report[k]=interval([r[name]["physical"][k]-r["wide"]["physical"][k] for r in rows.values()])
        comparisons[name]=report
    return dict(scenes=rows,mean=summary,other_minus_wide=comparisons)


def main(data,out):
    if l.sha(Path(__file__).parent/"docs/alan-on-kayit.md")!=PRE:
        raise ValueError("Wrong preregistration")
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    paths=l.verify("train",data/"train")
    dev=l.verify("dev",data/"dev")
    dataset=[]
    for path in paths:
        d=fit2.npz(path)
        dataset.append((d["x"],d["t"],~(d["hud"]|d["ambiguous"]),np.isin(d["age"],[1,2])))
    out.mkdir(parents=True)
    training={}
    models={}
    for key,r in (("local",2),("wide",8)):
        models[key],training[key]=train(dataset,r,out/key)
        print(key,training[key]["seconds"],training[key]["order"],flush=True)
    if any(training["local"][k]!=training["wide"][k] for k in ("initial","params","order")):
        raise ValueError("Unmatched training")
    models.update(no_local=models["local"].base,no_wide=models["wide"].base)
    result=dict(registration=PRE,train_sha=l.sha(data/"train/manifest.json"),
                dev_sha=l.sha(data/"dev/manifest.json"),diagnostic=True,training=training,
                **evaluate(dev,models))
    result["phase"]={k:phase2.sweep(lambda x:spatial.predict(models[k],x)) for k in ("local","wide")}
    with (out/"alan.json.gz").open("xb") as f:
        f.write(gzip.compress(json.dumps(result,allow_nan=False).encode(),mtime=0))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("out",type=Path)
    args=p.parse_args()
    main(args.root,args.out)
