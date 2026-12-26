"""A-only vs A plus a high-pass estimate of the second contribution. Same temporary V3 source."""
import sys,runpy
from pathlib import Path
d=Path(sys.argv[1])
ref=runpy.run_path(str(Path(__file__).with_name('make.py')))
src,once,inject,addition,prefix,marker=[ref[k] for k in ('src','once','inject','addition','prefix','marker')]
func="""
#ifdef LEMMY_SADE
void kb_pair(uint pos,out vec3 a,out vec3 b) {
    uint i=pos*7u;
    vec3 f=now_at(i).rgb,cp,o;
    seen_at(i,cp,o);
    a=clamp(.5*(pc.slot==0u?f:o),vec3(-.0195),vec3(.0195));
    b=clamp(.5*(pc.slot==0u?o:f),vec3(-.0195),vec3(.0195));
}
vec3 kb_extra(vec3 u) {
    int y=int(gl_LocalInvocationID.y);
    uint x=gl_LocalInvocationID.x,c=line_at(y)+x;
    vec3 a,b,n,m,v,w;
    kb_pair(c,a,b);
    kb_pair(c-1u,n,m);
    kb_pair(c+1u,v,w);n+=v;m+=w;
    kb_pair(line_at(y-1)+x,v,w);n+=v;m+=w;
    kb_pair(line_at(y+1)+x,v,w);n+=v;m+=w;
    n*=.25;m*=.25;
    vec3 d=DELTA;
    vec3 cap=vec3(pc.strength_delta*(2./255.));
    return mix(clamp(pc.strength_delta*d,-cap,cap),clamp(.38*u,-cap,cap),clamp(g_new,0.,1.));
}
#endif
"""
ad=addition.replace('bb_extra','kb_extra')
for name,f in {'anchor':'(.25*(a+sign(a)*clamp(sign(a)*n,vec3(0.),1.5*abs(a))))','ac':'(.375*n+.125*a+m-b)','hybrid':'(.125*(n+a)+m-b+.1875*b)'}.items():
    body=func.replace('DELTA',f)
    text=once(once(src,prefix,body+prefix),marker,ad)
    for token in ('imageLoad(','texelFetch(','imageStore(','barrier(','st_meta(','post('):
        assert text.count(token)==src.count(token)
    assert text[text.rfind('// (flags & 262144, research'):]==src[src.rfind('// (flags & 262144, research'):]
    (d/(name+'_clean.comp')).write_text(text)
    (d/(name+'_fault.comp')).write_text(inject(text))
