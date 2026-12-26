"""Luma- and texture-aware flat field protection, with two same-frame temporal controls."""
import runpy,sys
from pathlib import Path
g=runpy.run_path(str(Path(__file__).with_name('second.py')))
head,emit,limit,once=[g[k] for k in ('head','emit','limit','once')]
body=head+limit+"""
    vec3 avg=.25*(colour_at(c-1u)+colour_at(c+1u)+colour_at(line_at(y-1)+x)+colour_at(line_at(y+1)+x));
    vec3 dx=abs(frame-avg);
    float brightness=smoothstep(.12,.24,dot(frame,vec3(.25,.5,.25)));
    float chroma=max(max(frame.x,frame.y),frame.z)-min(min(frame.x,frame.y),frame.z);
    float textureLevel=max(chroma,2.*max(dx.r,max(dx.g,dx.b)));
    float visibility=mix(brightness,1.,smoothstep(2./255.,10./255.,textureLevel));
    vec3 detailA=support*(n-a),detailB=support*(m-b);
    vec3 dark=.10*sa+.48*sb+1.4*detailB+.25*detailA;
    vec3 normal=.25*sa+.1875*sb+detailB+.125*detailA;
    vec3 stronger=-.125*sa+.72*sb+1.5*detailB;
    vec3 d=mix(dark,BRIGHT,brightness);
"""
vote="""
    vec3 same=f-own_at(7u*c).rgb;
    vec3 diff=f-(pc.slot==0u?shownB:shownA);
    vec3 dir=sign(same);
    vec3 agree=dir*clamp(dir*diff,vec3(0.),abs(same));
"""
def add(name,term,rule):
    emit(name,once(body,'BRIGHT',term)+rule+'\n    return visibility*clamp(pc.strength_delta*d,-cap,cap);')
add('weave','normal','    d=mix(d,.55*f,l_missing);')
add('agree','normal',vote+"""
    d+=.5*(1.-age)*agree;
""")
add('resolve','stronger',vote+"""
    vec3 stable=abs(same);
    float shift=smoothstep(1./255.,5./255.,max(stable.r,max(stable.g,stable.b)));
    d+=.5*shift*(1.-age)*agree;
""")
