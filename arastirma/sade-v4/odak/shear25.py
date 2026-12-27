"""İlk açık ikinci yuvada dört komşudan iki simetrik eğim."""
import sys
from pathlib import Path
from types import FunctionType
import numpy as np
import transport25 as t
from transport25 import NETS,c,w
from summary import D,sha
from gaptrace import replace

NAMES=("plum","shear","gain","ridge")


def span(z):
    return z*(1.-z)+1./255.


def slope(name,j,h):
    """Konum sırası merkez, sol, sağ, üst, alt. Son iki boyut 5 × RGB."""
    assert name in NAMES[1:] and j.shape==h.shape and j.shape[-2:]==(5,3)
    def diff(x):return (x[...,[2,4],:]-x[...,[1,3],:])*.5
    u,v=diff(j),diff(h)
    curve=j[...,:1,:]-.5*(j[...,[1,3],:]+j[...,[2,4],:])
    energy=lambda x:np.sum(x*x,axis=(-2,-1))
    norm=energy(u)
    lam=energy(v)+energy(curve)
    if name=="ridge":
        a,b=u[...,0,:],u[...,1,:]
        z=np.cross(a,b)
        den=np.sum(z*z,axis=-1)+lam*(norm+lam)
        u=np.stack((np.cross(b,z),np.cross(z,a)),axis=-2)+lam[...,None,None]*u
    else:
        den=norm+lam
    out=np.swapaxes(v,-1,-2)@u
    return np.divide(out,den[...,None,None],out=np.zeros_like(out),where=den[...,None,None]>0.)


def transfer(name,x,o,n,actual,fresh,z):
    """Gerçek giriş ve ölçüyle, seçilen z noktasında katkı. post dışarıda kalır."""
    j=np.clip(x+o,0.,1.)
    h=n*span(actual)[...,None,:]/span(j) if name=="gain" else n
    value=fresh+(slope(name,j,h)@(z-actual)[...,None])[...,0]
    return value*(span(z)/span(actual)) if name=="gain" else value


SAMPLE="""                        vec3 srcK, oldK;
                        seen_at(g_place[0],srcK,oldK);
                        precise vec3 centerK=clamp(srcK+oldK,0.,1.);
"""
NEIGHBOUR="""                        uint at{axis}K=7u*({address});
                        seen_at(at{axis}K,srcK,oldK);
                        precise vec3 j{axis}K=clamp(srcK+oldK,0.,1.);
                        precise vec3 h{axis}K=now_at(at{axis}K).rgb{scale};
"""
PAIR="""                        precise vec3 uxK=.5*(jRK-jLK), uyK=.5*(jDK-jUK);
                        precise vec3 vxK=.5*(hRK-hLK), vyK=.5*(hDK-hUK);
                        precise vec3 cxK=centerK-.5*(jRK+jLK), cyK=centerK-.5*(jDK+jUK);
                        precise float baseK=dot(uxK,uxK)+dot(uyK,uyK);
                        precise float regK=(dot(vxK,vxK)+dot(vyK,vyK))+(dot(cxK,cxK)+dot(cyK,cyK));
"""
SIMPLE="""                        precise vec3 axK=uxK, ayK=uyK;
                        precise float denK=baseK+regK;
"""
RIDGE="""                        precise vec3 crossK=cross(uxK,uyK);
                        precise vec3 axK=cross(uyK,crossK)+regK*uxK;
                        precise vec3 ayK=cross(crossK,uxK)+regK*uyK;
                        precise float denK=dot(crossK,crossK)+regK*(baseK+regK);
"""
STEP="""                        precise vec3 offset{tag}K={point}-inputT;
                        precise vec3 delta{tag}K=vxK*dot(axK,offset{tag}K)+vyK*dot(ayK,offset{tag}K);
                        precise vec3 value{tag}K=(obsT+delta{tag}K/safeK){scale};
                        {target}=clamp(post({stage}u,{point},{point}+value{tag}K),0.,1.);
"""


def body(name):
    assert name in NAMES[1:]
    gain=name=="gain"
    def h(x):return "("+x+"*(1.-"+x+")+1./255.)"
    src=SAMPLE
    if gain:src+="                        precise vec3 spanK="+h("inputT")+";\n"
    for axis,address in (("L","posT-1u"),("R","posT+1u"),("U","line_at(int(locT.y)-1)+locT.x"),
                         ("D","line_at(int(locT.y)+1)+locT.x")):
        scale="*spanK/"+h("j"+axis+"K") if gain else ""
        src+=NEIGHBOUR.format(axis=axis,address=address,scale=scale)
    src+=PAIR+(RIDGE if name=="ridge" else SIMPLE)
    src+="                        precise float safeK=denK>0.?denK:1.;\n"
    for tag,point,target,stage in (("A","xT","first",0),("B","first","o",1)):
        scale="*("+h(point)+"/spanK)" if gain else ""
        src+=STEP.format(tag=tag,point=point,target=target,stage=stage,scale=scale)
    return src


GATE="                    if(pc.slot==1u && now_at(g_place[0]).a==0.){\n"


def expression(name):
    bridge=t.expression("bridge")
    start=bridge.index("                    precise vec3 dT=")
    end=bridge.index("                }\n            }\n",start)
    original=bridge[start:end]
    return replace(bridge,original,GATE+body(name)+"                    }else{\n"+original+"                    }\n")


def laws(src):
    old=w.laws(src)["variance"]
    return dict(plum=src,**{k:replace(old,t.MARK,expression(k)+t.MARK) for k in NAMES[1:]})


def harness(src):
    return replace(replace(c.wc.harness(src)," ".join(c.wc.NAMES)," ".join(NAMES)),
                   '","'.join(c.wc.NAMES),'","'.join(NAMES))


def sources():
    return {**t.sources(),**{k:sha(D/k) for k in ("SHEAR-PLAN.md","shear25.py","test_shear25.py",
                                                   "evidence/phaseobs.json")}}


record=FunctionType(w.bind.__code__,dict(vars(w),NAMES=NAMES,laws=laws,harness=harness,sources=sources))()

if __name__=="__main__":
    if not __debug__:raise RuntimeError("Denetimler açık olmalı")
    if len(sys.argv)!=3:raise SystemExit("Orchard yakalaması ve yeni çıktı dizini gerekiyor")
    record(*(Path(x).resolve() for x in sys.argv[1:]))
