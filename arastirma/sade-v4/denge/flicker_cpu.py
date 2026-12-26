"""Motion-locked flicker and decay test. CPU, no real network or V3 trust reconstruction."""
import argparse,hashlib,importlib.util,json,os,sys
from pathlib import Path
for key in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[key]='1'
import numpy as np
HERE=Path(__file__).resolve().parent
WARM=6
N=24
POST=6
SCENES=('hold','integer','small','sat','pan18','pan38','pan58','pan78','brake','sweep')
PULSES=('flashA','flashB','partial','moving')
Y=np.array([.2126,.7152,.0722])
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def init(opts):
    global q,light,adv,extra,names
    lab=opts.lab.resolve()
    sys.path.insert(0,str(lab))
    import advanced as adv
    q,light=adv.q,adv.light
    light.q=q
    extra=lambda t:{}
    code={'script':digest(Path(__file__)),'weave':digest(lab/'advanced.py'),
          'light':digest(lab/'light.py'),'quiet':digest(Path(q.__file__))}
    if opts.candidate:
        path=opts.candidate.resolve()
        code['candidate']=digest(path)
        sys.path.insert(0,str(path.parent))
        spec=importlib.util.spec_from_file_location('flicker_ext',path)
        ext=importlib.util.module_from_spec(spec);sys.modules[spec.name]=ext;spec.loader.exec_module(ext)
        if opts.batch:extra=getattr(ext,opts.batch)
        else:
            ids=opts.names.split(',')
            assert len(ids)==len(set(ids))
            extra=lambda t:{k:getattr(ext,k)(*t) for k in ids}
    names=[]
    return code

def render(t):
    x,A,B,u,slot,other,own,trust,age,mv=t
    y=adv.display(t)[[0,3]]
    z=extra(t)
    assert isinstance(z,dict)
    labels=['V3','weave',*z]
    if not names:names.extend(labels)
    assert names==labels and len(set(names))==len(names)
    out=np.stack([*y,*z.values()])
    assert out.shape==(len(names),q.H,q.W,3) and np.isfinite(out).all()
    assert out.min()>=-1e-12 and out.max()<=1+1e-12
    assert abs(out[1:]-out[:1]).max()<=2/255.+1e-10
    return out

def field(label,i,event=False):
    # Generate at analytic coordinates. No repeated warping of the input.
    speed={'integer':1.,'pan18':.125,'pan38':.375,'pan58':.625,'pan78':.875,'brake':.625,'sweep':.375,'moving':.625}.get(label,0.)
    pos=lambda j:speed*(j if label!='brake' else min(max(0,j),7)-min(max(0,j-11),7))
    off=pos(i);dx=off-pos(i-1) if i>-WARM else 0.
    x=q.C+off;y=q.R
    wave=np.sin(.62*x+.23*y)
    grain=np.sin(1.25*x-.34*y+.4);thread=np.exp(-6*np.sin(.21*x+.23*y)**2)
    lum=18.+3*wave+1.65*grain+7*thread
    if label=='small':lum+=1.5*np.sin(i*np.pi/4.)
    if label=='sweep':lum+=15.+23*np.sin((x-1.83*i)*.174-.13*y)
    span=3.+2.65*np.cos(.38*x+.1*y)
    if label=='sat':
        # Isoluminant stimulus in the candidate's .25/.50/.25 weighting.
        span=span+1.6*np.sin(i*.9)
    x0=np.stack([lum+span,lum,lum-span],-1)/255.
    if event and i<0:
        on=(-3<=i<=-2) if label=='flashB' else (-2<=i<=-1)
        if on:
            if label=='partial':x0=np.where((x>=44)[...,None],x0*.7+[.12,.01,.02],x0)
            else:x0=x0*.25+.6
    return q.sat(x0),off,dx

def track(a,off):
    # Every pixel is interpolated at most once per frame, in a common world grid.
    # Slicing after the exact trajectory keeps all scored samples inside the core.
    z=44.-off+np.arange(-14,15)
    ix=np.floor(z).astype(int);r=z-ix
    assert ix.min()>=6 and ix.max()+1<q.W-6
    left=a[...,7:-7,ix,:];right=a[...,7:-7,ix+1,:]
    return left+(right-left)*r[:,None]

def norm(a):return np.sqrt(np.mean(a*a,axis=tuple(i for i in range(a.ndim) if i!=1)))
def gain(err):
    """Distance travelled away from zero. Crossing zero charges only the overshoot."""
    v=(abs(np.diff(err,axis=0))+np.diff(abs(err),axis=0))*.5
    return np.maximum(0.,v)
def means(a):return a.mean(axis=tuple(i for i in range(a.ndim) if i!=1))
def metrics(err,rounded):
    luma=err@Y
    rgb=err[...,[0,2]]-err[...,1:2]
    # Continuous distances are per transition, in 8-bit-equivalent code values.
    data={'level':norm(err),'step':norm(np.diff(err,axis=0)),
          'away':means(gain(err)),'luma_away':means(gain(luma)),
          'color_away':means(gain(rgb)),'rounded_away':means(gain(rounded)),
          'last':norm(err[-1:]),'rounded_step':norm(np.diff(rounded,axis=0))}
    return {k:v.tolist() for k,v in data.items()}

def render_stream(label,op,phase,event):
    state=None;rows=[]
    pulse=label in PULSES
    for i in range(-WARM,POST if pulse else N):
        x,off,dx=field(label,i,event)
        ref=light.ref(x,dx,op)
        args,state=q.observed(ref,i+WARM,phase,op,'flicker',state)
        if i<0:continue
        y=render(args)*255.
        # Quantize before spatial interpolation to include screen code changes.
        z=np.concatenate((y,np.stack(ref[-2:])*255.),axis=0)
        rows.append(np.stack([track(z,off),track(np.rint(z),off)]))
    return np.stack(rows)

def run(label,op,ph):
    clean=render_stream(label,op,ph,False)
    if label in PULSES:
        lit=render_stream(label,op,ph,True)
        np.testing.assert_array_equal(lit[:,:, -2:],clean[:,:, -2:])
        pair=lit[:,:,:-2]-clean[:,:,:-2]
        assert pair.shape[0]==6
        out={'paired':metrics(pair[:,0],pair[:,1])}
        out['paired']['age']=[norm(frame[None]).tolist() for frame in pair[:,0]]
        assert max(out['paired']['last'])<1e-11
    else:
        out={}
        for i,k in [(-1,'three'),(-2,'two')]:
            err=clean[:,:,:-2]-clean[:,:,i,None]
            out[k]=metrics(err[:,0],err[:,1])
            if label in ('hold','integer'):
                assert max(out[k]['step'][:2])<1e-10
    return out

def selfcheck():
    e=np.array([[4,3,2,1,0],[-3,-2,-1,0,0],[3,1,0,3,0],[1,-2,-1,-1,0],[1,0,1,0,1],[4,4,4,4,4]]).T
    assert np.array_equal(gain(e).sum(0),[0,0,3,2,2,0])
    a=np.broadcast_to(np.arange(q.W)[None,None,:,None],(2,q.H,q.W,3))
    for p in [0.,-.375,.875,17.,23.]:
        x=track(a+p,p)
        np.testing.assert_allclose(x,track(a,0.),rtol=0,atol=1e-14)
    for name in PULSES:
        for i in range(POST):np.testing.assert_array_equal(field(name,i,True)[0],field(name,i,False)[0])
        assert any(np.any(field(name,i,True)[0]!=field(name,i,False)[0]) for i in range(-WARM,0))

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--lab',type=Path,default=HERE.parent/'isik')
    parser.add_argument('--candidate',type=Path)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--batch');mode.add_argument('--names')
    parser.add_argument('--self-check',action='store_true')
    parser.add_argument('--out',type=Path,default=Path('flicker_cpu.json'))
    opts=parser.parse_args()
    if bool(opts.candidate)!=bool(opts.batch or opts.names):parser.error('use --candidate with --batch or --names')
    pins=init(opts);selfcheck()
    if opts.self_check:print('metric, trajectory, histories: PASS');return
    details={};stats={}
    for label in SCENES+PULSES:
        rows=details[label]={f'{op}/{p}':run(label,op,p) for op in q.MODELS for p in (0,1)}
        means0=stats[label]={}
        for target,metrics0 in next(iter(rows.values())).items():
            means0[target]={key:np.mean([r[target][key] for r in rows.values()],axis=0).tolist() for key in metrics0}
        print(label,names,'away',np.round(next(iter(means0.values()))['away'],6),flush=True)
    count={'streams':len(SCENES)*4,'pairs':len(PULSES)*4,'steps':len(SCENES)*4*(WARM+N)+len(PULSES)*8*(WARM+POST),
           'scored':len(SCENES)*4*N+len(PULSES)*4*POST,'pixels':29*(q.H-14)}
    result=dict(names=names,counts=count,hash=pins,mean=stats,cases=details)
    opts.out.write_text(json.dumps(result,allow_nan=False)+'\n')
    print(count)
if __name__=='__main__':main()
