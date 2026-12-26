"""Glide at 3.00. Swap the two neighbourhood statistics after history update, without feeding results back."""
from pathlib import Path
import argparse, sys, json, os, hashlib
sys.dont_write_bytecode=True
for name in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS'):os.environ[name]='1'
import numpy as np
HERE=Path(__file__).resolve().parent
NAMES=['V3','fixed','N','M','NM']
def cells(inputs,idx):
    x,A,B,_,slot,other,own,trust,age,mv=inputs
    return c.around(other if slot else A-x)[idx], c.around(x)[idx]

def evaluate(t,idx,fixed):
    # The N, M intervention changes only external samples, even when the centre evolves naturally.
    x,A,B,_,slot,other,past,trust,age,mv=t
    n,m=cells(t,idx)
    n0,m0=fixed
    rep=lambda z:np.broadcast_to(z[idx],(4,*n.shape))
    assert np.all((x[idx]@np.array([.25,.5,.25]))<=28/255.) # ridge multiplier = 1
    assert np.all(age[idx]==0.) and np.all(trust[idx]==1.) and np.all(mv[idx]==0.)
    output=c.pic(rep(x),rep(A),rep(B),np.stack([n0,n,n0,n]),np.stack([m0,m0,m,m]),
                 slot=slot,past=rep(past))['glide']
    v3=(B+d.q.boost(x,A,B))[idx]
    z=np.concatenate([v3[None],output])
    assert z.min()>=0 and z.max()<=1 and np.isfinite(z).all()
    return z*255

def run(hz,op,phase):
    q=d.q
    if hz:
        wall=h.panel(q);lane=np.isin(q.R,h.TRACK);idx=(h.ROW[:,None,None],h.COL)
        at=h.WHEN[:,:,None,:]; T=h.T
    else:
        wall=f.panel(q);lane=np.isin(q.C,f.X+f.SIDE);idx=(f.Y[None,None,:],f.X[:,None,None])
        at=f.TIMES[:,:,None,:]; T=f.T
    assert not lane[idx].any()
    states=[None]*3
    traces=[]
    for i in range(T):
        inputs=[]
        frames=[wall]+([h.paint(wall,i,p) for p in (h.RGB[:,0],h.RGB[:,1])] if hz else
                       [f.paint(wall,i,p) for p in f.RGB])
        np.testing.assert_allclose(frames[1]@q.L,frames[2]@q.L,rtol=0,atol=5e-16)
        for j,img in enumerate(frames):
            t,states[j]=d.step(img,op,(i+phase)%2,0.,states[j])
            inputs.append(t)
        blank=inputs[0]
        inputs=inputs[1:]+[f.hold(v,blank,lane) for v in inputs[1:]]
        fixed=cells(blank,idx)
        for v in inputs[2:]:
            for k in [0,1,2,5,6,7,8,9]:np.testing.assert_array_equal(v[k][idx],blank[k][idx])
        traces.append(np.stack([evaluate(v,idx,fixed) for v in inputs]))
    data=np.take_along_axis(np.stack(traces),at[:,None,None,:,:,:,None],axis=0)
    assert np.array_equal(data[:,2,1],data[:,3,1])
    return data,at

def calculate(z,slot,hz,isolated):
    # Time x arm x point x opponent component. Measure signed interactions before taking RMS.
    col=z[...,[0,2]]-z[...,1:2]
    s=np.diff(col,axis=0)
    rms=lambda z:np.sqrt((z*z).mean(axis=(0,2,3)))
    large=np.max(abs(s),axis=-1)>1.+1e-10
    quiet=np.max(abs(s[:,0:1]),axis=-1)<1e-10
    interaction=s[:,4:5]-s[:,3:4]-s[:,2:3]+s[:,1:2]
    pred=s[:,1:2]+(s[:,3:4]-s[:,1:2])+(s[:,2:3]-s[:,1:2])+interaction
    np.testing.assert_allclose(pred,s[:,4:5],atol=1e-11,rtol=0.)
    first_free=1 if hz else 2
    after=col[f.AGES==first_free][0]
    if isolated:
        np.testing.assert_allclose(col[:,:2],0.,rtol=0.,atol=1e-10)
        np.testing.assert_array_equal(after[1],after[3])
        np.testing.assert_array_equal(after[2],after[4])
    metrics=dict(step=rms(s),new_over1=(large&quiet).sum(axis=(0,2)),interaction=rms(interaction)[0],
                 lower_without_M=(rms(s)[2]<rms(s)[4]-1.e-10),lower_without_N=(rms(s)[3]<rms(s)[4]-1.e-10))
    for kind in (0,1):
        pick=slot[f.AGES==first_free][0]==kind
        if pick.any():
            for lag in range(3):
                a=col[f.AGES==first_free+lag][0][:,pick,:]
                if isolated:
                    np.testing.assert_array_equal(a[1],a[3])
                    np.testing.assert_array_equal(a[2],a[4])
                    if lag>=2 or (lag==1 and kind==1):np.testing.assert_allclose(a,0.,atol=1e-10,rtol=0.)
                metrics[f'exit{kind}_{lag}']=np.sum(a*a,axis=(1,2))
            metrics['points'+str(kind)]=int(pick.sum())
    return metrics

def summary(rows):
    mean=lambda k:np.mean([r[k]for r in rows],axis=0).tolist()
    total=lambda k:np.sum([r[k]for r in rows if k in r],axis=0)
    out=dict(cases=len(rows),step=mean('step'),new_over1=total('new_over1').tolist(),interaction=mean('interaction'),
             lower_without_M=int(total('lower_without_M')),lower_without_N=int(total('lower_without_N')))
    for slot in ('0','1'):
        count=total('points'+slot)
        assert count>0
        out['exit'+slot]=[np.sqrt(total(f'exit{slot}_{lag}')/(2*count)).tolist() for lag in range(3)]
        out['points'+slot]=int(count)
    return out

def study(hz):
    name='transverse' if hz else 'filament'
    previous=base/'evidence'/(name+'.json')
    saved=json.loads(previous.read_text()) if previous.exists() else None
    labels=list(h.PAIRS) if hz else ['vertical']
    result={}
    for op in d.q.MODELS:
        for phase in (0,1):
            data,at=run(hz,op,phase)
            for label,fn in [('raw',lambda x:x),('fp16_rgb8',f.rounded)]:
                z=fn(data)
                for j,mode in enumerate(('normal','isolated')):
                    diff=z[:,2*j]-z[:,2*j+1]
                    for i,edge in enumerate(f.EDGE):
                        tag=mode+'/'+('edge' if edge else 'inside')
                        for k,pair in enumerate(labels):
                            key=f'{tag}/{f.SIDE[i]}/{f.DY[i]}/{op}/{phase}'+('/'+pair if hz else '')
                            rows=result.setdefault(label,{}).setdefault(tag,{})
                            assert key not in rows
                            t=calculate(diff[:,:,i,k],(at[:,i,0]+phase)%2,hz,j==1)
                            if saved:
                                prev=saved['cases'][key][label]['hue']
                                for met in ('step','new_over1'):
                                    np.testing.assert_allclose(t[met][[0,4]],np.asarray(prev[met])[[0,saved['names'].index('glide')]],rtol=0.,atol=1e-10)
                            rows[key]=t
    groups={}
    for label,tags in result.items():
        out=groups[label]={}
        for tag,rows in tags.items():
            assert len(rows)==16*len(labels)
            merged=summary(list(rows.values()))
            if hz:
                merged['by_pair']={key:summary([r for k,r in rows.items() if k.endswith('/'+key)])for key in labels}
            out[tag]=merged
            if label=='fp16_rgb8':
                print(name,tag,np.round(merged['step'],5),round(merged['interaction'],5),merged['new_over1'],merged['lower_without_M'],merged['lower_without_N'],np.round(merged['exit1'],5))
    return groups

if __name__=='__main__':
    if not __debug__:raise RuntimeError("Assertions required")
    p=argparse.ArgumentParser()
    p.add_argument('--root',type=Path,default=HERE.parent)
    p.add_argument('--out',type=Path,default=HERE/'evidence/diagnostic.json')
    args=p.parse_args(); root=args.root.resolve()
    base=root/'omuz';sys.path.insert(0,str(base))
    import filament as f, transverse as h, candidates as c
    f.check()
    d=f.load(root/'bagimsiz/directional.py')
    d.q=d.load(root/'koruma/quiet/quiet.py','quiet_factor')
    hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest()for p in map(lambda m:Path(m.__file__),[f,h,c,d,d.q,sys.modules[__name__]])}
    report=dict(names=NAMES,sha256=hashes,vertical=study(False),horizontal=study(True))
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(report,allow_nan=False,separators=(',',':'))+'\n')
