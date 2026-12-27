"""Separate shader differences from the depth policy. Does not submit Vulkan work."""
from pathlib import Path
import argparse
import json
import numpy as np
import campaign as c
from campaign import d,stripe,matched

def compare(x,y):
    diff=np.abs(x.astype('i4')-y.astype('i4'))
    changed=diff.max(-1)>0
    _,fg=matched.pattern()
    opening=np.zeros_like(fg)
    opening[1:]=fg[:-1]&~fg[1:]
    never=np.broadcast_to(~fg.any(0),fg.shape)
    return dict(changed=int(changed.sum()),by_frame=[int(v.sum()) for v in changed],
                seen_on_object=int(changed[fg].sum()),in_opening=int(changed[opening].sum()),
                never_covered=int(changed[never].sum()),mae=float(diff.mean()),
                maximum=int(diff.max()),peak_t_y_x_c=list(map(int,np.unravel_index(np.argmax(diff),diff.shape))) if diff.max() else None)

def report(model,case,single):
    d.check(case in ('fill','fillfull','noguide'),'expected fill campaign')
    jobs=c.plan(case)
    out,first=d.run(model,case+'a',jobs,False)
    records=[first]
    if not single:
        c.run(model,case,False)
        official=json.loads((c.D/(model+'-'+case+'.json')).read_text())
        d.check(official['records'][0]==first,'first trial changed')
        records=official['records']
    specs=[(k,out/('event'+tag+'.rgba'),out/('bare'+tag+'.rgba')) for k,tag in
           [('v3','ref'),('spar','spar'),('gauss42','gauss42'),('spline42','spline42'),('expand42','expand42')]]
    data=stripe.run(model,specs)
    control=[stripe.read_rgba(p)[0] for p in specs[1][1:]]
    impact={}
    for key,event,bare in specs[2:]:
        impact[key]={k:compare(stripe.read_rgba(p)[0],ref) for k,p,ref in
                     zip(('event','bare'),(event,bare),control,strict=True)}
    return dict(status='one_trial_only' if single else 'repeated',model=model,case=case,measurements=data,
                relative_to_spar=impact,records=records,script=d.sha(Path(__file__)))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('model',choices=d.MODELS)
    parser.add_argument('case',choices=['fill','fillfull','noguide'])
    parser.add_argument('--first',action='store_true')
    a=parser.parse_args()
    result=report(a.model,a.case,a.first)
    suffix='first' if a.first else 'paired'
    d.w.save(c.D/(a.model+'-'+a.case+'-'+suffix+'.json'),result)
    for k,v in result['relative_to_spar'].items():print(k,v['event']['changed'],v['bare']['changed'])
