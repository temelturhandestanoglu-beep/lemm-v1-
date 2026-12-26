"""Paired dark-wall histories and single-code impulses. A display-only CPU diagnostic.
Faces two independent post-step streams. No synthetic V3 +/- 2 code constraint.
"""
import argparse,hashlib,importlib.util,itertools,json,os,sys
from pathlib import Path
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np

HERE=Path(__file__).resolve().parent
WARM=6
POST=6
DELTAS={'warm':(42,14,3),'cold':(2,15,47),'red':(9,0,-9),'blue':(-9,0,9),
        'bright':(118,118,118),'black':(-10,-10,-10),'code':(1,0,-1)}
DIRS=np.array([a for a in itertools.product((-1,0,1),repeat=3) if any(a)])
NAMES=[]
def load(path,name):
    sys.path.insert(0,str(path.parent))
    spec=importlib.util.spec_from_file_location(name,path)
    obj=importlib.util.module_from_spec(spec)
    sys.modules[name]=obj
    spec.loader.exec_module(obj)
    return obj

def wall(off):
    x=q.C+off;y=q.R
    grain=2.2*np.cos(.34*x-.12*y)+.9*np.sin(1.17*x+.59*y)
    line=3.*(np.cos(.49*y)>.92)+2.*(np.sin(.21*x+.13*y)>.94)
    value=18+grain+line
    r=2.2*np.cos(.11*x+.24*y)
    return np.rint(np.stack((value+r,value+1.,value-r),-1))/255.

def step(x,op,slot,dx,prev):
    # Only ungraded inputs and two raw contribution histories. No boost or V3 display required.
    model=lambda a:q.model(a,op)
    if prev is None:
        first=model(x)
        old=[first-x,model(first)-first]
    else:
        old=[q.shift(v,dx) if dx else v for v in prev]
    other=old[1-slot]
    if slot:
        A=q.sat(x+other)
        B=model(A)
        fresh=B-A
    else:
        A=model(x)
        B=q.sat(A+other)
        fresh=A-x
    saved=old.copy()
    saved[slot]=fresh
    ok=np.ones_like(q.C,dtype=float)
    motion=np.broadcast_to([dx,0.],(*q.C.shape,2))
    args=(x,A,B,None,slot,other,old[slot],ok,1-ok,motion)
    for v in args:
        if isinstance(v,np.ndarray):v.flags.writeable=False
    return args,saved

def verify_state(t,op,i,phase,prior,state):
    x,A,B,_,slot,other,own,trust,age,mv=t
    one=q.model(x,op)
    two=q.model(one,op)
    ref=(x,trust,age,mv,mv[0,0,0],one,two,q.model(two,op))
    expected,saved=q.observed(ref,i,phase,op,'directional',prior)
    for j in (0,1,2,4,5,6,7,8,9):np.testing.assert_array_equal(expected[j],t[j])
    np.testing.assert_array_equal(state,saved)
    return saved

def evaluate(t):
    # Do not compute or pass V3's boost until every candidate has returned.
    out=batch(t)
    assert isinstance(out,dict)
    labels=['V3',*out]
    if not NAMES:NAMES.extend(labels)
    assert NAMES==labels and len(NAMES)==len(set(NAMES))
    x,A,B=t[:3]
    fake=np.broadcast_to([.037,-.021,.065],x.shape)
    again=batch((*t[:3],fake,*t[4:]))
    assert list(out)==list(again)
    for k in out:np.testing.assert_array_equal(out[k],again[k])
    base=B+q.boost(x,A,B)
    rgb=np.stack([base,*out.values()])
    assert rgb.shape==(len(labels),*x.shape) and np.isfinite(rgb).all()
    assert rgb.min()>=-1e-11 and rgb.max()<=1.+1e-11
    return rgb*255.

def track(z,off):
    cols=np.arange(25,63)-off
    x=np.floor(cols).astype(int)
    left=z[:,12:34,x,:]
    return left+(z[:,12:34,x+1,:]-left)*(cols-x)[:,None]

def history(op,phase,dx,delta=None):
    state=prior=None
    values=[]
    for i in range(WARM+POST):
        t=i-WARM
        off=dx*t
        x=wall(off)
        if delta is not None and -3<=t<0:
            region=(q.C+off>=20)&(q.C+off<68)&(q.R>=8)&(q.R<38)
            x=x+region[...,None]*np.asarray(delta)/255.
        assert x.min()>0 and x.max()<1.
        args,state=step(x,op,(i+phase)%2,dx if i else 0.,state)
        if delta is None:prior=verify_state(args,op,i,phase,prior,state)
        if t<0:continue
        z=evaluate(args)
        values.append(np.stack((track(z,off),track(np.rint(z),off))))
    return np.stack(values)

def axis(err,direction):
    # Unit direction points from the current wall to the old foreground colour.
    # Divide by sqrt(3) so a +1 flat RGB code change has length one.
    unit=direction/np.linalg.norm(direction,axis=-1,keepdims=True)
    projection=np.sum(err*unit,axis=-1)/np.sqrt(3.)
    return np.maximum(projection,0.),np.maximum(-projection,0.)

def metrics(err,direction):
    old,anti=axis(err,direction)
    rgb=err[...,[0,2]]-err[...,1:2]
    avg=lambda a:a.reshape(a.shape[0],a.shape[1],-1).mean(axis=-1)
    mean=lambda a:avg(a).mean(axis=0).tolist()
    rms=lambda a:np.sqrt(avg(a*a).mean(axis=0)).tolist()
    def growth(a):return mean(np.maximum(np.diff(a,axis=0),0.))
    return dict(old=mean(old),overshoot=mean(anti),old_growth=growth(old),overshoot_growth=growth(anti),
        old_age=avg(old).tolist(),overshoot_age=avg(anti).tolist(),
        rms=rms(err),color=rms(rgb),age_rms=np.sqrt(avg(err*err)).tolist(),
        peak=np.max(abs(err),axis=tuple(i for i in range(err.ndim) if i!=1)).tolist(),
        away=mean(np.maximum((abs(np.diff(err,axis=0))+np.diff(abs(err),axis=0))*.5,0.)))

def pulse(op,phase,dx):
    clean=history(op,phase,dx)
    results={}
    for label,d in DELTAS.items():
        pair=history(op,phase,dx,d)-clean
        # After both slots, and both 'own' references, have refreshed the histories are identical.
        np.testing.assert_array_equal(pair[-1],0.)
        results[label]={name:metrics(pair[:,j],np.array(d)) for j,name in enumerate(('raw','rounded'))}
    return results

def impulses(op,phase,rotate):
    # 26 points, separated by at least 8 pixels. Each receives one of all 26 nonzero RGB steps.
    rc=np.array(list(itertools.product(range(9,38,9),range(8,81,8))))
    rng=np.random.default_rng(109)
    y,x=rc[rng.permutation(len(rc))[:len(DIRS)]].T
    delta=np.roll(DIRS,rotate,axis=0)
    wall0=wall(0.)
    steady=None
    for i in range(WARM):_,steady=step(wall0,op,(i+phase)%2,0.,steady)
    def run(mode):
        state=list(steady)
        if mode=='other':
            j=1-phase
            state[j]=state[j].copy()
            state[j][y,x]+=delta/255.
        rows=[]
        for t in range(POST):
            rgb=wall0.copy()
            if t==0 and mode=='source':rgb[y,x]+=delta/255.
            args,state=step(rgb,op,(phase+t)%2,0.,state)
            values=evaluate(args)
            ring=np.stack([values[:,y+j,x+i] for j,i in ((0,0),(-1,0),(1,0),(0,-1),(0,1))],axis=2)
            rows.append(np.stack((ring,np.rint(ring))))
        return np.stack(rows)
    clean=run('clean')
    res={}
    for mode in ('source','other'):
        pair=run(mode)-clean
        np.testing.assert_array_equal(pair[-1],0.)
        res[mode]={}
        for j,key in enumerate(('raw','rounded')):
            e=pair[:,j]
            center=e[:,:, :,0,:]
            spill=np.max(abs(e[:,:,:,1:]),axis=(0,2,3,4))
            immediate=np.max(abs(center[0]),axis=-1)
            # t=0 contains the direct impulse. Only t>=1 measures an afterimage.
            res[mode][key]=dict(immediate=immediate.mean(1).tolist(),max=immediate.max(1).tolist(),
                    over1=np.sum(immediate>1.+1e-10,axis=1).tolist(),near_max=spill.tolist(),
                    tail=metrics(center[1:],delta))
    return res

def combine(rows,metric=None):
    sample=rows[0]
    if isinstance(sample,dict):
        assert all(r.keys()==sample.keys() for r in rows)
        return {k:combine([r[k] for r in rows],k) for k in sample}
    if metric=='over1':return np.sum(rows,axis=0).tolist()
    return (np.max if metric in ('peak','near_max','max') else np.mean)(np.asarray(rows),axis=0).tolist()

def selfcheck():
    d=np.array([1.,1.,1.])
    e=np.array([3.,2.,-1.,0.,2.])[:,None,None,None]*d
    z=metrics(e,d)
    np.testing.assert_allclose([z[k][0] for k in ('old','overshoot','old_growth','overshoot_growth')],[1.4,.2,.5,.25],rtol=0,atol=1e-12)
    for d in DELTAS.values():
        old,anti=axis(np.array([d,-np.array(d)]),np.array(d))
        assert old[1]==anti[0]==0 and old[0]==anti[1]>0
    assert len(DIRS)==26

def main():
    global q,batch
    a=argparse.ArgumentParser()
    a.add_argument('--quiet',type=Path,default=HERE.parent/'koruma/quiet/quiet.py')
    a.add_argument('--candidate',type=Path)
    a.add_argument('--batch',default='batch')
    a.add_argument('--out',type=Path,default=Path('evidence/directional.json'))
    a.add_argument('--smoke',action='store_true')
    opt=a.parse_args()
    digest=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    hashes={'quiet':digest(opt.quiet),'script':digest(Path(__file__))}
    q=load(opt.quiet.resolve(),'dark_quiet')
    batch=lambda t:{}
    if opt.candidate:
        hashes['candidate']=digest(opt.candidate)
        batch=getattr(load(opt.candidate.resolve(),'dark_candidate'),opt.batch)
    selfcheck()
    cases={};codes={}
    for op in q.MODELS[:1] if opt.smoke else q.MODELS:
        for phase in ((0,) if opt.smoke else (0,1)):
            k=f'{op}/{phase}'
            for dx in (0.,.375):
                cases[f'{k}/{dx}']=pulse(op,phase,dx)
            for shift in ((0,) if opt.smoke else (0,7,13,20)):
                codes[f'{k}/{shift}']=impulses(op,phase,shift)
            print(k,'passed',NAMES,flush=True)
    flat=[v for row in cases.values() for v in row.values()]
    mean=combine(flat)
    by_d={k:combine([row[k] for row in cases.values()]) for k in DELTAS}
    old=mean['raw']
    for key in ('old','overshoot','old_growth','overshoot_growth','color','rms','away'):
        print(key,np.round(old[key],6),flush=True)
    if opt.smoke:return
    counts=dict(pairs=len(flat),histories=len(cases)*(1+len(DELTAS)),history_steps=len(cases)*(1+len(DELTAS))*(WARM+POST),
                paired_frames=len(flat)*POST,paired_pixels=22*38,impulse_sets=len(codes),impulses_per_type=len(codes)*len(DIRS),
                impulse_steps=len(codes)*(WARM+3*POST),warmup=WARM,frames=POST)
    data=dict(names=NAMES,hash=hashes,batch=opt.batch,counts=counts,deltas=DELTAS,mean=mean,by_color=by_d,
              cases=cases,impulses=combine(list(codes.values())),impulse_cases=codes)
    opt.out.parent.mkdir(parents=True,exist_ok=True)
    opt.out.write_text(json.dumps(data,allow_nan=False)+'\n')
    print(counts)
if __name__=='__main__':main()
