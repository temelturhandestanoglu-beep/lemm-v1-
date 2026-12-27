"""Pointwise continuation of a measured edit at its actual network input."""
from pathlib import Path
from types import FunctionType
import sys
import pairweight as w
from pairweight import c,NETS
from summary import D,sha
from gaptrace import replace

NAMES=('plum','odds','curve','bridge')
MARK='            // V4_ROUTE\n'
FIX="""            /* transport */
            if(pc.strength_delta==1. && in_group() && v4_gap==0. && g_new>0. && !v4_valid){
                uvec2 locT=gl_LocalInvocationID.xy;
                uint posT=34u*locT.y+9u+locT.x;
                if(all(equal(b.rgb,colour_at(posT-1u))) && all(equal(b.rgb,colour_at(posT+1u))) &&
                   all(equal(b.rgb,colour_at(line_at(int(locT.y)-1)+locT.x))) &&
                   all(equal(b.rgb,colour_at(line_at(int(locT.y)+1)+locT.x)))){
                    precise vec3 inputT=pc.slot==0u?clamp(b.rgb,0.,1.):g_into;
                    precise vec3 obsT=g_fresh;
                    const float floorT=1./(255.*255.);
                    precise vec3 normT=inputT*(1.-inputT)+floorT;
                    precise vec3 xT=b.rgb;
                    precise vec3 dT=pc.slot==0u?obsT:obsT*(xT*(1.-xT)+floorT)/DENX;
                    BRIDGE1
                    first=clamp(post(0u,xT,xT+dT),0.,1.);
                    precise vec3 nextT=obsT*(first*(1.-first)+floorT)/DENS;
                    BRIDGE2
                    o=clamp(post(1u,first,first+nextT),0.,1.);
                }
            }
"""
BRIDGE="""bool trustT=pc.slot==1u && now_at(g_place[0]).a>=.999;
                    if(trustT){
                        vec3 originT,prevT;
                        seen_at(g_place[0],originT,prevT);
                        dT=prevT;
                    }"""


def transfer(name,i,j,z,tau=1./255.**2):
    d=j-i
    den=i*(1.-i)+tau
    if name=='odds':den=den+(z-i)*d
    return d*(z*(1.-z)+tau)/den


def expression(name):
    def den(x):return '(normT+('+x+'-inputT)*obsT)' if name=='odds' else 'normT'
    bridge=name=='bridge'
    return FIX.replace('DENX',den('xT')).replace('DENS',den('first')).replace(
        'BRIDGE1',BRIDGE if bridge else '').replace('BRIDGE2','if(trustT)nextT=obsT;' if bridge else '')


def laws(src):
    old=w.laws(src)['variance']
    return dict(plum=src,**{k:replace(old,MARK,expression(k)+MARK) for k in NAMES[1:]})


def harness(src):
    return replace(replace(c.wc.harness(src),' '.join(c.wc.NAMES),' '.join(NAMES)),
                   '","'.join(c.wc.NAMES),'","'.join(NAMES))


def sources():
    return {**w.sources(),**{k:sha(D/k)for k in ('TRANSPORT-PLAN.md','transport25.py','test_transport25.py',
                                                'evidence/phaseanchors.json')}}


record=FunctionType(w.bind.__code__,dict(vars(w),NAMES=NAMES,laws=laws,harness=harness,sources=sources))()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)!=3:raise SystemExit('Orchard capture path and new output directory required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
