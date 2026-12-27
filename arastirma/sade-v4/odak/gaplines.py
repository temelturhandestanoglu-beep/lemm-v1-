"""Test whether the final RGB limiter creates new steps from common history increments."""
from pathlib import Path
from types import FunctionType
import numpy as np
import gapmodel
from rgbprojection import bounds,protect
from summary import read,sha,D

# Capture each unconstrained increment, without changing the frozen model.
def capture(pic):
    values=[]
    def tap(q,d):
        values.append(d)
        return gapmodel.limit(q,d)
    call=FunctionType(pic.__code__,dict(pic.__globals__,limit=tap),pic.__name__)
    call.__kwdefaults__=pic.__kwdefaults__
    return values,call


def batch(t):
    x,p,q,_,slot,_,past,trust,age,_=t
    assert np.all(trust==1.) and np.all(age==0.)
    terms,pic=capture(gapmodel.pic)
    out=pic(x,p,q,slot=slot,past=past)
    centre=pic(x,p,q,slot=slot,past=None)
    assert len(terms)==8
    lo,hi=bounds(q)
    for j,n in enumerate(('galena','umber'),2):
        raw=terms[j]
        fixed=terms[j+4]
        inc=raw-fixed
        np.testing.assert_allclose(inc-inc[...,1:2],0.,atol=1.e-14,rtol=0.)
        z=centre[n]-q
        # Fix the final static colour, then solve for the closest feasible common increment.
        low=(lo-z).max(-1,keepdims=True)
        high=(hi-z).min(-1,keepdims=True)
        assert low.max()<1.e-14 and high.min()>-1.e-14
        new=z+np.clip(inc[...,1:2],low,high)
        assert (lo-new).max()<1.e-14 and (new-hi).max()<1.e-14
        np.testing.assert_allclose(new-new[...,1:2],z-z[...,1:2],atol=1.e-14,rtol=0.)
        out[n+'_fixed']=np.clip(q+new,0.,1.)
        out[n+'_projected']=q+protect(q,raw)
        out[n+'_static']=centre[n]
    return out


def verify():
    doc=read('gaplines')
    old=read('lines_gap')
    parts=read('nullparts')
    assert doc['names']==old['names']+[n+'_'+k for n in ('galena','umber') for k in ('fixed','projected','static')]
    assert doc['sha256']=={**old['sha256'],'candidate':sha(D/'gaplines.py')}
    for section in ('groups','regions','terrain'):
        for name,row in old[section].items():
            for code in ('raw','fp16_rgb8'):
                for ref in ('hue','empty'):
                    data=doc[section][name][code][ref]
                    for k,v in row[code][ref].items():
                        if isinstance(v,list):assert data[k][:6]==v,(name,k)
                        else:assert data[k]==v
                    for i,parent in [(6,'helium'),(9,'horizon')]:
                        j=parts['names'].index(parent+'_centre')
                        # Terrain is a single image. It records changed pixels in lieu of temporal steps.
                        field='changed' if section=='terrain' else 'step_worse'
                        for k in ('new_over1','new_over2',field):
                            assert data[k][i+2]==parts[section][name][code][ref][k][j]
                            if code=='raw' and k!=field:
                                assert data[k][i]==data[k][i+2],(name,k)
    return {code:{ref:doc['groups']['normal'][code][ref]['new_over1'] for ref in ('hue','empty')}
            for code in ('raw','fp16_rgb8')}


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    print(read('gaplines')['names'])
    print(verify())
