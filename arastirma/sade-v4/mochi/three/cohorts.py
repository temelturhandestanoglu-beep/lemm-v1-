"""Contrast repeated stripe and twin runs by opening time, avoiding unequal age support."""
from pathlib import Path
import sys
import numpy as np

DIR=Path(__file__).resolve().parent
sys.path.insert(0,str(DIR.parent))
import stripe as s
import graph as g

def split(pair):
    result=[]
    for age in range(6):
        t,y,x,_,_=s.geometry(8,age)
        scene,base=s.rgb(pair,t,y,x)
        delta=scene-base
        direction=s.STRIPE-s.wall(x,y)
        if age:
            a,b=s.rgb(pair,t-1,y,x)
            change=delta-(a-b)
        for i,frame in enumerate(t.ravel()):
            r=s.residual(delta[i],direction[i])
            n=r['n']
            result.append(dict(open=i+1,age=age,t=int(frame),n=n,
                               trail=r['trail']/n,reverse=r['reverse']/n,
                               mae=r['absolute']/(3*n),energy=r['squared'],
                               temporal_rms=s.rms(s.total(s.energy(change[i])),3*n) if age else None,
                               movement=s.total(s.energy(change[i])) if age else None))
    return result

def compare(v,a):
    s.require(len(v)==len(a)==27,'wrong number of cohorts')
    rows=[]
    for phase in range(6):
        sub=[(m,n) for m,n in zip(v,a,strict=True) if m['age']==phase]
        s.require([k['open'] for k,_ in sub]==[k['open'] for _,k in sub]==list(range(1,8-phase)),
                  'misaligned exposures')
        buf=dict(age=phase,areas=len(sub))
        for key in ['trail','reverse','mae']+(['temporal_rms'] if phase else []):
            d=[n[key]-m[key] for m,n in sub]
            buf[key]=dict(worse=sum(u>0 for u in d),better=sum(u<0 for u in d),
                          equal=sum(u==0 for u in d),delta_first_two=d[:2],
                          delta_first_two_mean=sum(d[:2])/2,delta_all_mean=sum(d)/len(d))
        rows.append(buf)
    return rows

def run(model):
    root=DIR.parent/'evidence/real'
    stem=model+'-3-v3-spar-'
    path=root/(stem+'stripe.json')
    p=g.load(path)
    s.require((p['model'],p['frames'],p['host_sha256'])==(model,8,s.PIN),'wrong report')
    s.require(g.build.sha(s.HOST)==s.PIN and g.build.sha(Path(s.__file__))==p['script_sha256'],'different inputs')
    paths=[path]
    results={}
    for key in ('v3','spar'):
        data=p['methods'][key]
        recpath=root/f'{model}-3-{key}.json'
        paths.append(recpath)
        rec=g.load(recpath)
        pair=[]
        for label,scene,trial,other in [('event','stripe','c' if key=='v3' else 'event','repeat'),('bare','bare','twin','twin2')]:
            item=data['files'][label]
            rgba,meta=s.read_rgba(item['path'])
            s.require(meta==item,'recorded file has changed')
            for step in (trial,other):
                r=rec[step]
                s.require((r['model'],r['method'],r['scene'],r['strength'],r['rgba_sha256'])==
                          (model,key,scene,3,meta['sha256']),'unmatched repeat')
            pair.append(rgba)
        results[key]=rows=split(pair)
        for age,check in enumerate(data['ages']):
            vals=[row for row in rows if row['age']==age]
            for k in ('trail','reverse'):
                s.require(abs(sum(row[k]*row['n'] for row in vals)-check[k])<1e-7,'projection mismatch')
            s.require(sum(row['energy'] for row in vals)==check['squared'],'energy mismatch')
            if age:
                s.require(sum(row['movement'] for row in vals)==data['steps'][age-1]['movement'],'motion mismatch')
    return dict(model=model,inputs={p.name:g.build.sha(p) for p in paths},methods=results,
                comparison=compare(results['v3'],results['spar']))

if __name__=='__main__':
    for m in ('small','silver'):
        results=run(m)
        g.w.save(DIR/(m+'-cohorts.json'),results)
        for item in results['comparison']:
            print(m,item['age'],item['areas'],item['trail']['worse'],
                  round(item['trail']['delta_all_mean'],4),round(item['trail']['delta_first_two_mean'],4),
                  (item.get('temporal_rms') or {}).get('worse'))
