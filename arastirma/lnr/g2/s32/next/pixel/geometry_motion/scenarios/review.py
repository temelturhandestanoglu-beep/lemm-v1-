"""Blind labels stay outside the GM model API."""
from pathlib import Path
from copy import deepcopy
import hashlib
import numpy as np
from field import probe
from . import studio as s


def digest(*arrays):
    h=hashlib.sha256()
    for a in arrays:h.update(np.ascontiguousarray(a).view('u1'))
    return h.hexdigest()


def hidden(net=None):
    """Rebuild the actual camera-space geometry for every old hidden dev case."""
    rows=[]
    for i,family in enumerate(probe.FAMILIES['dev']):
        rec=probe.recipe('dev',i)
        y,x=np.indices((probe.SIDE,probe.SIDE),dtype='d')-43.5
        pair=probe.pair('dev',i,'hidden')
        m=pair['mask']
        h=probe._surface(rec,x,y)[1]
        d=np.where(pair['emitter'],90.-rec['lamp_z'],90.-h).astype('f')
        fields=[pair['x'],np.stack([d,d]),np.zeros((2,*d.shape,2),'f'),np.stack([d,d]),np.stack([d,d])]
        # These are two separate static scenes with their own matching static depth histories.
        same=all(np.array_equal(*field) for field in fields)
        bound=float(abs(pair['t'][1]-pair['t'][0])[m].mean())/2
        row=dict(family=family,identical=same,pixels=int(m.sum()),floor=bound,observation=digest(*fields))
        if net is not None:
            import gmnet
            out=gmnet.infer(net,*fields)
            row['peak']=float(abs(out[0]-out[1]).max())
            row['error']=float(abs(out-pair['t'])[:,m].mean())
            if row['peak']!=0. or row['error']+1.e-7<bound:raise ValueError('observation paradox')
        rows.append(row)
    return dict(rows=rows,identical=sum(v['identical'] for v in rows),
                mean_l1_floor=float(np.mean([v['floor'] for v in rows])))


def projection(net):
    """Do the original controls at a distance have an effect at the same receiver?"""
    import gmnet
    pairs={}
    for distance in (30,60,90):
        row={}
        for kind in s.CONTROLS:
            q=s.control(kind,distance)
            x,d,v=q['x'],q['d'],q['v']
            prev=np.broadcast_to(d[0],d.shape)
            y=gmnet.infer(net,x,d,v,prev,d)
            mask=q['centre']
            change=(y[1]-y[0])[mask]
            target=(q['t'][1]-q['t'][0])[mask]
            row[kind]=dict(same_observation=all(np.array_equal(*a) for a in (x,d,v,prev)),
                           target=float(abs(target).mean()),response=float(abs(change).mean()),
                           peak=float(abs(change).max()),error=float(abs(change-target).mean()),
                           pixels=int(mask.sum()))
        pairs[str(distance)]=row
    return pairs


def counterfactual(net,remove):
    # V-dependent depth confidence must not survive removing either D or V.
    new=deepcopy(net)
    new.flags &= ~{'D':1|4,'V':2|4,'history':4,'far':0}[remove]
    if remove=='far':new.radius=0
    return new


def paired(rows,key,group):
    pairs=[q['interventions'][key][group] for q in rows]
    n=len(rows)
    a=np.array([q['gain'] for q in pairs])
    if not np.isfinite(a).all():raise ValueError('invalid development metric')
    draw=np.random.default_rng(2027).integers(0,n,(4000,n))
    ci=np.quantile(a[draw].mean(1),[.025,.975])
    return dict(families=n,min_support=min(q['n'] for q in pairs),mean=float(a.mean()),
                ci=ci.tolist(),worst=rows[a.argmin()]['name'],worst_gain=float(a.min()),
                support_ok=n>=8 and min(q['n'] for q in pairs)>=64)


def legacy_ages(q,y,y0,t,t0):
    e=(y-y0)-(t-t0)
    u=q['unit']
    signed=(e*u).sum(-1)
    ortho=np.linalg.norm(e-signed[...,None]*u,axis=-1)
    rows={}
    age=q['age']
    moving=np.linalg.norm(q['v0'],axis=-1)>.05
    defined=np.linalg.norm(u,axis=-1)>.9
    for label,span in (('1',age==1),('2',age==2),('3_6',(age>=3)&(age<7)),('7p',age>=7)):
        for k,m in (('all',span),('moving',span&moving),('static',span&~moving)):
            mask=m&defined
            fwd=np.maximum(0,signed[mask])
            rev=np.maximum(0,-signed[mask])
            row=dict(n=int(m.sum()),directional=int(mask.sum()),frames=int(m.any((1,2)).sum()))
            if m.any():
                row.update(abs=float(abs(e[m]).mean()),luma=float(abs(e[m]@[.2126,.7152,.0722]).mean()))
            if mask.any():
                row.update(forward=float(fwd.mean()),reverse=float(rev.mean()),orthogonal=float(ortho[mask].mean()),
                           forward_peak=float(fwd.max()),reverse_peak=float(rev.max()),
                           forward_p95=float(np.quantile(fwd,.95)),reverse_p95=float(np.quantile(rev,.95)))
            rows[label+'_'+k]=row
    return rows


def evaluate_one(net,variants,q,mode):
    import gmnet
    from game.proof import codes,floats
    transfer=(lambda a:floats(codes(a))) if mode=='srgb8' else (lambda a:a)
    x,t,t0=(transfer(q[k]) for k in ('x','t','t0'))
    def draw(model,suffix=''):
        d=q['d'+suffix]
        prev=np.concatenate((np.full_like(d[:1],np.nan),d[:-1]))
        return transfer(gmnet.infer(model,transfer(q['x'+suffix]),d,q['v'+suffix],prev,q['z'+suffix]))
    y=draw(net)
    y0=draw(net,'0')
    dynamic=(np.linalg.norm(q['v']-q['v0'],axis=-1)>.05)&q['object']
    masks=dict(edge=q['edge'],object=dynamic,reveal=q['age']>0,shadow=q['shadow']&~q['object'],
               stone=~q['object'],all=np.ones(q['age'].shape,bool))
    def summary(a):
        return {k:dict(n=int(m.sum()),frames=int(m.any((1,2)).sum()),
                       mae=float(abs(a[m]-t[m]).mean())) for k,m in masks.items()}
    full=summary(y)
    studies={}
    for key,model in variants.items():
        b=draw(model)
        study=summary(b)
        for k,m in masks.items():
            study[k].update(gain=study[k]['mae']-full[k]['mae'],effect=float(abs(y[m]-b[m]).mean()))
        studies[key]=study
    quality=legacy_ages(q,y,y0,t,t0)
    light=((y[5]-y[4])-(t[5]-t[4]))
    stop=((y[9]-t[9])-(y[10]-t[10]))
    return dict(X=summary(x),Y=full,interventions=studies,age=quality,output=digest(y,y0),
                light_change_error=float(abs(light).mean()),stop_error=float(abs(stop).mean()))


def evaluate(path):
    import gmnet,torch
    torch.set_num_threads(1)
    tag=gmnet.sha(path)
    net=gmnet.load(path)
    controls={k:counterfactual(net,k) for k in ('D','V','history','far')}
    cases=projection(net)
    hidden_pairs=hidden(net)
    rows={signal:[] for signal in ('fp32','srgb8')}
    for i,name in enumerate(s.FAMILIES):
        q=s.scene(i)
        observation=digest(*(q[k] for k in ('x','d','v','z','x0','d0','v0','z0')))
        for mode in rows:
            row=evaluate_one(net,controls,q,mode)
            rows[mode].append(dict(row,name=name,observation=observation))
    summaries={}
    for key,items in rows.items():
        averages={}
        for a in ('1','2','3_6','7p'):
            ages=[row['age'][a+'_all'] for row in items]
            for sign in ('forward','reverse'):
                averages[sign+a]=float(np.mean([row[sign] for row in ages]))
        summaries[key]=dict(ages=averages,
                    D=paired(items,'D','edge'),V=paired(items,'V','object'),V_open=paired(items,'V','reveal'),
                    history=paired(items,'history','reveal'),far=paired(items,'far','all'))
    if gmnet.sha(path)!=tag:raise ValueError('changed candidate')
    return dict(model=tag,open_development_only=True,accepted=False,shape=[s.T,s.H,s.W],
                sources={Path(f).name:gmnet.sha(f) for f in (__file__,s.__file__,probe.__file__,gmnet.__file__)},
                hidden=hidden_pairs,illumination=cases,rows=rows,summary=summaries,
                bootstrap=dict(seed=2027,draws=4000,repeat='not measured',type='same-weight intervention'))


if __name__=='__main__':
    import argparse,json,gzip
    parser=argparse.ArgumentParser()
    parser.add_argument('model',type=Path)
    parser.add_argument('out',type=Path)
    params=parser.parse_args()
    result=evaluate(params.model)
    with params.out.open('xb') as dest:
        dest.write(gzip.compress(json.dumps(result,allow_nan=False,sort_keys=True).encode(),mtime=0))
    print(json.dumps(result['summary'],indent=2))
