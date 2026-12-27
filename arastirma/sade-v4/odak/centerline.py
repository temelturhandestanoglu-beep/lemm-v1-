"""Solve for both display increments simultaneously, on either side of history acquisition."""
import sys
from types import FunctionType
from pathlib import Path
import numpy as np
import wallcapture as wc
from summary import D,sha
from gaptrace import replace

NAMES=('plum','sum','balance','coupled')
NETS=wc.NETS
CONTROL="""            if(pc.strength_delta==1. && in_group() && v4_valid && v4_gap==0. && g_new>0. &&
               length(g_moves*pc.mscale)<.25 && v4_change==0.) {
                precise vec3 orgP=clamp(g_first,0.,1.),orgQ=clamp(g_both,0.,1.);
"""+wc.END+"""
            }
"""
GATE="""            if(pc.strength_delta==1. && in_group() && v4_gap==0. && g_new>0. &&
               (!v4_valid || (length(g_moves*pc.mscale)<.25 && v4_change==0.))) {
                precise vec3 centerP=clamp(g_first,0.,1.),centerQ=clamp(g_both,0.,1.);
                precise vec3 incU=centerP-first,incV=(centerQ-o)-incU;
"""
CORRELATION="""                precise vec3 incA=first-b.rgb,incB=o-first;
                precise float rhoC=2.*dot(incA,incB)/(dot(incA,incA)+dot(incB,incB)+3./(255.*255.));
"""
LAWS={
    'sum':"""                first=clamp(first+(.5*(centerQ-o)),0.,1.);
                o=centerQ;
""",
    'balance':CORRELATION+"""                precise vec3 halfC=(incU-incV)/(2.+4.*(rhoC*rhoC));
                first=clamp(first+(.5*(centerQ-o)+halfC),0.,1.);
                o=centerQ;
""",
    'coupled':CORRELATION+"""                precise vec3 baseC=(pc.slot==0u?incU:incV)/(2.+rhoC*rhoC);
                precise vec3 updateA=(pc.slot==0u?2.:rhoC)*baseC;
                first=clamp(first+updateA,0.,1.);
                o=clamp(o+((2.+rhoC)*baseC),0.,1.);
"""}


def solve(a,b,u,v,slot):
    dot=lambda x,y:np.sum(x*y,-1,keepdims=True)
    rho=2.*dot(a,b)/(dot(a,a)+dot(b,b)+3./255.**2)
    mid=.5*(u+v)
    h=(u-v)/(2.+4.*rho**2)
    t=(v if slot else u)/(2.+rho**2)
    pair=(2.*t,rho*t)
    return dict(sum=(mid,mid),balance=(mid+h,mid-h),coupled=pair[::-1] if slot else pair)


def laws(src):
    assert src.count(CONTROL)==1
    return dict(plum=src,**{k:replace(src,CONTROL,GATE+s+'            }\n')for k,s in LAWS.items()})


def harness(src):
    h=wc.harness(src)
    return replace(replace(h,'plum plain full phase','plum sum balance coupled'),
                   '"plum","plain","full","phase"','"plum","sum","balance","coupled"')


def sources():
    return {**wc.sources(),**{k:sha(D/k)for k in ('CENTERLINE-PLAN.md','centerline.py','test_centerline.py',
               'evidence/earlycontrast.json','evidence/pathlimit.json')}}


def bind():
    env=dict(vars(wc),NAMES=NAMES,laws=laws,harness=harness,sources=sources)
    env['prepare']=FunctionType(wc.prepare.__code__,env)
    return FunctionType(wc.record.__code__,env)


record=bind()


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)!=3:raise SystemExit('Orchard capture path and output directory required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
