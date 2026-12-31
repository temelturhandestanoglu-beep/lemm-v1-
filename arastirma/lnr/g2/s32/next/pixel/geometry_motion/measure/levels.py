"""Development-only differential diagnosis of the first sRGB8 rank error."""
import argparse
from pathlib import Path
import numpy as np
import torch
import pnet, contextnet
from benefit import base
from geometry import evaluate as g
from identity import sha
from . import fault, borders


def charts():
    """New analytic foregrounds. One geometry per family; no old chart coordinates."""
    j,i = np.indices((37,73),dtype="f")
    offset = np.array([0.,.125,.25,.5,.75,1.,2.,0.])
    y = j-18
    x = i[None]-36-offset[:,None,None]
    patterns = (
        ("droplet",lambda x,y: np.hypot(x,y*1.6)+.21*y<13.),
        ("cusp",lambda x,y: abs(x-np.sqrt(abs(y))*4)<1.2),
        ("spring",lambda x,y: abs(y-7*np.sin(.36*x))<.9),
        ("mortar",lambda x,y: (y%9<1.5)|((x+(y//9)*8)%16<1.5)),
        ("dice",lambda x,y: np.hypot((x%10)-5,(y%10)-5)<1.9),
        ("star",lambda x,y: np.hypot(x,y)<12.+3.*np.cos(7*np.arctan2(x,y))),
        ("grating",lambda x,y: np.sin(x*.63+y*.31)>.85),
        ("rails",lambda x,y: abs(abs(x)-2.-.018*y*y)<1.))
    colors=np.random.default_rng(50171)
    for name,shape in patterns:
        q=sum(shape(x+dx,y+dy).astype("f") for dx in (-.375,-.125,.125,.375)
              for dy in (-.375,-.125,.125,.375))/16
        a,b=colors.uniform(.005,.10,3).astype("f"),colors.uniform(.62,.98,3).astype("f")
        yield name,(a+q[...,None]*(b-a)).astype("f"),a,b


@torch.no_grad()
def probe(net,linear,a,b):
    rows = {}
    for mode in g.SIGNALS:
        x = g.transfer(linear,mode)
        z = pnet.r.tensor(x)
        f = pnet.features(z).permute(0,2,3,1)
        raw = contextnet.stencil(z,9)[:,24]
        lifted = contextnet.stencil(z/(.12+pnet.r.luma(z)),9)[:,24]
        if not torch.equal(f[...,24],torch.maximum(raw,lifted)):
            raise ValueError("rank")
        stages = {}
        # Bound for the unlifted chart. For RGB values quantized on a rank-1
        # segment each component error <= max half code. For u=a+e, v=b+h,
        # a×b=0, |u×v|_inf <= 2*eps*(|u|_inf+|v|_inf+eps), eps=max code.
        # This bound does not apply after lifting chromaticity.
        epsilon = float(np.diff(g.floats(np.arange(256))).max())
        bound = 2*epsilon
        for label in ("normal","raw_only","raw_bound","disable_support"):
            w = f.clone()
            if label=="raw_only":
                w[...,24] = raw
            if label=="raw_bound":
                w[...,24] = ((raw-(bound-.011)*100)/(1-(bound-.011)*100)).clamp(0,1)
            if label=="disable_support":
                w[...,24] = 0
            out = x+net.parts(w)["delta"].numpy()
            y = g.transfer(out.clip(0,1),mode)
            e = g.lines(g.s.project(x,a,b),g.s.project(y,a,b))
            changed = (x!=y).any(-1)
            stages[label]=dict(changed=int(changed.sum()),lost=e["lost"],extra=e["extra"],
                               split=e["split"],vanished=e["vanished"],displacement=e["position"]["peak"],
                               max_rgb=float(abs(x-y).max()),first=borders.first_change(x,y,a,b))
        rows[mode]=dict(stages=stages,unlifted_max=float(raw.max()),lifted_max=float(lifted.max()),
                        max_code=epsilon,angular_bound=bound)
    return rows


def run():
    torch.set_num_threads(1)
    net = pnet.load(fault.P07)
    results = {k:probe(net,x,a,b) for k,x,a,b in charts()}
    opened = {name+"_"+kind:probe(net,*g.pattern(name,kind)[:3])
              for name,kind in (("hair","near"),("reticle","far"),("fence","far"))}
    return dict(source=sha(__file__),model=sha(fault.P07),regression_only=True,dev=results,opened=opened)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("out",type=Path)
    args=p.parse_args()
    report=run()
    for k,rows in {**report["dev"],**report["opened"]}.items():
        v=rows["srgb8"]
        print(k,v["unlifted_max"],v["lifted_max"],[a["changed"] for a in v["stages"].values()])
    base.save(args.out,report)
