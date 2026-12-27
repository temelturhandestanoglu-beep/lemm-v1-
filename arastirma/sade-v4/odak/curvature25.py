"""Transport the current center measurement through an estimated local contrast response."""
from types import FunctionType
from pathlib import Path
import numpy as np
import sys
import reach25 as r
from reach25 import t,c,w,NETS
from summary import D,sha
from gaptrace import replace

NAMES=('plum','radial','diffuse','tensor')


def area(x):return x*(1.-x)+1./255.**2


def slope(x,f,l,mode,tau=1./255.**2):
    ratio=area(x[:,1:])/area(x[:,:1])
    u=l[:,1:]-l[:,:1]*ratio
    v=f[:,1:]-f[:,:1]*ratio
    numerator=(v*u).sum(1)
    denom=(u*u).sum(1)+4.*tau
    if mode=='diffuse':
        numerator=numerator.sum(-1,keepdims=True)
        denom=denom.sum(-1,keepdims=True)
    return np.clip(numerator/denom,-1.,1.)


FUN="""uint indexC(ivec2 p){
    return uint(int(line_at(p.y))+p.x);
}
vec3 laplaceC(ivec2 p){
    return colour_at(indexC(p))-.25*(colour_at(indexC(p+ivec2(1,0)))+
           colour_at(indexC(p-ivec2(1,0)))+colour_at(indexC(p+ivec2(0,1)))+
           colour_at(indexC(p-ivec2(0,1))));
}
"""
START="""            if (pc.strength_delta==1. && in_group() && pc.slot==0u &&
                !v4_valid && g_new>0. && v4_gap>0.){
                const float epsC=1./(255.*255.);
                precise vec3 Xc=b.rgb, Fc=g_fresh, Vc=Xc*(1.-Xc)+epsC;
                first=clamp(post(0u,Xc,Xc+Fc),0.,1.);
                precise vec3 Vf=first*(1.-first)+epsC;
"""
BODY="""                ivec2 ipC=ivec2(gl_LocalInvocationID.xy);
                precise vec3 lxC=laplaceC(ipC);
                precise vec3 uxC=vec3(0.), dxC=vec3(4.*epsC);
                precise vec3 lyC=first;
                const ivec2 crossC[4]=ivec2[4](ivec2(-1,0),ivec2(1,0),ivec2(0,-1),ivec2(0,1));
                for(int jC=0;jC<4;++jC){
                    ivec2 posC=ipC+crossC[jC];
                    uint idxC=indexC(posC);
                    precise vec3 xK=colour_at(idxC), fK=now_at(7u*idxC).rgb;
                    precise vec3 scaleC=(xK*(1.-xK)+epsC)/Vc;
                    precise vec3 uK=laplaceC(posC)-lxC*scaleC, vK=fK-Fc*scaleC;
                    uxC+=uK*vK;
                    dxC+=uK*uK;
                    lyC-=.25*(xK+fK);
                }
                precise vec3 gainC=clamp(GAIN_C,-1.,1.);
                precise vec3 secondC=(Fc-gainC*lxC)*Vf/Vc+gainC*lyC;
"""
END="""                o=clamp(post(1u,first,first+secondC),0.,1.);
            }
"""


def fragment(k):
    if k=='radial':return START+'                precise vec3 secondC=Fc*Vf/Vc;\n'+END
    expr='vec3(dot(uxC,vec3(1.))/dot(dxC,vec3(1.)))' if k=='diffuse' else 'uxC/dxC'
    return START+BODY.replace('GAIN_C',expr)+END


def laws(src):
    original=r.laws(src)['witness']
    def edit(k):
        a=original
        if k!='radial':
            marker='vec3 v4_picture(vec3 x,vec3 p,vec3 q){'
            a=replace(a,marker,FUN+marker)
        return replace(a,t.MARK,fragment(k)+t.MARK)
    return dict(plum=src,**{k:edit(k)for k in NAMES[1:]})


def sources():
    return {**r.sources(),**{k:sha(D/k)for k in ('CURVATURE-PLAN.md','curvature25.py','test_curvature25.py',
                                                'evidence/reach25stats.json')}}


harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=FunctionType(w.bind.__code__,dict(vars(w),NAMES=NAMES,laws=laws,harness=harness,sources=sources))()

if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)!=3:raise SystemExit('Orchard capture path and new output directory required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
