"""3.00 closed-path CPU stress. JPEGs supply textures only, never targets."""
import argparse, hashlib, importlib.util, json, os, sys
from pathlib import Path
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
from PIL import Image

HERE=Path(__file__).resolve().parent
PIN='3224edde78f2a6c93a7e4d192627598ba4ac7869e733c5069e89cd8f7ffc5054'
SCENES=('faces','geralt','houses','objects','yennefer')
TYPES={'before':'310.9.16_def__before_full.jpg','after':'310.9.16_def_full.jpg'}
ZERO=(0.,0.)
A=(.375,.5)
B=(-.5,.375)
# Excursions of 1 and 2 frames, both starting slots, followed by full rest.
PATH=[ZERO]*6+[A,ZERO,B,A,ZERO,(-.375,-.5),ZERO,(.5,-.375),B,ZERO]+[ZERO]*5
RETURNS=(7,10,12,15)
NAMES=[]

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def load(p,name):
    p=p.resolve()
    sys.path.insert(0,str(p.parent))
    spec=importlib.util.spec_from_file_location(name,p)
    m=importlib.util.module_from_spec(spec)
    sys.modules[name]=m
    spec.loader.exec_module(m)
    return m

def sources(root,smoke,selected):
    meta=root/'sources.json'
    assert digest(meta)==PIN
    files={row['path']:row['sha256'] for row in json.loads(meta.read_bytes())['files']}
    for scene in SCENES[:1] if smoke else SCENES:
        images={}
        for side,f in TYPES.items():
            if side not in (selected,"before"):continue
            rel=f'images/{scene}/{f}'
            path=root/rel
            assert digest(path)==files[rel]
            with Image.open(path) as im:
                assert im.size==(1920,1080) and im.mode=='RGB'
                images[side]=np.asarray(im)
        # Fixed brightness quantiles on the before image only, same coordinates for both sides.
        grid=sorted((int((images['before'][y:y+46,x:x+88]@[1,2,1]).sum()),x,y)
                    for y in range(80,980,56) for x in range(96,1728,96))
        for pct in (27,) if smoke else (27,73):
            _,x,y=grid[round((len(grid)-1)*pct/100)]
            px=images[selected]
            tile=px[y-1:y+47,x-1:x+89].astype(float)/255.
            yield f'{scene}/{pct}/{selected}',tile,dict(x=x,y=y,mean=float(tile[1:-1,1:-1].mean()*255))

def bilinear(a,dx,dy):
    # Current pixel maps to previous-screen position plus the camera displacement.
    if dx==dy==0:return a
    v=q.shift(a,dx)
    p=np.clip(q.R[:,0]+dy,0,q.H-1)
    lo=p.astype(int)
    f=(p-lo)[:,None,None]
    return v[lo]*(1.-f)+v[np.minimum(lo+1,q.H-1)]*f

def sample(tile,position):
    # Always sample the same original padded JPEG crop, never resample the last input.
    dx,dy=position
    x=1+int(np.floor(dx));y=1+int(np.floor(dy))
    fx=dx-(x-1);fy=dy-(y-1)
    def row(j):
        z=tile[j:j+q.H]
        return z[:,x:x+q.W]*(1.-fx)+z[:,x+1:x+1+q.W]*fx
    return row(y)*(1.-fy)+row(y+1)*fy

def step(x,op,slot,state,dx,dy):
    if state is None:
        first=q.model(x,op)
        old=[first-x,q.model(first,op)-first]
    else:
        old=[bilinear(v,dx,dy) for v in state]
    other=old[1-slot]
    a=q.sat(x+other) if slot else q.model(x,op)
    b=q.model(a,op) if slot else q.sat(a+other)
    fresh=b-a if slot else a-x
    stored=old.copy()
    stored[slot]=fresh
    trust=np.ones((q.H,q.W))
    motion=np.broadcast_to((dx,dy),(*trust.shape,2))
    t=(x,a,b,None,slot,other,old[slot],trust,1.-trust,motion)
    for z in t:
        if isinstance(z,np.ndarray):z.flags.writeable=False
    return t,stored

def evaluate(t,check):
    out=batch(t)
    assert isinstance(out,dict) and out
    labels=['V3',*out]
    if not NAMES:NAMES.extend(labels)
    assert NAMES==labels and len(set(labels))==len(labels)
    x,a,b=t[:3]
    if check:
        fake=np.broadcast_to([.037,-.021,.065],x.shape)
        again=batch((*t[:3],fake,*t[4:]))
        assert list(out)==list(again)
        for k in out:np.testing.assert_array_equal(out[k],again[k])
    v3=b+q.boost(x,a,b)
    full=np.stack([v3,*out.values()])
    assert full.shape==(len(labels),*x.shape)
    assert np.isfinite(full).all() and full.min()>=-1.e-10 and full.max()<=1+1.e-10
    return full[:,10:-10,12:-12].copy()

def run(tile,op,phase,check):
    fixed={}
    state=None
    prev=ZERO
    returns=[]
    for i,pos in enumerate(PATH):
        x=sample(tile,pos)
        dx,dy=pos[0]-prev[0],pos[1]-prev[1]
        prev=pos
        slot=(phase+i)%2
        t,state=step(x,op,slot,state,dx,dy)
        if pos!=ZERO:continue  # batch is stateless, stores only the ungraded A/B contributions
        np.testing.assert_array_equal(x,tile[1:-1,1:-1])
        if i<2:continue
        rgb=evaluate(t,check and i in (2,3,7,10))
        if i<6:
            if slot in fixed:np.testing.assert_array_equal(rgb,fixed[slot])
            fixed[slot]=rgb
        elif i in RETURNS:
            assert PATH[i-1]!=ZERO
            returns.append((rgb,fixed[slot]))
        elif i==len(PATH)-1:
            np.testing.assert_array_equal(rgb,fixed[slot])
    assert len(returns)==4
    raw,base=(np.stack(v,axis=1) for v in zip(*returns))
    assert raw.shape==base.shape==(len(NAMES),len(RETURNS),26,64,3)
    def encode(v):
        return np.rint(v.astype(np.float16).astype(float)*255)
    def rms(z):
        return np.sqrt(np.mean(z*z,axis=tuple(range(1,z.ndim))))
    def grad(z):
        l=z@q.L
        return np.sqrt(.5*(rms(np.diff(l,axis=2))**2+rms(np.diff(l,axis=3))**2))
    d=(raw-base)*255.
    d8=encode(raw)-encode(base)
    jump=np.max(abs(d8),axis=-1)
    static=jump[0]==0
    return dict(rgb=rms(d),color=rms(d[...,::2]-d[...,1:2]),gradient=grad(d),
                still_gradient=grad(base*255.),still_color=rms((base[...,::2]-base[...,1:2])*255.),
                rgb8=rms(d8),peak8=jump.max((1,2,3)),
                new1=((jump>=1)&static).sum((1,2,3)),new2=((jump>=2)&static).sum((1,2,3)),
                static_pixels=int(static.sum()))

def main():
    global q,batch
    p=argparse.ArgumentParser()
    p.add_argument('--textures',type=Path,required=True,help='directory with sources.json and images/')
    p.add_argument('--quiet',type=Path,default=HERE.parent/'koruma/quiet/quiet.py')
    p.add_argument('--candidate',type=Path,default=HERE.parent/'eksen/axis.py')
    p.add_argument('--side',choices=('before','after'),default='before')
    p.add_argument('--out',type=Path)
    p.add_argument('--smoke',action='store_true')
    args=p.parse_args()
    if args.smoke and args.side!='before':p.error('The smoke test uses only the before image')
    if args.out is None:args.out=HERE/f'evidence/return_{args.side}.json'
    q=load(args.quiet,'return_quiet')
    batch=load(args.candidate,'return_candidate').batch
    assert (q.W,q.H)==(88,46)
    ramp=np.stack([q.C,q.R,q.C+q.R],axis=-1).astype(float)
    np.testing.assert_array_equal(bilinear(ramp,*A)[q.CORE],ramp[q.CORE]+[A[0],A[1],sum(A)])
    coords={};cases={}
    for name,tile,info in sources(args.textures,args.smoke,args.side):
        coords[name]=info
        for op in q.MODELS:
            for phase in (0,1):
                cases[f'{name}/{op}/{phase}']=run(tile,op,phase,len(coords)==1)
        print(name,info['x'],info['y'],flush=True)
    rows=list(cases.values())
    data={k:np.stack([row[k] for row in rows]) for k in rows[0] if k!='static_pixels'}
    worse={k:(v>v[:,:1]+1.e-12).sum(0) for k,v in data.items() if k not in ('still_gradient','still_color')}
    mean={k:v.mean(0) for k,v in data.items()}
    worst={k:np.max(v-v[:,:1],axis=0) for k,v in data.items() if k in worse}
    counts=dict(streams=len(rows),history_steps=len(rows)*len(PATH),returns=len(rows)*len(RETURNS),
                pixels_per_return=26*64,static_pixels=sum(row['static_pixels'] for row in rows))
    assert counts['streams']==(4 if args.smoke else 40)
    print(NAMES,counts)
    assert counts['static_pixels']<=counts['returns']*counts['pixels_per_return']
    for k,v in worse.items():print(k,np.round(mean[k],6),v)
    if args.smoke:return
    hashes=dict(quiet=digest(args.quiet),candidate=digest(args.candidate),script=digest(Path(__file__)),sources=PIN)
    obj=dict(names=NAMES,side=args.side,hashes=hashes,counts=counts,coords=coords,path=PATH,returns=RETURNS,
             mean=mean,worse=worse,max_excess=worst,cases=cases)
    args.out.parent.mkdir(exist_ok=True,parents=True)
    args.out.write_text(json.dumps(obj,allow_nan=False,default=lambda v:v.tolist())+'\n')
if __name__=='__main__':main()
