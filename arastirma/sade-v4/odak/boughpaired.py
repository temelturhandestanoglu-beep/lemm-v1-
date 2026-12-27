"""Replay all five historical scenes. Independently score the original cohorts, including empty peaks."""
from types import FunctionType
import sys,json
import numpy as np
from summary import D,E,read,sha
import glint,chase,driftwall,fern
import runpy
from types import SimpleNamespace
ridge=SimpleNamespace(**runpy.run_path(str(D/'ridge.py')))
import boughmodel as model

NEW=tuple(model.PLAN)
SCENES={'glint':glint,'chase':chase,'driftwall':driftwall,'fern':fern,'ridge':ridge}

def sources(tag):
    files=('boughpaired.py','boughmodel.py','boughplan.py','BOUGH-PLAN.md','evidence/boughfit.json','evidence/branchfit.json',
           'supportmodel.py','supportplan.py','nullplan.py','evidence/sensitivity.json',
           'evidence/supportfit.json','rgbprojection.py','evidence/'+tag+'.json')
    return {**SCENES[tag].sources(),**{k:sha(D/k)for k in files}}

def section(doc,k):
    return doc if k=='event' else doc[k]

def run(tag):
    prior=SCENES[tag]
    old=read(tag)
    count=len(prior.NAMES)
    legacy=prior.empty_peaks()
    def display(t,m,check):
        key,base=prior.display(t,m,check)
        y=model.batch(t)
        assert tuple(y)==NEW and prior.V.digest(t)==key
        full=np.broadcast_to(t[7],t[0].shape[:-1])>=1.
        if tag=='glint':assert np.all(full)
        for a,b in zip(NEW[::2],NEW[1::2],strict=True):
            assert np.array_equal(y[a][full],y[b][full])
        if check:
            again=model.batch((*t[:3],np.nan,*t[4:]))
            for n in NEW:np.testing.assert_array_equal(y[n],again[n])
        pixels=np.concatenate((base,np.stack(list(y.values()),2)),axis=2)
        assert np.isfinite(pixels).all() and pixels.min()>=0. and pixels.max()<=1.
        return key,pixels
    fn='score_one' if tag=='glint' else 'score'
    def score(which,streams,*args):
        f=getattr(prior,fn)
        controls={k:(np.ascontiguousarray(a[...,:count,:]),*rest)for k,(a,*rest)in streams.items()}
        before=f(which,controls,*args[:-1],legacy[which])
        previous=list(section(old,which)['cases'].values())[args[-2]]
        assert before==previous,(tag,which,args[-2])
        result=f(which,streams,*args)
        if tag=='driftwall' and which=='event':
            # These contrasts refer to old methods only. Keep the recomputed values.
            result['contrast']=before['contrast']
        return result
    env=dict(vars(prior),display=display,NAMES=[*prior.NAMES,*NEW],sources=lambda:sources(tag))
    env[fn]=score
    for k in ('stream','case','run'):
        f=vars(prior)[k]
        env[k]=FunctionType(f.__code__,env,k,f.__defaults__,f.__closure__)
    doc=env['run']()
    for stream,series in legacy.items():
        expected=section(old,stream)['peaks']
        assert set(expected)==set(series)
        for code,zones in series.items():
            assert set(expected[code])==set(zones)
            for tag,stats in zones.items():
                row=expected[code][tag]
                assert set(row)==set(stats)
                for key,values in stats.items():
                    assert values.tolist()==row[key],(stream,code,tag,key)
    return doc

def check(tag,doc):
    prior=SCENES[tag]
    previous=read(tag)
    assert doc['sha256']==sources(tag) and doc['scene']==previous['scene']==prior.G.check()
    count=len(prior.NAMES)
    for k in prior.G.STREAMS:
        row,old=[section(z,k)for z in (doc,previous)]
        assert row['names']==[*prior.NAMES,*NEW] and old['names']==row['names'][:-4] and len(row['cases'])==32
        def walk(a,b):
            if type(b)==dict:
                assert list(a)==list(b)
                for key in b:
                    if key=='outputs':
                        assert a[key]!=b[key] and len(a[key])==len(b[key])
                    else:walk(a[key],b[key])
            elif type(b)==list and len(b)==count and len(a)!=len(b):
                assert a[:-4]==b and len(a)==count+4
            else:assert a==b
        walk(row['cases'],old['cases'])
        # For added events, the original V3 column is always zero.
        # Its placeholder is the first occupied case in this exact cohort.
        for code,zones in row['peaks'].items():
            ref=old['peaks'][code]
            assert zones.keys()==ref.keys()
            for zone,items in zones.items():
                assert ref[zone].keys()<=items.keys()
                for key,values in items.items():
                    assert len(values)==count+4
                    for v in values:
                        a,b,c,i,t,x,y=v
                        assert 0<=i<32 and t>=0 and np.isfinite(v).all()
                        assert abs(a-(c-b if key.endswith('_growth')else c))<1.e-9
                    if key.startswith('new_'):
                        assert values[0][:3]==[0.]*3
                        stub=next(v for v in values if v[0]==0.)
                        assert all(v==stub for v in values if v[0]==0.)
                        assert min(v[3] for v in values if v[0]>0.)>=stub[3]
                        prev=ref[zone].get(key)
                        if prev is None:assert all(v[0]==0. for v in values[:count])
                        else:
                            for l,r in zip(values[:count],prev,strict=True):
                                if l!=r:assert l[:3]==r[:3]==[0.]*3
                    else:assert ref[zone][key]==values[:count]

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    tag=sys.argv[1]
    file=tag+'_bough'
    if '--rerun' in sys.argv:
        data=run(tag)
        (E/(file+'.json')).write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
    check(tag,read(file))
