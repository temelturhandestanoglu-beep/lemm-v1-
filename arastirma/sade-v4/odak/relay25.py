"""Transfer local response coefficients only to the center input, with asymmetric provenance."""
from types import FunctionType
from pathlib import Path
import sys,numpy as np
import transport25 as t
from transport25 import c,w,replace,NETS
from summary import D,sha
NAMES=('plum','link','chord','relay')
LIMIT=1./255.+1./1024.


def pick(delta,age,trust):
    return min((j for j,d in enumerate(delta)if trust[j]>=.999 and d<=LIMIT),
               key=lambda j:(delta[j],age[j],j),default=-1)


def position(axis,delta):
    return np.clip(np.dot(axis,delta)/max(np.dot(axis,axis),1.e-12),0.,1.)


SELECT="""                    vec3 gainL=obsT/normT;
                    if(!trustT && ACTIVE_L){
                        float closestL=2., ageL=2.;
                        vec3 otherL=vec3(0.), nowL=vec3(0.), colourL=vec3(0.);
                        for(int kL=1;kL<=8;++kL){
                            uint atL=g_place[kL];
                            vec4 vL=now_at(atL);
                            vec3 xL,oL;
                            seen_at(atL,xL,oL);
                            float aL=own_at(atL).a;
                            float dL=v4_abs(xL-xT);
                            if(vL.a>=.999 && dL<=1./255.+1./1024. && USABLE_L &&
                               (dL<closestL || (dL==closestL && aL<ageL))){
                                closestL=dL;
                                ageL=aL;
                                colourL=xL;
                                nowL=vL.rgb;
                                otherL=oL;
                            }
                        }
                        if(closestL<2.){
                            precise vec3 oneL=pc.slot==1u?otherL:nowL;
                            precise vec3 kL=oneL/(colourL*(1.-colourL)+floorT);
                            if(pc.slot==1u)dT=kL*(xT*(1.-xT)+floorT);
                            SECOND_L
                        }
                    }
"""
CHORD="""precise vec3 axisL=inputT-xT;
                            precise float tL=clamp(dot(dT,axisL)/max(dot(axisL,axisL),1.e-12),0.,1.);
                            gainL=kL+tL*(gainL-kL);"""
RELAY="""precise vec3 inL=clamp(post(0u,colourL,colourL+oneL),0.,1.);
                            gainL=(pc.slot==1u?nowL:otherL)/(inL*(1.-inL)+floorT);"""


def expression(k):
    extra=SELECT.replace('ACTIVE_L','true' if k=='relay' else 'pc.slot==1u').replace(
        'USABLE_L','(pc.slot==1u || aL==0.)' if k=='relay' else 'true').replace(
        'SECOND_L',dict(link='',chord=CHORD,relay=RELAY)[k])
    src=t.expression('bridge')
    mark='                    first=clamp(post('
    src=replace(src,mark,extra+mark)
    if k=='link':return src
    return replace(src,'obsT*(first*(1.-first)+floorT)/normT','gainL*(first*(1.-first)+floorT)')


def laws(src):
    old=w.laws(src)['variance']
    return dict(plum=src,**{k:replace(old,t.MARK,expression(k)+t.MARK) for k in NAMES[1:]})


def sources():
    return {**t.sources(),**{k:sha(D/k)for k in ('RELAY-PLAN.md','relay25.py','test_relay25.py',
                                                'evidence/transportstats.json')}}


harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=FunctionType(w.bind.__code__,dict(vars(w),NAMES=NAMES,laws=laws,harness=harness,sources=sources))()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)!=3:raise SystemExit('Orchard capture path and new output directory required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
