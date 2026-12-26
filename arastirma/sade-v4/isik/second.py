"""Temporary display correction, after the V3 wall and base reconstruction."""
from pathlib import Path
import runpy,sys
g=runpy.run_path(str(Path(__file__).with_name('make.py')))
head,emit,once=[g[k] for k in ('head','emit','once')]
env=emit.__globals__
s=env['src']
s=once(s,'float g_here = 0.0,','float l_missing=0.;\nfloat g_here = 0.0,')
s=once(s,'    const float some = mix(wide, 1.0, used);','    const float some = mix(wide, 1.0, used);\n    l_missing=clamp(1.-some,0.,1.);')
env['src']=s
limit="""
    float age=clamp(g_new,0.,1.);
    float support=(1.-age)*clamp(g_used,0.,1.);
    vec3 sa=clamp(.5*shownA,vec3(-.0195),vec3(.0195));
    vec3 sb=clamp(.5*shownB,vec3(-.0195),vec3(.0195));
    vec3 f=pc.slot==0u?shownA:shownB;
    vec3 cap=vec3(pc.strength_delta*(2./255.));
"""
guard="""
    float y0=dot(frame,vec3(.25,.50,.25));
    float spread=max(max(frame.x,frame.y),frame.z)-min(min(frame.x,frame.y),frame.z);
    float light=mix(smoothstep(.120,.240,y0),1.,smoothstep(.030,.080,spread));
"""
emit('repair',head+limit+"""
    vec3 d=.25*sa+.1875*sb+support*(.125*(n-a)+(m-b));
    return clamp(pc.strength_delta*mix(d,.55*f,l_missing),-cap,cap);
""")
emit('chroma',head+limit+guard+"""
    vec3 d=-.125*sa+.72*sb+1.5*support*(m-b);
    return light*clamp(pc.strength_delta*mix(d,.7*f,l_missing),-cap,cap);
""")
# B-only evaluation from the shared memory. Keep only the high pass in neutral shadows.
lean="""
#ifdef LEMMY_SADE
vec3 l_b(uint pos) {
    uint i=pos*7u;
    vec3 x,q;
    if(pc.slot==0u)seen_at(i,x,q);else q=now_at(i).rgb;
    return clamp(.5*q,vec3(-.0195),vec3(.0195));
}
vec3 kb_extra(vec3 u,vec3 frame,vec3 shownA,vec3 shownB) {
    int y=int(gl_LocalInvocationID.y);
    uint x=gl_LocalInvocationID.x,c=line_at(y)+x;
    vec3 b=l_b(c);
    vec3 m=.25*(l_b(c-1u)+l_b(c+1u)+l_b(line_at(y-1)+x)+l_b(line_at(y+1)+x));
"""
emit('lean',lean+limit+guard+"""
    vec3 d=light*(-.125*sa+.72*sb)+1.5*support*(m-b);
    d+=light*l_missing*(pc.slot==0u?.32:.12)*f;
    return clamp(pc.strength_delta*d,-cap,cap);
""")
