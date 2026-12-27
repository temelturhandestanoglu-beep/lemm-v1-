"""Analytical two-increment solve with an observation weight from the local residual."""
import sys
from types import FunctionType
from pathlib import Path
import numpy as np
import centerline as c
from summary import D,sha
from gaptrace import replace
NAMES=('plum','constant','residual','variance')
NETS=c.NETS
TAU=3./255.**2


def solve(a,b,u,v,slot,force=None):
    dot=lambda x,y:np.sum(x*y,-1,keepdims=True)
    r=2.*dot(a,b)/(dot(a,a)+dot(b,b)+TAU)
    x,y=(v,u)if slot else (u,v)
    e=y-r*x
    sq=dot(e,e)
    z=TAU+(1.-r*r)*dot(x,x)
    choices=(np.full_like(r,.5),TAU/(TAU+sq),z/(z+sq))
    out={}
    for name,w in zip(NAMES[1:],choices,strict=True):
        if force is not None:w=np.full_like(r,force)
        k=(1.-w)*r+w*r*r
        d=2.-w+w*r*r
        det=(1.+r*r)*d-k*k
        p=(d*x+(k*w)*y)/det
        q=(k*x+((1.+r*r)*w)*y)/det
        out[name]=(q if slot else p,p if slot else q,w,r,det)
    return out


START="""                precise vec3 obsU=pc.slot==0u ? incU : incV;
                precise vec3 obsV=pc.slot==0u ? incV : incU;
"""
WEIGHT="""                precise vec3 errR=obsV-rhoC*obsU;
                precise float varR=3./(255.*255.);
"""
END="""                precise float kR=(1.-wR)*rhoC+wR*(rhoC*rhoC);
                precise float baseR=1.+rhoC*rhoC;
                precise float diagR=2.-wR+wR*(rhoC*rhoC);
                precise float detR=baseR*diagR-kR*kR;
                precise vec3 freshR=(diagR*obsU+(kR*wR)*obsV)/detR;
                precise vec3 otherR=(kR*obsU+(baseR*wR)*obsV)/detR;
                first=clamp(first+(pc.slot==0u?freshR:otherR),0.,1.);
                o=clamp(o+(freshR+otherR),0.,1.);
            }
"""


def laws(src):
    def variant(name):
        weight='                precise float wR=.5;\n'
        if name!='constant':
            weight=WEIGHT
            if name=='variance':
                weight+='                varR+=(1.-rhoC*rhoC)*dot(obsU,obsU);\n'
            weight+='                precise float wR=varR/(varR+dot(errR,errR));\n'
        return replace(src,c.CONTROL,c.GATE+c.CORRELATION+START+weight+END)
    return dict(plum=src,**{name:variant(name)for name in NAMES[1:]})


def harness(src):
    return replace(replace(c.harness(src),'plum sum balance coupled','plum constant residual variance'),
                   '"plum","sum","balance","coupled"','"plum","constant","residual","variance"')


def sources():
    return {**c.sources(),**{k:sha(D/k)for k in ('PAIRWEIGHT-PLAN.md','PAIRWEIGHT-ERRATUM.md','pairweight.py','test_pairweight.py',
                                         'evidence/centerstats.json')}}


def bind():
    env=dict(vars(c.wc),NAMES=NAMES,laws=laws,harness=harness,sources=sources)
    env['prepare']=FunctionType(c.wc.prepare.__code__,env)
    return FunctionType(c.wc.record.__code__,env)


record=bind()


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)!=3:raise SystemExit('Orchard capture path and output directory required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
