"""Current candidate, same-weight interventions and deliberately wrong geometry on open scenes."""
from pathlib import Path
import gzip
import json
import numpy as np
import torch
import gmnet
from game.proof import codes,floats
from . import studio as s,review as base

NEGATIVE=('V_lag','V_sign','V_xy','V_uv','V_zero','V_camera','D_cross','D_flat','D_inverse')
DROP=('D','V','history','far')


def previous(a):
    return np.concatenate((np.full_like(a[:1],np.nan),a[:-1]))


def inputs(q,twin=False):
    key='0' if twin else ''
    d=q['d'+key]
    return d,q['v'+key],previous(d),q['z'+key]


def corrupt(q,key):
    d,v,prev,z=inputs(q)
    if key=='V_lag':
        return d,previous(v),prev,z
    if key=='V_sign':
        return d,-v,prev,z
    if key=='V_xy':
        return d,v[...,::-1],prev,z
    if key=='V_uv':
        return d,v/np.array([s.W,s.H],'f'),prev,z
    if key=='V_zero':
        return d,v*0,prev,z
    if key=='V_camera':
        # World point fixed in chart space. Use the object's own depth in that hypothesis.
        return d,q['v0'],prev,(q['z0']-q['d0'])+d
    if key=='D_cross':
        # Replace actor depth by the actual hidden wall, preserve the real V.
        return q['d0'],v,previous(q['d0']),q['z0']
    if key=='D_flat':
        return d*0+80,v,prev*0+80,z*0+80
    if key=='D_inverse':
        # A reciprocal supplied as if it were already linear forward depth.
        return 6400/d,v,6400/prev,6400/z
    raise ValueError('unknown intervention')


def masks(q):
    motion=np.linalg.norm(q['v']-q['v0'],axis=-1)>.05
    return dict(edge=q['edge'],object=q['object']&motion,reveal=q['age']>0,stone=~q['object'],
                shadow=q['shadow']&~q['object'],all=np.ones_like(motion))


def source_hashes():
    files=(__file__,base.__file__,s.__file__,gmnet.__file__,base.probe.__file__)
    return {Path(f).name:gmnet.sha(f) for f in files}


@torch.no_grad()
def trial(q,net,variants,signal):
    convert=(lambda a:floats(codes(a))) if signal=='srgb8' else (lambda a:a)
    x,x0,t,t0=[convert(q[k]) for k in ('x','x0','t','t0')]
    y=convert(gmnet.infer(net,x,*inputs(q)))
    y0=convert(gmnet.infer(net,x0,*inputs(q,True)))
    # Reuse only RGB features. Every dependent geometry feature is recomputed.
    f=gmnet.features(x)
    def replay(model,fields):
        geo=gmnet.geo(x,*fields,model.radius,model.flags)
        raw=(x+model.delta(f,geo).numpy()).clip(0,1)
        return convert(raw)
    if not np.array_equal(y,replay(net,inputs(q))):
        raise ValueError('cached RGB feature disagreement')
    selectors=masks(q)
    def score(a):
        err=abs(a-t).mean(axis=-1,dtype='d')
        return {k:dict(mae=float(err[m].mean()),n=int(m.sum()),frames=int(m.any((1,2)).sum()))
                for k,m in selectors.items()}
    full=score(y)
    rows={}
    for key,model in variants.items():
        fields=corrupt(q,key) if key in NEGATIVE else inputs(q)
        b=replay(model,fields)
        row=score(b)
        change=abs(y-b).mean(axis=-1,dtype='d')
        for k,m in selectors.items():
            row[k].update(gain=row[k]['mae']-full[k]['mae'],effect=float(change[m].mean()))
        rows[key]=row
    age=base.legacy_ages(q,y,y0,t,t0)
    changed=(t!=t0).any(axis=-1)
    separated={}
    for key,part in (('unchanged',~changed),('changed',changed)):
        subset=dict(q,age=np.where(part,q['age'],0))
        separated[key]=base.legacy_ages(subset,y,y0,t,t0)
    transition={}
    for i,name in ((5,'lamp'),(6,'flash'),(9,'camera_stop'),(11,'both_still')):
        error=(y[i]-t[i])-(y[i-1]-t[i-1])
        transition[name]=dict(input=float(abs(x[i]-x[i-1]).mean()),output=float(abs(y[i]-y[i-1]).mean()),
                              target=float(abs(t[i]-t[i-1]).mean()),error=float(abs(error).mean()))
    return dict(X=score(x),Y=full,interventions=rows,age=age,physical=separated,events=transition,
                observation=base.digest(x,*inputs(q),x0,*inputs(q,True)),output=base.digest(y,y0))


def summary(rows):
    if tuple(r['name'] for r in rows)!=s.FAMILIES or len({r['observation'] for r in rows})!=8:
        raise ValueError('incomplete families')
    out={}
    for key in (*DROP,*NEGATIVE):
        for group in ('edge','object','reveal','stone','shadow','all'):
            for row in rows:
                m=row['interventions'][key][group]
                full=row['Y'][group]
                if m['n']!=full['n'] or m['n']<64 or m['gain']!=m['mae']-full['mae']:
                    raise ValueError('invalid support or altered gain')
            out.setdefault(key,{})[group]=base.paired(rows,key,group)
    signs={}
    for source in ('overall','unchanged','changed'):
        for age in ('1','2','3_6','7p'):
            for sign in ('forward','reverse'):
                values=[(r['age'] if source=='overall' else r['physical'][source])[age+'_all'] for r in rows]
                supported=[m[sign] for m in values if m['directional']>=64]
                signs.setdefault(source,{})[sign+age]=dict(families=len(supported),
                    mean=float(np.mean(supported)) if len(supported)==len(rows) else None)
    return dict(interventions=out,ages=signs)


def run(path):
    torch.set_num_threads(1)
    tag=gmnet.sha(path)
    pins=source_hashes()
    net=gmnet.load(path)
    if net.flags&3!=3:raise ValueError('D and V required')
    controls={key:base.counterfactual(net,key) for key in DROP}
    controls['D'].radius=0
    controls.update({key:net for key in NEGATIVE})
    rows={signal:[] for signal in ('fp32','srgb8')}
    for i,name in enumerate(s.FAMILIES):
        q=s.scene(i)
        for signal,panel in rows.items():
            panel.append(dict(name=name,**trial(q,net,controls,signal)))
    result=dict(model=tag,sources=pins,open_development_only=True,accepted=False,
                rows=rows,summary={k:summary(v) for k,v in rows.items()},
                hidden=base.hidden(net),illumination=base.projection(net),
                statistics=dict(seed=2027,draws=4000,repeat=None,kind='fixed weights, development only'))
    if gmnet.sha(path)!=tag or source_hashes()!=pins:raise ValueError('changed model or sources')
    return result


def verify(path,model):
    data=json.loads(gzip.decompress(Path(path).read_bytes()))
    if data['model']!=gmnet.sha(model) or data['sources']!=source_hashes() or set(data['rows'])!={'fp32','srgb8'}:
        raise ValueError('wrong model, executor or missing panel')
    current={k:summary(v) for k,v in data['rows'].items()}
    if current!=data['summary'] or not data['open_development_only'] or data['accepted']:
        raise ValueError('changed development evidence')
    return current


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument('model',type=Path)
    parser.add_argument('out',type=Path)
    a=parser.parse_args()
    with a.out.open('xb') as stream:
        stream.write(gzip.compress(json.dumps(run(a.model),sort_keys=True,allow_nan=False).encode(),mtime=0))
    print(json.dumps(verify(a.out,a.model)['fp32']['interventions']['V']['object']))
