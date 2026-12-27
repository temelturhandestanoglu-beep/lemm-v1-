"""Trace paired trained Vulkan calls. All launch and trace files stay outside the repo."""
import argparse,sys,subprocess,re
from pathlib import Path
import numpy as np
from build_trace import D,h,b
import batch as base
from batch import g,w,check

LABELS=('clean','event','history','input','both','answer')
def spec(method,power,controls=False):
    check(method=='v3' or method in g.EXTRA and g.EXTRA[method]['strength']==power or
          method in {'spar','sill','keel38'} and power=='3','incompatible power')
    return [[method,power,'bare' if i==0 else 'stripe',label] for i,label in enumerate(LABELS[:2] if controls else LABELS)]

def prepare(lab,trial,model,jobs,launch):
    check(trial.startswith('trace42_'),'name must identify trace')
    out,env,info=base.preflight(lab,trial,model,jobs,launch)
    home=lab/'stages42'
    pins=g.load(D/'build.json')
    h.verify_inputs(lab/'large/build')
    for item in (D/'build_trace.py',D/'taps.inc',home/'observe.cpp',home/'observe.o',home/'observe'):
        check(b.sha(item)==pins[item.name],'trace program changed')
    info.update(binary=pins['observe'],protocol=42)
    info['argv'][0]=str(home/'observe')
    return out,env,info

def tracefile(f):
    check(f.stat().st_size==9*3*320*320*8 and not f.is_symlink(),'trace length')
    x=np.memmap(f,'<f2','r',shape=(9,3,320,320,4))
    for j,u in enumerate(x):
        check(np.isfinite(u).all() and all(np.ptp(v[:,:,:3].astype('f4'))>0 for v in u[[0,2]]),'invalid signal')
        check(bool(u[1].any())==(j>=2),'explicit history missing or spurious')
    return x

def examine(lab,trial,model,jobs,launch):
    out,env,info=prepare(lab,trial,model,jobs,launch)
    log=out/'run.log'
    if launch:
        w.save(out/'launch.json',info)
        with log.open('xb') as f:
            rc=subprocess.run(['stdbuf','-oL','-eL',*info['argv']],env=env,stdout=f,stderr=subprocess.STDOUT).returncode
        (out/'status').write_text(str(rc)+'\n')
        check(prepare(lab,trial,model,jobs,False)[2]==info,'launch changed')
    check(info==g.load(out/'launch.json'),'argument drift')
    blocks=base.validate_log(log.read_text(),int((out/'status').read_text()),model,jobs)
    rows={}
    taps={}
    for (method,power,scene,name),(counters,block) in zip(jobs,blocks,strict=True):
        raw=out/(name+'.rgba')
        trace=out/(name+'.rgba.fp16')
        taps[name]=tracefile(trace)
        rows[name]=dict(trace=b.sha(trace),call_frames=[0,0,1,2,3,4,5,6,7],slots=[0,1,1,0,1,0,1,0,1],
                        stage_order=['input','history','answer'],**base.raw_info(raw,counters))
        if name in ('event','clean'):
            j=('c' if method=='v3' else 'event') if power=='3' else 'power'
            j=j if name=='event' else 'twin'
            wd=lab/'large'/('wave-'+info['driver'][:16])
            prefix='' if power=='3' else 'p'+power+'-'
            old=wd/(prefix+model+'-'+method+'-'+j)
            if (old/'record.json').exists():
                data=g.run(lab,model,method,scene,j,8,True,power)
                check(data['rgba_sha256']==b.sha(raw) and data['measurements']==counters,'different isolated result')
                rows[name]['isolated_record']=b.sha(old/'record.json')
            else:rows[name]['isolated_record']=None
    audit(taps,rows)
    record=dict(launch=info,log_sha256=b.sha(log),rows=rows)
    w.save(out/'record.json',record)
    print(out,'verified',len(rows))
    return record,taps

def audit(taps,rows):
    for trial,fields in [('history',{1}),('input',{0}),('both',{0,1}),('answer',{2})]:
        if trial not in taps:continue
        a=taps[trial];ref=taps['event']
        check(np.array_equal(a[:4],ref[:4]) and
              rows[trial]['frame_sha256'][:3]==rows['event']['frame_sha256'][:3],'unexpected difference before frame 3')
        for i in range(3):
            if i==2 and 2 not in fields:continue
            target=ref[4,i].copy()
            if i in fields:target[21:300,48:56]=taps['clean'][4,i,21:300,48:56]
            check(np.array_equal(a[4,i],target),'intervention mismatch')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('lab',type=Path)
    p.add_argument('model',choices=g.MODELS)
    p.add_argument('method')
    p.add_argument('power',choices=['1','2','3'])
    p.add_argument('trial')
    p.add_argument('--controls',action='store_true')
    p.add_argument('--execute',action='store_true')
    a=p.parse_args()
    examine(a.lab.resolve(),a.trial,a.model,spec(a.method,a.power,a.controls),a.execute)
