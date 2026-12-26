"""CPU full-support tests with changing hue, RGB spread, light and diagonal motion.
No network inference, Look history, wall/gap model or GPU performance measurement.
"""
import argparse,json,sys
from pathlib import Path
from types import SimpleNamespace

HERE=Path(__file__).resolve().parent
SCENES=('hold','integer_xy','sat_dark','sat_mid','sat_bright','hue_dark','hue_mid','hue_bright',
        'pan_xy','mix_fixed','mix_xy','flash_xy')
WARM=6
N=32

def init(opts):
    global f,np,proxy,q,candidates,names
    d=opts.denge.resolve()
    sys.path.insert(0,str(d))
    import flicker_cpu as f
    import numpy as np
    args=SimpleNamespace(lab=d.parent/'isik',candidate=opts.candidate,batch='batch',names=None)
    pins=f.init(args)
    import proxy
    q=f.q
    candidates=f.extra
    names=[]
    pins.update(stress=f.digest(Path(__file__)),balance=f.digest(d/'proxy.py'),
                mix=f.digest(Path(proxy.mix.__file__)),methods=f.digest(Path(proxy.m.__file__)))
    return pins

def camera(scene,t):
    # 0 .. 6, hold, turn back, hold. Positive displacement points to old screen coordinates.
    duration=6 if scene=='integer_xy' else 9
    ramp=min(max(0,t),duration)-min(max(0,t-duration-4),duration)
    if scene=='integer_xy':return ramp,-ramp
    if scene in ('pan_xy','mix_xy','flash_xy'):return .625*ramp,.375*ramp
    return 0.,0.

def field(scene,t):
    ox,oy=camera(scene,t)
    x=q.C+ox;y=q.R+oy
    texture=2.2*np.sin(.68*x-.29*y)+1.7*np.cos(.4*x+.83*y)+2.1*np.sin(.16*x+.11*y)**16
    phase=.14*x+.11*y
    lum=texture+{'mid':46.,'bright':105.}.get(scene.split('_')[-1],23.)
    hue=.48*np.sin(phase)+.27*np.cos(.28*y-.43*x)
    spread=8.+5.5*np.sin(.30*x-.07*y)
    if scene.startswith('sat_'):
        # Both gate knees, out-of-phase at different surface positions.
        spread=8.2+6.8*np.sin(phase+2*np.pi*t/13.)
    elif scene.startswith('hue_'):
        hue+=2*np.pi*t/17.
    elif scene in ('mix_fixed','mix_xy','flash_xy'):
        lum=texture+51.+29.*np.sin(.117*x-.075*y-.55*t)
        hue+=2*np.pi*t/19.
        spread=8.+6.4*np.cos(.28*x+.17*y+.64*t)
        if scene=='flash_xy' and t in (4,5,17,26):
            mask=(x+.64*y>50.) if t in (4,5,26) else np.ones(x.shape,bool)
            lum=np.where(mask,172.+texture,lum)
    # Project onto the constant-Y plane, then normalize so max(RGB)-min(RGB) equals spread.
    v=np.cos(hue[...,None]+np.arange(3)*(2*np.pi/3))
    weights=np.array([.25,.50,.25])
    v=v-(v@weights)[...,None]
    rgb=(lum[...,None]+v*(spread/np.ptp(v,axis=-1))[...,None])/255.
    assert 0<rgb.min() and rgb.max()<1
    assert abs(255*(rgb@weights)-lum).max()<1e-10
    assert abs(255*np.ptp(rgb,axis=-1)-spread).max()<1e-10
    return rgb

def vertical(data,dy):
    if not dy:return data
    pos=np.clip(np.arange(q.H)+dy,0,q.H-1)
    lo=pos.astype(int)
    return data[lo]+(data[np.minimum(lo+1,q.H-1)]-data[lo])*(pos-lo)[:,None,None]

def observe(x,dx,dy,op,index,phase,state):
    # q.observed handles only dx. Apply the y part of the separable warp once to old contributions.
    # Keep the vertical component of the displacement visible to every display function.
    ref=list(f.light.ref(x,dx,op))
    ref[3]=np.broadcast_to([dx,dy],(*q.C.shape,2))
    if state is not None and dy:state=[vertical(v,dy) for v in state]
    args,state=q.observed(ref,index,phase,op,'colour',state)
    return args,state,ref[-1],ref[-2]

def track(a,ox,oy):
    # One separable bilinear lookup in each original frame, on the same 44 x 18 world grid.
    x=np.arange(22,66)-ox
    y=np.arange(14,32)-oy
    ix=np.floor(x).astype(int)
    iy=np.floor(y).astype(int)
    assert ix.min()>=6 and ix.max()+1<q.W-6 and iy.min()>=6 and iy.max()+1<q.H-6
    left=a[:,iy[:,None],ix]
    right=a[:,iy[:,None],ix+1]
    bottom=a[:,iy[:,None]+1,ix]
    lower=a[:,iy[:,None]+1,ix+1]
    top=left+(right-left)*(x-ix)[:,None]
    base=bottom+(lower-bottom)*(x-ix)[:,None]
    return top+(base-top)*(y-iy)[:,None,None]

def balance(t):
    x,A,B,u,slot,other=t[:6]
    p,q=(other,B-A) if slot else (A-x,other)
    a,n,b,z=proxy.mix.parts(p,q)
    spread=np.ptp(x,axis=-1,keepdims=True)
    k=proxy.smooth(.12,.24,x@np.array([.25,.50,.25]))[...,None]
    g=proxy.smooth(5./255.,14./255.,spread)
    h=proxy.smooth(3.001/255.,5./255.,spread)
    da=n-a;db=z-b
    c=g*(.45*a-.95*b)+h*(.625*da-.25*db)
    dark=g*(-.125*a+.95*b)+1.75*h*db+c-np.mean(c,axis=-1,keepdims=True)
    bright=.25*a+.32*b+db+.125*da
    return np.clip(B+u+proxy.m.clipc(dark+k*(bright-dark)),0.,1.)

def render(args,check):
    base=args[2]+args[3]
    old=balance(args)
    if check:np.testing.assert_array_equal(old,proxy.batch(args)['balance'])
    extra=candidates(args)
    assert isinstance(extra,dict)
    labels=['V3','balance',*extra]
    if not names:names.extend(labels)
    assert names==labels and len(names)==len(set(names))
    rgb=np.stack([base,old,*extra.values()])
    assert rgb.shape==(len(labels),q.H,q.W,3) and np.isfinite(rgb).all()
    assert rgb.min()>=-1e-12 and rgb.max()<=1+1e-12
    assert abs(rgb-base).max()<=2/255.+1e-10
    return rgb

def run(scene,op,phase,count):
    rows=[];state=None
    for t in range(-WARM,count):
        x=field(scene,t)
        ox,oy=camera(scene,t)
        prev_x,prev_y=camera(scene,t-1)
        args,state,three,two=observe(x,ox-prev_x,oy-prev_y,op,t+WARM,phase,state)
        if t<0:continue
        values=render(args,t<2)
        combined=255.*np.concatenate((values,np.stack([three,two])))
        rows.append(np.stack([track(combined,ox,oy),track(np.rint(combined),ox,oy)]))
    z=np.stack(rows)
    results={}
    for i,k in ((-2,'three'),(-1,'two')):
        err=z[:,:,:-2]-z[:,:,i,None]
        results[k]=f.metrics(err[:,0],err[:,1])
        if scene in ('hold','integer_xy'):
            assert max(results[k]['step'][:2])<1e-10
    return results

def selfcheck():
    for t in range(N):
        for label in ('integer_xy','pan_xy'):
            ox,oy=camera(label,t)
            a=np.stack([q.C+ox,q.R+oy,q.C+ox+2*(q.R+oy)],axis=-1)[None]
            np.testing.assert_allclose(track(a,ox,oy),track(a-[ox,oy,ox+2*oy],0.,0.),rtol=0,atol=1e-13)
    for kind in ('dark','mid','bright'):
        for mode in ('sat','hue'):
            block=np.stack([field(mode+'_'+kind,t) for t in range(N)])
            assert np.ptp(block@np.array([.25,.50,.25]),axis=0).max()<1e-12
            span=np.ptp(block,axis=-1)
            if mode=='hue':
                assert np.ptp(span,axis=0).max()<1e-12
                assert np.ptp(block,axis=0).max()>8/255.
            else:assert np.ptp(span,axis=0).min()>12/255.
    for dy in (-1.,.375,-.375,1.):
        arr=np.stack([q.C,q.R],axis=-1).astype(float)
        warped=q.shift(vertical(arr,dy),.625)
        np.testing.assert_allclose(warped[q.CORE],arr[q.CORE]+[.625,dy],rtol=0,atol=1e-14)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--denge',type=Path,default=HERE.parent/'denge')
    p.add_argument('--candidate',type=Path)
    p.add_argument('--out',type=Path,default=Path('evidence/colour_stress.json'))
    p.add_argument('--smoke',action='store_true',help='Eight scored frames, one model and phase, no output file')
    opts=p.parse_args()
    pins=init(opts)
    selfcheck()
    count=8 if opts.smoke else N
    conditions=[('wide',0)] if opts.smoke else [(op,phase) for op in q.MODELS for phase in (0,1)]
    cases={};mean={}
    for scene in SCENES:
        cases[scene]=rows={f'{op}/{phase}':run(scene,op,phase,count) for op,phase in conditions}
        mean[scene]={target:{metric:np.mean([r[target][metric] for r in rows.values()],axis=0).tolist()
                            for metric in metrics} for target,metrics in next(iter(rows.values())).items()}
        print(scene,names,'away',np.round(mean[scene]['three']['away'],7),flush=True)
    if opts.smoke:return
    streams=len(SCENES)*len(conditions)
    counts=dict(streams=streams,steps=streams*(count+WARM),scored=streams*count,transitions=streams*(count-1),
                pixels=44*18,warmup=WARM,frames=count)
    out=dict(names=names,hash=pins,counts=counts,mean=mean,cases=cases)
    opts.out.parent.mkdir(parents=True,exist_ok=True)
    opts.out.write_text(json.dumps(out,allow_nan=False)+'\n')
    print(counts)
if __name__=='__main__':main()
