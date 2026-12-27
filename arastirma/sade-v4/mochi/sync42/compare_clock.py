"""Compare counter and feature effects without pooling strengths or promoting single trials."""
import argparse
from pathlib import Path
import numpy as np
import physical as p
from physical import check,w,b,g,D,LAB,stripe,overview
import matched

def difference(a,b):
    check(a.shape==b.shape==(8,320,320,3) and a.dtype==b.dtype==np.int32,'expected signed RGB')
    q=np.abs(a-b)
    changed=(q!=0).any(-1)
    n=[int(np.sum(z)) for z in changed]
    peak=int(q.max())
    pt=np.unravel_index(q.argmax(),q.shape) if peak else None
    return dict(rmse=matched.rms(q),changed=n,peak=peak,mae=float(q.mean()),
                first=next((t for t,c in enumerate(n) if c),None),
                worst_t_y_x_channel=[int(v) for v in pt] if pt else None)

def reference(model,power,method,scene):
    wave=LAB/'large'/('wave-'+g.load(g.EVIDENCE/'wave40b.json')['driver_sha256'][:16])
    keys=(('c' if method=='v3' else 'event'),'repeat') if power=='3' else ('power','powerrep')
    if scene=='bare':keys=('twin','twin2')
    start=('' if power=='3' else 'p'+power+'-')+model+'-'+method+'-'
    files=[wave/(start+tag)/'colour.rgba' for tag in keys]
    rows=[g.run(LAB,model,method,scene,t,8,True,power) for t in keys]
    expected=overview.check_runs(rows,model,int(power),method,scene)
    check(not files[0].samefile(files[1]) and all(b.sha(f)==expected for f in files),'reference')
    return files[0],rows

def score(model,power,first):
    method=next(k for k,v in p.METHODS if v==power)
    directory,r=p.trial(model,'a',False)
    rec=[r]
    if not first:
        p.verify(model)
        rec=g.load(D/(model+'-repeated.json'))['records']
        check(rec[0]==r,'trial order')
    files={}
    ids={}
    for scene in p.SCENES:
        files['v3',scene],ids[scene]=reference(model,power,'v3',scene)
        for k in p.ROUTES:
            files[k,scene]=directory/(method+'_'+k+'_'+scene+'.rgba')
        if power=='1':
            # Independent instrumented A is a provenance check. It cannot replace experimental B.
            control=g.load(LAB/'batch'/('clock42_'+model+'a')/'record.json')
            for tag,h in [('stock','two'),('shared','one')]:
                row=control['rows'][h+'_'+scene]
                check(b.sha(files[tag,scene])==row['rgba_sha256'],'independent 1 control')
        else:
            old,ids['method_'+scene]=reference(model,power,method,scene)
            check(b.sha(files['stock',scene])==b.sha(old),'independent 2/3 control')
    controls={}
    for scene in p.SCENES:
        rgb={tag:stripe.read_rgba(files[tag,scene])[0].astype('i4') for tag in p.ROUTES}
        controls[scene]={k+'_'+z:difference(rgb[k],rgb[z]) for k,z in
                          [('stock','physical'),('physical','shared'),('stock','shared')]}
    labels=('v3',*p.ROUTES)
    ref=stripe.read_rgba(files['v3','stripe'])[0].astype('i4')
    wall={k:matched.measure(stripe.read_rgba(files[k,'stripe'])[0].astype('i4'),ref) for k in labels}
    opened=stripe.run(model,[(k,files[k,'stripe'],files[k,'bare']) for k in labels])
    return dict(status='one_trial_only' if first else 'repeated',model=model,method=method,power=int(power),
                trials=[dict(log=tr['log'],binary=tr['launch']['binary'],weight=tr['launch']['weight'],
                        rows={k:v for k,v in tr['rows'].items() if k.startswith(method+'_')}) for tr in rec],
                references=ids,controls=controls,wall=wall,exposure=opened,
                scripts={t.name:b.sha(t) for t in [Path(__file__),Path(p.__file__),Path(matched.__file__)]})

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('model',choices=g.MODELS)
    a.add_argument('power',choices=('3','2','1'))
    a.add_argument('--first',action='store_true')
    x=a.parse_args()
    z=score(x.model,x.power,x.first)
    w.save(D/(x.model+'-'+x.power+('-first' if x.first else '-paired')+'.json'),z)
    for tag,v in z['exposure']['methods'].items():
        print(tag,z['wall'][tag]['rgb']['wall_rms_step'],v['summary']['trail'])
