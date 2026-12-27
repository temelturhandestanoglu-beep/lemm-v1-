"""Infer the missing pass from response-consistent pairs in the existing shared footprint."""
import sys
from pathlib import Path
from types import FunctionType
import numpy as np
import rivet27 as r
from rivet27 import D,NETS,sha,replace,t
from local26 import directions,offsets,scale

NAMES=('plum','shuttle','spool','loom')
RING=[(i,j) for j in range(-1,2) for i in range(-1,2) if i or j]+directions(0)


def project(p,i,d):
    return d if np.any(np.abs(d)>scale(p))else d*scale(i)/scale(p)


def infer(slot,x,i,f,a,b):
    estimate=project(np.clip(x+a,0.,1.),i,b)if slot else a
    residual=f-estimate
    if np.max(np.abs(residual))>.5/255.:return None
    return (a,b+residual) if slot else (f,b)


def consensus(samples):
    return len(samples)>=2 and np.max(np.ptp(samples,axis=0))<=1./255.


GATE='goT=reuse27 || crest26 || flatR26 || (pc.slot==1u && now_at(g_place[0]).a>=.999);'
BODY="""
            if(CREST!flatR26 && !reuse27 && !(pc.slot==1u && now_at(g_place[0]).a>=.999)){
                const ivec2 places28[16]=SITES;
                float best28=2.;
                INIT
                [[dont_unroll]] for(int n28=0;n28<16;++n28){
                    ivec2 offset28=places28[n28];
                    if(any(lessThan(ip+offset28,ivec2(0))) || any(greaterThanEqual(ip+offset28,ivec2(pc.size))))continue;
                    ivec2 q28=ivec2(locT)+offset28;
                    uint at28=7u*uint(int(line_at(q28.y))+q28.x);
                    vec3 x28,prev28;
                    seen_at(at28,x28,prev28);
                    if(any(notEqual(x28,b.rgb)))continue;
                    vec4 v28=now_at(at28);
                    if(v28.a<.999 || own_at(at28).a>2./3.)continue;
                    precise vec3 a28=pc.slot==0u?v28.rgb:prev28;
                    precise vec3 d28=pc.slot==0u?prev28:v28.rgb;
                    precise vec3 predicted28=a28;
                    if(pc.slot==1u){
                        precise vec3 p28=clamp(post(0u,x28,x28+a28),0.,1.);
                        const float e28=1./(255.*255.);
                        predicted28=carry26(p28,g_into,d28,d28*(g_into*(1.-g_into)+e28)/(p28*(1.-p28)+e28));
                    }
                    precise vec3 err28=g_fresh-predicted28;
                    float cost28=v4_abs(err28);
                    if(cost28>.5/255.)continue;
                    VOTE
                    if(cost28<best28){
                        best28=cost28;
                        pairA28=a28;
                        pairB28=pc.slot==0u?d28:d28+err28;
                    }
                }
                paired28=best28<=.5/255.CHECK;
                goT=goT || paired28;
            }"""


def change(src,k):
    if k not in NAMES[1:]:raise ValueError(k)
    vote=k=='spool'
    body=BODY.replace('CREST','' if k=='loom' else 'crest26 && ').replace('SITES',offsets(RING))
    body=body.replace('INIT','int count28=0; vec3 lo28=vec3(2.),hi28=vec3(-2.);' if vote else '')
    body=body.replace('VOTE','''vec3 absent28=pc.slot==0u?d28:a28;
                    lo28=min(lo28,absent28);hi28=max(hi28,absent28);++count28;'''if vote else '')
    body=body.replace('CHECK',' && count28>=2 && v4_abs(hi28-lo28)<=1./255.'if vote else '')
    src=replace(src,'bool goT=false,flatR26=false,reuse27=false;',
        'bool goT=false,flatR26=false,reuse27=false,paired28=false; vec3 pairA28=vec3(0.),pairB28=vec3(0.);')
    src=replace(src,GATE,GATE+body)
    src=replace(src,'shown[0]=dT;','shown[0]=(paired28 && pc.slot==1u)?pairA28:dT;')
    return replace(src,'shown[1]=nextT;','if(paired28)nextT=pairB28;\n                    shown[1]=nextT;')


def laws(src):
    base=r.laws(src)['tenon']
    return dict(plum=src,**{k:change(base,k) for k in NAMES[1:]})


def sources():
    return {**r.sources(),**{k:sha(D/k)for k in ('SHUTTLE28-PLAN.md','shuttle28.py','test_shuttle28.py',
             'evidence/rivet27stats.json','evidence/assess27.json','evidence/rivetsteps27.json')}}


harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=r.c.r.l.bind(NAMES,laws,harness,sources)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    if len(sys.argv)!=3:raise SystemExit('original Orchard capture and new output path required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
