"""Independent temporal stress. CPU colour samples only. No GPU, image output or network."""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
import sys, argparse, importlib.util, hashlib, json, math
import numpy as np

H,W,T=59,101,24
Y,X=np.indices((H,W)); CORE=(Y>=9)&(Y<H-9)&(X>=9)&(X<W-9)
PATCH=(X>=29)&(X<72)&(Y>=16)&(Y<43)
INTERIOR=(X>=34)&(X<67)&(Y>=21)&(Y<38)
MATERIALS=('ripple','enamel')
OPERATORS=('gamma','film')
SPEED={'fixed':(0.,0.),'integer':(1.,-1.),'subpixel':(.4375,.3125)}
MASKS={'point':CORE&((X-17)%17==0)&((Y-16)%13==0),
       'strip':CORE&(np.abs(X-49-(Y-29)//3)<=1),'patch':PATCH}
assert INTERIOR.sum()==561 and PATCH.sum()==1161
sat=lambda x:np.clip(x,0.,1.)

def grow(v):
    p=np.pad(v,1,mode='constant')
    return np.logical_or.reduce([p[j:j+H,i:i+W] for j in range(3) for i in range(3)])
def material(name,dx,dy):
    x=X+dx;y=Y+dy
    r=np.sin(.177*x+.215*y)
    film=np.cos(.123*x-.272*y)
    ring=np.tanh(4*np.sin(.011*x*y+.02*y))
    v=np.stack([.49+.16*r+.11*ring,.41+.22*film-.05*ring,.42+.19*r*film+.08*ring],axis=-1)
    if name=='enamel':
        v[(x>=24)&(x<78)&(y>=11)&(y<48)]=[.67,.31,.22]
    return v
def stale_source(m):
    if m=='enamel':return np.broadcast_to([.19,.75,.71],(H,W,3)).copy()
    return material('ripple',17.3125,-9.625)[:,:,[1,2,0]]
def f(x,op):
    if op=='gamma':
        return sat(x+.079*np.tanh(3.4*(x-.46))+.032*(x[:,:,[2,0,1]]-x))
    m=(x@[.26,.65,.09])[...,None]
    return sat(x+x*(1-x)*(.26*np.sin(6.5*m-1.5)+.44*(x[:,:,[1,2,0]]-.5)+[.08,-.03,.04]))
def edits(x,op):
    a=f(x,op); b=f(a,op)
    return [a-x,b-a],f(b,op)
def reproj(v,dx,dy):
    if dx==dy==0:return v
    x=np.clip(X+dx,0,W-1);y=np.clip(Y+dy,0,H-1)
    i=x.astype(int);j=y.astype(int)
    if float(dx).is_integer() and float(dy).is_integer():return v[j,i]
    hi=np.minimum(i+1,W-1);hj=np.minimum(j+1,H-1)
    a=(x-i)[...,None];b=(y-j)[...,None]
    return (1-b)*((1-a)*v[j,i]+a*v[j,hi])+b*((1-a)*v[hj,i]+a*v[hj,hi])
def pair(x,op,slot,other):
    if slot==0:
        a=f(x,op);b=sat(a+other)
    else:
        a=sat(x+other);b=f(a,op)
    return a,b
def outputs(x,op,slot,other,own,t,g,mv,funcs,q):
    a,b=pair(x,op,slot,other)
    u=q.boost(x,a,b)
    args=(x,a,b,u,slot,other,own,t,g,mv)
    for z in args:
        if isinstance(z,np.ndarray):z.flags.writeable=False
    vals={'v3':b+u}
    for name,fn in funcs.items():
        v=np.asarray(fn(*args))
        if v.shape!=x.shape or not np.isfinite(v).all() or v.min() < -1e-7 or v.max()>1+1e-7:raise ValueError(name)
        vals[name]=v
    return vals,(a-x if slot==0 else b-a)
def rms(v):return float(np.sqrt(np.mean(v*v))*255.)
def rgberr(delta,mask):
    z=delta[mask]
    return dict(rgb=rms(z),color=rms(z[:,[0,2]]-z[:,1:2]),
                area_gt2=float(100*np.mean(np.max(abs(z),axis=1)>2./255.)),
                peak=float(abs(z).max()*255))
def snapshots(funcs,q):
    out=[]
    for mat in MATERIALS:
        x=material(mat,0.,0.)
        for op in OPERATORS:
            raw,_=edits(x,op); foreign,_=edits(stale_source(mat),op)
            for shape,m in MASKS.items():
                halo=grow(m)&CORE&~m
                far=CORE&~grow(grow(grow(m)))
                assert halo.any() and far.any()
                for state in (('hidden','marked','rim') if shape=='patch' else ('hidden','marked')):
                    flag={'hidden':np.zeros_like(m),'marked':m,'rim':m&grow(~m)}[state]
                    trust=np.where(flag,0.,1.); age=1.-trust
                    mv=np.zeros((H,W,2))
                    for slot in (0,1):
                        baseline,_=outputs(x,op,slot,raw[1-slot],raw[slot],trust,age,mv,funcs,q)
                        for amount in (.2,.65,1.):
                            other=np.where(m[...,None],raw[1-slot]+amount*(foreign[1-slot]-raw[1-slot]),raw[1-slot])
                            faulty,_=outputs(x,op,slot,other,raw[slot],trust,age,mv,funcs,q)
                            measures={}
                            for name,v in faulty.items():
                                diff=v-baseline[name]
                                d=rgberr(diff,m)
                                d['halo']=rms(diff[halo])
                                d['far_peak']=float(255*np.max(abs(diff[far])))
                                if shape=='patch':
                                    d['inside']=rms(diff[INTERIOR])
                                    d['inside_area']=float(np.mean(np.max(abs(diff[INTERIOR]),axis=-1)>2./255.)*100.)
                                measures[name]=d
                            assert measures['v3']['far_peak']==0 and measures['v3']['halo']==0
                            out.append(dict(material=mat,op=op,shape=shape,state=state,
                                  slot=slot,fault='B' if not slot else 'A',amount=amount,metrics=measures))
    return out

class Acc:
    def __init__(self):
        self.d={}
    def put(self,n,x):
        total,count=self.d.get(n,(0.,0))
        self.d[n]=(total+float(np.sum(x*x)),count+x.size)
    def result(self):
        return {n:math.sqrt(t/c)*255 for n,(t,c) in self.d.items()}

def position(t):
    return min(6,t)-min(6,max(0,t-12))
def motion(mat,op,path,funcs,q):
    flows=SPEED[path]; wrong,_=edits(stale_source(mat),op)
    initial=material(mat,0.,0.);p0,_=edits(initial,op)
    slots=[p0,p0]
    acc={n:Acc() for n in ('v3',*funcs)};prev={}
    trust=np.ones((H,W));age=np.zeros((H,W))
    for t in range(T):
        pos=position(t);step=pos-position(t-1) if t else 0
        dx,dy=[v*step for v in flows]
        x=material(mat,*(v*pos for v in flows))
        if t and path=='integer':
            np.testing.assert_allclose(x[CORE],reproj(lastx,dx,dy)[CORE],rtol=0.,atol=1e-13)
        lastx=x
        _,target=edits(x,op)
        mv=np.broadcast_to([dx,dy],(H,W,2))
        pair_errors={}
        for phase in (0,1):
            slot=(phase+t)%2
            old=[reproj(v,dx,dy) for v in slots[phase]]
            other=old[1-slot]
            clean,fresh=outputs(x,op,slot,other,old[slot],trust,age,mv,funcs,q)
            active=slot==0 and 5<=t<=19
            if active:
                damaged=np.where(PATCH[...,None],.35*other+.65*wrong[1],other)
                bad,_=outputs(x,op,slot,damaged,old[slot],trust,age,mv,funcs,q)
            else:bad=clean
            # Only fresh raw edits are retained. A temporary B read fault cannot
            # feed the fresh A, so both traces share the same stored edits.
            old[slot]=fresh
            slots[phase]=old
            if t<2:continue
            for n,v in clean.items():
                err=v-target;d=bad[n]-v
                a=acc[n];k=(n,phase)
                a.put('rgb',err[CORE])
                if active:
                    a.put('fault',d[PATCH]);a.put('inside',d[INTERIOR])
                if phase==0:pair_errors[n]=err
                else:a.put('phase',(err-pair_errors[n])[CORE])
                if t>=3:
                    olderr,oldfault=prev[k]
                    z=(err-reproj(olderr,dx,dy))[CORE]
                    a.put('temporal',z)
                    if t in (7,8,13,14,19,20):a.put('start_stop',z)
                    if 5<=t<=20:
                        a.put('fault_temporal',(d-reproj(oldfault,dx,dy))[INTERIOR])
                prev[k]=(err,d)
    return dict(material=mat,op=op,path=path,metrics={n:a.result() for n,a in acc.items()})

def summary(samples):
    names=list(samples[0]['metrics'])
    metrics=samples[0]['metrics']['v3'].keys()
    d={'count':len(samples)}
    for m in metrics:
        d[m]={}; base=np.array([r['metrics']['v3'][m] for r in samples])
        for n in names:
            v=np.array([r['metrics'][n][m] for r in samples])
            d[m][n]=dict(mean=float(v.mean()),max=float(v.max()),
                         worse=int((v>base+1e-8).sum()),better=int((v<base-1e-8).sum()),
                         largest_increase=float((v-base).max()))
    return d

def load(path,key):
    sys.path.insert(0,str(path.parent))
    spec=importlib.util.spec_from_file_location(key,path)
    mod=importlib.util.module_from_spec(spec);sys.modules[key]=mod;spec.loader.exec_module(mod)
    return mod
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--candidate',type=Path,required=True)
    p.add_argument('--quiet',type=Path)
    p.add_argument('--names',default='raw,both,blend')
    p.add_argument('--out',type=Path,default=Path('holdout.json'))
    args=p.parse_args()
    module=args.candidate.resolve()
    quiet=(args.quiet or module.parent/'quiet'/'quiet.py').resolve()
    q=load(quiet,'quiet'); mod=load(module,'probe_candidate')
    funcs={n.strip():getattr(mod,n.strip()) for n in args.names.split(',')}
    if 'v3' in funcs:raise ValueError('v3 reserved')
    shots=snapshots(funcs,q)
    assert len(shots)==168
    clips=[motion(m,op,path,funcs,q) for m in MATERIALS for op in OPERATORS for path in SPEED]
    groups={}
    for shape in MASKS:
        for fault in ('A','B'):
            for state in ('hidden','marked','rim'):
                z=[r for r in shots if r['shape']==shape and r['fault']==fault and r['state']==state]
                if z:groups[shape+'_'+fault+'_'+state]=summary(z)
    for path in SPEED:groups['motion_'+path]=summary([v for v in clips if v['path']==path])
    result=dict(hash={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in [('candidate',module),('quiet',quiet),('holdout',Path(__file__))]},
          shape=[H,W],cases=len(shots),rois={n:int(v.sum()) for n,v in MASKS.items()},interior=int(INTERIOR.sum()),
          motion_steps=T*2*len(clips),summary=groups,snapshots=shots,clips=clips)
    args.out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    for name,row in groups.items():
        key='temporal' if name.startswith('motion_') else ('inside' if name.startswith('patch_') else 'rgb')
        print(name,key,*[n+':'+str(round(v['mean'],4))+'('+str(v['worse'])+')' for n,v in row[key].items()])
if __name__=='__main__':main()
