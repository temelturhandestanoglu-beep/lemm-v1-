"""Generate temporary display-only variants. V3 and the previous hybrid stay pinned."""
import sys,runpy
from pathlib import Path
d=Path(sys.argv[1])
ref=runpy.run_path(str(Path(__file__).resolve().parent.parent/'bkontrol/mixmake.py'))
src,once,inject,ad,prefix,marker,func=[ref[k] for k in ('src','once','inject','ad','prefix','marker','func')]
sig='vec3 kb_extra(vec3 u)'
ad=once(ad,'kb_extra(o-k_base)','kb_extra(o-k_base,b.rgb,shown[0],shown[1])')
head=once(func.split('    vec3 d=DELTA;')[0],sig,'vec3 kb_extra(vec3 u,vec3 frame,vec3 shownA,vec3 shownB)')
cap="""
    float l=dot(frame,vec3(.25,.50,.25));
    float light=smoothstep(.105,.205,l);
    vec3 cap=vec3(pc.strength_delta*(2./255.));
"""
mid="""
    vec3 sa=clamp(.5*shownA,vec3(-.0195),vec3(.0195));
    vec3 sb=clamp(.5*shownB,vec3(-.0195),vec3(.0195));
    vec3 tone=.25*sa+.1875*sb;
    vec3 detail=.125*(n-a)+(m-b);
"""
modes={
 'shade':cap+"""
    vec3 d=.125*(n+a)+m-b+.1875*b;
    return light*mix(clamp(pc.strength_delta*d,-cap,cap),clamp(.38*u,-cap,cap),clamp(g_new,0.,1.));
""",
 'join':cap+mid+"""
    float k=(1.-clamp(g_new,0.,1.))*clamp(g_used,0.,1.);
    return light*clamp(pc.strength_delta*(tone+k*detail),-cap,cap);
""",
 'ridge':cap+mid+"""
    vec3 nearX=.25*(colour_at(c-1u)+colour_at(c+1u)+colour_at(line_at(y-1)+x)+colour_at(line_at(y+1)+x));
    vec3 edge=abs(frame-nearX);
    float k=smoothstep(2./255.,16./255.,max(edge.r,max(edge.g,edge.b)));
    return light*clamp(pc.strength_delta*(tone+k*detail),-cap,cap);
"""}
def emit(name,body):
    text=once(once(src,prefix,body+'\n}\n#endif\n'+prefix),marker,ad)
    for token in ('imageLoad(','texelFetch(','imageStore(','barrier(','st_meta(','post('):
        assert text.count(token)==src.count(token)
    for tag in ('// (flags & 262144, research',):
        assert text[text.rfind(tag):]==src[src.rfind(tag):]
    (d/(name+'_clean.comp')).write_text(text)
    (d/(name+'_fault.comp')).write_text(inject(text))
for name,t in modes.items():emit(name,head+t)
