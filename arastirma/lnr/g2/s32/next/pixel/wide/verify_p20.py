"""Compare P20 C++, GL and a PyTorch nine-phase reference on the same sRGB8 inputs."""
from pathlib import Path
import json,subprocess as sp,sys,tempfile
import numpy as np
import pnet,torch
from engine import parity_pixel,native_pixel
from game.proof import codes,floats
from stride.phase_check import phases
if __package__:
    from . import p20_engine as p
else:
    import p20_engine as p

SECTIONS={'delta1':(0,3),'delta3':(3,6),'features':(6,10),'raw':(10,11),'gate':(11,12),
          'difference':(12,13),'correction':(13,14),'delta':(14,17),'pre':(17,20),'y':(20,23)}

@torch.no_grad()
def expected(x,net):
    f=pnet.features(pnet.r.tensor(x)).permute(0,2,3,1)
    y=net.parts(f)['delta'].numpy()
    f=f.numpy()
    z=phases(x,net,*native_pixel.layout(net.version))
    g=z['f']
    wide=z['delta']
    terms=np.stack([f[...,6:9].mean(-1),np.abs(f[...,12:15]-g[...,12:15]).mean(-1),
                    f[...,24],g[...,24]],-1)
    weights=np.asarray(p.weights(),dtype='f')
    raw=(weights[0]+(terms*weights[1:]).sum(-1,keepdims=True))
    u=raw.clip(0,1)
    difference=((wide-y)*np.asarray([.2126,.7152,.0722],dtype='f')).sum(-1,keepdims=True)
    addition=u*difference
    delta=y+addition
    return np.concatenate((y,wide,terms,raw,u,difference,addition,delta,x+delta,(x+delta).clip(0,1)),-1)

def verify(live):
    e,_=p.components()
    probe=p.isolate(parity_pixel)
    probe.e=e
    with tempfile.TemporaryDirectory(dir=p.WORK)as tmp:
        path=Path(tmp)
        env,spec=probe.compile_probe(path,p.MODEL,p.LABEL)
        if spec!=live['spec'] or e.sha(path/'cpu')!=live['files']['cpu']:raise ValueError('source identity')
        a=probe.samples()
        n,h,w,_=a.shape
        x=floats(a[:,:,:,:3])
        ref=expected(x,pnet.load(p.MODEL))
        def run(program,mode,data):
            r=sp.run([path/program,p.MODEL,str(w),str(h),mode],cwd=path,env=env,capture_output=True,
                input=data.tobytes(),check=True,timeout=190)
            return r.stdout,r.stderr.decode().strip()
        cpu=np.frombuffer(run('cpu','layers',x)[0],'<f4').reshape(n,h,w,24)
        trace,renderer=run('gl','trace',np.concatenate((x,np.ones_like(x[:,:,:,:1])),-1)[:,::-1])
        gl=np.frombuffer(trace,'<f4').reshape(n,-1,h,w,4)[:,:,::-1].transpose(0,2,3,1,4).reshape(n,h,w,-1)
        rgba=np.frombuffer(run('gl','screen',a[:,::-1])[0],'u1').reshape(a.shape)[:,::-1]
        rows={}
        for key,(i,j)in SECTIONS.items():
            def diff(x,y):return probe.errors(x[...,i:j],y[...,i:j])
            rows[key]=dict(torch_gl=diff(ref,gl),torch_cpu=diff(ref,cpu),cpu_gl=diff(cpu,gl))
        failed=[k for k,t in rows.items()if not all(probe.passed(v)for v in t.values())]
        controls={}
        for mode,d in [('off',np.zeros_like(x)),('zero',ref[...,:3]),('one',ref[...,:3]+ref[...,12:13])]:
            got=np.frombuffer(run('cpu',mode,x)[0],'<f4').reshape(x.shape)
            controls[mode]=probe.errors(got,(x+d).clip(0,1))
        rgb8=int(np.abs(codes(ref[...,20:23]).astype('i2')-rgba[:,:,:,:3]).max())
        alpha=np.array_equal(rgba[:,:,:,3],a[:,:,:,3])
        return dict(spec=spec,package=live['package'],shape=list(x.shape),renderer=renderer,layers=rows,
            controls=controls,probe=e.sha(Path(__file__)),inputs=e.digest(a.tobytes()),
            first_failure=failed[0]if failed else None,rgb8_peak=rgb8,alpha=alpha,
            gate_range=[float(ref[...,11].min()),float(ref[...,11].max())],
            correction_peak=float(abs(ref[...,13]).max()),
            passed=not failed and rgb8<=1 and alpha and all(map(probe.passed,controls.values())))

if __name__=='__main__':
    r=verify(json.loads(Path(sys.argv[1]).read_bytes()))
    with Path(sys.argv[2]).open('xb')as f:f.write(p.runner.encode(r))
    print(r['passed'],r['first_failure'],r['rgb8_peak'])
    if not r['passed']:raise SystemExit(2)
