"""Diagnostic only. Fit a small opening estimator and test on public dev timelines."""
import argparse
from pathlib import Path
import numpy as np
import torch
from torch import nn
import gmbank, gmnet, visibility
from benefit import base
from identity import sha
from scenarios import studio
from . import disocclusion as openings
from .inputs import previous


def features(geo):
    """Tap-level features from observed geometry. No scene names or labels."""
    d,v,prev,z=geo
    dynamic=openings.relative_motion(d,v)
    old_flow=previous(dynamic)
    old_speed=previous(np.linalg.norm(v,axis=-1))
    old_flow[0]=old_speed[0]=np.nan
    count=np.zeros_like(d)
    residual=np.zeros_like(d)
    taps=list(gmnet.footprint(v,prev,z))
    for r,c,matched,total,blocked in taps:
        valid=matched>0
        frame=np.where(valid)[0]
        key=frame,r[valid],c[valid]
        np.add.at(count,key,matched[valid])
        np.add.at(residual,key,matched[valid]*dynamic[valid])
    speed=np.linalg.norm(v,axis=-1)
    occupied=np.divide(residual,count,out=np.zeros_like(count),where=count>0)
    frame=np.arange(len(d))[:,None,None]
    support=sum(t[3] for t in taps)
    candidate=sum(t[4] for t in taps)>0
    where=np.where(candidate)
    def cap(x):
        return np.nan_to_num(np.minimum(x*.25,1.),nan=0.)
    def vote(f):
        return np.stack([q[where] for q in f],-1)
    depth=spatial=temporal=0.
    for y,x,same,total,front in taps:
        key=frame,y,x
        near=prev[key]
        gap=np.nan_to_num(1.-near/np.maximum(z,1.e-6),nan=0.).clip(0.,1.)
        depth=depth+vote([same,total,front,front*(gap>.03),front*(gap>.125),
                          front*gap,front*gap*gap,front*front])
        spatial=spatial+vote([front*(count[key]>.1),front*cap(occupied[key]),
                              front*(occupied[key]>.5)])
        temporal=temporal+vote([front*np.isfinite(old_flow[key]),front*cap(old_flow[key]),
                                front*(old_flow[key]>.5),front*cap(old_speed[key])])
    local=vote([cap(dynamic),cap(speed)])
    x=np.hstack((depth,local,spatial,temporal)).astype("f")
    if x.shape[1]!=17 or not np.isfinite(x).all():
        raise ValueError("invalid opening features")
    return x,where,support>.5


def data(split):
    for kind,name,d,read in gmbank.timeline(split):
        geo=read()
        eligible=~d["hud"]&~d["cut"][:,None,None]&d["valid"]
        yield kind,name,geo,eligible,d["occluded"]&eligible,d["mixed"]&eligible
    if split=="dev":
        for i,name in enumerate(studio.FAMILIES):
            d=studio.scene(i)
            n,h,w=d["d"].shape
            y,x=np.indices((h,w))
            u,v=x+d["v"][...,0],y+d["v"][...,1]
            ready=(u>=0)&(v>=0)&(u<=w-1)&(v<=h-1)
            prev=previous(d["d"])
            prev[0]=np.nan
            yield "studio",name,(d["d"],d["v"],prev,d["z"]),ready,ready&(d["age"]==1),ready&d["edge"]


def training():
    rng=np.random.default_rng(391)
    bank=[]
    families={}
    for kind,name,geo,eligible,hidden,_ in data("train"):
        x,rows,_=features(geo)
        available=np.flatnonzero(eligible[rows])
        indices=rng.choice(available,min(len(available),4096),replace=False)
        selected=np.column_stack((x[indices],hidden[rows][indices]))
        bank.append(selected)
        families[kind+"/"+name]=dict(n=len(indices),positive=int(selected[:,-1].sum()),
                                      total=len(available),digest=gmbank.digest(selected.tobytes()))
    return torch.from_numpy(np.concatenate(bank)),families


def fit(bank,columns,hidden,steps=1200):
    torch.manual_seed(391)
    gen=torch.Generator().manual_seed(391)
    if hidden:
        net=nn.Sequential(nn.Linear(columns,hidden),nn.ReLU(),nn.Linear(hidden,1))
    else:
        net=nn.Linear(columns,1)
    optim=torch.optim.Adam(net.parameters(),lr=.012 if hidden else .035)
    samples=[]
    for i in range(steps):
        batch=bank[torch.randint(len(bank),(512,),generator=gen)]
        labels=batch[:,-1]
        y=net(batch[:,:columns])[:,0]
        loss=nn.functional.binary_cross_entropy_with_logits(y,labels)
        if not torch.isfinite(loss):
            raise ValueError("opening fit")
        optim.zero_grad()
        loss.backward()
        optim.step()
        if i in (0,99,399,steps-1):
            samples.append(dict(step=i+1,loss=loss.item()))
    weights=nn.utils.parameters_to_vector(net.parameters()).detach().numpy().astype("<f4")
    identity=dict(columns=columns,hidden=hidden,steps=steps,seed=391,loss=samples,
                  weights=weights.tolist(),sha=gmbank.digest(weights.tobytes()))
    return net.eval(),identity


@torch.no_grad()
def evaluate(geo,eligible,hidden,mixed,nets):
    x,where,observed=features(geo)
    moving=np.linalg.norm(geo[1],axis=-1)>.05
    groups=dict(all=eligible,mixed=mixed,interior=eligible&~mixed,
                motion=eligible&moving,static=eligible&~moving)
    estimates={"direct":x[:,2]>.5}
    for name,(net,spec) in nets.items():
        logits=net(torch.from_numpy(x[:,:spec["columns"]]))[:,0]
        if not torch.isfinite(logits).all():
            raise ValueError("nonfinite output")
        estimates[name]=logits.numpy()>0
    out={}
    for name,est in estimates.items():
        positive=np.zeros_like(eligible)
        positive[where]=est
        groups_n={k:visibility.confusion(v,hidden,positive,observed) for k,v in groups.items()}
        out[name]=dict(groups=groups_n,frames=int(eligible.any((1,2)).sum()),
                       missed_unobserved=int((hidden&~observed&~positive).sum()))
    return out


def run():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    bank,sources=training()
    print("train",bank.shape,len(sources),flush=True)
    nets={"linear":fit(bank,17,0),"depth_votes":fit(bank,8,16),
          "current":fit(bank,13,16),"prior":fit(bank,17,16)}
    del bank
    rows={}
    for domain,name,geo,eligible,hidden,mixed in data("dev"):
        key=domain+"/"+name
        if key in sources:
            raise ValueError("family in train and dev")
        rows.setdefault(domain,{})[name]=evaluate(geo,eligible,hidden,mixed,nets)
    summary=openings.summarize(rows)
    for domain,panel in summary.items():
        for name,r in panel.items():
            print(domain,name,{k:round(v["mean"],6) if v else None for k,v in r["balanced"].items()},flush=True)
    source={Path(p).name:sha(p) for p in (__file__,gmnet.__file__,gmbank.__file__,
            visibility.__file__,openings.__file__,studio.__file__)}
    return dict(dev_only=True,train=sources,summary=summary,rows=rows,source=source,
                models={k:r[1] for k,r in nets.items()},torch=str(torch.__version__),numpy=np.__version__)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    base.save(p.parse_args().out,run())
