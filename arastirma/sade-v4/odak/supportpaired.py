"""Replay two frozen camera experiments, retaining and checking every prior channel."""
from types import FunctionType
import sys,json
import numpy as np
from summary import D,E,read,sha
import glint,chase
import supportmodel as model

NEW=tuple(model.PLAN)
SCENES={'glint':glint,'chase':chase}

def sources(tag):
    files=('supportpaired.py','supportmodel.py','supportplan.py','nullplan.py','evidence/sensitivity.json',
           'evidence/supportfit.json','rgbprojection.py','evidence/'+tag+'.json')
    return {**SCENES[tag].sources(),**{k:sha(D/k)for k in files}}

def run(tag):
    prior=SCENES[tag]
    old=read(tag)
    def display(t,m,check):
        key,base=prior.display(t,m,check)
        y=model.batch(t)
        assert tuple(y)==NEW and prior.V.digest(t)==key
        if tag=='glint':
            assert np.all(t[7]==1.)
            for v in y.values():np.testing.assert_array_equal(v,y[NEW[0]])
        if check:
            again=model.batch((*t[:3],np.nan,*t[4:]))
            for n in NEW:np.testing.assert_array_equal(y[n],again[n])
        pixels=np.concatenate((base,np.stack(list(y.values()),2)),axis=2)
        assert np.isfinite(pixels).all() and pixels.min()>=0. and pixels.max()<=1.
        return key,pixels
    fn='score' if tag=='chase' else 'score_one'
    def score(which,streams,*args):
        result=getattr(prior,fn)(which,streams,*args)
        ref=old if which=='event'else old[which]
        case=list(ref['cases'].values())[args[-2]]
        digest=prior.V.digest((streams[which][0][...,:len(prior.NAMES),:],)).hex()
        assert digest==case['outputs']
        return result
    env=dict(vars(prior),display=display,NAMES=[*prior.NAMES,*NEW],sources=lambda:sources(tag))
    env[fn]=score
    for k in ('stream','case','run'):
        f=vars(prior)[k]
        env[k]=FunctionType(f.__code__,env,k,f.__defaults__,f.__closure__)
    return env['run']()

def check(tag,doc):
    prior=SCENES[tag]
    previous=read(tag)
    assert doc['sha256']==sources(tag) and doc['scene']==previous['scene']==prior.G.check()
    for k in prior.G.STREAMS:
        row,old=[z if k=='event'else z[k] for z in (doc,previous)]
        assert row['names']==[*prior.NAMES,*NEW] and old['names']==row['names'][:-4] and len(row['cases'])==32
        def walk(a,b):
            if type(b)==dict:
                assert list(a)==list(b)
                for key in b:
                    if key=='outputs':
                        assert a[key]!=b[key] and len(a[key])==len(b[key])
                    else:walk(a[key],b[key])
            elif type(b)==list:
                if len(b)==len(prior.NAMES):
                    assert a[:-4]==b and len(a)==len(b)+4
                    if tag=='glint':assert all(v==a[-1]for v in a[-4:])
                else:assert a==b
            else:assert a==b
        walk(row['cases'],old['cases'])
        walk(row['peaks'],old['peaks'])

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    tag=sys.argv[1]
    file=tag+'_support'
    if '--rerun' in sys.argv:
        data=run(tag)
        check(tag,data)
        (E/(file+'.json')).write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
    else:check(tag,read(file))
