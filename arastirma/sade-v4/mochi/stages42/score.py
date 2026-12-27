"""Same opening coordinates, training graph and model for each paired signal."""
import argparse
from pathlib import Path
import numpy as np
import observe as o
from observe import check,g,w,b,D
import stripe

def window(t):
    check(t in range(1,8),'no opening')
    return slice(26,295),slice(32+8*(t-1),32+8*t)

def metrics(z,direction):
    v=z.astype('f8')
    d=direction.astype('f8')
    s=(v*d).sum(-1)/np.linalg.norm(d,axis=-1)
    return dict(n=s.size,mae=float(np.abs(v).mean()),rms=float(np.sqrt(np.mean(v*v))),
                trail=float(np.maximum(s,0).mean()),reverse=float(np.maximum(-s,0).mean()),
                changed=int(np.count_nonzero((v!=0).any(-1))),maximum=float(np.abs(v).max()))

def same(a,b):
    check(set(a['rows'])==set(b['rows'])==set(o.LABELS),'partial run')
    for key,v in a['rows'].items():
        check(v==b['rows'][key],'capture or counter change '+key)
    for k in ('binary','model','pairs','weight','driver','env','jobs'):
        check(a['launch'][k]==b['launch'][k],'different '+k)

def affected(candidate,ref,t):
    y,x=window(t)
    a=32+8*t
    d=np.abs(candidate.astype('i4')-ref.astype('i4'))
    mask=np.ones(d.shape[:2],bool)
    mask[21:300,x]=False
    pole=np.zeros_like(mask)
    pole[21:300,a:a+24]=True
    def impact(raw):
        return dict(n=len(raw),changed=int(raw.any(axis=-1).sum()),absolute=int(raw.sum()),
                    mae=float(raw.mean()),maximum=int(raw.max()))
    return dict(moving=impact(d[pole]),outside=impact(d[mask&~pole]),
                reused=impact(d[y,a:a+8].reshape(-1,3)),opening=impact(d[y,x].reshape(-1,3)))

def score(folder,taps):
    rgba={k:stripe.read_rgba(folder/(k+'.rgba'))[0] for k in taps}
    out=[]
    for t in range(1,8):
        y,x=window(t)
        direction=stripe.STRIPE-stripe.wall(np.arange(x.start,x.stop)[None,:],np.arange(y.start,y.stop)[:,None])
        def signals(name):
            p,h,n=taps[name][1+t,:,y,x,:3].astype('f8')*255
            return dict(input=p,history=h,answer=n,increment=n-p,
                        display=rgba[name][t,y,x,:].astype('f8'))
        clean=signals('clean')
        rows={}
        for key in taps:
            if key=='clean':continue
            vals=signals(key)
            rows[key]={s:metrics(v-clean[s],direction) for s,v in vals.items()}
        out.append(dict(frame=t,slot=t%2,open_x=[x.start,x.stop-1],result=rows,
                        versus_untouched={k:affected(z[t],rgba['event'][t],t) for k,z in rgba.items()
                                          if k not in ('clean','event')}))
    return out

def run(lab,model,method,power,trials):
    check(len(set(trials))==2,'two different processes required')
    entries=[o.examine(lab,t,model,o.spec(method,power),False) for t in trials]
    same(entries[0][0],entries[1][0])
    for r,_ in entries:
        check(all(r['rows'][n]['isolated_record'] for n in ['clean','event']),'check unmodified twin and event')
    rows=score(lab/'batch'/trials[0],entries[0][1])
    for tag,fields in rows[2]['result'].items():
        print(tag,*(round(fields[k]['mae'],6) for k in ('input','history','answer','increment','display')))
    return dict(program=b.sha(Path(__file__)),verifier=b.sha(D/'observe.py'),trials=[r for r,_ in entries],
                scale='linear multiplication of stored RGB by 255, no tone mapping',intervention_frame=3,
                intervention_area=[48,21,56,300],opening_rows=rows)

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('lab',type=Path)
    p.add_argument('model',choices=g.MODELS)
    p.add_argument('method')
    p.add_argument('power')
    p.add_argument('trials',nargs=2)
    a=p.parse_args()
    result=run(a.lab.resolve(),a.model,a.method,a.power,a.trials)
    w.save(D/f'{a.model}-{a.power}-{a.method}.json',result)
