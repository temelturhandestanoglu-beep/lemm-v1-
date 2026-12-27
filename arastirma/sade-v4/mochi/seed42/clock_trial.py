"""Same V4 input transform in both cases. Observe the pre counter and compare feature routing."""
from pathlib import Path
import argparse,subprocess,sys,re
import numpy as np
import build_seed as bs
from build_seed import LAB,D,OUT
sys.path.insert(0,str(D.parent/'stream42'))
import run as s
from run import b,w,g,o,check
import stripe
JOBS=[('tekakis','1',scene,group+'_'+scene) for group in ('two','one') for scene in ('bare','stripe')]
BEGIN=re.compile(r'CHAIN frame=(\d+) pass=(\d+) feature=(\d+)')
END=re.compile(r'SEED pushes=(\d+) index=(\d+) seed=(\d+) noise_off=(\d+)')

def observed(lines):
    result=[]
    for k,(_,_,_,name) in enumerate(JOBS):
        seq=[]
        for j in range(9):
            t=max(0,j-1)
            slot=j if j<2 else t%2
            feature=slot+1 if k<2 else 1
            check(len(lines)>=2,'missing observation')
            a=BEGIN.fullmatch(lines.pop(0))
            z=END.fullmatch(lines.pop(0))
            check(a and z and list(map(int,a.groups()))==[t,slot,feature],'feature or slot')
            count,index,seed,offset=map(int,z.groups())
            check(count>index and index==0 and (offset>0)==(seed==0),'wrong push or noise offset')
            check(seed==((t+1)//2 if k<2 else t),'counter differs from expected sequence')
            seq.append(dict(frame=t,slot=slot,feature=feature,pushes=count,index=index,seed=seed,noise_off=offset))
        result.append(seq)
    check(not lines,'trailing push')
    return result

def prepare(model,trial,create):
    check(model in g.MODELS and trial in ('a','b'),'bad trial')
    s.configure()
    pins=bs.verify()
    out,env,info=o.base.preflight(LAB,'clock42_'+model+trial,model,JOBS,create)
    info.update(binary=pins['seed'],wrapper=pins['seed_log.hpp'])
    info['argv'][0]=str(OUT/'seed')
    return out,env,info

def trial_record(model,trial,create):
    out,env,info=prepare(model,trial,create)
    log=out/'run.log'
    if create:
        w.save(out/'launch.json',info)
        with log.open('xb') as sink:
            code=subprocess.run(['stdbuf','-oL','-eL',*info['argv']],env=env,cwd=out,
                                 stdout=sink,stderr=subprocess.STDOUT).returncode
        with (out/'status').open('x') as sink:sink.write(str(code)+'\n')
        check(prepare(model,trial,False)[2]==info,'postflight')
    check(g.load(out/'launch.json')==info,'different launch')
    text=log.read_text()
    blocks=o.base.validate_log(text,int((out/'status').read_text()),model,JOBS)
    evidence=[line for line in text.splitlines() if line.startswith(('CHAIN','SEED'))]
    pushes=observed(evidence)
    taps={}
    rows={}
    for job,(counts,_),p in zip(JOBS,blocks,pushes,strict=True):
        tag=job[-1]
        frame=out/(tag+'.rgba')
        path=out/(tag+'.rgba.fp16')
        taps[tag]=o.tracefile(path)
        rows[tag]=dict(**o.base.raw_info(frame,counts),pushes=p,trace=b.sha(path))
    doc=dict(model=model,launch=info,log=b.sha(log),rows=rows)
    w.save(out/'record.json',doc)
    for tag,z in rows.items():print(model,trial,tag,[r['seed'] for r in z['pushes']],z['rgba_sha256'][:12])
    return out,doc,taps

def verify(model):
    one,two=[trial_record(model,t,False) for t in 'ab']
    check(one[1]['rows']==two[1]['rows'],'capture mismatch')
    paths,doc,taps=one
    comparison={}
    for scene in ('bare','stripe'):
        a,z=[taps[k+'_'+scene] for k in ('two','one')]
        comparison[scene]=[dict(t=max(0,j-1),input=s.errors(x[0,:,:,:3],y[0,:,:,:3]),
                                history=s.errors(x[1,:,:,:3],y[1,:,:,:3]),
                                answer=s.errors(x[2,:,:,:3],y[2,:,:,:3]))
                           for j,(x,y) in enumerate(zip(a,z,strict=True))]
    rec=dict(model=model,method='tekakis',power=1,trials=[one[1],two[1]],changes=comparison,script=b.sha(Path(__file__)))
    w.save(D/(model+'-repeated.json'),rec)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',choices=g.MODELS)
    p.add_argument('trial',choices=('a','b','verify'))
    p.add_argument('--execute',action='store_true')
    a=p.parse_args()
    if a.trial=='verify':
        check(not a.execute,'verify only')
        verify(a.model)
    else:trial_record(a.model,a.trial,a.execute)
