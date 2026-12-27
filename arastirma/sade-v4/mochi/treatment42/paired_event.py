"""Join the first measured event to its independent repeat and check effect and worst regions."""
from pathlib import Path
import argparse
import numpy as np
from compare import p,w,g,b,check,matched,overview,stripe,areas,side_effects
D=Path(__file__).resolve().parent

def summarize(runs):
    rows={}
    for k,m in runs.items():
        rows[k]=dict(rms=m['rgb']['wall_rms_step'],colour=m['colour']['wall_rms_step'],
                     effect=m['source_rgb_rms'],wall_effect=m['wall_rgb_rms'],
                     colour_events=m['colour']['new'],worst=m['colour']['new_peak'])
    for k,d in rows.items():
        d['change_vs_v3']={n:100*(d[n]/rows['v3'][n]-1) for n in ('rms','colour','effect','wall_effect')}
    return rows

def evaluate(model):
    initial=g.load(D/(model+'-first.json'))
    record=g.load(D/(model+'-pilot.json'))
    check(initial['trial']==record['first'] and initial['model']==model,'first trial changed')
    a,z=[p.run(model,l,False) for l in 'ab']
    check(p.check_pair(a,z)==record,'repeat changed')
    result={}
    for key,power in p.METHODS:
        prior=initial['measurements'][power]
        ident=f'{model}-{power}-v3-{key}-event'
        check(prior['reference']==b.sha(overview.DATA/(ident+'.json')),'baseline changed')
        orig=overview.read(ident)
        runs={}
        for m in ('v3',key):
            item=orig['methods'][m]
            overview.check_runs(item['records'],model,int(power),m,'stripe')
            runs[m]=item['metrics']
        pixels=stripe.read_rgba(a[0]/(key+'_stripe.rgba'))[0].astype('i4')
        refs={}
        for method in ('v3',key):
            files,records=matched.read(p.LAB,model,power,method)
            check(records==orig['methods'][method]['records'],'raw mismatch')
            refs[method]=files
        m=matched.measure(pixels,refs['v3'])
        check(prior['versus_v3']==m,'event mismatch')
        sides={k:side_effects(pixels,refs[key],mask) for k,mask in areas().items()}
        check(prior['versus_unmodified']==sides,'region mismatch')
        runs['recipient']=m
        result[power]=dict(method=key,reference=prior['reference'],summary=summarize(runs),
                           comparison=m,regions=sides,raw=record['first']['blocks'][key+'_stripe']['rgba_sha256'])
        print(model,power,result[power]['summary']['recipient'])
    return dict(model=model,condition='stripe_only',frames=8,repeats=2,results=result,
                pins={f.name:b.sha(f) for f in [Path(__file__),Path(p.__file__),Path(matched.__file__),
                                          D/(model+'-first.json'),D/(model+'-pilot.json')]})

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('model',choices=g.MODELS)
    x=parser.parse_args()
    w.save(D/(x.model+'-paired-event.json'),evaluate(x.model))
