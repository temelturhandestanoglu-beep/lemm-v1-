"""Reconstruct unknown second responses from the secant of the response parabola."""
import sys
from pathlib import Path
from types import FunctionType
import numpy as np
import local26 as l
from local26 import t,replace,NETS
from summary import D,sha
NAMES=('plum','slope','secant','tangent')


def estimate(k,i,z,d):
    b=1.-z-i
    original=l.scale(i)
    if k=='tangent':
        return np.where(np.any(abs(d)>original,axis=-1,keepdims=True),d,d*l.scale(z)/original)
    if k not in ('slope','secant'):raise ValueError(k)
    denom=np.maximum(original,np.abs(d if k=='slope'else d*b))
    return d+(z-i)*(d*b/denom)


def change(src,k):
    if k=='tangent':
        body='return any(greaterThan(abs(d),den)) ? d : prior;'
    else:
        risk={'slope':'abs(d)','secant':'abs(d*b)'}[k]
        body="""precise vec3 b=1.-z-i;
    precise vec3 risk=RISK;
    precise vec3 bounded=d+(z-i)*(d*b/max(den,risk));
    return mix(prior,bounded,greaterThan(risk,den));""".replace('RISK',risk)
    head="""vec3 carry26(vec3 i,vec3 z,vec3 d,vec3 prior){
    precise vec3 den=i*(1.-i)+1./(255.*255.);
    BODY
}
""".replace('BODY',body)
    src=replace(src,l.MARKER,head+l.MARKER)
    src=replace(src,'vec3 gainL=vec3(0.);','vec3 gainL=vec3(0.),src26=vec3(0.),value26=vec3(0.);')
    src=replace(src,'?obsT:obsT*(xT*(1.-xT)+floorT)/normT;',
                '?obsT:carry26(inputT,xT,obsT,obsT*(xT*(1.-xT)+floorT)/normT);')
    src=replace(src,'gainL=obsT/normT;','gainL=obsT/normT; src26=inputT; value26=obsT;')
    src=replace(src,'precise vec3 predicted26=(pc.slot==0u?kL:newGain26)*normT;',
        '''precise vec3 second26=pc.slot==1u?nowL:otherL;
                            precise vec3 predicted26=carry26(pc.slot==0u?colourL:inL,inputT,
                                pc.slot==0u?oneL:second26,(pc.slot==0u?kL:newGain26)*normT);''')
    src=replace(src,l.FIRST,'if(pc.slot==1u)dT=carry26(colourL,xT,oneL,kL*(xT*(1.-xT)+floorT));')
    src=replace(src,'gainL=newGain26;','gainL=newGain26; src26=inL; value26=second26;')
    return replace(src,'nextT=gainL*(first*(1.-first)+floorT);',
                   'nextT=carry26(src26,first,value26,gainL*(first*(1.-first)+floorT));')


def laws(src):
    base=l.laws(src)['echo']
    return dict(plum=src,**{k:change(base,k)for k in NAMES[1:]})


def sources():
    return {**l.sources(),**{k:sha(D/k)for k in ('FINITE26-PLAN.md','finite26.py','test_finite26.py',
                          'evidence/fix26stats.json','evidence/scoreblind26.json')}}


harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=l.bind(NAMES,laws,harness,sources)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('assertions required')
    if len(sys.argv)!=3:raise SystemExit('original Orchard capture and new output path required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
