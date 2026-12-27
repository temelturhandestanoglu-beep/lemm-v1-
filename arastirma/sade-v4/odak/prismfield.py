"""Prismfield. Bağımsız sentetik RGB girdileri ve tam üç ardışık dönüşüm."""
import hashlib
import json
import os
from pathlib import Path
import sys

sys.dont_write_bytecode=True
for key in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","BLIS_NUM_THREADS"):
    os.environ[key]="1"
if hasattr(os,"sched_getaffinity"):
    os.sched_setaffinity(0,{min(os.sched_getaffinity(0))})
import numpy as np

ROOT=Path(__file__).resolve().parent
OUT=ROOT/"evidence/prismfield.json"
ROOTS={"hermite":44317000,"mixed":70948000,"turn":82513000,"spatial":96724000}
RANGES={"dark":(.012,.19),"middle":(.13,.87),"bright":(.74,.988)}
TEXTURES=("flat","high")
SIZE=64
MARGIN=4
REPEATS=3
LEVELS=8


def specs():
    for family,base in ROOTS.items():
        for i in range(LEVELS):
            for j,light in enumerate(RANGES):
                for k,pattern in enumerate(TEXTURES):
                    yield dict(key=f"{family}/{i}/{light}/{pattern}",family=family,
                               transform=base+i,image=base+1000+16*i+2*j+k,
                               light=light,pattern=pattern)


def generator(seed):
    return np.random.Generator(np.random.PCG64(seed))


def image(spec):
    rng=generator(spec["image"])
    lo,hi=RANGES[spec["light"]]
    shape=(SIZE,SIZE,3)
    level=rng.uniform(-.92,.92,(1,1,3))
    if spec["pattern"]=="flat":
        signal=np.broadcast_to(level,shape)
    else:
        assert spec["pattern"]=="high"
        y,x=np.indices((SIZE,SIZE),dtype=float)
        y,x=y[...,None],x[...,None]
        a,b=rng.integers(14,29,2)
        m,n=rng.integers(-9,10,2)
        phase=rng.uniform(-np.pi,np.pi,3)
        slow=np.cos((2.*np.pi/SIZE)*(2.*x+3.*y)+phase[0])
        wave=np.sin((2.*np.pi/SIZE)*(a*x+n*y)+phase[1])
        crossing=np.cos((2.*np.pi/SIZE)*(m*x+b*y)+phase[2])
        uv=rng.integers(12,27,(2,1,1,3))*rng.choice([-1,1],(2,1,1,3))
        hue=np.sin((2.*np.pi/SIZE)*(uv[0]*x+uv[1]*y)+rng.uniform(-np.pi,np.pi,(1,1,3)))
        signal=level+.93*wave+.77*crossing+.58*hue+.30*slow
    z=lo+(hi-lo)*(.5+.5*np.tanh(signal))
    assert z.dtype==np.float64 and z.shape==shape and (z>lo).all() and (z<hi).all()
    return z


def slopes(x,params):
    a,b,c,d=params
    left=2.*np.roll(x,1,axis=-1)-1.
    right=2.*np.roll(x,-1,axis=-1)-1.
    distance=(left-right)**2
    return (1.+.4*np.tanh(a+b*left+c*right+d*distance),
            1.+.4*np.tanh(-b+a*right-d*left-c*distance))


def hermite(x,params):
    m0,m1=slopes(x,params)
    return x+x*(1.-x)*((m0-1.)*(1.-x)-(m1-1.)*x)


def contrast(x,matrix,offset,coupling,gain):
    u=2.*x-1.
    v=np.roll(u,1,axis=-1)*np.roll(u,-1,axis=-1)
    return u@matrix.T+offset+coupling*v+gain*(u-u.mean(-1,keepdims=True))


def bounded(x,amount,z):
    return x+amount*x*(1.-x)*np.tanh(z)


def rotate(x,theta,gain,phase):
    level=x.mean(-1,keepdims=True)
    u=x-level
    v=(np.roll(u,1,axis=-1)-np.roll(u,-1,axis=-1))/np.sqrt(3.)
    energy=(u*u).sum(-1,keepdims=True)
    angle=theta*(1.+.34*np.sin(np.pi*level+phase)+.18*np.tanh(4.*energy))
    chroma=(np.cos(angle)*u+np.sin(angle)*v)*(1.+gain*np.cos(np.pi*level))
    z=2.*(level+chroma)-1.
    scale=(1.+(z**32).sum(-1,keepdims=True))**(-1./32.)
    return .5+.5*z*scale


def derivatives(x):
    y=np.pad(x,((1,1),(1,1),(0,0)),mode="reflect")
    above,below,left,right=y[:-2,1:-1],y[2:,1:-1],y[1:-1,:-2],y[1:-1,2:]
    return .5*(right-left),.5*(below-above),.25*(left+right+above+below)-x


def transform(family,seed):
    rng=generator(seed)
    if family=="hermite":
        params=rng.uniform(-1.3,1.3,(4,3))
        return lambda x:hermite(x,params)
    if family=="turn":
        angle=(1. if seed%2 else -1.)*rng.uniform(.08,.38)
        gain=rng.uniform(-.20,.20)
        phase=rng.uniform(-np.pi,np.pi)
        return lambda x:rotate(x,angle,gain,phase)
    matrix=rng.uniform(-.8,.8,(3,3))+np.eye(3)*rng.uniform(-.8,.8)
    params=(matrix,rng.uniform(-.45,.45,3),rng.uniform(-1.,1.,3),rng.uniform(-1.4,1.4))
    amount=rng.uniform(.19,.53)
    if family=="mixed":
        return lambda x:bounded(x,amount,contrast(x,*params))
    if family!="spatial":
        raise KeyError(family)
    direction=rng.uniform(-np.pi,np.pi)
    strength=rng.uniform(2.4,5.)*(1. if seed%2 else -1.)
    cross=rng.uniform(-3.,3.,3)
    def local(x):
        gx,gy,lap=derivatives(x)
        directional=np.cos(direction)*gx+np.sin(direction)*gy
        v=strength*lap+1.9*directional+cross*gx*gy
        return bounded(x,amount,v+.24*contrast(x,*params))
    return local


def iterate(x,operation):
    series=[x]
    x.flags.writeable=False
    for _ in range(REPEATS):
        y=operation(series[-1])
        assert y.shape==x.shape and y.dtype==np.float64
        assert np.isfinite(y).all() and np.all((0.<=y)&(y<=1.))
        y.flags.writeable=False
        series.append(y)
    return tuple(series)


def cases():
    for spec in specs():
        x=image(spec)
        f=transform(spec["family"],spec["transform"])
        yield (spec["key"],*iterate(x,f))


def sha(buf):
    return hashlib.sha256(buf).hexdigest()


def fingerprint(y):
    values=np.rint(y*65535.).astype("<u2")
    return dict(fp64=sha(y.astype("<f8",copy=False).tobytes(order="C")),fixed16=sha(values.tobytes(order="C")))


def build():
    inputs={k:sha((ROOT/k).read_bytes())for k in ("prismfield.py","test_prismfield.py","PRISMFIELD.md")}
    records=[]
    for spec,(key,x,p,q,target) in zip(specs(),cases(),strict=True):
        assert key==spec["key"]
        records.append(dict(**spec,frames={k:fingerprint(v)for k,v in
                            zip(("X","P","Q","R"),(x,p,q,target),strict=True)}))
    return dict(pins=inputs,size=SIZE,margin=MARGIN,repeats=REPEATS,rng="PCG64",numpy=np.__version__,cases=records)


def verify(data):
    assert data==build()


if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    if sys.argv[1:]==["--write"]:
        OUT.write_text(json.dumps(build(),indent=1,allow_nan=False)+"\n")
    elif len(sys.argv)==1:verify(json.loads(OUT.read_text()))
    else:raise SystemExit("Yeni kayıt için --write")
    print("Prismfield girdi özetleri doğrulandı.")
