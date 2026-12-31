"""Full-frame linear RGB scores from decoded sRGB8. Development use only."""
from pathlib import Path
import argparse,gzip,json,subprocess,shutil,tempfile
import numpy as np
import torch
import pnet,fast,spatial,game_target
from game.proof import codes,floats
from identity import sha,digest,encode
from client import exclusive
from . import acquire as a


def avg(z):
    return float(z.mean(dtype=np.float64)) if z.size else None


def distribution(g):
    if not np.isfinite(g).all() or g.min()<0 or g.max()>1:raise ValueError("invalid selector")
    return dict(mean=avg(g),sd=float(g.std()),zero=avg(g==0),one=avg(g==1),
                percentiles=np.percentile(g,[0,5,50,95,100]).tolist(),
                histogram=np.histogram(g,bins=10,range=(0,1))[0].tolist())


def thresholds(s):
    single,normal=s['single'],s['normal']
    margins=dict(T=single['Y_T']-single['X_T'],L=single['Y_L']-single['X_L'],
                 Taa_X=normal['Y_T']-normal['X_T'],Taa_F=normal['Y_T']-normal['F_T'])
    return dict(delta=margins,max_allowed=.001,status='KALDI' if max(margins.values())>.001 else 'BELİRSİZ')


def validate(r):
    hashes=r['hashes']
    pairs=['XD','DE','XE','XB','TU']+(['XN','LT'] if r['lighting']=='normal' else [])
    if any(hashes[i]!=hashes[j] for i,j in pairs):raise ValueError('wrong reference')
    if r['camera'][-1]!=0 or not r['presented'] or r['cpu_code_max']>1:
        raise ValueError('wrong camera, presentation or model')
    if r['valid']!=bool(r['visible_center']>=64):raise ValueError('visibility')


def summary(rows):
    if not rows:raise ValueError('no frames')
    for r in rows:validate(r)
    result={}
    for mode in ('single','normal'):
        levels=[]
        for name in a.STANDARD:
            group=[r for r in rows if r['lighting']==mode and r['level']==name]
            if [r['play'] for r in group]!=[18,34,52] or len(set(r['tick'] for r in group))!=3:
                raise ValueError('incomplete paired sample')
            levels.append([r['metrics'] for r in group])
        result[mode]={k:float(np.mean([[q[k] for q in g] for g in levels])) for k in levels[0][0]}
    return result


def invoke(args,x):
    raw=subprocess.check_output(args,input=x.tobytes(),timeout=90)
    out=np.frombuffer(raw,'<f4')
    if not np.isfinite(out).all():raise ValueError("nonfinite CPU")
    return out


def layers(home,b,x):
    args=[home/'cpu',b.MODELS['Y'],'320','180']
    values=invoke([*args,'layers'],x)
    spec=dict(f=27,direct=3,film=3,raw=1,gate=1,delta=3,pre=3,y=3)
    v=b.meta['version']
    if v>=17:spec.update(raw=3,gate=3,free=3)
    pos=0
    z={}
    for k,c in spec.items():
        n=x.shape[0]*x.shape[1]*c
        z[k]=values[pos:pos+n].reshape(*x.shape[:2],c)
        pos+=n
    if pos!=len(values) or not np.array_equal(invoke(args,x),z['y'].ravel()):
        raise ValueError('layer observer mismatch')
    return z,args


def references(home,b):
    nets={k:(fast.decode if k=='F' else spatial.decode)(b.MODELS[k].read_bytes()) for k in ('s32','g32','F')}
    net=pnet.load(b.MODELS['Y'])
    def calc(x):
        if any(sha(p)!=b.PINS[k] for k,p in b.MODELS.items()):raise ValueError("changed model")
        out={k:spatial.predict(m,x[None])[0] for k,m in nets.items()}
        for k in ('r42','r50','r52'):
            out[k]=invoke([home/'cpu17',b.MODELS[k],'320','180'],x).reshape(x.shape)
        z,args=layers(home,b,x)
        out['cpu']=z['y']
        for key in ('mean','zero','one','shuffle','center'):
            out[key]=pnet.infer(net,x,key)
        if net.version>=20:out['nores']=pnet.infer(net,x,'nores')
        y=pnet.infer(net,x)
        diff=np.abs(z['y']-y)
        checks=dict(max=float(diff.max()),p99=float(np.quantile(diff,.99)))
        if checks['max']>5e-5 or checks['p99']>1e-5:raise ValueError('training/CPU mismatch')
        if any(not np.isfinite(v).all() or v.min()<0 or v.max()>1 for v in out.values()):
            raise ValueError('reference range')
        return z,{k:codes(v) for k,v in out.items()},checks
    return calc


def region_scores(mask,y,x,t):
    return dict(n=int(mask.sum()),Y=avg(abs(y-t)[mask]),X=avg(abs(x-t)[mask]),
                effect=avg(abs(y-x)[mask]))


def direction(y,x,t):
    err=np.abs(y-t).mean(-1)-np.abs(x-t).mean(-1)
    return dict(better=avg(err<0),worse=avg(err>0),same=avg(err==0),
                gain=avg(np.maximum(-err,0)),loss=avg(np.maximum(err,0)))


def measure(rec,images,predict,movie=None):
    x,y,z,p=(images[k] for k in 'XYZP')
    u=floats(x)
    layers,controls,cpu=predict(u)
    delta=abs(y.astype('i2')-controls['cpu'])
    rec['cpu_code_max']=int(delta.max())
    rec['cpu_diff']=cpu
    rec['presented']=bool(np.array_equal(z,p))
    rec['visible_center']=int(((x!=y).any(2)&(y==z).all(2)&(z==p).all(2))[45:135,80:240].sum())
    rec['valid']=rec['visible_center']>=64
    validate(rec)
    rec['hud_n']=int((y!=z).any(2).sum())
    rec['Y_center96']=int((x!=y).any(2)[42:138,112:208].sum())
    pred={'X':x,'Y':y,**controls}
    rec['same_as_Y']={k:avg((y==v).all(-1)) for k,v in pred.items()}
    rec['outputs']={k:digest(v.tobytes()) for k,v in pred.items()}
    rec['gate']=distribution(layers['gate'])
    rec['intermediate']={k:digest(v.tobytes()) for k,v in layers.items()}
    first=layers['gate']
    rec['mean_intervention']=dict(gate_range=float(np.ptp(first)),first_tensor='gate',
        changed_cpu_rgb8=avg((controls['cpu']!=controls['mean']).any(2)),
        clipped=avg((layers['pre']<0)|(layers['pre']>1)))
    t,l=(floats(images[k]).reshape(180,2,320,2,3).mean((1,3)) for k in 'TL')
    n=floats(images['N'])
    cap=lambda q:abs(q).max(-1)
    inside=(cap(t-l)>=.01)&(cap(l-u)<=.01)&(cap(t-n)<=.01)
    neutral=(cap(n-u)==0)&(cap(t-l)==0)
    lum=game_target._luma
    edge=np.ptp(np.lib.stride_tricks.sliding_window_view(np.pad(lum(u),1,mode='edge'),(3,3)),axis=(-1,-2))>=.1
    if not 64<=edge.sum()<=edge.size-64:raise ValueError('edge support')
    if rec['lighting']=='single' and (not inside.any() or not neutral.any()):raise ValueError('light support')
    yy=floats(y)
    row={}
    for k,q in pred.items():
        v=floats(q)
        for label,target in [('T',t),('N',n),('L',l)]:
            row[k+'_'+label]=avg(abs(v-target))
        row[k+'_lighting']=avg(abs((v-u)-(t-l)))
        for j,mask in [('inside',inside),('neutral',neutral)]:
            if mask.any():row[k+'_T_'+j]=avg(abs(v-t)[mask])
        stats=game_target._metrics(v,t,edge)
        for tag in ('chroma','texture','edges','flat','clip'):
            row[k+'_'+tag]=stats[tag]
        row[k+'_effect']=avg(abs(v-u))
        row[k+'_edge_gradient']=float(np.mean([avg(abs(np.diff(lum(v)-lum(t),axis=axis))) for axis in (0,1)]))
    rec['metrics']=row
    rec['effect_T']={k:direction(yy,floats(pred[k]),t) for k in ('X','mean','r42','r50','r52')}
    j,i=np.indices(edge.shape)
    border=(i<4)|(j<4)|(i>=316)|(j>=176)
    masks=dict(inside=inside,neutral=neutral,edge=edge,flat=~edge,border=border,
               tile=(i%32<2)|(j%32<2),corner=((i<16)|(i>=304))&((j<16)|(j>=164)),
               hud=(y!=z).any(2),center96=(abs(i-159.5)<48)&(abs(j-89.5)<48))
    rec['regions']={k:region_scores(m,yy,u,t) for k,m in masks.items()}
    rec['unavailable']=['stone','skin','metal','shadow','object motion','true occlusion']
    if movie is not None:movie.add(rec,pred,t,layers['gate'])
    return rec


def run(model,label,out,tracks=False,movie=None):
    torch.set_num_threads(1)
    a.WORK.mkdir(parents=True,exist_ok=True)
    if out.exists() or out.is_symlink() or out.parent.resolve()!=a.WORK.resolve():
        raise ValueError("new isolated output required")
    if shutil.disk_usage(a.WORK).free<100*1024**2:raise OSError("low space")
    rows=[]
    with tempfile.TemporaryDirectory(dir=a.WORK) as d:
        home=Path(d)
        b=a.build(home,model.resolve(),label)
        predict=references(home,b)
        print('built',flush=True)
        schedule=[(k,mode) for mode in (False,True) for k in a.STANDARD]
        if tracks:schedule.extend((k,True) for k in a.TRACK)
        for level,both in schedule:
            with tempfile.TemporaryDirectory(dir=home) as tmp:
                folder=Path(tmp)
                with exclusive(timeout=480):
                    with a.base.g.display(a.base.g.env(a.base.SDK,folder/'server'),folder/'display',800,600) as display:
                        b.launch(home,folder,display,level,both)
                for rec in a.capture(folder,b,level,both):
                    rows.append(measure(rec,a.images(folder,rec),predict,movie))
                print(level,rows[-1]['lighting'],len(rows),rows[-1]['metrics']['Y_T'],flush=True)
        s=summary(rows)
        result=dict(meta=b.meta,rows=rows,summary=s,limits=thresholds(s),open_development=True,
            acceptance=False,visible=all(r['valid'] for r in rows),script=sha(__file__),
            plan=sha(a.HERE/'PLAN.md'),tracks=tracks)
        if movie is not None:movie.save()
        with out.open('xb') as f:f.write(gzip.compress(encode(result),mtime=0))
        print(result['limits'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for a1 in ('model','label','output'):p.add_argument(a1)
    p.add_argument('--tracks',action='store_true')
    args=p.parse_args()
    run(Path(args.model),args.label,Path(args.output),args.tracks)
