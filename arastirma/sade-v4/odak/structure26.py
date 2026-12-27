"""Surface identity from directional or rotational equality before transporting increments."""
from pathlib import Path
from types import FunctionType
import numpy as np
import sys
import local26 as l
from local26 import t,replace,NETS
from summary import D,sha,read
import hashlib
NAMES=('plum','origin','contour','orbit')
AXES=[(-1,0),(1,0),(0,-1),(0,1)]
DIAG=[(-1,-1),(1,-1),(-1,1),(1,1)]


def offsets(k):
    if k=='contour':return l.directions(1)
    return [(d*x,d*y)for guide,distances in ((DIAG,(1,2)),(AXES,(2,3)))for d in distances for x,y in guide]


def same(a,b,k):
    if not np.array_equal(a[2,2],b[2,2]):return False
    def signature(z):
        def group(coords,d):return np.stack([z[2+y*d,2+x*d]for x,y in coords])
        if k=='contour':return group(AXES,1)
        return np.stack([group(p,d).sum(0)for p,d in ((AXES,1),(DIAG,1),(AXES,2))])
    return np.array_equal(signature(a),signature(b))


ADDR="""uint seek26(ivec2 p){return uint(int(line_at(p.y))+p.x);}
const ivec2 card26[4]=CARD;
const ivec2 diag26[4]=DIAG;
const ivec2 dirs26[SIZE]=LIST;
"""
EDGE="""bool same26(ivec2 p,ivec2 q){
    for(int j=0;j<4;++j){
        if(any(notEqual(colour_at(seek26(p+card26[j])),colour_at(seek26(q+card26[j])))))return false;
    }
    return true;
}
"""
MOMENT="""vec3 sum26(ivec2 p,int k){
    precise vec3 total=vec3(0.);
    for(int i=0;i<4;++i){
        ivec2 shift=k==1?diag26[i]:(k==0?card26[i]:2*card26[i]);
        total+=colour_at(seek26(p+shift));
    }
    return total;
}
bool same26(ivec2 p,ivec2 q){
    for(int j=0;j<3;++j)if(any(notEqual(sum26(p,j),sum26(q,j))))return false;
    return true;
}
"""
INIT="""            if(!goT && pc.strength_delta==1. && in_group() && v4_gap==0. && !v4_valid){
                if(pc.slot==1u && now_at(g_place[0]).a>=.999){
                    vec3 background26,firstShare26;
                    seen_at(g_place[0],background26,firstShare26);
                    shown[0]=firstShare26;
                    shown[1]=g_fresh;
                    chart26=true;
                }
"""
SEARCH="""                else{
                    ivec2 p26=ivec2(gl_LocalInvocationID.xy);
                    float prior26=2.;
                    for(int j=0;j<SIZE;++j){
                        ivec2 q26=p26+dirs26[j];
                        uint at26=7u*seek26(q26);
                        vec4 response26=now_at(at26);
                        if(response26.a<.999)continue;
                        float delay26=own_at(at26).a;
                        if(delay26>.75 || delay26>=prior26)continue;
                        vec3 source26,other26;
                        seen_at(at26,source26,other26);
                        if(any(notEqual(source26,b.rgb)))continue;
                        if(pc.slot==0u && v4_abs(g_fresh-response26.rgb)>.5/255.)continue;
                        if(!same26(p26,q26))continue;
                        shown[0]=pc.slot==0u?g_fresh:other26;
                        shown[1]=pc.slot==0u?other26:response26.rgb;
                        chart26=true;
                        prior26=delay26;
                    }
                }
"""


def subroute(k):
    return INIT+(''if k=='origin'else SEARCH.replace('SIZE',str(len(offsets(k)))))+'            }\n'


def model(src,k):
    if k!='origin':
        ds=offsets(k)
        heading=ADDR.replace('CARD',l.offsets(AXES)).replace('DIAG',l.offsets(DIAG))
        heading=heading.replace('SIZE',str(len(ds))).replace('LIST',l.offsets(ds))
        heading+=EDGE if k=='contour'else MOMENT
        src=replace(src,l.MARKER,heading+l.MARKER)
    src=replace(src,'bool goT=false;','bool goT=false,chart26=false;')
    src=replace(src,'            if(goT){',subroute(k)+'            if(goT){')
    src=replace(src,'            }else{\n                const uint other = 1u - pc.slot;',
                '            }else if(!chart26){\n                const uint other = 1u - pc.slot;')
    return replace(src,'if(!goT && pc.strength_delta==1. && in_group() && v4_gap==0. && g_new>0.',
                       'if(!goT && !chart26 && pc.strength_delta==1. && in_group() && v4_gap==0. && g_new>0.')


def laws(src):
    base=l.laws(src)['echo']
    assert hashlib.sha256(base.encode()).hexdigest()==read('local26stats')['capture']['generated']['echo/v.comp']
    return dict(plum=src,**{k:model(base,k)for k in NAMES[1:]})


def sources():
    return {**l.sources(),**{k:sha(D/k)for k in ('STRUCTURE26-PLAN.md','STRUCTURE26-ADDENDUM.md','structure26.py','test_structure26.py',
                          'evidence/local26stats.json','evidence/local26_camera.json','evidence/local26_old.json')}}


harness=FunctionType(t.harness.__code__,dict(vars(t),NAMES=NAMES))
record=l.bind(NAMES,laws,harness,sources)
if __name__=='__main__':
    if not __debug__:raise RuntimeError('Assertions required')
    if len(sys.argv)!=3:raise SystemExit('Orchard capture path and new output directory required')
    record(*(Path(x).resolve()for x in sys.argv[1:]))
