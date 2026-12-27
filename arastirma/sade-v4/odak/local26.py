"""Local response-domain tests. The shader never observes the paired evaluation or reference."""
from pathlib import Path
from types import FunctionType
import sys
import numpy as np
import reach25 as r
from reach25 import t,w,c,replace,NETS
import postmerge25 as pm
from summary import D,sha
NAMES=('plum','echo','domainfix','accordfix')
RADII={'echo':0,'domain':2,'accord':1}
MARKER='vec3 v4_picture(vec3 x,vec3 p,vec3 q){'


def directions(radius):
    d=4-radius
    # Outside the central 16 rows the horizontal footprint narrows.
    e=9 if radius==0 else 5-radius
    return [(-d,-d),(d,-d),(-d,d),(d,d),(e,0),(-e,0),(0,e),(0,-e)]


def diamond(radius):
    return [(x,y)for x in range(-radius,radius+1)for y in range(-radius,radius+1)
            if abs(x)+abs(y)<=radius]


def scale(x):return x*(1.-x)+1./255.**2


def permitted(slot,i,f,a,b):
    return bool(np.max(np.abs((b if slot else a)*scale(i)-f))<=.5/255.)


def template():
    return r.expand(MARKER+'\n'+r.r.expression('relay'),'cadence')


def offsets(points):
    return 'ivec2[]('+','.join('ivec2(%d,%d)'%p for p in points)+')'


def helpers(radius):
    ring=[p for p in diamond(radius)if p!=(0,0)]
    return """uint addr26(ivec2 p){
    return uint(int(line_at(p.y))+p.x);
}
const ivec2 sites26[8]=SITES;
const ivec2 ring26[COUNT]=RING;
bool matches26(ivec2 pos, vec3 x){
    for(int j=0;j<COUNT;++j)
        if(any(notEqual(x,colour_at(addr26(pos+ring26[j])))))return false;
    return true;
}
""".replace('SITES',offsets(directions(radius))).replace('RING',offsets(ring)).replace('COUNT',str(len(ring)))


PHASE="""bool shadow26(ivec2 p,vec3 other){
    for(int k=0;k<4;++k){
        vec3 src,old;
        seen_at(7u*addr26(p+ring26[k]),src,old);
        if(v4_abs(old-other)>1./255.+1./1024.)return false;
    }
    return true;
}
"""
FIRST='if(pc.slot==1u)dT=kL*(xT*(1.-xT)+floorT);'
SECOND='gainL=(pc.slot==1u?nowL:otherL)/(inL*(1.-inL)+floorT);'
CHECK="""precise vec3 newGain26=(pc.slot==1u?nowL:otherL)/(inL*(1.-inL)+floorT);
                            precise vec3 predicted26=(pc.slot==0u?kL:newGain26)*normT;
                            if(v4_abs(predicted26-obsT)<=.5/255.){
                                if(pc.slot==1u)dT=kL*(xT*(1.-xT)+floorT);
                                gainL=newGain26;
                            }"""


def model(src,k):
    k=k.removesuffix('fix')
    rad=RADII[k]
    if rad:
        src=replace(src,MARKER,helpers(rad)+(PHASE if k=='accord' else '')+MARKER)
        src=replace(src,'if(!trustT && true){','if(!trustT && matches26(ivec2(locT),xT)){')
        src=replace(src,'uint atL=g_place[kL];','ivec2 site26=ivec2(locT)+sites26[kL-1];\n'
                    '                            uint atL=7u*addr26(site26);')
        check='if(!matches26(site26,xL))continue;\n                                '
        if k=='accord':
            check+='if(pc.slot==1u && !shadow26(site26,oL))continue;\n                                '
        src=replace(src,'closestL=dL;',check+'closestL=dL;')
    if k!='domain':
        src=replace(replace(src,FIRST,''),SECOND,CHECK)
    return src


def laws(src):
    base=r.expand(pm.merge(r.r.laws(src)['relay'],compact=True),'cadence')
    return dict(plum=src,**{k:model(base,k)for k in NAMES[1:]})


def sources():
    return {**r.sources(),**{k:sha(D/k)for k in ('LOCAL26-PLAN.md','FOOTPRINT26.md','local26.py','test_local26.py',
        'postmerge25.py','evidence/reach25stats.json','evidence/shared25stats.json',
        'evidence/phaseveil25_score.json','evidence/blockrisk25.json')}}


def bind(names,laws,harness,sources):
    return FunctionType(w.bind.__code__,dict(vars(w),NAMES=names,laws=laws,harness=harness,sources=sources))()


harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=bind(NAMES,laws,harness,sources)


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)!=3:raise SystemExit('Orchard capture path and new output directory required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
