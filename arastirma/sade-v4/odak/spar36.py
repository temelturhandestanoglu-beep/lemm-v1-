"""Direction-aware response at a newly revealed, unpaired colour crest."""
from pathlib import Path
from types import FunctionType
import sys
import numpy as np
import mast35 as m
from mast35 import D,sha,replace,t,NETS
from pinion31 import project,scale

NAMES=('plum','spar','yard','jib')

def room(z,f):
    return np.where(f<0,z,1.-z)

def estimate(k,x,i,f):
    """One slot, no style, given that the crest has no pair or history."""
    if k not in NAMES[1:]:raise ValueError(k)
    e=i-x
    active=(e*f>0)&((.5-i)*f>0)&(np.minimum(x-e,1.-x+e)<0)&(np.minimum(i,1.-i)>0)
    active &= (np.abs(f)<=room(i,f))&np.all(np.abs(f)<=scale(i))
    ratio=np.divide(f,room(i,f),out=np.zeros_like(f,dtype=float),where=active)
    a=np.where(active,f if k=='spar' else ratio*room(x,f),project('pinion',i,x,f))
    p=np.clip(x+a,0.,1.)
    b=project('pinion',i,p,f)
    if k=='jib':b=np.where(active,ratio*room(p,f),b)
    return a,b,active

FLAG='bool goT=false,'
CREST='bool crest26=all('
DECL='bool trustT=false;'
FIRST=m.m.FIRST
SECOND=m.m.SECOND
GUARD="""if(crest26 && pc.slot==1u && !paired28 && !trustT && !flatR26 && !edge29 &&
                       now_at(g_place[0]).a==0. && all(lessThanEqual(abs(obsT),normT))){
                        precise vec3 e36=inputT-xT;
                        precise vec3 mirror36=xT-e36;
                        bvec3 sign36=lessThan(obsT,vec3(0.));
                        precise vec3 room36=mix(1.-inputT,inputT,sign36);
                        mask36=lessThan(min(mirror36,1.-mirror36),vec3(0.));
                        mask36=mix(bvec3(false),mask36,greaterThan(min(inputT,1.-inputT),vec3(0.)));
                        mask36=mix(bvec3(false),mask36,greaterThan(e36*obsT,vec3(0.)));
                        mask36=mix(bvec3(false),mask36,greaterThan((.5-inputT)*obsT,vec3(0.)));
                        mask36=mix(bvec3(false),mask36,lessThanEqual(abs(obsT),room36));"""
DIRECTION="""
                        ratio36=obsT/mix(vec3(1.),room36,mask36);
                        dT=mix(dT,ratio36*mix(1.-xT,xT,sign36),mask36);"""
BOTH="""
                    nextT=mix(nextT,ratio36*mix(1.-first,first,lessThan(obsT,vec3(0.))),mask36);"""

def change(src,k):
    if k not in NAMES[1:]:raise ValueError(k)
    src=replace(src,FLAG,'bool crest26=false; '+FLAG)
    src=replace(src,CREST,'crest26=all(')
    src=replace(src,DECL,DECL+' bvec3 mask36=bvec3(false); precise vec3 ratio36=vec3(0.);')
    law='\n                        dT=mix(dT,obsT,mask36);' if k=='spar' else DIRECTION
    src=replace(src,FIRST,GUARD+law+'\n                    }\n                    '+FIRST)
    return replace(src,SECOND,SECOND+BOTH) if k=='jib' else src

def laws(src):
    base=m.laws(src)['mast']
    return dict(plum=src,**{k:change(base,k)for k in NAMES[1:]})

def sources():
    files=('spar36.py','SPAR36-PLAN.md','test_spar36.py','evidence/driftloss35.json',
           'evidence/wiretrace35.json','evidence/mast35stats.json')
    return {**m.sources(),**{k:sha(D/k)for k in files}}

harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=m.h.p.h.r.c.r.l.bind(NAMES,laws,harness,sources)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('enable assertions')
    if len(sys.argv)!=3:raise SystemExit('original Orchard capture and new output path required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
