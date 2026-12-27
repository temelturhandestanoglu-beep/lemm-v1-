"""Match repeated Tek Akış captures to prior direct, V3 and Chime observations."""
import argparse
from pathlib import Path
import sys
import numpy as np
from run import s,once,g,w,check,verify
sys.path.insert(0,str(s.D.parent/'one/control'))
import score as direct
import stripe
import matched
import overview

def relabel(data):
    if isinstance(data,list):return [relabel(x) for x in data]
    if isinstance(data,dict):return {k.replace('chime','tekakis'):relabel(v) for k,v in data.items()}
    return data

def baseline(lab,model,scene):
    root=lab/'large'/('wave-'+g.load(g.EVIDENCE/'wave40b.json')['driver_sha256'][:16])
    keys=('power','powerrep') if scene=='stripe' else ('twin','twin2')
    captures=[g.run(lab,model,'v3',scene,t,8,True,'1') for t in keys]
    h=overview.check_runs(captures,model,1,'v3',scene)
    paths=[root/('p1-'+model+'-v3-'+t)/'colour.rgba' for t in keys]
    check(not paths[0].samefile(paths[1]) and all(s.sha(p)==h for p in paths),'V3 reference')
    return paths[0],captures

def evaluate(model):
    verify(model)
    (target,v,c),proof,document=direct.captures(model,('a','b'))
    prior=s.D.parent/'one/control'/(model+'.json')
    record=g.load(prior)
    check(record['identity']==proof and record['model']==model,'direct or baseline changed')
    trial=s.LAB/('batch/trace42_stream_'+model+'a')
    a,b=trial/'event.rgba',trial/'clean.rgba'
    candidate=stripe.read_rgba(a)[0]
    p,records=baseline(s.LAB,model,'stripe')
    q,twins=baseline(s.LAB,model,'bare')
    check(np.array_equal(stripe.read_rgba(p)[0],v),'different V3 event')
    row=relabel(direct.measure(target,v,candidate))
    for name,entry in row['groups'].items():
        check(entry['v3']==record['measurements']['groups'][name]['v3'],'different reference '+name)
    out=dict(model=model,method='tekakis',strength=1,
             sources={n.name:s.sha(n) for n in (Path(__file__),Path(direct.__file__),prior,
                      s.D/(model+'-stream.json'),Path(stripe.__file__),Path(matched.__file__))},
             reference=dict(stripe=records,bare=twins),direct_distance=row,
             wall=matched.measure(candidate.astype('i4'),v.astype('i4')),
             exposure=stripe.run(model,[('v3',p,q),('tekakis',a,b)]))
    w.save(s.D/(model+'-compared.json'),out)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('model',choices=g.MODELS)
    evaluate(parser.parse_args().model)
