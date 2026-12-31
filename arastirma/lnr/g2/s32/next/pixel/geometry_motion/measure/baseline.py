"""Open diagnostic controls with and without learned depth and motion inputs."""
import argparse
from pathlib import Path
import numpy as np
import torch
from torch import nn
from assess import paired, power, quick
from benefit import base, measure as m
from controls import train as controls
from identity import sha
import fit2, gmbank, gmnet, gmtrain
from . import inputs


class Plain(nn.Module):
    """39x26x26x3, 1823 parameters. Same inputs, no teacher model at inference."""
    def __init__(self):
        super().__init__()
        self.body = nn.Sequential(nn.Linear(39,26),nn.ReLU(),nn.Linear(26,26),nn.ReLU(),nn.Linear(26,3))
        self.flags,self.radius=7,0

    def delta(self,f,u):
        return self.body(torch.cat((f,u),dim=-1))


def fit(steps):
    train,dev = map(gmbank.bank,("train","dev"))
    cfg = gmtrain.config("Plain",7,steps=steps,scratch=True,hidden=26)
    torch.use_deterministic_algorithms(True)
    torch.set_num_threads(1)
    torch.manual_seed(cfg["seed"])
    model = Plain()
    optim = torch.optim.Adam(model.parameters(),lr=cfg["lr"])
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(optim,steps)
    generator = torch.Generator().manual_seed(391)
    logs=[]
    order=[]
    for i in range(steps):
        idx = torch.randint(len(train[0]["f"]),(384,),generator=generator)
        order.append(idx.numpy().tobytes())
        batch = {k:t[idx] for k,t in train[0].items()}
        terms = gmtrain.run(model,batch,cfg)
        loss = sum(w*v for w,v,_ in terms.values())
        if not torch.isfinite(loss):
            raise ValueError("nonfinite control")
        optim.zero_grad(set_to_none=True)
        loss.backward()
        grad = torch.nn.utils.clip_grad_norm_(model.parameters(),1.)
        optim.step()
        sched.step()
        if i in (0,99,399,steps-1):
            logs.append(dict(step=i+1,loss=loss.item(),grad=grad.item(),
                             terms={k:dict(weight=w,value=v.item(),n=z.numel())
                                    for k,(w,v,z) in terms.items()}))
    params = nn.utils.parameters_to_vector(model.parameters()).detach().numpy().astype("<f4")
    result = dict(config=cfg,train=train[1]["sha"],dev=dev[1]["sha"],order=gmbank.digest(b"".join(order)),
                  parameters=len(params),sha=gmbank.digest(params.tobytes()),logs=logs,
                  validation=gmtrain.evaluate(model,dev[0],cfg,dev[1]),
                  sources={Path(p).name:sha(p) for p in (__file__,gmnet.__file__,gmtrain.__file__,gmbank.__file__)})
    return params.tobytes(),result


def load(path,training):
    model=Plain()
    raw=path.read_bytes()
    if gmbank.digest(raw)!=training["sha"] or len(raw)!=4*1823:
        raise ValueError("control model mismatch")
    a=np.frombuffer(raw,"<f4")
    if not np.isfinite(a).all():
        raise ValueError("nonfinite parameters")
    nn.utils.vector_to_parameters(torch.from_numpy(a.copy()),model.parameters())
    return model.eval()


def spatial(x,d,v):
    """Do not substitute screen-edge clamping or another surface for missing guides."""
    accum = x.copy()
    support = np.ones_like(d)
    valid = np.isfinite(d) & (d>0) & np.isfinite(v).all(-1)
    for i,j in gmnet.NEAR:
        near = lambda q:gmnet.shift(q,i,j)
        rgb=near(x)
        ok = valid & near(valid)
        ok &= abs(d-near(d))<.02*d
        ok &= abs(v-near(v)).max(-1)<.25
        weight = np.where(ok,.15/(1+25*abs(rgb-x).max(-1)),0.)
        accum += weight[...,None]*rgb
        support += weight
    return accum/support[...,None]


def simple(net,x,d,v,p,z):
    yield "geo",spatial(x,d,v)
    yield "plain",gmnet.infer(net,x,d,v,p,z)
    blur = sum(gmnet.shift(x,i,j) for i,j in gmnet.NEAR)*.25
    yield "blur",.85*x+.15*blur


def summarize(rows):
    return {name:{key:paired.score(rows,name,key) for key in power.METRICS}
            for name in next(iter(rows.values()))}


NAMES = ("F","classic","A1","refit-391","pixel-391","color","random")


@torch.no_grad()
def replay(net,training):
    methods,ids=controls.methods()
    panels = {}
    files = {}
    for domain in base.DOMAINS:
        paths,noise = base.legacy(domain)
        files[domain] = {p.stem:sha(p) for p in paths}
        for mode in m.MODES:
            rows = {}
            key = domain+"_"+mode
            for path in paths:
                d = fit2.npz(path)
                scene = m.Scene(d,mode)
                def predict(x,twin):
                    result = {name:methods[name](x) for name in NAMES}
                    result.update(simple(net,x,*inputs.geometry(d,twin)))
                    return {k:m.code(z,mode) for k,z in result.items()}
                y = predict(scene.x,False)
                y0 = predict(scene.x0,True)
                if not all(np.isfinite(a).all() for a in (*y.values(),*y0.values())):
                    raise ValueError("nonfinite control")
                rows[path.stem]={name:power.measured(scene,y[name],y0[name]) for name in y}
            panels[key]=dict(rows=rows,repeat=noise,summary=summarize(rows))
            print(key,{k:round(v["all"]["mean"],8) for k,v in panels[key]["summary"].items()},flush=True)
    return dict(regression_only=True,files=files,sets=panels,training=training,
                controls={k:ids[k] for k in NAMES},sources={Path(f).name:sha(f) for f in
                (inputs.__file__,controls.__file__,power.__file__,paired.__file__,__file__)})


def compare(record,reference):
    if (record["files"]!=reference["files"] or set(record["sets"])!=set(reference["sets"]) or
            len(reference["sets"])!=4):
        raise ValueError("different domains")
    output = {}
    for key,panel in reference["sets"].items():
        candidate = record["sets"][key]
        if set(panel["rows"])!=set(candidate["rows"]) or panel["repeat"]!=candidate["repeat"]:
            raise ValueError("different controls")
        rows = {name:dict(r,Y=candidate["rows"][name]["Y"]) for name,r in panel["rows"].items()}
        output[key] = {ref:{k:paired.delta(rows,ref,"Y",k) for k in ("all","moving","mat4","mat5",
                      "ghost2","reverse2")} for ref in (*NAMES,"geo","plain","blur")}
    return output


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out",type=Path)
    parser.add_argument("--steps",type=int,default=400)
    args = parser.parse_args()
    weight = args.out.with_suffix(".f32")
    raw,training = fit(args.steps)
    if weight.exists() and weight.read_bytes()!=raw:
        raise FileExistsError(weight)
    if not weight.exists():
        with weight.open("xb") as f:
            f.write(raw)
    print(training["parameters"],training["validation"]["summary"],flush=True)
    base.save(args.out,replay(load(weight,training),training))
