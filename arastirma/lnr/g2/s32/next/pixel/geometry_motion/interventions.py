"""One-factor changes on identical, live X and geometry. Development only."""
import hashlib
from pathlib import Path
import numpy as np
import torch
from game.proof import codes,floats
import gmnet as g

def pilot(folder,frame,paths):
    folder=Path(folder)
    def read(k,t):
        return np.fromfile(folder/(str(frame)+k),t).reshape(180,320,4)[::-1].copy()
    x=floats(read('X.rgba','u1')[...,:3])
    data=read('.now','<f4')
    prev=read('.prev','<f4')[...,0]
    d=data[...,0]
    v=np.where(data[...,3:]>0,data[...,1:3],np.nan)
    z=data[...,3]
    f=g.features(x[None])
    def change(y,mask):
        return dict(n=int(mask.sum()),mean=float(abs(y-x)[mask].mean()),
                    codes=int(((codes(y)!=codes(x)).any(-1)&mask).sum()))
    def pair(a,b):return float(abs(a-b).mean())
    @torch.no_grad()
    def trial(p):
        m=g.load(p)
        y=g.infer(m,x,d,v,prev,z)
        geometry=g.geo(x[None],d[None],v[None],prev[None],z[None],m.radius,m.flags)
        stages={}
        for kind in ('base','near','far','support','velocity','depth','rank'):
            fields=f.clone()
            u=geometry.clone()
            if kind=='far':fields[...,12:24]=0
            if kind=='near':fields[...,6:12]=0
            if kind=='rank':fields[...,24:]=0
            if kind=='velocity':
                u[...,4:7]=0
                u[...,8:11]=0
            if kind=='depth':
                u[...,:4]=0
                u[...,7]=0
                u[...,9:12]=0
            if kind=='support':u[...,9:11]=0
            actual=floats(codes((x+m.delta(fields,u)[0].numpy()).clip(0,1)))
            if kind=='base' and not np.array_equal(actual,floats(codes(y))):raise ValueError('non-matching replay')
            stages[kind]=dict(full=change(actual,np.ones_like(d,bool)),valid=change(actual,d>0),
                              missing=change(actual,d<=0),effect=pair(actual,floats(codes(y))))
        return dict(model=g.sha(p),stages=stages)
    return dict(frame=frame,signal='sRGB8',x=hashlib.sha256(x.tobytes()).hexdigest(),
                rows={p.parent.name:trial(p) for p in paths},quality_reference=False)
