"""Development experiment on which radiometric taps to change before P07m."""
import argparse
from pathlib import Path
import numpy as np
import torch
from benefit import base,measure as meter
from identity import sha
import pnet, fit2, scene2, light32
from . import fault,inputs


TAPS=fault.ORDER[4:]
OPPOSITE=[TAPS.index((-x,-y)) for x,y in TAPS]
PATCH=[(x,y) for x in (-6,6,-12,12,-18,18) for y in (-1,0,1,2)]
METHODS=("original","depth","velocity","joint","opposite","opposite_rank","core")


def luma(x):
    return .2126*x[...,:1]+.7152*x[...,1:2]+.0722*x[...,2:3]


def stencil(x,near,q,patch,extra):
    # The frame is never cropped. All gathers above operate on the full image.
    lum=luma(x)
    near=near-x[:,None]
    gradient=near.clip(-.075,.075).sum(1)*2
    local=abs(near).clip(max=.16).sum(1)*1.5
    peak=patch.reshape(-1,6,4,3).min(2).max(1)
    light=luma(q)
    c=(q-light)/(.06+light)
    chroma=c.clip(-.75,.75).sum(1)/8
    magnitude=abs(c).clip(max=.75).sum(1)/8
    tail=((.15-q)*8).clip(0,1).sum(1)/12
    def area(a):
        b=a[:,(np.arange(24)+5)%24]
        cross=abs(np.cross(a,b)).max(-1)
        norm=abs(a).max(-1)+abs(b).max(-1)
        return (cross/(.05+norm)).max(-1,keepdims=True)
    rank=np.maximum(area(q-x[:,None]),area(q/(.12+light)-(x/(.12+lum))[:,None]))
    rank=((rank-.011)*100).clip(0,1)
    gray=(1-80*np.ptp(x,axis=-1,keepdims=True)).clip(0,1)
    purity=(1-40*np.ptp(q[:,:16],axis=-1).sum(1,keepdims=True)).clip(0,1)
    stretch=lambda z:(7*z-1).clip(0,1)
    level=np.minimum(luma(extra[:,:2]).min(1),light[:,0])
    dip=(lum-level).clip(min=0)*gray*stretch(light[:,8]-level)*purity
    dark=(lum-light[:,10]).clip(min=0)*gray*(1-light[:,10]*6).clip(0,1)
    dark*=purity*stretch(luma(extra[:,2])-light[:,10])
    return np.concatenate((x,(x-lum)/(.06+lum),local,gradient,chroma,magnitude,tail,peak,rank,dip,dark),1)


def gather(d,twin,idx):
    x=d["x0" if twin else "x"]
    depth,v,*_=inputs.geometry(d,twin)
    n,h,w,_=x.shape
    k,j,i=[a[:,None] for a in idx]
    def block(offsets):
        dx,dy=np.array(offsets).T
        p=(k,(j+dy).clip(0,h-1),(i+dx).clip(0,w-1))
        moving=abs(v[p]-v[idx][:,None]).max(-1)>1.
        front=depth[p]<.94*depth[idx][:,None]
        return x[p],moving,front
    q,m,f=block(TAPS)
    a,b,c=block(PATCH)
    center=x[idx]
    near=block(fault.ORDER[:4])[0]
    extra=block([(2,0),(4,0),(30,0)])[0]
    masks=dict(original=(m&False,b&False),depth=(f,c),velocity=(m,b),joint=(f&m,b&c))
    for key in METHODS:
        r,p=masks.get(key,masks["joint"])
        replacement=center[:,None]
        if key.startswith("opposite"):
            replacement=np.where(r[:,OPPOSITE,None],replacement,q[:,OPPOSITE])
        changed=stencil(center,near,np.where(r[...,None],replacement,q),
                        np.where(p[...,None],center[:,None],a),extra)
        if key=="original":
            original=changed
        if key=="opposite":
            changed[:,24:]=original[:,24:]
        if key=="core":
            changed[:,12:24]=0
        yield key,changed


@torch.no_grad()
def run():
    torch.set_num_threads(1)
    model=pnet.load(fault.P07)
    paths={"ray":scene2.verify("dev",base.RAY/"dev"),
           "light":light32.verify("dev",base.RAY.parents[1]/"s32-probe/light/data/dev")}
    rng=np.random.default_rng(391)
    result={}
    for domain,files in paths.items():
        table={}
        for i,p in enumerate(files):
            d=fit2.npz(p)
            scene=meter.Scene(d,"fp32")
            direction=scene.old-d["t0"]
            trace=((scene.age==2)&~d["changed"]&
                   (np.max(abs(d["t"]-d["t0"]),-1)<=1e-5)&
                   (np.linalg.norm(direction,axis=-1)>=.02))
            selected=rng.choice(np.flatnonzero(~d["hud"]),2048,replace=False)
            idx=np.unravel_index(np.unique(np.r_[selected,np.flatnonzero(trace)]),trace.shape)
            take=np.isin(np.ravel_multi_index(idx,trace.shape),selected)
            rows={}
            for (key,f),(_,g) in zip(gather(d,False,idx),gather(d,True,idx),strict=True):
                y,y0=[(t[:,:3]+model.parts(torch.from_numpy(t))["delta"].numpy()).clip(0,1)
                      for t in (f,g)]
                parity=None
                if key=="original" and not i:
                    parity=float(abs(y-pnet.infer(model,d["x"])[idx]).max())
                    if parity>5e-5:
                        raise ValueError(("feature reconstruction",domain,parity))
                signed=fault.signed(y,y0,direction[idx])[trace[idx]]
                rows[key]=dict(parity=parity,n=int(take.sum()),traces=len(signed),
                               mae=float(abs(y-d["t"][idx])[take].mean()),
                               forward2=float(signed.clip(min=0).mean()),
                               reverse2=float((-signed).clip(min=0).mean()))
            table[p.stem]=rows
        result[domain]=table
        for key in METHODS:
            print(domain,key,*[float(np.mean([v[key][k] for v in table.values()]))
                               for k in ("mae","forward2","reverse2")],flush=True)
    return dict(model=sha(fault.P07),source=sha(__file__),dev_only=True,rows=result,
                files={p.stem:sha(p) for q in paths.values() for p in q})


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    base.save(p.parse_args().out,run())
