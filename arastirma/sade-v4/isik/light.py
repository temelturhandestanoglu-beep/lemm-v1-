"""Falsification test for display-only additions. CPU surrogates, no trained model."""
import argparse, hashlib, importlib.util, json, os, sys
from pathlib import Path
for k in ('OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS'):
    os.environ[k]='1'
import numpy as np

WARM=8
N=32
L=np.array([.25,.50,.25])
LEVELS={'dark':.038,'low':.06,'middle':.14,'high':.22,'lit':.288}
SCENES=('dark','middle','lit','pan1','panSub','sweep','pulse','blink','low','mid','high')

def load(path,name):
    path=path.resolve()
    sys.path.insert(0,str(path.parent))
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec)
    sys.modules[name]=mod
    spec.loader.exec_module(mod)
    return mod

def init(b,source,names):
    global q,mix,methods,more
    src={'quiet':b.parent/'koruma/quiet/quiet.py','mix':b/'mix.py',
         'methods':b/'methods.py','model':b.parent/'koruma/model.py','light':Path(__file__)}
    q=load(src['quiet'],'quiet_proxy')
    sys.path.remove(str(src["quiet"].resolve().parent))
    mix=load(src['mix'],'mix')
    more={}
    if source:
        src['extra']=source
        module=load(source,'extra')
        more={n:getattr(module,n) for n in names.split(',')}
    methods=['v3','hybrid','xgate',*more]
    assert len(set(methods))==len(methods)
    return {k:hashlib.sha256(p.read_bytes()).hexdigest() for k,p in src.items()}

def display(args):
    x,a,b,u,s,other=args[:6]
    p,v=(a-x,other) if s==0 else (other,b-a)
    h,n,j,r=mix.parts(p,v)
    d=mix.m.clipc(.125*(n+h)+r-j+.1875*j)
    w=q.smooth(.06,.22,x@L)[...,None]
    base=b+u
    y=np.stack([base,q.sat(base+d),q.sat(base+d*w),*(fn(*args) for fn in more.values())])
    assert y.shape==(len(methods),q.H,q.W,3)
    assert np.isfinite(y).all() and y.min()>=-1e-12 and y.max()<=1+1e-12
    assert np.max(abs(y[1:3]-base))<=2/255+1e-12
    return y

def plane(off,y):
    # The chroma texture is orthogonal to L. Luma is exactly y, including on thin lines.
    col=q.C+off
    p=.35*np.tanh(6*np.sin(.77*col-.21*q.R))
    r=.23*np.cos(.43*col+.72*q.R)
    x=np.asarray(y)[...,None]*np.stack((1+p,1-(p+r)/2,1+r),axis=-1)
    assert np.max(abs(x@L-y))<1e-14 and x.min()>0 and x.max()<1
    return x

def ref(x,dx,op):
    a=q.model(x,op); b=q.model(a,op)
    trust=np.ones_like(q.C,dtype=float)
    mv=np.broadcast_to([dx,0.],(*q.C.shape,2))
    return x,trust,1-trust,mv,dx,a,b,q.model(b,op)

def scene(name,t):
    j=t-WARM
    dx=0. if name in ('dark','middle','lit') else 1. if name=='pan1' else .375
    off=t*dx
    if name in ('dark','middle','lit'):
        y=LEVELS[name]
    elif name in ('pan1','panSub','sweep'):
        # A sweep additionally moves the lighting through the material, not just across pixels.
        light=(1.25*j if name=='sweep' else 0.)
        y=.14+.114*np.sin((q.C+off+light)*np.pi/13.+.1*q.R)
    elif name in ('pulse','blink'):
        on=(j%8 in (0,1,2)) if name=='pulse' else (j%8==0)
        y=LEVELS['lit' if on and j>=0 else 'dark']
    else:
        y=LEVELS['middle' if name=='mid' else name]+(-1)**j*2/255
    return plane(off,y),dx if t else 0.

def advect(data,dx):
    return np.stack([q.shift(row,dx) for row in data]) if dx else data

class Stats:
    def __init__(self):
        self.d={}
    def put(self,k,values):
        v=255*values[:,q.CORE]
        self.d.setdefault(k,[]).append((np.mean(v*v,axis=(1,2)),np.max(abs(v),axis=(1,2))))
    def get(self):
        ans={}
        for k,values in self.d.items():
            mse,peaks=np.array(values).transpose(1,0,2)
            ans[k]={'n':len(values),'rms':np.sqrt(mse.mean(0)).tolist(),
                    'max_frame':np.sqrt(mse.max(0)).tolist(),'peak':peaks.max(0).tolist()}
        return ans

def series(name,op):
    states=[None,None]; old=[None,None]; st=Stats()
    for t in range(WARM+N):
        x,dx=scene(name,t)
        info=ref(x,dx,op)
        gap=info[-1]-info[-2]
        if t>=WARM:gap_step=gap-(q.shift(prev_gap,dx) if dx else prev_gap)
        prev_gap=gap
        for phase in (0,1):
            args,states[phase]=q.observed(info,t,phase,op,'light',states[phase])
            y=display(args)
            if t in (0,WARM,WARM+1,WARM+N-1):
                np.testing.assert_array_equal(y[1],mix.hybrid(*args))
            err=y-info[-1]
            if t>=WARM:
                step=err-advect(old[phase],dx)
                st.put('residual',err)
                st.put('temporal',step)
                st.put('temporal2',step+gap_step)
                st.put('color_step',step[...,[0,2]]-step[...,1:2])
                st.put('added_step',step-step[:1])
                if phase:st.put('phase',err-first)
                else:first=err
            old[phase]=err
    d=st.get()
    assert d['temporal']['n']==N*2 and d['phase']['n']==N
    if name in ('dark','middle','lit','pan1'):
        assert max(d['temporal']['rms'][:3]+d['phase']['rms'][:3])<1e-10
    if name=='dark':assert d['added_step']['peak'][2]==0.
    return d

def history(level,op,speed):
    # Two separate histories, followed by six frames of exactly identical input.
    # Dark and lit endpoints have one continuous no-switch witness each.
    st=Stats()
    for phase in (0,1):
        states=[None,None]
        for t in range(WARM+6):
            dx=speed if t else 0.
            for i,start in enumerate(('dark','lit')):
                x=plane(t*speed,LEVELS[start if t<WARM else level])
                args,states[i]=q.observed(ref(x,dx,op),t,phase,op,'light',states[i])
                if t<WARM:continue
                if i==0:
                    a=display(args); src=x
                else:
                    np.testing.assert_array_equal(x,src)
                    delta=display(args)-a
                    st.put('six',delta)
                    st.put('frame'+str(t-WARM),delta)
                    if t==WARM:
                        assert phase==args[4]
                        st.put('fresh_B' if phase else 'fresh_A',delta)
    d=st.get()
    assert d['six']['n']==12 and d['fresh_B']['n']==d['fresh_A']['n']==1
    assert max(d['frame5']['peak'])<1e-10
    return d

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--bkontrol',type=Path,default=Path(__file__).resolve().parents[1]/'bkontrol')
    p.add_argument('--candidate',type=Path)
    p.add_argument('--names',default='')
    p.add_argument('--out',type=Path,default=Path('light.json'))
    a=p.parse_args()
    if bool(a.candidate)!=bool(a.names):p.error('use --candidate and --names together')
    hashes=init(a.bkontrol.resolve(),a.candidate,a.names)
    series_data={s:{op:series(s,op) for op in q.MODELS} for s in SCENES}
    histories={s:{f'{op}/{dx}':history(s,op,dx) for op in q.MODELS for dx in (0.,.375)} for s in LEVELS}
    def avg(group):
        return {s:{m:np.mean([row[m]['rms'] for row in runs.values()],axis=0).tolist()
                   for m in next(iter(runs.values()))} for s,runs in group.items()}
    streams=len(SCENES)*len(q.MODELS)*2
    pairs=len(LEVELS)*len(q.MODELS)*2*2
    counts=dict(streams=streams,stream_steps=streams*(WARM+N),stream_scored=streams*N,
                history_pairs=pairs,history_steps=pairs*2*(WARM+6),history_diffs=pairs*6)
    result=dict(hash=hashes,shape=[q.H,q.W],levels=LEVELS,methods=methods,counts=counts,
                series=series_data,history=histories,mean_series=avg(series_data),mean_history=avg(histories))
    a.out.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
    print(counts,methods)
    for group,keys in [('mean_series',['temporal','temporal2','added_step']),('mean_history',['six','fresh_A','fresh_B'])]:
        for s,v in result[group].items():
            print(s,*(k+' '+','.join(f'{x:.5f}' for x in v[k]) for k in keys))
if __name__=='__main__':main()
