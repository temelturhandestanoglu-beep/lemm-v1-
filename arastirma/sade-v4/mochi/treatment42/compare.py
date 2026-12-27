"""Score one strength at a time, no single-trial substitution."""
from pathlib import Path
import argparse
import filecmp
import numpy as np
import pilot as p
import matched
import stripe
import overview

g,w,b,check=p.g,p.w,p.b,p.check


def baseline(model,method,power,scene):
    wave=p.LAB/'large'/('wave-'+g.load(g.EVIDENCE/'wave40b.json')['driver_sha256'][:16])
    key=(('c' if method=='v3' else 'event'),'repeat') if power=='3' else ('power','powerrep')
    names=key if scene=='stripe' else ('twin','twin2')
    start=('' if power=='3' else 'p'+power+'-')+model+'-'+method+'-'
    paths=[wave/(start+name)/'colour.rgba' for name in names]
    rows=[g.run(p.LAB,model,method,scene,name,8,True,power) for name in names]
    expected=overview.check_runs(rows,model,int(power),method,scene)
    check(not paths[0].samefile(paths[1]) and filecmp.cmp(*paths,shallow=False)
          and all(b.sha(f)==expected for f in paths),'baseline pixels')
    return paths[0],rows


def side_effects(new,old,mask):
    z=np.abs(new-old)
    changed=z.max(axis=-1)>0
    peak=int(z[mask].max())
    return dict(n=int(mask.sum()),changed=int((changed&mask).sum()),
                changed_by_frame=[int(k.sum()) for k in changed&mask],
                mae=float(z[mask].mean()),max_channel=peak,
                worst_t_y_x_c=[int(i) for i in np.argwhere(mask[...,None]&(z==peak))[0]] if peak else None)


def areas():
    _,fg=matched.pattern()
    opened=np.zeros_like(fg)
    opened[1:]=fg[:-1]&~fg[1:]
    ever=np.logical_or.accumulate(fg)
    return dict(object=fg,opened=opened,previous=ever&~opened&~fg,untouched=~ever)


def score(model,power):
    method=next(m for m,z in p.METHODS if z==power)
    base,one=p.run(model,'a',False)
    proof=p.check_pair((base,one),p.run(model,'b',False))
    check(g.load(p.HERE/(model+"-pilot.json"))==proof,'unverified pair')
    specs=[]; controls={}
    for name in ('v3',method):
        pair=[baseline(model,name,power,scene) for scene in ('stripe','bare')]
        specs.append((name,*[x[0] for x in pair]))
        controls[name]=[x[1] for x in pair]
    for scene in ('stripe','bare'):
        entry=one['blocks'][method+'_'+scene]
        check((entry['method'],entry['power'],entry['scene'])==(method,power,scene),'wrong block')
    specs.append(('recipient',base/(method+'_stripe.rgba'),base/(method+'_bare.rgba')))
    result=stripe.run(model,specs)
    x,y,z=[stripe.read_rgba(f)[0].astype('i4') for _,f,_ in specs]
    wall={k:matched.measure(q,x) for (k,_,_),q in zip(specs,(x,y,z),strict=True)}
    diff={k:side_effects(z,y,mask) for k,mask in areas().items()}
    diff['bare']=side_effects(*[stripe.read_rgba(f)[0].astype('i4') for _,_,f in specs[:0:-1]],
                              np.ones(z.shape[:-1],bool))
    return dict(model=model,power=power,method=method,reference=controls,
                pilot_sha256=b.sha(p.HERE/(model+'-pilot.json')),
                scripts={Path(f).name:b.sha(Path(f)) for f in (__file__,p.__file__,matched.__file__,stripe.__file__)},
                wall=wall,exposure=result,relative_to_original_method=diff)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('model',choices=g.MODELS)
    parser.add_argument('power',choices=('1','2','3'))
    a=parser.parse_args()
    data=score(a.model,a.power)
    w.save(p.HERE/(a.model+'-'+a.power+'-score.json'),data)
    for k,v in data['exposure']['methods'].items():
        print(k,v['summary']['trail'],data['wall'][k]['rgb']['wall_rms_step'])
