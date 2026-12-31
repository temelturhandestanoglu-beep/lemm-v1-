"""FP32, sRGB8, interventions and tiled-boundary probes in an offline Mesa context."""
from pathlib import Path
import subprocess as sp,tempfile
import numpy as np
from game.proof import floats,codes
from . import runner as e
from .native_pixel import layout

def compile_probe(home,model,label):
    src=e.local_sources(model,label)
    for k,t in src.items():
        p=home/k;p.parent.mkdir(exist_ok=True);p.write_text(t)
    env=e.g.env(e.SDK,home/'compiler')
    env.update(SDL_VIDEODRIVER='offscreen',LIBGL_ALWAYS_SOFTWARE='1',LP_NUM_THREADS='1')
    env.pop('DISPLAY',None)
    flags=['g++','-I',home,'-std=c++17','-O3','-ffp-contract=off']
    sp.run(flags+[home/'runtime/cpu.cpp','-o',home/'cpu'],check=True,cwd=home,env=env)
    sp.run(flags+[Path(__file__).with_name('gl_probe.cpp'),'-o',home/'gl','-lSDL2','-l:libGL.so.1'],check=True,cwd=home,env=env)
    return env,e.spec_for(model,label,src)

def samples():
    rng=np.random.default_rng(391)
    w,h=87,73
    a=rng.integers(0,256,size=(4,h,w,4),dtype='u1')
    x,y=np.meshgrid(np.arange(w),np.arange(h))
    a[1,:,:,:3]=np.where(((x//6+y//7)%2)[...,None],26,218)
    a[2,:,:,:3]=np.stack([x*255//(w-1),y*255//(h-1),np.where(x<y,240,37)],-1)
    a[3,:,:,:3]=4
    a[3,:,5::8,:3]=np.array([9,45,18])
    a[3,::17,:,:3]=255
    a[3,0,0,:3]=[254,87,97]
    return a

def errors(a,b):
    err=abs(a.astype('f')-b.astype('f'))
    if not np.isfinite(err).all():raise ValueError('nonfinite layer')
    worst=list(map(int,np.unravel_index(np.argmax(err),err.shape)))
    return dict(p99=float(np.quantile(err,.99)),peak=float(err.max()),index=worst,
        edge=float(max(err[:,[0,-1]].max(),err[:,:,[0,-1]].max())))

def passed(v):
    return v['p99']<=1e-5 and v['peak']<=5e-5

def probe(model,label):
    import pnet,torch
    with torch.no_grad(),tempfile.TemporaryDirectory(dir=e.WORK) as td:
        root=Path(td)
        env,spec=compile_probe(root,model,label)
        net=pnet.load(model)
        names,widths=layout(net.version)
        a=samples()
        n,h,w,_=a.shape
        x=floats(a[:,:,:,:3])
        def cpu(x,mode='normal'):
            h,w=x.shape[-3:-1]
            raw=sp.check_output([root/'cpu',model,str(w),str(h),mode],input=x.astype('<f4',copy=False).tobytes(),env=env)
            y=np.frombuffer(raw,'<f4')
            if mode!='layers':return y.reshape(x.shape)
            frames=y.reshape(len(x),-1)
            parts=np.split(frames,np.cumsum(widths[:-1])*h*w,axis=1)
            return {k:p.reshape(len(x),h,w,d)for k,p,d in zip(names,parts,widths)}
        c=cpu(x,'layers')
        pre=pnet.features(pnet.r.tensor(x)).permute(0,2,3,1)
        z={k:v.numpy() for k,v in net.parts(pre).items()}
        z.update(raw=z['raw_gate'],f=pre.numpy(),preclip=x+z['delta'],y=(x+z['delta']).clip(0,1))
        z={k:np.broadcast_to(z[k],c[k].shape) for k in names}
        def gl(data,mode):
            run=sp.run([root/'gl',model,str(w),str(h),mode],input=data[:,::-1].tobytes(),capture_output=True,env=env,cwd=root,timeout=150)
            if run.returncode:raise RuntimeError(run.stderr.decode()[-1200:])
            return run.stdout,run.stderr.decode().strip()
        raw,renderer=gl(np.concatenate([x,np.ones_like(x[:,:,:,:1])],axis=-1),'trace')
        g=np.frombuffer(raw,'<f4').reshape(n,-1,h,w,4)[:,:,::-1].transpose(0,2,3,1,4).reshape(n,h,w,-1)
        g=dict(zip(names,np.split(g[:,:,:,:sum(widths)],np.cumsum(widths[:-1]),axis=-1)))
        screen=np.frombuffer(gl(a,'screen')[0],'u1').reshape(a.shape)[:,::-1]
        layer={k:dict(torch_cpu=errors(z[k],c[k]),torch_gl=errors(z[k],g[k]),cpu_gl=errors(c[k],g[k]))for k in names}
        failed=[k for k in names if not all(passed(v)for v in layer[k].values())]
        delta=abs(screen[:,:,:,:3].astype('i2')-codes(z['y']).astype('i2'))
        alpha=np.array_equal(screen[:,:,:,3],a[:,:,:,3])
        modes=['normal','zero','one','mean','shuffle']
        if net.version>=17:modes.extend(['center','near','far','nosupport','noshadow','nores'])
        interventions={k:errors(cpu(x,k),pnet.infer(net,x,k)) for k in modes}
        tiles=np.empty_like(x)
        for i,j in [(0,34),(34,h)]:
            for a0,b in [(0,42),(42,w)]:
                y0,x0=max(0,i-30),max(0,a0-30)
                patch=cpu(x[:,y0:j+30,x0:b+30])
                tiles[:,i:j,a0:b]=patch[:,i-y0:j-y0,a0-x0:b-x0]
        full=c['y']
        seams=errors(full,tiles)
        cut=errors(full[:,13:52,17:50],cpu(x[:,13:52,17:50]))
        exact=np.array_equal(x,cpu(x,'off'))
        ok=not failed and int(delta.max())<=1 and alpha and exact and seams['peak']==0 and all(map(passed,interventions.values()))
        return dict(spec=spec,renderer=renderer,samples=['texture','gray','slope','dark edges'],
            inputs=e.digest(a.tobytes()),probe=e.sha(Path(__file__).with_name('gl_probe.cpp')),
            layers=layer,first_failure=failed[0] if failed else None,interventions=interventions,
            rgb8_peak=int(delta.max()),alpha=alpha,zero=exact,tiled=seams,crop=cut,passed=ok)

if __name__=='__main__':
    import sys
    p=Path(sys.argv[1]).resolve()
    e.WORK.mkdir(exist_ok=True,parents=True)
    result=probe(p,sys.argv[2])
    with Path(sys.argv[3]).open('xb') as f:f.write(e.encode(result))
    print(result['passed'],result['first_failure'],result['rgb8_peak'])
