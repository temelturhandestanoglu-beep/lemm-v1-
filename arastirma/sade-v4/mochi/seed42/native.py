"""Tie recorded seed sequences to the direct run, with separate paired and initial modes."""
import argparse
import numpy as np
import clock_trial as c
from clock_trial import g,b,w,check,stripe,s

def same_history(a,z):
    return [dict(index=i,t=max(0,i-1),
                 input=s.errors(x[0,:,:,:3],y[0,:,:,:3]),
                 history=s.errors(x[1,:,:,:3],y[1,:,:,:3]),
                 answer=s.errors(x[2,:,:,:3],y[2,:,:,:3])) for i,(x,y) in enumerate(zip(a,z,strict=True))]

def rms(z):
    return float(np.sqrt(np.square(z,dtype=np.float64).mean()))

def stats(rgb,ref):
    diff=rgb.astype('i4')-ref.astype('i4')
    return dict(rms=rms(diff),mae=float(abs(diff).mean()),peak=int(abs(diff).max()),
                exact_by_frame=[int((u==0).all(-1).sum()) for u in diff],rms_by_frame=[rms(u) for u in diff])

def report(model,first):
    out,record,taps=c.trial_record(model,'a',False)
    trials=[record]
    if not first:
        c.verify(model)
        trials=g.load(c.D/(model+'-repeated.json'))['trials']
        check(trials[0]==record,'different first record')
    direct=c.D.parent/'one/control'/(model+'.json')
    ident=g.load(direct)['identity']['direct']
    for trial in ('a','b'):
        f=c.LAB/'direct41'/(model+'-stripe-'+trial)
        check(b.sha(f/'record.json')==ident['trials'][trial] and b.sha(f/'colour.rgba')==ident['rgba'],
              'changed direct control')
    ref=stripe.read_rgba(f/'colour.rgba')[0]
    comparator=c.LAB/('batch/trace42_stream_'+model+'a')
    ref_stream=g.load(comparator/'record.json')
    groups={}
    for tag,scene in (('clean','bare'),('event','stripe')):
        item=ref_stream['rows'][tag]
        a=record['rows']['two_'+scene]
        check(all(item[k]==a[k] for k in ('measurements','rgba_sha256','trace')),'different two-feature stream')
        groups[scene]=same_history(taps['two_'+scene],taps['one_'+scene])
    quality={}
    for group in ('two','one'):
        key=group+'_stripe'
        pixels=stripe.read_rgba(out/(key+'.rgba'))[0]
        quality[group]=stats(pixels,ref)
    return dict(status='one_candidate_trial_only' if first else 'repeated',model=model,power=1,
                direct_record=b.sha(direct),stream_record=b.sha(comparator/'record.json'),trials=trials,
                versus_direct=quality,feature_comparison=groups,source=b.sha(c.D/'native.py'))

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',choices=g.MODELS)
    p.add_argument('--first',action='store_true')
    a=p.parse_args()
    d=report(a.model,a.first)
    name=a.model+('-first' if a.first else '-paired')
    w.save(c.D/(name+'.json'),d)
    print(d['versus_direct'])
