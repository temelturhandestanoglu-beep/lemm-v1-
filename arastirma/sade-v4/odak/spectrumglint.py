"""Replay Glint with all nine frozen controls. This is a regression, not a new blind trial."""
from types import FunctionType
import sys,json
import numpy as np
from summary import D,E,read,sha
import glint as prior
import spectrummodel as model

NEW=tuple(model.PLAN)
NAMES=[*prior.NAMES,*NEW]
CODES=prior.CODES
G=prior.G
ENV=dict(vars(prior),NAMES=NAMES)
OLD=read('glint')


def sources():
    files=('spectrumglint.py','spectrummodel.py','spectrumbasis.py','spectrumplan.py',
           'evidence/spectrumfit.json','rgbprojection.py','evidence/glint.json')
    return {**prior.sources(),**{k:sha(D/k)for k in files}}


def display(t,m,check):
    key,base=prior.display(t,m,check)
    y=model.batch(t)
    assert tuple(y)==NEW and prior.V.digest(t)==key
    if check:
        again=model.batch((*t[:3],np.nan,*t[4:]))
        for n in NEW:np.testing.assert_array_equal(y[n],again[n])
    pixels=np.concatenate((base,np.stack(list(y.values()),2)),axis=2)
    assert np.isfinite(pixels).all() and pixels.min()>=0. and pixels.max()<=1.
    return key,pixels


ENV.update(display=display,sources=sources)
for k in ('stream','case','score_one','run'):
    env=vars(prior)[k]
    ENV[k]=FunctionType(env.__code__,ENV,k,env.__defaults__,env.__closure__)


def score(which,streams,images,guides,zones,off,idx,peaks):
    item=prior.score_one(which,streams,images,guides,zones,off,idx,peaks)
    current=streams[which][0]
    ref=OLD if which=='event'else OLD[which]
    case=list(ref['cases'].values())[idx]
    assert prior.V.digest((current[...,:len(prior.NAMES),:],)).hex()==case['outputs']
    return item


ENV['score_one']=score


def check(doc,previous):
    assert doc['sha256']==sources() and doc['scene']==previous['scene']==G.check()
    for k in G.STREAMS:
        row,old=[z if k=='event'else z[k] for z in (doc,previous)]
        assert row['names']==NAMES and old['names']==NAMES[:-4] and len(row['cases'])==32
        def walk(a,b):
            if type(b)==dict:
                assert list(a)==list(b)
                for key in b:
                    if key=='outputs':
                        assert a[key]!=b[key] and len(a[key])==len(b[key])
                    else:walk(a[key],b[key])
            elif type(b)==list:
                assert (a[:-4]==b and len(b)==len(prior.NAMES))or a==b
            else:assert a==b
        walk(row['cases'],old['cases'])
        walk(row['peaks'],old['peaks'])


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if '--rerun' in sys.argv:
        data=ENV['run']()
        check(data,read('glint'))
        (E/'glint_spectrum.json').write_text(json.dumps(data,separators=(',',':'),allow_nan=False)+'\n')
    else:check(read('glint_spectrum'),read('glint'))
