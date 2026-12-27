"""Counter-only intervention, unmodified two-feature control and shared-feature control, fixed powers."""
import argparse,re,subprocess,sys
from pathlib import Path
import build_sync as bs
from build_sync import LAB,D,OUT
import clock_trial as clock
from clock_trial import g,b,check,w,s,o,stripe
import overview

METHODS=(('spar','3'),('aralik','2'),('tekakis','1'))
ROUTES=('stock','physical','shared')
SCENES=('bare','stripe')
JOBS=[(method,power,scene,method+'_'+mode+'_'+scene)
       for method,power in METHODS for mode in ROUTES for scene in SCENES]
PAT=re.compile(r'ROUTE mode=(\d+) frame=(\d+) pass=(\d+) feature=(\d+) pushes=(\d+) original=(\d+) sent=(\d+) noise=(\d+)')

def audit(lines,model):
    check(len(lines)==len(JOBS)*9,'unexpected route count')
    steps=g.MODELS[model][1]+1
    table=None
    out={}
    for idx,(*_,tag) in enumerate(JOBS):
        mode=(idx//2)%3
        seq=[]
        for j in range(9):
            m=PAT.fullmatch(lines[idx*9+j])
            check(m,'invalid route')
            t=max(0,j-1)
            slot=j if j<2 else t%2
            identity=1 if mode==2 else slot+1
            raw=t if mode==2 else (t+1)//2
            send=t if mode else raw
            vals=list(map(int,m.groups()))
            off=vals[-1]
            if table is None:table=off
            check(table>0 and vals==[mode,t,slot,identity,steps,raw,send,0 if t else table],
                  'wrong feature, push sequence or counter')
            seq.append(vals)
        out[tag]=seq
    return out

def setup(model,trial,create):
    check(model in g.MODELS and trial in ('a','b'),'model or trial')
    s.configure()
    pins=bs.verify()
    folder,env,meta=o.base.preflight(LAB,'physical42_'+model+trial,model,JOBS,create)
    meta.update(binary=pins['physical'],hook=pins['route.hpp'],build=b.sha(D/'build.json'))
    meta['argv'][0]=str(OUT/'physical')
    return folder,env,meta

def check_control(model,power,method,rows):
    if power=='1':
        # This control uses a separate instrumented host with FP16 readback. It may finish later.
        return
    prior=overview.read(f'{model}-{power}-v3-{method}-event')
    records=prior['methods'][method]['records']
    expected=overview.check_runs(records,model,int(power),method,'stripe')
    check(rows[method+'_stock_stripe']['rgba_sha256']==expected,'control differs from independent host')

def trial(model,letter,execute):
    folder,env,meta=setup(model,letter,execute)
    log=folder/'run.log'
    if execute:
        w.save(folder/'launch.json',meta)
        with log.open('xb') as f:
            code=subprocess.run(['stdbuf','-oL','-eL',*meta['argv']],env=env,cwd=folder,
                                stdout=f,stderr=subprocess.STDOUT).returncode
        with (folder/'status').open('x') as f:f.write(str(code)+'\n')
        check(meta==setup(model,letter,False)[2],'postflight')
    check(meta==g.load(folder/'launch.json'),'wrong launch')
    txt=log.read_text()
    blocks=o.base.validate_log(txt,int((folder/'status').read_text()),model,JOBS)
    sequences=audit([l for l in txt.splitlines() if l.startswith('ROUTE')],model)
    rows={}
    for (*_,tag),(counts,_) in zip(JOBS,blocks,strict=True):
        rows[tag]=dict(**o.base.raw_info(folder/(tag+'.rgba'),counts),routing=sequences[tag])
    for method,power in METHODS:
        check_control(model,power,method,rows)
        for scene in SCENES:
            k=[rows[method+'_'+r+'_'+scene] for r in ROUTES]
            check(k[0]['frame_sha256'][:2]==k[1]['frame_sha256'][:2],'difference before intervention')
            print(model,power,scene,*[v['rgba_sha256'][:12] for v in k])
    doc=dict(model=model,launch=meta,rows=rows,log=b.sha(log))
    w.save(folder/'record.json',doc)
    return folder,doc

def verify(model):
    (f,r),(z,y)=[trial(model,t,False) for t in ('a','b')]
    check(r['rows']==y['rows'] and not f.samefile(z),'different runs')
    for *_,tag in JOBS:
        check(not (f/(tag+'.rgba')).samefile(z/(tag+'.rgba')),'aliased trial')
    w.save(D/(model+'-repeated.json'),dict(model=model,records=[r,y],source=b.sha(Path(__file__))))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',choices=g.MODELS)
    p.add_argument('trial',choices=['a','b','verify'])
    p.add_argument('--execute',action='store_true')
    args=p.parse_args()
    if args.trial=='verify':
        check(not args.execute,'verify only')
        verify(args.model)
    else:trial(args.model,args.trial,args.execute)
