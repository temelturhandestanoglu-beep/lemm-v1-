"""CPU comparison of common gain and independent code limits. No renderer or V3 input."""
import os
for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[k]='1'
from pathlib import Path
import numpy as np,json,sys
from candidates import around,grey,smooth,peak,mix,pic
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/'koruma'))
def steady(x,p,base,n,m,gap=0.,slot=0,past=None,age=0.):
    # Static defaults are constant contributions and slot A.
    a,b=p-x,base-p
    day=smooth(28/255.,64/255.,(x@np.array([.25,.5,.25]))[...,None])
    v=.625*b-.075*a-np.clip(.625*(b-a),-1.5/255.,1.5/255.)
    na,mx=n-a,m-x
    detail=.35*na+.15*mx-grey(.125*na+.15*mx)
    detail*=np.minimum(1.,(1.5/255.)/np.maximum(1.e-7,peak(detail)))
    w=(1.-day)*smooth(3.25/255.,9./255.,np.ptp(x,axis=-1,keepdims=True))
    delta=mix(v*mix(.5,1.,day),.20*a+grey(.125*a+.25*b)+detail,w)
    f=b if slot else a
    if past is not None:
        bb=a*(1.+a/np.maximum(x,6./255.))
        aa=b*(1.-a/np.maximum(x+a,3./255.))
        u,h=(aa,aa*(1.+aa/np.maximum(x,6./255.))) if slot else (a,bb)
        target=(u-a)+(h-b)+.5*(.625*h-.075*u-np.clip(.625*(h-u),-1.5/255.,1.5/255.))
        active=smooth(.5/255.,2./255.,peak(f-past))*(1.-day)*(1.-age)
        delta=mix(delta,target,smooth(.25/255.,1.5/255.,abs(b-bb))*active)
    light=np.clip(.55*f,-14./255.,14./255.)+.30*f+9.5*(1.-smooth(30./255.,60./255.,grey(x)))*np.clip(f,-18/255.,18/255.)**2
    v=mix(1.,1.-.65*smooth(.05,.18,peak(m-x)),day)*mix(delta,light,gap)
    room=np.maximum(0.,np.where(v>0.,1.-base,base)-.6/255.)
    limit=np.minimum(room,14/255.)
    common=np.minimum(1.,np.min(np.minimum(room+.75/255.,14./255.)/np.maximum(1.e-7,abs(v)),axis=-1,keepdims=True))
    ref=base+np.sign(v)*np.minimum(room,common*abs(v))
    y=base+np.sign(v)*np.minimum(limit,abs(v))
    assert np.isfinite(y).all() and y.min()>=0 and y.max()<=1 and abs(y-base).max()<=14/255.+1e-10
    aligned=base+np.clip(y-base,np.minimum(base-x,0.),np.maximum(base-x,0.))
    room2=np.minimum(base,1.-base)
    shoulder=base+np.clip(y-base,-room2,room2)
    return ref,y,aligned,shoulder
def batch(t):
    x,p,q,_,slot,other,past,trust,age,_=t
    def shape(v):
        return v[...,None] if np.ndim(v)==np.ndim(x)-1 else v
    n=around(other if slot else p-x)
    results=steady(x,np.clip(p,0.,1.),np.clip(q,0.,1.),n,around(x),1.-np.clip(shape(trust),0.,1.),slot,past,np.clip(shape(age),0.,1.))
    return dict(zip(('guarded','channel','aligned','shoulder'),results,strict=True))

def to8(y):return np.rint(255.*y.astype(np.float16).astype(float)).astype(int)
def sweep():
    # Unchanged G and B, constant increments. Vary only the red input and its increments.
    R,A,B,T=np.meshgrid(np.arange(256),[-24,-12,-6,-2,-1,0,1,2,6,12,24],[-20,-5,0,5,20],[96,144,192],indexing='ij')
    vec=lambda r,g,b:np.stack(np.broadcast_arrays(r,g,b),-1)/255.
    x=vec(R,T,T);p=np.clip(x+vec(A,24,-24),0.,1.);q=np.clip(p+vec(B,24,-24),0.,1.)
    z=pic(x,p,q,p-x,x)
    guard,y,aligned,shoulder=steady(x,p,q,p-x,x)
    np.testing.assert_allclose(z['guarded'],guard,rtol=0,atol=1.e-14)
    assert np.min(x@np.array([.25,.5,.25]))>64./255.
    r={}
    for m,j in [('layer',z['layer']),('guarded',guard),('channel',y),('aligned',aligned),('shoulder',shoulder)]:
        out=to8(j)
        d=abs(np.diff(out[...,1]-out[...,2],axis=0))
        other=abs(np.diff(out[...,1:],axis=0)).max(axis=-1)
        stable=(p[:-1,...,0]==p[1:,...,0])&(q[:-1,...,0]==q[1:,...,0])
        r[m]=dict(n=d.size,changed=int((other>0).sum()),peak=int(other.max()),chroma=int(d.max()),
                  locked=int(stable.sum()),locked_bad=int((d[stable]>0).sum()),locked_peak=int(d[stable].max()))
    assert r['channel']['peak']==0 and r['guarded']['locked_peak']>=8
    return r
def score(data):
    import settled as st
    main=json.loads((D/'evidence/still.json').read_text())
    out={}
    for style,by in main.items():
        x,p,q,_,target=st.read(data,style)
        # Keep identical tile boundaries and margins.
        n,m=around(p-x),around(x)
        fixed=q+st.boost(x,p,q)
        for ii in range(4):
            def subset(v):
                i,j=np.indices((8,16))
                tiles=v[:960].reshape(8,120,16,120,3).swapaxes(1,2)
                return tiles[:,:,6:114,6:114][(j+2*i)%4==ii]
            v3=subset(fixed)
            a,b,c,z,avg,goal=map(subset,(x,p,q,n,m,target))
            ref,y,aligned,shoulder=steady(a,b,c,z,avg)
            down=by[str(ii)]
            key=style+'/'+str(ii)
            out[key]={}
            dark=(a@np.array([.25,.50,.25]))<=.105
            for name,u in [('V3',v3),('guarded',ref),('channel',y),('aligned',aligned),('shoulder',shoulder)]:
                e=(u-goal)*255.
                chroma=e[...,[0,2]]-e[...,1:2]
                grad=e[:,:,1:]-e[:,:,:-1]
                rms=lambda v:float(np.mean(v*v)**.5)
                new=((to8(u)==0)|(to8(u)==255))&(to8(v3)>0)&(to8(v3)<255)
                bad=((e*e).mean((1,2,3))>((v3-goal)**2*255**2).mean((1,2,3))+1e-9)
                rec=dict(N3=rms(e),color=rms(chroma[dark]),dark=rms(e[dark]),
                    horizontal=rms(grad[dark[:,:,1:]&dark[:,:,:-1]]),worse=int(bad.sum()),clip8=int(new.sum()))
                if name in ('V3','guarded'):
                    for k in ('N3','color','dark','horizontal','worse'):assert abs(rec[k]-down[name][k])<1.e-9
                out[key][name]=rec
        print(style,'ok',flush=True)
    return out
if __name__=='__main__':
    out={'sweep':sweep()}
    print(out,flush=True)
    if '--smoke' not in sys.argv:
        out['groups']=score(Path(sys.argv[1]))
        (D/'evidence/component.json').write_text(json.dumps(out,allow_nan=False)+'\n')
