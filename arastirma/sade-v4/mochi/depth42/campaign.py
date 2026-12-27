"""Paired depth trials. Every score is backed by independent repeat captures."""
from pathlib import Path
import argparse,filecmp,sys
import depth as d
import numpy as np
D=Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent))
import stripe
import matched
CASES=('survey','mid','low','fill','noguide','invert','gaps','wrong','fillfull')
GUIDES=dict(noguide='none',invert='inverted',gaps='gap',wrong='wrong')

def plan(case):
    d.check(case in CASES,'case')
    guide=GUIDES.get(case,'normal')
    power={'mid':'2','low':'1'}.get(case,'3')
    if case in ('fill','noguide','fillfull'):
        policy='full' if case=='fillfull' else 'gain'
        matrix=[('v3','gain','ref')]+[(m,policy,m) for m in ('spar','gauss42','spline42','expand42')]
    else:
        matrix=[('v3',k,k) for k in ('gain','full')]
    jobs=[[m,power,s,guide,k,('event' if s=='stripe' else 'bare')+tag]
          for s in ('stripe','bare') for m,k,tag in matrix]
    d.jobs_checked(jobs)
    return jobs

def run(model,case,launch):
    jobs=plan(case)
    trials=[]
    for trial in (case+'a',case+'b'):
        folder=d.bd.ROOT/(model+'-'+trial)
        if folder.exists():d.check((folder/'record.json').is_file(),'partial trial '+str(folder))
        trials.append(d.run(model,trial,jobs,launch and not folder.exists()))
    (folder,first),(other,second)=trials
    d.compare(first,second)
    by_name={};meta={}
    for m,p,scene,guide,k,label in jobs:
        a=folder/(label+'.rgba');b=other/(label+'.rgba')
        d.check(not a.samefile(b) and filecmp.cmp(a,b,shallow=False),'different RGBA bytes')
        key=label[5:] if scene=='stripe' else label[4:]
        by_name.setdefault(key,{})[scene]=a
        meta[key]=dict(method=m,power=p,guide=guide,policy=k)
    names=list(by_name)
    first_name=names[0]
    d.check(meta[first_name]['method']=='v3' and meta[first_name]['policy']=='gain','wrong reference')
    specs=[['v3' if k==first_name else k,str(v['stripe']),str(v['bare'])] for k,v in by_name.items()]
    scores=stripe.run(model,specs)
    wall={}
    for tag,f,_ in specs:
        rgb=stripe.read_rgba(f)[0].astype('i4')
        if tag=='v3':v=rgb
        wall[tag]=matched.measure(rgb,v)
        print(model,case,tag,wall[tag]['rgb']['wall_rms_step'],scores['methods'][tag]['summary']['trail'],flush=True)
    ident={('v3' if k==first_name else k):m for k,m in meta.items()}
    result=dict(model=model,case=case,methods=ident,exposure=scores,wall=wall,records=[first,second],
                scripts={f.name:d.sha(f) for f in (Path(__file__),Path(stripe.__file__),Path(matched.__file__))})
    d.w.save(D/(model+'-'+case+'.json'),result)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',choices=d.MODELS)
    p.add_argument('case',choices=CASES)
    p.add_argument('--execute',action='store_true')
    a=p.parse_args()
    run(a.model,a.case,a.execute)
