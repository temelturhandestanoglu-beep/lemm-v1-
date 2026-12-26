"""Deterministic CPU sensitivity tests for alternating Sade display formulas.

No learned network, display history from Look, exact motion reconstruction,
hardware timing, reference image, or executable GPU shader is used.
"""
import os
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','NUMEXPR_NUM_THREADS'):
    os.environ[key]='1'
from pathlib import Path
import argparse, hashlib, importlib.util, json, sys
import numpy as np

H,W,T=46,88,32
L=np.array([.2126,.7152,.0722])
R,C=np.indices((H,W))
CORE=(R>=5)&(R<H-5)&(C>=6)&(C<W-6)
ADJ=CORE[:,1:]&CORE[:,:-1]
SEAM=ADJ & (C[:,1:]%16==0)
PHASES=(0,1)
SCENES=('fixed','fixed_grain','noise','chroma','seam','confidence','pan_1','pan_sub','old_A','old_B','reset','flash')
MODELS=('wide','fine')
QUIET=('fixed','fixed_grain','seam')
NAMES=('v3','cross','candidate')

def sat(x):return np.clip(x,0.,1.)
def smooth(lo,hi,x):
    s=sat((x-lo)/(hi-lo))
    return s*s*(3-2*s)
def shift(x,dx):
    # The displacement maps current positions to previous-screen coordinates.
    pos=np.clip(np.arange(W)+dx,0,W-1)
    i=pos.astype(np.int32)
    f=(pos-i)[None,:,None]
    if not np.any(f):return x[:,i]
    return x[:,i]*(1-f)+x[:,np.minimum(i+1,W-1)]*f

def boost(x,a,b):
    # Algebraically equivalent to the settled proxy in ucuncu/motion/stress.py.
    z=x@L;pad=np.pad(z,1,mode='edge')
    ridge=lambda p,q:np.maximum(z-np.maximum(p,q),np.minimum(p,q)-z)
    diff=np.maximum(ridge(pad[:-2,1:-1],pad[2:,1:-1]),ridge(pad[1:-1,:-2],pad[1:-1,2:]))
    peak=lambda v:np.abs(v).max(axis=2)
    d=b-a; q=d*(.5*(1-smooth(.04,.16,peak(d))))[...,None]
    y=b@L
    mid=smooth(.015,.095,y)*(1-smooth(.82,.985,y))
    head=np.where(q>0,1-b,b)
    k=np.where(q!=0,np.maximum(head-1/2048,0)/np.maximum(abs(q),1e-6),2.)
    scale=np.minimum(np.minimum(1.,.8*k.min(2)),.0195/np.maximum(peak(q),1e-6))
    return q*((1-smooth(.04,.16,diff))*mid*scale)[...,None]

def cross(x,a,b,u,*args):
    # Compares the original, unconditional four-neighbour proxy.
    p=np.pad(np.clip(.5*(b-a),-.0195,.0195),((1,1),(1,1),(0,0)),mode='edge')
    val=.25*(p[:-2,1:-1]+p[2:,1:-1]+p[1:-1,:-2]+p[1:-1,2:])
    s=np.sign(u)
    near=s*np.minimum(1.5*np.abs(u),np.maximum(0,s*val))
    return sat(b+u+np.clip(.84*near-.46*u,-2/255,2/255))

def identity(x,a,b,u,slot,other,own,trust,age,mv):return b+u

def phase_only(x,a,b,u,slot,other,own,trust,age,mv):
    return cross(x,a,b,u) if slot==0 else b+u

def model(x,kind):
    p=np.pad(x,((1,1),(1,1),(0,0)),mode='edge')
    ring=.25*(p[:-2,1:-1]+p[2:,1:-1]+p[1:-1,:-2]+p[1:-1,2:])
    e=x-ring
    if kind=='wide':
        r=(ring@L)[...,None]
        return sat(x+.31*x*(1-x)*np.tanh(4*(r-.37))+.09*e+[.004,-.003,-.007])
    return sat(x+.21*e+x*(1-x)*([-.16,.18,.13]+.39*(ring[:,:,[2,0,1]]-.5)))

def offset(scene,t):
    # 8 steps forward, 8 still, 8 back, 8 still.
    count=min(8,t)-max(0,min(8,t-16))
    return count*({'pan_1':1.,'pan_sub':.375}.get(scene,0.))

def make(scene,t):
    p=offset(scene,t);q=C+p
    # Horizontal field sampled analytically as the camera moves.
    line=.27*np.exp(-((q-31.4-.08*R)/.72)**2)-.25*np.exp(-((q-48.6+.07*R)/.83)**2)
    x=np.stack([.43+.16*np.sin(.29*q+.15*R)+line,
                .46+.14*np.cos(.37*q-.17*R)+line,
                .42+.19*np.sin(.16*q-.41*R)+.72*line],axis=2)
    if scene in ('fixed_grain','noise'):
        rng=np.random.default_rng(944 if scene=='fixed_grain' else 944+t)
        x+=rng.uniform(-1,1,x.shape)*(5 if scene=='fixed_grain' else 1)/255
    if scene=='chroma':
        x+=(-1)**t*np.array([3,-(3*L[0]-2*L[2])/L[1],-2])/255
    trust=np.ones((H,W));age=np.zeros((H,W))
    if scene in ('seam','confidence'):
        x[:]=[.48,.43,.36]
        at=(C//16)%2==1
        if scene=='seam':trust[at]=.55
        else:
            trust[at]=(.50+.50*np.cos(t*np.pi/4))
            age[at]=1-trust[at]
    if scene=='flash' and t in (9,10):x[:,21:65]+=[.32,.26,.13]
    if scene=='reset':
        at=(C>=32)&(C<64)
        if t>=10:x[at]=np.array([.38,.71,.19])
        if 10<=t<16:age[at]=(16-t)/6
        if t==10:trust[at]=0.
    dx=p-offset(scene,t-1) if t else 0.
    mv=np.zeros((H,W,2)); mv[:,:,0]=dx
    return sat(x),trust,age,mv,dx

def trace(scene,kind):
    # A and B are initialized with two measurements on the first frame.
    for t in range(T):
        x,trust,age,mv,dx=make(scene,t)
        first=model(x,kind); both=model(first,kind); target=model(both,kind)
        yield x,trust,age,mv,dx,first,both,target

def observed(ref,t,phase,kind,scene,store):
    x,trust,age,mv,dx,first,both,target=ref
    slot=(t+phase)%2
    if t==0: old=[first-x,both-first]
    else:old=[shift(d,dx) if dx else d for d in store]
    # Suppressions (trust/age) are signals for the candidate, not a V3 fill emulation.
    # At reveal we give both displays perfect replacement, isolating the age gate.
    if t==10 and scene=='reset':old=[first-x,both-first]
    if 9<=t<=16 and scene in ('old_A','old_B'):
        j=0 if scene=='old_A' else 1
        # Corrupt only this step's read of j, not in-place storage.
        tmp=old.copy()
        tmp[j]=np.where(((C>=32)&(C<64))[...,None],shift(old[j],7),old[j])
        old=tmp
    other=old[1-slot]; own=old[slot]
    if slot==0:
        a=first
        b=sat(a+other)
        fresh=a-x
    else:
        a=sat(x+other)
        b=model(a,kind)
        fresh=b-a
    # Raw contributions only. Store the current value and the reprojected
    # other slot, without injecting the diagnostic read fault a second time.
    if t==0 or (t==10 and scene=='reset'):saved=[first-x,both-first]
    else:saved=[shift(d,dx) if dx else d for d in store]
    saved[slot]=fresh
    u=boost(x,a,b)
    args=(x,a,b,u,slot,other,own,trust,age,mv)
    for v in args:
        if isinstance(v,np.ndarray):v.flags.writeable=False
    if scene=='pan_1':
        np.testing.assert_allclose(b[CORE],both[CORE],atol=1e-12,rtol=0)
    return args,saved

class Acc:
    def __init__(self):
        self.total={};self.maximum={}
    def rms(self,k,v):
        assert v.size
        z=self.total.setdefault(k,[0.,0]); z[0]+=float(np.sum(v*v)); z[1]+=v.size
    def peak(self,k,z):self.maximum[k]=max(self.maximum.get(k,0.),float(np.max(abs(z))))
    def finish(self):
        return {**{k:255*float(np.sqrt(s/n)) for k,(s,n) in self.total.items()},
                **{k:255*v for k,v in self.maximum.items()}}

def run_pair(scene,kind,fn):
    stores=[None,None];previous={};sums=Acc()
    for t,ref in enumerate(trace(scene,kind)):
        y=[]
        for phase in PHASES:
            args,stores[phase]=observed(ref,t,phase,kind,scene,stores[phase])
            x,a,b,u=args[:4]
            value=fn(*args)
            assert value.shape==(H,W,3) and np.all(np.isfinite(value)) and value.min()>=-1e-7 and value.max()<=1+1e-7
            pred=np.stack((b+u,cross(*args),value))
            y.append(pred)
        # 2 initial phases x 3 methods x H x W x RGB
        y=np.stack(y)
        if t<2:continue
        target=ref[-1]
        err=y-target
        dx=ref[4]
        for j,name in enumerate(NAMES):
            z=err[:,j]
            def rec(k,v):sums.rms(name+'/'+k,v)
            def peak(k,v):sums.peak(name+'/'+k,v)
            rec('rgb',z[:,CORE])
            rec('phase',z[1,CORE]-z[0,CORE])
            grad=np.diff(z@L,axis=2)
            rec('edge_X',grad[:,ADJ])
            rec('boundary16',grad[:,SEAM]);peak('worst16',grad[:,SEAM])
            if t in (11,12,17,18): rec('recovery',z[:,CORE])
            if t>=3:
                old=previous[name]
                old_e=old[0]
                moved=np.stack([shift(v,dx) for v in old_e]) if dx else old_e
                delta=(z-moved)[:,CORE]
                rec('temporal',delta)
                rec('color_temporal',delta[:,:,[0,2]]-delta[:,:,1,None])
                peak('jump',delta)
                if scene in ('pan_1','pan_sub') and t in (9,10,17,18,25,26):
                    rec('start_stop',delta)
                # There is no geometry change or illumination change in these scenes.
                if scene in QUIET:
                    q=np.rint(y[:,j][:,CORE]*255)
                    previous_q=np.rint(old[1][:,CORE]*255)
                    # Count fractions in a separate accumulator.
                    changed[name]+=int(np.any(q!=previous_q,axis=2).sum())
                alt[name]+=(-1)**t*delta
            else:
                if j==0:
                    alt={n:np.zeros_like(z[:,CORE]) for n in NAMES}
                    changed={n:0 for n in NAMES}
            previous[name]=(z,y[:,j])
    for j,name in enumerate(NAMES):
        # Alternating amplitude for constant geometry equals half the alternating frame step.
        sums.rms(name+'/alternating',alt[name]/(2*(T-3)))
    measured=sums.finish()
    out={name:{k.split('/')[1]:v for k,v in measured.items() if k.startswith(name+'/')} for name in NAMES}
    if scene in QUIET:
        for name in NAMES:
            out[name]['u8_changes_pct']=100*changed[name]/(len(PHASES)*(T-3)*int(CORE.sum()))
        for name in NAMES[:2]:
            assert out[name]['phase']<1e-10 and out[name]['temporal']<1e-10
    return out

def run(fn):
    result={}
    for scene in SCENES:
        result[scene]={}
        for kind in MODELS:result[scene][kind]=run_pair(scene,kind,fn)
    return result

def summarize(full):
    avg={}
    for scene,stats in full.items():
        avg[scene]={k:{n:sum(stats[op][n][k] for op in MODELS)/len(MODELS) for n in NAMES} for k in stats['wide']['v3']}
    return avg
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--candidate',type=Path)
    p.add_argument('--name',default='run_candidate')
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    if a.candidate:
        path=a.candidate.resolve()
        sys.path.insert(0,str(path.parent))
        spec=importlib.util.spec_from_file_location('external_quiet_candidate',path)
        module=importlib.util.module_from_spec(spec);sys.modules[spec.name]=module;spec.loader.exec_module(module)
        fn=getattr(module,a.name)
    else:
        path=Path(__file__);fn=phase_only if a.name=='run_candidate' else globals()[a.name]
    full=run(fn);summary=summarize(full)
    info=dict(candidate=path.name,fn=fn.__name__,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
              length=T,shape=[H,W],operators=MODELS,phases=PHASES,cases=T*len(SCENES)*len(MODELS)*len(PHASES),
              scored_frames=(T-2)*len(SCENES)*len(MODELS)*len(PHASES),results=full,summary=summary)
    a.out.write_text(json.dumps(info,indent=2,allow_nan=False)+'\n')
    for s,d in summary.items():
        print(s,*(k+' '+','.join(f'{d[k][n]:.5f}' for n in NAMES) for k in ('temporal','phase','boundary16')),flush=True)
if __name__=='__main__':main()
