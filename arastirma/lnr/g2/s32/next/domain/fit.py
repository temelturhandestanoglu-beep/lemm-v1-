"""Meter rehearsal on synthetic faceted scenes. Reads training partitions only."""
from pathlib import Path
import sys
import numpy as np
import torch
import torch.nn.functional as F
import radiance as r
from identity import sha,digest,atomic
from chroma import fit as legacy
from game.proof import codes,floats

PARENTS={"r31":("r17",legacy.PIN),"r32":("r25","0b1028c40fa21d64fa757e609e3bc85ff3cdd0181e82f1ea9111b98374f5567d")}
STEPS=2400


def synth(seed):
    rng=np.random.default_rng(seed)
    u=rng.uniform
    y,x=np.mgrid[-1:1:32j,-1:1:32j]
    # Tilted pinhole coordinates, floor and wall texture repeats, sky graticule.
    a=u(-.32,.32)
    h=u(-.72,.72)
    d=np.maximum(y+a*x-h,.012)
    z=1/d
    tx=(x*z+u(0,3))*u(1,6)
    ty=z*u(1,5)+u(0,5)
    p=rng.random((8,3))**u(.7,3.4)
    p/=np.maximum(.01,p.max(1,keepdims=True))
    p*=u(.28,1,(8,1))
    p[0]=u(.12,.97)
    p[1]=p[0]*u(.25,.98)
    floor=p[((np.floor(tx)+np.floor(ty)).astype(int)%2)+rng.choice([0,0,2,4])]
    floor*=np.where((tx%1<.08)|(ty%1<.08),.2,1)[...,None]
    floor*=np.maximum(.25,1-.06*z[...,None])
    sky=(p[6]*((1-y[...,None])*.28+.17)+p[7]*.23)
    sky=np.where(((x*5%1<.08)|(y*6%1<.08))[...,None],p[3],sky)
    if rng.random()<.32:sky*=0
    rgb=np.where((y+a*x>h)[...,None],floor,sky)
    for _ in range(rng.integers(1,6)):
        cx,cy=u(-1,1,2)
        q=(x-cx)/u(.08,.86)
        v=(y-cy+q*u(-.13,.13))/u(.12,.86)
        area=(abs(q)<1)&(abs(v)<1)
        face=p[rng.integers(2,8)]*(.84+.14*q[...,None])
        face*=np.where(((q*4)%1<.07)|((v*6)%1<.07),.54,1)[...,None]
        if rng.random()<.18:face*=0
        rgb[area]=face[area]
    return np.clip(rgb*u(.45,1.72),0,1).astype('f')


def gather():
    old=[d[...,:3].contiguous() for d in legacy.gather()]
    a=np.stack([synth(i+391000) for i in range(768)])
    # Also model lighting arithmetic performed before sRGB decoding.
    b=floats((a*255+.5).astype('u1'))
    return old+[torch.from_numpy(np.concatenate((a,floats(codes(a)),b)).reshape(-1,1024,3))]


def train(name,data,root):
    parent,pin=PARENTS[name]
    path=r.HERE/"models"/(parent+".lnr")
    if sha(path)!=pin:raise ValueError("parent")
    out=root/name
    out.mkdir(parents=True,exist_ok=False)
    model=r.load(path)
    before=legacy.frozen(model)
    model.requires_grad_(False)
    model.measure.requires_grad_(True)
    torch.manual_seed(391)
    opt=torch.optim.Adam(model.measure.parameters(),lr=.011)
    target=(torch.arange(48)<18).float()
    rows=torch.arange(48)[:,None]
    cfg=dict(name=name,parent=pin,train=[digest(g.numpy().tobytes()) for g in data],
        seed=391,steps=STEPS,lr=.011,script=sha(__file__),legacy=sha(legacy.__file__),
        experts=before,domain_batch=[18,8,6,16],pixels=384)
    order,curve=[],[]
    for i in range(1,STEPS+1):
        if i==1901:opt.param_groups[0]["lr"]=.00275
        frames=[torch.randint(len(g),(n,)) for g,n in zip(data,cfg["domain_batch"])]
        ix=torch.randint(1024,(48,384))
        order.append(digest(torch.cat(frames).numpy().tobytes()+ix.numpy().tobytes()))
        draw=torch.cat([g[f] for g,f in zip(data,frames)])[rows,ix]
        opt.zero_grad()
        z=model.measure(draw).flatten()
        loss=F.binary_cross_entropy_with_logits(z/.37,target)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.measure.parameters(),1.,error_if_nonfinite=True)
        opt.step()
        with torch.no_grad():
            for p in model.measure.parameters():p.clamp_(-7.95,7.95)
        if i==1 or i%100==0:
            curve.append(dict(step=i,loss=loss.item()))
        if i%600==0:
            print(name,curve[-1],flush=True)
            torch.save(dict(config=cfg,meter=model.measure.state_dict(),opt=opt.state_dict(),step=i,
                order=order,torch=torch.get_rng_state(),curve=curve),out/"next.pt")
            (out/"next.pt").replace(out/"last.pt")
    buf=r.encode(model)
    dst=out/"model.lnr"
    dst.write_bytes(buf)
    loaded=r.load(dst)
    if sha(dst)==pin or before!=legacy.frozen(loaded) or r.encode(loaded)!=buf:
        raise ValueError("not meter-only training")
    result=dict(config=cfg,sha=sha(dst),order=digest("".join(order).encode()),
                checkpoint=sha(out/"last.pt"),curve=curve)
    atomic(out/"result.json",result)
    print(name,result["sha"],result["order"][:12],flush=True)
    return result


def fit(root):
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    data=gather()
    rows=[train(k,data,root) for k in PARENTS]
    if rows[0]["order"]!=rows[1]["order"]:raise ValueError("unmatched sample order")


if __name__=="__main__":fit(Path(sys.argv[1]))
