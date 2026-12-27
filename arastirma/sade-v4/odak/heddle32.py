"""Condition signed edge transport on measured flat tone, with optional consensus."""
from pathlib import Path
from types import FunctionType
import sys
import numpy as np
import weft30 as w
import pinion31 as c
from weft30 import p,t,replace,NETS,D,sha

NAMES=('plum','heddle','flax','satin')

def gain(j,d):
    scale=p.scale(j)
    if np.any(j<=0) or np.any(j>=1) or np.any(np.abs(d)>scale):return None
    return d/scale

def select(k,x,neighbours,gains):
    if k not in NAMES[1:]:raise ValueError(k)
    if not gains or not p.edge(x,neighbours):return None
    if k=='flax' and len(np.unique(np.vstack([x,neighbours]),axis=0))!=2:return None
    if k=='satin' and (len(gains)<2 or np.max(np.ptp(gains,axis=0))>2./255.):return None
    return gains[0]

BINARY="""
            vec3 other32=any(notEqual(q0C,b.rgb))?q0C:any(notEqual(q1C,b.rgb))?q1C:any(notEqual(q2C,b.rgb))?q2C:q3C;
            bool binary32=(all(equal(q0C,b.rgb))||all(equal(q0C,other32))) &&
                          (all(equal(q1C,b.rgb))||all(equal(q1C,other32))) &&
                          (all(equal(q2C,b.rgb))||all(equal(q2C,other32))) &&
                          (all(equal(q3C,b.rgb))||all(equal(q3C,other32)));
            edge29=edge29 && binary32;"""

def change(src,k):
    if k not in NAMES[1:]:raise ValueError(k)
    src=w.change(c.change(src,'pinion'),'weft')
    i=src.index('            if(edge29){')
    j=src.index('            '+p.CREST,i)
    middle=src[i:j]
    a=middle.index('                    const ivec2 axial29')
    b=middle.index('                        if(all(lessThanEqual(abs(d29)')
    lookup=middle[a:b]
    assert lookup.count('for(')==2 and lookup.count('norm29=')==1
    consensus=k=='satin'
    body=(BINARY if k=='flax'else '')+"""
            bool need32=now_at(g_place[0]).a<.999 || g_here>(pc.slot==0u?2./3.:5./6.);
            if(edge29 && need32){
                edge29=false;
                """+('int count32=0; vec3 lo32=vec3(1.),hi32=vec3(-1.);'if consensus else '')+'\n'+lookup+"""
                        if(any(lessThanEqual(j29,vec3(0.))) || any(greaterThanEqual(j29,vec3(1.))))continue;
                        if(any(greaterThan(abs(d29),norm29)))continue;
                        precise vec3 g32=d29/norm29;
                        """+("""if(count32==0)gain29=g32;
                        ++count32;
                        lo32=min(lo32,g32);hi32=max(hi32,g32);""" if consensus else
                        'gain29=g32; edge29=true; break;')+"""
                    }
                """+('edge29=count32>=2 && all(lessThanEqual(hi32-lo32,vec3(2./255.)));' if consensus else '')+"""
            }else edge29=false;
            if(edge29){goT=true;}else{
"""
    return replace(src,middle,body)

def laws(src):
    base=p.h.laws(src)['shuttle']
    return dict(plum=src,**{k:change(base,k)for k in NAMES[1:]})

def sources():
    return {**w.sources(),**c.sources(),**{k:sha(D/k)for k in ('HEDDLE32-PLAN.md','heddle32.py','test_heddle32.py',
          'evidence/pinion31_review.json','evidence/weft30_review.json')}}

harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=p.h.r.c.r.l.bind(NAMES,laws,harness,sources)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    if len(sys.argv)!=3:raise SystemExit('original Orchard capture and new path required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
