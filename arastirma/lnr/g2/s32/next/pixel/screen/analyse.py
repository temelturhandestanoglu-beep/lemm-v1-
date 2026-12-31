"""Read-only checks and summaries of the paired development reports."""
from pathlib import Path
import argparse,gzip,json,re,types
import numpy as np
from identity import sha
from . import acquire as a,paired,p00,review


def check(x,reason):
    if not x:raise ValueError(reason)


def legacy(d):
    prev=p00.prev
    check(sha(prev.__file__)==d['adapter']==p00.PIN,'wrong observer')
    check(d['open_dev'] and d['live']=='r52','scope')
    check(d['pins']['models']['r52']==a.PINS['r52'],'wrong R52')
    b=types.ModuleType('legacy_protocol')
    b.__file__=prev.__file__
    script=prev.source()
    check(prev.digest(script.encode())==d['bound_sha'],'changed protocol')
    exec(compile(script,'<old-measurement>','exec'),vars(b))
    result=b.aggregate(d['rows'])
    check(result and result==d['aggregate'],'invalid P00')
    return dict(label='p00',frames=9,verified=True,mae={k:v for k,v in result['mean'].items()
        if k.endswith(('_T','_L'))})


def validate(d,model=None):
    if 'aggregate' in d:return legacy(d)
    m=d['meta']
    check(not d['acceptance'] and d['open_development'],'wrong scope')
    check(m['protocol']==a.BASE_SHA and m['game_revision']==a.base.g.REV,'wrong protocol')
    check(m['models']==dict(a.PINS,Y=m['models']['Y']),'wrong control')
    check(re.fullmatch('[a-f0-9]{64}',m['models']['Y']),'candidate SHA')
    if model:check(sha(model)==m['models']['Y'],'candidate changed')
    check(d['plan']==sha(a.HERE/'PLAN.md'),'changed plan')
    probe=d.get('probe',False)
    levels=[(k,mode,[18,34,52]) for mode in ('single','normal') for k in a.STANDARD]
    if d['tracks']:
        from . import annotate
        check(d['mask']==sha(a.HERE/'MASK.md'),'changed mask plan')
        levels+=[(k,'normal',annotate.TIMES) for k in a.TRACK]
        if probe:levels=levels[-2:-1]
        check(review.keyframes(d['rows'])==d['keyframes'],'key selection')
    rows=d['rows']
    check([(r['level'],r['lighting'],r['play']) for r in rows]==
        [(k,m,j) for k,m,plays in levels for j in plays],'missing or repeated capture')
    for k,mode,plays in levels:
        items=[r for r in rows if r['level']==k and r['lighting']==mode]
        check(all(np.all(np.diff([r[j] for r in items])>0) for j in ('tick','frame')),'time order')
        check(len(set(r['trace'] for r in items))==1,'inconsistent run')
    for r in rows:
        paired.validate(r)
        check(set(r['outputs'])>={'X','Y','cpu','mean','zero','one','shuffle','center',*a.PINS},'controls')
        check(r['alpha']['X']==r['alpha']['Y'] and r['cpu_diff']['max']<=5e-5 and
            r['cpu_diff']['p99']<=1e-5,'reference mismatch')
        check(all(np.isfinite(v) for v in r['metrics'].values()),'nonfinite data')
        check((r['outputs']['cpu']==r['outputs']['mean'])==
              (r['mean_intervention']['changed_cpu_rgb8']==0),'decision equality')
        if d['tracks']:
            for j,h in annotate.TAGS.items():
                ob=r['regions'][j]
                check(h in r['hashes'] and ob['enough']==(ob['n']>=64),'material support')
                check((r['hashes'][h]!=r['hashes']['X']) or ob['n']==0,'spurious mask')
    check(d['visible']==all(r['valid'] for r in rows),'visible')
    summary=paired.summary(rows) if not probe else None
    limits=paired.thresholds(summary) if summary else None
    check(d['summary']==summary and d['limits']==limits,'edited summary')
    mean=lambda xs:float(np.mean(xs))
    out=dict(label=m['label'],frames=len(rows),valid=sum(r['valid'] for r in rows),
        min_center=min(r['visible_center'] for r in rows),
        max_code=max(r['cpu_code_max'] for r in rows),
        changed=mean([r['mean_intervention']['changed_cpu_rgb8'] for r in rows]),
        limits=limits,sha=m['models']['Y'],verified=True)
    if summary:
        out['single']={k:v for k,v in summary['single'].items() if k.endswith(('_T','_L'))}
        out['normal']={k:v for k,v in summary['normal'].items() if k.endswith('_T')}
    if d['tracks']:
        out['categories']={}
        for j in ('shadow','metal','stone','moving','still','edge'):
            regs=[r['regions'][j] for r in rows if r['regions'].get(j,{}).get('enough')]
            out['categories'][j]=dict(count=len(regs),support=sum(z['n'] for z in regs),
                mean_by_frame={h:mean([z['mae'][h] for z in regs]) for h in ('X','Y','mean')} if regs else None)
        out['movement']={k:mean([r['screen_motion'][k] for r in rows if 'screen_motion' in r])
            for k in ('X','Y','r42','r50','r52','mean')}
    return out


def read_report(path,model=None):
    raw=Path(path).read_bytes()
    if raw.startswith(b'\x1f\x8b'):raw=gzip.decompress(raw)
    return validate(json.loads(raw),model)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('report',type=Path)
    p.add_argument('--model',type=Path)
    args=p.parse_args()
    print(json.dumps(read_report(args.report,args.model),ensure_ascii=False,allow_nan=False,indent=1))
