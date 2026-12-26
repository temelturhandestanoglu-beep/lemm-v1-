"""Slow and integer pan probes of both phase orders. No GPU, actual game, or trained network."""
import quiet as q
from pathlib import Path
import hashlib,argparse,importlib.util,sys,json
import numpy as np
SPEEDS=(.125,.25,.375,.5,.625,.75,1.,2.)
METHODS=('v3','raw','both','center','blend')
ORIGINAL=q.offset

def sweep(speed,operator,candidate):
    # Same 8 moving + 8 parked frames as quiet.py, with analytic source updates.
    q.offset=lambda scene,t:ORIGINAL('pan_1',t)*speed
    acc={name:q.Acc() for name in METHODS};history=[None,None]
    even=np.zeros((2,len(METHODS),int(q.CORE.sum()),3))
    output_delta=np.zeros((len(METHODS),q.T))
    for t,ref in enumerate(q.trace('pan_sub',operator)):
        x,trust,age,mv,dx,first,both,target=ref
        frame=[]
        for phase in q.PHASES:
            args,history[phase]=q.observed(ref,t,phase,operator,'pan_sub',history[phase])
            x,a,b,u=args[:4]
            if speed in (1.,2.):np.testing.assert_allclose(b[q.CORE],both[q.CORE],atol=1e-12,rtol=0)
            responses=[b+u]+[getattr(candidate,m)(*args) for m in METHODS[1:]]
            for y in responses:
                assert y.shape==x.shape and np.isfinite(y).all() and y.min()>=-1e-7 and y.max()<=1+1e-7
            frame.append(responses)
        if t<2:continue
        # phase, method, y, x, RGB
        err=np.array(frame)-target
        for j,name in enumerate(METHODS):
            v=err[:,j];r=acc[name].rms
            r('rgb',v[:,q.CORE]);r('phase',v[1,q.CORE]-v[0,q.CORE])
            r('from_v3',(v-err[:,0])[:,q.CORE])
            r('from_raw',(v-err[:,1])[:,q.CORE])
            edge=np.diff(v@q.L,axis=2)
            r('edge_X',edge[:,q.ADJ]);r('boundary16',edge[:,q.SEAM])
            acc[name].peak('worst16',edge[:,q.SEAM])
            if t<3:continue
            moved=np.stack([q.shift(z,dx) for z in last[:,j]]) if dx else last[:,j]
            delta=(v-moved)[:,q.CORE]
            r('temporal',delta);r('color_temporal',delta[:,:,[0,2]]-delta[:,:,1,None])
            acc[name].peak('jump',delta)
            even[:,j]+=(-1)**t*delta
            if t in (9,10,17,18,25,26):r('start_stop',delta)
            if t in (9,17,25):r('transition',delta)
            if t in (9,25):r('brake',delta)
            if t==17:r('restart',delta)
            if t not in (9,10,17,18,25,26):r('cruise' if dx else 'rest',delta)
            output_delta[j,t]=255*np.sqrt(np.mean(delta*delta))
        last=err
    for j,name in enumerate(METHODS):
        acc[name].rms('alternating',even[:,j]/(2*(q.T-3)))
    q.offset=ORIGINAL
    results={n:a.finish() for n,a in acc.items()}
    for j,n in enumerate(METHODS):
        k=int(np.argmax(output_delta[j]))
        results[n].update(peak_frame=k,peak_frame_error=float(output_delta[j,k]))
    if speed==.375:
        # Compare all shared quantities against the original independent .375 probe.
        reference=q.run_pair('pan_sub',operator,candidate.both)
        for name,key in [('v3','v3'),('both','candidate')]:
            for k in ('rgb','phase','edge_X','boundary16','worst16','temporal','color_temporal','jump','start_stop','alternating'):
                assert abs(results[name][k]-reference[key][k])<1e-10,(operator,name,k)
    return results

def load(p):
    sys.path.insert(0,str(p.parent))
    spec=importlib.util.spec_from_file_location('external_pan',p)
    mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
    for name in METHODS[1:]:
        if not callable(getattr(mod,name,None)):raise ValueError('Missing '+name)
    return mod

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--candidate',type=Path,required=True)
    p.add_argument('--out',type=Path,default=Path('slowpan.json'))
    a=p.parse_args();src=a.candidate.resolve();candidate=load(src)
    # At two pixels/frame, the source operator, carried increments and inverse
    # warp can touch clamped values beyond the 6-column margin of the slow-only
    # probe. Use the same 12-column safety margin at every speed.
    q.CORE=(q.R>=5)&(q.R<q.H-5)&(q.C>=12)&(q.C<q.W-12)
    q.ADJ=q.CORE[:,1:]&q.CORE[:,:-1]
    q.SEAM=q.ADJ & (q.C[:,1:]%16==0)
    results={};summary={}
    for s in SPEEDS:
        r=results[str(s)]={op:sweep(s,op,candidate) for op in q.MODELS}
        summary[str(s)]={metric:{name:sum(v[name][metric] for v in r.values())/len(r) for name in METHODS}
                         for metric in r['wide']['v3'] if metric!='peak_frame'}
        print(s,*[k+' '+','.join(f'{v:.5f}' for v in summary[str(s)][k].values()) for k in ('temporal','start_stop','phase')],flush=True)
    counts={}
    for metric in ('rgb','phase','edge_X','boundary16','temporal','color_temporal','jump','start_stop','transition','brake','restart','cruise','rest','alternating'):
        counts[metric]={}
        for base in ('v3','raw'):
            item=counts[metric][base]={}
            for name in METHODS:
                ds=[op[name][metric]-op[base][metric] for v in results.values() for op in v.values()]
                item[name]=dict(better=sum(d< -1e-8 for d in ds),worse=sum(d>1e-8 for d in ds),worst_increase=float(max(ds)))
    info=dict(roi=[12,5,76,41],methods=METHODS,operators=q.MODELS,phases=q.PHASES,length=q.T,speeds=SPEEDS,
              cases=len(q.PHASES)*len(q.MODELS)*len(SPEEDS)*q.T,
              scored=len(q.PHASES)*len(q.MODELS)*len(SPEEDS)*(q.T-2),
              sha256={z.name:hashlib.sha256(z.read_bytes()).hexdigest() for z in [src,Path(q.__file__),Path(__file__)]},
              results=results,summary=summary,counts=counts)
    a.out.write_text(json.dumps(info,indent=2,allow_nan=False)+'\n')
if __name__=='__main__':main()
