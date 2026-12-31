"""Observable input and output differences, never a quality score."""
import json
from pathlib import Path
import numpy as np
import torch
from game import proof
import gmnet

ROOT=Path(__file__).resolve().parent.parent
MODEL=ROOT/'models/D16.lnr'
PIN='9a419b340f7427f0193d4a16d090f858def5fd0f554c892a633baa40a8e413eb'
H,W=32,40
Y,X=np.mgrid[:H,:W]
U,T=X-(W-1)/2,Y-(H-1)/2
CORE=(abs(U)<11)&(abs(T)<8)
SEAM=CORE&(abs(U)<2)
COLS=('x','d','v','prev','z')


def cards(split=False,tint=False,speed=0,opposed=False,scale=1.,fov=75,
          camera=0.,shadow=None,missing=None):
    # Geometry is never inferred from image gradients. Two vertical half-planes
    # have the same projected seam, including under changes of focal length.
    a=np.abs(U)
    x=np.stack([.38+.19*np.sin(a*1.7+.5*T),.43+.18*np.cos(a*.93-T*1.6),
                .32+.17*np.cos(1.35*a+T)],-1)
    if tint:
        x[U>0]*=[.32,.77,1.53]
    if shadow is not None:
        x[U<shadow]*=.42
    d=np.where((U>0)&split,11.,6.)
    # Current camera is at the origin. A lateral camera shift is used only on
    # the single continuous wall. Vertical translation leaves the seam fixed.
    if split and camera:
        raise ValueError('ambiguous seam')
    f=W/(2*np.tan(np.deg2rad(75)/2))
    old=W/(2*np.tan(np.deg2rad(fov)/2))
    qx=old*(U*d/f-camera)/d
    qy=old*(T*d/f-np.where((U>0)&opposed,-speed,speed)*d/f)/d
    v=np.stack([qx-U,qy-T],-1)
    v[np.abs(v)<1e-12]=0
    d*=scale
    prev,z=d.copy(),d.copy()
    if missing=='v':
        v[:]=np.nan
        z[:]=np.nan
    if missing=='prev':
        prev[:]=np.nan
    return tuple(i.astype('f') for i in (x,d,v,prev,z))


def charts():
    twins=dict(flat=cards(),step=cards(split=True),tint=cards(tint=True),
               both=cards(split=True,tint=True))
    both=dict(split=True,tint=True)
    twins.update(zero_unknown=cards(**both,missing='v'),prev_unknown=cards(**both,missing='prev'),
                 same=cards(**both,speed=2),opposed=cards(**both,speed=2,opposed=True),
                 sheet=cards(tint=True,speed=2),opposed_flat=cards(tint=True,speed=2,opposed=True))
    for speed in (.125,1,4,8):
        twins['speed'+str(speed)]=cards(**both,speed=speed,opposed=True)
    for k in (.01,100):
        twins['scale'+str(k)]=cards(**both,speed=2,opposed=True,scale=k)
    # A nearer prior surface just outside the relative test. This deliberately
    # perturbs the old depth and is never treated as a correctly tracked pair.
    for k in (1,.01):
        perturbed=list(cards(**both,scale=k))
        perturbed[3]*=1-.0076
        twins['near'+str(k)]=tuple(perturbed)
    for a in (52,105):
        twins['fov'+str(a)]=cards(**both,fov=a)
    twins['pan']=cards(camera=.24)
    twins['shadow_before']=cards(shadow=-3)
    twins['shadow_now']=cards(shadow=3)
    # Deliberately incorrect control. Attach the shadow's speed to the wall.
    wrong=list(cards(shadow=3))
    wrong[2][...,0]=-6
    twins['shadow_flow']=tuple(wrong)
    return twins


PAIRS=(('flat','step'),('flat','tint'),('tint','both'),('step','both'),
       ('both','zero_unknown'),('both','prev_unknown'),('prev_unknown','zero_unknown'),
       ('both','same'),('sheet','same'),('sheet','opposed_flat'),('same','opposed'),
       ('both','speed0.125'),('speed0.125','speed1'),('speed1','opposed'),
       ('opposed','speed4'),('speed4','speed8'),('opposed','scale0.01'),
       ('opposed','scale100'),('near1','near0.01'),('both','fov52'),('both','fov105'),('flat','pan'),
       ('shadow_before','shadow_now'),('shadow_now','shadow_flow'))


def differences(a,b):
    return [name for name,p,q in zip(COLS,a,b,strict=True)
            if not np.array_equal(p,q,equal_nan=True)]


def count(a,b,x,y,mask):
    m,n=x[a][mask],x[b][mask]
    p,q=y[a][mask],y[b][mask]
    change=abs(p-q)
    residual=abs((p-m)-(q-n))
    return dict(n=len(m),x=float(abs(m-n).mean()),y=float(change.mean()),
                peak=float(change.max()),correction=float(residual.mean()),
                pixels=int((change.max(-1)>1e-6).sum()),
                correction_pixels=int((residual.max(-1)>1e-6).sum()),
                code_pixels=int((proof.codes(p)!=proof.codes(q)).any(-1).sum()))


def saturation(model):
    # Isolate a uniform vertical vector. Never estimate runtime or image
    # scores from this narrow geometry-only strip.
    rows=[]
    for h in (32,1080,1440):
        limit=1/min(.25,45/h)
        v=np.zeros((3,h,1,2),'f')
        v[...,1]=np.array([limit-.125,limit,limit*2],'f')[:,None,None]
        x=np.zeros((3,h,1,3),'f')
        d=np.full((3,h,1),6.,'f')
        u=gmnet.geo(x,d,v,d,d,model.radius,model.flags).numpy()
        inside=u[:,h//2-1:h//2+1,0]
        if not (inside[...,8:10]==1).all():
            raise ValueError('invalid or hidden motion')
        rows.append(dict(height=h,px_per_frame=limit,vertical=inside[:,0,5].tolist(),
                         equal_after=bool(np.array_equal(inside[1],inside[2])),
                         equal_before=bool(np.array_equal(inside[0],inside[1]))))
    return rows


def run(path=MODEL):
    torch.set_num_threads(1)
    if gmnet.sha(path)!=PIN:
        raise ValueError('expected D16')
    m=gmnet.load(path)
    cases=charts()
    raw,d,v,prev,z=[np.stack(items) for items in zip(*cases.values(),strict=True)]
    representation=gmnet.geo(raw,d,v,prev,z,m.radius,m.flags).numpy()
    if not (representation[...,8][:,CORE][[i for i,k in enumerate(cases) if k!='zero_unknown']]==1).all():
        raise ValueError('measurement centre out of bounds')
    byname=dict(zip(cases,representation,strict=True))
    table={}
    for a,b in PAIRS:
        diff=abs(byname[a][CORE]-byname[b][CORE])
        table[a+'-'+b]=dict(observed=differences(cases[a],cases[b]),
                             changed_geo=np.nonzero((diff>1e-6).any(0))[0].tolist())
    for signal in ('fp32','srgb8'):
        convert=(lambda t:t) if signal=='fp32' else (lambda t:proof.floats(proof.codes(t)))
        x=convert(raw)
        y=convert(gmnet.infer(m,x,d,v,prev,z))
        if not np.isfinite(y).all():
            raise ValueError('nonfinite output')
        source=dict(zip(cases,x,strict=True))
        result=dict(zip(cases,y,strict=True))
        for a,b in PAIRS:
            table[a+'-'+b][signal]={k:count(a,b,source,result,mask)
                                      for k,mask in (('core',CORE),('seam',SEAM))}
    if gmnet.sha(path)!=PIN:
        raise ValueError('changed weights')
    return dict(dev=True,accepted=False,model=PIN,source=gmnet.sha(__file__),gmnet=gmnet.sha(gmnet.__file__),
                width=W,height=H,charts=len(cases),saturation=saturation(m),pairs=table)


if __name__=='__main__':
    print(json.dumps(run(),allow_nan=False,indent=1))
