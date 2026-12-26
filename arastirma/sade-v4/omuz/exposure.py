"""Independent deterministic test of a receding edge crossing three textures under shared exposure changes."""
import argparse, hashlib, importlib.util, json, os, sys
from pathlib import Path
for name in ('OMP_NUM_THREADS','MKL_NUM_THREADS','OPENBLAS_NUM_THREADS'):
    os.environ[name]='1'
import numpy as np
HERE=Path(__file__).resolve().parent
SURFACES=('cloth','mosaic','wire')
LIGHTS=('hold','ramp','rise','fall')
COLORS=('amber','cyan')
WARM=4
COVER=3
AGES=6
# Each of four cohorts starts when the object's left edge moves 9 pixels right.
WIDTH=9
X=25+np.arange(4*WIDTH)
Y=np.stack([np.arange(start,start+6) for start in (6,20,34)])
RELEASE=(X-25)//WIDTH
EDGE=(X-25)%WIDTH>=7
INNER=(X-25)%WIDTH<2
TOTAL=WARM+COVER+int(RELEASE.max())+AGES

def module(path,name):
    spec=importlib.util.spec_from_file_location(name,path)
    inst=importlib.util.module_from_spec(spec)
    sys.modules[name]=inst
    spec.loader.exec_module(inst)
    return inst

def picture(q,t,light,colour):
    x,y=q.C,q.R
    cloth=(19+2.7*np.cos(1.11*x+.45*y)+2.4*np.sin(.51*x-1.6*y))[...,None]*[1.16,1.,.88]
    tile=(34+16*((x//6+y//5)%2)-6*((x%6==0)|(y%5==0)))[...,None]*[.83,1.,1.15]
    wire=(15+37*((x+2*y)%11==0)+3*np.sin(.46*x))[...,None]*[1.,.93,1.14]
    wall=np.where((y<16)[...,None],cloth,np.where((y<30)[...,None],tile,wire))
    # Illuminant and background change identically in all three streams.
    u={'hold':.25,'ramp':np.clip((t+1)/6.,0.,1.),'rise':float(t>=1),'fall':float(t<1)}[light]
    wall=wall*(.80+.96*u)+[2.,3.,1.]
    if colour is not None and t>=-COVER:
        edge=25+WIDTH*max(0,t+1)
        rgb=np.array([126.,59.,15.] if colour=='amber' else [10.,78.,129.])
        front=rgb*(.84+.27*u)+3.*np.sin(.8*(x-edge)-.22*y)[...,None]
        wall=np.where((x>=edge)[...,None],front,wall)
    assert 0.<wall.min() and wall.max()<255.
    return np.rint(wall)/255.

def cut(rgb):
    # Gather exactly 3 surfaces x 6 rows x 36 columns for each leading axis.
    return rgb[...,Y[...,None],X,:]

def collect(d,op,phase,light,colour):
    past=prior=None
    frames=[];inputs=[];targets=[]
    for i in range(TOTAL):
        t=i-WARM-COVER
        x=picture(d.q,t,light,colour)
        args,past=d.step(x,op,(i+phase)%2,0.,past)
        if colour is None:
            prior=d.verify_state(args,op,i,phase,prior,past)
        if t>=-1:inputs.append(cut(255.*x))
        if t<0:continue
        frames.append(cut(d.evaluate(args)))
        if colour is None:
            ref=x
            for _ in range(3):ref=d.q.model(ref,op)
            targets.append(cut(255.*ref))
    return np.stack(frames),np.stack(inputs),np.stack(targets) if targets else None

def ages(a):
    # Input shape: time, method, surface, row, column, channel.
    return np.stack([np.concatenate([a[k+j,...,k*WIDTH:(k+1)*WIDTH,:] for k in range(4)],axis=-2) for j in range(AGES)])

def average(a):
    return np.mean(a,axis=(0,2,3,4))

def rms(a):return np.sqrt(average(a*a))

def measures(d,err,direction,target):
    # Input shape: age, method, row, column, channel.
    assert err.shape[0]==6 and err.shape[2:]==(6,36,3)
    diff=np.diff(err,axis=0)
    color=err[...,[0,2]]-err[...,1:2]
    old,opp=d.axis(err,direction)
    stats=dict(rms=rms(err),color=rms(color),step=rms(diff),color_step=rms(np.diff(color,axis=0)),
               away=average(np.maximum(0.,.5*(abs(diff)+np.diff(abs(err),axis=0)))),
               old=average(old[...,None]),overshoot=average(opp[...,None]),
               edge=rms(err[...,EDGE,:]),interior=rms(err[...,INNER,:]),
               target=rms(target),target_step=rms(np.diff(target,axis=0)),last=rms(err[-1:]))
    return {k:v.tolist() for k,v in stats.items()}

def compare(d,clean,covered):
    control,x,ref=clean
    output,z,_=covered
    # Prove the exact last covered time and all subsequent equal inputs, column by column.
    changed=np.any(z!=x,axis=-1)
    expected=(np.arange(-1,9)[:,None]<RELEASE)
    np.testing.assert_array_equal(changed,np.broadcast_to(expected[:,None,None,:],changed.shape))
    direction=ages((z-x)[:-1,None])[0,0]
    assert np.min(np.linalg.norm(direction,axis=-1))>0.
    results={name:{} for name in SURFACES}
    for typ,op in [('raw',np.asarray),('rounded',np.rint)]:
        e=ages(op(output)-op(control))
        target=ages(op(output)-op(ref[:,None]))
        np.testing.assert_array_equal(e[-1],0.)
        for k,name in enumerate(SURFACES):
            results[name][typ]=measures(d,e[:,:,k],direction[k],target[:,:,k])
    return results

def validate(d):
    assert [int(EDGE.sum()),int(INNER.sum())]==[8,8] and not np.any(EDGE&INNER)
    time=np.broadcast_to(np.arange(9)[:,None,None,None,None,None],(9,1,3,6,36,3))
    np.testing.assert_array_equal(ages(time)[:,0,0,0,:,0],np.arange(6)[:,None]+RELEASE)
    probe=np.broadcast_to(np.array([[6,0,0,0,0,0],[1,0,1,0,1,0]],float).T[:,:,None,None,None],(6,2,6,36,3))
    res=measures(d,probe,np.array([1.,1.,1.]),0.*probe)
    for k,target in [('away',[0.,.4]),('step',[6./np.sqrt(5.),1.]),('old',[1.,.5]),('color',[0.,0.]),('target',[0.,0.])]:
        np.testing.assert_allclose(res[k],target,atol=1.e-12,rtol=0.)
    # Identical input after exposure changes implies identical outputs absent the occluder.
    f=collect(d,d.q.MODELS[0],0,'ramp',None)
    g=collect(d,d.q.MODELS[0],0,'ramp',None)
    for a,b in zip(f,g):np.testing.assert_array_equal(a,b)

def stats(d,rows):
    mean=d.combine(rows)
    worse={}
    for typ,group in mean.items():
        worse[typ]={}
        for k in group:
            data=np.array([row[typ][k]for row in rows])
            worse[typ][k]=np.sum(data>data[:,:1]+1.e-10,axis=0).tolist()
    return dict(n=len(rows),mean=mean,worse=worse)

def main():
    if not __debug__:raise RuntimeError('Assertions must be enabled.')
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root',type=Path,default=HERE.parent)
    cli.add_argument('--candidate',type=Path)
    cli.add_argument('--batch',default='batch')
    cli.add_argument('--out',type=Path,default=Path('evidence/exposure.json'))
    cli.add_argument('--smoke',action='store_true')
    a=cli.parse_args()
    root=a.root.resolve()
    files={'script':Path(__file__),'directional':root/'bagimsiz/directional.py','quiet':root/'koruma/quiet/quiet.py'}
    d=module(files['directional'],'exposure_pair')
    d.q=d.load(files['quiet'],'exposure_quiet')
    d.selfcheck()
    d.batch=lambda t:{}
    if a.candidate:
        files['candidate']=a.candidate.resolve()
        d.batch=getattr(d.load(files['candidate'],'exposure_app'),a.batch)
    validate(d)
    cases={}
    for op in d.q.MODELS[:1] if a.smoke else d.q.MODELS:
        for phase in ((0,) if a.smoke else (0,1)):
            for light in LIGHTS:
                clean=collect(d,op,phase,light,None)
                for color in COLORS:
                    covered=collect(d,op,phase,light,color)
                    for surface,row in compare(d,clean,covered).items():
                        key=f'{surface}/{light}/{color}/{op}/{phase}'
                        assert key not in cases
                        cases[key]=row
            print(op,phase,len(cases),'passed',flush=True)
    if a.smoke:return
    flat=list(cases.values())
    assert len(flat)==96
    def by(index,labels):
        return {k:stats(d,[row for tag,row in cases.items() if tag.split('/')[index]==k])for k in labels}
    counts=dict(cases=96,stream_pairs=32,streams=48,steps=48*TOTAL,points_per_case=216,
                edge_points=48,interior_points=48,ages=6,transitions=5)
    result=dict(names=d.NAMES,counts=counts,hash={k:hashlib.sha256(v.read_bytes()).hexdigest()for k,v in files.items()},
                batch=a.batch,by_surface=by(0,SURFACES),by_light=by(1,LIGHTS),cases=cases,**stats(d,flat))
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,allow_nan=False,separators=(',',':'))+'\n')
    print(counts,d.NAMES)
    for k in ['rms','color','step','away','target']:
        print(k,np.round(result['mean']['raw'][k],5),result['worse']['raw'][k])

if __name__=='__main__':main()
