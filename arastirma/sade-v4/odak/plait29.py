"""Estimate tone and signed edge contributions separately on newly exposed high-chroma edges."""
from pathlib import Path
from types import FunctionType
import sys
import numpy as np
import shuttle28 as h
from shuttle28 import replace,sha,D,t,NETS,scale,offsets

NAMES=('plum','tuck','plait','twill')
SHIFT=((-1,0),(1,0),(0,-1),(0,1))
FLAG='bool goT=false,flatR26=false,reuse27=false,paired28=false;'
START='if(pc.strength_delta==1. && in_group() && v4_gap==0. && g_new>0. && !v4_valid){'
CREST='bool crest26=all(lessThanEqual(highC,b.rgb))'
THOLE='goT=goT || paired28;\n            }'
FIRST='trustT=pc.slot==1u && now_at(g_place[0]).a>=.999;'
NEXT='if(trustT)nextT=obsT;'
END='shown[1]=nextT;'


def edge(x,u):
    return bool(np.any(u>2*x) and np.any(u<x))


def reuse(slot,confidence,age):
    return confidence>=.999 and age<=(5./6. if slot else 2./3.)


def estimate(i,z,f,j,d):
    g=d/scale(j)
    return f if np.max(np.abs(g))>1. else f+(z-i)*(1.-z-i)*g


LOOKUP="""
                if(!reuse27 && !(pc.slot==1u && now_at(g_place[0]).a>=.999 && g_here<=5./6.)){
                    const ivec2 axial29[4]=DIRECTIONS;
                    [[dont_unroll]] for(int row29=0;row29<4;++row29){
                        ivec2 off29=axial29[row29];
                        ivec2 pp29=ivec2(locT)+off29;
                        if(any(lessThan(ip+off29,ivec2(0))) || any(greaterThanEqual(ip+off29,ivec2(pc.size))))continue;
                        uint idx29=7u*uint(int(line_at(pp29.y))+pp29.x);
                        vec3 x29,a29;
                        seen_at(idx29,x29,a29);
                        if(any(notEqual(x29,b.rgb)))continue;
                        bool quiet29=true;
                        [[dont_unroll]] for(int k29=0;k29<4;++k29){
                            ivec2 u29=pp29+axial29[k29];
                            uint v29=uint(int(line_at(u29.y))+u29.x);
                            if(any(notEqual(colour_at(v29),x29)))quiet29=false;
                        }
                        if(!quiet29)continue;
                        precise vec3 j29=pc.slot==0u?clamp(x29,0.,1.):clamp(post(0u,x29,x29+a29),0.,1.);
                        precise vec3 d29=now_at(idx29).rgb;
                        precise vec3 norm29=j29*(1.-j29)+1./(255.*255.);
                        if(all(lessThanEqual(abs(d29),norm29)))gain29=d29/norm29;
                        break;
                    }
                }""".replace('DIRECTIONS',offsets(SHIFT))


def change(src,k):
    if k not in NAMES[1:]:raise ValueError(k)
    fixed=k=='tuck'
    gap='v4_gap<1.' if k=='twill' else 'v4_gap==0.'
    src=replace(src,FLAG,FLAG+' bool edge29=false;'+('' if fixed else ' precise vec3 gain29=vec3(0.);'))
    src=replace(src,START,'if(pc.strength_delta==1. && in_group() && '+gap+' && g_new>0. && (!v4_valid || g_here>0.)){')
    src=replace(src,CREST,'''edge29=g_here>0. && any(greaterThan(highC,2.*b.rgb)) && any(lessThan(lowC,b.rgb));
            if(edge29){
                goT=true;
                reuse27=pc.slot==0u && now_at(g_place[0]).a>=.999 && g_here<=2./3.;'''+(''if fixed else LOOKUP)+'''
            }else if(!v4_valid && v4_gap==0.){
            '''+CREST)
    src=replace(src,THOLE,THOLE+'\n            }')
    def transport(z):
        return 'obsT' if fixed else 'obsT+('+z+'-inputT)*(1.-'+z+'-inputT)*gain29'
    src=replace(src,FIRST,'''if(edge29 && pc.slot==1u)dT='''+transport('xT')+''';
                    trustT=pc.slot==1u && now_at(g_place[0]).a>=.999 && (!edge29 || g_here<=5./6.);''')
    return replace(src,NEXT,'if(edge29)nextT='+transport('first')+';\n                    '+NEXT)


def laws(src):
    base=h.laws(src)['shuttle']
    return dict(plum=src,**{k:change(base,k) for k in NAMES[1:]})


def sources():
    return {**h.sources(),**{k:sha(D/k)for k in ('PLAIT29-PLAN.md','plait29.py','test_plait29.py',
             'evidence/shuttle28stats.json','evidence/brake28.json','evidence/review28.json')}}


harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=h.r.c.r.l.bind(NAMES,laws,harness,sources)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    if len(sys.argv)!=3:raise SystemExit('original Orchard capture and new output path required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
