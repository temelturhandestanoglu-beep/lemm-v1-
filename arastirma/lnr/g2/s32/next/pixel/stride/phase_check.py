"""Independent stride-3 oracle. The normal P17 Torch code sees nine decimated phases."""
from pathlib import Path
import json,subprocess as sp,tempfile,sys
import numpy as np
from engine import parity_pixel, native_pixel
from game.proof import floats,codes
import pnet,torch
if __package__:
    from . import p17d3 as d
else:
    import p17d3 as d

@torch.no_grad()
def phases(x,m,names,widths):
    # All original offsets are integers of magnitude <=30. Replicate before decimation.
    pad=np.pad(x,((0,0),(90,90),(90,90),(0,0)),mode='edge')
    target={k:np.empty((*x.shape[:3],count),dtype='<f4')for k,count in zip(names,widths)}
    for dy in range(3):
        for dx in range(3):
            phase=np.ascontiguousarray(pad[:,dy::3,dx::3])
            f=pnet.features(pnet.r.tensor(phase)).permute(0,2,3,1)
            z={k:v.numpy()for k,v in m.parts(f).items()}
            z.update(raw=z['raw_gate'],f=f.numpy(),preclip=phase+z['delta'],y=np.clip(phase+z['delta'],0,1))
            for k,array in target.items():
                array[:,dy::3,dx::3]=z[k][:,30:-30,30:-30]
    return target

def verify(live):
    e,_=d.components()
    probe=d.isolate(parity_pixel)
    probe.e=e
    with tempfile.TemporaryDirectory(dir=d.WORK)as tmp:
        td=Path(tmp)
        env,spec=probe.compile_probe(td,d.MODEL,d.LABEL)
        if spec!=live['spec'] or e.sha(td/'cpu')!=live['files']['cpu']:raise ValueError('installed identity')
        net=pnet.load(d.MODEL)
        names,widths=native_pixel.layout(net.version)
        n,h,w=2,113,197
        a=np.random.default_rng(391).integers(0,256,(n,h,w,4),dtype='u1')
        a[1,:,:,:3]=200
        a[1,::4,:,:3]=18
        a[1,:,67:83,:3]=2
        x=floats(a[:,:,:,:3])
        ref=phases(x,net,names,widths)
        raw=sp.check_output([td/'cpu',d.MODEL,str(w),str(h),'layers'],input=x.tobytes(),env=env)
        arrays=np.frombuffer(raw,'<f4').reshape(n,-1)
        cpu={k:y.reshape(n,h,w,c)for k,y,c in zip(names,np.split(arrays,np.cumsum(widths[:-1])*h*w,axis=1),widths)}
        def shader(data,mode):
            p=sp.run([td/'gl',d.MODEL,str(w),str(h),mode],input=data[:,::-1].tobytes(),env=env,cwd=td,
                     capture_output=True,check=True,timeout=180)
            return p.stdout,p.stderr.decode().strip()
        trace,renderer=shader(np.concatenate((x,np.ones_like(x[:,:,:,:1])),axis=-1),'trace')
        gpu=np.frombuffer(trace,'<f4').reshape(n,-1,h,w,4)[:,:,::-1].transpose(0,2,3,1,4).reshape(n,h,w,-1)
        gpu=dict(zip(names,np.split(gpu[:,:,:,:sum(widths)],np.cumsum(widths[:-1]),axis=-1)))
        rgba=np.frombuffer(shader(a,'screen')[0],'u1').reshape(a.shape)[:,::-1]
        layers={k:dict(torch_cpu=probe.errors(ref[k],cpu[k]),torch_gl=probe.errors(ref[k],gpu[k]),
                       cpu_gl=probe.errors(cpu[k],gpu[k]))for k in names}
        failed=[k for k in names if not all(probe.passed(v)for v in layers[k].values())]
        alpha=np.array_equal(a[:,:,:,3],rgba[:,:,:,3])
        rgb8=int(np.abs(codes(ref['y']).astype('i2')-rgba[:,:,:,:3]).max())
        previous=pnet.infer(net,x)
        return dict(spec=spec,package=live['package'],renderer=renderer,probe=e.sha(Path(__file__)),
             phase_count=9,source_step=3,extent=90,shape=list(a.shape),inputs=e.digest(a.tobytes()),
             layers=layers,first_failure=failed[0]if failed else None,alpha=alpha,rgb8_peak=rgb8,
             original_stride_peak=float(abs(previous-ref['y']).max()),passed=not failed and alpha and rgb8<=1)

if __name__=='__main__':
    result=verify(json.loads(Path(sys.argv[1]).read_bytes()))
    with Path(sys.argv[2]).open('xb')as f:f.write(d.runner.encode(result))
    print(result['passed'],result['first_failure'],result['rgb8_peak'])
    if not result['passed']:raise SystemExit(2)
